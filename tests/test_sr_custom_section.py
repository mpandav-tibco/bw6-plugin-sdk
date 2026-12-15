"""Custom sections (``customSections``) for shared resources.

A shared resource may declare extra form sections whose UI the palette
author hand-writes, mirroring activity ``customTabs``
(tests/test_custom_tab.py). PaletteKit generates a compiling,
user-owned ``logic/design/<Resource><Section>Section.java`` skeleton once
(never overwritten, package line kept in sync), copies it into the SR
design bundle, and registers it on the generated form page the same way
the generated sections are registered (``addSectionControl`` in
``<Resource>Page.addSections``). Fields declared with
``section: <custom section>`` are model attributes only: no generated
control is emitted for them.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from palettekit.build import _find_jre_bin
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors, unknown_keys
from palettekit.sharedresource_generator import generate_shared_resources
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
    resource: ApiConnection
    input:
      - { name: ping, type: string }
    output:
      - { name: pong, type: string }

sharedResources:
  - name: ApiConnection
    displayName: API Connection
    customSections:
      - { name: Diagnostics, label: Diagnostics }
      - { name: Audit }
    fields:
      - { name: baseUrl, type: string, label: Base URL, default: "http://localhost:8080" }
      - { name: region, type: string, label: Region, section: Connection }
      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }
      - { name: traceFile, type: string, label: Trace File, section: Diagnostics }
      - { name: auditTrail, type: string, label: Audit Trail, default: "on", section: Audit }
"""

DESIGN_PROJECT = ("com.example.diagtools.sharedresource.apiconnection.design")
def _write(tmp: Path, text: str = DESCRIPTOR) -> Path:
    path = tmp / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def _load(tmp: Path, text: str = DESCRIPTOR):
    return load(_write(tmp, text))


def _render(tmp: Path, ws_name: str = "ws", text: str = DESCRIPTOR):
    descriptor = _load(tmp, text)
    workspace = tmp / ws_name
    generate_shared_resources(descriptor, workspace)
    return descriptor, workspace


def _design_file(workspace: Path, name: str) -> Path:
    hits = sorted(p for p in workspace.rglob(name)
                  if DESIGN_PROJECT in p.relative_to(workspace).parts)
    assert hits, f"no built {name} in the SR design bundle under {workspace}"
    return hits[0]


class SrCustomSectionDescriptorTest(unittest.TestCase):
    def test_valid_descriptor_parses_sections_and_defaults_label(self):
        with tempfile.TemporaryDirectory() as td:
            resource = _load(Path(td)).shared_resources[0]
            self.assertEqual([(s.name, s.label) for s in resource.custom_sections],
                             [("Diagnostics", "Diagnostics"), ("Audit", "Audit")])
            self.assertEqual([f.name for f in resource.custom_fields("Diagnostics")],
                             ["debugLevel", "traceFile"])
            self.assertEqual([f.name for f in resource.custom_fields("Audit")],
                             ["auditTrail"])

    def test_reserved_and_clashing_section_names_are_rejected(self):
        cases = [
            ("General", "reserved"),
            ("general", "reserved"),
            # The generated General section class is <Resource>MainSection.
            ("Main", "clash"),
        ]
        for name, pattern in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace(
                    "- { name: Diagnostics, label: Diagnostics }",
                    f"- {{ name: {name} }}")
                with self.assertRaisesRegex(ValueError, pattern):
                    _load(Path(td), text)

    def test_clash_with_generated_section_class_is_rejected(self):
        # A field in section 'connection' (lower case) generates class
        # ApiConnectionConnectionSection, which the Diagnostics-style
        # custom section 'Connection' would also produce.
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace(
                "- { name: Diagnostics, label: Diagnostics }",
                "- { name: Connection }").replace(
                    "section: Connection }", "section: connection }")
            with self.assertRaisesRegex(ValueError, "clash"):
                _load(Path(td), text)

    def test_clash_with_table_section_class_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace(
                "- { name: Diagnostics, label: Diagnostics }",
                "- { name: Tags }").replace(
                    "      - { name: auditTrail, type: string, label: Audit Trail, default: \"on\", section: Audit }\n",
                    "      - name: tags\n"
                    "        type: array\n"
                    "        fields:\n"
                    "          - { name: tagName, type: string }\n")
            with self.assertRaisesRegex(ValueError, "clash"):
                _load(Path(td), text)

    def test_duplicate_section_names_are_rejected(self):
        for second in ("Diagnostics", "diagnostics"):
            with self.subTest(second=second), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace("- { name: Audit }", f"- {{ name: {second} }}")
                with self.assertRaisesRegex(ValueError, "duplicate custom section"):
                    _load(Path(td), text)

    def test_invalid_section_name_is_rejected(self):
        for name in ("My Section", "9Section"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as td:
                text = DESCRIPTOR.replace(
                    "- { name: Diagnostics, label: Diagnostics }",
                    f"- {{ name: \"{name}\" }}")
                with self.assertRaisesRegex(ValueError, "identifier"):
                    _load(Path(td), text)

    def test_malformed_custom_sections_are_rejected(self):
        cases = [
            ("not a list", "    customSections: Diagnostics\n"),
            ("entry is not a mapping", "    customSections: [Diagnostics]\n"),
            ("missing name", "    customSections: [{ label: Diagnostics }]\n"),
            ("unknown key", "    customSections: [{ name: Diagnostics, colour: red }]\n"),
            ("empty label", "    customSections: [{ name: Diagnostics, label: '' }]\n"),
            ("non-string label", "    customSections: [{ name: Diagnostics, label: 3 }]\n"),
        ]
        for label_text, replacement in cases:
            with self.subTest(case=label_text), tempfile.TemporaryDirectory() as td:
                lines = DESCRIPTOR.splitlines(keepends=True)
                start = next(i for i, line in enumerate(lines) if "customSections:" in line)
                kept = lines[:start] + [replacement] + lines[start + 3:]
                with self.assertRaises(ValueError):
                    _load(Path(td), "".join(kept))

    def test_rule_on_a_custom_section_field_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace(
                "- { name: traceFile, type: string, label: Trace File, section: Diagnostics }",
                "- name: traceFile\n"
                "        type: string\n"
                "        label: Trace File\n"
                "        section: Diagnostics\n"
                "        visibleWhen: { field: debugLevel, equals: DEBUG }")
            with self.assertRaisesRegex(ValueError, "custom section"):
                _load(Path(td), text)

    def test_rule_referencing_a_custom_section_field_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            text = DESCRIPTOR.replace(
                '- { name: region, type: string, label: Region, section: Connection }',
                "- name: region\n"
                "        type: string\n"
                "        label: Region\n"
                "        section: Connection\n"
                "        visibleWhen: { field: debugLevel, equals: DEBUG }")
            with self.assertRaisesRegex(ValueError, "custom section"):
                _load(Path(td), text)

    def test_schema_covers_custom_sections(self):
        schema = descriptor_schema()
        resource = schema["$defs"]["sharedResource"]["properties"]
        self.assertIn("customSections", resource)
        section_def = schema["$defs"]["customSection"]
        self.assertEqual(section_def["required"], ["name"])
        self.assertEqual(sorted(section_def["properties"]), ["label", "name"])
        data = {"palette": {"name": "X", "package": "com.example.x"},
                "activities": [{"name": "A"}],
                "sharedResources": [{"name": "R",
                                     "customSections": [{"name": "Diagnostics"}],
                                     "fields": [{"name": "f", "section": "Diagnostics"}]}]}
        self.assertEqual(semantic_errors(data), [])
        self.assertEqual(unknown_keys(data), [])


class SrCustomSectionGenerationTest(unittest.TestCase):
    def test_stub_created_once_under_logic_design(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            for section in ("Diagnostics", "Audit"):
                stub = tmp / "logic" / "design" / f"ApiConnection{section}Section.java"
                self.assertTrue(stub.is_file(), stub)
                text = stub.read_text(encoding="utf-8")
                self.assertIn(
                    "package com.example.diagtools.sharedresource.apiconnection"
                    ".design.sections;", text)
                self.assertIn("extends AbstractBWSharedResourceSection", text)
                self.assertIn(
                    "protected void createChildControl(FormToolkit toolkit, "
                    "Composite parent)", text)
                self.assertIn("public String getSectionHeaderLabel()", text)
                self.assertIn("protected void initBindings()", text)

    def test_stub_example_is_commented_and_binds_first_custom_field(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            text = (tmp / "logic" / "design"
                    / "ApiConnectionDiagnosticsSection.java").read_text(encoding="utf-8")
            commented = [line for line in text.splitlines()
                         if line.lstrip().startswith("//")]
            self.assertTrue(any("createAttributeBindingText" in line for line in commented))
            self.assertTrue(any("debugLevel" in line for line in commented))
            self.assertTrue(any("getApiConnection_DebugLevel" in line for line in commented))
            live = [line for line in text.splitlines()
                    if not line.lstrip().startswith("//")]
            self.assertFalse(any("createAttributeBindingText" in line for line in live))

    def test_custom_fields_are_model_only_no_generated_control(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            for generated in ("ApiConnectionMainSection.java",
                              "ApiConnectionConnectionSection.java"):
                text = _design_file(workspace, generated).read_text(encoding="utf-8")
                self.assertNotIn("debugLevel", text)
                self.assertNotIn("traceFile", text)
                self.assertNotIn("auditTrail", text)
            ecore = next(workspace.rglob("apiconnection.sharedresource.ecore"))
            ecore_text = ecore.read_text(encoding="utf-8")
            self.assertIn('name="debugLevel"', ecore_text)
            self.assertIn('name="traceFile"', ecore_text)
            self.assertIn('name="auditTrail"', ecore_text)

    def test_stub_copied_into_design_bundle_not_runtime(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            built = _design_file(workspace, "ApiConnectionDiagnosticsSection.java")
            rel = built.relative_to(workspace)
            self.assertEqual(rel.parts[0], DESIGN_PROJECT)
            self.assertIn("design/sections/ApiConnectionDiagnosticsSection.java",
                          built.as_posix())
            runtime_hits = [p for p in workspace.rglob("ApiConnectionDiagnosticsSection.java")
                            if ".runtime" in p.as_posix()]
            self.assertEqual(runtime_hits, [])

    def test_stub_is_never_overwritten_and_package_line_is_normalised(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            stub = tmp / "logic" / "design" / "ApiConnectionDiagnosticsSection.java"
            mine = stub.read_text(encoding="utf-8").replace(
                "package com.example.diagtools.sharedresource.apiconnection"
                ".design.sections;",
                "package wrong.pkg;")
            mine += "\n// MINE\n"
            stub.write_text(mine, encoding="utf-8")

            _, workspace = _render(tmp, "ws2")
            self.assertEqual(stub.read_text(encoding="utf-8"), mine)
            built = _design_file(workspace, "ApiConnectionDiagnosticsSection.java").read_text(
                encoding="utf-8")
            self.assertIn(
                "package com.example.diagtools.sharedresource.apiconnection"
                ".design.sections;", built)
            self.assertIn("// MINE", built)
            self.assertNotIn("wrong.pkg", built)

    def test_page_registers_custom_sections_after_generated_ones(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            page = _design_file(workspace, "ApiConnectionPage.java").read_text(encoding="utf-8")
            for cls in ("ApiConnectionMainSection", "ApiConnectionConnectionSection",
                        "ApiConnectionDiagnosticsSection", "ApiConnectionAuditSection"):
                self.assertIn(f"addSectionControl(body, new {cls}());", page)
            order = [page.index(needle) for needle in (
                "new ApiConnectionConnectionSection()",
                "new ApiConnectionDiagnosticsSection()",
                "new ApiConnectionAuditSection()",
            )]
            self.assertEqual(order, sorted(order))

    def test_templates_replaced_when_custom_sections_declared(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp)
            self.assertEqual(
                list(workspace.rglob("SRSectionTemplate.java.txt")), [])

    def test_without_custom_sections_templates_and_page_unchanged(self):
        text = DESCRIPTOR.replace(
            "    customSections:\n"
            "      - { name: Diagnostics, label: Diagnostics }\n"
            "      - { name: Audit }\n", "")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _, workspace = _render(tmp, text=text)
            self.assertTrue(_design_file(workspace, "SRSectionTemplate.java.txt").is_file())
            page = _design_file(workspace, "ApiConnectionPage.java").read_text(encoding="utf-8")
            self.assertIn("new ApiConnectionDiagnosticsSection()", page)
            self.assertEqual(
                list((tmp / "logic" / "design").glob("*.java")) if (tmp / "logic" / "design").exists() else [],
                [])

    def test_empty_custom_section_stub_has_no_example_binding(self):
        text = DESCRIPTOR.replace(
            "      - { name: debugLevel, type: string, label: Debug Level, default: INFO, section: Diagnostics }\n"
            "      - { name: traceFile, type: string, label: Trace File, section: Diagnostics }\n", "")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp, text=text)
            stub_text = (tmp / "logic" / "design"
                         / "ApiConnectionDiagnosticsSection.java").read_text(encoding="utf-8")
            self.assertIn("No fields are declared", stub_text)
            self.assertNotIn("getApiConnection_", stub_text)


class SrCustomSectionCompileTest(unittest.TestCase):
    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_stub_compiles_against_bw(self):
        classpath = require_classes(self, (
            "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection",
            "com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory",
            "com.tibco.bw.design.field.BWFieldFactory",
            "org.eclipse.swt.widgets.Composite",
            "org.eclipse.ui.forms.widgets.FormToolkit",
        ))
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _render(tmp)
            stub = (tmp / "logic" / "design"
                    / "ApiConnectionDiagnosticsSection.java").read_text(encoding="utf-8")
            src = tmp / "src"
            src.mkdir()
            (src / "ApiConnectionDiagnosticsSection.java").write_text(stub, encoding="utf-8")
            model_dir = src / "model"
            model_dir.mkdir()
            model_pkg = "com.example.diagtools.sharedresource.apiconnection.apiconnection"
            (model_dir / "ApiconnectionPackage.java").write_text(
                f"package {model_pkg};\n"
                "public class ApiconnectionPackage {\n"
                "    public static final ApiconnectionPackage eINSTANCE = new ApiconnectionPackage();\n"
                "    public Object getApiConnection_DebugLevel() { return null; }\n"
                "}\n", encoding="utf-8")
            out = tmp / "out"
            out.mkdir()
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


class UiShowcaseCustomSectionTest(unittest.TestCase):
    def test_ui_showcase_hand_written_section_binds_two_fields(self):
        stub = (ROOT / "examples" / "ui-showcase" / "logic" / "design"
                / "ShowcaseClientDiagnosticsSection.java")
        self.assertTrue(stub.is_file(), stub)
        text = stub.read_text(encoding="utf-8")
        self.assertIn("extends AbstractBWSharedResourceSection", text)
        self.assertIn("getShowcaseClient_DebugLevel()", text)
        self.assertIn("getShowcaseClient_TraceFile()", text)


if __name__ == "__main__":
    unittest.main()
