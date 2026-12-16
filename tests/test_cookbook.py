"""Every complete recipe in docs/COOKBOOK.md must load as a descriptor.

Recipes are complete ``palette.yaml`` documents marked with an HTML
comment ``<!-- cookbook:complete -->`` immediately before a fenced
``yaml`` block.  Each one is written to a temporary directory together
with the fixture files its recipe names (icons, XSD/WSDL schemas and
the ``ref:`` fragments, supplied by the small mappings below) and must
load through ``palettekit.descriptor.load``.  A second test checks that
every property key defined in the descriptor schema appears in the
cookbook text, so a new schema key cannot silently go undocumented.
"""

import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from palettekit.descriptor import load
from palettekit.descriptor_schema import (
    descriptor_schema,
    semantic_errors,
    unknown_keys,
)

ROOT = Path(__file__).resolve().parent.parent
COOKBOOK = ROOT / "docs" / "COOKBOOK.md"
SITE_BASE = "https://mpandav-tibco.github.io/bw6-plugin-sdk/"

# Files copied next to the extracted palette.yaml before loading.
# Keys are the paths the cookbook recipes name; the icon recipe uses
# icons/connection.png (the test supplies the palette PNG there).
FIXTURE_FILES = {
    "icons/palette.png": ROOT / "examples" / "ui-showcase" / "icons" / "palette.png",
    "icons/activity.png": ROOT / "examples" / "ui-showcase" / "icons" / "activity.png",
    "icons/connection.png": ROOT / "examples" / "ui-showcase" / "icons" / "palette.png",
    "schemas/orders.xsd": ROOT / "tests" / "fixtures" / "schemas" / "orders.xsd",
    "schemas/common.xsd": ROOT / "tests" / "fixtures" / "schemas" / "common.xsd",
    "schemas/service.wsdl": ROOT / "tests" / "fixtures" / "schemas" / "service.wsdl",
}

# The `ref:` recipe names these sibling files; the test supplies their
# contents (the same texts shown as separate files in the cookbook).
INLINE_FILES = {
    "sharedresources/http-connection.yaml": """\
name: HTTPConnection
displayName: HTTP Connection
fields:
  - { name: host, type: string, label: Host, default: "localhost" }
  - { name: port, type: int, label: Port, default: "8080" }
""",
    "activities/call-api.yaml": """\
name: CallApi
description: Calls an HTTP endpoint through the shared HTTP connection.
kind: sync
resource: HTTPConnection
properties:
  - { name: path, label: Path, default: "/orders" }
input:
  - { name: requestBody, type: string, optional: true }
output:
  - { name: statusCode, type: int }
""",
    "activities/poll-events.yaml": """\
activity:
  name: PollEvents
  description: Starter that polls for events using the shared HTTP connection.
  kind: starter
  resource: HTTPConnection
  properties:
    - { name: intervalSec, label: Poll Interval (s), type: int, default: "30", tab: advanced }
  output:
    - { name: eventId, type: string }
""",
}

_COMPLETE = re.compile(r"<!-- cookbook:complete -->\s*```yaml\r?\n(.*?)```", re.DOTALL)
_ALL_YAML = re.compile(r"```yaml\r?\n(.*?)```", re.DOTALL)


def _cookbook_text() -> str:
    return COOKBOOK.read_text(encoding="utf-8")


def _complete_recipes(text: str) -> list[str]:
    return _COMPLETE.findall(text)


def _schema_property_keys() -> set[str]:
    keys: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
                # A schema node: record its property names and walk each
                # property's subschema (never the mapping itself, which
                # would mistake e.g. activity's `properties` entry - a
                # subschema with `anyOf` - for a properties mapping).
                keys.update(props)
                for sub in props.values():
                    walk(sub)
                for key, value in node.items():
                    if key != "properties":
                        walk(value)
            else:
                for value in node.values():
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(descriptor_schema())
    return keys


def _populate_fixtures(directory: Path) -> None:
    for relative, source in FIXTURE_FILES.items():
        target = directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for relative, content in INLINE_FILES.items():
        target = directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    (directory / "bwapp").mkdir(parents=True, exist_ok=True)


class CookbookTest(unittest.TestCase):
    def test_first_line_is_the_h1(self):
        self.assertEqual(_cookbook_text().splitlines()[0], "# Descriptor cookbook")

    def test_every_complete_recipe_loads(self):
        recipes = _complete_recipes(_cookbook_text())
        self.assertGreaterEqual(len(recipes), 30)
        for index, recipe in enumerate(recipes):
            heading = recipe.splitlines()[0] if recipe else ""
            with self.subTest(recipe=index, heading=heading), \
                    tempfile.TemporaryDirectory() as tmp:
                directory = Path(tmp)
                _populate_fixtures(directory)
                path = directory / "palette.yaml"
                path.write_text(recipe, encoding="utf-8")
                descriptor = load(path)
                self.assertTrue(descriptor.palette.name)
                self.assertTrue(descriptor.activities)
                # The same checks `palettekit validate` runs.
                raw = yaml.safe_load(recipe)
                self.assertEqual(semantic_errors(raw), [])
                self.assertEqual(unknown_keys(raw), [])

    def test_partial_yaml_fragments_are_few(self):
        text = _cookbook_text()
        complete = len(_complete_recipes(text))
        total = len(_ALL_YAML.findall(text))
        # Only the `ref:` recipe shows separate fragment files; complete
        # recipes are preferred everywhere else.
        self.assertLessEqual(total - complete, 5)

    def test_every_schema_key_appears_in_the_cookbook(self):
        text = _cookbook_text()
        missing = sorted(key for key in _schema_property_keys() if key not in text)
        self.assertEqual(missing, [])

    def test_links_to_other_docs_are_absolute(self):
        links = re.findall(r"\]\(([^)\s]+)\)", _cookbook_text())
        self.assertTrue(links)
        for link in links:
            self.assertTrue(link.startswith(SITE_BASE), link)


if __name__ == "__main__":
    unittest.main()
