"""Characterization tests for descriptor-loader branches and error precedence.

These pin the observable behaviour (exact messages and which error wins when
several things are wrong) of ``palettekit.descriptor.load`` and its helpers.
They were added for branches not covered by the existing suite before the
loader was split into smaller helpers.
"""

import tempfile
import unittest
from pathlib import Path

import yaml

from palettekit.descriptor import load


def base_data() -> dict:
    return {
        "palette": {
            "name": "BranchTest",
            "package": "com.example.branch",
            "namespace": "http://ns.example.com/bw/palette/branch",
            "version": "1.0.0",
            "provider": "Example",
        },
        "activities": [
            {
                "name": "Call",
                "input": [{"name": "text", "type": "string"}],
                "output": [{"name": "reply", "type": "string"}],
            }
        ],
    }


def load_data(data: object) -> object:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(yaml.safe_dump(data), encoding="utf8")
        return load(path)


def with_properties(properties: object) -> dict:
    data = base_data()
    data["activities"][0]["properties"] = properties
    return data


def with_shared_fields(fields: object) -> dict:
    data = base_data()
    data["sharedResources"] = [{"name": "Conn", "fields": fields}]
    return data


def with_input(fields: object) -> dict:
    data = base_data()
    data["activities"][0]["input"] = fields
    return data


class LoaderTestCase(unittest.TestCase):
    def assert_load_fails(self, data: object, message: str) -> str:
        with self.assertRaises(ValueError) as caught:
            load_data(data)
        text = str(caught.exception)
        self.assertIn(message, text)
        return text


class FieldBranchTest(LoaderTestCase):
    def test_enum_on_non_string_field_is_rejected(self):
        self.assert_load_fails(
            with_shared_fields([{"name": "count", "type": "int", "enum": ["A"]}]),
            "field count: enum is only supported for string fields")

    def test_enum_error_precedes_item_name_error(self):
        self.assert_load_fails(
            with_shared_fields([{
                "name": "count", "type": "int", "enum": ["A"], "itemName": "bad-name",
            }]),
            "field count: enum is only supported for string fields")

    def test_unsupported_item_type_is_rejected(self):
        for item_type in ("object", "array", "bogus"):
            with self.subTest(item_type=item_type):
                self.assert_load_fails(
                    with_shared_fields([{
                        "name": "vals", "type": "array", "itemType": item_type,
                    }]),
                    f"field vals: unsupported itemType '{item_type}'")

    def test_item_type_error_precedes_nested_field_errors(self):
        self.assert_load_fails(
            with_shared_fields([{
                "name": "vals", "type": "array", "itemType": "bogus",
                "fields": [{"name": "bad-name", "type": "string"}],
            }]),
            "field vals: unsupported itemType 'bogus'")

    def test_nested_field_error_precedes_array_item_type_error(self):
        self.assert_load_fails(
            with_shared_fields([{
                "name": "vals", "type": "array", "itemType": "string",
                "fields": [{"name": "bad-name", "type": "string"}],
            }]),
            "field name must be a valid identifier")

    def test_empty_object_field_loads(self):
        descriptor = load_data(with_shared_fields([{"name": "meta", "type": "object"}]))
        field = descriptor.shared_resources[0].fields[0]
        self.assertEqual(field.type, "object")
        self.assertEqual(field.fields, [])

    def test_array_with_nested_fields_and_item_type_is_rejected(self):
        self.assert_load_fails(
            with_shared_fields([{
                "name": "vals", "type": "array", "itemType": "string",
                "fields": [{"name": "part", "type": "string"}],
            }]),
            "field vals: array with nested fields cannot also set itemType")

    def test_array_with_nested_fields_without_item_type_loads(self):
        descriptor = load_data(with_shared_fields([{
            "name": "vals", "type": "array",
            "fields": [{"name": "part", "type": "string"}],
        }]))
        self.assertEqual([f.name for f in descriptor.shared_resources[0].fields[0].fields],
                         ["part"])

    def test_duplicate_xsd_field_name_beats_accessor_clash(self):
        self.assert_load_fails(
            with_input([
                {"name": "Foo", "type": "string"},
                {"name": "Foo", "type": "string"},
            ]),
            "duplicate field name 'Foo'")

    def test_accessor_clash_for_case_variants(self):
        self.assert_load_fails(
            with_input([
                {"name": "foo", "type": "string"},
                {"name": "Foo", "type": "string"},
            ]),
            "would both become the Java accessor getFoo()")

    def test_resource_reference_error_precedes_rule_error(self):
        self.assert_load_fails(
            with_shared_fields([{
                "name": "target", "type": "string",
                "resourceType": "not-a-qname",
                "resourceFileExtension": "sslClientResource",
                "visibleWhen": {"equals": "X"},
            }]),
            "resourceType must be a QName")

    def test_field_builder_defaults_and_ignored_shapes(self):
        descriptor = load_data(with_shared_fields([{
            "name": "target", "type": "string",
            "control": " COMBO ",
            "valueMap": "not-a-mapping",
            "validation": "not-a-mapping",
            "columns": [{"name": "col"}, "junk"],
            "group": "My Group",
            "priority": 3,
        }]))
        field = descriptor.shared_resources[0].fields[0]
        self.assertEqual(field.control, "combo")
        self.assertIsNone(field.value_map)
        self.assertIsNone(field.validation)
        self.assertEqual(field.columns, [{"name": "col"}])
        self.assertEqual(field.group, {"name": "My Group"})
        self.assertEqual(field.priority, 3)


class PropertyBranchTest(LoaderTestCase):
    def test_duplicate_property_name_is_rejected(self):
        self.assert_load_fails(
            with_properties([{"name": "p"}, {"name": "p"}]),
            "duplicate property name 'p'")

    def test_non_mapping_validation_is_rejected(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "validation": "nope"}]),
            "property p: validation must be a mapping")

    def test_validation_error_precedes_unsupported_type(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "type": "bogus", "validation": "nope"}]),
            "property p: validation must be a mapping")

    def test_values_from_error_precedes_validation_and_type_errors(self):
        self.assert_load_fails(
            with_properties([{
                "name": "p", "type": "bogus", "validation": "nope",
                "valuesFrom": {"property": "other", "resource": "Client", "field": "x"},
            }]),
            "valuesFrom takes either 'property' or 'resource' + 'field', not both")

    def test_unsupported_property_type_is_rejected(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "type": "bogus"}]),
            "property p: unsupported type 'bogus'")

    def test_enum_only_for_string_property_type(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "type": "int", "enum": ["A"], "control": "bogus"}]),
            "property p: enum/options are supported only for string type")

    def test_unsupported_property_control_is_rejected(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "control": "bogus"}]),
            "property p: unsupported control 'bogus'")

    def test_spinner_with_enum_and_int_reports_enum_type_first(self):
        # The enum/type check runs before the spinner/enum check.
        self.assert_load_fails(
            with_properties([{"name": "p", "type": "int", "control": "spinner", "enum": ["A"]}]),
            "property p: enum/options are supported only for string type")

    def test_enum_and_values_from_precedes_combo_only_check(self):
        self.assert_load_fails(
            with_properties([
                {"name": "other"},
                {"name": "p", "enum": ["A"], "control": "text",
                 "valuesFrom": {"property": "other"}},
            ]),
            "property p: use enum or valuesFrom, not both")

    def test_values_from_requires_combo_control(self):
        self.assert_load_fails(
            with_properties([
                {"name": "other"},
                {"name": "p", "control": "text", "valuesFrom": {"property": "other"}},
            ]),
            "property p: valuesFrom is only supported for combo controls")

    def test_property_resource_type_needs_no_extension_but_must_be_qname(self):
        descriptor = load_data(with_properties([{
            "name": "p", "resourceType": "{http://example.com/types}Target",
        }]))
        self.assertEqual(descriptor.activities[0].properties[0].resource_type,
                         "{http://example.com/types}Target")

    def test_property_resource_error_precedes_rule_error(self):
        self.assert_load_fails(
            with_properties([{
                "name": "p", "resourceType": "not-a-qname", "visibleWhen": "junk",
            }]),
            "property p resourceType must be a QName")

    def test_single_mapping_properties_and_default_name(self):
        descriptor = load_data(with_properties({"name": "only"}))
        self.assertEqual([p.name for p in descriptor.activities[0].properties], ["only"])
        descriptor = load_data(with_properties([{}]))
        self.assertEqual([p.name for p in descriptor.activities[0].properties], ["property"])

    def test_radio_property_defaults_module_property_off(self):
        descriptor = load_data(with_properties([
            {"name": "mode", "control": "radio", "enum": ["A", "B"]},
            {"name": "plain"},
            {"name": "off", "module_property": False},
        ]))
        props = {p.name: p for p in descriptor.activities[0].properties}
        self.assertFalse(props["mode"].module_property)
        self.assertTrue(props["plain"].module_property)
        self.assertFalse(props["off"].module_property)


class PropertyRuleBranchTest(LoaderTestCase):
    def test_boolean_not_equals_must_be_true_or_false(self):
        self.assert_load_fails(
            with_properties([
                {"name": "flag", "type": "boolean"},
                {"name": "token", "visibleWhen": {"field": "flag", "notEquals": "yes"}},
            ]),
            "notEquals must be \"true\" or \"false\", got 'yes'")

    def test_boolean_in_values_must_be_true_or_false(self):
        self.assert_load_fails(
            with_properties([
                {"name": "flag", "type": "boolean"},
                {"name": "token", "visibleWhen": {"field": "flag", "in": ["yes"]}},
            ]),
            'in must be "true" or "false", got \'yes\'')

    def test_text_control_on_int_cannot_drive_rule(self):
        self.assert_load_fails(
            with_properties([
                {"name": "ctrl", "type": "int", "control": "text"},
                {"name": "token", "visibleWhen": {"field": "ctrl", "equals": "1"}},
            ]),
            "whose control 'text' cannot drive a conditional rule")

    def test_combo_control_on_int_cannot_drive_rule(self):
        self.assert_load_fails(
            with_properties([
                {"name": "ctrl", "type": "int", "control": "combo"},
                {"name": "token", "visibleWhen": {"field": "ctrl", "equals": "1"}},
            ]),
            "whose control 'combo' cannot drive a conditional rule")

    def test_visible_when_is_checked_before_enabled_when(self):
        message = self.assert_load_fails(
            with_properties([{
                "name": "token",
                "visibleWhen": {"field": "missing", "equals": "X"},
                "enabledWhen": {"field": "token", "equals": "X"},
            }]),
            "unknown property 'missing'")
        self.assertIn("property 'token' visibleWhen", message)

    def test_explicit_resource_property_cannot_drive_rule(self):
        data = with_properties([
            {"name": "ctrl", "resource": "Conn"},
            {"name": "token", "visibleWhen": {"field": "ctrl", "equals": "X"}},
        ])
        data["sharedResources"] = [{"name": "Conn", "fields": [{"name": "endpoint"}]}]
        self.assert_load_fails(data, "which is a shared-resource reference")


class LoadBranchTest(LoaderTestCase):
    def test_root_must_be_a_mapping(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(yaml.safe_dump(["just", "a", "list"]), encoding="utf8")
            with self.assertRaises(ValueError) as caught:
                load(path)
            self.assertEqual(str(caught.exception),
                             f"{path}: descriptor root must be a mapping")

    def test_missing_file_is_reported_as_failed_parse(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "missing.yaml"
            with self.assertRaises(ValueError) as caught:
                load(path)
            message = str(caught.exception)
            self.assertTrue(message.startswith(f"{path}: failed to parse YAML:"))
            self.assertIn("missing.yaml", message)

    def test_duplicate_activity_names_are_rejected(self):
        data = base_data()
        data["activities"].append(dict(data["activities"][0]))
        self.assert_load_fails(data, "activity names must be unique: ['Call', 'Call']")

    def test_duplicate_activity_check_precedes_shared_resource_errors(self):
        data = base_data()
        data["activities"].append(dict(data["activities"][0]))
        data["sharedResources"] = [{"name": "Conn"}, {"name": "Conn"}]
        self.assert_load_fails(data, "activity names must be unique")

    def test_property_resource_must_be_declared(self):
        self.assert_load_fails(
            with_properties([{"name": "p", "resource": "Missing"}]),
            "activity Call.property 'p': resource 'Missing' is not declared under sharedResources")

    def test_empty_namespace_is_rejected(self):
        data = base_data()
        data["palette"]["namespace"] = "  "
        self.assert_load_fails(data, "palette.namespace must not be empty")

    def test_empty_version_is_rejected(self):
        data = base_data()
        data["palette"]["version"] = ""
        self.assert_load_fails(data, "palette.version must not be empty")

    def test_invalid_version_is_rejected(self):
        data = base_data()
        data["palette"]["version"] = "v1"
        self.assert_load_fails(data, "palette.version 'v1' is not a valid version")

    def test_no_activity_error_precedes_palette_validation(self):
        data = base_data()
        data["palette"] = {}
        data["activities"] = []
        self.assert_load_fails(data, "descriptor must declare at least one activity")

    def test_undeclared_activity_resource_precedes_palette_validation(self):
        data = base_data()
        data["palette"] = {}
        data["activities"][0]["resource"] = "Missing"
        self.assert_load_fails(
            data,
            "activity Call: resource 'Missing' is not declared under sharedResources")

    def test_string_schema_versions_load(self):
        for version in ("1", "1.0"):
            with self.subTest(version=version):
                data = base_data()
                data["schemaVersion"] = version
                descriptor = load_data(data)
                self.assertEqual(descriptor.activities[0].name, "Call")


if __name__ == "__main__":
    unittest.main()
