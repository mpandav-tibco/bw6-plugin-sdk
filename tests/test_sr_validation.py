"""Descriptor validation for shared-resource conditional rules and BW references."""

import tempfile
import textwrap
import unittest
from pathlib import Path

from palettekit.descriptor import load


def load_text(text: str):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(textwrap.dedent(text), encoding="utf8")
        return load(path)


def descriptor(fields: str) -> str:
    """A one-resource descriptor with the given shared-resource field lines."""
    fields = textwrap.indent(textwrap.dedent(fields).strip("\n"), "      ")
    return f"""\
palette:
  name: Valid
  displayName: Valid
  package: com.example.valid
  namespace: http://ns.example.com/bw/palette/valid
  version: 1.0.0
  provider: Example

sharedResources:
  - name: Client
    displayName: Client
    fields:
{fields}

activities:
  - name: Call
    kind: sync
    schema: inline
    resource: Client
    input:
      - {{ name: text, type: string }}
    output:
      - {{ name: reply, type: string }}
"""


class ConditionalRuleValidationTest(unittest.TestCase):
    def test_rule_in_the_same_section_is_accepted(self):
        d = load_text(descriptor("""
            - { name: mode, type: string, section: Connection }
            - { name: token, type: string, section: Connection, visibleWhen: { field: mode, equals: TOKEN } }
        """))
        token = next(f for f in d.shared_resources[0].fields if f.name == "token")
        self.assertEqual(token.visible_when.field, "mode")

    def test_rule_across_sections_is_rejected(self):
        for key in ("visibleWhen", "enabledWhen", "requiredWhen"):
            with self.subTest(key=key):
                with self.assertRaises(ValueError) as caught:
                    load_text(descriptor(f"""
                        - {{ name: mode, type: string, section: Connection }}
                        - {{ name: token, type: string, section: Authentication, {key}: {{ field: mode, equals: TOKEN }} }}
                    """))
                message = str(caught.exception)
                self.assertIn("'token'", message)
                self.assertIn("'mode'", message)
                self.assertIn("Connection", message)
                self.assertIn("Authentication", message)
                self.assertIn("same section", message)

    def test_rule_with_unknown_target_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: token, type: string, section: Connection, visibleWhen: { field: missing } }
            """))
        message = str(caught.exception)
        self.assertIn("'token'", message)
        self.assertIn("'missing'", message)
        self.assertIn("unknown field", message)

    def test_rule_targeting_a_hidden_field_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: mode, type: string, section: Connection, hidden: true }
                - { name: token, type: string, section: Connection, visibleWhen: { field: mode } }
            """))
        message = str(caught.exception)
        self.assertIn("'mode'", message)
        self.assertIn("hidden", message)

    def test_rule_declared_on_a_hidden_field_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: mode, type: string, section: Connection }
                - { name: ghost, type: string, section: Connection, hidden: true, visibleWhen: { field: mode } }
            """))
        message = str(caught.exception)
        self.assertIn("'ghost'", message)
        self.assertIn("not rendered", message)

    def test_rule_targeting_an_unreadable_control_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: headers, type: string, control: keyvalue, section: Connection }
                - { name: token, type: string, section: Connection, visibleWhen: { field: headers } }
            """))
        message = str(caught.exception)
        self.assertIn("'headers'", message)
        self.assertIn("cannot be read", message)

    def test_rule_on_a_nested_field_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - name: nested
                  type: object
                  fields:
                    - { name: child, type: string, visibleWhen: { field: child } }
            """))
        self.assertIn("'nested.child'", str(caught.exception))


class ResourceTypeValidationTest(unittest.TestCase):
    def test_valid_reference_with_extension_loads(self):
        for optional in ("true", "false"):
            with self.subTest(optional=optional):
                d = load_text(descriptor(f"""
                    - {{ name: sslClient, type: string, optional: {optional},
                        resourceType: "{{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}}SSLClientConfiguration",
                        resourceFileExtension: sslclientResource }}
                """))
                f = d.shared_resources[0].fields[0]
                self.assertEqual(f.resource_type,
                                 "{http://xsd.tns.tibco.com/bw/sharedresource/trinity/models/sslclient}SSLClientConfiguration")
                self.assertEqual(f.resource_file_extension, "sslclientResource")
                self.assertEqual(f.optional, optional == "true")

    def test_malformed_qnames_are_rejected(self):
        for qname in (
            "SSLClientConfiguration",                    # no namespace/local split
            "{http://example.com/ssl}",                  # empty local name
            "{}SSLClientConfiguration",                  # empty namespace
            "{ }SSLClientConfiguration",                 # blank namespace
            "{http://example.com/ssl}SSL Client",         # whitespace in local name
        ):
            with self.subTest(qname=qname):
                with self.assertRaises(ValueError) as caught:
                    load_text(descriptor(f"""
                        - {{ name: sslClient, type: string,
                            resourceType: "{qname}", resourceFileExtension: sslclientResource }}
                    """))
                self.assertIn("QName", str(caught.exception))
                self.assertIn("sslClient", str(caught.exception))

    def test_extension_is_required_with_resource_type(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: sslClient, type: string,
                    resourceType: "{http://example.com/ssl}SSLClientConfiguration" }
            """))
        message = str(caught.exception)
        self.assertIn("sslClient", message)
        self.assertIn("resourceFileExtension", message)

    def test_extension_without_resource_type_is_rejected(self):
        with self.assertRaises(ValueError) as caught:
            load_text(descriptor("""
                - { name: trustStore, type: string, resourceFileExtension: sslclientResource }
            """))
        self.assertIn("without resourceType", str(caught.exception))

    def test_malformed_extension_is_rejected(self):
        for extension in ("bad extension", "../evil", ".hidden", "a/b"):
            with self.subTest(extension=extension):
                with self.assertRaises(ValueError) as caught:
                    load_text(descriptor(f"""
                        - {{ name: sslClient, type: string,
                            resourceType: "{{http://example.com/ssl}}SSLClientConfiguration",
                            resourceFileExtension: "{extension}" }}
                    """))
                self.assertIn("resourceFileExtension", str(caught.exception))

    def test_property_resource_type_is_validated(self):
        with self.assertRaises(ValueError) as caught:
            load_text("""
palette:
  name: Props
  package: com.example.props
activities:
  - name: Call
    properties:
      - { name: target, resourceType: "not-a-qname" }
""")
        self.assertIn("property target resourceType", str(caught.exception))

    def test_valid_property_resource_type_loads(self):
        d = load_text("""
palette:
  name: Props
  package: com.example.props
activities:
  - name: Call
    properties:
      - { name: target, resourceType: "{http://example.com/types}Target" }
""")
        self.assertEqual(d.activity.properties[0].resource_type, "{http://example.com/types}Target")


if __name__ == "__main__":
    unittest.main()
