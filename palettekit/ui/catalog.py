"""Template and reference catalogs for the designer UI."""
from __future__ import annotations

import os
from pathlib import Path

from .. import output
from ..descriptor import load
from .documents import STARTER, dump_model


def sdk_root() -> Path | None:
    """Locate the SDK checkout for examples/docs, if it is available.

    Works from a source checkout; installed wheels fall back to the built-in
    starter and the offline reference summary.
    """
    env = os.environ.get("PALETTEKIT_SDK_ROOT")
    candidates = [Path(env)] if env else []
    candidates += list(Path(__file__).resolve().parents)
    candidates.append(Path.cwd())
    for candidate in candidates:
        if (candidate / "examples").is_dir() or (candidate / "docs" / "DESCRIPTOR.md").is_file():
            return candidate
    return None


def template_catalog() -> list[dict]:
    from . import server
    items = [{"name": "starter", "path": "(built in)", "yaml": dump_model(STARTER)}]
    root = server.sdk_root()
    if root is not None:
        for path in sorted((root / "examples").glob("*/palette.yaml")):
            try:
                load(path)  # only offer valid examples
                text = path.read_text(encoding="utf-8")
            except Exception as exc:  # noqa: BLE001 - catalog scan boundary: log and skip broken examples
                output.err(f"[palettekit] warning: skipping broken example {path}: "
                           f"{type(exc).__name__}: {exc}")
                continue
            items.append({"name": path.parent.name, "path": str(path), "yaml": text})
    return items


def detected_bw_home() -> str:
    """Best-effort BW home detection for the UI."""
    for env in ("BW_HOME", "TIBCO_HOME"):
        value = os.environ.get(env)
        if value:
            return value
    root = Path.home() / "tibco_home" / "bw6"
    if root.is_dir():
        versions = sorted(p for p in root.iterdir() if p.is_dir())
        if versions:
            return str(versions[-1])
    return ""


def reference_markdown() -> str:
    from . import server
    root = server.sdk_root()
    path = root / "docs" / "DESCRIPTOR.md" if root is not None else None
    if path is not None and path.is_file():
        return path.read_text(encoding="utf-8")
    return (
        "Descriptor reference (offline summary)\n\n"
        "Top level: palette, demo, sharedResources[], activities[].\n"
        "Shared-resource field keys: type, control, section, enum, hidden, placeholder, "
        "visibleWhen, enabledWhen, requiredWhen, validation, readOnly, priority, columns, group, "
        "resourceType, resourceFileExtension, resourceViewer, valueMap, moduleProperty.\n"
        "Activities: name, description, kind (sync|async|starter|signalin), schema (inline|dynamic), "
        "resource, customTabs[] (name, label), properties[] (tab: general|advanced|<custom tab name>), "
        "input[], output[], fault[], or inputSchema/outputSchema/faultSchema "
        "({file: path.xsd|wsdl, element: RootElement} or {file, message}) "
        "to import fields from an XSD/WSDL file next to palette.yaml.\n"
        "Inheritance: an activity or shared resource may set abstract: true (template only, "
        "never generated) and/or extends: <Name> (single parent of the same kind).\n"
    )
