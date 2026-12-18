"""Shared name, QName, icon, alias and visibility-rule validation helpers."""

from __future__ import annotations

from pathlib import Path

from ..icons import validate_icon_path
from .constants import _IDENTIFIER, _QNAME, _RESOURCE_FILE_EXTENSION, _SEGMENT, JAVA_RESERVED
from .model import VisibilityRule


def _require_identifier(value: object, label: str, *, lowercased: bool = False,
                        allow_reserved: bool = False) -> str:
    """Validate a descriptor name.

    ``lowercased`` marks names the generators lower-case into Java package or
    bundle segments (palette, activity and shared-resource names), so
    ``Default`` is rejected just like ``default``. ``allow_reserved`` is for
    names that only become XSD elements (activity input/output/fault fields):
    verified against BW 6.12 that ``default``/``package``/``class``/``int``/
    ``new`` compile there. Property and shared-resource field names become
    Java fields and getters, where reserved words break javac (and ``class``
    collides with ``Object.getClass()``).
    """
    if not isinstance(value, str) or not _IDENTIFIER.match(value):
        raise ValueError(f"{label} must be a valid identifier (letters/digits/underscore, no leading digit): {value!r}")
    if not allow_reserved and (value in JAVA_RESERVED
                               or (lowercased and value.lower() in JAVA_RESERVED)):
        raise ValueError(f"{label} {value!r} is a reserved Java word; choose another name")
    return value


def _require_segment(value: object, label: str) -> str:
    if not isinstance(value, str) or not _SEGMENT.match(value):
        raise ValueError(f"{label} must be a dot-separated identifier: {value!r}")
    for part in value.split("."):
        if part in JAVA_RESERVED:
            raise ValueError(f"{label} segment {part!r} is a reserved Java word: {value!r}")
    return value


def _icon_or_none(item: dict, base_dir: Path | None, label: str) -> Path | None:
    """The optional ``icon`` PNG of a palette/activity/shared-resource entry.

    The path is relative to the descriptor file (an absolute path is kept
    as-is); a present-but-invalid value fails loading via
    :func:`palettekit.icons.validate_icon_path`.
    """
    if "icon" not in item:
        return None
    return validate_icon_path(item.get("icon"), base_dir or Path("."), label)


def _require_qname(value: str, label: str) -> str:
    """Validate a BW shared-resource type QName: ``{namespace}LocalName``."""
    if not isinstance(value, str) or not _QNAME.match(value):
        raise ValueError(
            f"{label} must be a QName of the form '{{namespace}}LocalName' with a non-empty "
            f"namespace and local name: {value!r}")
    return value


def _validate_resource_reference(label: str, resource_type: str | None,
                                 extension: str | None,
                                 *, extension_supported: bool = True) -> None:
    """Validate a BW shared-resource reference and its picker file extension.

    ``resourceType`` is the QName of the referenced BW resource type. The
    extension is what the native picker filters on, so it has to be declared
    explicitly instead of guessed from the QName's local name.
    """
    extension = (extension or "").strip()
    if not resource_type:
        if extension_supported and extension:
            raise ValueError(
                f"{label}: resourceFileExtension {extension!r} is set without resourceType; "
                "it only applies to a BW shared-resource reference")
        return
    _require_qname(str(resource_type), f"{label} resourceType")
    if not extension_supported:
        return
    if not extension:
        raise ValueError(
            f"{label}: resourceType {resource_type!r} requires resourceFileExtension "
            "(the native file extension of the referenced BW shared resource, "
            "e.g. sslClientResource)")
    if not _RESOURCE_FILE_EXTENSION.match(extension):
        raise ValueError(
            f"{label}: resourceFileExtension {extension!r} is not a valid file extension "
            "(letters, digits, '_', '-', '.'; no path separators or whitespace)")


def alias_value(mapping: dict, canonical: str, *aliases: str, default=None):
    """Value of *canonical* or the first alias spelling that is set.

    Schema-advertised aliases behave exactly like their canonical key; the
    canonical spelling always wins when both are present. A key explicitly set
    to null counts as unset, matching the loader's ``or``-chained lookups.
    """
    for key in (canonical, *aliases):
        value = mapping.get(key)
        if value is not None:
            return value
    return default


def _parse_rule(raw, owner: str) -> VisibilityRule | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError(f"{owner}: rule must be a mapping")
    field = raw.get('field') or raw.get('name')
    if not isinstance(field, str) or not field:
        raise ValueError(f"{owner}: rule.field is required")
    in_values = raw.get('in') or raw.get('inValues') or raw.get('values') or []
    if isinstance(in_values, str):
        in_values = [in_values]
    return VisibilityRule(
        field=field,
        equals=str(raw['equals']) if 'equals' in raw and raw['equals'] is not None else None,
        not_equals=str(raw['notEquals']) if 'notEquals' in raw and raw['notEquals'] is not None else (str(raw['not_equals']) if 'not_equals' in raw and raw['not_equals'] is not None else None),
        in_values=[str(v) for v in in_values],
    )


def _parse_visible_when(item: dict, owner: str) -> VisibilityRule | None:
    raw = alias_value(item, 'visibleWhen', 'visible_when', 'showWhen', 'show_when', 'shownWhen')
    return _parse_rule(raw, owner)
