"""Descriptor vocabularies, reserved words and compiled patterns."""

from __future__ import annotations

import re

ACTIVITY_KINDS = {"starter", "sync", "async", "signalin"}
ACTIVITY_KIND_ALIASES = {"signal-in": "signalin", "signal_in": "signalin"}
EVENT_SOURCE_KINDS = frozenset({"starter", "signalin"})
SCHEMA_MODES = {"inline", "dynamic"}
PROPERTY_TABS = {"general", "advanced"}
# Custom tab names (compared case-insensitively) that would collide with the
# generated General/Advanced sections or the Input/Output Editor tabs.
RESERVED_CUSTOM_TAB_NAMES = frozenset({"general", "advanced", "input", "output"})
# A shared-resource section named 'General' would be ambiguous with the
# generated main section (<Resource>MainSection).
RESERVED_CUSTOM_SECTION_NAMES = frozenset({"general"})
PROPERTY_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "double", "float", "decimal",
}
PROPERTY_CONTROLS = {"text", "password", "combo", "checkbox", "radio", "spinner",
                     "file", "directory", "datetime", "table", "activityReference",
                     "button"}
# A button is not a model attribute: no EMF feature, type, default or binding.
# It renders a SWT button whose click calls a user-owned handler class; only
# the keys in _BUTTON_ALLOWED_KEYS may accompany ``control: button``.
BUTTON_PROPERTY_CONTROLS = {"button"}
_BUTTON_ALLOWED_KEYS = frozenset({
    "name", "label", "tooltip", "tab", "control",
    "visibleWhen", "visible_when", "showWhen", "show_when", "shownWhen",
    "enabledWhen", "enabled_when",
})
# String-valued picker/datetime controls. The datetime control cannot be a
# module property (its BW field exposes no databinding value property).
PICKER_PROPERTY_CONTROLS = {"file", "directory", "datetime"}
# Controls bound manually instead of through an attribute-binding wrapper:
# a table edits a list of typed rows and an activity reference binds with
# BW's activity target-to-model strategy, so neither can be a module
# property. The activity-reference control is canonical camelCase (its
# descriptor spelling); input is accepted case-insensitively.
TABLE_REF_PROPERTY_CONTROLS = {"table", "activityReference"}
# Controls whose declared name is also their rule kind (never controllers).
_VERBATIM_RULE_KIND_CONTROLS = (
    frozenset({"radio"}) | PICKER_PROPERTY_CONTROLS | TABLE_REF_PROPERTY_CONTROLS
    | BUTTON_PROPERTY_CONTROLS)
# Scalar types a table column (one attribute of a generated row) may hold.
TABLE_COLUMN_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "double", "float", "decimal",
}
_TABLE_COLUMN_KEYS = {"name", "label", "type", "width", "editor"}
SPINNER_PROPERTY_TYPES = {"int", "integer", "short"}
FIELD_TYPES = {
    "string", "password", "int", "integer", "long", "short", "boolean", "bool",
    "decimal", "double", "float", "date", "datetime", "time", "anyuri",
    "object", "array", "file",
}

# Reserved words that cannot be Java identifiers. Descriptor names become Java
# classes, packages and EMF features, so these would only fail later in javac.
JAVA_RESERVED = frozenset("""
abstract assert boolean break byte case catch char class const continue default
do double else enum extends final finally float for goto if implements import
instanceof int interface long native new package private protected public
return short static strictfp super switch synchronized this throw throws
transient try void volatile while true false null _
""".split())  # noqa: SIM905  # readable multi-line word list

# OSGi-style version: major[.minor[.micro[.qualifier]]]
_VERSION = re.compile(r"^\d+(\.\d+(\.\d+(\.[A-Za-z0-9_\-]+)?)?)?$")

_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SEGMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
# BW shared-resource type QName: {namespace}LocalName
_QNAME = re.compile(r"^\{(?P<namespace>[^{}\s]+)\}(?P<local>[^{}\s]+)$")
# Native BW resource file extension, e.g. sslClientResource or userIdResource.
_RESOURCE_FILE_EXTENSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
# SWT file-dialog filter pattern, e.g. "*.json" (or "*.*" for every file).
_FILE_EXTENSION = re.compile(r"^\*(\.[A-Za-z0-9]+)+$|^\*\.\*$")

# Built-in runtime variants. Anything else must be a template directory.
RUNTIME_VARIANTS = ("sync", "async", "starter", "signalin")
