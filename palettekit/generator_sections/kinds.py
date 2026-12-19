"""Property control-kind vocabulary: the native SWT control a property uses."""

from __future__ import annotations

_SPINNER_TYPES = {"int", "integer", "short"}


_CONTROL_KINDS = {
    "checkbox": "checkbox",
    "radio": "radio",
    "spinner": "spinner",
    "combo": "combo",
    "password": "password",
    "file": "file",
    "directory": "directory",
    "datetime": "datetime",
}


def _control_name(prop) -> str:
    """Canonical control name of a property (``activityReference`` stays camelCase)."""
    control = str(getattr(prop, "control", None) or "").strip().lower()
    return "activityReference" if control == "activityreference" else control


def _property_kind(prop) -> str:
    """Pick the native SWT control for a property (before module wrapping).

    Precedence is unchanged: a boolean type is a checkbox even when another
    control is declared, a declared checkbox/radio/spinner/combo beats enum
    ``combo``, and a numeric type with no declared control is a spinner
    ahead of ``combo``. Table/activity-reference/button controls are
    structural (a row list / an activity name / a click action), never a
    checkbox, so they win first.
    """
    ptype = getattr(prop, "type", "string")
    control = _control_name(prop)
    enum = list(getattr(prop, "enum", []) or [])
    values_from = getattr(prop, "values_from", None)
    if control in ("table", "activityReference", "button"):
        return control
    if ptype in ("boolean", "bool"):
        return "checkbox"
    if control in ("checkbox", "radio", "spinner", "combo", "file", "directory", "datetime"):
        return control
    if ptype in _SPINNER_TYPES and not control:
        return "spinner"
    if enum or values_from:
        return "combo"
    return _CONTROL_KINDS.get(control, "password" if ptype == "password" else "text")


def _primitive_qname(prop, kind: str) -> str:
    ptype = getattr(prop, "type", "string")
    if kind == "checkbox":
        return "BOOLEAN_PRIMITIVE"
    if kind == "spinner":
        return "INTEGER_PRIMITIVE"
    if kind == "password":
        return "PASSWORD_PRIMITIVE"
    if kind in ("file", "directory", "datetime", "table", "activityReference"):
        return "STRING_PRIMITIVE"
    if ptype in ("double", "float", "decimal"):
        return "DOUBLE_PRIMITIVE"
    return "STRING_PRIMITIVE"
