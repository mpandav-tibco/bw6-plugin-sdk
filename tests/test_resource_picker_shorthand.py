"""The activity-level ``resource:`` shorthand only picks a plain first property.

A property with a declared non-string type, a default, a control, an enum or
``valuesFrom`` is an ordinary field: it must never silently become a
shared-resource picker. Descriptor validation and the section generator share
one helper, so they must always agree.
"""

import io
import tempfile
import textwrap
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from palettekit.cli import main as cli_main
from palettekit.descriptor import (
    implicit_resource_picker,
    is_resource_ref_property,
    load,
    resource_picker_warnings,
)
from palettekit.generator_sections import _prop_is_resource_ref, _prop_resource_name
from palettekit.render_model import build_render_model


def load_text(text: str):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(textwrap.dedent(text), encoding="utf8")
        return load(path)


def descriptor_with_properties(properties: str, resource: str = "Link") -> str:
    properties = textwrap.indent(textwrap.dedent(properties).strip("\n"), "      ")
    return f"""\
palette:
  name: Picker
  displayName: Picker
  package: com.example.picker
  namespace: http://ns.example.com/bw/palette/picker
  version: 1.0.0
  provider: Example
sharedResources:
  - name: Link
    displayName: Link
    fields:
      - {{ name: host, type: string }}
activities:
  - name: Call
    kind: sync
    schema: inline
    resource: {resource}
    properties:
{properties}
    output:
      - {{ name: ok, type: string }}
"""


class ImplicitResourcePickerTest(unittest.TestCase):
    def assert_picker(self, descriptor, expected: str | None):
        activity = descriptor.activities[0]
        picker = implicit_resource_picker(activity)
        self.assertEqual(picker.name if picker else None, expected)
        rm = build_render_model(descriptor, activity=activity)
        # the descriptor and generator_sections packages must agree on every property.
        for prop in activity.properties:
            self.assertEqual(
                _prop_is_resource_ref(rm, prop),
                is_resource_ref_property(activity, prop),
                prop.name,
            )
        return activity, rm

    def test_typeless_default_free_first_property_is_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: link, label: Link, moduleProperty: true }
            - { name: path, label: Path, default: "/orders" }
        """))
        activity, rm = self.assert_picker(descriptor, "link")
        first, second = activity.properties
        self.assertTrue(is_resource_ref_property(activity, first))
        self.assertFalse(is_resource_ref_property(activity, second))
        self.assertEqual(_prop_resource_name(rm, first), "Link")
        self.assertIsNone(_prop_resource_name(rm, second))
        self.assertEqual(resource_picker_warnings(descriptor), [])

    def test_explicit_string_type_is_still_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: link, label: Link, type: string }
        """))
        self.assert_picker(descriptor, "link")

    def test_boolean_first_property_is_not_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
            - { name: retryCount, label: Retries, default: "3" }
        """))
        activity, rm = self.assert_picker(descriptor, None)
        self.assertFalse(is_resource_ref_property(activity, activity.properties[0]))
        self.assertIsNone(_prop_resource_name(rm, activity.properties[0]))

    def test_typed_first_property_is_not_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: count, label: Count, type: int }
        """))
        self.assert_picker(descriptor, None)

    def test_defaulted_first_property_is_not_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: topic, label: Topic, default: demo }
        """))
        self.assert_picker(descriptor, None)

    def test_control_first_property_is_not_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: configFile, label: Config File, control: file }
        """))
        self.assert_picker(descriptor, None)

    def test_enum_first_property_is_not_the_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: method, label: Method, enum: [GET, POST] }
        """))
        self.assert_picker(descriptor, None)

    def test_explicit_property_resource_always_wins(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
            - { name: otherLink, label: Other Link, resource: Link }
        """))
        activity, rm = self.assert_picker(descriptor, None)
        strict, other = activity.properties
        self.assertFalse(is_resource_ref_property(activity, strict))
        self.assertTrue(is_resource_ref_property(activity, other))
        self.assertEqual(_prop_resource_name(rm, other), "Link")
        self.assertEqual(resource_picker_warnings(descriptor), [])


class ResourcePickerWarningTest(unittest.TestCase):
    def test_warning_when_resource_has_no_picker(self):
        descriptor = load_text(descriptor_with_properties("""
            - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
        """))
        self.assertEqual(resource_picker_warnings(descriptor), [
            "activity Call binds shared resource Link but has no picker property; "
            "add { name: link, resource: Link } so the resource can be chosen in Studio",
        ])

    def test_validate_prints_the_warning_and_still_succeeds(self):
        text = descriptor_with_properties("""
            - { name: strictMode, label: Strict mode, type: boolean, default: "true" }
        """)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(text, encoding="utf8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = cli_main(["validate", "-d", str(path)])
        self.assertEqual(code, 0)
        printed = out.getvalue()
        self.assertIn("[palettekit] VALID:", printed)
        self.assertIn(
            "warning: activity Call binds shared resource Link but has no picker "
            "property; add { name: link, resource: Link } so the resource can be "
            "chosen in Studio",
            printed,
        )


if __name__ == "__main__":
    unittest.main()
