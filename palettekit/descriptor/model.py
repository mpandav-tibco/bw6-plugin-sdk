"""Dataclasses of the parsed palette descriptor."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as dataclass_field
from pathlib import Path

from .constants import EVENT_SOURCE_KINDS


@dataclass
class VisibilityRule:
    field: str
    equals: str | None = None
    not_equals: str | None = None
    in_values: list[str] = dataclass_field(default_factory=list)


@dataclass
class ValueSource:
    """Dynamic values for a combo property.

    Exactly one form is used: ``property`` (another activity property holding
    the values) or ``resource`` + ``field`` (a field of a shared resource the
    activity references). ``field`` is a dot-separated path so a nested
    configuration object can be addressed (``advanced.operations``).
    """
    property: str | None = None
    resource: str | None = None
    field: str | None = None


@dataclass
class TableColumn:
    """One column of a ``table`` property: an attribute of the generated row."""

    name: str
    label: str = ""
    type: str = "string"
    width: int = 0               # 0 = default column width
    editor: str = ""             # text | checkbox (auto from type when empty)


@dataclass
class Property:
    name: str
    label: str
    type: str = "string"
    default: str = ""
    tooltip: str = ""
    tab: str = "general"          # general | advanced
    module_property: bool = True  # allow BW module property substitution
    resource: str | None = None   # shared resource name for resourceRef properties
    resource_type: str | None = None  # external BW SR QName, e.g. {http://...}TypeName
    control: str | None = None    # text|password|combo|checkbox|radio|spinner|
                                  # file|directory|datetime|table|
                                  # activityReference|button (auto when None)
    file_extensions: list[str] = dataclass_field(default_factory=list)  # file dialog filters
    file_dialog_title: str = ""   # picker dialog title (file/directory controls)
    columns: list[TableColumn] = dataclass_field(default_factory=list)  # table rows
    activity_filter: list[str] = dataclass_field(default_factory=list)  # activityRef types
    enum: list[str] = dataclass_field(default_factory=list)  # options for combo/radio
    values_from: ValueSource | None = None  # dynamic combo values
    validation: dict | None = None          # min/max for integer controls
    visible_when: VisibilityRule | None = None
    enabled_when: VisibilityRule | None = None
    required_when: VisibilityRule | None = None


@dataclass
class Field:
    name: str
    type: str = "string"
    optional: bool = False
    fields: list[Field] = dataclass_field(default_factory=list)
    item_name: str | None = None
    item_type: str = "string"
    enum: list[str] = dataclass_field(default_factory=list)
    resource_file_extension: str = ""
    resource_viewer: str = "resource"   # resource | identity
    value_map: dict | None = None       # e.g. {field: scheme, values: {HTTP: 8080}}
    hidden: bool = False                # keep in the EMF model, hide from the UI
    placeholder: str = ""               # hint text for empty text controls
    module_property: bool = True
    default: str = ""
    label: str = ""
    tooltip: str = ""
    section: str = "General"      # SR UI section/group name
    control: str | None = None    # text|password|combo|checkbox|radio|spinner (auto when None)
    resource_type: str | None = None  # external BW SR QName for SR reference fields
    visible_when: VisibilityRule | None = None
    enabled_when: VisibilityRule | None = None
    required_when: VisibilityRule | None = None
    validation: dict | None = None
    read_only: bool = False            # control stays populated but cannot be edited
    priority: int = 0                 # higher priority renders first within a section
    columns: list[dict] = dataclass_field(default_factory=list)  # table column definitions for arrays
    group: dict | None = None         # collapsible group inside a section


@dataclass
class CustomTab:
    """An extra property tab whose UI the palette author hand-writes.

    ``name`` is a Java identifier (the section class is
    ``<Activity><name>Section``); ``label`` defaults to ``name``.
    """
    name: str
    label: str = ""

    def __post_init__(self) -> None:
        if not self.label:
            self.label = self.name


@dataclass
class CustomSection:
    """An extra shared-resource form section the author hand-writes.

    ``name`` is a Java identifier (the section class is
    ``<Resource><name>Section``); ``label`` defaults to ``name``.
    """
    name: str
    label: str = ""

    def __post_init__(self) -> None:
        if not self.label:
            self.label = self.name


@dataclass
class TestConnection:
    """Design-time "Test Connection" hook for a shared resource.

    ``label`` is the button text (and section header) in the generated
    test-connection section; it defaults to ``"Test Connection"``.
    """
    label: str = "Test Connection"


@dataclass
class Activity:
    name: str
    description: str = ""
    documentation: str = ""     # longer description used in generated docs
    kind: str = "sync"            # starter | signalin | sync | async
    schema: str = "inline"       # inline | dynamic
    resource: str | None = None   # optional shared resource name
    runtime_template: str | None = None  # optional custom runtime template
    custom_tabs: list[CustomTab] = dataclass_field(default_factory=list)
    properties: list[Property] = dataclass_field(default_factory=list)
    input: list[Field] = dataclass_field(default_factory=list)
    output: list[Field] = dataclass_field(default_factory=list)
    fault: list[Field] = dataclass_field(default_factory=list)
    icon: Path | None = None          # optional PNG, resolved against the descriptor file
    abstract: bool = False            # template only; never generated (filtered at load)
    extends: str | None = None        # direct inheritance parent, when resolved from one

    @property
    def is_event_source(self) -> bool:
        return self.kind in EVENT_SOURCE_KINDS

    @property
    def general_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "general"]

    @property
    def advanced_properties(self) -> list[Property]:
        return [p for p in self.properties if p.tab == "advanced"]

    def custom_properties(self, tab_name: str) -> list[Property]:
        """Model-only properties declared on the custom tab ``tab_name``."""
        return [p for p in self.properties if p.tab == tab_name]

    @property
    def property(self) -> Property:
        general = self.general_properties
        if general:
            return general[0]
        if self.properties:
            return self.properties[0]
        return Property(name="property", label="Property")


@dataclass
class SharedResource:
    name: str
    display_name: str
    fields: list[Field] = dataclass_field(default_factory=list)
    custom_sections: list[CustomSection] = dataclass_field(default_factory=list)
    test_connection: TestConnection | None = None  # design-time test hook
    icon: Path | None = None          # optional PNG, resolved against the descriptor file
    abstract: bool = False            # template only; never generated (filtered at load)
    extends: str | None = None        # direct inheritance parent, when resolved from one

    def custom_fields(self, section_name: str) -> list[Field]:
        """Model-only top-level fields declared in the custom section."""
        return [f for f in self.fields if f.section == section_name]


@dataclass
class DocumentationLink:
    label: str
    url: str


@dataclass
class PaletteDocumentation:
    overview: str = ""
    links: list[DocumentationLink] = dataclass_field(default_factory=list)


@dataclass
class Palette:
    name: str
    display_name: str
    package: str
    namespace: str
    version: str
    provider: str
    documentation: PaletteDocumentation = dataclass_field(default_factory=PaletteDocumentation)
    icon: Path | None = None          # optional PNG, resolved against the descriptor file


@dataclass
class Descriptor:
    palette: Palette
    activities: list[Activity]
    shared_resources: list[SharedResource] = dataclass_field(default_factory=list)
    source: Path | None = None
    demo_app_dir: Path | None = None
    activities_from_inheritance: int = 0
    shared_resources_from_inheritance: int = 0

    @property
    def activity(self) -> Activity:
        """Backward-compatible accessor for the single-activity generator."""
        if not self.activities:
            raise ValueError("descriptor has no activities")
        return self.activities[0]
