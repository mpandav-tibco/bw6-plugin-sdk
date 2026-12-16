"""Machine-readable JSON Schema for palette descriptors.

This is the canonical vocabulary: CLI validation output, editor
autocomplete, the designer UI and (later) MCP tool descriptions can all
consume it instead of re-declaring the supported keys.
"""
from __future__ import annotations

import json

from .descriptor import ACTIVITY_KIND_ALIASES, ACTIVITY_KINDS, FIELD_TYPES, SCHEMA_MODES

_IDENTIFIER = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*$"}
_FIELD_PATH = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*(\\.[A-Za-z_][A-Za-z0-9_]*)*$"}
_SCALAR = {"type": ["string", "number", "boolean"]}


def descriptor_schema() -> dict:
    rule = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "field": {"type": "string"},
            "name": {"type": "string"},
            "equals": _SCALAR,
            "notEquals": _SCALAR,
            "not_equals": _SCALAR,
            "in": {"type": "array", "items": _SCALAR},
            "inValues": {"type": "array", "items": _SCALAR},
            "values": {"type": "array", "items": _SCALAR},
        },
        "anyOf": [{"required": ["field"]}, {"required": ["name"]}],
    }
    validation = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "regex": {"type": "string"},
            "message": {"type": "string"},
            "min": {"type": ["integer", "string"]},
            "max": {"type": ["integer", "string"]},
        },
    }
    group = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string"},
            "label": {"type": "string"},
            "collapsed": {"type": "boolean"},
        },
    }
    value_map = {
        "type": "object",
        "properties": {
            "field": {"type": "string"},
            "values": {"type": "object", "additionalProperties": _SCALAR},
        },
    }
    value_source = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "property": _IDENTIFIER,
            "resource": _IDENTIFIER,
            "field": _FIELD_PATH,
        },
        "oneOf": [
            {"required": ["property"]},
            {"required": ["resource", "field"]},
        ],
    }
    column = {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string"},
            "label": {"type": "string"},
            "type": {"enum": ["string", "password", "int", "integer", "long",
                              "short", "boolean", "bool", "double", "float",
                              "decimal"]},
            "width": {"type": "integer", "minimum": 20},
            "editor": {"enum": ["text", "checkbox"]},
        },
    }
    field = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "type": {"enum": sorted(FIELD_TYPES)},
            "label": {"type": "string"},
            "tooltip": {"type": "string"},
            "default": _SCALAR,
            "optional": {"type": "boolean"},
            "section": {"type": "string"},
            "group": {"anyOf": [{"type": "string"}, {"$ref": "#/$defs/group"}]},
            "control": {"enum": ["text", "password", "combo", "checkbox", "spinner", "keyvalue", "file"]},
            "enum": {"type": "array", "items": {"type": "string"}},
            "moduleProperty": {"type": "boolean"},
            "module_property": {"type": "boolean"},
            "hidden": {"type": "boolean"},
            "placeholder": {"type": "string"},
            "readOnly": {"type": "boolean"},
            "priority": {"type": "integer"},
            "columns": {"type": "array", "items": {"$ref": "#/$defs/column"}},
            "visibleWhen": {"$ref": "#/$defs/rule"},
            "visible_when": {"$ref": "#/$defs/rule"},
            "shownWhen": {"$ref": "#/$defs/rule"},
            "enabledWhen": {"$ref": "#/$defs/rule"},
            "enabled_when": {"$ref": "#/$defs/rule"},
            "requiredWhen": {"$ref": "#/$defs/rule"},
            "required_when": {"$ref": "#/$defs/rule"},
            "validation": {"$ref": "#/$defs/validation"},
            "valueMap": {"$ref": "#/$defs/valueMap"},
            "resourceType": {"type": "string"},
            "resource_type": {"type": "string"},
            "qname": {"type": "string"},
            "resourceFileExtension": {"type": "string"},
            "resourceViewer": {"enum": ["resource", "identity"]},
            "itemName": {"type": "string"},
            "itemType": {"enum": sorted(FIELD_TYPES - {"object", "array"})},
            "fields": {"type": "array", "items": {"$ref": "#/$defs/field"}},
        },
    }
    prop = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "label": {"type": "string"},
            "type": {"enum": ["string", "password", "int", "integer", "long", "short",
                              "boolean", "bool", "double", "float", "decimal",
                              "resourceref", "resource", "sharedresource"]},
            "default": _SCALAR,
            "tooltip": {"type": "string"},
            "tab": _IDENTIFIER,
            "moduleProperty": {"type": "boolean"},
            "module_property": {"type": "boolean"},
            "resource": {"type": "string"},
            "resourceRef": {"type": "string"},
            "resourceType": {"type": "string"},
            "resource_type": {"type": "string"},
            "qname": {"type": "string"},
            "control": {"enum": ["text", "password", "combo", "checkbox", "radio", "spinner",
                                  "file", "directory", "datetime", "table",
                                  "activityReference", "button"]},
            "fileExtensions": {"type": "array", "items": {"type": "string"}},
            "fileDialogTitle": {"type": "string"},
            "columns": {"type": "array", "items": {"$ref": "#/$defs/column"}},
            "activityFilter": {"type": "array", "items": {"type": "string"}},
            "enum": {"type": "array", "items": {"type": "string"}},
            "options": {"type": "array", "items": {"type": "string"}},
            "valuesFrom": {"$ref": "#/$defs/valueSource"},
            "validation": {"$ref": "#/$defs/validation"},
            "visibleWhen": {"$ref": "#/$defs/rule"},
            "visible_when": {"$ref": "#/$defs/rule"},
            "showWhen": {"$ref": "#/$defs/rule"},
            "enabledWhen": {"$ref": "#/$defs/rule"},
            "enabled_when": {"$ref": "#/$defs/rule"},
            "requiredWhen": {"$ref": "#/$defs/rule"},
            "required_when": {"$ref": "#/$defs/rule"},
        },
    }
    documentation_link = {
        "type": "object",
        "required": ["label", "url"],
        "additionalProperties": False,
        "properties": {
            "label": {"type": "string"},
            "url": {"type": "string", "pattern": "^https?://\\S+$"},
        },
    }
    documentation = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "overview": {"type": "string"},
            "links": {"type": "array", "items": {"$ref": "#/$defs/documentationLink"}},
        },
    }
    custom_tab = {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": _IDENTIFIER,
            "label": {"type": "string"},
        },
    }
    schema_ref = {
        "type": "object",
        "required": ["file"],
        "additionalProperties": False,
        "properties": {
            "file": {"type": "string", "minLength": 1},
            "element": {"type": "string", "minLength": 1},
            "message": {"type": "string", "minLength": 1},
        },
        "oneOf": [
            {"required": ["element"]},
            {"required": ["message"]},
        ],
    }
    custom_section = {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": _IDENTIFIER,
            "label": {"type": "string"},
        },
    }
    test_connection = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "label": {"type": "string"},
        },
    }
    activity = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "abstract": {"type": "boolean"},
            "extends": _IDENTIFIER,
            "description": {"type": "string"},
            "documentation": {"type": "string"},
            "kind": {"enum": sorted(ACTIVITY_KINDS | set(ACTIVITY_KIND_ALIASES))},
            "schema": {"enum": sorted(SCHEMA_MODES)},
            "resource": _IDENTIFIER,
            "icon": {"type": "string"},
            "runtimeTemplate": {"type": "string"},
            "customTabs": {"type": "array", "items": {"$ref": "#/$defs/customTab"}},
            "property": {"anyOf": [{"$ref": "#/$defs/property"},
                                    {"type": "array", "items": {"$ref": "#/$defs/property"}}]},
            "properties": {"anyOf": [{"$ref": "#/$defs/property"},
                                      {"type": "array", "items": {"$ref": "#/$defs/property"}}]},
            "input": {"type": "array", "items": {"$ref": "#/$defs/field"}},
            "output": {"type": "array", "items": {"$ref": "#/$defs/field"}},
            "fault": {"type": "array", "items": {"$ref": "#/$defs/field"}},
            "inputSchema": {"$ref": "#/$defs/schemaRef"},
            "outputSchema": {"$ref": "#/$defs/schemaRef"},
            "faultSchema": {"$ref": "#/$defs/schemaRef"},
        },
    }
    shared_resource = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "abstract": {"type": "boolean"},
            "extends": _IDENTIFIER,
            "displayName": {"type": "string"},
            "display_name": {"type": "string"},
            "icon": {"type": "string"},
            "customSections": {"type": "array", "items": {"$ref": "#/$defs/customSection"}},
            "testConnection": {"anyOf": [{"type": "boolean"},
                                         {"$ref": "#/$defs/testConnection"}]},
            "fields": {"type": "array", "items": {"$ref": "#/$defs/field"}},
        },
    }
    palette = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "displayName": {"type": "string"},
            "display_name": {"type": "string"},
            "package": {"type": "string"},
            "namespace": {"type": "string"},
            "version": {"type": "string"},
            "provider": {"type": "string"},
            "icon": {"type": "string"},
            "documentation": {"$ref": "#/$defs/documentation"},
        },
    }
    demo = {
        "type": "object",
        "properties": {
            "appDir": {"type": "string"},
            "app_dir": {"type": "string"},
        },
    }
    ref = {
        "type": "object",
        "required": ["ref"],
        "additionalProperties": False,
        "properties": {"ref": {"type": "string"}},
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://palettekit.dev/schema/palette-descriptor.json",
        "title": "PaletteKit palette descriptor",
        "type": "object",
        "required": ["palette", "activities"],
        "properties": {
            "schemaVersion": {"type": ["integer", "string"]},
            "palette": {"$ref": "#/$defs/palette"},
            "documentation": {"$ref": "#/$defs/documentation"},
            "demo": {"$ref": "#/$defs/demo"},
            "sharedResources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
            },
            "shared_resources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
            },
            "activities": {
                "type": "array",
                "minItems": 1,
                "items": {"oneOf": [ref, {"$ref": "#/$defs/activity"}]},
            },
        },
        "$defs": {
            "rule": rule,
            "validation": validation,
            "group": group,
            "valueMap": value_map,
            "valueSource": value_source,
            "column": column,
            "field": field,
            "property": prop,
            "customTab": custom_tab,
            "customSection": custom_section,
            "testConnection": test_connection,
            "schemaRef": schema_ref,
            "activity": activity,
            "sharedResource": shared_resource,
            "palette": palette,
            "demo": demo,
            "documentation": documentation,
            "documentationLink": documentation_link,
        },
    }


def schema_json(indent: int = 2) -> str:
    return json.dumps(descriptor_schema(), indent=indent) + "\n"


def semantic_errors(data: dict) -> list[str]:
    """Validate a parsed descriptor against the schema (empty when unavailable)."""
    try:
        import jsonschema
    except ImportError:
        return []
    validator = jsonschema.Draft202012Validator(descriptor_schema())
    errors = sorted(validator.iter_errors(data),
                    key=lambda e: [str(p) for p in e.absolute_path])
    out = []
    for error in errors:
        where = "/".join(str(p) for p in error.absolute_path) or "(root)"
        out.append(f"{where}: {error.message}")
    return out


# Keys the loader reads that are deliberately not part of the JSON Schema (the
# designer UI renders from the schema, so legacy aliases stay out of it).
# tests/test_findings_pr1.py checks that every key descriptor.py reads is in
# the schema or here.
ACCEPTED_ALIASES = frozenset({
    "showWhen", "show_when", "visible_when", "enabled_when", "required_when",
})


def unknown_keys(data: dict) -> list[str]:
    """Warn about keys the descriptor schema does not define.

    The schema itself stays permissive (legacy aliases, forward compatibility),
    so unknown keys are warnings, not errors. They usually mean a typo such as
    ``optionnal`` that would otherwise be ignored without a trace.
    """
    import difflib

    schema = descriptor_schema()
    defs = schema["$defs"]
    warnings: list[str] = []

    def resolve(node: dict) -> list[dict]:
        if "$ref" in node:
            return resolve(defs[node["$ref"].rsplit("/", 1)[-1]])
        out = []
        for key in ("oneOf", "anyOf"):
            for sub in node.get(key, []):
                out.extend(resolve(sub))
        if "properties" in node:
            out.append(node)
        return out

    def walk(value, node: dict, path: str) -> None:
        candidates = resolve(node)
        if isinstance(value, dict):
            objects = [c for c in candidates if "properties" in c]
            if not objects:
                return
            known: set[str] = set(ACCEPTED_ALIASES)
            for c in objects:
                known |= set(c["properties"])
            for key, child in value.items():
                if key not in known:
                    hint = difflib.get_close_matches(key, sorted(known), n=1)
                    suffix = f" (did you mean '{hint[0]}'?)" if hint else ""
                    warnings.append(f"{path + '/' if path else ''}{key}: unknown key{suffix}")
                    continue
                for c in objects:
                    if key in c["properties"]:
                        walk(child, c["properties"][key], f"{path + '/' if path else ''}{key}")
                        break
        elif isinstance(value, list):
            items = node.get("items")
            if items is None:
                for c in resolve(node):
                    if "items" in c:
                        items = c["items"]
                        break
            if items is None:
                # anyOf [object, array-of-object]: descend with the array branch
                for key in ("anyOf", "oneOf"):
                    for sub in node.get(key, []):
                        if sub.get("type") == "array" and "items" in sub:
                            items = sub["items"]
            if items is not None:
                for i, child in enumerate(value):
                    walk(child, items, f"{path}[{i}]")

    if isinstance(data, dict):
        walk(data, schema, "")
    return warnings
