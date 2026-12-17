"""Signal-In (``signalin``) activity kind.

A Signal-In is generated exactly like a process starter event source,
except for its design-time registration: ``plugin.xml`` carries only
``type="Signalin"`` (no ``isEventSource``/``canCreateInstance``) and the
ecore ``dkactivityconfig`` activitytype is ``Signal-In``.
"""

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from palettekit.bwdesign import (
    DemoActivity,
    configure_process_text,
    console_commands,
    demo_app_from_descriptor,
)
from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors
from palettekit.plan import format_plan
from palettekit.render_model import build_render_model
from palettekit.runtime_templates import build_runtime_sources
from tests.bwenv import bw_home, javac_run, require_classes

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "signalin-activity" / "palette.yaml"


def _descriptor(kind: str, directory: Path, extra: str = "") -> Path:
    path = directory / "palette.yaml"
    path.write_text(
        "palette:\n  name: SignalTools\n  package: com.acme.bw.signaltools\n"
        "activities:\n  - name: SignalReceived\n"
        f"    kind: {kind}\n{extra}"
        "    output:\n      - { name: signalId, type: string }\n",
        encoding="utf-8")
    return path


class SignalinDescriptorTest(unittest.TestCase):
    def test_example_loads_as_signalin(self):
        descriptor = load(EXAMPLE)
        self.assertEqual(descriptor.palette.name, "SignalTools")
        self.assertEqual([a.kind for a in descriptor.activities], ["signalin"])
        self.assertEqual([f.name for f in descriptor.activities[0].output],
                         ["signalId", "payload"])
        self.assertEqual([p.name for p in descriptor.activities[0].properties],
                         ["signalName"])

    def test_aliases_normalize_to_signalin(self):
        for kind in ("signalin", "signal-in", "signal_in"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as td:
                descriptor = load(_descriptor(kind, Path(td)))
                self.assertEqual(descriptor.activities[0].kind, "signalin")

    def test_invalid_kind_keeps_error_style(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError) as ctx:
            load(_descriptor("signalinn", Path(td)))
        message = str(ctx.exception)
        self.assertIn("activity SignalReceived: kind must be one of", message)
        self.assertIn("'signalin'", message)

    def test_kind_present_in_json_schema(self):
        enum = descriptor_schema()["$defs"]["activity"]["properties"]["kind"]["enum"]
        self.assertIn("signalin", enum)
        self.assertIn("signal-in", enum)
        self.assertIn("signal_in", enum)
        for kind in ("signalin", "signal-in", "signal_in"):
            with self.subTest(kind=kind):
                data = {"palette": {"name": "X", "package": "com.acme.x"},
                        "activities": [{"name": "A", "kind": kind}]}
                self.assertEqual(semantic_errors(data), [])

    def test_runtime_template_signalin_is_a_builtin_variant(self):
        with tempfile.TemporaryDirectory() as td:
            path = _descriptor("signalin", Path(td),
                               extra="    runtimeTemplate: signalin\n")
            descriptor = load(path)
            self.assertEqual(descriptor.activities[0].runtime_template, "signalin")

    def test_plan_lists_signalin_as_event_source(self):
        plan = format_plan(load(EXAMPLE))
        self.assertIn("signalin", plan)
        self.assertIn("SignalReceived: signature, palette entry, SCR component, EventSource", plan)


class SignalinRuntimeTest(unittest.TestCase):
    def _sources(self, name: str, activity: str):
        descriptor = load(ROOT / "examples" / name / "palette.yaml")
        act = next(a for a in descriptor.activities if a.name == activity)
        rm = build_render_model(descriptor, activity=act)
        return {s.filename: s for s in build_runtime_sources(rm)}

    def test_signalin_runtime_matches_starter_shape(self):
        files = self._sources("signalin-activity", "SignalReceived")
        self.assertEqual(
            set(files),
            {"SignalReceivedXml.java", "SignalReceivedOutput.java",
             "SignalReceivedActivityBase.java", "SignalReceivedEventSource.java"})
        owned = [name for name, s in files.items() if s.user_owned]
        self.assertEqual(owned, ["SignalReceivedEventSource.java"])
        self.assertNotIn("SignalReceivedInput.java", files)

    def test_signalin_base_and_stub(self):
        files = self._sources("signalin-activity", "SignalReceived")
        base = files["SignalReceivedActivityBase.java"].render()
        self.assertIn(
            "public abstract class SignalReceivedActivityBase<N> extends EventSource<N>"
            " implements SIGNALTOOLSConstants", base)
        self.assertIn("protected final void emit(final SignalReceivedOutput output)", base)
        self.assertIn('b.startElement(ns, "SignalReceivedOutput", "ns0");', base)
        stub = files["SignalReceivedEventSource.java"].render()
        self.assertIn("class SignalReceivedEventSource<N> extends SignalReceivedActivityBase<N>", stub)
        self.assertIn("public SignalReceived activityConfig;", stub)
        self.assertIn("output.setSignalId(<String>)  (required)", stub)
        self.assertIn("emit(output);", stub)


class SignalinGeneratedTest(unittest.TestCase):
    def _generate(self, directory: Path) -> Path:
        descriptor = directory / "palette.yaml"
        descriptor.write_text(
            "palette:\n  name: SignalTools\n  package: com.acme.bw.signaltools\n"
            "activities:\n"
            "  - name: ReceiveEvent\n    kind: starter\n"
            "    output:\n      - { name: eventId, type: string }\n"
            "  - name: SignalReceived\n    kind: signalin\n"
            "    properties:\n      - { name: signalName, label: Signal Name, default: orders }\n"
            "    output:\n      - { name: signalId, type: string }\n"
            "      - { name: payload, type: string }\n",
            encoding="utf-8")
        out = directory / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            code = cli_main(["generate", "-d", str(descriptor), "-o", str(out)])
        self.assertEqual(code, 0)
        return out / "workspace"

    def _find(self, workspace: Path, needle: str, suffix: str, path_part: str = "") -> str:
        hits = [p for p in workspace.rglob(f"*{suffix}")
                if path_part in p.as_posix()
                and needle in p.read_text(errors="replace")]
        self.assertEqual(len(hits), 1, f"expected one {suffix} containing {needle!r}")
        return hits[0].read_text(errors="replace")

    def test_plugin_xml_signalin_has_no_starter_attrs(self):
        import re

        def activity_block(text: str, activity_id: str) -> str:
            match = re.search(
                rf'<activityType\s+activityTypeID="{re.escape(activity_id)}".*?</activityType>',
                text, re.DOTALL)
            self.assertIsNotNone(match, activity_id)
            return match.group(0)

        with tempfile.TemporaryDirectory() as td:
            workspace = self._generate(Path(td))
            plugin_xml = self._find(workspace, 'activityTypeID="bw.signaltools.signalreceived"',
                                   "plugin.xml", ".design")
            signalin = activity_block(plugin_xml, "bw.signaltools.signalreceived")
            self.assertIn('type="Signalin"', signalin)
            self.assertNotIn("isEventSource", signalin)
            self.assertNotIn("canCreateInstance", signalin)
            starter = activity_block(plugin_xml, "bw.signaltools.receiveevent")
            self.assertIn('type="Starter"', starter)
            self.assertIn('isEventSource="true"', starter)
            self.assertIn('canCreateInstance="true"', starter)

    def test_ecore_activitytype(self):
        with tempfile.TemporaryDirectory() as td:
            workspace = self._generate(Path(td))
            ecore = self._find(workspace, 'value="Signal-In"', ".ecore")
            self.assertIn('<details key="activitytype" value="Signal-In"/>', ecore)
            starter_ecore = self._find(workspace, 'value="Process Starter"', ".ecore")
            self.assertIn('<details key="activitytype" value="Process Starter"/>', starter_ecore)

    def test_example_generates_expected_files(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            (work / "palette.yaml").write_text(EXAMPLE.read_text(encoding="utf-8"),
                                                encoding="utf-8")
            out = work / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli_main(["generate", "-d", str(work / "palette.yaml"),
                                 "-o", str(out)])
            self.assertEqual(code, 0)
            workspace = out / "workspace"
            self.assertTrue(list(workspace.rglob("SignalReceivedEventSource.java")))
            self.assertTrue(list(workspace.rglob("SignalReceivedActivityBase.java")))
            self.assertTrue((work / "logic" / "SignalReceivedEventSource.java").is_file())


class SignalinBwdesignTest(unittest.TestCase):
    def test_signalin_is_not_the_process_starter(self):
        # A Signal-In is not a process starter: BW requires a real starter
        # (Timer here) in front of it, linked into the Signal-In activity.
        activity = DemoActivity(name="SignalReceived", type_id="bw.signaltools.signalreceived",
                                kind="signalin")
        self.assertFalse(activity.is_starter)
        app_activities = (activity, DemoActivity(name="Log", type_id="bw.generalactivities.log",
                                                  kind="sync"))
        from palettekit.bwdesign import DemoApp
        commands = console_commands(DemoApp(name="Demo", activities=app_activities))
        self.assertIn("system:createActivity Demo demo.MainProcess "
                      "bw.generalactivities.timer", commands)
        self.assertLess(
            next(i for i, c in enumerate(commands) if "bw.generalactivities.timer" in c),
            next(i for i, c in enumerate(commands) if "signalreceived" in c))
        self.assertIn("system:linkActivity -c Demo demo.MainProcess "
                      "Timer SignalReceived", commands)
        self.assertIn("system:linkActivity -c Demo demo.MainProcess "
                      "SignalReceived Log", commands)

    def test_example_demo_process_is_runnable_shape(self):
        # The generated demo for the signalin example must carry the full
        # Conversation wiring the BW 6.13 compiler/runtime need (set,
        # Key property definition and alias), not only the correlation
        # element: without the set the engine faults with
        # "Parameter 'uri' cannot be null" at the Signal-In task.
        from tests.test_bwdesign import _bwp_text

        app = demo_app_from_descriptor(load(EXAMPLE))
        self.assertEqual([a.kind for a in app.activities], ["signalin"])
        text = _bwp_text("SignalReceived", "bw.signaltools.signalreceived",
                         value_attrs="", signalin=True)
        configured = configure_process_text(text, app)
        self.assertIn('scalable="false"', configured)
        self.assertIn('set="Conversation"', configured)
        self.assertIn("<bpws:correlationSets", configured)
        self.assertIn('properties="pfx:Key"', configured)
        self.assertIn('<vprop:property name="Key" type="xsd:string"/>', configured)
        self.assertIn('element="signalreceivedout:SignalReceivedOutput"', configured)
        self.assertIn('SignalName="order-received"', configured)


class SignalinDemoLogicTest(unittest.TestCase):
    """The example's hand-written logic actually emits (demo, not a stub)."""

    def test_example_logic_emits_demo_signal_from_daemon_thread(self):
        logic = (EXAMPLE.parent / "logic" / "SignalReceivedEventSource.java").read_text(
            encoding="utf-8")
        self.assertNotIn("TODO: implement the trigger", logic)
        self.assertIn("setDaemon(true)", logic)
        self.assertIn("isStarted()", logic)
        self.assertIn('output.setSignalId("demo-signal-1")', logic)
        self.assertIn("activityConfig.getSignalName()", logic)
        self.assertIn("signal emitted", logic)
        self.assertIn("3000", logic)
        self.assertIn("10000", logic)
        self.assertIn("protected void onStop()", logic)
        self.assertIn("interrupt()", logic)


class SignalinCompileTest(unittest.TestCase):
    """The generated Signal-In sources (stub included) compile against BW."""

    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_signalin_sources_compile(self):
        classpath = require_classes(self, (
            "com.tibco.bw.runtime.ActivityLifecycleFault",
            "com.tibco.bw.runtime.EventSource",
            "org.genxdm.Model",
            "org.genxdm.ProcessingContext",
            "org.genxdm.io.FragmentBuilder",
        ))
        descriptor = load(EXAMPLE)
        rm = build_render_model(descriptor, activity=descriptor.activities[0])
        files = {s.filename: s for s in build_runtime_sources(rm)}
        model_pkg = "com.acme.bw.signaltools.palette.signaltools.model.signaltools"
        runtime_pkg = "com.acme.bw.signaltools.palette.signaltools.runtime"
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = tmp / "src"
            src.mkdir()
            for filename, source in files.items():
                (src / filename).write_text(source.render(), encoding="utf-8")
            (src / "SignalReceived.java").write_text(
                f"package {model_pkg};\npublic class SignalReceived {{ }}\n", encoding="utf-8")
            (src / "SIGNALTOOLSConstants.java").write_text(
                f"package {runtime_pkg};\npublic interface SIGNALTOOLSConstants {{ }}\n",
                encoding="utf-8")
            out = tmp / "out"
            out.mkdir()
            proc = javac_run(out, classpath, sorted(src.glob("*.java")))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_example_logic_compiles_with_bw_javac(self):
        # Render a temp copy of the example (its logic/ is user-owned and
        # copied, never regenerated) and compile the runtime bundle sources
        # - including the demo EventSource - with BW's own javac. BW 6.13
        # class files need that JDK; a javac 11 on PATH cannot read them.
        import os

        from palettekit.build import _find_jre_bin

        classpath = require_classes(self, (
            "com.tibco.bw.runtime.ActivityLifecycleFault",
            "com.tibco.bw.runtime.EventSource",
            "com.tibco.bw.runtime.annotation.Property",
            "org.genxdm.Model",
            "org.genxdm.ProcessingContext",
            "org.genxdm.io.FragmentBuilder",
        ))
        javac = _find_jre_bin(bw_home(), "javac")
        self.assertTrue(javac.is_file(), javac)
        model_pkg = ("com.acme.bw.signaltools.palette.signaltools.model"
                     ".signaltools")
        runtime_pkg = ("com.acme.bw.signaltools.palette.signaltools.runtime")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            work = tmp / "signalin-activity"
            shutil.copytree(EXAMPLE.parent, work)
            out_dir = tmp / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli_main(["generate", "-d", str(work / "palette.yaml"),
                                 "-o", str(out_dir)])
            self.assertEqual(code, 0)
            workspace = out_dir / "workspace"
            src = tmp / "src"
            src.mkdir()
            for name in ("SignalReceivedXml.java", "SignalReceivedOutput.java",
                         "SignalReceivedActivityBase.java",
                         "SignalReceivedEventSource.java"):
                hits = [p for p in workspace.rglob(name) if ".runtime" in p.as_posix()]
                self.assertEqual(len(hits), 1, name)
                (src / name).write_text(hits[0].read_text(encoding="utf-8"),
                                        encoding="utf-8")
            (src / "SignalReceived.java").write_text(
                f"package {model_pkg};\n"
                "public class SignalReceived {\n"
                "    public String getSignalName() { return \"\"; }\n}\n",
                encoding="utf-8")
            (src / "SIGNALTOOLSConstants.java").write_text(
                f"package {runtime_pkg};\npublic interface SIGNALTOOLSConstants {{ }}\n",
                encoding="utf-8")
            compiled = tmp / "compiled"
            compiled.mkdir()

            def quote(value) -> str:
                return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

            lines = ["-d", quote(compiled), "-cp",
                     quote(os.pathsep.join(classpath))]
            lines += [quote(p) for p in sorted(src.glob("*.java"))]
            argfile = tmp / "javac.args"
            argfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
            proc = subprocess.run([str(javac), f"@{argfile}"],
                                  capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class SignalinUiTest(unittest.TestCase):
    def test_designer_lists_signalin_kind(self):
        static = ROOT / "palettekit" / "ui" / "static"
        self.assertIn("'signalin'", (static / "form.js").read_text(encoding="utf-8"))
        self.assertIn("signalin", (static / "tree.js").read_text(encoding="utf-8"))
        self.assertIn("signalin", (static / "preview.js").read_text(encoding="utf-8"))
        self.assertIn("signalin", (static / "app.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
