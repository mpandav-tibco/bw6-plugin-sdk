import json
import unittest
from pathlib import Path

import yaml

from palettekit.descriptor import ACTIVITY_KIND_ALIASES, ACTIVITY_KINDS, FIELD_TYPES
from palettekit.descriptor_schema import descriptor_schema, schema_json, semantic_errors

ROOT = Path(__file__).resolve().parent.parent

try:
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None


class DescriptorSchemaTest(unittest.TestCase):
    def test_schema_shape(self):
        schema = descriptor_schema()
        self.assertEqual(schema["type"], "object")
        self.assertIn("palette", schema["required"])
        self.assertIn("field", schema["$defs"])
        json.loads(schema_json())

    def test_enums_come_from_descriptor_constants(self):
        schema = descriptor_schema()
        self.assertEqual(schema["$defs"]["activity"]["properties"]["kind"]["enum"],
                         sorted(ACTIVITY_KINDS | set(ACTIVITY_KIND_ALIASES)))
        self.assertEqual(schema["$defs"]["field"]["properties"]["type"]["enum"],
                         sorted(FIELD_TYPES))

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_examples_validate(self):
        schema = descriptor_schema()
        paths = sorted((ROOT / "examples").glob("*/palette.yaml"))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path.parent.name):
                jsonschema.validate(yaml.safe_load(path.read_text(encoding="utf-8")), schema)

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_ref_entries_and_schema_version_validate(self):
        schema = descriptor_schema()
        good = {
            "schemaVersion": 1,
            "palette": {"name": "X", "package": "com.acme.x"},
            "sharedResources": [{"ref": "./sharedresources/conn.yaml"}],
            "activities": [
                {"ref": "./activities/a.yaml"},
                {"name": "B", "output": [{"name": "ok", "type": "string"}]},
            ],
        }
        jsonschema.validate(good, schema)
        bad = {"palette": {"name": "X", "package": "com.acme.x"},
               "activities": [{"ref": "./a.yaml", "bogus": True}]}
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_invalid_descriptors_are_rejected(self):
        schema = descriptor_schema()
        for bad in (
            {"palette": {"name": "X"}, "activities": []},
            {"palette": {"name": "X"}, "activities": [{"name": "A", "kind": "nope"}]},
            {"palette": {"name": "1bad"}, "activities": [{"name": "A"}]},
        ):
            with self.subTest(bad=bad), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(bad, schema)

    @unittest.skipIf(jsonschema is None, "jsonschema not installed")
    def test_semantic_errors(self):
        good = yaml.safe_load((ROOT / "examples" / "demo-tools" / "palette.yaml").read_text())
        self.assertEqual(semantic_errors(good), [])
        bad = {"palette": {"name": "X"}, "activities": [{"name": "A", "kind": "nope"}]}
        errors = semantic_errors(bad)
        self.assertTrue(any("kind" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
