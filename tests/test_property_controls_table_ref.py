"""Table and activity-reference controls on activity properties."""

import tempfile
import textwrap
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, unknown_keys
from palettekit.generator import render
from palettekit.sharedresource import generate_shared_resources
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
  name: Tables
  displayName: Tables
  package: com.example.tables
  namespace: http://ns.example.com/bw/palette/tables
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


TABLE_REF_DESCRIPTOR = """\
palette:
  name: Tables
  displayName: Tables
  package: com.example.tables
  namespace: http://ns.example.com/bw/palette/tables
  version: 1.0.0
  provider: Example
activities:
  - name: Call
    kind: sync
    schema: inline
    properties:
      - { name: useExtras, label: Use Extras, type: boolean, default: "true" }
      - name: headers
        label: Headers
        control: table
        tooltip: HTTP headers sent with the call.
        columns:
          - { name: name, label: Name, type: string, width: 200 }
          - { name: value, label: Value, type: string }
          - { name: retries, label: Retries, type: int }
          - { name: enabled, label: Enabled, type: boolean, editor: checkbox }
        visibleWhen: { field: useExtras, equals: true }
      - name: targetActivity
        label: Target Activity
        control: activityReference
        activityFilter: [Timer, Invoke]
        tooltip: Activity to signal.
        requiredWhen: { field: useExtras, equals: true }
      - { name: anyActivity, label: Any Activity, control: activityReference }
    input:
      - { name: text, type: string }
    output:
      - { name: reply, type: string }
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


def render_section(text: str, td: Path) -> str:
    out = render_workspace(text, td)
    return next(out.glob("**/CallGeneralSection.java")).read_text(encoding="utf8")


class TableRefParsingTest(unittest.TestCase):
    def test_valid_table_and_activity_reference_parse(self):
        props = load_text(TABLE_REF_DESCRIPTOR).activity.properties
        by_name = {p.name: p for p in props}
        headers = by_name["headers"]
        self.assertEqual(headers.control, "table")
        self.assertFalse(headers.module_property)
        self.assertEqual([c.name for c in headers.columns],
                         ["name", "value", "retries", "enabled"])
        self.assertEqual(headers.columns[0].label, "Name")
        self.assertEqual(headers.columns[0].width, 200)
        self.assertEqual(headers.columns[1].type, "string")
        self.assertEqual(headers.columns[2].type, "int")
        self.assertEqual(headers.columns[3].type, "boolean")
        self.assertEqual(headers.columns[3].editor, "checkbox")
        target = by_name["targetActivity"]
        self.assertEqual(target.control, "activityReference")
        self.assertEqual(target.activity_filter, ["Timer", "Invoke"])
        self.assertFalse(target.module_property)
        any_activity = by_name["anyActivity"]
        self.assertEqual(any_activity.control, "activityReference")
        self.assertEqual(any_activity.activity_filter, [])

    def test_activity_reference_control_name_is_case_insensitive(self):
        props = load_properties(
            "- { name: t, label: T, control: ActivityReference }\n"
            "- { name: t2, label: T2, control: TABLE, columns: [{ name: a }] }")
        self.assertEqual(props["t"].control, "activityReference")
        self.assertEqual(props["t2"].control, "table")

    def test_table_requires_columns(self):
        for columns in ("", "columns: []\n"):
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: headers
                          label: Headers
                          control: table
                          {columns}"""))
                self.assertIn("columns", str(caught.exception))

    def test_table_columns_must_be_a_list_of_mappings(self):
        for columns in ("columns: headers\n", "columns: [name]\n"):
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: headers
                          label: Headers
                          control: table
                          {columns}"""))
                self.assertIn("columns", str(caught.exception))

    def test_column_needs_a_valid_unique_name(self):
        bad = [
            "[{ label: Name }]",
            "[{ name: 1name }]",
            "[{ name: class }]",
            "[{ name: a }, { name: a }]",
            "[{ name: sku }, { name: Sku }]",
        ]
        for columns in bad:
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: headers
                          label: Headers
                          control: table
                          columns: {columns}"""))
                self.assertIn("headers", str(caught.exception))

    def test_column_type_editor_width_and_unknown_keys_are_validated(self):
        bad = [
            "[{ name: a, type: object }]",
            "[{ name: a, type: array }]",
            "[{ name: a, type: nonsense }]",
            "[{ name: a, editor: dropdown }]",
            "[{ name: a, width: 0 }]",
            "[{ name: a, width: wide }]",
            "[{ name: a, bogus: true }]",
        ]
        for columns in bad:
            with self.subTest(columns=columns):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: headers
                          label: Headers
                          control: table
                          columns: {columns}"""))
                self.assertIn("headers", str(caught.exception))

    def test_columns_only_for_table_control(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(
                "- { name: p, label: P, control: text, columns: [{ name: a }] }")
        self.assertIn("columns", str(caught.exception))

    def test_activity_filter_only_for_activity_reference(self):
        for prop in (
            "- { name: p, label: P, control: text, activityFilter: [Timer] }",
            "- name: p\n  label: P\n  control: table\n"
            "  columns: [{ name: a }]\n  activityFilter: [Timer]",
        ):
            with self.subTest(prop=prop):
                with self.assertRaises(ValueError) as caught:
                    load_properties(prop)
                self.assertIn("activityFilter", str(caught.exception))

    def test_activity_filter_must_be_nonempty_strings(self):
        for filt in ("activityFilter: Timer", 'activityFilter: [""]',
                     "activityFilter: [1]", 'activityFilter: ["  "]'):
            with self.subTest(filt=filt):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: p
                          label: P
                          control: activityReference
                          {filt}"""))
                self.assertIn("activityFilter", str(caught.exception))

    def test_table_and_reference_require_string_type(self):
        for control in ("table", "activityReference"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: p
                          label: P
                          type: int
                          control: {control}
                          columns: [{{ name: a }}]"""))
                self.assertIn(control, str(caught.exception))

    def test_table_and_reference_reject_enum_and_values_from(self):
        cases = [
            "- { name: p, label: P, control: table, columns: [{ name: a }], enum: [A] }",
            "- { name: p, label: P, control: activityReference, enum: [A] }",
            "- { name: src, label: Src }\n"
            "- { name: p, label: P, control: table, columns: [{ name: a }],"
            " valuesFrom: { property: src } }",
            "- { name: src, label: Src }\n"
            "- { name: p, label: P, control: activityReference,"
            " valuesFrom: { property: src } }",
        ]
        for prop in cases:
            with self.subTest(prop=prop):
                with self.assertRaises(ValueError) as caught:
                    load_properties(prop)
                message = str(caught.exception)
                self.assertTrue("enum" in message or "valuesFrom" in message, message)

    def test_table_and_reference_reject_resource_references(self):
        for extra in ('resourceType: "{http://example.com/types}Target"',
                      "resource: SomeResource"):
            with self.subTest(extra=extra):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: p
                          label: P
                          control: activityReference
                          {extra}"""))
                self.assertIn("resource", str(caught.exception))

    def test_table_and_reference_reject_module_property_true(self):
        for control in ("table", "activityReference"):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: p
                          label: P
                          control: {control}
                          moduleProperty: true
                          columns: [{{ name: a }}]"""))
                message = str(caught.exception)
                self.assertIn(control, message)
                self.assertIn("moduleProperty", message)

    def test_table_rejects_a_default(self):
        with self.assertRaises(ValueError) as caught:
            load_properties(textwrap.dedent("""\
                - name: headers
                  label: Headers
                  control: table
                  default: "name=value"
                  columns: [{ name: a }]
                """))
        self.assertIn("default", str(caught.exception))

    def test_table_and_reference_cannot_drive_rules(self):
        for control, extra in (("table", "columns: [{ name: a }]"),
                               ("activityReference", "")):
            with self.subTest(control=control):
                with self.assertRaises(ValueError) as caught:
                    load_properties(textwrap.dedent(f"""\
                        - name: ctrl
                          label: Ctrl
                          control: {control}
                          {extra}
                        - {{ name: token, label: Token,
                            visibleWhen: {{ field: ctrl, equals: X }} }}
                        """))
                message = str(caught.exception)
                self.assertIn("'ctrl'", message)
                self.assertIn("cannot drive a conditional rule", message)

    def test_schema_lists_table_controls_and_keys(self):
        schema = descriptor_schema()
        control_enum = schema["$defs"]["property"]["properties"]["control"]["enum"]
        for control in ("table", "activityReference"):
            self.assertIn(control, control_enum)
        prop_keys = schema["$defs"]["property"]["properties"]
        for key, expected in (
                ("columns", {"type": "array", "items": {"$ref": "#/$defs/column"}}),
                ("activityFilter", {"type": "array", "items": {"type": "string"}})):
            prop = prop_keys[key]
            self.assertEqual(
                {k: v for k, v in prop.items() if k != "description"}, expected, key)
            self.assertTrue(prop.get("description", "").strip(), key)
        column_keys = schema["$defs"]["column"]["properties"]
        self.assertIn("type", column_keys)

    def test_table_keys_are_known_schema_keys(self):
        data = {"palette": {"name": "X"},
                "activities": [{"name": "A",
                                "properties": [{"name": "p", "control": "table",
                                                "columns": [{"name": "a",
                                                             "type": "string"}]},
                                               {"name": "q",
                                                "control": "activityReference",
                                                "activityFilter": ["Timer"]}]}]}
        self.assertEqual(unknown_keys(data), [])


class TableRefGenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.ws = render_workspace(TABLE_REF_DESCRIPTOR, cls.root)
        cls.section = next(
            cls.ws.glob("**/CallGeneralSection.java")).read_text(encoding="utf8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_model_bundle_imports_ecore_util_for_row_containment(self):
        # The generated model impl uses org.eclipse.emf.ecore.util classes
        # (EObjectContainmentEList); OSGi needs the package import at runtime.
        manifest = next(self.ws.glob("*.model/META-INF/MANIFEST.MF"))
        self.assertIn("org.eclipse.emf.ecore.util",
                      manifest.read_text(encoding="utf8"))

    def test_table_uses_table_field_with_column_labels(self):
        text = self.section
        self.assertIn(
            "private com.tibco.bw.design.field.TableField headers;", text)
        self.assertIn(
            'headers = BWFieldFactory.getInstance().createTableField(headersCell, '
            'new String[] {"Name", "Value", "Retries", "Enabled"});', text)
        self.assertIn(
            "headers.setContentProvider("
            "org.eclipse.jface.viewers.ArrayContentProvider.getInstance());", text)
        self.assertIn("headers.setLableProvider(", text)
        self.assertIn("headers.setCellModifier(", text)
        self.assertIn("org.eclipse.jface.viewers.TextCellEditor(headers)", text)
        self.assertIn("org.eclipse.jface.viewers.CheckboxCellEditor(headers)", text)
        self.assertIn("headers.setToolTipText(", text)

    def test_table_row_editing_and_add_remove(self):
        text = self.section
        self.assertIn("private void addHeadersRow()", text)
        self.assertIn("private void removeHeadersSelected()", text)
        self.assertIn("private void applyHeadersColumn(", text)
        self.assertIn("item.setRetries(", text)
        self.assertIn("item.setEnabled(Boolean.parseBoolean(value))", text)
        # typed EMF row factory + containment list access
        self.assertIn(
            ".createCallHeadersEntry()", text)
        self.assertIn("model.getHeaders().add(row)", text)
        self.assertIn("model.getHeaders().removeAll(", text)
        self.assertIn(
            "headers.getViewer().setInput(((Call) getInput()).getHeaders());", text)

    def test_activity_reference_uses_factory_with_filter(self):
        text = self.section
        self.assertIn(
            "private com.tibco.bw.design.field.ActivityReferenceField targetActivity;",
            text)
        self.assertIn(
            "targetActivity = BWFieldFactory.getInstance()"
            ".createActivityReferenceField(targetActivityRow, "
            "new org.eclipse.jface.viewers.IFilter() {", text)
        self.assertIn(".eClass().getName()", text)
        self.assertIn(
            'java.util.Arrays.asList("Timer", "Invoke").contains(typeName)', text)
        # empty filter accepts every activity
        self.assertIn(
            "anyActivity = BWFieldFactory.getInstance()"
            ".createActivityReferenceField(parent, "
            "new org.eclipse.jface.viewers.IFilter() {", text)
        self.assertIn("return true;", text)

    def test_activity_reference_binds_with_activity_strategy(self):
        text = self.section
        self.assertIn(
            "getBindingManager().bind(targetActivity, "
            "TablesPackage.eINSTANCE.getCall_TargetActivity(), getInput(), "
            "BWFieldFactory.getInstance()"
            ".getActivityTargetToModelUpdateValueStrategy(), null);", text)

    def test_table_and_reference_rule_targets_use_row_wrapping(self):
        text = self.section
        self.assertIn(
            "headersRow = BWFieldFactory.getInstance().createComposite(parent, 2);",
            text)
        self.assertIn("headersRow.setVisible(_v);", text)
        self.assertIn(
            "targetActivityRow = BWFieldFactory.getInstance()"
            ".createComposite(parent, 2);", text)
        self.assertIn("targetActivityLabel.setText(", text)

    def test_ecore_has_containment_entry_and_string_reference(self):
        ecore = next(self.ws.glob("**/*.activity.ecore"))
        root = ET.parse(ecore).getroot()
        # eClassifiers/eStructuralFeatures carry no namespace prefix in the file
        xsi_type = "{http://www.w3.org/2001/XMLSchema-instance}type"
        classifiers = {c.get("name"): c
                       for c in root.findall("eClassifiers")
                       if c.get(xsi_type) == "ecore:EClass"}
        self.assertIn("Call", classifiers)
        self.assertIn("CallHeadersEntry", classifiers)
        features = {
            f.get("name"): f
            for f in classifiers["Call"].findall("eStructuralFeatures")}
        ref = features["Headers"]
        self.assertEqual(
            ref.get("{http://www.w3.org/2001/XMLSchema-instance}type"),
            "ecore:EReference")
        self.assertEqual(ref.get("containment"), "true")
        self.assertEqual(ref.get("upperBound"), "-1")
        self.assertEqual(ref.get("eType"), "#//CallHeadersEntry")
        # the activity-reference property stays a plain string attribute
        target = features["TargetActivity"]
        self.assertEqual(
            target.get("{http://www.w3.org/2001/XMLSchema-instance}type"),
            "ecore:EAttribute")
        self.assertIn("EString", target.get("eType"))
        row_features = {
            f.get("name"): f
            for f in classifiers["CallHeadersEntry"].findall(
                "eStructuralFeatures")}
        self.assertEqual(set(row_features),
                         {"name", "value", "retries", "enabled"})
        self.assertIn("EString", row_features["name"].get("eType"))
        self.assertIn("EInt", row_features["retries"].get("eType"))
        self.assertIn("EBoolean", row_features["enabled"].get("eType"))

    def test_genmodel_matches_ecore(self):
        genmodel = next(self.ws.glob("**/*.activity.genmodel"))
        text = genmodel.read_text(encoding="utf8")
        ET.fromstring(text)  # well-formed XML
        self.assertIn(
            'ecoreFeature="ecore:EReference '
            'tables.activity.ecore#//Call/Headers"', text)
        self.assertIn('children="true"', text)
        self.assertIn('ecoreClass="tables.activity.ecore#//CallHeadersEntry"', text)
        self.assertIn(
            'ecoreFeature="ecore:EAttribute '
            'tables.activity.ecore#//CallHeadersEntry/retries"', text)

    def test_runtime_stub_lists_typed_table_accessor(self):
        stub = next(self.ws.glob("**/CallSynchronousActivity.java")).read_text(
            encoding="utf8")
        self.assertIn("activityConfig.getHeaders()", stub)
        self.assertIn("activityConfig.getTargetActivity()", stub)
        self.assertNotIn("getHeadersRows", stub)


BW_HOME = bw_home()


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class TableRefCompileTest(unittest.TestCase):
    """The generated table/reference sections compile against real BW."""

    def test_generated_table_reference_code_compiles(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(TABLE_REF_DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()


class SharedResourceModelImportsTest(unittest.TestCase):
    def test_shared_resource_model_bundle_imports_ecore_util(self):
        # A table property makes the shared-resource model use
        # EObjectContainmentEList; without the import the resource editor
        # fails with NoClassDefFoundError at runtime in Studio.
        repo = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            descriptor = load(repo / "examples" / "ui-showcase" / "palette.yaml")
            generate_shared_resources(descriptor, out)
            manifests = [m for m in out.glob("**/META-INF/MANIFEST.MF")
                         if "sharedresource" in m.parent.parent.name
                         and m.parent.parent.name.endswith(".model")]
            self.assertTrue(manifests)
            for m in manifests:
                self.assertIn("org.eclipse.emf.ecore.util",
                              m.read_text(encoding="utf8"))

    def test_shared_resource_bundles_carry_qualifier_placeholder(self):
        # p2 keys artifacts by version; a fixed 1.0.0 means a rebuilt
        # shared-resource bundle is never reinstalled into Studio.
        repo = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            descriptor = load(repo / "examples" / "ui-showcase" / "palette.yaml")
            generate_shared_resources(descriptor, out)
            checked = 0
            for m in out.glob("*sharedresource*/META-INF/MANIFEST.MF"):
                self.assertIn("Bundle-Version: 1.0.0.qualifier",
                              m.read_text(encoding="utf8"), m.parent.parent.name)
                checked += 1
            self.assertGreaterEqual(checked, 3)
            for f in out.glob("*sharedresource*.feature/feature.xml"):
                self.assertIn('version="1.0.0.qualifier"',
                              f.read_text(encoding="utf8"))
