"""In-process CLI tests for validate/plan/generate/schema/reference/clean/doctor
and the BW-backed command wiring (build/install/dev/test/engine/ui/mcp).

Everything runs against temp descriptors (or mocks for the BW-backed wiring)
so the tests need no BusinessWorks installation, network or user home.
"""

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from palettekit import cli
from palettekit.doctor import Check
from palettekit.errors import PaletteKitError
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


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def run_cli_system_exit(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            rc = cli.main(argv)
        except SystemExit as exc:
            return exc.code, out.getvalue(), err.getvalue()
    raise AssertionError(f"expected SystemExit, got rc={rc}")


class TempDescriptorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.desc = self.root / "palette.yaml"
        self.desc.write_text(MINIMAL, encoding="utf-8")

    def write(self, text, name="palette.yaml"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path


class BwHomeTest(unittest.TestCase):
    def test_explicit_value_wins(self):
        self.assertEqual(cli._bw_home("/some/home"), Path("/some/home"))

    def test_env_fallback(self):
        with clean_env(BW_HOME="/env/home"):
            self.assertEqual(cli._bw_home(None), Path("/env/home"))

    def test_missing_everywhere_exits_with_hint(self):
        with clean_env(), self.assertRaises(SystemExit) as ctx:
            cli._bw_home(None)
        self.assertIn("--bw-home", str(ctx.exception))
        self.assertIn("BW_HOME", str(ctx.exception))

    def test_empty_string_falls_through_to_env(self):
        with clean_env(BW_HOME="/env/home"):
            self.assertEqual(cli._bw_home(""), Path("/env/home"))


class FingerprintTest(unittest.TestCase):
    def test_fingerprint_includes_logic_and_known_suffixes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(MINIMAL, encoding="utf-8")
            logic = root / "logic" / "sub"
            logic.mkdir(parents=True)
            (logic / "SendSynchronousActivity.java").write_text("class X {}")
            (root / "logic" / "notes.txt").write_text("ignored: not .java")
            pkg = root / "palettekit" / "__pycache__"
            pkg.mkdir(parents=True)
            (pkg / "cached.py").write_text("x")
            (root / "palettekit" / "gen.py").write_text("x")
            (root / "palettekit" / "tmpl.xml").write_text("<x/>")
            (root / "palettekit" / "data.bin").write_text("x")
            (root / "palettekit" / "nested.md").parent.mkdir(exist_ok=True)
            (root / "palettekit" / "nested.md").write_text("doc")
            (root / "palettekit").mkdir(exist_ok=True)
            descriptor = SimpleNamespace(source=desc)
            entries = dict(cli._fingerprint(descriptor, root))
            self.assertIn(str(desc), entries)
            self.assertIn(str(logic / "SendSynchronousActivity.java"), entries)
            self.assertIn(str(root / "palettekit" / "gen.py"), entries)
            self.assertIn(str(root / "palettekit" / "tmpl.xml"), entries)
            self.assertIn(str(root / "palettekit" / "nested.md"), entries)
            self.assertNotIn(str(pkg / "cached.py"), entries)
            self.assertNotIn(str(root / "palettekit" / "data.bin"), entries)
            self.assertNotIn(str(root / "logic" / "notes.txt"), entries)

    def test_fingerprint_without_logic_or_package_dir(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(MINIMAL, encoding="utf-8")
            entries = cli._fingerprint(SimpleNamespace(source=desc), root)
            self.assertEqual(len(entries), 1)

    def test_with_created_absorbs_brand_new_files_only(self):
        before = (("a", 1), ("b", 2))
        after = (("a", 1), ("b", 99), ("c", 3))
        merged = cli._with_created(before, after)
        # 'b' changed during the build (user edit) so the old value stays and
        # the next fingerprint still differs; 'c' is new and is absorbed.
        self.assertIn(("b", 2), merged)
        self.assertIn(("c", 3), merged)


class DevLoopTest(unittest.TestCase):
    def descriptor(self, root):
        desc = root / "palette.yaml"
        desc.write_text(MINIMAL, encoding="utf-8")
        return SimpleNamespace(source=desc)

    def test_once_runs_one_cycle_and_returns(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_buf = io.StringIO()
            with mock.patch.object(cli.buildmod, "build") as build, \
                    mock.patch.object(cli.buildmod, "install") as install, \
                    redirect_stdout(out_buf):
                cli._dev_loop(self.descriptor(root), Path("bw"), root / "build",
                              0.01, True, emf_codegen=False, jobs=3)
            build.assert_called_once()
            self.assertEqual(build.call_args.kwargs["jobs"], 3)
            self.assertFalse(build.call_args.kwargs["emf_codegen"])
            install.assert_called_once()
            self.assertIn("dev mode", out_buf.getvalue())
            self.assertIn("dev cycle complete", out_buf.getvalue())

    def test_failed_cycle_is_reported_and_once_still_returns(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            err = io.StringIO()
            with mock.patch.object(cli.buildmod, "build", side_effect=ValueError("boom")), \
                    redirect_stdout(io.StringIO()), redirect_stderr(err):
                cli._dev_loop(self.descriptor(root), Path("bw"), root / "build", 0.01, True)
            self.assertIn("dev cycle failed: ValueError: boom", err.getvalue())

    def test_keyboard_interrupt_stops_loop(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)

            def interrupt(*args, **kwargs):
                raise KeyboardInterrupt

            out_buf = io.StringIO()
            with mock.patch.object(cli.buildmod, "build", side_effect=interrupt), \
                    redirect_stdout(out_buf):
                cli._dev_loop(self.descriptor(root), Path("bw"), root / "build", 0.01, False)
            self.assertIn("dev mode stopped", out_buf.getvalue())


    def test_interrupt_during_sleep_stops_loop(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_buf = io.StringIO()
            with mock.patch.object(cli.buildmod, "build"), \
                    mock.patch.object(cli.buildmod, "install"), \
                    mock.patch.object(cli.time, "sleep", side_effect=KeyboardInterrupt), \
                    redirect_stdout(out_buf):
                cli._dev_loop(self.descriptor(root), Path("bw"), root / "build", 0.01, False)
            self.assertIn("dev mode stopped", out_buf.getvalue())


class ParserShapeTest(unittest.TestCase):
    def test_parser_defaults(self):
        args = cli.build_parser().parse_args(["validate"])
        self.assertEqual(args.command, "validate")
        self.assertEqual(args.descriptor, "palette.yaml")
        self.assertFalse(args.json)

    def test_ui_and_engine_defaults(self):
        args = cli.build_parser().parse_args(["ui"])
        self.assertEqual((args.host, args.port, args.no_browser), ("127.0.0.1", 8765, False))
        engine = cli.build_parser().parse_args(["engine"])
        self.assertEqual(engine.port, 8090)
        self.assertEqual(engine.app, [])
        self.assertEqual(engine.osgi_command, [])


class ReferenceSchemaInitTest(TempDescriptorTest):
    def test_reference_prints_markdown(self):
        rc, out, err = run_cli(["reference"])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        self.assertIn("# PaletteKit CLI reference", out)
        self.assertIn("palettekit validate", out)

    def test_schema_to_stdout_is_valid_json(self):
        rc, out, _err = run_cli(["schema"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertIn("$defs", data)
        self.assertEqual(data["required"], ["palette", "activities"])

    def test_schema_to_file(self):
        target = self.root / "schema.json"
        rc, out, _err = run_cli(["schema", "-o", str(target)])
        self.assertEqual(rc, 0)
        self.assertIn(f"wrote {target}", out)
        self.assertTrue(json.loads(target.read_text(encoding="utf-8"))["$defs"])

    def test_init_creates_descriptor_and_logic(self):
        dest = self.root / "newpalette"
        rc, out, _err = run_cli(["init", str(dest), "--name", "Widget", "--package", "com.acme.widget"])
        self.assertEqual(rc, 0)
        self.assertIn("created", out)
        text = (dest / "palette.yaml").read_text(encoding="utf-8")
        self.assertIn("Widget", text)
        self.assertIn("com.acme.widget", text)
        self.assertTrue((dest / "logic").is_dir())

    def test_init_on_existing_directory_exits(self):
        dest = self.root / "taken"
        dest.mkdir()
        (dest / "palette.yaml").write_text("x")
        code, _out, _err = run_cli_system_exit(["init", str(dest)])
        self.assertIn("already exists", str(code))


class DoctorTest(unittest.TestCase):
    def run_doctor(self, passed, failed, extra=()):
        check_pass = [Check(name, True, detail) for name, detail in passed]
        check_fail = [Check(name, False, detail) for name, detail in failed]
        with mock.patch.object(cli.doctormod, "run", return_value=(check_pass, check_fail)) as run:
            rc, out, err = run_cli(["doctor", "--bw-home", "/fake/bw", *extra])
        run.assert_called_once_with(Path("/fake/bw"))
        return rc, out, err

    def test_doctor_all_pass_text(self):
        rc, out, _err = self.run_doctor([("java", "found"), ("plain", "")], [])
        self.assertEqual(rc, 0)
        self.assertIn("OK   java  (found)", out)
        self.assertIn("OK   plain\n", out)
        self.assertIn("2 passed, 0 failed", out)

    def test_doctor_failures_text_and_exit_1(self):
        rc, out, _err = self.run_doctor([], [("javac", "missing")])
        self.assertEqual(rc, 1)
        self.assertIn("FAIL javac  (missing)", out)
        self.assertIn("0 passed, 1 failed", out)

    def test_doctor_json(self):
        rc, out, _err = self.run_doctor([("java", "found")], [("javac", "")], ["--json"])
        self.assertEqual(rc, 1)
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertEqual(data["passed"], [{"name": "java", "detail": "found"}])
        self.assertEqual(data["failed"], [{"name": "javac", "detail": ""}])

    def test_doctor_uses_bw_home_env(self):
        with clean_env(BW_HOME="/env/bw"), \
                mock.patch.object(cli.doctormod, "run", return_value=([], [])) as run:
            rc, _out, _err = run_cli(["doctor"])
        self.assertEqual(rc, 0)
        run.assert_called_once_with(Path("/env/bw"))

    def test_doctor_without_bw_home_exits(self):
        with clean_env():
            code, _out, err = run_cli_system_exit(["doctor"])
            self.assertIn("--bw-home", str(code))


class CleanTest(TempDescriptorTest):
    def test_clean_removes_existing_out_dir(self):
        out_dir = self.root / "build"
        (out_dir / "sub").mkdir(parents=True)
        (out_dir / "sub" / "f.txt").write_text("x")
        rc, _out, _err = run_cli(["clean", "-o", str(out_dir)])
        self.assertEqual(rc, 0)
        self.assertFalse(out_dir.exists())

    def test_clean_missing_out_dir_is_fine(self):
        rc, _out, _err = run_cli(["clean", "-o", str(self.root / "nope")])
        self.assertEqual(rc, 0)


class ValidateTest(TempDescriptorTest):
    def test_valid_descriptor_text(self):
        rc, out, err = run_cli(["validate", "-d", str(self.desc)])
        self.assertEqual(rc, 0)
        self.assertEqual(err, "")
        self.assertIn("[palettekit] VALID: Demo 1.0.0 (1 activities, 0 shared resources)", out)

    def test_valid_descriptor_json(self):
        rc, out, _err = run_cli(["validate", "-d", str(self.desc), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertTrue(data["ok"])
        self.assertEqual(data["palette"], "Demo")
        self.assertEqual(data["version"], "1.0.0")
        self.assertEqual(data["activities"], ["Send"])
        self.assertEqual(data["sharedResources"], [])
        self.assertEqual(data["warnings"], [])

    def test_missing_file_text(self):
        rc, out, _err = run_cli(["validate", "-d", str(self.root / "missing.yaml")])
        self.assertEqual(rc, 1)
        self.assertIn("[palettekit] INVALID:", out)

    def test_missing_file_json(self):
        rc, out, _err = run_cli(["validate", "-d", str(self.root / "missing.yaml"), "--json"])
        self.assertEqual(rc, 1)
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertIn("Error", data["error"])

    def test_unparseable_yaml_is_invalid(self):
        bad = self.write("palette: [\n", "bad.yaml")
        rc, out, _err = run_cli(["validate", "-d", str(bad)])
        self.assertEqual(rc, 1)
        self.assertIn("INVALID", out)

    def test_unknown_top_level_key_warns_but_passes(self):
        path = self.write(MINIMAL + "\nbogusTopKey: 1\n", "warn.yaml")
        rc, out, _err = run_cli(["validate", "-d", str(path)])
        self.assertEqual(rc, 0)
        self.assertIn("VALID", out)
        self.assertIn("warning:", out)
        self.assertIn("bogusTopKey", out)

    def test_schema_error_text(self):
        # validation objects reject unknown properties in the JSON Schema,
        # while the descriptor loader tolerates (and ignores) them.
        text = MINIMAL.replace(
            "    kind: sync\n",
            "    kind: sync\n"
            "    property:\n"
            "      {name: mode, label: Mode, type: string, validation: {regex: 'a', boguskey: 1}}\n")
        path = self.write(text, "schema-bad.yaml")
        rc, out, _err = run_cli(["validate", "-d", str(path)])
        self.assertEqual(rc, 1)
        self.assertIn("INVALID (schema):", out)
        self.assertIn("activities/0", out)

    def test_schema_error_json(self):
        text = MINIMAL.replace(
            "    kind: sync\n",
            "    kind: sync\n"
            "    property:\n"
            "      {name: mode, label: Mode, type: string, validation: {regex: 'a', boguskey: 1}}\n")
        path = self.write(text, "schema-bad.yaml")
        rc, out, _err = run_cli(["validate", "-d", str(path), "--json"])
        self.assertEqual(rc, 1)
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertTrue(data["errors"])


class PlanGenerateRealTest(TempDescriptorTest):
    def test_plan_text(self):
        rc, out, _err = run_cli(["plan", "-d", str(self.desc)])
        self.assertEqual(rc, 0)
        self.assertIn("Demo", out)
        self.assertIn("Send", out)

    def test_plan_json(self):
        rc, out, _err = run_cli(["plan", "-d", str(self.desc), "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["palette"]["name"], "Demo")
        self.assertEqual(data["palette"]["package"], "com.example.demo")
        self.assertEqual(data["activities"][0]["name"], "Send")
        self.assertEqual(data["activities"][0]["kind"], "sync")
        self.assertIsNone(data["activities"][0]["resource"])
        self.assertEqual(data["sharedResources"], [])

    def test_generate_renders_single_activity_projects(self):
        out_dir = self.root / "build"
        rc, out, err = run_cli(["generate", "-d", str(self.desc), "-o", str(out_dir)])
        self.assertEqual(rc, 0, out + err)
        self.assertIn("projects rendered at", out)
        self.assertTrue((out_dir / "workspace").is_dir())
        self.assertTrue(any((out_dir / "workspace").rglob("plugin.xml")))

    def test_plan_missing_descriptor_propagates_error(self):
        # load() raises ValueError, which main() does not convert: it bubbles.
        with self.assertRaises(ValueError):
            run_cli(["plan", "-d", str(self.root / "missing.yaml")])


def fake_descriptor(root, activities=1, shared=0):
    palette = SimpleNamespace(
        name="Demo", display_name="Demo Palette", package="com.example.demo",
        namespace="http://ns.example.com/demo", version="1.0.0", provider="Example")
    acts = [SimpleNamespace(name=f"Act{i}", kind="sync", resource=None, properties=[])
            for i in range(activities)]
    resources = [SimpleNamespace(name=f"Res{i}", display_name=f"Res {i}", fields=[])
                 for i in range(shared)]
    return SimpleNamespace(palette=palette, activities=acts, shared_resources=resources,
                           source=root / "palette.yaml")


class WiringTest(TempDescriptorTest):
    def test_generate_dispatches_by_activity_count(self):
        for count, expected in ((1, "render"), (2, "sdk")):
            with self.subTest(activities=count):
                descriptor = fake_descriptor(self.root, activities=count)
                with mock.patch.object(cli, "load", return_value=descriptor), \
                        mock.patch.object(cli, "render") as render_mock, \
                        mock.patch("palettekit.sdk_generator.generate") as gen, \
                        mock.patch.object(cli, "warn_orphan_logic"):
                    rc, _out, _err = run_cli(
                        ["generate", "-d", "x.yaml", "-o", str(self.root / f"b{count}")])
                self.assertEqual(rc, 0)
                if expected == "render":
                    render_mock.assert_called_once()
                    gen.assert_not_called()
                else:
                    gen.assert_called_once()
                    self.assertEqual(gen.call_args.args[0], descriptor)
                    render_mock.assert_not_called()

    def test_generate_with_shared_resources_reports_count(self):
        descriptor = fake_descriptor(self.root, activities=1, shared=2)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli, "render"), \
                mock.patch("palettekit.sharedresource_generator.generate_shared_resources",
                           return_value=[Path("p1"), Path("p2"), Path("p3")]) as gen, \
                mock.patch.object(cli, "warn_orphan_logic"):
            rc, out, _err = run_cli(["generate", "-d", "x.yaml", "-o", str(self.root / "b")])
        self.assertEqual(rc, 0)
        gen.assert_called_once()
        self.assertIn("generated 2 shared resource(s) (3 projects)", out)

    def test_plan_text_uses_format_plan(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli, "format_plan", return_value="THE PLAN") as fmt:
            rc, out, _err = run_cli(["plan", "-d", "x.yaml"])
        self.assertEqual(rc, 0)
        self.assertIn("THE PLAN", out)
        fmt.assert_called_once_with(descriptor)

    def test_plan_json_includes_shared_resource_fields(self):
        descriptor = fake_descriptor(self.root, shared=1)
        descriptor.shared_resources[0].fields = [SimpleNamespace(name="host")]
        descriptor.activities[0].properties = [SimpleNamespace(name="timeout")]
        with mock.patch.object(cli, "load", return_value=descriptor):
            rc, out, _err = run_cli(["plan", "-d", "x.yaml", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["sharedResources"][0]["fields"], ["host"])
        self.assertEqual(data["activities"][0]["properties"], ["timeout"])

    def test_build_no_install_skips_install(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "build") as build, \
                mock.patch.object(cli.buildmod, "install") as install:
            rc, _out, _err = run_cli(
                ["build", "-d", "x.yaml", "-o", str(self.root / "b"),
                 "--bw-home", "/bw", "--no-install", "--no-emf-codegen", "--jobs", "7"])
        self.assertEqual(rc, 0)
        build.assert_called_once_with(descriptor, Path("/bw"), self.root / "b",
                                      emf_codegen=False, jobs=7, include_docs=True)
        install.assert_not_called()

    def test_build_with_install_by_default(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "build") as build, \
                mock.patch.object(cli.buildmod, "install") as install:
            rc, _out, _err = run_cli(["build", "-d", "x.yaml", "--bw-home", "/bw"])
        self.assertEqual(rc, 0)
        self.assertTrue(build.call_args.kwargs["emf_codegen"])
        install.assert_called_once_with(descriptor, Path("/bw"), Path("build"))

    def test_install_command_no_studio(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "install") as install:
            rc, _out, _err = run_cli(
                ["install", "-d", "x.yaml", "-o", "outd", "--bw-home", "/bw", "--no-studio"])
        self.assertEqual(rc, 0)
        install.assert_called_once_with(descriptor, Path("/bw"), Path("outd"), studio=False)

    def test_uninstall_command_purges(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "uninstall") as uninstall:
            rc, _out, _err = run_cli(
                ["uninstall", "-d", "x.yaml", "--bw-home", "/bw", "--no-studio", "--purge"])
        self.assertEqual(rc, 0)
        uninstall.assert_called_once_with(descriptor, Path("/bw"), Path("build"),
                                          studio=False, purge=True)

    def test_dev_command_wiring(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli, "_dev_loop") as loop:
            rc, _out, _err = run_cli(
                ["dev", "-d", "x.yaml", "-o", "outd", "--bw-home", "/bw",
                 "--interval", "0.5", "--once", "--no-emf-codegen", "--jobs", "1"])
        self.assertEqual(rc, 0)
        loop.assert_called_once_with(descriptor, Path("/bw"), Path("outd"), 0.5, True,
                                     emf_codegen=False, jobs=1)

    def test_repair_ok_returns_zero(self):
        descriptor = fake_descriptor(self.root)
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "repair", return_value={"status": "ok"}):
            rc, _out, _err = run_cli(["repair", "-d", "x.yaml", "--bw-home", "/bw"])
        self.assertEqual(rc, 0)

    def test_repair_non_ok_returns_two_and_hints(self):
        descriptor = fake_descriptor(self.root)
        result = {"status": "manual_repair_required", "hint": "do the thing"}
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "repair", return_value=result):
            rc, out, _err = run_cli(["repair", "-d", "x.yaml", "--bw-home", "/bw", "--no-studio"])
        self.assertEqual(rc, 2)
        self.assertIn("repair hint: do the thing", out)

    def test_repair_json(self):
        descriptor = fake_descriptor(self.root)
        result = {"status": "ok", "actions": []}
        with mock.patch.object(cli, "load", return_value=descriptor), \
                mock.patch.object(cli.buildmod, "repair", return_value=result):
            rc, out, _err = run_cli(["repair", "-d", "x.yaml", "--bw-home", "/bw", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["status"], "ok")


class EngineCommandTest(unittest.TestCase):
    def run_engine(self, extra, bw_home="/tibco", bw_dir_value=None):
        home = Path(bw_home)
        if bw_dir_value is None:
            bw_dir_value = home / "bw" / "6.12"
        with mock.patch.object(cli, "bw_dir", return_value=bw_dir_value), \
                mock.patch.object(cli.engine_module, "main", return_value=5) as main:
            rc, _out, _err = run_cli(["engine", "--bw-home", bw_home, *extra])
        return rc, main.call_args.args[0]

    def test_engine_minimal_argv(self):
        rc, argv = self.run_engine([])
        self.assertEqual(rc, 5)
        self.assertEqual(argv, ["engine", "--tibco-home", str(Path("/tibco")), "--bw-home",
                                str(Path("bw") / "6.12"), "--port", "8090", "--timeout", "300"])

    def test_engine_all_options(self):
        rc, argv = self.run_engine([
            "--port", "9001", "--timeout", "42", "-w", "/ws", "--studio-launch",
            "--app", "app1", "--app", "app2", "--osgi-command", "ss",
            "--suite-xml", "suite.xml", "--test-mode", "--report-out", "rep.xml",
            "--keep", "--config-dir", "cfg", "--custom-args-file", "args.txt",
            "--keep-config"])
        self.assertEqual(rc, 5)
        for fragment in (["--workspace", str(Path("/ws"))], ["--source", "studio"],
                         ["--app", "app1", "--app", "app2"], ["--osgi-command", "ss"],
                         ["--suite-xml", "suite.xml"], ["--test-mode"],
                         ["--report-out", "rep.xml"], ["--keep"],
                         ["--config-dir", "cfg"], ["--custom-args-file", "args.txt"],
                         ["--keep-config"], ["--port", "9001"], ["--timeout", "42"]):
            for token in fragment:
                self.assertIn(token, argv)

    def test_engine_bw_dir_outside_home_uses_absolute_path(self):
        _rc, argv = self.run_engine([], bw_dir_value=Path("/elsewhere/bw"))
        idx = argv.index("--bw-home")
        self.assertEqual(argv[idx + 1], str(Path("/elsewhere/bw")))


class TestCommandWiringTest(unittest.TestCase):
    def run_test_cmd(self, extra, env=None):
        captured = {}

        def fake_run(**kwargs):
            captured.update(kwargs)
            return 3

        with mock.patch("palettekit.engine_test.run_test_command", fake_run):
            ctx = clean_env() if env is None else clean_env(**env)
            with ctx:
                rc, _out, _err = run_cli(["test", *extra])
        return rc, captured

    def test_test_command_defaults(self):
        rc, kw = self.run_test_cmd([])
        self.assertEqual(rc, 3)
        self.assertIsNone(kw["bw_home"])
        self.assertIsNone(kw["workspace"])
        self.assertEqual(kw["port"], 8090)
        self.assertFalse(kw["dry_run"])
        self.assertFalse(kw["generate_demo"])
        self.assertFalse(kw["force"])
        self.assertFalse(kw["demo_export"])
        self.assertIsNone(kw["demo_dir"])
        self.assertIsNone(kw["suite_xml"])
        self.assertIsNone(kw["report_out"])

    def test_test_command_all_options(self):
        rc, kw = self.run_test_cmd([
            "-d", "pal.yaml", "-o", "outd", "--bw-home", "/bw", "-w", "/ws",
            "--port", "1234", "--timeout", "9", "--suite-xml", "s.xml",
            "--report-out", "r.xml", "--dry-run", "--generate-demo",
            "--demo-dir", "demo", "--force", "--demo-export", "--bwdesign-timeout", "11"])
        self.assertEqual(rc, 3)
        self.assertEqual(kw["descriptor"], Path("pal.yaml"))
        self.assertEqual(kw["out"], Path("outd"))
        self.assertEqual(kw["bw_home"], Path("/bw"))
        self.assertEqual(kw["workspace"], Path("/ws"))
        self.assertEqual(kw["port"], 1234)
        self.assertEqual(kw["timeout"], 9)
        self.assertEqual(kw["suite_xml"], Path("s.xml"))
        self.assertEqual(kw["report_out"], Path("r.xml"))
        self.assertTrue(kw["dry_run"])
        self.assertTrue(kw["generate_demo"])
        self.assertEqual(kw["demo_dir"], Path("demo"))
        self.assertTrue(kw["force"])
        self.assertTrue(kw["demo_export"])
        self.assertEqual(kw["bwdesign_timeout"], 11)

    def test_test_command_bw_home_from_env(self):
        _rc, kw = self.run_test_cmd([], env={"BW_HOME": "/envbw"})
        self.assertEqual(kw["bw_home"], Path("/envbw"))


class UiMcpWiringTest(unittest.TestCase):
    def test_ui_command_calls_serve(self):
        with mock.patch("palettekit.ui.server.serve") as serve:
            rc, _out, _err = run_cli(["ui", "-d", "pal.yaml", "--host", "0.0.0.0",
                                      "--port", "9999", "--no-browser"])
        self.assertEqual(rc, 0)
        serve.assert_called_once_with("pal.yaml", host="0.0.0.0", port=9999, open_browser=False)

    def test_ui_command_default_opens_browser(self):
        with mock.patch("palettekit.ui.server.serve") as serve:
            run_cli(["ui"])
        self.assertTrue(serve.call_args.kwargs["open_browser"])

    def test_mcp_command_calls_serve(self):
        with mock.patch("palettekit.mcp_server.serve") as serve:
            rc, _out, _err = run_cli(["mcp", "-d", "pal.yaml", "--root", "/sandbox"])
        self.assertEqual(rc, 0)
        serve.assert_called_once_with("pal.yaml", "/sandbox")


class MainErrorHandlingTest(TempDescriptorTest):
    def test_palettekit_error_is_one_line_exit_1(self):
        with mock.patch.object(cli, "load", side_effect=PaletteKitError("bad palette")):
            rc, out, err = run_cli(["plan", "-d", "x.yaml"])
        self.assertEqual(rc, 1)
        self.assertEqual(err.strip(), "[palettekit] ERROR: bad palette")
        self.assertEqual(out, "")

    def test_called_process_error_with_list_cmd(self):
        exc = subprocess.CalledProcessError(3, ["java", "-jar", "x.jar"])
        with mock.patch.object(cli, "load", return_value=fake_descriptor(self.root)), \
                mock.patch.object(cli.buildmod, "build", side_effect=exc):
            rc, _out, err = run_cli(["build", "-d", "x.yaml", "--bw-home", "/bw", "--no-install"])
        self.assertEqual(rc, 1)
        self.assertIn("java exited with status 3", err)
        self.assertNotIn("Traceback", err)

    def test_called_process_error_with_string_and_empty_cmd(self):
        string_exc = subprocess.CalledProcessError(2, "bwdesign")
        err2 = io.StringIO()
        with mock.patch.object(cli, "load", side_effect=string_exc), redirect_stderr(err2):
            rc2 = cli.main(["plan", "-d", "x.yaml"])
        self.assertEqual(rc2, 1)
        self.assertIn("bwdesign exited with status 2", err2.getvalue())
        empty_exc = subprocess.CalledProcessError(9, [])
        err3 = io.StringIO()
        with mock.patch.object(cli, "load", side_effect=empty_exc), redirect_stderr(err3):
            rc3 = cli.main(["plan", "-d", "x.yaml"])
        self.assertEqual(rc3, 1)
        self.assertIn("exited with status 9", err3.getvalue())


class ArgparseFailureTest(unittest.TestCase):
    def test_unknown_command_exits_2_with_usage(self):
        code, _out, err = run_cli_system_exit(["frobnicate"])
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", err)

    def test_no_command_exits_2(self):
        code, _out, err = run_cli_system_exit([])
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_help_exits_0(self):
        code, out, _err = run_cli_system_exit(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("palettekit", out)

    def test_bad_int_option_exits_2(self):
        code, _out, err = run_cli_system_exit(["ui", "--port", "notanint"])
        self.assertEqual(code, 2)
        self.assertIn("invalid int value", err)

    def test_missing_bw_home_for_build_exits_with_hint(self):
        descriptor_path = Path(__file__).resolve().parents[1] / "examples" / "demo-tools" / "palette.yaml"
        with clean_env():
            code, _out, _err = run_cli_system_exit(["build", "-d", str(descriptor_path)])
        self.assertIn("--bw-home", str(code))


class EnvironmentIsolationTest(unittest.TestCase):
    def test_clean_env_strips_palettekit_vars(self):
        with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": "/x", "BW_HOME": "/y"}), \
                clean_env():
            self.assertNotIn("BW_HOME", os.environ)
            self.assertNotIn("PALETTEKIT_CACHE_DIR", os.environ)


if __name__ == "__main__":
    unittest.main()
