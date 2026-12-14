"""Tests for driving BW's headless design console (bwdesign)."""

import io
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from palettekit.bwdesign import (
    DemoActivity,
    DemoApp,
    activity_type_id,
    console_commands,
    console_script,
    console_value,
    demo_app_from_descriptor,
    error_lines,
    find_bwdesign,
    materialize_demo_app,
    micro_version,
    palette_link_for,
    run_console,
    sample_value,
    strip_ansi,
)
from palettekit.descriptor import Activity, Descriptor, Field, Palette, Property


def _descriptor(activities: list[Activity]) -> Descriptor:
    return Descriptor(
        palette=Palette(
            name="AcmeConnect",
            display_name="ACME Connect",
            package="com.acme.bw.connect",
            namespace="http://ns.acme.com/bw/palette/connect",
            version="1.2.3",
            provider="ACME Corp",
        ),
        activities=activities,
    )


def _write_executable(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


class ActivityIdTest(unittest.TestCase):
    def test_type_id_matches_generated_plugin(self):
        self.assertEqual(activity_type_id("AcmeConnect", "LookupCustomer"),
                         "bw.acmeconnect.lookupcustomer")

    def test_micro_version(self):
        self.assertEqual(micro_version("1"), "1.0.0")
        self.assertEqual(micro_version("2.5"), "2.5.0")
        self.assertEqual(micro_version("1.2.3.qualifier"), "1.2.3")

    def test_sample_value_uses_default_then_type(self):
        self.assertEqual(sample_value("int", ""), "1")
        self.assertEqual(sample_value("string", "custom"), "custom")
        self.assertEqual(sample_value("boolean"), "true")

    def test_console_value_quotes_spaces_and_quotes(self):
        self.assertEqual(console_value("plain"), "plain")
        self.assertEqual(console_value("two words"), '"two words"')
        self.assertEqual(console_value('say "hi"'), '"say \\"hi\\""')

    def test_strip_ansi_and_error_lines(self):
        text = "\x1b[1m[ERROR]boom\x1b[m\nok\n[ERROR] second "
        self.assertEqual(strip_ansi(text), "[ERROR]boom\nok\n[ERROR] second ")
        self.assertEqual(error_lines(text), ("[ERROR]boom", "[ERROR] second"))


class DescriptorMetadataTest(unittest.TestCase):
    def test_demo_app_from_descriptor(self):
        descriptor = _descriptor([
            Activity(
                name="ReceiveEvent", kind="starter",
                properties=[Property(name="topic", label="Topic", default="demo")],
            ),
            Activity(
                name="TransformOrder", kind="sync",
                properties=[Property(name="strictMode", label="Strict", type="boolean",
                                      default="true")],
                input=[
                    Field(name="orderId", type="string"),
                    Field(name="items", type="array", item_name="item"),
                    Field(name="note", type="string", default="hello"),
                ],
                output=[Field(name="orderId", type="string")],
            ),
        ])
        app = demo_app_from_descriptor(descriptor)
        self.assertEqual(app.name, "AcmeConnectDemo")
        self.assertEqual(app.application, "AcmeConnectDemo.application")
        self.assertEqual(app.process_qname, "acmeconnectdemo.MainProcess")
        self.assertEqual(app.version, "1.2.3")
        self.assertEqual([a.type_id for a in app.activities],
                         ["bw.acmeconnect.receiveevent", "bw.acmeconnect.transformorder"])
        self.assertEqual(app.activities[0].properties, (("topic", "demo"),))
        # composite inputs are skipped: the console cannot fill them from one value
        self.assertEqual(app.activities[1].inputs,
                         (("orderId", "value"), ("note", "hello")))
        self.assertEqual(app.activities[1].outputs, ("orderId",))


class ConsoleCommandsTest(unittest.TestCase):
    def _app(self, *activities: DemoActivity, **kwargs) -> DemoApp:
        return DemoApp(name="DemoApp", activities=tuple(activities), **kwargs)

    def test_sync_activity_gets_timer_starter_and_link(self):
        app = self._app(DemoActivity(
            name="TransformOrder", type_id="bw.acmeconnect.transformorder",
            properties=(("strictMode", "false"),),
            inputs=(("orderId", "ORD 1"),),
        ))
        commands = console_commands(app, tests=False)
        self.assertEqual(commands[0],
                         "system:createBWApplicationModule DemoApp MainProcess 1.0.0")
        self.assertIn("system:createActivity DemoApp demoapp.MainProcess "
                      "bw.generalactivities.timer", commands)
        self.assertIn("system:createActivity DemoApp demoapp.MainProcess "
                      "bw.acmeconnect.transformorder", commands)
        self.assertIn("system:linkActivity -c DemoApp demoapp.MainProcess "
                      "Timer TransformOrder", commands)
        self.assertIn('system:configureActivity -v DemoApp demoapp.MainProcess '
                      'TransformOrder strictMode false', commands)
        self.assertIn('system:configureActivity -nv DemoApp demoapp.MainProcess '
                      'TransformOrder orderId "ORD 1"', commands)

    def test_starter_is_used_instead_of_timer(self):
        app = self._app(
            DemoActivity(name="TransformOrder", type_id="bw.acmeconnect.transformorder"),
            DemoActivity(name="ReceiveEvent", type_id="bw.acmeconnect.receiveevent",
                         kind="starter"),
        )
        commands = console_commands(app, tests=False)
        self.assertNotIn("system:createActivity DemoApp demoapp.MainProcess "
                         "bw.generalactivities.timer", commands)
        # the starter is created first even when it is listed later
        self.assertLess(commands.index(
            "system:createActivity DemoApp demoapp.MainProcess bw.acmeconnect.receiveevent"),
            commands.index(
                "system:createActivity DemoApp demoapp.MainProcess bw.acmeconnect.transformorder"))
        self.assertIn("system:linkActivity -c DemoApp demoapp.MainProcess "
                      "ReceiveEvent TransformOrder", commands)

    def test_test_artifacts_and_assertions(self):
        app = self._app(
            DemoActivity(name="ReceiveEvent", type_id="bw.acmeconnect.receiveevent",
                         kind="starter", test_input=True),
            DemoActivity(name="TransformOrder", type_id="bw.acmeconnect.transformorder",
                         test_assertions=("TransformOrder",)),
        )
        commands = console_commands(app)
        self.assertIn("createTestFolder DemoApp", commands)
        self.assertIn("createTestSuite DemoApp DemoApp/Tests MainProcessTests.bwts", commands)
        self.assertIn('createTestFile -process DemoApp demoapp MainProcess.bwt '
                      '"demoapp.MainProcess"', commands)
        self.assertIn("addInput DemoApp MainProcess.bwt demoapp.MainProcess ReceiveEvent",
                      commands)
        self.assertIn('addAssertion -process DemoApp demoapp MainProcess.bwt '
                      '"demoapp.MainProcess" TransformOrder activity', commands)

    def test_test_input_and_assertions_are_opt_in(self):
        app = self._app(DemoActivity(
            name="ReceiveEvent", type_id="bw.acmeconnect.receiveevent", kind="starter"))
        commands = console_commands(app)
        self.assertFalse(any(c.startswith("addInput") for c in commands))
        self.assertFalse(any(c.startswith("addAssertion") for c in commands))

    def test_test_artifacts_can_be_disabled(self):
        app = self._app(DemoActivity(name="A", type_id="bw.x.a"), create_tests=False)
        self.assertFalse(any(c.startswith("createTest") for c in console_commands(app)))
        self.assertTrue(any(c.startswith("createTest")
                            for c in console_commands(app, tests=True)))

    def test_validate_and_export(self):
        app = self._app(DemoActivity(name="A", type_id="bw.x.a"))
        commands = console_commands(app, tests=False, validate=True,
                                   export_to=Path("/tmp/out dir"))
        self.assertIn("system:validate DemoApp", commands)
        self.assertIn('system:export -e DemoApp.application "/tmp/out dir"', commands)

    def test_console_script_ends_with_exit(self):
        self.assertEqual(console_script(["a", "b"]), "a\nb\nexit\n")
        self.assertEqual(console_script(["a", "exit"]), "a\nexit\n")
        self.assertEqual(console_script([]), "exit\n")


class DiscoveryTest(unittest.TestCase):
    def test_find_bwdesign_in_product_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = _write_executable(root / "bw" / "6.12" / "bin" / "bwdesign", "exit 0\n")
            self.assertEqual(find_bwdesign(root), exe)

    def test_find_bwdesign_at_home_bin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = _write_executable(root / "bin" / "bwdesign", "exit 0\n")
            self.assertEqual(find_bwdesign(root), exe)

    def test_find_bwdesign_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(find_bwdesign(Path(tmp)))

    def test_palette_link_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bw = root / "bw" / "6.12"
            (bw / "system").mkdir(parents=True)
            links = bw / "ext" / "palettes"
            links.mkdir(parents=True)
            link = links / "com.acme.bw.connect.acmeconnect.link"
            link.write_text("name=ACME Connect\nlocation=file:/tmp/palette/\n")
            self.assertEqual(palette_link_for(root, "AcmeConnect"), link)
            self.assertIsNone(palette_link_for(root, "NotThere"))


@unittest.skipIf(os.name == "nt", "fake bwdesign uses a POSIX shell script")
class RunConsoleTest(unittest.TestCase):
    def test_runs_commands_and_keeps_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(
                root / "bin" / "bwdesign",
                "while IFS= read -r line; do echo \"CMD:$line\"; done\n")
            workspace = root / "ws"
            result = run_console(bwdesign, ["system:create application A M"], workspace,
                                 timeout=30)
            self.assertTrue(result.ok, result)
            self.assertIn("CMD:system:create application A M", result.output)
            self.assertIn("CMD:exit", result.output)
            self.assertTrue((workspace / "bwdesign-commands.txt").is_file())
            self.assertTrue((workspace / "bwdesign-console.log").is_file())

    def test_console_errors_make_the_result_not_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign", "echo '[ERROR] boom'\n")
            result = run_console(bwdesign, ["x"], root / "ws", timeout=30)
            self.assertFalse(result.ok)
            self.assertEqual(result.errors, ("[ERROR] boom",))

    def test_timeout_kills_the_console(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(root / "bin" / "bwdesign", "exec sleep 30\n")
            started = time.monotonic()
            result = run_console(bwdesign, ["x"], root / "ws", timeout=0.5)
            self.assertTrue(result.timed_out)
            self.assertLess(time.monotonic() - started, 10)

    def test_materialize_copies_workspace_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bwdesign = _write_executable(
                root / "bin" / "bwdesign",
                'data=""\n'
                'while [ $# -gt 0 ]; do\n'
                '  case "$1" in\n'
                '    -data) data="$2"; shift 2;;\n'
                '    *) shift;;\n'
                '  esac\n'
                'done\n'
                'cat >/dev/null\n'
                'mkdir -p "$data/DemoApp/Tests" "$data/DemoApp.application"\n'
                'echo "created"\n')
            app = DemoApp(name="DemoApp", activities=(
                DemoActivity(name="A", type_id="bw.x.a"),))
            destination = root / "demo"
            build = materialize_demo_app(app, root / "ws", bwdesign,
                                         destination=destination, timeout=30)
            self.assertTrue(build.ok, build)
            self.assertTrue((destination / "DemoApp" / "Tests").is_dir())
            self.assertTrue((destination / "DemoApp.application").is_dir())


class CliOptionsTest(unittest.TestCase):
    def test_test_command_accepts_bwdesign_options(self):
        from palettekit.cli import build_parser
        args = build_parser().parse_args([
            "test", "--generate-demo", "--demo-export", "--bwdesign-timeout", "42",
            "--demo-dir", "my-demo",
        ])
        self.assertTrue(args.generate_demo)
        self.assertTrue(args.demo_export)
        self.assertEqual(args.bwdesign_timeout, 42)
        self.assertEqual(args.demo_dir, "my-demo")


class EngineTestIntegrationTest(unittest.TestCase):
    def _write_descriptor(self, root: Path, demo: bool = False) -> Path:
        demo_line = "demo:\n  appDir: bwapp\n" if demo else ""
        path = root / "palette.yaml"
        path.write_text(
            "palette:\n"
            "  name: DemoTools\n"
            "  package: com.acme.bw.demotools\n"
            "  version: 1.0.0\n"
            f"{demo_line}"
            "activities:\n"
            "  - name: PriceOrder\n"
            "    input:\n"
            "      - { name: orderId, type: string }\n",
            encoding="utf-8")
        return path

    def _write_demo_projects(self, root: Path) -> None:
        demo = root / "bwapp"
        module = demo / "PriceOrderDemo"
        application = demo / "PriceOrderDemo.application"
        for project, header in (
            (module, "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n"),
            (application, "TIBCO-BW-Application: META-INF/TIBCO.xml\n"),
        ):
            (project / "META-INF").mkdir(parents=True)
            (project / "META-INF" / "MANIFEST.MF").write_text(
                "Manifest-Version: 1.0\n"
                f"Bundle-SymbolicName: {project.name}\n"
                "Bundle-Version: 1.0.0.qualifier\n" + header)

    def test_missing_demo_dir_falls_back_to_message(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None)
            self.assertEqual(rc, 2)
            self.assertIn("demo.appDir", out.getvalue())

    def test_generate_demo_dry_run_prints_console_commands_without_bw(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None, generate_demo=True, dry_run=True)
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("system:createBWApplicationModule DemoToolsDemo", text)
            self.assertIn("bw.demotools.priceorder", text)
            self.assertIn("createTestFile", text)

    def test_generate_demo_without_bw_fails_clearly(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            descriptor = self._write_descriptor(Path(tmp))
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=Path(tmp) / "build",
                                      bw_home=None, generate_demo=True)
            self.assertEqual(rc, 2)
            self.assertIn("--generate-demo needs a BW installation", out.getvalue())

    def test_existing_demo_without_bw_prints_instructions(self):
        from palettekit.engine_test import run_test_command
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = self._write_descriptor(root, demo=True)
            self._write_demo_projects(root)
            out = io.StringIO()
            with redirect_stdout(out):
                rc = run_test_command(descriptor=descriptor, out=root / "build",
                                      bw_home=None)
            self.assertEqual(rc, 0)
            self.assertIn("headless engine is not available", out.getvalue())


if __name__ == "__main__":
    unittest.main()
