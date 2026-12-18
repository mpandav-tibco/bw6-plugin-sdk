"""Console script and ``.bwp`` process text configuration for the demo app."""

from __future__ import annotations

import html
import re
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from .model import TIMER_ACTIVITY_TYPE_ID, DemoActivity, DemoApp, DemoInput, micro_version
from .resources import _add_resource_variables, _write_demo_resources
from .schema import _merge_inputs, _schema_index, _schema_input_nodes
from .xmlutil import _escape_xml_attr

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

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

_INPUT_NODE = re.compile(r"[A-Za-z_][\w.-]*")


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

    Shared-resource picker properties get a process property variable backed
    by a sample resource, and required input elements declared in the
    process's own XSD are filled in when the descriptor does not describe
    them (dynamic schemas).  Values with control characters are rejected, as
    with console values.
    """
    for activity in app.activities:
        for _name, value in activity.properties:
            _check_console_safe(value)
        for node in activity.inputs:
            for value in node.values():
                _check_console_safe(value)
    text = _add_resource_variables(text, app)
    schema = _schema_index(text)
    for activity in app.activities:
        inputs = _merge_inputs(
            activity.inputs, _schema_input_nodes(schema, activity.name))
        for node in inputs:
            for value in node.values():
                _check_console_safe(value)
        configured = (replace(activity, inputs=inputs)
                      if inputs != activity.inputs else activity)
        if configured.inputs:
            text = _set_input_binding(text, configured)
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
    _write_demo_resources(app, module_dir)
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
