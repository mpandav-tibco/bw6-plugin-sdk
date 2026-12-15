"""Conditional rules (visibleWhen/enabledWhen/requiredWhen) on activity properties."""

import tempfile
import textwrap
import unittest
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import unknown_keys
from palettekit.generator import render
from tests.bwenv import bw_home


def load_text(text: str):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(textwrap.dedent(text), encoding="utf8")
        return load(path)


def descriptor_with_properties(properties: str) -> str:
    properties = textwrap.indent(textwrap.dedent(properties).strip("\n"), "      ")
    return f"""\
palette:
  name: Props
  displayName: Props
  package: com.example.props
  namespace: http://ns.example.com/bw/palette/props
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
{properties}
    input:
      - {{ name: text, type: string }}
    output:
      - {{ name: reply, type: string }}
"""


RULES_DESCRIPTOR = """\
palette:
  name: Props
  displayName: Props
  package: com.example.props
  namespace: http://ns.example.com/bw/palette/props
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
      - { name: authType, label: Auth Type, enum: [NONE, BASIC] }
      - { name: useTls, label: Use TLS, type: boolean }
      - name: username
        label: Username
        visibleWhen: { field: authType, equals: BASIC }
        requiredWhen: { field: authType, equals: BASIC }
      - name: notes
        label: Notes
        enabledWhen: { field: useTls, equals: true }
      - { name: endpoint, label: Endpoint }
      - name: region
        label: Region
        enum: [EU, US]
        visibleWhen: { field: authType, equals: BASIC }
      - name: extraFlag
        label: Extra Flag
        type: boolean
        visibleWhen: { field: useTls, equals: true }
      - name: retries
        label: Retries
        type: int
        enabledWhen: { field: useTls, equals: true }
      - name: secret
        label: Secret
        type: password
        visibleWhen: { field: authType, equals: BASIC }
      - name: modeRadio
        label: Mode Radio
        control: radio
        moduleProperty: false
        enum: [A, B]
        visibleWhen: { field: authType, equals: BASIC }
      - name: externalClient
        label: External Client
        resourceType: "{http://example.com/types}Target"
        visibleWhen: { field: authType, equals: BASIC }
      - { name: advEnabled, label: Adv Enabled, type: boolean, tab: advanced }
      - name: advToken
        label: Adv Token
        tab: advanced
        enabledWhen: { field: advEnabled, equals: true }
        requiredWhen: { field: advEnabled, equals: "true" }
      - { name: advTrigger, label: Adv Trigger, tab: advanced }
      - name: advHint
        label: Adv Hint
        tab: advanced
        visibleWhen: { field: advTrigger, equals: "yes" }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""

NO_RULES_DESCRIPTOR = """\
palette:
  name: Props
  displayName: Props
  package: com.example.props
  namespace: http://ns.example.com/bw/palette/props
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
      - { name: authType, label: Auth Type, enum: [NONE, BASIC] }
      - { name: useTls, label: Use TLS, type: boolean }
      - { name: username, label: Username }
      - { name: notes, label: Notes }
      - { name: endpoint, label: Endpoint }
      - { name: advEnabled, label: Adv Enabled, type: boolean, tab: advanced }
      - { name: advToken, label: Adv Token, tab: advanced }
      - { name: advTrigger, label: Adv Trigger, tab: advanced }
      - { name: advHint, label: Adv Hint, tab: advanced }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
"""


def render_sections(text: str, td: Path) -> dict[str, str]:
    path = td / "palette.yaml"
    path.write_text(textwrap.dedent(text), encoding="utf8")
    descriptor = load(path)
    out = td / "ws"
    render(descriptor, out)
    sections = {}
    for tab in ("General", "Advanced"):
        found = next(out.glob(f"**/Call{tab}Section.java"), None)
        sections[tab] = found.read_text(encoding="utf8") if found else ""
    return sections


class PropertyRuleParsingTest(unittest.TestCase):
    def test_valid_rules_parse_into_property_fields(self):
        d = load_text(descriptor_with_properties("""
            - { name: authType, label: Auth Type, enum: [NONE, BASIC] }
            - name: username
              label: Username
              visibleWhen: { field: authType, equals: BASIC }
              enabledWhen: { field: authType, notEquals: NONE }
              requiredWhen: { field: authType, in: [BASIC] }
        """))
        username = next(p for p in d.activity.properties if p.name == "username")
        self.assertEqual(username.visible_when.field, "authType")
        self.assertEqual(username.visible_when.equals, "BASIC")
        self.assertEqual(username.enabled_when.field, "authType")
        self.assertEqual(username.enabled_when.not_equals, "NONE")
        self.assertEqual(username.required_when.field, "authType")
        self.assertEqual(username.required_when.in_values, ["BASIC"])

    def test_rule_aliases_parse(self):
        aliases = {
            "visibleWhen": "visible_when",
            "visible_when": "visible_when",
            "showWhen": "visible_when",
            "show_when": "visible_when",
            "enabledWhen": "enabled_when",
            "enabled_when": "enabled_when",
            "requiredWhen": "required_when",
            "required_when": "required_when",
        }
        for key, attr in aliases.items():
            with self.subTest(key=key):
                d = load_text(descriptor_with_properties(f"""
                    - {{ name: authType, label: Auth Type, enum: [NONE, BASIC] }}
                    - {{ name: username, label: Username, {key}: {{ field: authType, equals: BASIC }} }}
                """))
                username = next(p for p in d.activity.properties if p.name == "username")
                rule = getattr(username, attr)
                self.assertIsNotNone(rule)
                self.assertEqual(rule.field, "authType")
                self.assertEqual(rule.equals, "BASIC")

    def test_supported_controllers_load(self):
        controllers = {
            "boolean/checkbox": "- { name: ctrl, label: Ctrl, type: boolean }",
            "string text": "- { name: ctrl, label: Ctrl }",
            "combo/enum string": "- { name: ctrl, label: Ctrl, enum: [A, B] }",
        }
        for label, ctrl in controllers.items():
            with self.subTest(controller=label):
                d = load_text(descriptor_with_properties(f"""
                    {ctrl}
                    - {{ name: token, label: Token, visibleWhen: {{ field: ctrl, equals: "true" }} }}
                """))
                token = next(p for p in d.activity.properties if p.name == "token")
                self.assertEqual(token.visible_when.field, "ctrl")

    def test_boolean_equals_true_false_loads(self):
        for value in ("true", "false", "True", "False"):
            with self.subTest(value=value):
                d = load_text(descriptor_with_properties(f"""
                    - {{ name: flag, label: Flag, type: boolean }}
                    - {{ name: token, label: Token, visibleWhen: {{ field: flag, equals: "{value}" }} }}
                """))
                self.assertEqual(d.activity.properties[1].visible_when.equals, value)


class PropertyRuleValidationTest(unittest.TestCase):
    def test_missing_field_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor_with_properties("""
                - { name: token, label: Token, visibleWhen: { field: missing, equals: X } }
            """))
        message = str(caught.exception)
        self.assertIn("'token'", message)
        self.assertIn("'missing'", message)
        self.assertIn("unknown property", message)

    def test_self_reference_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor_with_properties("""
                - { name: token, label: Token, visibleWhen: { field: token, equals: X } }
            """))
        message = str(caught.exception)
        self.assertIn("'token'", message)
        self.assertIn("itself", message)

    def test_cross_tab_reference_is_rejected(self):
        cases = [
            # general target driven by an advanced controller
            """
                - { name: token, label: Token, visibleWhen: { field: advMode, equals: X } }
                - { name: advMode, label: Adv Mode, tab: advanced }
            """,
            # advanced target driven by a general controller
            """
                - { name: mode, label: Mode }
                - name: advToken
                  label: Adv Token
                  tab: advanced
                  enabledWhen: { field: mode, equals: X }
            """,
        ]
        for index, properties in enumerate(cases):
            with self.subTest(case=index):
                with self.assertRaises(ValueError) as caught:
                    load_text(descriptor_with_properties(properties))
                message = str(caught.exception)
                self.assertIn("same tab", message)

    def test_unsupported_controller_kinds_are_rejected(self):
        controllers = {
            "password": "- { name: ctrl, label: Ctrl, type: password }",
            "spinner": "- { name: ctrl, label: Ctrl, type: int }",
            "radio": "- { name: ctrl, label: Ctrl, control: radio, moduleProperty: false, enum: [A, B] }",
            "resource reference": '- { name: ctrl, label: Ctrl, resourceType: "{http://example.com/types}Target" }',
        }
        for kind, ctrl in controllers.items():
            with self.subTest(kind=kind):
                with self.assertRaises(ValueError) as caught:
                    load_text(descriptor_with_properties(f"""
                        {ctrl}
                        - {{ name: token, label: Token, visibleWhen: {{ field: ctrl, equals: X }} }}
                    """))
                message = str(caught.exception)
                self.assertIn("'token'", message)
                self.assertIn("'ctrl'", message)
                self.assertIn("supported", message)

    def test_implicit_resource_controller_is_rejected(self):
        # The activity-level `resource:` shorthand turns the first general
        # property into a resource reference, which cannot drive a rule.
        with self.assertRaises(ValueError) as caught:
            load_text("""
                palette:
                  name: Props
                  package: com.example.props
                sharedResources:
                  - name: Client
                    fields:
                      - { name: endpoint, type: string }
                activities:
                  - name: Call
                    resource: Client
                    properties:
                      - { name: client, label: Client }
                      - { name: token, label: Token, visibleWhen: { field: client, equals: X } }
                """)
        message = str(caught.exception)
        self.assertIn("'client'", message)
        self.assertIn("shared-resource reference", message)

    def test_boolean_equals_must_be_true_or_false(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor_with_properties("""
                - { name: flag, label: Flag, type: boolean }
                - { name: token, label: Token, visibleWhen: { field: flag, equals: "yes" } }
            """))
        message = str(caught.exception)
        self.assertIn("'flag'", message)
        self.assertIn('"true" or "false"', message)
        self.assertIn("'yes'", message)

    def test_all_rule_keys_are_known_schema_keys(self):
        rule = {"field": "mode", "equals": "A"}
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A",
                                "properties": [{"name": "p", **{
                                    key: rule for key in (
                                        "visibleWhen", "visible_when", "showWhen", "show_when",
                                        "enabledWhen", "enabled_when",
                                        "requiredWhen", "required_when")}}]}]}
        self.assertEqual(unknown_keys(data), [])


class PropertyRuleGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        rules_dir = cls.root / "rules"
        rules_dir.mkdir(parents=True)
        cls.sections = render_sections(RULES_DESCRIPTOR, rules_dir)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_general_section_generates_rules(self):
        text = self.sections["General"]
        self.assertIn("private Composite parentComposite;", text)
        self.assertIn("parentComposite = parent;", text)
        self.assertIn("private void updateVisibility()", text)
        self.assertIn("private void refreshLayout()", text)
        self.assertIn("usernameRow = BWFieldFactory.getInstance().createComposite(parent, 2);", text)
        self.assertIn("usernameRow.setLayoutData(new org.eclipse.swt.layout.GridData("
                      "org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));", text)
        # label, control and binding wrapper are created inside the row
        self.assertIn('usernameLabel = BWFieldFactory.getInstance().createLabel(usernameRow, "Username", true);', text)
        self.assertIn("username = BWFieldFactory.getInstance().createTextBox(usernameRow);", text)
        self.assertIn("createAttributeBindingField(usernameRow,", text)
        # visibleWhen: row visibility plus layout exclusion
        self.assertIn('boolean _vis = "BASIC".equals(authType.getText());', text)
        self.assertIn("usernameRow.setVisible(_vis);", text)
        self.assertIn("exclude = !_vis;", text)
        # requiredWhen appends " *" to the held label widget
        self.assertIn("org.eclipse.swt.widgets.Label usernameLabel;", text)
        self.assertIn('usernameLabel.setText(_req ? "Username *" : "Username");', text)
        # enabledWhen: recursive enablement of the row, plus its helper
        self.assertIn("setEnabledRecursive(notesRow, _v);", text)
        self.assertIn("private static void setEnabledRecursive(", text)
        # listeners on the controllers, and one initial call after the binds
        self.assertIn("authType.addSelectionListener(", text)
        self.assertIn("useTls.addSelectionListener(", text)
        initial = "\n        updateVisibility();\n"
        self.assertIn(initial, text)
        self.assertGreater(text.index(initial), text.rindex("getBindingManager().bind("))
        # every target kind is created inside its row
        self.assertIn("region = new org.eclipse.swt.custom.CCombo(regionRow,", text)
        self.assertIn("extraFlag = BWFieldFactory.getInstance().createCheckBox(extraFlagRow);", text)
        self.assertIn("retries = BWFieldFactory.getInstance().createSpinner(retriesRow,", text)
        self.assertIn("secret = BWFieldFactory.getInstance().createPasswordField(secretRow);", text)
        self.assertIn("new org.eclipse.swt.widgets.Composite(modeRadioRow,", text)
        self.assertIn("createPropertyField(externalClientRow,", text)
        # rule-free properties keep the pre-rule shape
        self.assertIn("endpoint = BWFieldFactory.getInstance().createTextBox(parent);", text)
        self.assertNotIn("endpointRow", text)
        self.assertNotIn("authTypeRow", text)

    def test_advanced_section_generates_rules(self):
        text = self.sections["Advanced"]
        self.assertIn("private void updateVisibility()", text)
        self.assertIn("advTokenRow = BWFieldFactory.getInstance().createComposite(parent, 2);", text)
        self.assertIn("advHintRow = BWFieldFactory.getInstance().createComposite(parent, 2);", text)
        self.assertIn("setEnabledRecursive(advTokenRow,", text)
        self.assertIn("advTokenLabel.setText(", text)
        self.assertIn("advHintRow.setVisible(", text)
        # checkbox/combo controllers listen for selection, text for modify
        self.assertIn("advEnabled.addSelectionListener(", text)
        self.assertIn("advTrigger.addModifyListener(", text)
        self.assertIn("advEnabled.getSelection()", text)
        self.assertIn("advTrigger.getText()", text)

    def test_rule_free_property_code_is_unchanged(self):
        plain_root = self.root / "plain"
        plain_root.mkdir(parents=True, exist_ok=True)
        plain = render_sections(NO_RULES_DESCRIPTOR, plain_root)["General"]

        def endpoint_lines(section: str) -> list[str]:
            return [line for line in section.splitlines()
                    if "endpoint" in line or '"Endpoint"' in line]

        self.assertEqual(endpoint_lines(self.sections["General"]),
                         endpoint_lines(plain))
        self.assertNotIn("updateVisibility", plain)
        self.assertNotIn("parentComposite", plain)


BW_HOME = bw_home()


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class PropertyRuleCompileTest(unittest.TestCase):
    """The generated sections for a rules descriptor compile against real BW."""

    def test_generated_rules_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(RULES_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()
