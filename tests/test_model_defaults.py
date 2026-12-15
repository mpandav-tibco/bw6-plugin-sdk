"""Tests for EMF ``defaultValueLiteral`` emission in activity model files."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from palettekit.descriptor import Activity, Descriptor, Palette, Property
from palettekit.generator_model import write_model_files


def _descriptor(properties: list[Property]) -> Descriptor:
    return Descriptor(
        palette=Palette(
            name="AcmeConnect",
            display_name="ACME Connect",
            package="com.acme.bw.connect",
            namespace="http://ns.acme.com/bw/palette/connect",
            version="1.0.0",
            provider="ACME Corp",
        ),
        activities=[Activity(name="DoThing", kind="sync", properties=properties)],
    )


class ModelDefaultsTest(unittest.TestCase):
    def _generate(self, properties: list[Property]) -> tuple[str, ET.Element]:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            write_model_files(_descriptor(properties), out_dir)
            ecore = next(out_dir.rglob("*.activity.ecore"))
            text = ecore.read_text(encoding="utf-8")
        return text, ET.fromstring(text)

    def _features(self, root: ET.Element) -> dict[str, ET.Element]:
        return {
            element.get("name"): element
            for element in root.iter()
            if element.tag == "eStructuralFeatures"
        }

    def test_general_and_advanced_defaults_become_default_value_literal(self):
        text, root = self._generate([
            Property(name="endpoint", label="Endpoint", default="https://example.com"),
            Property(name="timeoutSec", label="Timeout", default="30", tab="advanced"),
        ])
        features = self._features(root)
        self.assertEqual(
            features["Endpoint"].get("defaultValueLiteral"), "https://example.com")
        self.assertEqual(features["TimeoutSec"].get("defaultValueLiteral"), "30")
        # The UI annotation detail is kept alongside the EMF default.
        self.assertIn('<details key="value" value="https://example.com"/>', text)
        self.assertIn('<details key="value" value="30"/>', text)

    def test_empty_default_has_no_default_value_literal(self):
        _, root = self._generate([
            Property(name="emptyDefault", label="Empty", default=""),
        ])
        feature = self._features(root)["EmptyDefault"]
        self.assertIsNone(feature.get("defaultValueLiteral"))
        self.assertNotIn("defaultValueLiteral", feature.attrib)

    def test_special_characters_are_escaped_and_round_trip(self):
        default = 'a & b <tag> "quoted"'
        text, root = self._generate([
            Property(name="special", label="Special", default=default),
        ])
        # ET.fromstring in _generate already proved the output is well-formed XML.
        features = self._features(root)
        self.assertEqual(features["Special"].get("defaultValueLiteral"), default)
        self.assertIn(
            'defaultValueLiteral="a &amp; b &lt;tag&gt; &quot;quoted&quot;"', text)
        self.assertIn(
            '<details key="value" value="a &amp; b &lt;tag&gt; &quot;quoted&quot;"/>',
            text)


if __name__ == "__main__":
    unittest.main()
