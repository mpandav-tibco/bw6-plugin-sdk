"""Create and find the user-owned per-activity unit test files."""

from __future__ import annotations

from pathlib import Path

from .. import output
from ..descriptor import Descriptor
from .context import _variant, logic_test_dir, test_file_name
from .render import render_unit_test


def ensure_unit_tests(descriptor: Descriptor) -> list[Path]:
    """Create missing ``logic/test/<Activity>LogicTest.java`` files once.

    Existing files are never overwritten.  Returns the per-activity test
    paths (created and pre-existing) for built-in variants.
    """
    test_dir = logic_test_dir(descriptor)
    if test_dir is None:
        return []
    paths: list[Path] = []
    for activity in descriptor.activities:
        if _variant(activity) is None:
            continue
        path = test_dir / test_file_name(activity)
        paths.append(path)
        if path.is_file():
            continue
        text = render_unit_test(descriptor, activity)
        test_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        output.info(f"created {path} - this file is yours; it is never overwritten")
    return paths


def find_unit_tests(descriptor: Descriptor) -> list[Path]:
    test_dir = logic_test_dir(descriptor)
    if test_dir is None or not test_dir.is_dir():
        return []
    return sorted(test_dir.rglob("*.java"))
