"""The schema descriptions and the generated reference must stay in sync.

``palettekit/descriptor_schema.py`` is the single vocabulary: every key
needs a description there, ``docs/palette.schema.json`` is that schema
serialized, and ``docs/DESCRIPTOR-REFERENCE.md`` is rendered from it by
``palettekit/docgen_reference.py``. When a failure points at stale
generated docs, regenerate both with:

    python tools/gen_descriptor_reference.py
    python bin/palettekit schema -o docs/palette.schema.json
"""

import json
import unittest
from pathlib import Path

from palettekit.descriptor_schema import descriptor_schema, schema_json
from palettekit.docgen_reference import render_descriptor_reference

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_JSON = ROOT / "docs" / "palette.schema.json"
REFERENCE_MD = ROOT / "docs" / "DESCRIPTOR-REFERENCE.md"

REGENERATE = (
    "regenerate with:\n"
    "  python tools/gen_descriptor_reference.py\n"
    "  python bin/palettekit schema -o docs/palette.schema.json"
)


def _iter_properties(node, path=""):
    """Yield ``(path, key, property_schema)`` for every schema property."""
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict):
            for key, prop in props.items():
                yield (f"{path}/{key}" if path else key, key, prop)
        for key, value in node.items():
            if key != "properties":
                yield from _iter_properties(value, f"{path}/{key}" if path else key)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _iter_properties(item, f"{path}[{index}]")


def _normalised(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


class DescriptorReferenceTest(unittest.TestCase):
    def test_every_property_has_a_description(self):
        missing = []
        for path, _key, prop in _iter_properties(descriptor_schema()):
            description = prop.get("description") if isinstance(prop, dict) else None
            if not isinstance(description, str) or not description.strip():
                missing.append(path)
        self.assertEqual(
            missing, [],
            "schema properties without a description: "
            + ", ".join(sorted(set(missing)))
            + f"\nadd a description in palettekit/descriptor_schema.py, then {REGENERATE}",
        )

    def test_palette_schema_json_matches_descriptor_schema(self):
        self.assertTrue(SCHEMA_JSON.is_file(), f"missing {SCHEMA_JSON}; {REGENERATE}")
        text = _normalised(SCHEMA_JSON.read_text(encoding="utf-8"))
        self.assertEqual(
            json.loads(text), descriptor_schema(),
            f"docs/palette.schema.json differs from descriptor_schema(); {REGENERATE}",
        )
        self.assertEqual(
            text, _normalised(schema_json()),
            f"docs/palette.schema.json formatting differs from schema_json(); {REGENERATE}",
        )

    def test_descriptor_reference_matches_generator(self):
        self.assertTrue(REFERENCE_MD.is_file(), f"missing {REFERENCE_MD}; {REGENERATE}")
        actual = _normalised(REFERENCE_MD.read_text(encoding="utf-8"))
        self.assertEqual(
            actual, _normalised(render_descriptor_reference()),
            f"docs/DESCRIPTOR-REFERENCE.md differs from the generator output; {REGENERATE}",
        )

    def test_every_schema_key_appears_in_the_reference(self):
        self.assertTrue(REFERENCE_MD.is_file(), f"missing {REFERENCE_MD}; {REGENERATE}")
        reference = _normalised(REFERENCE_MD.read_text(encoding="utf-8"))
        keys = {key for _path, key, _prop in _iter_properties(descriptor_schema())}
        missing = sorted(key for key in keys if f"`{key}`" not in reference)
        self.assertEqual(
            missing, [],
            "schema keys missing from docs/DESCRIPTOR-REFERENCE.md: "
            + ", ".join(missing)
            + f"\n{REGENERATE}",
        )


if __name__ == "__main__":
    unittest.main()
