"""Custom property tabs (``customTabs``): hand-written section classes.

An activity may declare extra property tabs. PaletteKit generates a
user-owned ``logic/design/<Activity><Tab>Section.java`` skeleton once
(never overwritten, package line kept in sync), copies it into the design
bundle, and registers it in ``plugin.xml``. Properties bound to a custom
tab are model attributes only: no generated control is emitted for them.
"""

import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from palettekit.build import _find_jre_bin
from palettekit.cli import _fingerprint
from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors, unknown_keys
from palettekit.docgen import render_docs
from palettekit.generator import render
from palettekit.plan import format_plan
from tests.bwenv import bw_home, require_classes

ROOT = Path(__file__).resolve().parent.parent

DESCRIPTOR = """palette:
  name: DiagTools
  displayName: Diag Tools
  package: com.example.diagtools
  namespace: http://ns.example.com/bw/palette/diagtools
  version: 1.0.0
  provider: Example

activities:
  - name: Probe
    description: Probes a target.
    kind: sync
    customTabs:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }
    properties:
      - { name: route, label: Route, default: main }
      - { name: debugLevel, label: Debug Level, default: INFO, tab: Diagnostics }
      - { name: traceFile, label: Trace File, tab: Diagnostics }
      - { name: auditTrail, label: Audit Trail, tab: Audit, default: "on" }
    input:
      - { name: ping, type: string }
    output:
      - { name: pong, type: string }
"""


def _write(tmp: Path, text: str = DESCRIPTOR) -> Path:
    path = tmp / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _load(tmp: Path, text: str = DESCRIPTOR):
    return load(_write(tmp, text))


def _built_file(workspace: Path, name: str) -> Path:
    hits = list(workspace.rglob(name))
    assert hits, f"no built {name} under {workspace}"
    return hits[0]


def _design_file(workspace: Path, name: str) -> Path:
    # rglob order is platform dependent; plugin.xml/plugin.properties exist in
    # several bundles, so select the design bundle explicitly.
    hits = sorted(h for h in workspace.rglob(name)
                  if any(part.endswith(".design") for part in h.relative_to(workspace).parts))
    assert hits, f"no built {name} in a design bundle under {workspace}"
    return hits[0]


class CustomTabDescriptorTest(unittest.TestCase):
    def test_valid_descriptor_parses_tabs_and_defaults_label(self):
        with tempfile.TemporaryDirectory() as td:
            activity = _load(Path(td)).activities[0]
            self.assertEqual([(t.name, t.label) for t in activity.custom_tabs],
                             [("Diagnostics", "Diagnostics"), ("Audit", "Audit")])
            self.assertEqual([p.name for p in activity.general_properties], ["route"])
            self.assertEqual([p.name for p in activity.advanced_properties], [])
            self.assertEqual(
                [p.name for p in activity.properties if p.tab == "Diagnostics"],
                ["debugLevel", "traceFile"])

    def test_reserved_tab_names_are_rejected(self):
        for name in ("General", "Advanced", "Input", "Output", "general", "ADVANCED"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace(
                    "- { name: Diagnostics, label: Diagnostics }",
                    f"- {{ name: {name} }}")
                with self.assertRaisesRegex(ValueError, "reserved"):
                    _load(Path(td), text)

    def test_duplicate_tab_names_are_rejected(self):
        for second in ("Diagnostics", "diagnostics"):
            with self.subTest(second=second), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace("- { name: Audit }", f"- {{ name: {second} }}")
                with self.assertRaisesRegex(ValueError, "duplicate custom tab"):
                    _load(Path(td), text)

    def test_invalid_tab_name_is_rejected(self):
        for name in ("My Tab", "9Tab"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace(
                    "- { name: Diagnostics, label: Diagnostics }",
                    f"- {{ name: \"{name}\" }}")
                with self.assertRaisesRegex(ValueError, "identifier"):
                    _load(Path(td), text)

    def test_malformed_custom_tabs_are_rejected(self):
        cases = [
            ("not a list", "    customTabs: Diagnostics\n"),
            ("entry is not a mapping", "    customTabs: [Diagnostics]\n"),
            ("missing name", "    customTabs: [{ label: Diagnostics }]\n"),
            ("unknown key", "    customTabs: [{ name: Diagnostics, colour: red }]\n"),
            ("empty label", "    customTabs: [{ name: Diagnostics, label: '' }]\n"),
            ("non-string label", "    customTabs: [{ name: Diagnostics, label: 3 }]\n"),
        ]
        for label_text, replacement in cases:
            with self.subTest(case=label_text), tempfile.TemporaryDirectory() as td:
                lines = DESCRIPTOR.splitlines(keepends=True)
                start = next(i for i, line in enumerate(lines) if "customTabs:" in line)
                kept = lines[:start] + [replacement] + lines[start + 3:]
                with self.assertRaises(ValueError):
                    _load(Path(td), "".join(kept))

    def test_property_with_unknown_tab_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace("tab: Diagnostics", "tab: Nope", 1)
            with self.assertRaisesRegex(ValueError, "tab 'Nope'"):
                _load(Path(td), text)

    def test_rule_on_a_custom_tab_property_is_rejected(self):
        # The user's section owns the control, so a generated conditional
        # rule would be silently ignored; reject it at load time instead.
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace(
                "- { name: traceFile, label: Trace File, tab: Diagnostics }",
                "- name: traceFile\n        label: Trace File\n        tab: Diagnostics\n"
                "        visibleWhen: { field: debugLevel, equals: DEBUG }")
            with self.assertRaisesRegex(ValueError, "custom tab"):
                _load(Path(td), text)

    def test_schema_covers_custom_tabs(self):
        schema = descriptor_schema()
        activity = schema["$defs"]["activity"]["properties"]
        self.assertIn("customTabs", activity)
        tab_def = schema["$defs"]["customTab"]
        self.assertEqual(tab_def["required"], ["name"])
        self.assertEqual(sorted(tab_def["properties"]), ["label", "name"])
        # property tab is a free identifier now (general/advanced/custom)
        self.assertNotIn("enum", schema["$defs"]["property"]["properties"]["tab"])
        data = {"palette": {"name": "X", "package": "com.example.x"},
                "activities": [{"name": "A",
                                "customTabs": [{"name": "Diagnostics"}],
                                "properties": [{"name": "p", "tab": "Diagnostics"}]}]}
        self.assertEqual(semantic_errors(data), [])
        self.assertEqual(unknown_keys(data), [])


class CustomTabGenerationTest(unittest.TestCase):
    def _render(self, tmp: Path, text: str = DESCRIPTOR):
        descriptor = _load(tmp, text)
        workspace = tmp / "build" / "ws"
        render(descriptor, workspace)
        return descriptor, workspace

    def test_stub_created_once_under_logic_design(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._render(tmp)
            for tab in ("Diagnostics", "Audit"):
                stub = tmp / "logic" / "design" / f"Probe{tab}Section.java"
                self.assertTrue(stub.is_file(), stub)
                text = stub.read_text(encoding="utf-8")
                self.assertIn(
                    "package com.example.diagtools.palette.diagtools.design.probe;", text)
                self.assertIn("extends AbstractBWTransactionalSection", text)
                self.assertIn("return Probe.class;", text)
                self.assertIn("protected void initBindings()", text)
                self.assertIn("BWFieldFactory.getInstance().createComposite(root, 2)", text)

    def test_stub_example_is_commented_and_binds_first_tab_property(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._render(tmp)
            text = (tmp / "logic" / "design" / "ProbeDiagnosticsSection.java").read_text(
                encoding="utf-8")
            commented = [line for line in text.splitlines()
                         if line.lstrip().startswith("//")]
            self.assertTrue(any("createTextBox" in line for line in commented))
            self.assertTrue(any("debugLevel" in line for line in commented))
            self.assertTrue(any("getProbe_DebugLevel" in line for line in commented))
            # nothing but comments creates the example control
            live = [line for line in text.splitlines()
                    if not line.lstrip().startswith("//")]
            self.assertFalse(any("createTextBox" in line for line in live))

    def test_custom_properties_are_model_only_no_generated_control(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = self._render(tmp)
            general = _built_file(workspace, "ProbeGeneralSection.java").read_text(
                encoding="utf-8")
            # Probe declares no advanced properties, so no Advanced section
            # class is generated at all (see tests/test_advanced_tab.py).
            self.assertEqual(list(workspace.rglob("ProbeAdvancedSection.java")), [])
            self.assertNotIn("debugLevel", general)
            self.assertNotIn("traceFile", general)
            self.assertNotIn("auditTrail", general)
            ecore = _built_file(workspace, "diagtools.activity.ecore").read_text(
                encoding="utf-8")
            self.assertIn('name="DebugLevel"', ecore)
            self.assertIn('defaultValueLiteral="INFO"', ecore)
            self.assertIn('key="sectionName" value="Diagnostics"', ecore)
            genmodel = _built_file(workspace, "diagtools.activity.genmodel").read_text(
                encoding="utf-8")
            self.assertIn("#//Probe/DebugLevel", genmodel)

    def test_stub_copied_into_design_bundle_not_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = self._render(tmp)
            built = _built_file(workspace, "ProbeDiagnosticsSection.java")
            rel = built.relative_to(workspace)
            self.assertIn(".design", rel.parts[0])
            self.assertIn("design", built.as_posix())
            runtime_hits = [p for p in workspace.rglob("ProbeDiagnosticsSection.java")
                            if ".runtime" in p.as_posix()]
            self.assertEqual(runtime_hits, [])

    def test_stub_is_never_overwritten_and_package_line_is_normalised(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._render(tmp)
            stub = tmp / "logic" / "design" / "ProbeDiagnosticsSection.java"
            mine = stub.read_text(encoding="utf-8").replace(
                "package com.example.diagtools.palette.diagtools.design.probe;",
                "package wrong.pkg;")
            mine += "\n// MINE\n"
            stub.write_text(mine, encoding="utf-8")

            _, workspace = self._render(tmp)
            self.assertEqual(stub.read_text(encoding="utf-8"), mine)
            built = _built_file(workspace, "ProbeDiagnosticsSection.java").read_text(
                encoding="utf-8")
            self.assertIn(
                "package com.example.diagtools.palette.diagtools.design.probe;", built)
            self.assertIn("// MINE", built)
            self.assertNotIn("wrong.pkg", built)

    def test_plugin_xml_registers_tabs_in_declaration_order(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = self._render(tmp)
            plugin_xml = _design_file(workspace, "plugin.xml").read_text(encoding="utf-8")
            root = ET.fromstring(plugin_xml)
            sections = [e for e in root.iter("propertySection")]
            ids = [e.get("id") for e in sections]
            # Probe has no advanced properties, so no Advanced section is
            # registered; the custom tabs follow General directly.
            self.assertEqual(ids, [
                "bw.diagtools.probe.general",
                "bw.diagtools.probe.diagnostics",
                "bw.diagtools.probe.audit",
            ])
            diag = sections[1]
            cls = ("com.example.diagtools.palette.diagtools.design.probe."
                   "ProbeDiagnosticsSection")
            self.assertEqual(diag.get("class"), cls)
            self.assertEqual(diag.get("filter"), cls)
            self.assertEqual(diag.get("tab"), "bw.diagtools.probe.diagnostics")
            tabs = {e.get("id"): e.get("label") for e in root.iter("propertyTab")}
            self.assertEqual(tabs["bw.diagtools.probe.diagnostics"],
                             "%bw.diagtools.probe.diagnostics")
            self.assertEqual(tabs["bw.diagtools.probe.audit"],
                             "%bw.diagtools.probe.audit")
            properties = _design_file(workspace, "plugin.properties").read_text(
                encoding="utf-8")
            self.assertIn("bw.diagtools.probe.diagnostics = Diagnostics", properties)
            self.assertIn("bw.diagtools.probe.audit = Audit", properties)

    def test_custom_tabs_precede_input_output_editors_when_dynamic(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            text = DESCRIPTOR.replace("    kind: sync\n", "    kind: sync\n    schema: dynamic\n")
            _, workspace = self._render(tmp, text)
            plugin_xml = _design_file(workspace, "plugin.xml").read_text(encoding="utf-8")
            ET.fromstring(plugin_xml)
            order = [plugin_xml.index(needle) for needle in (
                'id="bw.diagtools.probe.diagnostics"',
                'id="bw.diagtools.probe.audit"',
                'id="bw.diagtools.probe.inputEditor"',
                'id="bw.diagtools.probe.outputEditor"',
            )]
            self.assertEqual(order, sorted(order))

    def test_tab_label_comes_from_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            text = DESCRIPTOR.replace(
                "- { name: Diagnostics, label: Diagnostics }",
                "- { name: Diagnostics, label: 'Diag & Trace' }")
            _, workspace = self._render(tmp, text)
            properties = _design_file(workspace, "plugin.properties").read_text(
                encoding="utf-8")
            self.assertIn("bw.diagtools.probe.diagnostics = Diag & Trace", properties)

    def test_without_custom_tabs_plugin_xml_is_unchanged(self):
        from palettekit.sdk_generator import generate as generate_sdk
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            work = tmp / "demo-tools"
            shutil.copytree(ROOT / "examples" / "demo-tools", work)
            workspace = tmp / "ws"
            generate_sdk(load(work / "palette.yaml"), workspace, tmp / "staging")
            built = (workspace / "com.acme.bw.demotools.palette.demotools.design"
                     / "plugin.xml").read_bytes().replace(b"\r\n", b"\n")
            golden = (ROOT / "tests" / "golden" / "demo-tools" / "files"
                      / "com.acme.bw.demotools.palette.demotools.design"
                      / "plugin.xml").read_bytes()
            self.assertEqual(built, golden)
            self.assertNotIn(b"propertyTabs", built)

    def test_plan_and_docs_list_custom_tabs(self):
        with tempfile.TemporaryDirectory() as td:
            descriptor = _load(Path(td))
            plan = format_plan(descriptor)
            self.assertIn("Diagnostics", plan)
            self.assertIn("Audit", plan)
            page = render_docs(descriptor)["activity-probe.html"]
            self.assertIn("Diagnostics tab", page)
            self.assertIn("debugLevel", page)
            self.assertIn("hand-written", page)

    def test_fingerprint_includes_design_stubs(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            self._render(tmp)
            paths = {p for p, _v in _fingerprint(_load(tmp), tmp)}
            stub = str(tmp / "logic" / "design" / "ProbeDiagnosticsSection.java")
            self.assertIn(stub, paths)

    def test_multi_activity_custom_tabs_generate_per_activity(self):
        text = DESCRIPTOR.replace(
            "  - name: Probe\n",
            "  - name: Probe\n")
        second = (
            "  - name: Second\n"
            "    description: Second probe.\n"
            "    kind: sync\n"
            "    customTabs:\n"
            "      - { name: Diagnostics }\n"
            "    properties:\n"
            "      - { name: mode, label: Mode, default: fast }\n"
            "    output:\n"
            "      - { name: pong, type: string }\n")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _write(tmp, text + second)
            out = tmp / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                code = cli_main(["generate", "-d", str(tmp / "palette.yaml"),
                                 "-o", str(out)])
            self.assertEqual(code, 0)
            for stub_name in ("ProbeDiagnosticsSection.java",
                              "SecondDiagnosticsSection.java"):
                self.assertTrue((tmp / "logic" / "design" / stub_name).is_file(), stub_name)
                hits = [p for p in (out / "workspace").rglob(stub_name)
                        if ".design" in p.as_posix()]
                self.assertEqual(len(hits), 1, stub_name)
                self.assertIn("design.", hits[0].read_text(encoding="utf-8").splitlines()[0])


class CustomTabCompileTest(unittest.TestCase):
    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_stub_compiles_against_bw(self):
        classpath = require_classes(self, (
            "com.tibco.bw.design.propertysection.AbstractBWTransactionalSection",
            "com.tibco.bw.design.field.BWFieldFactory",
            "org.eclipse.swt.widgets.Composite",
        ))
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _load(tmp)
            render(load(tmp / "palette.yaml"), tmp / "ws")
            stub = (tmp / "logic" / "design" / "ProbeDiagnosticsSection.java").read_text(
                encoding="utf-8")
            src = tmp / "src"
            src.mkdir()
            (src / "ProbeDiagnosticsSection.java").write_text(stub, encoding="utf-8")
            model_dir = src / "model"
            model_dir.mkdir()
            (model_dir / "Probe.java").write_text(
                "package com.example.diagtools.palette.diagtools.model.diagtools;\n"
                "public class Probe { }\n", encoding="utf-8")
            (model_dir / "DiagToolsPackage.java").write_text(
                "package com.example.diagtools.palette.diagtools.model.diagtools;\n"
                "public class DiagToolsPackage { }\n", encoding="utf-8")
            out = tmp / "out"
            out.mkdir()
            # The BW classpath is compiled with the install's own JDK (17);
            # a javac 11 on PATH cannot read those class files.
            javac = _find_jre_bin(bw_home(), "javac")
            self.assertTrue(javac.is_file(), javac)

            def quote(value) -> str:
                return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

            lines = ["-d", quote(out), "-cp", quote(os.pathsep.join(classpath))]
            lines += [quote(p) for p in sorted(src.rglob("*.java"))]
            argfile = tmp / "javac.args"
            argfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
            proc = subprocess.run([str(javac), f"@{argfile}"],
                                  capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class CustomTabUiTest(unittest.TestCase):
    def test_preview_structure_lists_custom_tabs(self):
        from palettekit.ui.server import preview_structure

        model = {"palette": {"name": "P"},
                 "activities": [{"name": "A", "customTabs": [{"name": "Diagnostics"}]},
                                {"name": "B"}]}
        activities = preview_structure(model)["activities"]
        self.assertEqual(activities[0]["customTabs"],
                         [{"name": "Diagnostics", "label": "Diagnostics"}])
        self.assertNotIn("customTabs", activities[1])

    def test_designer_mentions_custom_tabs(self):
        static = ROOT / "palettekit" / "ui" / "static"
        for name in ("form.js", "tree.js", "preview.js", "app.js", "model.js"):
            self.assertIn("customTab", (static / name).read_text(encoding="utf-8"), name)
        server = (ROOT / "palettekit" / "ui" / "server.py").read_text(encoding="utf-8")
        self.assertIn("customTabs", server)


if __name__ == "__main__":
    unittest.main()
