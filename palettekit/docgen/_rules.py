"""Conditional-rule and validation wording shared by properties and fields."""

from __future__ import annotations

from typing import Any

from ._common import _attr, _esc


def _comparison_conditions(rule: Any, label: str) -> list[str]:
    conditions = []
    equals = _attr(rule, "equals", None)
    if equals is not None and str(equals) != "":
        conditions.append(f"{label} equals {equals}")
    not_equals = _attr(rule, "not_equals", None)
    if not_equals is None:
        not_equals = _attr(rule, "notEquals", None)
    if not_equals is not None and str(not_equals) != "":
        conditions.append(f"{label} does not equal {not_equals}")
    return conditions


def _in_values(rule: Any) -> list:
    for attr in ("in_values", "inValues", "values", "in"):
        values = _attr(rule, attr, None)
        if values:
            return list(values)
    return []


def _rule_words(rule: Any, labels: dict[str, str], verb: str) -> str:
    field = str(_attr(rule, "field", "") or "")
    label = labels.get(field, field or "another field")
    conditions = _comparison_conditions(rule, label)
    in_values = _in_values(rule)
    if in_values:
        conditions.append(f"{label} is one of: {', '.join(str(v) for v in in_values)}")
    condition = " and ".join(conditions) if conditions else f"{label} changes"
    return f"{verb} when {condition}"


def _rules_text(item: Any, labels: dict[str, str]) -> list[str]:
    texts = []
    for attr, verb in (("visible_when", "Visible"), ("enabled_when", "Enabled"),
                       ("required_when", "Required")):
        rule = _attr(item, attr, None)
        if rule is not None:
            texts.append(_rule_words(rule, labels, verb))
    return texts


def _validation_text(validation: Any) -> str:
    if not isinstance(validation, dict) or not validation:
        return ""
    parts = []
    if validation.get("min") is not None:
        parts.append(f"minimum {validation['min']}")
    if validation.get("max") is not None:
        parts.append(f"maximum {validation['max']}")
    if validation.get("regex"):
        parts.append(f"must match {_esc(validation['regex'])}")
    return "; ".join(parts)


def _values_from_text(source: Any) -> str:
    if source is None:
        return ""
    if isinstance(source, str):
        return f"Values from property {_esc(source)}"
    prop = _attr(source, "property", None)
    if prop:
        return f"Values from property {_esc(prop)}"
    resource = _attr(source, "resource", None)
    field = _attr(source, "field", None)
    if resource:
        return f"Values from {_esc(resource)} field {_esc(field or '')}"
    return ""
