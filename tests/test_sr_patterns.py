import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.sharedresource_generator import generate_shared_resources

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "graphql-connector" / "palette.yaml"


class SharedResourcePatternTest(unittest.TestCase):
    """Locks in the native UI patterns we had to discover manually."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name) / "ws"
        descriptor = load(EXAMPLE)
        render(descriptor, out)
        generate_shared_resources(descriptor, out)
        cls.out = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str) -> str:
        path = next(self.out.glob(f"**/sections/{name}.java"))
        return path.read_text()

    def test_string_fields_use_native_binding_text(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertIn("BWSRFieldFactory.createAttributeBindingText", text)
        self.assertIn("getBindingManager().bind(basePathBindingField", text)

    def test_hidden_transport_fields_are_not_rendered(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertNotIn("hostBindingField", text)
        self.assertNotIn("portBindingField", text)

    def test_boolean_fields_use_native_check_button(self):
        text = self.section("GraphQLClientConnectionSection")
        self.assertIn("BWSRFieldFactory.createAttributeBindingCheckButton", text)
        self.assertIn("useWebSocketBindingField", text)

    def test_resource_fields_use_native_viewers(self):
        ssl = self.section("GraphQLClientSSLTLSSection")
        self.assertIn("BWResourceReferenceViewer", ssl)
        self.assertIn("bindBWNamedResourceReference", ssl)
        self.assertNotIn("createPropertyField", ssl)
        auth = self.section("GraphQLClientAuthenticationSection")
        self.assertIn("IdentityReferenceViewer", auth)
        self.assertIn("bindIndentityReference", auth)

    def test_every_binding_field_has_layout_data(self):
        for path in self.out.glob("**/*.java"):
            lines = path.read_text().splitlines()
            for i, line in enumerate(lines):
                if "BindingField = " not in line or "createSRAttributeBindingField" not in line:
                    continue
                following = "\n".join(lines[i + 1:i + 3])
                self.assertIn(".setLayoutData", following, f"{path}: {line.strip()}")


class ValidationPatternTest(unittest.TestCase):
    """validation: { regex, message } on text and { min, max } on int fields."""

    DESCRIPTOR = """
palette:
  name: ValTest
  package: com.acme.bw.valtest
  namespace: http://ns.acme.com/bw/palette/valtest
  version: 1.0.0
  provider: ACME

sharedResources:
  - name: ValClient
    displayName: Val Client
    fields:
      - { name: endpoint, type: string, label: Endpoint, section: "Connection",
          validation: { regex: "^https?://", message: "Must start with http" } }
      - { name: port, type: int, label: Port, default: "8080", section: "Connection",
          validation: { min: 1, max: 65535 } }
      - { name: region, type: string, label: Region, section: "Connection", readOnly: true }
      - { name: auditPath, type: string, label: Audit Path, section: "Connection",
          group: { name: audit, label: Audit, collapsed: true } }
      - { name: useTls, type: boolean, label: Use TLS, default: "false", section: "Connection" }
      - { name: tlsPath, type: string, label: TLS Path, section: "Connection",
          enabledWhen: { field: useTls, equals: true } }
      - { name: mode, type: string, label: Mode, default: "NONE", section: "Connection", placeholder: "NONE or TOKEN" }
      - { name: token, type: string, label: Token, section: "Connection", priority: 10,
          requiredWhen: { field: mode, equals: "TOKEN" } }
      - name: headers
        type: array
        itemName: header
        section: "Connection"
        columns:
          - { name: headerName, label: Header, width: 200 }
          - { name: headerValue, label: Value, editor: checkbox }
        fields:
          - { name: headerName, type: string }
          - { name: headerValue, type: boolean }

activities:
  - name: Validate
    kind: sync
    schema: inline
    input:
      - { name: query, type: string }
    output:
      - { name: response, type: string }
"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(cls.DESCRIPTOR)
        out = root / "ws"
        descriptor = load(desc)
        render(descriptor, out)
        generate_shared_resources(descriptor, out)
        cls.out = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str) -> str:
        path = next(self.out.glob(f"**/sections/{name}.java"))
        return path.read_text()

    def test_regex_validation_emits_modify_listener_with_message(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn('_v.matches("^https?://")', text)
        self.assertIn("Must start with http", text)
        self.assertIn("org.eclipse.swt.SWT.Modify", text)
        # the listener must be attached in the text branch, guarded by instanceof Text
        self.assertIn("instanceof org.eclipse.swt.widgets.Text", text)

    def test_int_validation_sets_spinner_min_max(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn("_spinner.setMinimum(1)", text)
        self.assertIn("_spinner.setMaximum(65535)", text)
        self.assertIn("instanceof org.eclipse.swt.widgets.Spinner", text)

    def test_read_only_field_is_disabled(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn("setEnabledRecursive(regionRow, false);", text)

    def test_enabled_when_only_toggles_enablement(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn("setEnabledRecursive(tlsPathRow, _v);", text)
        self.assertNotIn("tlsPathRow).setVisible", text)

    def test_visibility_change_relayouts_to_top_composite(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn("refreshLayout();", text)
        self.assertIn("while (_c.getParent() instanceof org.eclipse.swt.widgets.Composite)", text)
        self.assertIn("_c.layout(true, true);", text)

    def test_required_when_marks_label(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn('"Token *"', text)

    def test_priority_orders_fields_within_section(self):
        text = self.section("ValClientConnectionSection")
        self.assertLess(text.index("tokenRow = "), text.index("endpointRow = "))

    def test_table_columns_use_descriptor_label_width_editor(self):
        text = self.section("ValClientHeadersSection")
        self.assertIn('COL_HEADER_NAME = "Header"', text)
        self.assertIn("c0.setWidth(200);", text)
        self.assertIn("c1.setWidth(150);", text)
        self.assertIn("editors[1] = new org.eclipse.jface.viewers.CheckboxCellEditor(table);", text)
        self.assertIn("return Boolean.valueOf(item.isHeaderValue());", text)

    def test_collapsible_group_wraps_fields(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn("Section groupAuditSection = toolkit.createSection(parent", text)
        self.assertIn("groupAuditSection.setText(\"Audit\");", text)
        self.assertNotIn("groupAuditSection = toolkit.createSection(parent, org.eclipse.ui.forms.widgets.Section.TWISTIE | org.eclipse.ui.forms.widgets.Section.TITLE_BAR | org.eclipse.ui.forms.widgets.Section.EXPANDED", text)
        self.assertIn("groupAuditComposite = toolkit.createComposite(groupAuditSection);", text)
        self.assertIn("auditPathRow = BWFieldFactory.getInstance().createComposite(groupAuditComposite, 2);", text)

    def test_placeholder_sets_text_message(self):
        text = self.section("ValClientConnectionSection")
        self.assertIn('setMessage("NONE or TOKEN")', text)


class CombinedRulePatternTest(unittest.TestCase):
    """visibleWhen/enabledWhen/requiredWhen on one field all apply independently."""

    DESCRIPTOR = """
palette:
  name: RuleTest
  package: com.acme.bw.ruletest
  namespace: http://ns.acme.com/bw/palette/ruletest
  version: 1.0.0
  provider: ACME

sharedResources:
  - name: RuleClient
    displayName: Rule Client
    fields:
      - { name: mode, type: string, label: Mode, default: NONE, enum: [NONE, TOKEN], section: Rules }
      - { name: useTls, type: boolean, label: Use TLS, default: "false", section: Rules }
      - name: token
        type: string
        label: Token
        section: Rules
        visibleWhen: { field: mode, equals: TOKEN }
        enabledWhen: { field: useTls, equals: true }
        requiredWhen: { field: mode, equals: TOKEN }
      - name: hint
        type: string
        label: Hint
        section: Rules
        visibleWhen: { field: mode, equals: TOKEN }
        requiredWhen: { field: mode, equals: TOKEN }

activities:
  - name: Run
    kind: sync
    schema: inline
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(cls.DESCRIPTOR)
        out = root / "ws"
        descriptor = load(desc)
        render(descriptor, out)
        generate_shared_resources(descriptor, out)
        cls.out = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def section(self, name: str) -> str:
        path = next(self.out.glob(f"**/sections/{name}.java"))
        return path.read_text()

    def test_all_three_rules_emit_all_updates_with_distinct_locals(self):
        text = self.section("RuleClientRulesSection")
        self.assertIn("boolean _vis =", text)
        self.assertIn("boolean _en =", text)
        self.assertIn("boolean _req =", text)
        self.assertNotIn("boolean _v =", text)
        self.assertIn("tokenBindingField.getFieldLabel().setVisible(_vis);", text)
        self.assertIn("setEnabledRecursive(tokenRow, _en);", text)
        self.assertIn('_req ? "Token *" : "Token"', text)

    def test_visible_and_required_rules_both_apply(self):
        text = self.section("RuleClientRulesSection")
        self.assertIn('_req ? "Hint *" : "Hint"', text)
        self.assertIn("hintRow).setVisible(_vis);", text)
        # mode drives four rules (token visible/required, hint visible/required)
        # but still gets a single pair of listeners.
        self.assertEqual(1, text.count("modeCombo.addModifyListener"))
        self.assertEqual(1, text.count("modeCombo.addSelectionListener"))


if __name__ == "__main__":
    unittest.main()
