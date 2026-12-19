"""Schema-advertised alias spellings must behave exactly like their canonical key.

The JSON schema defines a few alternative spellings; the loader has to read
them too (``shownWhen`` for ``visibleWhen``, ``display_name`` for
``displayName`` and ``demo.app_dir`` for ``demo.appDir``), with the canonical
spelling winning when both are present. The last test is a guard: every
property key in the schema must be read somewhere in ``palettekit``.
"""

import ast
import tempfile
import unittest
from pathlib import Path

import yaml

from palettekit.descriptor import VisibilityRule, load
from palettekit.descriptor_schema import (
    descriptor_schema,
    semantic_errors,
    unknown_keys,
)

ROOT = Path(__file__).resolve().parent.parent

RULE = {"field": "mode", "equals": "BASIC"}
OTHER_RULE = {"field": "mode", "equals": "OAUTH"}

# Schema keys read by pattern instead of as a literal: descriptor.py builds
# f"{section}Schema" for input/output/fault, so only inputSchema happens to
# appear literally elsewhere in the package.
SCHEMA_KEY_ALLOWLIST = {"faultSchema", "outputSchema"}


def _data():
    return {
        "palette": {"name": "AliasTools", "displayName": "Alias Tools",
                    "package": "com.acme.bw.aliastools"},
        "demo": {"appDir": "bwapp"},
        "sharedResources": [
            {"name": "ApiConnection", "displayName": "API Connection",
             "fields": [
                 {"name": "mode", "type": "string", "enum": ["BASIC", "OAUTH"]},
                 {"name": "token", "type": "string"},
             ]},
        ],
        "activities": [
            {"name": "Fetch", "properties": [
                {"name": "mode", "type": "string", "enum": ["BASIC", "OAUTH"]},
                {"name": "token", "type": "string"},
            ], "input": [{"name": "orderId", "type": "string"}]},
        ],
    }


def _load_data(data):
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "palette.yaml"
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
        return load(path)


def _load_one(data):
    descriptor = _load_data(data)
    assert len(descriptor.activities) == 1
    return descriptor


class ShownWhenAliasTest(unittest.TestCase):
    def _field_rule(self, data):
        descriptor = _load_one(data)
        return descriptor.shared_resources[0].fields[1].visible_when

    def _property_rule(self, data):
        return _load_one(data).activities[0].properties[1].visible_when

    def test_field_shownWhen_matches_visibleWhen(self):
        canonical = _data()
        canonical["sharedResources"][0]["fields"][1]["visibleWhen"] = RULE
        alias = _data()
        alias["sharedResources"][0]["fields"][1]["shownWhen"] = RULE
        self.assertEqual(self._field_rule(alias), self._field_rule(canonical))
        self.assertEqual(self._field_rule(alias).equals, "BASIC")

    def test_input_field_shownWhen_matches_visibleWhen(self):
        canonical = _data()
        canonical["activities"][0]["input"][0]["visibleWhen"] = RULE
        alias = _data()
        alias["activities"][0]["input"][0]["shownWhen"] = RULE
        self.assertEqual(
            _load_one(alias).activities[0].input[0].visible_when,
            _load_one(canonical).activities[0].input[0].visible_when,
        )

    def test_property_shownWhen_matches_visibleWhen(self):
        canonical = _data()
        canonical["activities"][0]["properties"][1]["visibleWhen"] = RULE
        alias = _data()
        alias["activities"][0]["properties"][1]["shownWhen"] = RULE
        self.assertEqual(self._property_rule(alias), self._property_rule(canonical))

    def test_button_accepts_shownWhen(self):
        data = _data()
        data["activities"][0]["properties"].append(
            {"name": "refresh", "control": "button", "shownWhen": RULE})
        button = _load_one(data).activities[0].properties[-1]
        self.assertEqual(button.visible_when,
                         VisibilityRule(field="mode", equals="BASIC"))

    def test_visibleWhen_wins_over_shownWhen(self):
        data = _data()
        data["sharedResources"][0]["fields"][1]["visibleWhen"] = RULE
        data["sharedResources"][0]["fields"][1]["shownWhen"] = OTHER_RULE
        data["activities"][0]["properties"][1]["visibleWhen"] = RULE
        data["activities"][0]["properties"][1]["shownWhen"] = OTHER_RULE
        self.assertEqual(self._field_rule(data).equals, "BASIC")
        self.assertEqual(self._property_rule(data).equals, "BASIC")


class DisplayNameAliasTest(unittest.TestCase):
    def test_palette_display_name_matches_displayName(self):
        canonical = _data()
        alias = _data()
        alias["palette"].pop("displayName")
        alias["palette"]["display_name"] = "Alias Tools"
        self.assertEqual(_load_one(alias).palette.display_name,
                         _load_one(canonical).palette.display_name)

    def test_shared_resource_display_name_matches_displayName(self):
        canonical = _data()
        alias = _data()
        alias["sharedResources"][0].pop("displayName")
        alias["sharedResources"][0]["display_name"] = "API Connection"
        self.assertEqual(_load_one(alias).shared_resources[0].display_name,
                         _load_one(canonical).shared_resources[0].display_name)

    def test_displayName_wins_over_display_name(self):
        data = _data()
        data["palette"]["display_name"] = "Alias Palette"
        data["sharedResources"][0]["display_name"] = "Alias Connection"
        descriptor = _load_one(data)
        self.assertEqual(descriptor.palette.display_name, "Alias Tools")
        self.assertEqual(descriptor.shared_resources[0].display_name, "API Connection")


class DemoAppDirAliasTest(unittest.TestCase):
    @staticmethod
    def _relative(descriptor):
        # demo_app_dir is resolved by the loader; resolve the source parent too
        # so macOS /var -> /private/var temp dirs compare equal.
        return descriptor.demo_app_dir.relative_to(
            descriptor.source.parent.resolve()).as_posix()

    def test_app_dir_matches_appDir(self):
        canonical = _load_one(_data())
        alias_data = _data()
        alias_data["demo"] = {"app_dir": "bwapp"}
        self.assertEqual(self._relative(_load_one(alias_data)), self._relative(canonical))

    def test_appDir_wins_over_app_dir(self):
        data = _data()
        data["demo"]["app_dir"] = "alias-bwapp"
        self.assertEqual(self._relative(_load_one(data)), "bwapp")


class AliasValidationTest(unittest.TestCase):
    def test_alias_descriptor_is_clean(self):
        data = _data()
        data["palette"].pop("displayName")
        data["palette"]["display_name"] = "Alias Tools"
        data["sharedResources"][0].pop("displayName")
        data["sharedResources"][0]["display_name"] = "API Connection"
        data["sharedResources"][0]["fields"][1]["shownWhen"] = RULE
        data["activities"][0]["properties"][1]["shownWhen"] = RULE
        data["activities"][0]["input"][0]["shownWhen"] = RULE
        data["demo"] = {"app_dir": "bwapp"}
        self.assertEqual(semantic_errors(data), [])
        self.assertEqual(unknown_keys(data), [])
        descriptor = _load_one(data)
        self.assertEqual(descriptor.palette.display_name, "Alias Tools")
        self.assertEqual(descriptor.shared_resources[0].display_name, "API Connection")
        self.assertEqual(descriptor.demo_app_dir.name, "bwapp")


class InheritanceAliasTest(unittest.TestCase):
    def _shared(self, parent, child):
        data = _data()
        data["sharedResources"] = [
            {"name": "BaseConnection", "abstract": True, **parent,
             "fields": [{"name": "host", "type": "string"}]},
            {"name": "ApiConnection", "extends": "BaseConnection", **child,
             "fields": [{"name": "apiKey", "type": "password", "optional": True}]},
        ]
        return _load_one(data).shared_resources[0]

    def test_child_alias_overrides_parent_canonical(self):
        resource = self._shared({"displayName": "Parent Connection"},
                                {"display_name": "Child Connection"})
        self.assertEqual(resource.display_name, "Child Connection")

    def test_child_canonical_overrides_parent_alias(self):
        resource = self._shared({"display_name": "Parent Connection"},
                                {"displayName": "Child Connection"})
        self.assertEqual(resource.display_name, "Child Connection")

    def test_canonical_wins_within_child(self):
        resource = self._shared({"displayName": "Parent Connection"},
                                {"displayName": "Child Connection",
                                 "display_name": "Alias Connection"})
        self.assertEqual(resource.display_name, "Child Connection")


class SchemaKeyGuardTest(unittest.TestCase):
    """Every schema property key must be read somewhere in palettekit."""

    def test_every_schema_key_appears_in_a_palettekit_module(self):
        keys = _schema_property_keys()
        literals = _module_string_literals()
        missing = sorted(key for key in keys
                         if key not in literals and key not in SCHEMA_KEY_ALLOWLIST)
        self.assertEqual(
            missing, [],
            "schema keys nothing in palettekit reads (add the key to the loader, "
            "or allow-list it with a comment): " + ", ".join(missing),
        )


def _schema_property_keys() -> set[str]:
    keys: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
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


def _module_string_literals() -> set[str]:
    """String literals used in palettekit code (docstrings excluded)."""
    literals: set[str] = set()
    for path in (ROOT / "palettekit").rglob("*.py"):
        if path.name in ("descriptor_schema.py", "docgen_reference.py"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                                 ast.AsyncFunctionDef)):
                body = getattr(node, "body", [])
                if (body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)):
                    docstrings.add(id(body[0].value))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docstrings):
                literals.add(node.value)
    return literals


if __name__ == "__main__":
    unittest.main()
