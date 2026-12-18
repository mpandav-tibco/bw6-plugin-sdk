"""Parse custom tabs/sections and the shared-resource test connection."""

from __future__ import annotations

from .constants import RESERVED_CUSTOM_SECTION_NAMES, RESERVED_CUSTOM_TAB_NAMES
from .model import CustomSection, CustomTab, TestConnection
from .validation import _require_identifier


def _validated_custom_entry(item, *, owner: str, key: str, noun: str,
                            seen: dict[str, str], reserved: frozenset,
                            reserved_text: str) -> tuple[str, str]:
    """Validate one ``{name, label}`` custom tab/section entry."""
    if not isinstance(item, dict):
        raise ValueError(
            f"{owner}: {key} entries must be mappings "
            f"with 'name' and optional 'label': {item!r}")
    unknown = sorted(set(item) - {"name", "label"})
    if unknown:
        raise ValueError(
            f"{owner}: {noun} unknown key(s) {unknown}; "
            "allowed keys are 'name' and 'label'")
    name = _require_identifier(item.get("name"), f"{owner} {noun} name")
    if name.lower() in reserved:
        raise ValueError(
            f"{owner}: {noun} name {name!r} is reserved; {reserved_text}")
    if name.lower() in seen:
        raise ValueError(
            f"{owner}: duplicate {noun} name '{name}' "
            f"(already declared as '{seen[name.lower()]}')")
    seen[name.lower()] = name
    label = item.get("label")
    if label is not None and (not isinstance(label, str) or not label.strip()):
        raise ValueError(
            f"{owner}: {noun} {name}: label must be a non-empty string")
    return name, label or name


def _parse_custom_tab(item, activity_name: str, seen: dict[str, str]) -> CustomTab:
    name, label = _validated_custom_entry(
        item, owner=f"activity {activity_name}", key="customTabs",
        noun="custom tab", seen=seen, reserved=RESERVED_CUSTOM_TAB_NAMES,
        reserved_text="'General', 'Advanced', 'Input' and 'Output' are generated tabs")
    return CustomTab(name=name, label=label)


def _parse_custom_tabs(raw, activity_name: str) -> list[CustomTab]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f"activity {activity_name}: customTabs must be a list of mappings")
    seen: dict[str, str] = {}
    return [_parse_custom_tab(item, activity_name, seen) for item in raw]


def _parse_custom_section(item, resource_name: str, seen: dict[str, str]) -> CustomSection:
    name, label = _validated_custom_entry(
        item, owner=f"shared resource {resource_name}", key="customSections",
        noun="custom section", seen=seen, reserved=RESERVED_CUSTOM_SECTION_NAMES,
        reserved_text="'General' is the generated main section")
    return CustomSection(name=name, label=label)


def _parse_custom_sections(raw, resource_name: str) -> list[CustomSection]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(
            f"shared resource {resource_name}: customSections must be a list of mappings")
    seen: dict[str, str] = {}
    return [_parse_custom_section(item, resource_name, seen) for item in raw]


def _test_connection_label(raw: dict, resource_name: str) -> str:
    unknown = sorted(set(raw) - {"label"})
    if unknown:
        raise ValueError(
            f"shared resource {resource_name}: testConnection unknown key(s) "
            f"{unknown}; allowed keys are 'label'")
    label = raw.get("label")
    if label is None:
        return TestConnection().label
    if not isinstance(label, str) or not label.strip():
        raise ValueError(
            f"shared resource {resource_name}: testConnection label must be a "
            "non-empty string (it is the button text)")
    return label


def _parse_test_connection(raw, resource_name: str) -> TestConnection | None:
    """Parse ``testConnection``: absent/``false``, ``true``, or ``{label}``."""
    if raw is None or raw is False:
        return None
    if raw is True:
        return TestConnection()
    if not isinstance(raw, dict):
        raise ValueError(
            f"shared resource {resource_name}: testConnection must be true, "
            f"false, or a mapping with an optional 'label': {raw!r}")
    return TestConnection(label=_test_connection_label(raw, resource_name))
