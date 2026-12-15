"""Pin CLI dispatch behaviour before the ``_main`` refactor.

These tests exercise the public CLI surface (``cli.main`` / ``build_parser``)
only, including combinations the older command tests did not cover, so the
dispatch-table refactor must preserve exit codes and stdout text exactly.
"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from palettekit import cli
from palettekit.doctor import Check
from tests.bwenv import clean_env

MINIMAL = """\
palette:
  name: Demo
  displayName: Demo Palette
  package: com.example.demo
  namespace: http://ns.example.com/demo
  version: 1.0.0
  provider: Example
activities:
  - name: Send
    kind: sync
    input:
      - {name: alpha, type: string}
    output:
      - {name: beta, type: string}
"""

COMMANDS = [
    "generate", "plan", "validate", "ui", "mcp", "build", "install", "engine",
    "test", "dev", "uninstall", "repair", "init", "doctor", "clean",
    "reference", "schema",
]


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def fake_descriptor(root):
    palette = SimpleNamespace(
        name="Demo", display_name="Demo Palette", package="com.example.demo",
        namespace="http://ns.example.com/demo", version="1.0.0", provider="Example")
    return SimpleNamespace(
        palette=palette,
        activities=[SimpleNamespace(name="Act0", kind="sync", resource=None, properties=[])],
        shared_resources=[], source=root / "palette.yaml")


class ParserCompletenessTest(unittest.TestCase):
    def test_every_command_parses_with_expected_command(self):
        parser = cli.build_parser()
        for command in COMMANDS:
            argv = [command, "somedir"] if command == "init" else [command]
            with self.subTest(command=command):
                self.assertEqual(parser.parse_args(argv).command, command)

    def test_help_lists_commands_in_original_order(self):
        help_text = cli.build_parser().format_help()
        position = -1
        for command in COMMANDS:
            found = help_text.find(command, position + 1)
            self.assertGreater(found, position, f"{command} missing or out of order")
            position = found

    def test_key_defaults_preserved(self):
        parser = cli.build_parser()
        expected_jobs = min(4, os.cpu_count() or 2)
        self.assertEqual(parser.parse_args(["build"]).jobs, expected_jobs)
        self.assertEqual(parser.parse_args(["dev"]).jobs, expected_jobs)
        self.assertEqual(parser.parse_args(["dev"]).interval, 2.0)
        test_args = parser.parse_args(["test"])
        self.assertEqual(test_args.bwdesign_timeout, 900)
        self.assertEqual(test_args.port, 8090)
        self.assertEqual(test_args.timeout, 300)
        engine = parser.parse_args(["engine"])
        self.assertEqual((engine.port, engine.timeout), (8090, 300))
        self.assertEqual(engine.app, [])


class LazyDescriptorLoadTest(unittest.TestCase):
    """Commands that never needed a descriptor must not start loading one."""

    def test_clean_does_not_load_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "build"
            out_dir.mkdir()
            with mock.patch.object(cli, "load") as load:
                rc, _out, _err = run_cli(["clean", "-o", str(out_dir)])
            self.assertEqual(rc, 0)
            load.assert_not_called()

    def test_mcp_without_root_passes_none_and_skips_load(self):
        with mock.patch.object(cli, "load") as load, \
                mock.patch("palettekit.mcp_server.serve") as serve:
            rc, _out, _err = run_cli(["mcp", "-d", "pal.yaml"])
        self.assertEqual(rc, 0)
        serve.assert_called_once_with("pal.yaml", None)
        load.assert_not_called()

    def test_engine_does_not_load_descriptor(self):
        with mock.patch.object(cli, "load") as load, \
                mock.patch.object(cli, "bw_dir", return_value=Path("/tibco/bw/6.12")), \
                mock.patch.object(cli.engine_module, "main", return_value=0):
            rc, _out, _err = run_cli(["engine", "--bw-home", "/tibco"])
        self.assertEqual(rc, 0)
        load.assert_not_called()

    def test_test_command_does_not_load_descriptor(self):
        captured = {}

        def fake_run(**kwargs):
            captured.update(kwargs)
            return 0

        with mock.patch.object(cli, "load") as load, \
                mock.patch("palettekit.engine_test.run_test_command", fake_run), \
                clean_env():
            rc, _out, _err = run_cli(["test"])
        self.assertEqual(rc, 0)
        load.assert_not_called()
        self.assertIsNone(captured["bw_home"])


class UnknownCommandFallbackTest(unittest.TestCase):
    def test_unrecognised_command_returns_1_without_output(self):
        # Parser choice validation makes this unreachable in normal use, but
        # the dispatch fallback return code is pinned here.
        namespace = SimpleNamespace(command="bogus", descriptor="x.yaml", out="build")
        fake_parser = SimpleNamespace(parse_args=lambda argv: namespace)
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(cli, "build_parser", return_value=fake_parser), \
                mock.patch.object(cli, "load", return_value=fake_descriptor(Path(td))):
            rc, out, err = run_cli(["bogus"])
        self.assertEqual(rc, 1)
        self.assertEqual(out, "")
        self.assertEqual(err, "")


class RepairCombinationTest(unittest.TestCase):
    def run_repair(self, result, extra=()):
        with tempfile.TemporaryDirectory() as td, \
                mock.patch.object(cli, "load", return_value=fake_descriptor(Path(td))), \
                mock.patch.object(cli.buildmod, "repair", return_value=result):
            return run_cli(["repair", "-d", "x.yaml", "--bw-home", "/bw", *extra])

    def test_json_non_ok_with_hint_prints_json_then_hint_and_returns_2(self):
        result = {"status": "manual_repair_required", "hint": "do the thing"}
        rc, out, _err = self.run_repair(result, ["--json"])
        self.assertEqual(rc, 2)
        self.assertIn("repair hint: do the thing", out)
        self.assertEqual(json.loads(out.split("[palettekit] repair hint:")[0]), result)
        self.assertLess(out.index('"status"'), out.index("repair hint:"))

    def test_non_ok_without_hint_uses_default_hint_text(self):
        rc, out, _err = self.run_repair({"status": "broken"})
        self.assertEqual(rc, 2)
        self.assertIn("repair hint: see install-report.json", out)

    def test_ok_text_prints_nothing_and_returns_0(self):
        rc, out, _err = self.run_repair({"status": "ok"})
        self.assertEqual(rc, 0)
        self.assertEqual(out, "")

    def test_ok_json_has_no_hint_line(self):
        rc, out, _err = self.run_repair({"status": "ok"}, ["--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), {"status": "ok"})
        self.assertNotIn("repair hint", out)


class RemainingCombinationTest(unittest.TestCase):
    def test_doctor_json_all_pass_returns_0(self):
        passed = [Check("java", True, "found")]
        with mock.patch.object(cli.doctormod, "run", return_value=(passed, [])):
            rc, out, _err = run_cli(["doctor", "--bw-home", "/fake/bw", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["failed"], [])

    def test_validate_json_includes_warnings_and_returns_0(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "warn.yaml"
            desc.write_text(MINIMAL + "\nbogusTopKey: 1\n", encoding="utf-8")
            rc, out, _err = run_cli(["validate", "-d", str(desc), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertTrue(any("bogusTopKey" in warning for warning in data["warnings"]))

    def test_generate_without_shared_resources_prints_no_shared_resource_line(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(MINIMAL, encoding="utf-8")
            rc, out, err = run_cli(
                ["generate", "-d", str(desc), "-o", str(root / "build")])
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("shared resource(s)", out)
        self.assertIn("projects rendered at", out)

    def test_test_command_empty_bw_home_env_means_none(self):
        captured = {}

        def fake_run(**kwargs):
            captured.update(kwargs)
            return 0

        with mock.patch("palettekit.engine_test.run_test_command", fake_run), \
                clean_env(BW_HOME=""):
            rc, _out, _err = run_cli(["test"])
        self.assertEqual(rc, 0)
        self.assertIsNone(captured["bw_home"])


if __name__ == "__main__":
    unittest.main()
