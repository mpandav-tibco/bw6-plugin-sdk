"""Validate conditional property rules and resource-picker helpers."""

from __future__ import annotations

import re

from .constants import (
    _VERBATIM_RULE_KIND_CONTROLS,
    PROPERTY_TABS,
    SPINNER_PROPERTY_TYPES,
)
from .model import Activity, Descriptor, Property, VisibilityRule
from .properties import _canonical_control


def _property_rule_kind(prop: Property) -> str:
    """Native control a property renders with, mirroring the section generator."""
    control = _canonical_control(prop.control) or ""
    if prop.type in ("boolean", "bool") or control == "checkbox":
        return "checkbox"
    if control in _VERBATIM_RULE_KIND_CONTROLS:
        return control
    if control == "spinner" or (prop.type in SPINNER_PROPERTY_TYPES and not control):
        return "spinner"
    if control == "combo" or prop.enum or prop.values_from:
        return "combo"
    if control == "password" or prop.type == "password":
        return "password"
    return "text"


def implicit_resource_picker(activity: Activity) -> Property | None:
    """The property the activity-level ``resource:`` shorthand turns into a picker.

    The shorthand only applies to the first General-tab property (or the first
    property when there is no General tab) when that property is a plain field:
    no ``default``, no ``control``/``enum``/``valuesFrom`` and no declared type
    other than ``string``. Anything else is an ordinary property and must never
    silently become a shared-resource picker.
    """
    if not activity.resource:
        return None
    general = activity.general_properties
    first = general[0] if general else (activity.properties[0] if activity.properties else None)
    if first is None:
        return None
    if first.default or first.control or first.enum or first.values_from:
        return None
    if first.type not in ("", "string"):
        return None
    return first


def is_resource_ref_property(activity: Activity, prop: Property) -> bool:
    """Whether the generator renders *prop* as a shared-resource reference.

    An explicit property-level ``resource``/``resourceType`` always wins; the
    activity-level ``resource:`` shorthand only applies through
    :func:`implicit_resource_picker`.
    """
    if prop.resource or prop.resource_type:
        return True
    picker = implicit_resource_picker(activity)
    return picker is not None and picker.name == prop.name


def _picker_property_name(resource_name: str) -> str:
    """Lower-camel name suggested for a picker (``ApiConnection`` -> ``apiConnection``)."""
    match = re.match(r"^([A-Z]+)([A-Z][a-z].*)$", resource_name)
    if match:
        return match.group(1).lower() + match.group(2)
    return resource_name[:1].lower() + resource_name[1:]


def resource_picker_warnings(descriptor: Descriptor) -> list[str]:
    """Warn about activities that bind a shared resource but expose no picker.

    The binding is only selectable in Studio through a picker property (an
    explicit property-level ``resource``/``resourceType`` or the implicit
    shorthand); without one the declared ``resource:`` is dead weight. This is
    a warning, not an error, so existing descriptors keep loading.
    """
    warnings: list[str] = []
    for activity in descriptor.activities:
        if not activity.resource:
            continue
        if any(is_resource_ref_property(activity, prop) for prop in activity.properties):
            continue
        suggestion = _picker_property_name(activity.resource)
        warnings.append(
            f"activity {activity.name} binds shared resource {activity.resource} "
            f"but has no picker property; add {{ name: {suggestion}, "
            f"resource: {activity.resource} }} so the resource can be chosen in Studio")
    return warnings


_PROPERTY_RULE_ATTRS = (("visibleWhen", "visible_when"),
                       ("enabledWhen", "enabled_when"),
                       ("requiredWhen", "required_when"))


def _resolve_property_rule_target(prop: Property, prefix: str,
                                  rule: VisibilityRule, by_name: dict[str, Property],
                                  by_tab: dict[str, dict[str, Property]]) -> Property:
    if rule.field == prop.name:
        raise ValueError(
            f"{prefix} references itself ('{rule.field}'); a conditional rule "
            "must reference another property in the same tab")
    target = by_tab[prop.tab].get(rule.field)
    if target is None:
        other = by_name.get(rule.field)
        if other is not None:
            raise ValueError(
                f"{prefix} references property '{rule.field}' in tab '{other.tab}', "
                f"but '{prop.name}' is in tab '{prop.tab}'; conditional rules can "
                "only reference a property in the same tab")
        raise ValueError(
            f"{prefix} references unknown property '{rule.field}'; the rule must "
            f"name another property in tab '{prop.tab}' of this activity")
    return target


def _is_supported_rule_controller(kind: str, target: Property) -> bool:
    return (
        kind == "checkbox"
        or (kind == "combo" and target.type == "string")
        or (kind == "text" and target.type == "string")
    )


def _validate_rule_controller(activity: Activity, target: Property, prefix: str,
                              rule: VisibilityRule) -> str:
    if is_resource_ref_property(activity, target):
        raise ValueError(
            f"{prefix} references property '{rule.field}', which is a shared-resource "
            "reference whose value cannot be read by the generated UI code; supported "
            "controllers are boolean/checkbox, string with a text control and "
            "combo/enum string properties")
    kind = _property_rule_kind(target)
    if not _is_supported_rule_controller(kind, target):
        raise ValueError(
            f"{prefix} references property '{rule.field}', whose control '{kind}' "
            "cannot drive a conditional rule; supported controllers are "
            "boolean/checkbox, string with a text control and combo/enum string "
            "properties (password, spinner, radio, file, directory, datetime, "
            "table, activityReference, button and resource references are not supported)")
    return kind


def _validate_checkbox_rule_values(kind: str, prefix: str, rule: VisibilityRule) -> None:
    if kind != "checkbox":
        return
    checks = [(rule.equals, "equals"), (rule.not_equals, "notEquals")]
    checks += [(value, "in") for value in rule.in_values]
    for value, key in checks:
        if value is not None and str(value).lower() not in ("true", "false"):
            raise ValueError(
                f"{prefix} references boolean property '{rule.field}' but "
                f"{key} must be \"true\" or \"false\", got {value!r}")


def _validate_property_rule(activity: Activity, prop: Property, label: str,
                            rule: VisibilityRule, by_name: dict[str, Property],
                            by_tab: dict[str, dict[str, Property]]) -> None:
    prefix = f"activity {activity.name}: property '{prop.name}' {label}"
    target = _resolve_property_rule_target(prop, prefix, rule, by_name, by_tab)
    kind = _validate_rule_controller(activity, target, prefix, rule)
    _validate_checkbox_rule_values(kind, prefix, rule)


def _validate_property_rules(activity: Activity) -> None:
    """Reject activity-property rules the section generator would ignore.

    A rule may only drive (and be driven by) a property in the same tab --
    general and advanced are separate generated section classes -- and the
    controlling property must be readable by the generated UI code: a
    boolean/checkbox, a string text control or a combo/enum string.
    """
    by_name = {p.name: p for p in activity.properties}
    tabs = PROPERTY_TABS | {p.tab for p in activity.properties}
    by_tab: dict[str, dict[str, Property]] = {
        tab: {p.name: p for p in activity.properties if p.tab == tab}
        for tab in tabs
    }
    for prop in activity.properties:
        for label, attr in _PROPERTY_RULE_ATTRS:
            rule = getattr(prop, attr, None)
            if not rule:
                continue
            if prop.tab not in PROPERTY_TABS:
                raise ValueError(
                    f"activity {activity.name}: property '{prop.name}' {label} is on "
                    f"custom tab '{prop.tab}'; conditional rules are not generated for "
                    "custom tabs (implement them in your hand-written section class)")
            _validate_property_rule(activity, prop, label, rule, by_name, by_tab)
