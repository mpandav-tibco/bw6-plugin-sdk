"""Descriptor inheritance for activities and shared resources.

An activity or shared resource may declare ``abstract: true`` (a template
that is validated but never generated) and ``extends: <Name>`` (a single
parent of the same kind). Resolution runs on the raw descriptor mappings,
after ``ref:`` files have been loaded and before the rest of descriptor
validation, so cross-references (property rules, ``valuesFrom``, custom
tabs/sections) are checked against the merged entries. The result is a
list of ordinary mappings in declaration order; the descriptor parser
then builds the usual dataclasses and only concrete entries are kept.

Merge rules:

- ``name`` is the child's own name (never inherited).
- Every other scalar/simple key the child does not set is inherited from
  the parent (``description``, ``documentation``, ``kind``, ``schema``,
  ``resource``, ``icon``, ``runtimeTemplate``, ``displayName`` and any
  future scalar key); a value set by the child overrides the parent's.
- ``properties`` (including the singular ``property`` alias), ``input``,
  ``output`` and ``fault`` for activities, and ``fields`` for shared
  resources, are merged by entry ``name``: a child entry overrides the
  base entry of the same name in the base entry's position, then child
  additions follow in declaration order.
- ``customTabs`` / ``customSections`` are merged by ``name`` the same way.

Limits: single inheritance only (``extends`` is one name); an activity
may only extend an activity and a shared resource only a shared
resource; a child's ``kind`` may not contradict its parent's effective
kind (aliases ``signal-in``/``signal_in`` count as ``signalin``, and an
omitted kind counts as the ``sync`` default). There is no generated-only
key an abstract entry must avoid: every key is an inheritable template
default, and generation happens only for concrete children under their
own names. Using an abstract shared resource as a concrete activity's
``resource`` is rejected by the descriptor loader because the abstract
resource itself is never generated.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

ACTIVITY_LIST_KEYS = ("properties", "input", "output", "fault", "customTabs")
SHARED_RESOURCE_LIST_KEYS = ("fields", "customSections")

_KIND_ALIASES = {"signal-in": "signalin", "signal_in": "signalin"}
_KINDS = {"starter", "sync", "async", "signalin"}
_DROP_KEYS = {"name", "abstract", "extends"}
# Schema-advertised alias -> canonical key. Normalised before a merge so a
# child spelling overrides the parent's canonical key instead of both
# surviving (the descriptor would then read the parent's canonical value).
_SCALAR_ALIASES = {"display_name": "displayName"}


@dataclass
class ResolvedEntries:
    """Raw entries after inheritance resolution, in declaration order."""

    entries: list[dict] = field(default_factory=list)
    abstract_names: set[str] = field(default_factory=set)

    @property
    def concrete_entries(self) -> list[dict]:
        return [entry for entry in self.entries if not entry.get("abstract")]


@dataclass
class _EntryMeta:
    abstract: bool = False
    parent: str | None = None


def _entry_name(item: object, label: str, index: int) -> str:
    if not isinstance(item, dict):
        raise ValueError(f"{label} entry #{index} must be a mapping: {item!r}")
    name = item.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{label} entry #{index}: 'name' is required and must be a string")
    return name


def _entry_abstract(item: dict, label: str, name: str) -> bool:
    if "abstract" not in item or item.get("abstract") is None:
        return False
    value = item["abstract"]
    if not isinstance(value, bool):
        raise ValueError(f"{label} {name}: abstract must be true or false, got {value!r}")
    return value


def _entry_parent(item: dict, label: str, name: str) -> str | None:
    if "extends" not in item or item.get("extends") is None:
        return None
    value = item["extends"]
    if isinstance(value, (list, tuple, set)):
        raise ValueError(
            f"{label} {name}: extends takes a single parent name "
            "(multiple inheritance is not supported)")
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{label} {name}: extends must be the name of one {label} to inherit from")
    return value.strip()


def _declared_kind(entry: dict) -> str | None:
    """The normalized kind an entry declares, or None when omitted/invalid."""
    raw = entry.get("kind")
    if not isinstance(raw, str):
        return None
    kind = _KIND_ALIASES.get(raw.strip(), raw.strip())
    return kind if kind in _KINDS else None


def _effective_kind(entry: dict) -> str:
    """The kind an entry effectively has (``sync`` when none is declared)."""
    return _declared_kind(entry) or "sync"


def _raw_list(entry: dict, key: str) -> list | None:
    """The list behind ``key`` (``property`` is the alias of ``properties``)."""
    if key == "properties":
        if "properties" in entry:
            raw = entry["properties"]
        elif "property" in entry:
            raw = entry["property"]
        else:
            return None
    elif key in entry:
        raw = entry[key]
    else:
        return None
    if raw is None:
        return []
    if isinstance(raw, dict):
        return [raw]
    if isinstance(raw, list):
        return raw
    return [raw]


def _entry_key(entry: object, list_key: str) -> str | None:
    if not isinstance(entry, dict):
        return None
    name = entry.get("name")
    if isinstance(name, str) and name:
        return name
    # A nameless property defaults to "property" in the descriptor parser.
    return "property" if list_key == "properties" else None


def _index_base_entries(base: list, list_key: str) -> tuple[list, dict[str, int]]:
    merged: list = []
    positions: dict[str, int] = {}
    for entry in base:
        key = _entry_key(entry, list_key)
        if key is not None and key not in positions:
            positions[key] = len(merged)
        merged.append(copy.deepcopy(entry))
    return merged, positions


def _overlay_child_entries(merged: list, positions: dict[str, int],
                           child: list, list_key: str) -> None:
    child_seen: set[str] = set()
    for entry in child:
        key = _entry_key(entry, list_key)
        if key is not None and key in positions and key not in child_seen:
            merged[positions[key]] = copy.deepcopy(entry)
        else:
            merged.append(copy.deepcopy(entry))
        if key is not None:
            child_seen.add(key)


def _merge_named_lists(base: list | None, child: list | None,
                       list_key: str) -> list | None:
    if base is None:
        return copy.deepcopy(child)
    if child is None:
        return copy.deepcopy(base)
    merged, positions = _index_base_entries(base, list_key)
    _overlay_child_entries(merged, positions, child, list_key)
    return merged


def _normalise_aliases(entry: dict) -> dict:
    """Fold alias keys into their canonical spelling (canonical wins)."""
    out = dict(entry)
    for alias, canonical in _SCALAR_ALIASES.items():
        if alias not in out:
            continue
        value = out.pop(alias)
        out.setdefault(canonical, value)
    return out


def _merge_entry(parent: dict, child: dict, list_keys: tuple[str, ...]) -> dict:
    parent = _normalise_aliases(parent)
    child = _normalise_aliases(child)
    merged = copy.deepcopy(parent)
    for key in _DROP_KEYS:
        merged.pop(key, None)
    for key, value in child.items():
        if key in _DROP_KEYS or key in list_keys:
            continue
        if key == "property" and "properties" in list_keys:
            continue
        merged[key] = copy.deepcopy(value)
    for key in list_keys:
        combined = _merge_named_lists(
            _raw_list(parent, key), _raw_list(child, key), key)
        if combined is None:
            merged.pop(key, None)
        else:
            merged[key] = combined
    merged.pop("property", None)
    merged["name"] = child["name"]
    return merged


class _Resolver:
    """Depth-first single-parent resolution over one entry list."""

    def __init__(self, raw_entries: list[dict], *, label: str,
                 other_names: set[str], other_label: str,
                 list_keys: tuple[str, ...],
                 duplicate_message: str | None) -> None:
        self.label = label
        self.other_names = other_names
        self.other_label = other_label
        self.list_keys = list_keys
        self.duplicate_message = duplicate_message
        self.index: dict[str, dict] = {}
        self.meta: dict[str, _EntryMeta] = {}
        self.order: list[str] = []
        self.cache: dict[str, dict] = {}
        for position, item in enumerate(raw_entries):
            self._register(item, position)

    def _register(self, item: dict, position: int) -> None:
        name = _entry_name(item, self.label, position)
        if name in self.index:
            if self.duplicate_message is not None:
                raise ValueError(self.duplicate_message)
            raise ValueError(f"duplicate {self.label} name '{name}'")
        self.index[name] = item
        self.order.append(name)
        self.meta[name] = _EntryMeta(
            abstract=_entry_abstract(item, self.label, name),
            parent=_entry_parent(item, self.label, name))

    def resolve_all(self) -> ResolvedEntries:
        entries = [self._resolve(name, ()) for name in self.order]
        abstract = {name for name, meta in self.meta.items() if meta.abstract}
        return ResolvedEntries(entries=entries, abstract_names=abstract)

    def _resolve(self, name: str, stack: tuple[str, ...]) -> dict:
        if name in self.cache:
            return copy.deepcopy(self.cache[name])
        if name in stack:
            chain = " -> ".join((*stack, name))
            raise ValueError(f"{self.label} inheritance cycle detected: {chain}")
        parent_name = self.meta[name].parent
        if parent_name is None:
            resolved = copy.deepcopy(self.index[name])
            resolved.pop("extends", None)
            if "abstract" in resolved and resolved.get("abstract") is None:
                resolved.pop("abstract", None)
        else:
            resolved = self._resolve_child(name, parent_name, stack)
        self.cache[name] = copy.deepcopy(resolved)
        return resolved

    def _resolve_child(self, name: str, parent_name: str,
                       stack: tuple[str, ...]) -> dict:
        if parent_name not in self.index:
            if parent_name in self.other_names:
                raise ValueError(
                    f"{self.label} {name}: extends '{parent_name}', which is a "
                    f"{self.other_label}, not a {self.label}; inheritance across "
                    "kinds is not supported")
            raise ValueError(
                f"{self.label} {name}: unknown parent '{parent_name}' in extends; "
                f"no {self.label} with that name is declared")
        parent = self._resolve(parent_name, (*stack, name))
        self._check_kind(name, parent_name, parent)
        merged = _merge_entry(parent, self.index[name], self.list_keys)
        merged["extends"] = parent_name
        if self.meta[name].abstract:
            merged["abstract"] = True
        return merged

    def _check_kind(self, name: str, parent_name: str, parent: dict) -> None:
        if self.label != "activity":
            return
        # An omitted child kind inherits the parent's; an omitted parent
        # kind is the ``sync`` default, so an explicit non-sync child
        # still contradicts it.
        child_kind = _declared_kind(self.index[name])
        parent_kind = _effective_kind(parent)
        if child_kind and child_kind != parent_kind:
            raise ValueError(
                f"activity {name}: kind '{child_kind}' conflicts with parent "
                f"'{parent_name}' kind '{parent_kind}'; a child activity may "
                "not contradict its parent's kind")


def _names_of(raw_entries: list[dict]) -> set[str]:
    names = set()
    for item in raw_entries:
        if isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str) and name.strip():
                names.add(name)
    return names


def resolve_activities(raw_entries: list[dict],
                       shared_resource_names: set[str]) -> ResolvedEntries:
    """Resolve activity inheritance; ``shared_resource_names`` detects cross-kind parents."""
    names = [_entry_name(item, "activity", i) for i, item in enumerate(raw_entries)]
    duplicate = None
    if len(names) != len(set(names)):
        duplicate = f"activity names must be unique: {names}"
    return _Resolver(
        raw_entries, label="activity", other_names=shared_resource_names,
        other_label="shared resource", list_keys=ACTIVITY_LIST_KEYS,
        duplicate_message=duplicate).resolve_all()


def resolve_shared_resources(raw_entries: list[dict],
                             activity_names: set[str]) -> ResolvedEntries:
    """Resolve shared-resource inheritance; ``activity_names`` detects cross-kind parents."""
    return _Resolver(
        raw_entries, label="shared resource", other_names=activity_names,
        other_label="activity", list_keys=SHARED_RESOURCE_LIST_KEYS,
        duplicate_message=None).resolve_all()


def entry_names(raw_entries: list[dict]) -> set[str]:
    return _names_of(raw_entries)
