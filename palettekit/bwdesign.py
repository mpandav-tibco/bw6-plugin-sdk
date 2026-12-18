"""Drive BusinessWorks' own headless design-time console (``bwdesign``).

BW 6 ships ``bwdesign`` - an Eclipse launcher for the design-time product
whose stdin is a small command console (``bwdesign [options] command <args>``).
The console exposes the same project/process/activity operations as Studio::

    system:createBWApplicationModule DemoApp MainProcess 1.0.0
    system:createActivity DemoApp demoapp.MainProcess bw.generalactivities.timer
    system:validate DemoApp
    system:export -e DemoApp.application /tmp/out

PaletteKit uses that console instead of hand-writing ``.bwp`` XML:
this module turns a descriptor (plus the activity metadata the SDK already
knows) into a console script, runs it in a throw-away Eclipse workspace and
collects the generated BW projects.  The headless profile has no
``configureActivity``/``createTest*`` commands, so property values and simple
input mappings are written into the generated ``.bwp`` between the creation
run and the validation run (see :func:`configure_process_text`).

Everything here is optional: :func:`find_bwdesign` returns ``None`` when BW is
not installed, and callers fall back to the pre-built demo application.
"""

from __future__ import annotations

import contextlib
import html
import os
import re
import shutil
import subprocess
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .bwinstall import bw_dir
from .cli_process import terminate_process_group

#: Built-in Timer starter used when the palette has no starter of its own.
TIMER_ACTIVITY_TYPE_ID = "bw.generalactivities.timer"

#: Console option that selects an Eclipse workspace.
WORKSPACE_OPTION = "-data"

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

#: Launcher name suffixes, most platform-appropriate first.
_WINDOWS_SUFFIXES = (".exe", ".bat", ".cmd", "")
_POSIX_SUFFIXES = ("", ".exe", ".bat", ".cmd")

#: Console lines that mark a failed command.  BW mixes ``[ERROR]`` with
#: log4j-style ``ERROR``/``SEVERE`` prefixes and Eclipse ``!ENTRY`` records.
_ERROR_MARKERS = re.compile(
    r"\[(?:ERROR|SEVERE|FATAL)\]"         # [ERROR] ... anywhere on the line
    r"|^\s*(?:ERROR|SEVERE|FATAL)\b"      # ERROR com.tibco... / SEVERE: ...
    r"|^\s*!ENTRY\b.*\s4\s+\d+\s+\d+"     # Eclipse log entry, severity 4 (error)
)

#: XSD constructor function for descriptor field types that are not strings.
#: An ``xsl:value-of`` yields an untyped string, which BW's input validator
#: refuses to convert to a typed element ("Invalid conversion from string to
#: int. See Constructor Functions."), so typed leaves wrap their literal.
_XSD_CONSTRUCTORS = {
    "int": "int",
    "integer": "int",
    "long": "long",
    "short": "short",
    "boolean": "boolean",
    "bool": "boolean",
    "decimal": "decimal",
    "double": "double",
    "float": "float",
    "date": "date",
    "datetime": "dateTime",
    "time": "time",
    "anyuri": "anyURI",
}

_XSD_NAMESPACE = "http://www.w3.org/2001/XMLSchema"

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

# ---------------------------------------------------------------------------
# Metadata model
# ---------------------------------------------------------------------------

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
class DemoActivity:
    """One activity the demo process should contain.

    ``type_id`` is the BW activity QName (``bw.<palette>.<activity>``), the
    same value the generated design plugin registers.  ``properties`` are
    activity configuration attributes (the Studio General/Advanced tabs) and
    ``inputs`` are input binding nodes.
    """

    name: str
    type_id: str
    kind: str = "sync"  # starter | signalin | sync | async
    properties: tuple[tuple[str, str], ...] = ()
    inputs: tuple[DemoInput, ...] = ()
    outputs: tuple[str, ...] = ()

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


# ---------------------------------------------------------------------------
# Descriptor -> metadata
# ---------------------------------------------------------------------------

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


def _input_nodes(fields) -> tuple[DemoInput, ...]:
    """Input binding nodes for *fields*, with a sample value on every leaf.

    Scalar fields become one ``xsl:value-of`` cell; objects nest their
    sub-fields; arrays repeat their ``itemName`` element with the item's
    leaves.  Optional fields are populated too, so the demo exercises more of
    the activity's shape.
    """
    return tuple(_input_node(field) for field in fields or ())


def _input_node(field) -> DemoInput:
    """One input node for a descriptor field (recursing through composites)."""
    ftype = str(field.type or "string").lower()
    if ftype == "object":
        return DemoInput(field.name, children=_input_nodes(field.fields))
    if ftype == "array":
        item_name = field.item_name or "item"
        if field.fields:
            return DemoInput(
                field.name,
                children=(DemoInput(item_name,
                                    children=_input_nodes(field.fields)),))
        return DemoInput(
            field.name,
            children=(DemoInput(item_name,
                                value=sample_value(field.item_type),
                                type_name=field.item_type),))
    return DemoInput(field.name, value=sample_value(
        field.type, field.default, options=field.enum or ()),
        type_name=field.type)


def demo_app_from_descriptor(descriptor, *, name: str | None = None) -> DemoApp:
    """Build the console metadata for ``descriptor``.

    The descriptor is the SDK's activity metadata source: palette/activity
    names give the QName, ``kind`` says starter vs activity, properties and
    input fields give the values to configure.  Table properties are skipped:
    they hold typed containment rows, not a scalar sample value, and no
    validator requires a row to be present. Button properties are skipped
    too: they are design-time actions with no model value to configure.
    """
    activities = []
    for activity in descriptor.activities:
        activities.append(DemoActivity(
            name=activity.name,
            type_id=activity_type_id(descriptor.palette.name, activity.name),
            kind=activity.kind,
            properties=tuple(
                (prop.name, sample_value(prop.type, prop.default,
                                         control=prop.control,
                                         options=prop.enum or ()))
                for prop in activity.properties
                if str(prop.control or "").strip().lower() not in ("table", "button")
            ),
            inputs=_input_nodes(activity.input),
            outputs=tuple(field.name for field in activity.output),
        ))
    return DemoApp(
        name=name or f"{descriptor.palette.name}Demo",
        palette_name=descriptor.palette.name,
        version=descriptor.palette.version,
        activities=tuple(activities),
    )


# ---------------------------------------------------------------------------
# Console script construction
# ---------------------------------------------------------------------------

def console_value(value: object) -> str:
    """Quote a console argument the way the BW command parser expects.

    Control characters (newlines, tabs, ...) are rejected: the console reads
    one command per line, so a quoted newline would start a new command and
    let descriptor values inject console commands.
    """
    text = str(value)
    if _CONTROL_CHARS.search(text):
        raise ValueError(
            f"console value contains a control character: {text!r}")
    if not any(ch.isspace() or ch in "\"'" for ch in text):
        return text
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _ordered_activities(app: DemoApp) -> list[DemoActivity]:
    """Starter first, then the rest in descriptor order."""
    activities = list(app.activities)
    starter = next((a for a in activities if a.is_starter), None)
    if starter is None:
        return activities
    return [starter] + [a for a in activities if a is not starter]


def console_commands(app: DemoApp, *, validate: bool = False,
                     export_to: str | Path | None = None) -> list[str]:
    """The ``bwdesign`` console script for *app* (one command per line).

    Only module/activity creation and linking go through the console: the
    headless bwdesign profile has no ``configureActivity`` or ``createTest*``
    commands (BW 6.13 reports ``Command not found``), so property values and
    input mappings are written into the generated ``.bwp`` by
    :func:`configure_process_text` between creation and validation.
    """
    qname = app.process_qname
    commands = [
        f"system:createBWApplicationModule {app.name} {app.process} {micro_version(app.version)}"
    ]
    previous: str | None = None
    ordered = _ordered_activities(app)
    if not ordered or not ordered[0].is_starter:
        commands.append(f"system:createActivity {app.name} {qname} {TIMER_ACTIVITY_TYPE_ID}")
        previous = "Timer"
    for activity in ordered:
        commands.append(f"system:createActivity {app.name} {qname} {activity.type_id}")
        if previous is not None:
            commands.append(
                f"system:linkActivity -c {app.name} {qname} {previous} {activity.name}")
        previous = activity.name

    if validate:
        commands.append(f"system:validate {app.name}")
    if export_to is not None:
        commands.append(
            f"system:export -e {app.application} {console_value(export_to)}")
    return commands


def _escape_xml_attr(value: str) -> str:
    """Escape *value* for a double-quoted XML attribute."""
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _check_console_safe(value: object) -> None:
    if _CONTROL_CHARS.search(str(value)):
        raise ValueError(f"console value contains a control character: {value!r}")


def _cap_first(name: str) -> str:
    return name[:1].upper() + name[1:]


def _xpath_string_literal(value: str) -> str:
    """An XPath 1.0 string literal evaluating to *value*."""
    if "'" not in value:
        return f"'{value}'"
    if '"' not in value:
        return f'"{value}"'
    quoted = []
    for index, part in enumerate(value.split("'")):
        if index:
            quoted.append("\"'\"")
        if part:
            quoted.append(f"'{part}'")
    return "concat(" + ", ".join(quoted) + ")"


_INPUT_NODE = re.compile(r"[A-Za-z_][\w.-]*")


def _input_node_name(node: str) -> str:
    if not _INPUT_NODE.fullmatch(node):
        raise ValueError(f"invalid input node name: {node!r}")
    return node


def _input_child_xml(node: str, value: str, type_name: str = "string") -> str:
    node = _input_node_name(node)
    select = _escape_xml_attr(_xpath_string_literal(value))
    constructor = _XSD_CONSTRUCTORS.get(str(type_name or "string").lower())
    if constructor:
        return (f'<{node}><xsl:value-of xmlns:xs="{_XSD_NAMESPACE}" '
                f'select="xs:{constructor}({select})"/></{node}>')
    return f'<{node}><xsl:value-of select="{select}"/></{node}>'


def _input_xml(node: DemoInput) -> str:
    """One input cell: a ``value-of`` leaf or a composite with nested children."""
    name = _input_node_name(node.name)
    if node.value is not None:
        return _input_child_xml(name, node.value, node.type_name)
    children = "".join(_input_xml(child) for child in node.children)
    return f"<{name}>{children}</{name}>"


def _xslt_with_inputs(xslt: str, inputs: tuple[DemoInput, ...]) -> str:
    """Replace the template's (empty) root element content with input cells."""
    match = re.search(r"(<xsl:template\b[^>]*>)(.*?)(</xsl:template>)", xslt, re.DOTALL)
    if not match:
        return xslt
    inner = match.group(2).strip()
    root = re.match(r"<([A-Za-z_][\w.-]*(?::[A-Za-z_][\w.-]*)?)\b[^>]*?(/?)>", inner)
    if not root:
        return xslt
    matched = root.group(0)
    opening = matched[:-2].rstrip() + ">" if matched.endswith("/>") else matched
    children = "".join(_input_xml(node) for node in inputs)
    return (xslt[:match.start(2)] + opening + children
            + f"</{root.group(1)}>" + xslt[match.end(2):])


def _set_input_binding(text: str, activity: DemoActivity) -> str:
    """Write *activity*'s inputs into its ``tibex:inputBinding`` XSLT."""
    tag = re.search(
        rf'<tibex:activityExtension\b[^>]*\bname="{re.escape(activity.name)}"[^>]*>',
        text)
    if not tag:
        return text  # event-source activities have no input binding
    end = text.find("</tibex:activityExtension>", tag.end())
    if end < 0:
        return text
    segment = text[tag.start():end]
    expr = re.search(r'expression="([^"]*)"', segment)
    if not expr:
        return text
    xslt = _xslt_with_inputs(html.unescape(expr.group(1)), activity.inputs)
    segment = (segment[:expr.start(1)] + _escape_xml_attr(xslt)
               + segment[expr.end(1):])
    return text[:tag.start()] + segment + text[end:]


def _set_value_attribute(text: str, type_id: str, attribute: str, value: str) -> str:
    """Set one EMF attribute on the activity's ``<value>`` config element."""
    marker = re.search(rf'activityTypeID="{re.escape(type_id)}"', text)
    if not marker:
        raise ValueError(f"activity type {type_id} not found in the generated process")
    tag_match = re.search(r"<value\b[^>]*>", text[marker.end():])
    if not tag_match:
        raise ValueError(f"no configuration value element for activity type {type_id}")
    start = marker.end() + tag_match.start()
    stop = marker.end() + tag_match.end()
    tag = tag_match.group(0)
    escaped = _escape_xml_attr(value)
    existing = re.search(rf'\b{re.escape(attribute)}="[^"]*"', tag)
    if existing:
        new_tag = tag[:existing.start()] + f'{attribute}="{escaped}"' + tag[existing.end():]
    elif tag.endswith("/>"):
        new_tag = tag[:-2].rstrip() + f' {attribute}="{escaped}"/>'
    else:
        new_tag = tag[:-1].rstrip() + f' {attribute}="{escaped}">'
    return text[:start] + new_tag + text[stop:]


def _set_single_appnode(text: str) -> str:
    """Set the process activation to Single AppNode (``scalable="false"``)."""
    match = re.search(r"<tibex:ProcessInfo\b[^>]*>", text)
    if not match:
        return text
    tag = match.group(0)
    if 'scalable="' in tag:
        new_tag = re.sub(r'scalable="[^"]*"', 'scalable="false"', tag, count=1)
    elif tag.endswith("/>"):
        new_tag = tag[:-2].rstrip() + ' scalable="false"/>'
    else:
        new_tag = tag
    return text[:match.start()] + new_tag + text[match.end():]


def _conversation_correlation(process_ns: str) -> str:
    """The Conversation correlation BW expects on a Signal-In activity."""
    xslt = ('<?xml version="1.0" encoding="UTF-8"?> '
            '<xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform" '
            f'xmlns:Q1="{process_ns}" version="2.0"> '
            '<xsl:template name="CorrelationKey" match="/">'
            '<Q1:Key><xsl:value-of select="&quot;true&quot;"/></Q1:Key>'
            '</xsl:template> </xsl:stylesheet>')
    encoded = _escape_xml_attr(xslt)
    language = "urn:oasis:names:tc:wsbpel:2.0:sublang:xslt1.0"
    return ('<bpws:correlations><bpws:correlation initiate="no" set="Conversation">'
            f'<tibex:Initiate><tibex:query expression="{encoded}" '
            f'expressionLanguage="{language}"/>'
            f'<tibex:queryDesign expression="{encoded}" '
            f'expressionLanguage="{language}"/>'
            '</tibex:Initiate></bpws:correlation></bpws:correlations>')


def _process_target_namespace(text: str) -> str:
    match = re.search(r'<bpws:process\b[^>]*\btargetNamespace="([^"]*)"', text)
    return match.group(1) if match else ""


def _add_conversation(text: str, type_id: str) -> str:
    marker = text.find(f'activityTypeID="{type_id}"')
    if marker < 0:
        raise ValueError(f"activity type {type_id} not found in the generated process")
    source = text.rfind("<tibex:eventSource>", 0, marker)
    block_start = text.rfind("<tibex:receiveEvent", 0, marker)
    if source < 0 or block_start < 0:
        return text
    if 'set="Conversation"' in text[block_start:source]:
        return text
    correlation = _conversation_correlation(_process_target_namespace(text))
    return text[:source] + correlation + text[source:]


def _signal_output_namespace(text: str, activity_name: str) -> str:
    """Namespace of ``<Activity>Output`` from its process variable element."""
    variable = re.search(
        rf'<bpws:variable\b[^>]*\belement="([A-Za-z_][\w.-]*):'
        rf'{re.escape(activity_name)}Output"', text)
    if not variable:
        return ""
    root = re.search(r"<bpws:process\b[^>]*>", text)
    if not root:
        return ""
    declaration = re.search(
        rf'\bxmlns:{re.escape(variable.group(1))}="([^"]*)"', root.group(0))
    return declaration.group(1) if declaration else ""


def _add_conversation_set(text: str) -> str:
    """Declare the Conversation set on the process, after its variables.

    Without a ``correlationSets`` declaration the BPEL compiler gives the
    Signal-In's correlation spec a null scope id and the engine faults
    evaluating the task (``Parameter 'uri' cannot be null``); bwdesign's
    headless creation does not write the set (Studio does).
    """
    namespace = _process_target_namespace(text)
    if not namespace or re.search(r"<(?:\w+:)?correlationSets\b", text):
        return text
    anchor = "</bpws:variables>"
    index = text.find(anchor)
    if index < 0:
        return text
    escaped = _escape_xml_attr(namespace)
    correlation_set = (f'<bpws:correlationSets xmlns:pfx="{escaped}">'
                       '<bpws:correlationSet name="Conversation" properties="pfx:Key"/>'
                       '</bpws:correlationSets>')
    at = index + len(anchor)
    return text[:at] + correlation_set + text[at:]


def _conversation_definitions(namespace: str,
                              aliases: list[tuple[str, str, str]]) -> str:
    """WSDL definitions registering the Key property and its per-activity aliases."""
    declarations = "".join(
        f' xmlns:{prefix}="{_escape_xml_attr(output_ns)}"'
        for prefix, output_ns, _local in aliases)
    alias_xml = "".join(
        f'<vprop:propertyAlias propertyName="pfx:Key" element="{prefix}:{local}">'
        '<vprop:query queryLanguage="urn:oasis:names:tc:wsbpel:2.0:sublang:xpath2.0">'
        '"true"</vprop:query></vprop:propertyAlias>'
        for prefix, _output_ns, local in aliases)
    escaped = _escape_xml_attr(namespace)
    return ('<wsdl:definitions xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/" '
            'xmlns:vprop="http://docs.oasis-open.org/wsbpel/2.0/varprop" '
            'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
            f'xmlns:pfx="{escaped}"{declarations} targetNamespace="{escaped}">'
            '<vprop:property name="Key" type="xsd:string"/>'
            f'{alias_xml}</wsdl:definitions>')


def _add_conversation_property(text: str,
                               signalins: list[DemoActivity]) -> str:
    """Register the Key property (and one alias per Signal-In output) in Types.

    The compiler looks the property up in the BPEL property registry, which
    is built from the WSDL definitions under ``tibex:Types``; the alias
    (constant ``"true"``, as in the Initiate query) is how an emitted event
    is matched to the waiting Signal-In instance.
    """
    namespace = _process_target_namespace(text)
    if not namespace or "<wsdl:definitions" in text:
        return text
    anchor = "</tibex:Types>"
    index = text.find(anchor)
    if index < 0:
        return text
    aliases = []
    for activity in signalins:
        output_ns = _signal_output_namespace(text, activity.name)
        if output_ns:
            prefix = re.sub(r"[^A-Za-z0-9_.-]", "", activity.name.lower()) + "out"
            aliases.append((prefix, output_ns, f"{activity.name}Output"))
    definitions = _conversation_definitions(namespace, aliases)
    return text[:index] + definitions + text[index:]


def _ensure_fault_element(text: str, activity: DemoActivity) -> str:
    """Define an empty ``<Activity>Fault`` inline when the process references it.

    bwdesign emits an activityerror schema referencing the activity's fault
    element; palettes declared without fault fields define no such element
    in their XSD, and the runtime cannot resolve the reference.  Adding an
    empty inline definition in the copied Types schema resolves it.
    """
    fault = f"{activity.name}Fault"
    if re.search(rf'<(?:\w+:)?element\s+name="{re.escape(fault)}"', text):
        return text
    ref = re.search(rf'<element\b[^>]*\bref="(\w+):{re.escape(fault)}"', text)
    if not ref:
        return text
    schema_start = text.rfind("<schema", 0, ref.start())
    if schema_start < 0:
        return text
    schema_tag = text[schema_start:text.find(">", schema_start)]
    namespace = re.search(rf'xmlns:{re.escape(ref.group(1))}="([^"]+)"', schema_tag)
    if not namespace:
        return text
    target = re.search(rf'targetNamespace="{re.escape(namespace.group(1))}"', text)
    if not target:
        return text
    close = re.search(r"</(?:\w+:)?schema>", text[target.start():])
    if not close:
        return text
    insert_at = target.start() + close.start()
    opening = text.rfind("<", 0, target.start())
    prefix_match = re.match(r"<(\w+):schema\b", text[opening:target.start()])
    prefix = prefix_match.group(1) + ":" if prefix_match else ""
    element = (f'<{prefix}element name="{fault}">'
               f'<{prefix}complexType><{prefix}sequence/>'
               f'</{prefix}complexType></{prefix}element>')
    return text[:insert_at] + element + text[insert_at:]


def configure_process_text(text: str, app: DemoApp) -> str:
    """Configure the generated process in *text* (a ``.bwp`` document).

    Sets each demo activity's property attributes on its EMF ``<value>``
    element and its inputs as ``xsl:value-of`` cells (nested for composite
    fields) in the input binding, and — for Signal-In activities — Single
    AppNode activation plus the Conversation correlation with its set, Key
    property definition and
    per-activity property alias (all three are required for the process to
    compile and for an emitted event to reach the waiting Signal-In).
    Values with control characters are rejected, as with console values.
    """
    for activity in app.activities:
        for _name, value in activity.properties:
            _check_console_safe(value)
        for node in activity.inputs:
            for value in node.values():
                _check_console_safe(value)
    for activity in app.activities:
        if activity.inputs:
            text = _set_input_binding(text, activity)
        text = _ensure_fault_element(text, activity)
        for name, value in activity.properties:
            text = _set_value_attribute(text, activity.type_id, _cap_first(name), value)
    signalins = [a for a in app.activities if a.kind == "signalin"]
    if signalins:
        text = _set_single_appnode(text)
        for activity in signalins:
            text = _add_conversation(text, activity.type_id)
        text = _add_conversation_set(text)
        text = _add_conversation_property(text, signalins)
    return text


def configure_demo_process(app: DemoApp, module_dir: str | Path) -> Path | None:
    """Configure *app*'s generated ``.bwp`` under *module_dir*, in place.

    Returns the process file that was configured, or ``None`` when the module
    has no ``.bwp`` yet.  Line endings and encoding of the file are preserved.
    """
    module_dir = Path(module_dir)
    candidates = (sorted(module_dir.rglob(f"{app.process}.bwp"))
                  or sorted(module_dir.rglob("*.bwp")))
    if not candidates:
        return None
    process_file = candidates[0]
    text = process_file.read_bytes().decode("utf-8")
    configured = configure_process_text(text, app)
    if configured != text:
        process_file.write_bytes(configured.encode("utf-8"))
    return process_file


def console_script(commands: Iterable[str]) -> str:
    """Render commands as console stdin, always ending with ``exit``.

    A command containing a control character is rejected rather than split
    into several console commands.
    """
    lines = []
    for command in commands:
        text = str(command).strip()
        if not text:
            continue
        if _CONTROL_CHARS.search(text):
            raise ValueError(
                f"console command contains a control character: {text!r}")
        lines.append(text)
    if not lines or lines[-1] != "exit":
        lines.append("exit")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Running bwdesign
# ---------------------------------------------------------------------------

def launcher_suffixes(platform_name: str | None = None) -> tuple[str, ...]:
    """Launcher suffixes to try, most platform-appropriate first."""
    name = os.name if platform_name is None else platform_name
    return _WINDOWS_SUFFIXES if name == "nt" else _POSIX_SUFFIXES


def find_bwdesign(bw_home: Path) -> Path | None:
    """Locate the ``bwdesign`` launcher under a TIBCO/BW home.

    Accepts both layouts seen in the wild: ``<BW_HOME>/bin/bwdesign`` (the
    product directory) and ``<TIBCO_HOME>/bw/<version>/bin/bwdesign``.  On
    Windows the ``.exe``/``.bat``/``.cmd`` launchers are preferred over an
    extensionless file.
    """
    root = Path(bw_home).expanduser()
    directories: list[Path] = [root / "bin"]
    with contextlib.suppress(SystemExit):
        directories.append(bw_dir(root) / "bin")
    directories += sorted(p for p in root.glob("bw/*/bin") if p.is_dir())
    seen = set()
    for directory in directories:
        if directory in seen:
            continue
        seen.add(directory)
        for suffix in launcher_suffixes():
            candidate = directory / f"bwdesign{suffix}"
            if candidate.is_file():
                return candidate
    return None


def palette_link_for(bw_home: Path, palette_name: str) -> Path | None:
    """The ``ext/palettes/*.link`` entry for *palette_name*, when present."""
    try:
        bw = bw_dir(Path(bw_home).expanduser())
    except SystemExit:
        return None
    links = bw / "ext" / "palettes"
    if not links.is_dir():
        return None
    needle = str(palette_name).lower()
    for link in sorted(links.glob("*.link")):
        try:
            text = link.read_text(errors="ignore")
        except OSError:
            continue
        if needle in link.name.lower() or needle in text.lower():
            return link
    return None


def strip_ansi(text: str) -> str:
    return _ANSI.sub("", text or "")


def error_lines(output: str) -> tuple[str, ...]:
    """Lines the BW console/log marked as errors.

    Recognises ``[ERROR]`` (also ``[SEVERE]``/``[FATAL]``), log4j-style
    ``ERROR``/``SEVERE``/``FATAL`` prefixes and Eclipse ``!ENTRY`` records
    with severity 4.
    """
    return tuple(
        line.strip()
        for line in strip_ansi(output).splitlines()
        if _ERROR_MARKERS.search(line)
    )


def run_console(bwdesign: Path, commands: Sequence[str], workspace: Path, *,
                timeout: float = 900) -> BwDesignResult:
    """Run *commands* through ``bwdesign`` in *workspace*.

    The launcher resolves its ``bwdesign.tra`` relative to the current
    directory, so the child runs from the launcher's own ``bin`` directory.
    The command script and console log are kept in the workspace for debugging.
    """
    bwdesign = Path(bwdesign)
    # The launcher runs from its own bin directory, so a relative -data
    # would resolve there and collide across runs; always pass absolute.
    workspace = Path(os.path.abspath(str(workspace)))
    workspace.mkdir(parents=True, exist_ok=True)
    script = console_script(commands)
    (workspace / "bwdesign-commands.txt").write_text(script, encoding="utf-8")

    argv = [str(bwdesign), WORKSPACE_OPTION, str(workspace), "-silent"]
    proc = subprocess.Popen(
        argv,
        cwd=str(bwdesign.parent),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    timed_out = False
    try:
        output, _ = proc.communicate(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        terminate_process_group(proc)
        try:
            output, _ = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            output, _ = proc.communicate()
    except BaseException:
        terminate_process_group(proc)
        raise

    output = output or ""
    (workspace / "bwdesign-console.log").write_text(output, encoding="utf-8")
    return BwDesignResult(
        returncode=proc.returncode,
        output=output,
        errors=error_lines(output),
        timed_out=timed_out,
        workspace=workspace,
    )


def _copy_project(source: Path, destination: Path, *,
                  replace: bool = False) -> Path:
    target = destination / source.name
    if target.exists():
        if not replace:
            raise FileExistsError(
                f"refusing to replace existing project {target} "
                "(replace=True to overwrite)")
        shutil.rmtree(target)
    shutil.copytree(source, target)
    return target


def _combine_results(first: BwDesignResult,
                     second: BwDesignResult) -> BwDesignResult:
    return BwDesignResult(
        returncode=second.returncode,
        output=(first.output or "") + (second.output or ""),
        errors=first.errors + second.errors,
        timed_out=first.timed_out or second.timed_out,
        workspace=second.workspace or first.workspace,
    )


def _clear_stale_projects(workspace: Path, app: DemoApp) -> None:
    """Remove a previous run's same-named projects from the throw-away workspace.

    The Eclipse ``.metadata`` is cleared too: it remembers the projects, and a
    re-run would otherwise fail with "Project with same name already exists".
    """
    metadata = workspace / ".metadata"
    if metadata.is_dir():
        shutil.rmtree(metadata)
    for stale in (workspace / app.name, workspace / app.application):
        if stale.is_dir():
            shutil.rmtree(stale)
        elif stale.exists():
            stale.unlink()


def _followup_commands(app: DemoApp, *, validate: bool,
                       export_to: Path | None) -> list[str]:
    """Console commands for the second session (validate and/or export)."""
    followups = []
    if validate:
        followups.append(f"system:validate {app.name}")
    if export_to is not None:
        followups.append(
            f"system:export -e {app.application} {console_value(export_to)}")
    return followups


def _run_followups(app: DemoApp, workspace: Path, bwdesign: Path,
                   followups: list[str], *, timeout: float) -> BwDesignResult:
    """Configure the generated process, then run the follow-up commands.

    A validation session can deadlock in Eclipse's job manager
    ("Compacting resource model"); one retry clears it, and a clean retry
    replaces the hung attempt (which produced no output).
    """
    configure_demo_process(app, workspace / app.name)
    result = run_console(bwdesign, followups, workspace, timeout=timeout)
    if not result.timed_out:
        return result
    retry = run_console(bwdesign, followups, workspace, timeout=timeout)
    if not retry.timed_out and not retry.errors and retry.returncode == 0:
        return retry
    return _combine_results(result, retry)


def _copy_outputs(app: DemoApp, workspace: Path, destination: Path | None,
                  export_to: Path | None, *,
                  replace: bool) -> tuple[Path | None, Path | None, Path | None]:
    """Copy the created projects to *destination*; return module, application, EAR."""
    module_path = workspace / app.name
    application_path = workspace / app.application
    module = module_path if module_path.is_dir() else None
    application = application_path if application_path.is_dir() else None
    if destination is not None:
        destination = Path(destination)
        destination.mkdir(parents=True, exist_ok=True)
        if module is not None:
            module = _copy_project(module, destination, replace=replace)
        if application is not None:
            application = _copy_project(application, destination, replace=replace)
    ear = None
    if export_to is not None and Path(export_to).is_dir():
        ears = sorted(Path(export_to).glob("*.ear"))
        ear = ears[-1] if ears else None
    return module, application, ear


def materialize_demo_app(app: DemoApp, workspace: Path, bwdesign: Path, *,
                         destination: Path | None = None,
                         timeout: float = 900,
                         validate: bool = True,
                         export_to: Path | None = None,
                         replace: bool = False) -> DemoBuild:
    """Create *app* in a bwdesign workspace and copy the projects out.

    ``destination`` receives the module and ``.application`` project folders.
    An existing same-named project is only replaced with ``replace=True``.
    The console keeps running after a failed command, so the result is only
    ``ok`` when it reported no error lines at all.

    Creation and validation run as two console sessions in the same
    workspace: properties and inputs are written into the generated ``.bwp``
    between them, because the headless console cannot configure activities.
    """
    workspace = Path(workspace)
    _clear_stale_projects(workspace, app)
    commands = tuple(console_commands(app))
    console = run_console(bwdesign, commands, workspace, timeout=timeout)
    followups = _followup_commands(app, validate=validate, export_to=export_to)
    if followups:
        result = _run_followups(app, workspace, bwdesign, followups,
                                timeout=timeout)
        console = _combine_results(console, result)
        commands += tuple(followups)
    module, application, ear = _copy_outputs(
        app, workspace, destination, export_to, replace=replace)
    return DemoBuild(
        app=app,
        console=console,
        commands=commands,
        workspace=workspace,
        module=module,
        application=application,
        destination=destination,
        ear=ear,
    )


def tail(text: str, lines: int = 40) -> str:
    """Last *lines* of console output, for error messages."""
    return "\n".join((text or "").splitlines()[-lines:])
