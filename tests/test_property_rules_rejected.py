"""Conditional rules on activity properties are rejected, not silently dropped."""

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


PROPERTY_RULE_KEYS = (
    "visibleWhen", "visible_when", "showWhen", "show_when",
    "enabledWhen", "enabled_when", "requiredWhen", "required_when",
)


class PropertyRuleRejectionTest(unittest.TestCase):
    def test_rules_on_activity_property_are_rejected(self):
        for key in PROPERTY_RULE_KEYS:
            with self.subTest(key=key):
                with self.assertRaises(ValueError) as caught:
                    load_text(f"""
                        palette:
                          name: Props
                          package: com.example.props
                        activities:
                          - name: Call
                            properties:
                              - {{ name: token, {key}: {{ field: mode, equals: TOKEN }} }}
                        """)
                message = str(caught.exception)
                self.assertIn("property token", message)
                self.assertIn(key, message)
                self.assertIn("not supported on activity properties", message)
                self.assertIn("shared-resource fields only", message)

    def test_rule_on_shared_resource_field_still_loads(self):
        attrs = {
            "visibleWhen": "visible_when",
            "enabledWhen": "enabled_when",
            "requiredWhen": "required_when",
        }
        for key, attr in attrs.items():
            with self.subTest(key=key):
                d = load_text(f"""
                    palette:
                      name: Props
                      package: com.example.props
                    sharedResources:
                      - name: Client
                        fields:
                          - {{ name: mode, type: string, section: Connection }}
                          - {{ name: token, type: string, section: Connection, {key}: {{ field: mode, equals: TOKEN }} }}
                    activities:
                      - name: Call
                    """)
                token = next(f for f in d.shared_resources[0].fields if f.name == "token")
                rule = getattr(token, attr)
                self.assertIsNotNone(rule)
                self.assertEqual(rule.field, "mode")


if __name__ == "__main__":
    unittest.main()
