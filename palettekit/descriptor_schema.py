"""Machine-readable JSON Schema for palette descriptors.

This is the canonical vocabulary: CLI validation output, editor
autocomplete, the designer UI and (later) MCP tool descriptions can all
consume it instead of re-declaring the supported keys.

Every property carries a ``description`` (consumed by
``palettekit/docgen_reference.py`` to render ``docs/DESCRIPTOR-REFERENCE.md``
and by editors/UI as help text). Descriptions describe what the loader in
:mod:`palettekit.descriptor` does with the key; adding one never changes
validation behaviour (types, required lists and enums stay as they were).
"""
from __future__ import annotations

import json

from .descriptor import ACTIVITY_KIND_ALIASES, ACTIVITY_KINDS, SCHEMA_MODES
from .descriptor_schema_defs import (
    _IDENTIFIER,
    _column_schema,
    _custom_section_schema,
    _custom_tab_schema,
    _desc,
    _documentation_link_schema,
    _documentation_schema,
    _field_schema,
    _group_schema,
    _property_schema,
    _rule_schema,
    _schema_ref_schema,
    _test_connection_schema,
    _validation_schema,
    _value_map_schema,
    _value_source_schema,
)


def _activity_base_properties() -> dict:
    """Activity identity, kind, resource and tab properties."""
    return {
        "name": _desc(_IDENTIFIER,
                      "Activity type name; becomes the bw.<palette>.<activity> activity ID, the "
                      "generated class prefixes and the schema element names. Must be an "
                      "identifier and not a reserved Java word (case-insensitively)."),
        "abstract": {"type": "boolean",
                     "description": "True marks a template-only entry: validated at load "
                     "(including properties or fields only a descendant uses) but never "
                     "generated - no bundles, registration entries, logic stubs, plan or docs "
                     "pages. An abstract entry that is never extended is allowed and simply "
                     "unused. Defaults to false."},
        "extends": _desc(_IDENTIFIER,
                         "Name of a single parent activity in the same palette to inherit from "
                         "(single inheritance; chains such as A <- B <- C work). The child keeps "
                         "its own name, inherits unset scalar keys, and properties/input/output/"
                         "fault/customTabs merge by entry name. A child kind that contradicts "
                         "the parent's effective kind is rejected."),
        "description": {"type": "string",
                        "description": "Short palette tooltip for the activity. Defaults to the "
                        "activity name."},
        "documentation": {"type": "string",
                          "description": "Longer description (a plain string) shown under "
                          "description on the activity's generated-docs page; used only by the "
                          "HTML user guide. Defaults to empty."},
        "kind": {"enum": sorted(ACTIVITY_KINDS | set(ACTIVITY_KIND_ALIASES)),
                 "description": "Activity kind: async, signalin (aliases signal-in and signal_in, "
                 "normalized to signalin), starter (event source) or sync. Defaults to sync."},
        "schema": {"enum": sorted(SCHEMA_MODES),
                   "description": "Schema mode: dynamic (elements are selected at design time in "
                   "the Input/Output Editor; editor artifacts are generated) or inline (the "
                   "input/output/fault lists are the schema). Defaults to inline."},
        "resource": _desc(_IDENTIFIER,
                          "Name of a declared shared resource this activity binds; available for "
                          "every kind. Binding directly to an abstract shared resource is rejected."),
        "icon": {"type": "string",
                 "description": "PNG path (relative to palette.yaml or absolute) replacing the "
                 "generated placeholder activity icon; must exist, have a PNG signature and be "
                 "at most 1 MiB."},
        "runtimeTemplate": {"type": "string",
                            "description": "Runtime template override: a built-in variant (async, "
                            "signalin, starter, sync) or the path/name of an existing template "
                            "directory; any other value fails loading. Defaults to the kind's "
                            "built-in template."},
        "customTabs": {"type": "array", "items": {"$ref": "#/$defs/customTab"},
                       "description": "Extra hand-written property tabs (see customTab). "
                       "Properties with tab set to a custom tab name are model-only and bound by "
                       "your hand-written section class under logic/design/."},
    }


def _activity_io_properties() -> dict:
    """Activity property and schema field properties."""
    return {
        "property": {"anyOf": [{"$ref": "#/$defs/property"},
                               {"type": "array", "items": {"$ref": "#/$defs/property"}}],
                     "description": "Activity properties: a single property mapping or a list "
                     "(alias spelling of properties; properties takes precedence when both are "
                     "set)."},
        "properties": {"anyOf": [{"$ref": "#/$defs/property"},
                                 {"type": "array", "items": {"$ref": "#/$defs/property"}}],
                       "description": "Activity properties shown on the General and Advanced tabs "
                       "(or model-only on a custom tab): a single mapping or a list."},
        "input": {"type": "array", "items": {"$ref": "#/$defs/field"},
                  "description": "Input schema fields; mutually exclusive with inputSchema. A "
                  "starter activity has no input (its output is the event payload)."},
        "output": {"type": "array", "items": {"$ref": "#/$defs/field"},
                   "description": "Output schema fields; mutually exclusive with outputSchema."},
        "fault": {"type": "array", "items": {"$ref": "#/$defs/field"},
                  "description": "Fault schema fields carried by an exception thrown from the "
                  "activity logic; mutually exclusive with faultSchema."},
        "inputSchema": {"$ref": "#/$defs/schemaRef",
                        "description": "Import the input fields from an external XSD/WSDL file "
                        "instead of listing them inline (file plus element or message; see "
                        "schemaRef). Mutually exclusive with input; converted to inline fields "
                        "at load time."},
        "outputSchema": {"$ref": "#/$defs/schemaRef",
                         "description": "Import the output fields from an external XSD/WSDL file "
                         "instead of listing them inline. Mutually exclusive with output."},
        "faultSchema": {"$ref": "#/$defs/schemaRef",
                        "description": "Import the fault fields from an external XSD/WSDL file "
                        "instead of listing them inline. Mutually exclusive with fault."},
    }


def _activity_schema() -> dict:
    """Schema for an activity entry."""
    properties = {
        **_activity_base_properties(),
        **_activity_io_properties(),
    }
    return {"type": "object", "required": ["name"], "properties": properties}


def _shared_resource_schema() -> dict:
    """Schema for a shared-resource entry."""
    return {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Shared-resource type name that activities reference with resource: <name>. "
                          "Must be an identifier, unique in the palette, and not a reserved Java word "
                          "(case-insensitively)."),
            "abstract": {"type": "boolean",
                         "description": "True marks a template-only entry: validated at load but "
                         "never generated. Defaults to false."},
            "extends": _desc(_IDENTIFIER,
                             "Name of a single parent shared resource in the same palette to inherit "
                             "from (single inheritance; chains work). Fields and customSections merge "
                             "by entry name; unset scalar keys are inherited."),
            "displayName": {"type": "string",
                            "description": "Editor title/label for the shared resource. Defaults to name."},
            "display_name": {"type": "string",
                             "description": "Snake-case alias of displayName (displayName wins when "
                             "both are set)."},
            "icon": {"type": "string",
                     "description": "PNG path (relative to palette.yaml or absolute) replacing the "
                     "generated placeholder shared-resource icons (the 16/48 design slots); must "
                     "exist, have a PNG signature and be at most 1 MiB."},
            "customSections": {"type": "array", "items": {"$ref": "#/$defs/customSection"},
                               "description": "Extra hand-written form sections (see customSection). "
                               "Fields naming a custom section are model attributes only, bound by "
                               "your hand-written section class under logic/design/."},
            "testConnection": {"anyOf": [{"type": "boolean"},
                                         {"$ref": "#/$defs/testConnection"}],
                               "description": "Design-time Test Connection button in the "
                               "shared-resource editor: true, false (the default when absent), or "
                               "{label: <button text>} (a testConnection object). Requires at least "
                               "one field; clicking runs your logic/design/<Resource>ConnectionTester "
                               "off the UI thread."},
            "fields": {"type": "array", "items": {"$ref": "#/$defs/field"},
                       "description": "Resource fields driving the EMF model, the runtime getters and "
                       "the generated design UI."},
        },
    }


def _palette_schema() -> dict:
    """Schema for the palette identity section."""
    return {
        "type": "object",
        "required": ["name"],
        "properties": {
            "name": _desc(_IDENTIFIER,
                          "Palette identifier and class/bundle prefix; lower-cased into activity IDs "
                          "(bw.<name>.<activity>), bundle segments and Java package segments. Must "
                          "be an identifier and not a reserved Java word (case-insensitively)."),
            "displayName": {"type": "string",
                            "description": "Human-readable palette label shown in the Studio palette "
                            "drawer. Defaults to name."},
            "display_name": {"type": "string",
                             "description": "Snake-case alias of displayName (displayName wins when "
                             "both are set)."},
            "package": {"type": "string",
                        "description": "Java package and Eclipse bundle prefix (dot-separated "
                        "identifiers). The loader requires it, although the schema's required list "
                        "names only name."},
            "namespace": {"type": "string",
                          "description": "EMF package URI and base of each activity schema "
                          "namespace. Defaults to http://ns.example.com/bw/palette/<name lower-cased>."},
            "version": {"type": "string",
                        "description": "Bundle base version in major[.minor[.micro[.qualifier]]] "
                        "form (for example 1.0.0); a build timestamp qualifier is appended at build "
                        "time. Defaults to 1.0.0."},
            "provider": {"type": "string",
                         "description": "Vendor name written into bundle/feature metadata. Defaults "
                         "to Example Corp."},
            "icon": {"type": "string",
                     "description": "PNG path (relative to palette.yaml or absolute) used for the "
                     "palette drawer icon; must exist, have a PNG signature and be at most 1 MiB. "
                     "Without it, generated placeholder icons are used."},
            "documentation": {"$ref": "#/$defs/documentation",
                              "description": "Palette documentation for the generated HTML user "
                              "guide (overview text and external links); merged with the top-level "
                              "documentation key (the nested overview wins, links combine)."},
        },
    }


def _demo_schema() -> dict:
    """Schema for the optional demo application section."""
    return {
        "type": "object",
        "properties": {
            "appDir": {"type": "string",
                       "description": "Folder (relative to palette.yaml or absolute) holding the "
                       "sample BW application and .application project; build copies it into the "
                       "demo archive and palettekit test reads its .bwt tests."},
            "app_dir": {"type": "string",
                        "description": "Snake-case alias of appDir (appDir wins when both are set)."},
        },
    }


def _ref_schema() -> dict:
    """Schema for a ref entry pointing at a YAML fragment."""
    return {
        "type": "object",
        "required": ["ref"],
        "additionalProperties": False,
        "properties": {"ref": {"type": "string",
                                "description": "Path (relative to palette.yaml, or absolute) to a YAML "
                                "file holding one activity or shared-resource entry; the file's "
                                "mapping replaces this entry (a wrapping activity/sharedResource key "
                                "is unwrapped)."}},
    }


def descriptor_schema() -> dict:
    """Build the full JSON Schema for palette descriptors."""
    ref = _ref_schema()
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://palettekit.dev/schema/palette-descriptor.json",
        "title": "PaletteKit palette descriptor",
        "description": "Palette descriptor (palette.yaml): palette identity, activities, shared "
        "resources and optional demo/documentation. The canonical vocabulary consumed by "
        "validation, editor autocomplete, the designer UI and generated documentation.",
        "type": "object",
        "required": ["palette", "activities"],
        "properties": {
            "schemaVersion": {"type": ["integer", "string"],
                              "description": "Descriptor format version. Only version 1 is "
                              "supported (1, \"1\" and \"1.0\" load); anything else fails loading. "
                              "Defaults to 1 when omitted."},
            "palette": {"$ref": "#/$defs/palette",
                        "description": "Palette identity: name, package and display settings for "
                        "the whole plugin. Required."},
            "documentation": {"$ref": "#/$defs/documentation",
                              "description": "Top-level palette documentation (overview and links) "
                              "for the generated HTML user guide; merged with palette.documentation, "
                              "where the nested overview wins and links combine without duplicates."},
            "demo": {"$ref": "#/$defs/demo",
                     "description": "Optional demo BW application location read by build and "
                     "palettekit test."},
            "sharedResources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
                "description": "Shared resources activities can bind to. Each entry is either an "
                "inline sharedResource or a ref to a YAML file containing one.",
            },
            "shared_resources": {
                "type": "array",
                "items": {"oneOf": [ref, {"$ref": "#/$defs/sharedResource"}]},
                "description": "Snake-case alias of sharedResources; the loader reads "
                "sharedResources first and falls back to this spelling.",
            },
            "activities": {
                "type": "array",
                "minItems": 1,
                "items": {"oneOf": [ref, {"$ref": "#/$defs/activity"}]},
                "description": "Activities the palette generates; at least one entry is required. "
                "Each entry is either an inline activity or a ref to a YAML file containing one.",
            },
        },
        "$defs": {
            "rule": _rule_schema(),
            "validation": _validation_schema(),
            "group": _group_schema(),
            "valueMap": _value_map_schema(),
            "valueSource": _value_source_schema(),
            "column": _column_schema(),
            "field": _field_schema(),
            "property": _property_schema(),
            "customTab": _custom_tab_schema(),
            "customSection": _custom_section_schema(),
            "testConnection": _test_connection_schema(),
            "schemaRef": _schema_ref_schema(),
            "activity": _activity_schema(),
            "sharedResource": _shared_resource_schema(),
            "palette": _palette_schema(),
            "demo": _demo_schema(),
            "documentation": _documentation_schema(),
            "documentationLink": _documentation_link_schema(),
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
