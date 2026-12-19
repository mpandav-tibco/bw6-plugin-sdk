"""Generate and locate the per-activity JUnit test files."""

from __future__ import annotations

from pathlib import Path

from .. import output
from ..descriptor import Activity, Descriptor
from .context import _context, _logic_dir, _variant, logic_test_dir, test_file_name
from .render import _render_async, _render_starter, _render_sync


def render_unit_test(descriptor: Descriptor, activity: Activity,
                     *, logic_dir: Path | None = None) -> str:
    """Render the unit test for one activity (typed shape by default)."""
    effective_logic = logic_dir if logic_dir is not None else _logic_dir(descriptor)
    ctx = _context(descriptor, activity, effective_logic)
    if ctx.variant == "sync":
        lines = _render_sync(ctx)
    elif ctx.variant == "async":
        lines = _render_async(ctx)
    else:
        lines = _render_starter(ctx)
    return "\n".join(lines)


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
