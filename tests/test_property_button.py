"""``button`` activity property control and its user-owned click handler.

A button is not a model attribute: it has no EMF feature, default or type.
Clicking it calls a user-owned handler class created once under
``logic/design/<Activity><Property>ButtonHandler.java`` and copied into the
design bundle, where the generated section invokes it transactionally.
"""

import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, semantic_errors, unknown_keys
from palettekit.generator import render
from tests.bwenv import bw_home

ROOT = Path(__file__).resolve().parent.parent

BUTTON_DESCRIPTOR = """\
palette:
  name: Buttons
  displayName: Buttons
  package: com.example.buttons
  namespace: http://ns.example.com/bw/palette/buttons
  version: 1.0.0
  provider: Example
activities:
  - name: Ping
    kind: sync
    schema: inline
    properties:
      - { name: useExtras, label: Use Extras, type: boolean, default: "true" }
      - { name: endpoint, label: Endpoint, default: "https://example.com" }
      - name: checkConnection
        label: Check Connection
        control: button
        tooltip: Checks the endpoint now.
        visibleWhen: { field: useExtras, equals: true }
        enabledWhen: { field: endpoint, notEquals: "" }
      - name: advancedPing
        label: Advanced Ping
        control: button
        tab: advanced
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""


def load_text(text: str):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(textwrap.dedent(text), encoding="utf8")
        return load(path)


def descriptor_with_properties(properties: str) -> str:
    properties = textwrap.indent(textwrap.dedent(properties).strip("\n"), "      ")
    return f"""\
palette:
  name: Buttons
  displayName: Buttons
  package: com.example.buttons
  namespace: http://ns.example.com/bw/palette/buttons
  version: 1.0.0
  provider: Example
activities:
  - name: Ping
    kind: sync
    schema: inline
    properties:
{properties}
    input:
      - {{ name: text, type: string }}
    output:
      - {{ name: reply, type: string }}
"""


def load_properties(properties: str):
    descriptor = load_text(descriptor_with_properties(properties))
    return {p.name: p for p in descriptor.activity.properties}


def render_workspace(text: str, td: Path) -> Path:
    path = td / "palette.yaml"
    path.write_text(textwrap.dedent(text), encoding="utf8")
    descriptor = load(path)
    out = td / "ws"
    render(descriptor, out)
    return out


class ButtonParsingTest(unittest.TestCase):
    def test_valid_button_parses_and_is_not_a_module_property(self):
        props = load_text(BUTTON_DESCRIPTOR).activity.properties
        by_name = {p.name: p for p in props}
        button = by_name["checkConnection"]
        self.assertEqual(button.control, "button")
        self.assertEqual(button.label, "Check Connection")
        self.assertEqual(button.tooltip, "Checks the endpoint now.")
        self.assertFalse(button.module_property)
        self.assertEqual(button.enum, [])
        self.assertEqual(button.default, "")
        self.assertIsNotNone(button.visible_when)
        self.assertIsNotNone(button.enabled_when)
        self.assertEqual(by_name["advancedPing"].tab, "advanced")

    def test_minimal_button_defaults_label_to_name(self):
        props = load_properties("- { name: pingNow, control: button }\n")
        self.assertEqual(props["pingNow"].label, "pingNow")
        self.assertEqual(props["pingNow"].control, "button")

    def test_button_control_name_is_case_insensitive(self):
        props = load_properties("- { name: pingNow, label: Ping, control: BUTTON }\n")
        self.assertEqual(props["pingNow"].control, "button")

    def test_button_rejects_every_other_key(self):
        bad_props = [
            "- { name: p, label: P, control: button, type: string }",
            "- { name: p, label: P, control: button, type: int }",
            '- { name: p, label: P, control: button, default: "x" }',
            "- { name: p, label: P, control: button, moduleProperty: true }",
            "- { name: p, label: P, control: button, moduleProperty: false }",
            "- { name: p, label: P, control: button, module_property: false }",
            "- { name: p, label: P, control: button, enum: [A] }",
            "- { name: p, label: P, control: button, options: [A] }",
            "- { name: src, label: Src }\n"
            "- { name: p, label: P, control: button, valuesFrom: { property: src } }",
            "- { name: p, label: P, control: button, resource: SomeResource }",
            '- { name: p, label: P, control: button, '
            'resourceType: "{http://example.com/types}Target" }',
            '- { name: p, label: P, control: button, qname: "{http://example.com}T" }',
            "- { name: p, label: P, control: button, validation: { min: 0 } }",
            "- name: p\n  label: P\n  control: button\n"
            "  requiredWhen: { field: other, equals: X }\n"
            "- { name: other, label: Other }",
            "- { name: p, label: P, control: button, columns: [{ name: a }] }",
            "- { name: p, label: P, control: button, activityFilter: [Timer] }",
            '- { name: p, label: P, control: button, fileExtensions: ["*.json"] }',
            "- { name: p, label: P, control: button, fileDialogTitle: Choose }",
            "- { name: p, label: P, control: button, bogus: true }",
            "- { name: p, label: '', control: button }",
        ]
        for prop in bad_props:
            with self.subTest(prop=prop):
                with self.assertRaises(ValueError) as caught:
                    load_properties(prop)
                self.assertIn("button", str(caught.exception))

    def test_button_rejection_names_the_offending_key(self):
        for key in ("type", "default", "moduleProperty", "enum", "valuesFrom",
                    "resource", "validation", "requiredWhen", "columns",
                    "activityFilter", "bogus"):
            with self.subTest(key=key):
                extra = {"columns": "[{ name: a }]", "validation": "{ min: 0 }",
                         "valuesFrom": "{ property: src }",
                         "activityFilter": "[Timer]",
                         "enum": "[A]"}.get(key, "1")
                prop = (f"- name: p\n  label: P\n  control: button\n  {key}: {extra}\n"
                        "- { name: src, label: Src }\n"
                        "- { name: other, label: Other }")
                if key == "requiredWhen":
                    prop = ("- name: p\n  label: P\n  control: button\n"
                            "  requiredWhen: { field: other, equals: X }\n"
                            "- { name: other, label: Other }")
                with self.assertRaises(ValueError) as caught:
                    load_properties(prop)
                message = str(caught.exception)
                self.assertIn("button", message)
                self.assertIn(key, message)

    def test_button_on_a_custom_tab_is_rejected(self):
        text = textwrap.dedent("""\
            palette:
              name: Buttons
              package: com.example.buttons
            activities:
              - name: Ping
                customTabs:
                  - { name: Diagnostics }
                properties:
                  - { name: p, label: P, control: button, tab: Diagnostics }
            """)
        with self.assertRaises(ValueError) as caught:
            load_text(text)
        message = str(caught.exception)
        self.assertIn("button", message)
        self.assertIn("Diagnostics", message)

    def test_button_cannot_drive_a_rule(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(
                "- { name: pingNow, label: Ping, control: button }\n"
                "- { name: token, label: Token,\n"
                "    visibleWhen: { field: pingNow, equals: X } }")
        message = str(caught.exception)
        self.assertIn("pingNow", message)
        self.assertIn("cannot drive a conditional rule", message)
        self.assertIn("button", message)

    def test_button_cannot_be_a_values_from_source(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(
                "- { name: pingNow, label: Ping, control: button }\n"
                "- { name: mode, label: Mode, valuesFrom: { property: pingNow } }")
        message = str(caught.exception)
        self.assertIn("pingNow", message)
        self.assertIn("button", message)

    def test_schema_lists_button_control_and_keys(self):
        schema = descriptor_schema()
        control_enum = schema["$defs"]["property"]["properties"]["control"]["enum"]
        self.assertIn("button", control_enum)
        data = {"palette": {"name": "X", "package": "com.example.x"},
                "activities": [{"name": "A", "properties": [
                    {"name": "p", "label": "P", "control": "button",
                     "tooltip": "Tip", "tab": "advanced",
                     "visibleWhen": {"field": "q", "equals": "true"},
                     "enabledWhen": {"field": "q", "equals": "true"}},
                    {"name": "q", "type": "boolean"}]}]}
        self.assertEqual(semantic_errors(data), [])
        self.assertEqual(unknown_keys(data), [])


class ButtonGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.ws = render_workspace(BUTTON_DESCRIPTOR, cls.root)
        cls.section = next(
            cls.ws.glob("**/PingGeneralSection.java")).read_text(encoding="utf8")
        cls.advanced = next(
            cls.ws.glob("**/PingAdvancedSection.java")).read_text(encoding="utf8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_section_creates_button_with_label_and_tooltip(self):
        text = self.section
        self.assertIn("private org.eclipse.swt.widgets.Button checkConnection;", text)
        self.assertIn(
            'checkConnection = BWFieldFactory.getInstance().createButton('
            'checkConnectionRow, "Check Connection", "Checks the endpoint now.", null);',
            text)

    def test_button_has_no_label_control_or_binding(self):
        text = self.section
        self.assertNotIn('createLabel(checkConnectionRow, "Check Connection"', text)
        self.assertNotIn("getPing_CheckConnection", text)
        self.assertNotIn("bind(checkConnection,", text)
        self.assertNotIn("checkConnectionField", text)

    def test_click_calls_handler_inside_a_recording_command(self):
        text = self.section
        self.assertIn("checkConnection.addSelectionListener(", text)
        self.assertIn("onCheckConnectionClicked()", text)
        self.assertIn("getEditingDomain()", text)
        self.assertIn("org.eclipse.emf.transaction.RecordingCommand", text)
        self.assertIn("new PingCheckConnectionButtonHandler().onClick(shell, model)", text)
        self.assertIn("checkConnection.getShell()", text)

    def test_button_rule_target_uses_row_wrapping(self):
        text = self.section
        self.assertIn(
            "checkConnectionRow = BWFieldFactory.getInstance().createComposite(parent, 2);",
            text)
        self.assertIn("checkConnectionRow.setVisible(_vis);", text)
        self.assertIn("setEnabledRecursive(checkConnectionRow,", text)

    def test_advanced_button_in_advanced_section(self):
        text = self.advanced
        self.assertIn(
            'advancedPing = BWFieldFactory.getInstance().createButton('
            'parent, "Advanced Ping", "", null);', text)
        self.assertIn("new PingAdvancedPingButtonHandler().onClick(shell, model)", text)

    def test_ecore_and_genmodel_have_no_button_feature(self):
        ecore = next(self.ws.glob("**/*.activity.ecore")).read_text(encoding="utf8")
        ET.fromstring(ecore)
        self.assertNotIn('name="CheckConnection"', ecore)
        self.assertNotIn('name="AdvancedPing"', ecore)
        self.assertIn('name="Endpoint"', ecore)
        genmodel = next(self.ws.glob("**/*.activity.genmodel")).read_text(encoding="utf8")
        ET.fromstring(genmodel)
        self.assertNotIn("Ping/CheckConnection", genmodel)
        self.assertNotIn("Ping/AdvancedPing", genmodel)

    def test_generated_helpers_skip_the_button(self):
        validator = next(self.ws.glob("**/PingValidator.java")).read_text(encoding="utf8")
        self.assertNotIn("CheckConnection", validator)
        self.assertNotIn("AdvancedPing", validator)
        helper = next(self.ws.glob("**/PingModelHelper.java")).read_text(encoding="utf8")
        self.assertNotIn("setCheckConnection", helper)
        stub = next(self.ws.glob("**/PingSynchronousActivity.java")).read_text(encoding="utf8")
        self.assertIn("activityConfig.getEndpoint()", stub)
        self.assertNotIn("getCheckConnection()", stub)

    def test_handler_stub_created_once_with_contract_signature(self):
        for prop_cap in ("CheckConnection", "AdvancedPing"):
            with self.subTest(handler=prop_cap):
                stub = self.root / "logic" / "design" / f"Ping{prop_cap}ButtonHandler.java"
                self.assertTrue(stub.is_file(), stub)
                text = stub.read_text(encoding="utf8")
                self.assertIn(
                    "package com.example.buttons.palette.buttons.design.ping;", text)
                self.assertIn(f"public class Ping{prop_cap}ButtonHandler", text)
                self.assertIn(
                    "public void onClick(org.eclipse.swt.widgets.Shell shell, Ping model)",
                    text)
                commented = [line for line in text.splitlines()
                             if line.lstrip().startswith("//")]
                self.assertTrue(any("model.set" in line for line in commented), text)
                live = [line for line in text.splitlines()
                        if not line.lstrip().startswith("//")]
                self.assertFalse(any("model.set" in line for line in live), text)

    def test_handler_never_overwritten_package_normalised_in_bundle(self):
        stub = (self.root / "logic" / "design"
                / "PingCheckConnectionButtonHandler.java")
        original = stub.read_text(encoding="utf8")
        mine = original.replace(
            "package com.example.buttons.palette.buttons.design.ping;",
            "package wrong.pkg;") + "\n// MINE\n"
        stub.write_text(mine, encoding="utf8")
        try:
            out = self.root / "ws-normalised"
            render(load(self.root / "palette.yaml"), out)
            self.assertEqual(stub.read_text(encoding="utf8"), mine)
            built = next(out.glob("**/PingCheckConnectionButtonHandler.java"))
            built_text = built.read_text(encoding="utf8")
            self.assertIn(
                "package com.example.buttons.palette.buttons.design.ping;", built_text)
            self.assertIn("// MINE", built_text)
            self.assertNotIn("wrong.pkg", built_text)
            self.assertTrue(
                any(part.endswith(".design") for part in built.relative_to(out).parts))
            runtime_hits = [p for p in out.rglob("PingCheckConnectionButtonHandler.java")
                            if ".runtime" in p.as_posix()]
            self.assertEqual(runtime_hits, [])
        finally:
            stub.write_text(original, encoding="utf8")

    def test_ui_showcase_example_has_button_and_handler(self):
        descriptor = load(ROOT / "examples" / "ui-showcase" / "palette.yaml")
        buttons = [p for p in descriptor.activity.properties if p.control == "button"]
        self.assertTrue(buttons)
        handler = (ROOT / "examples" / "ui-showcase" / "logic" / "design"
                   / "RunShowcaseTestConnectionButtonHandler.java")
        self.assertTrue(handler.is_file(), handler)
        text = handler.read_text(encoding="utf8")
        self.assertIn("MessageDialog", text)
        self.assertIn(
            "public void onClick(org.eclipse.swt.widgets.Shell shell, RunShowcase model)",
            text)


BW_HOME = bw_home()


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class ButtonCompileTest(unittest.TestCase):
    """The generated button sections and handlers compile against real BW."""

    def test_generated_button_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(BUTTON_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()
