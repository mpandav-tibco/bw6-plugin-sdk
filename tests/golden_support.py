"""Golden-file support for generated output.

Every example is generated into a temporary copy (``generate`` writes logic
stubs next to the descriptor, so the repository copy must not be used), then
two tiers are compared against ``tests/golden``:

1. a manifest of ``sha256  relative/path`` for every generated file, so any
   change anywhere is caught;
2. full-text snapshots of the high-signal files, so a failure shows a readable
   unified diff.

Run ``UPDATE_GOLDEN=1 python -m unittest tests.test_snapshots`` to accept an
intentional change; review the resulting golden diff like any other code.
"""

from __future__ import annotations

import difflib
import hashlib
import io
import os
import shutil
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from functools import lru_cache
from pathlib import Path

from palettekit.cli import main as cli_main

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"
DIFF_LIMIT = 80
MAX_FILE_DIFFS = 5
BINARY_SUFFIXES = {".png", ".gif", ".jpg", ".jpeg", ".ico"}

LARGE = {"multi-sr-demo", "graphql-connector", "sdk-palette"}


def _normalise(path: Path) -> bytes:
    data = path.read_bytes()
    if path.suffix.lower() in BINARY_SUFFIXES:
        # Rendered images differ byte for byte between platforms (the PNG encoder and zlib
        # are not the same on Windows and Linux), so only their presence is part of the
        # golden. Everything else is hashed.
        return b""
    # Generated text uses the platform's line ending; goldens are LF only.
    return data.replace(b"\r\n", b"\n")


@lru_cache(maxsize=None)
def generate_example(name: str) -> dict[str, bytes]:
    """Generate one example in a temp copy and return workspace files by path."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / name
        shutil.copytree(ROOT / "examples" / name, work)
        out = Path(td) / "out"
        _generate(work / "palette.yaml", out)
        workspace = out / "workspace"
        return {path.relative_to(workspace).as_posix(): _normalise(path)
                for path in sorted(workspace.rglob("*")) if path.is_file()}


@lru_cache(maxsize=None)
def generate_stub(name: str) -> dict[str, bytes]:
    """Generate one example without its logic/ folder; return created stubs."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / name
        shutil.copytree(ROOT / "examples" / name, work)
        shutil.rmtree(work / "logic", ignore_errors=True)
        _generate(work / "palette.yaml", Path(td) / "out")
        logic = work / "logic"
        if not logic.is_dir():
            return {}
        return {path.relative_to(work).as_posix(): _normalise(path)
                for path in sorted(logic.rglob("*")) if path.is_file()}


def _generate(descriptor: Path, out: Path) -> None:
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        code = cli_main(["generate", "-d", str(descriptor), "-o", str(out)])
    if code != 0:
        raise RuntimeError(f"generate failed for {descriptor} (exit {code}):\n{output.getvalue()}")


def manifest(files: dict[str, bytes]) -> str:
    lines = [f"{hashlib.sha256(data).hexdigest()}  {rel}"
             for rel, data in sorted(files.items())]
    return "\n".join(lines) + "\n"


def selected_files(name: str, files: dict[str, bytes]) -> list[str]:
    """The files worth a full-text snapshot (the manifest covers the rest)."""
    if name in LARGE:
        return _representative(files)
    return _high_signal(files)


def _high_signal(files: dict[str, bytes]) -> list[str]:
    selected = []
    for rel in sorted(files):
        base = rel.rsplit("/", 1)[-1]
        if base in ("plugin.xml", "MANIFEST.MF", "feature.xml", "plugin.properties"):
            selected.append(rel)
        elif "/OSGI-INF/" in rel and base.endswith(".xml"):
            selected.append(rel)
        elif base.endswith(".xsd"):
            selected.append(rel)
        elif base.endswith(("Input.java", "Output.java", "ActivityBase.java")):
            selected.append(rel)
        elif base.endswith(("SynchronousActivity.java", "AsynchronousActivity.java",
                            "EventSource.java")) and "/runtime/" in rel:
            selected.append(rel)
    return selected


def _representative(files: dict[str, bytes]) -> list[str]:
    predicates = (
        lambda rel: rel.endswith("/plugin.xml"),
        lambda rel: rel.endswith("/META-INF/MANIFEST.MF"),
        lambda rel: rel.endswith("feature.xml"),
        lambda rel: rel.endswith(".xsd"),
        lambda rel: "/design/" in rel and rel.endswith("Section.java"),
        lambda rel: "/design/" in rel and rel.endswith("Editor.java"),
        lambda rel: "/runtime/" in rel and rel.endswith("Resource.java"),
        lambda rel: "/runtime/" in rel and rel.endswith("ResourceImpl.java"),
        lambda rel: "/runtime/" in rel and rel.endswith("ResourceFactory.java"),
    )
    selected = []
    for predicate in predicates:
        match = next((rel for rel in sorted(files) if predicate(rel)), None)
        if match is not None:
            selected.append(match)
    return selected


def _unified(expected: str, actual: str, label: str) -> str:
    diff = list(difflib.unified_diff(
        expected.splitlines(keepends=True), actual.splitlines(keepends=True),
        fromfile=f"golden/{label}", tofile=f"generated/{label}"))
    shown = "".join(diff[:DIFF_LIMIT])
    if len(diff) > DIFF_LIMIT:
        shown += f"\n... {len(diff) - DIFF_LIMIT} more diff lines (total {len(diff)})\n"
    return shown


def _compare_text(path: Path, expected: bytes, label: str) -> str | None:
    """A readable problem description, or None when the golden matches."""
    if not path.is_file():
        return f"missing golden {path} (run UPDATE_GOLDEN=1 python -m unittest tests.test_snapshots)"
    actual = path.read_bytes().replace(b"\r\n", b"\n")
    if actual == expected:
        return None
    try:
        return f"{label} changed:\n" + _unified(actual.decode("utf-8"), expected.decode("utf-8"), label)
    except UnicodeDecodeError:
        return f"golden/{label} differs (binary, {len(actual)} vs {len(expected)} bytes)"


def _write_text(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _stale(root: Path, expected: set[str]) -> list[str]:
    if not root.is_dir():
        return []
    existing = {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}
    return sorted(existing - expected)


def _drop_stale(root: Path, expected: set[str]) -> None:
    if not root.is_dir():
        return
    for path in sorted(root.rglob("*"), reverse=True):
        if path.is_file() and path.relative_to(root).as_posix() not in expected:
            path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def check_example(test, name: str) -> None:
    """Compare one example's generated output with its goldens."""
    files = generate_example(name)
    directory = GOLDEN / name
    manifest_path = directory / "manifest.txt"
    selected = selected_files(name, files)
    files_dir = directory / "files"
    actual_manifest = manifest(files)

    if UPDATE:
        directory.mkdir(parents=True, exist_ok=True)
        manifest_path.write_bytes(actual_manifest.encode("utf-8"))
        for rel in selected:
            _write_text(files_dir / rel, files[rel])
        _drop_stale(files_dir, set(selected))
        return

    problems = []
    if not manifest_path.is_file():
        problems.append(f"missing golden {manifest_path}; run UPDATE_GOLDEN=1")
    else:
        expected = manifest_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if expected != actual_manifest:
            problems.append(f"{name} generated files changed:\n"
                            + _unified(expected, actual_manifest, f"{name}/manifest.txt"))

    changed = 0
    for rel in selected:
        problem = _compare_text(files_dir / rel, files[rel], f"{name}/{rel}")
        if problem is not None:
            changed += 1
            if changed <= MAX_FILE_DIFFS:
                problems.append(problem)
    if changed > MAX_FILE_DIFFS:
        problems.append(f"... and {changed - MAX_FILE_DIFFS} more changed snapshot files")

    stale = _stale(files_dir, set(selected))
    if stale:
        problems.append(f"{name}: golden files without generated output: "
                        f"{', '.join(stale)} (run UPDATE_GOLDEN=1)")
    if problems:
        test.fail("\n\n".join(problems))


def check_stub(test, name: str) -> None:
    """Compare the user-owned logic stubs ``generate`` creates for an example."""
    files = generate_stub(name)
    directory = GOLDEN / "stubs" / name
    test.assertTrue(files, f"no logic stubs were generated for {name}")

    if UPDATE:
        for rel, data in files.items():
            _write_text(directory / rel, data)
        _drop_stale(directory, set(files))
        return

    problems = []
    for rel, data in files.items():
        problem = _compare_text(directory / rel, data, f"stubs/{name}/{rel}")
        if problem is not None:
            problems.append(problem)
    stale = _stale(directory, set(files))
    if stale:
        problems.append(f"stubs/{name}: golden files without generated output: "
                        f"{', '.join(stale)} (run UPDATE_GOLDEN=1)")
    if problems:
        test.fail("\n\n".join(problems))
