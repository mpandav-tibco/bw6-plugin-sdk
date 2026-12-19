"""Round-trip YAML merge helpers that preserve comments and formatting."""
from __future__ import annotations

from typing import Any, cast


def _token_like(token, value: str):
    import copy

    out = copy.copy(token)
    out.value = value
    return out


def _split_comment(value: str | None) -> tuple[str | None, str | None]:
    """Split a comment token into (inline part, following lines)."""
    if not value:
        return None, None
    lines = value.splitlines(keepends=True)
    if not lines:
        return None, None
    first = lines[0]
    if first.lstrip().startswith("#"):
        inline = first if first.endswith("\n") else first + "\n"
        rest = "".join(lines[1:])
    else:
        inline = None
        rest = value
    return inline, (rest or None)


def _leading_text(tokens, at_start: bool) -> str:
    text = "".join(token.value for token in tokens)
    if at_start:
        return text.lstrip("\n")
    if not text.startswith("\n"):
        text = "\n" + text
    return text


def _to_rt(value):
    """Convert a plain JSON value into ruamel's round-trip containers."""
    if isinstance(value, dict):
        from ruamel.yaml.comments import CommentedMap

        out = CommentedMap()
        for key, item in value.items():
            out[key] = _to_rt(item)
        return out
    if isinstance(value, list):
        from ruamel.yaml.comments import CommentedSeq

        out = CommentedSeq()
        for item in value:
            out.append(_to_rt(item))
        return out
    return value


def _capture_map_comments(mapping: dict) -> tuple[dict, tuple[str, object] | None]:
    """Detach leading comments from a CommentedMap, keyed by their node."""
    ca = getattr(mapping, "ca", None)
    if ca is None:
        return {}, None
    keys = list(mapping.keys())
    leading: dict = {}
    trailing = None
    if not keys:
        return leading, trailing
    if ca.comment and len(ca.comment) > 1 and ca.comment[1]:
        tokens = ca.comment[1]
        column = getattr(getattr(tokens[0], "start_mark", None), "column", 0) or 0
        leading[keys[0]] = (" " * column + _leading_text(tokens, True), tokens[0])
        ca.comment[1] = None
    for index, key in enumerate(keys):
        entry = ca.items.get(key)
        if not entry or len(entry) < 3 or entry[2] is None:
            continue
        token = entry[2]
        inline, rest = _split_comment(token.value)
        entry[2] = _token_like(token, inline) if inline else None
        if not rest:
            continue
        text = rest if rest.startswith("\n") else "\n" + rest
        if index + 1 < len(keys):
            leading[keys[index + 1]] = (text, token)
        else:
            trailing = (text, token)
    return leading, trailing


def _restore_map_comments(mapping: dict, leading: dict,
                          trailing: tuple[str, object] | None) -> None:
    ca = getattr(mapping, "ca", None)
    if ca is None:
        return
    keys = list(mapping.keys())
    if not keys:
        return
    if ca.comment is None:
        ca.comment = [None, None]
    while len(ca.comment) < 2:
        ca.comment.append(None)
    ca.comment[1] = None
    for index, key in enumerate(keys):
        item = leading.get(key)
        if item is None:
            continue
        text, token = item
        if index == 0:
            token.value = text.lstrip()
            ca.comment[1] = [token]
        else:
            _attach_post(ca, keys[index - 1], text, token)
    if trailing is not None:
        _attach_post(ca, keys[-1], trailing[0], trailing[1])


def _attach_post(ca, key, text: str, token) -> None:
    entry = ca.items.setdefault(key, [None, None, None, None])
    while len(entry) < 4:
        entry.append(None)
    if not text.startswith("\n"):
        text = "\n" + text
    existing = entry[2].value if entry[2] is not None else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    combined = existing + (text[1:] if existing else text)
    target = entry[2] if entry[2] is not None else token
    target.value = combined
    entry[2] = target


def _merge_mapping(base: dict, incoming: dict) -> dict:
    leading, trailing = _capture_map_comments(base)
    for key in list(base.keys()):
        if key not in incoming:
            del base[key]
            ca = getattr(base, "ca", None)
            if ca is not None:
                ca.items.pop(key, None)
    for key, value in incoming.items():
        if key in base:
            merged = _merge_value(base[key], value)
            base[key] = merged
            _sync_child_comment(base, key, merged)
        else:
            base[key] = _to_rt(value)
    _restore_map_comments(base, leading, trailing)
    return base


def _sync_child_comment(mapping: dict, key, child) -> None:
    """Keep a parent's pre-value comment in sync with a nested document node."""
    ca = getattr(mapping, "ca", None)
    if ca is None or getattr(child, "ca", None) is None:
        return
    entry = ca.items.get(key)
    if not entry or len(entry) < 4:
        return
    comment = getattr(getattr(child, "ca", None), "comment", None)
    entry[3] = comment[1] if comment and len(comment) > 1 else None


def _item_name(item):
    if not isinstance(item, dict) or "name" not in item:
        return None
    name = item["name"]
    try:
        hash(name)
    except TypeError:
        return None
    return name


def _match_sequence(base: list, incoming: list) -> list:
    used: set[int] = set()
    matches: list[int | None] = [None] * len(incoming)
    by_name: dict = {}
    for index, item in enumerate(base):
        name = _item_name(item)
        if name is not None:
            by_name.setdefault(name, []).append(index)
    # Name matches win over positional matches so inserting/removing a field
    # does not shift comments onto a different node.
    for position, item in enumerate(incoming):
        name = _item_name(item)
        if name is None:
            continue
        queue = by_name.get(name) or []
        while queue and queue[0] in used:
            queue.pop(0)
        if queue:
            matched = queue.pop(0)
            matches[position] = matched
            used.add(matched)
    for position in range(len(incoming)):
        if matches[position] is None and position < len(base) and position not in used:
            matches[position] = position
            used.add(position)
    return matches


def _seq_leading_comment(ca: Any) -> dict:
    """Detach the leading comment of a sequence (keyed at index 0)."""
    leading: dict = {}
    if ca.comment and len(ca.comment) > 1 and ca.comment[1]:
        tokens = ca.comment[1]
        column = getattr(getattr(tokens[0], "start_mark", None), "column", 0) or 0
        leading[0] = (" " * column + _leading_text(tokens, True), tokens[0])
        ca.comment[1] = None
    return leading


def _detach_entry_rest(entry: Any, slot: int) -> tuple[str, object] | None:
    """Detach the following-lines comment held in ``entry[slot]``.

    Keeps only the inline part in the entry and returns ``(text, token)`` for
    the detached rest, or None when there is no rest.
    """
    token = entry[slot]
    inline, rest = _split_comment(token.value)
    entry[slot] = _token_like(token, inline) if inline else None
    if not rest:
        return None
    text = rest if rest.startswith("\n") else "\n" + rest
    return text, token


def _record_detached(detached: tuple[str, object], index: int, seq_len: int,
                     leading: dict) -> tuple[str, object] | None:
    """File a detached comment as the next item's leading comment, or return
    it as the trailing comment when it belongs past the last item."""
    if index + 1 < seq_len:
        leading[index + 1] = detached
        return None
    return detached


def _capture_dict_item_comment(item: Any, index: int, seq_len: int,
                               leading: dict) -> tuple[str, object] | None:
    keys = list(item.keys())
    item_ca = cast(Any, getattr(item, "ca", None))
    entry = item_ca.items.get(keys[-1])
    if not entry or len(entry) < 3 or entry[2] is None:
        return None
    detached = _detach_entry_rest(entry, 2)
    if detached is None:
        return None
    return _record_detached(detached, index, seq_len, leading)


def _capture_scalar_item_comment(ca: Any, index: int, seq_len: int,
                                 leading: dict) -> tuple[str, object] | None:
    entry = ca.items.get(index)
    if not entry or entry[0] is None:
        return None
    detached = _detach_entry_rest(entry, 0)
    if detached is None:
        return None
    return _record_detached(detached, index, seq_len, leading)


def _capture_seq_item_comment(ca: Any, index: int, item: Any, seq_len: int,
                              leading: dict) -> tuple[str, object] | None:
    if isinstance(item, dict) and item and getattr(item, "ca", None) is not None:
        return _capture_dict_item_comment(item, index, seq_len, leading)
    return _capture_scalar_item_comment(ca, index, seq_len, leading)


def _capture_seq_comments(seq: list) -> tuple[dict, tuple[str, object] | None, dict]:
    ca = getattr(seq, "ca", None)
    if ca is None:
        return {}, None, {}
    leading = _seq_leading_comment(ca)
    trailing = None
    for index, item in enumerate(seq):
        detached_trailing = _capture_seq_item_comment(ca, index, item, len(seq), leading)
        if detached_trailing is not None:
            trailing = detached_trailing
    entries = dict(ca.items)
    return leading, trailing, entries


def _attach_seq_post(seq: list, index: int, text: str, token) -> None:
    item = seq[index]
    if isinstance(item, dict) and item:
        _attach_post(getattr(item, "ca", None), list(item.keys())[-1], text, token)
        return
    entry = cast(Any, getattr(seq, "ca", None)).items.setdefault(index, [None, None, None, None])
    while len(entry) < 4:
        entry.append(None)
    if not text.startswith("\n"):
        text = "\n" + text
    existing = entry[0].value if entry[0] is not None else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    combined = existing + (text[1:] if existing else text)
    target = entry[0] if entry[0] is not None else token
    target.value = combined
    entry[0] = target


def _restore_seq_comments(seq: list, leading: dict,
                          trailing: tuple[str, object] | None,
                          old_to_new: dict, entries: dict) -> None:
    ca = getattr(seq, "ca", None)
    if ca is None:
        return
    new_to_old = {new: old for old, new in old_to_new.items()}
    if ca.comment is None:
        ca.comment = [None, None]
    while len(ca.comment) < 2:
        ca.comment.append(None)
    ca.comment[1] = None
    ca.items.clear()
    for old, entry in entries.items():
        new = old_to_new.get(old)
        if new is not None:
            ca.items[new] = entry
    if not seq:
        return
    for position in range(len(seq)):
        old = new_to_old.get(position)
        item = leading.get(old) if old is not None else None
        if item is None:
            continue
        text, token = item
        if position == 0:
            token.value = text.lstrip()
            ca.comment[1] = [token]
        else:
            _attach_seq_post(seq, position - 1, text, token)
    if trailing is not None:
        _attach_seq_post(seq, len(seq) - 1, trailing[0], trailing[1])


def _merge_sequence(base: list, incoming: list) -> list:
    matches = _match_sequence(base, incoming)
    old_to_new = {old: new for new, old in enumerate(matches) if old is not None}
    leading, trailing, entries = _capture_seq_comments(base)
    new_items = []
    for position, item in enumerate(incoming):
        old = matches[position]
        if old is not None:
            new_items.append(_merge_value(base[old], item))
        else:
            new_items.append(_to_rt(item))
    list.__setitem__(base, slice(None), new_items)
    _restore_seq_comments(base, leading, trailing, old_to_new, entries)
    return base


def _merge_value(base, incoming):
    """Merge ``incoming`` onto ``base`` in place, keeping round-trip metadata."""
    if isinstance(incoming, dict):
        if not isinstance(base, dict):
            return _to_rt(incoming)
        return _merge_mapping(base, incoming)
    if isinstance(incoming, list):
        if not isinstance(base, list):
            return _to_rt(incoming)
        return _merge_sequence(base, incoming)
    if base == incoming and isinstance(base, bool) == isinstance(incoming, bool):
        return base
    return _to_rt(incoming)
