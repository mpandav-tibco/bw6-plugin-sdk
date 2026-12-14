"""Machine-readable JSON Schema for palette descriptors.

This is the canonical vocabulary: CLI validation output, editor
autocomplete, the designer UI and (later) MCP tool descriptions can all
consume it instead of re-declaring the supported keys.
"""
from __future__ import annotations

import json

from .descriptor import ACTIVITY_KINDS, FIELD_TYPES, SCHEMA_MODES

_IDENTIFIER = {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]*$"}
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
    column = {
        "type": "object",
        "required": ["name"],
        "additionalProperties": False,
        "properties": {
            "name": {"type": "string"},
            "label": {"type": "string"},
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
            "tab": {"enum": ["general", "advanced"]},
            "moduleProperty": {"type": "boolean"},
            "module_property": {"type": "boolean"},
            "resource": {"type": "string"},
            "resourceRef": {"type": "string"},
            "resourceType": {"type": "string"},
            "resource_type": {"type": "string"},
            "qname": {"type": "string"},
            "control": {"enum": ["text", "password", "combo", "checkbox", "radio"]},
            "enum": {"type": "array", "items": {"type": "string"}},
            "options": {"type": "array", "items": {"type": "string"}},
            "visibleWhen": {"$ref": "#/$defs/rule"},
        },
    }
    activity = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "description": {"type": "string"},
            "kind": {"enum": sorted(ACTIVITY_KINDS)},
            "schema": {"enum": sorted(SCHEMA_MODES)},
            "resource": _IDENTIFIER,
            "runtimeTemplate": {"type": "string"},
            "property": {"anyOf": [{"$ref": "#/$defs/property"},
                                    {"type": "array", "items": {"$ref": "#/$defs/property"}}]},
            "properties": {"anyOf": [{"$ref": "#/$defs/property"},
                                      {"type": "array", "items": {"$ref": "#/$defs/property"}}]},
            "input": {"type": "array", "items": {"$ref": "#/$defs/field"}},
            "output": {"type": "array", "items": {"$ref": "#/$defs/field"}},
            "fault": {"type": "array", "items": {"$ref": "#/$defs/field"}},
        },
    }
    shared_resource = {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _IDENTIFIER,
            "displayName": {"type": "string"},
            "display_name": {"type": "string"},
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
            "column": column,
            "field": field,
            "property": prop,
            "activity": activity,
            "sharedResource": shared_resource,
            "palette": palette,
            "demo": demo,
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
