"""Activity property control generation: spinner, combo value sources, module property."""

import re
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema
from palettekit.generator import render

DESCRIPTOR = """
palette:
  name: ControlTest
  package: com.acme.bw.controltest
  namespace: http://ns.acme.com/bw/palette/controltest
  version: 1.0.0
  provider: ACME

sharedResources:
  - name: Client
    displayName: Client
    fields:
      - { name: operations, type: string, label: Operations }
      - name: advanced
        type: object
        fields:
          - { name: operations, type: string, label: Nested Operations }

activities:
  - name: Run
    kind: sync
    resource: Client
    properties:
      - { name: client, label: Client, resource: Client }
      - { name: operationName, label: Operation Name, control: combo,
          valuesFrom: { resource: Client, field: operations } }
      - { name: timeoutMs, label: Timeout, type: int, control: spinner,
          default: "0", validation: { min: 0, max: 60000 } }
      - { name: plainCount, label: Plain Count, type: int, moduleProperty: false }
      - { name: verbose, label: Verbose, type: boolean, default: "false" }
      - { name: mode, label: Mode, enum: [Fast, Safe] }
      - { name: endpoint, label: Endpoint }
    input:
      - { name: request, type: string }
    output:
      - { name: response, type: string }
"""


class PropertyControlParseTest(unittest.TestCase):
    def _load(self, text: str):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(text)
            return load(path)

    def test_spinner_and_value_source_are_parsed(self):
        d = self._load(DESCRIPTOR)
        props = {p.name: p for p in d.activities[0].properties}
        self.assertEqual(props["timeoutMs"].control, "spinner")
        self.assertEqual(props["timeoutMs"].validation, {"min": 0, "max": 60000})
        self.assertEqual(props["operationName"].values_from.resource, "Client")
        self.assertEqual(props["operationName"].values_from.field, "operations")

    def test_property_backed_value_source(self):
        d = self._load(DESCRIPTOR.replace(
            "valuesFrom: { resource: Client, field: operations }",
            "valuesFrom: { property: mode }"))
        props = {p.name: p for p in d.activities[0].properties}
        self.assertEqual(props["operationName"].values_from.property, "mode")

    def test_spinner_rejects_non_integer_type(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace(
                'type: int, control: spinner', 'type: string, control: spinner'))
        self.assertIn("spinner", str(ctx.exception))

    def test_enum_and_values_from_are_mutually_exclusive(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace(
                "control: combo,\n          valuesFrom: { resource: Client, field: operations }",
                "control: combo, enum: [A, B],\n          valuesFrom: { resource: Client, field: operations }"))
        self.assertIn("enum or valuesFrom", str(ctx.exception))

    def test_values_from_unknown_shared_resource(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace("resource: Client, field: operations",
                                          "resource: Nope, field: operations"))
        self.assertIn("not declared", str(ctx.exception))

    def test_values_from_unknown_shared_resource_field(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace("field: operations", "field: missing"))
        self.assertIn("not declared", str(ctx.exception))

    def test_values_from_unknown_property(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace(
                "valuesFrom: { resource: Client, field: operations }",
                "valuesFrom: { property: missing }"))
        self.assertIn("not declared", str(ctx.exception))

    def test_nested_shared_resource_field_path_is_parsed(self):
        d = self._load(DESCRIPTOR.replace("field: operations }",
                                          "field: advanced.operations }"))
        props = {p.name: p for p in d.activities[0].properties}
        # Nested object fields are flattened to one EMF attribute.
        self.assertEqual(props["operationName"].values_from.field, "advancedOperations")

    def test_flattened_shared_resource_field_name_is_accepted(self):
        d = self._load(DESCRIPTOR.replace("field: operations }",
                                          "field: advancedOperations }"))
        props = {p.name: p for p in d.activities[0].properties}
        self.assertEqual(props["operationName"].values_from.field, "advancedOperations")

    def test_values_from_unknown_nested_field(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace("field: operations }",
                                          "field: advanced.missing }"))
        self.assertIn("not declared", str(ctx.exception))

    def test_values_from_field_path_segments_must_be_identifiers(self):
        with self.assertRaises(ValueError) as ctx:
            self._load(DESCRIPTOR.replace("field: operations }",
                                          "field: advanced..operations }"))
        self.assertIn("valuesFrom field", str(ctx.exception))


class PropertyControlGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(DESCRIPTOR)
        cls.out = root / "ws"
        render(load(desc), cls.out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def section(cls) -> str:
        path = next(cls.out.glob("**/RunGeneralSection.java"))
        return path.read_text()

    def test_spinner_uses_native_spinner_and_module_property_binding(self):
        text = self.section()
        self.assertIn("private Spinner timeoutMs;", text)
        self.assertIn("timeoutMs = BWFieldFactory.getInstance().createSpinner(parent, 0, org.eclipse.swt.SWT.BORDER);", text)
        self.assertIn("timeoutMs.setMinimum(0);", text)
        self.assertIn("timeoutMs.setMaximum(60000);", text)
        self.assertIn("timeoutMsField = BWFieldFactory.getInstance().createAttributeBindingField("
                      "parent, AttributeBindingField.getAllModes(), timeoutMs, "
                      "PropertyTypeQnameConstants.INTEGER_PRIMITIVE, false);", text)
        self.assertIn("getBindingManager().bind(timeoutMsField, "
                      "ControlTestPackage.eINSTANCE.getRun_TimeoutMs(), getInput(), "
                      "ControlConverters.spinnerTargetToModel(), "
                      "ControlConverters.spinnerModelToTarget());", text)

    def test_plain_integer_is_a_directly_bound_spinner(self):
        text = self.section()
        self.assertIn("private Spinner plainCount;", text)
        self.assertNotIn("plainCountField", text)
        self.assertIn("getBindingManager().bind(plainCount, "
                      "ControlTestPackage.eINSTANCE.getRun_PlainCount(), getInput(), "
                      "ControlConverters.spinnerTargetToModel(), "
                      "ControlConverters.spinnerModelToTarget());", text)

    def test_checkbox_uses_five_arg_bind_with_boolean_converters(self):
        text = self.section()
        self.assertIn("private Button verbose;", text)
        self.assertIn("verboseField = BWFieldFactory.getInstance().createAttributeBindingField("
                      "parent, AttributeBindingField.getAllModes(), verbose, "
                      "PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE, false);", text)
        self.assertIn("getBindingManager().bind(verboseField, "
                      "ControlTestPackage.eINSTANCE.getRun_Verbose(), getInput(), "
                      "ControlConverters.checkBoxTargetToModel(), "
                      "ControlConverters.checkBoxModelToTarget());", text)

    def test_spinner_and_checkbox_keep_the_string_ecore_type(self):
        ecore = next(self.out.glob("**/*.activity.ecore")).read_text()
        for feature in ("TimeoutMs", "PlainCount", "Verbose"):
            match = re.search(rf'name="{feature}"[^>]*eType="([^"]+)"', ecore)
            self.assertIsNotNone(match, feature)
            self.assertTrue(match.group(1).endswith("#//EString"), (feature, match.group(1)))

    def test_control_converters_helper_is_generated(self):
        path = next(self.out.glob("**/ControlConverters.java"))
        text = path.read_text()
        # One helper per design bundle, with both directions for each kind.
        self.assertIn("org.eclipse.core.databinding.conversion.Converter<Integer, String>", text)
        self.assertIn("org.eclipse.core.databinding.conversion.Converter<String, Integer>", text)
        self.assertIn("org.eclipse.core.databinding.conversion.Converter<Boolean, String>", text)
        self.assertIn("org.eclipse.core.databinding.conversion.Converter<String, Boolean>", text)
        self.assertIn("String.valueOf(fromObject)", text)
        self.assertIn("NumberFormatException", text)
        self.assertIn("Boolean.parseBoolean(fromObject)", text)

    def test_no_control_converters_helper_without_spinner_or_checkbox(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        desc = root / "palette.yaml"
        desc.write_text("""
palette:
  name: Plain
  package: com.acme.bw.plain
  namespace: http://ns.acme.com/bw/palette/plain
  version: 1.0.0
  provider: ACME

activities:
  - name: Noop
    kind: sync
    properties:
      - { name: endpoint, label: Endpoint }
    input:
      - { name: request, type: string }
""")
        out = root / "ws"
        render(load(desc), out)
        self.assertEqual([], list(out.glob("**/ControlConverters.java")))

    def test_text_property_is_a_text_with_attribute_binding(self):
        text = self.section()
        self.assertIn("private Text endpoint;", text)
        self.assertIn("endpoint = BWFieldFactory.getInstance().createTextBox(parent);", text)
        self.assertIn("endpointField = BWFieldFactory.getInstance().createAttributeBindingField("
                      "parent, AttributeBindingField.getAllModes(), endpoint, "
                      "PropertyTypeQnameConstants.STRING_PRIMITIVE, false);", text)
        # A scalar property must not become the module/property combo.
        self.assertIn("getBindingManager().bind(endpointField, getInput(),", text)
        self.assertNotIn("PropertyField endpoint", text)

    def test_resource_property_still_uses_property_field(self):
        text = self.section()
        self.assertIn("private PropertyField client;", text)
        self.assertIn("createPropertyField(parent, BWDesignConstants.PROPERTY, CLIENT_QNAME)", text)

    def test_combo_uses_attribute_binding_and_shared_resource_values(self):
        text = self.section()
        self.assertIn("private CCombo operationName;", text)
        self.assertIn("operationNameField = BWFieldFactory.getInstance().createAttributeBindingField("
                      "parent, AttributeBindingField.getAllModes(), operationName, "
                      "PropertyTypeQnameConstants.STRING_PRIMITIVE, false);", text)
        # The activity attribute holds the process-property (BPEL variable)
        # name created by the PropertyField, not the shared-resource name.
        self.assertIn("String _resourceName = _model.getClient();", text)
        self.assertIn("getSharedResourceEObject(getInput(), _resourceName)", text)
        self.assertIn('BWResourceUtil.getSharedResourceEObject(getInput(), "Client")', text)
        self.assertIn('getEStructuralFeature("operations")', text)
        self.assertIn("populateOperationNameValues();", text)
        self.assertIn("private void populateOperationNameValues()", text)

    def test_combo_values_refresh_when_the_source_changes(self):
        text = self.section()
        # a model adapter repopulates the combo when the client reference changes
        self.assertIn("watchValues();", text)
        self.assertIn("valuesRefreshAdapter = new org.eclipse.emf.common.notify.Adapter()", text)
        self.assertIn("_feature == ControlTestPackage.eINSTANCE.getRun_Client()", text)
        self.assertIn("valuesRefreshInput.eAdapters().add(valuesRefreshAdapter);", text)
        # model notifications can arrive off the UI thread: dispatch safely
        self.assertIn("_display.asyncExec(new Runnable()", text)
        # refresh() covers shared-resource edits and cross-tab changes
        self.assertIn("public void refresh() {", text)
        self.assertIn("refreshValues();", text)
        # the adapter is removed again
        self.assertIn("valuesRefreshInput.eAdapters().remove(valuesRefreshAdapter);", text)

    def test_combo_keeps_the_current_value_selected(self):
        text = self.section()
        self.assertIn("int _index = operationName.indexOf(_current);", text)
        self.assertIn("operationName.select(_index);", text)

    def test_nested_shared_resource_values_use_the_flattened_attribute(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(DESCRIPTOR.replace("field: operations }",
                                           "field: advanced.operations }"))
        out = root / "ws"
        render(load(desc), out)
        text = next(out.glob("**/RunGeneralSection.java")).read_text()
        self.assertIn('getEStructuralFeature("advancedOperations")', text)

    def test_property_backed_combo_watches_the_source_property(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(DESCRIPTOR.replace(
            "valuesFrom: { resource: Client, field: operations }",
            "valuesFrom: { property: mode }"))
        out = root / "ws"
        render(load(desc), out)
        text = next(out.glob("**/RunGeneralSection.java")).read_text()
        self.assertIn("_feature == ControlTestPackage.eINSTANCE.getRun_Mode()", text)

    def test_values_from_resource_without_resource_ref_property_defines_watch_values(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        desc = root / "palette.yaml"
        # Activity-level `resource: Client` shorthand only: no property is a
        # resource reference, so there are no EMF source features to watch.
        desc.write_text(DESCRIPTOR.replace(
            "      - { name: client, label: Client, resource: Client }\n", ""))
        out = root / "ws"
        render(load(desc), out)
        text = next(out.glob("**/RunGeneralSection.java")).read_text()
        # Every watchValues(); call (in refresh()) must have a definition,
        # even though there are no source features to watch.
        self.assertIn("watchValues();", text)
        self.assertIn("private void watchValues()", text)

    def test_static_enum_combo_still_populates_options(self):
        text = self.section()
        self.assertIn("mode.add(\"Fast\");", text)
        self.assertIn("mode.add(\"Safe\");", text)
        self.assertIn("modeField = BWFieldFactory.getInstance().createAttributeBindingField(", text)


class SchemaModeGenerationTest(unittest.TestCase):
    def _render(self, schema: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        desc = root / "palette.yaml"
        desc.write_text(DESCRIPTOR.replace("    kind: sync", f"    kind: sync\n    schema: {schema}"))
        out = root / "ws"
        render(load(desc), out)
        return out

    def test_inline_mode_skips_input_output_editor_tabs(self):
        out = self._render("inline")
        self.assertEqual([], list(out.glob("**/*EditorSection.java")))
        self.assertEqual([], list(out.glob("**/*SchemaEditorTree.java")))
        plugin = next(out.glob("**/*.design/plugin.xml")).read_text()
        self.assertNotIn("inputEditor", plugin)
        self.assertNotIn("outputEditor", plugin)

    def test_dynamic_mode_generates_input_output_editor_tabs(self):
        out = self._render("dynamic")
        self.assertEqual(2, len(list(out.glob("**/*EditorSection.java"))))
        self.assertEqual(1, len(list(out.glob("**/*SchemaEditorTree.java"))))
        self.assertEqual(1, len(list(out.glob("**/*SchemaCreationStrategy.java"))))
        plugin = next(out.glob("**/*.design/plugin.xml")).read_text()
        self.assertIn("inputEditor", plugin)
        self.assertIn("outputEditor", plugin)


class PropertyControlSchemaTest(unittest.TestCase):
    def test_schema_lists_spinner_and_value_source(self):
        schema = descriptor_schema()
        self.assertIn("spinner", schema["$defs"]["property"]["properties"]["control"]["enum"])
        self.assertIn("valueSource", schema["$defs"])
        self.assertEqual(
            set(schema["$defs"]["valueSource"]["properties"]),
            {"property", "resource", "field"},
        )

    def test_schema_allows_a_nested_value_source_path(self):
        pattern = descriptor_schema()["$defs"]["valueSource"]["properties"]["field"]["pattern"]
        self.assertIsNotNone(re.fullmatch(pattern, "advanced.operations"))
        self.assertIsNone(re.fullmatch(pattern, "advanced..operations"))


class GraphQLExampleControlsTest(unittest.TestCase):
    """The GraphQL example applies the Invoke-style primitives."""

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        cls.descriptor = load(root / "examples" / "graphql-connector" / "palette.yaml")

    def activity(self, name: str):
        return next(a for a in self.descriptor.activities if a.name == name)

    def test_operation_name_is_a_module_property_combo_of_discovered_operations(self):
        for name in ("GraphQLQuery", "GraphQLMutation", "GraphQLAsyncRequest", "GraphQLSubscription"):
            props = {p.name: p for p in self.activity(name).properties}
            op = props["operationName"]
            self.assertEqual(op.control, "combo", name)
            self.assertEqual((op.values_from.resource, op.values_from.field),
                             ("GraphQLClient", "operations"), name)
            self.assertTrue(op.module_property, name)
            # No resource picker: the combo carries the module-property affordance.
            self.assertIsNone(op.resource, name)

    def test_timeout_override_is_an_integer_spinner_with_module_property(self):
        for name in ("GraphQLQuery", "GraphQLMutation", "GraphQLAsyncRequest"):
            props = {p.name: p for p in self.activity(name).properties}
            timeout = props["timeoutMs"]
            self.assertEqual(timeout.control, "spinner", name)
            self.assertEqual(timeout.type, "int", name)
            self.assertTrue(timeout.module_property, name)
            self.assertEqual(timeout.validation, {"min": 0, "max": 600000}, name)

    def test_the_client_exposes_the_operation_list(self):
        client = next(r for r in self.descriptor.shared_resources if r.name == "GraphQLClient")
        operations = next(f for f in client.fields if f.name == "operations")
        self.assertEqual(operations.type, "string")


if __name__ == "__main__":
    unittest.main()
