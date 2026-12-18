"""Metadata model and sample values for the ``bwdesign`` demo workspace."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

#: Built-in Timer starter used when the palette has no starter of its own.
TIMER_ACTIVITY_TYPE_ID = "bw.generalactivities.timer"

#: Plausible input values for the demo activity, by descriptor field type.
_SAMPLE_VALUES = {
    "string": "value",
    "password": "secret",
    "int": "1",
    "integer": "1",
    "long": "1",
    "short": "1",
    "boolean": "true",
    "bool": "true",
    "decimal": "1.0",
    "double": "1.0",
    "float": "1.0",
    "date": "2024-01-01",
    "datetime": "2024-01-01T00:00:00Z",
    "time": "00:00:00",
    "anyuri": "http://example.com",
    "file": "file.txt",
}

#: Plausible demo values by property control (used when a property carries
#: no explicit default).  ``table`` rows are containment objects, not scalar
#: values, so table properties get no sample and are skipped by the demo.
_CONTROL_SAMPLE_VALUES = {
    "file": "config.json",
    "directory": "output",
    "datetime": "2026-01-15T10:30:00",
    "activityreference": "Timer",
}


@dataclass(frozen=True)
class DemoInput:
    """One element of the input-binding XSLT.

    A leaf carries a sample ``value``; a composite node (object or array)
    carries ``children`` instead.  An array's children are its repeated
    ``itemName`` element.  ``name`` is the XML element name and ``type_name``
    the descriptor type of a leaf (a typed literal is emitted for non-strings).
    """

    name: str
    value: str | None = None
    children: tuple[DemoInput, ...] = ()
    type_name: str = "string"

    def __post_init__(self) -> None:
        if self.value is not None and self.children:
            raise ValueError(
                f"input {self.name!r} cannot carry both a value and children")

    def values(self) -> tuple[str, ...]:
        """Every leaf value under this node, for console-safety checks."""
        if self.value is not None:
            return (self.value,)
        return tuple(value for child in self.children for value in child.values())


@dataclass(frozen=True)
class DemoResourceField:
    """One configuration entry of a sample shared-resource instance.

    A leaf carries ``value`` (an EMF attribute of its parent element); a
    composite carries ``children`` (nested configuration elements).  ``many``
    marks a repeated scalar feature, which EMF serialises as an element with
    text rather than an attribute.
    """

    name: str
    value: str | None = None
    type_name: str = "string"
    children: tuple[DemoResourceField, ...] = ()
    many: bool = False


@dataclass(frozen=True)
class DemoResourceBinding:
    """A process property variable that points at a shared-resource instance."""

    variable: str
    resource: str
    type_qname: str


@dataclass(frozen=True)
class DemoResource:
    """A sample shared-resource instance the demo project should contain.

    ``type_qname`` is the ``{namespace}LocalName`` of the BW resource type and
    ``file_extension`` the native resource file suffix (``apiconnectionResource``).
    """

    name: str
    type_qname: str
    file_extension: str
    fields: tuple[DemoResourceField, ...] = ()


@dataclass(frozen=True)
class DemoActivity:
    """One activity the demo process should contain.

    ``type_id`` is the BW activity QName (``bw.<palette>.<activity>``), the
    same value the generated design plugin registers.  ``properties`` are
    activity configuration attributes (the Studio General/Advanced tabs) and
    ``inputs`` are input binding nodes.  ``resource_bindings`` lists the
    process property variables backing shared-resource picker properties.
    """

    name: str
    type_id: str
    kind: str = "sync"  # starter | signalin | sync | async
    properties: tuple[tuple[str, str], ...] = ()
    inputs: tuple[DemoInput, ...] = ()
    outputs: tuple[str, ...] = ()
    resource_bindings: tuple[DemoResourceBinding, ...] = ()

    @property
    def is_starter(self) -> bool:
        # Only a genuine process starter may head the demo process.  A
        # Signal-In is not one: BW requires a starter (a Timer is inserted)
        # in front of it, and the process must run on a single AppNode.
        return self.kind == "starter"


@dataclass(frozen=True)
class DemoApp:
    """A BW application/module pair the console should create."""

    name: str                       # module name; application is <name>.application
    palette_name: str = ""
    process: str = "MainProcess"
    package: str = ""               # defaults to name.lower()
    version: str = "1.0.0"
    activities: tuple[DemoActivity, ...] = ()
    resources: tuple[DemoResource, ...] = ()

    @property
    def application(self) -> str:
        return f"{self.name}.application"

    @property
    def process_qname(self) -> str:
        return f"{self.package or self.name.lower()}.{self.process}"


@dataclass(frozen=True)
class BwDesignResult:
    """Outcome of one ``bwdesign`` console run."""

    returncode: int | None
    output: str
    errors: tuple[str, ...] = ()
    timed_out: bool = False
    workspace: Path | None = None

    @property
    def ok(self) -> bool:
        return (not self.timed_out and self.returncode == 0 and not self.errors)


@dataclass(frozen=True)
class DemoBuild:
    """Outcome of materialising a :class:`DemoApp` with ``bwdesign``."""

    app: DemoApp
    console: BwDesignResult
    commands: tuple[str, ...]
    workspace: Path
    module: Path | None = None
    application: Path | None = None
    destination: Path | None = None
    ear: Path | None = None

    @property
    def ok(self) -> bool:
        return self.console.ok and self.module is not None and self.application is not None


def activity_type_id(palette_name: str, activity_name: str) -> str:
    """BW activity QName for a generated palette activity.

    Mirrors the generated ``plugin.xml``:
    ``bw.<palette.name.lower()>.<activity.name.lower()>``.
    """
    return f"bw.{palette_name.lower()}.{activity_name.lower()}"


def micro_version(version: str) -> str:
    """Normalise a descriptor version to the ``major.minor.micro`` the console wants."""
    parts = [p for p in str(version).split(".") if p]
    while len(parts) < 3:
        parts.append("0")
    return ".".join(parts[:3])


def sample_value(type_name: str, default: str = "", *, control: str | None = None,
                 options: Iterable[str] = ()) -> str:
    """A deterministic demo value for a descriptor field/property type.

    An explicit descriptor default wins; otherwise a control-specific sample
    (file/directory path, ISO-8601 datetime, the inserted Timer activity),
    then the first enum option, then the per-type sample.
    """
    if default not in ("", None):
        return str(default)
    control_sample = _CONTROL_SAMPLE_VALUES.get(str(control or "").lower())
    if control_sample is not None:
        return control_sample
    choices = [str(option) for option in options if str(option) != ""]
    if choices:
        return choices[0]
    return _SAMPLE_VALUES.get(str(type_name or "string").lower(), "value")


def _split_qname(qname: str) -> tuple[str, str]:
    """Split a BW ``{namespace}LocalName`` QName (a bare name has no namespace)."""
    text = str(qname or "")
    if text.startswith("{") and "}" in text:
        namespace, local = text[1:].split("}", 1)
        return namespace, local
    return "", text
