"""Naming and per-activity context for the generated unit tests."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..descriptor import Activity, Descriptor

# ---------------------------------------------------------------------------
# naming / context
# ---------------------------------------------------------------------------

_VARIANTS = ("sync", "async", "starter", "signalin")


@dataclass(frozen=True)
class _Ctx:
    descriptor: Descriptor
    activity: Activity
    variant: str
    typed: bool
    runtime_package: str
    model_type: str
    factory_type: str
    runtime_class: str

    @property
    def name(self) -> str:
        return self.activity.name

    @property
    def model_simple(self) -> str:
        return self.activity.name

    @property
    def factory_simple(self) -> str:
        return self.factory_type.rsplit(".", 1)[-1]


def _is_multi(descriptor: Descriptor) -> bool:
    return len(descriptor.activities) > 1


def _runtime_package(descriptor: Descriptor, activity: Activity) -> str:
    base = f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.runtime"
    return f"{base}.{activity.name.lower()}" if _is_multi(descriptor) else base


def _model_package(descriptor: Descriptor, activity: Activity) -> str:
    base = f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.model"
    if _is_multi(descriptor):
        base = f"{base}.{activity.name.lower()}"
    return f"{base}.{descriptor.palette.name.lower()}"


def _runtime_class(activity: Activity, variant: str) -> str:
    return {
        "sync": f"{activity.name}SynchronousActivity",
        "async": f"{activity.name}AsynchronousActivity",
        "starter": f"{activity.name}EventSource",
        "signalin": f"{activity.name}EventSource",
    }[variant]


def _variant(activity: Activity) -> str | None:
    variant = activity.runtime_template or activity.kind
    return variant if variant in _VARIANTS else None


def _logic_dir(descriptor: Descriptor) -> Path | None:
    if descriptor.source is None:
        return None
    return Path(descriptor.source).resolve().parent / "logic"


def _is_typed(logic_dir: Path | None, activity: Activity, runtime_class: str) -> bool:
    """Whether the user-owned class extends the generated typed base.

    A missing file will be created as a typed stub by the next build; an
    existing raw-API class (``extends AsyncActivity`` etc.) keeps its shape,
    and the generated test must match it to compile at all.
    """
    if logic_dir is None:
        return True
    path = logic_dir / f"{runtime_class}.java"
    if not path.is_file():
        return True
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    return re.search(rf"extends\s+{re.escape(activity.name)}ActivityBase\b", text) is not None


def _context(descriptor: Descriptor, activity: Activity, logic_dir: Path | None) -> _Ctx:
    variant = _variant(activity)
    if variant is None:
        raise ValueError(
            f"activity {activity.name}: runtimeTemplate "
            f"{activity.runtime_template!r} is not a built-in variant; "
            "no typed unit test is generated for a custom template")
    runtime_class = _runtime_class(activity, variant)
    model_pkg = _model_package(descriptor, activity)
    return _Ctx(
        descriptor=descriptor, activity=activity, variant=variant,
        typed=_is_typed(logic_dir, activity, runtime_class),
        runtime_package=_runtime_package(descriptor, activity),
        model_type=f"{model_pkg}.{activity.name}",
        factory_type=f"{model_pkg}.{descriptor.palette.name}Factory",
        runtime_class=runtime_class,
    )


def test_file_name(activity: Activity) -> str:
    return f"{activity.name}LogicTest.java"


def logic_test_dir(descriptor: Descriptor) -> Path | None:
    logic = _logic_dir(descriptor)
    return logic / "test" if logic is not None else None
