"""Typed activity logic: generated POJOs and base class plus a user-owned stub.

The author-facing contract for a ``sync`` activity ``Foo`` is:

* ``FooInput`` / ``FooOutput`` - plain Java classes generated from the
  descriptor's ``input`` / ``output`` fields (nested classes for ``object`` and
  ``array`` fields).  They read/write the BW XML, so logic never touches XML.
* ``FooActivityBase<N>`` - abstract class that owns all BW plumbing and calls
  ``protected abstract FooOutput execute(FooInput input) throws Exception``.
* ``FooSynchronousActivity<N>`` - the **user-owned** class that implements
  ``execute``.  PaletteKit creates it once under ``logic/`` next to
  ``palette.yaml`` and never overwrites it.

Everything except the user-owned class is regenerated on every build.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from dataclasses import field as dc_field

from .descriptor import Field
from .logic_codegen_common import (
    _BANNER,
    _fault_exception,
    _fault_to_activity,
    _header,
    _hint_block,
    _property_doc,
    _stub_class_head,
    _stub_header,
    _xml_text,
)

# Descriptor type -> boxed Java type.  Everything is boxed so "absent" is null.
JAVA_TYPE = {
    "string": "String", "password": "String", "file": "String",
    "int": "Integer", "integer": "Integer", "long": "Long", "short": "Short",
    "boolean": "Boolean", "bool": "Boolean",
    "decimal": "BigDecimal", "double": "Double", "float": "Float",
    # lexical XML values; keep as text rather than guessing a date library
    "date": "String", "datetime": "String", "time": "String", "anyuri": "String",
}

# Simple names a nested class must not take: they would shadow types the
# generated code uses unqualified.
_SHADOWED = {
    "String", "Integer", "Long", "Short", "Double", "Float", "Boolean", "BigDecimal",
    "List", "ArrayList", "Object", "Model", "FragmentBuilder", "Exception",
    "IllegalStateException", "Override", "N",
}


def cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def member_name(name: str) -> str:
    """Name of the private member that stores field ``name``.

    Always prefixed: a bare member called ``Wild`` or ``Integer`` would obscure
    the type of the same name in ``Wild.read(...)`` / ``Integer.valueOf(...)``,
    and one called ``default`` is not even legal. Members are private, so the
    prefix is invisible to the author (who uses the getters/setters).
    """
    return f"f_{name}"


def getter_name(name: str) -> str:
    base = f"get{cap(name)}"
    # Object.getClass() is final; a field called "class" must not clash.
    return base + "_" if base == "getClass" else base


def setter_name(name: str) -> str:
    return f"set{cap(name)}"


@dataclass
class _Node:
    """A field plus its resolved Java shape."""

    field: Field
    kind: str                  # scalar | object | list-scalar | list-object
    java_type: str             # element/boxed type, or nested class name
    nested: _Class | None = None
    item_name: str = ""


@dataclass
class _Class:
    name: str
    nodes: list[_Node] = dc_field(default_factory=list)


def _build_class(name: str, fields: list[Field], taken_outer: set[str]) -> _Class:
    cls = _Class(name)
    used: set[str] = set()

    def unique(base: str) -> str:
        candidate = cap(re.sub(r"\W", "", base)) or "Type"
        if candidate in _SHADOWED or candidate == name or candidate in taken_outer:
            candidate += "Type"
        out, n = candidate, 2
        while out in used:
            out = f"{candidate}{n}"
            n += 1
        used.add(out)
        return out

    seen: dict[str, str] = {}
    for f in fields:
        getter = getter_name(f.name)
        if getter in seen:
            raise ValueError(
                f"{name}: fields '{seen[getter]}' and '{f.name}' both map to the Java accessor "
                f"{getter}(); rename one so they differ by more than the first letter's case")
        seen[getter] = f.name
        if f.type == "object":
            cn = unique(f.name)
            cls.nodes.append(_Node(f, "object", cn, _build_class(cn, f.fields, taken_outer | {name})))
        elif f.type == "array":
            item_name = f.item_name or "item"
            if f.fields:
                cn = unique(item_name)
                cls.nodes.append(_Node(f, "list-object", cn,
                                       _build_class(cn, f.fields, taken_outer | {name}),
                                       item_name))
            else:
                cls.nodes.append(_Node(f, "list-scalar", JAVA_TYPE.get(f.item_type, "String"),
                                       None, item_name))
        else:
            cls.nodes.append(_Node(f, "scalar", JAVA_TYPE.get(f.type, "String")))
    return cls


# ---------------------------------------------------------------------------
# text parsing / formatting snippets
# ---------------------------------------------------------------------------

def _parse_expr(java_type: str, text: str) -> str:
    """Expression turning a non-null XML text into ``java_type``."""
    return {
        "String": text,
        "Integer": f"Integer.valueOf({text}.trim())",
        "Long": f"Long.valueOf({text}.trim())",
        "Short": f"Short.valueOf({text}.trim())",
        "Double": f"Double.valueOf({text}.trim())",
        "Float": f"Float.valueOf({text}.trim())",
        "BigDecimal": f"new BigDecimal({text}.trim())",
        "Boolean": f'("true".equalsIgnoreCase({text}.trim()) || "1".equals({text}.trim()))',
    }[java_type]


def _format_expr(java_type: str, value: str) -> str:
    if java_type == "String":
        return value
    if java_type == "BigDecimal":
        return f"{value}.toPlainString()"
    return f"String.valueOf({value})"


def _blank_is_null(java_type: str) -> bool:
    """Non-string values are null when the element is empty."""
    return java_type != "String"


# ---------------------------------------------------------------------------
# POJO rendering
# ---------------------------------------------------------------------------

def _indent(lines: list[str], level: int) -> list[str]:
    pad = "    " * level
    return [(pad + line) if line else line for line in lines]


def _render_class(cls: _Class, *, read: bool, write: bool, outer: bool, x: str) -> list[str]:
    """Render ``cls`` (and nested classes) as a list of source lines."""
    out: list[str] = []
    if outer:
        out.append(f"public final class {cls.name} {{")
    else:
        out.append(f"public static final class {cls.name} {{")
    body: list[str] = []

    # fields + accessors
    for node in cls.nodes:
        f = node.field
        v = member_name(f.name)
        if node.kind == "scalar" or node.kind == "object":
            body += [f"private {node.java_type} {v};"]
        else:
            body += [f"private final List<{node.java_type}> {v} = new ArrayList<{node.java_type}>();"]
    if cls.nodes:
        body.append("")
    for node in cls.nodes:
        f = node.field
        v = member_name(f.name)
        if node.kind in ("scalar", "object"):
            body += [
                f"public {node.java_type} {getter_name(f.name)}() {{ return {v}; }}",
                f"public void {setter_name(f.name)}(final {node.java_type} value) {{ this.{v} = value; }}",
            ]
        else:
            body += [f"public List<{node.java_type}> {getter_name(f.name)}() {{ return {v}; }}"]
        body.append("")

    if read:
        body += [f"static <N> {cls.name} read(final Model<N> model, final N element) {{",
                 f"    final {cls.name} result = new {cls.name}();",
                 "    if (element == null) {", "        return result;", "    }"]
        for node in cls.nodes:
            body += _indent(_read_node(node, x), 1)
        body += ["    return result;", "}", ""]
    if write:
        body += ["void writeFields(final FragmentBuilder<?> b) {"]
        for node in cls.nodes:
            body += _indent(_write_node(node, x), 1)
        body += ["}", ""]

    for node in cls.nodes:
        if node.nested is not None:
            body += _render_class(node.nested, read=read, write=write, outer=False, x=x)
            body.append("")
    while body and body[-1] == "":
        body.pop()
    out += _indent(body, 1)
    out.append("}")
    return out


def _read_node(node: _Node, x: str) -> list[str]:
    f = node.field
    v = member_name(f.name)
    name = f'"{f.name}"'
    if node.kind == "scalar":
        parse = _parse_expr(node.java_type, "t")
        cond = "t == null || t.isEmpty()" if _blank_is_null(node.java_type) else "t == null"
        return ["{", f"    final String t = {x}.text(model, element, {name});",
                f"    result.{v} = {cond} ? null : {parse};", "}"]
    if node.kind == "object":
        return ["{", f"    final N c = model.getFirstChildElementByName(element, null, {name});",
                f"    result.{v} = c == null ? null : {node.java_type}.read(model, c);", "}"]
    item = f'"{node.item_name}"'
    if node.kind == "list-object":
        return ["{", f"    final N c = model.getFirstChildElementByName(element, null, {name});",
                "    if (c != null) {",
                f"        for (N i = model.getFirstChildElementByName(c, null, {item}); i != null;"
                f" i = model.getNextSiblingElementByName(i, null, {item})) {{",
                f"            result.{v}.add({node.java_type}.read(model, i));",
                "        }", "    }", "}"]
    parse = _parse_expr(node.java_type, "t")
    cond = "t == null || t.isEmpty()" if _blank_is_null(node.java_type) else "t == null"
    return ["{", f"    final N c = model.getFirstChildElementByName(element, null, {name});",
            "    if (c != null) {",
            f"        for (N i = model.getFirstChildElementByName(c, null, {item}); i != null;"
            f" i = model.getNextSiblingElementByName(i, null, {item})) {{",
            "            final String t = model.getStringValue(i);",
            f"            if (!({cond})) {{ result.{v}.add({parse}); }}",
            "        }", "    }", "}"]


def _write_node(node: _Node, x: str) -> list[str]:
    f = node.field
    v = member_name(f.name)
    name = f'"{f.name}"'
    required = not f.optional
    missing = (f'throw new IllegalStateException("Required output field \'{f.name}\' is not set");')
    if node.kind == "scalar":
        value = _format_expr(node.java_type, v)
        lines = [f"if ({v} != null) {{", f"    {x}.element(b, {name}, {value});", "}"]
        if required:
            lines += ["else {", f"    {missing}", "}"]
        return lines
    if node.kind == "object":
        lines = [f"if ({v} != null) {{", f'    b.startElement("", {name}, "");',
                 f"    {v}.writeFields(b);", "    b.endElement();", "}"]
        if required:
            lines += ["else {", f"    {missing}", "}"]
        return lines
    item = f'"{node.item_name}"'
    empty = (f'throw new IllegalStateException("Required output list \'{f.name}\' has no items");'
             if required else "")
    if node.kind == "list-object":
        loop = [f"    for ({node.java_type} i : {v}) {{", f'        b.startElement("", {item}, "");',
                "        i.writeFields(b);", "        b.endElement();", "    }"]
    else:
        loop = [f"    for ({node.java_type} i : {v}) {{",
                f"        {x}.element(b, {item}, {_format_expr(node.java_type, 'i')});", "    }"]
    lines = [f"if (!{v}.isEmpty()) {{", f'    b.startElement("", {name}, "");', *loop,
             "    b.endElement();", "}"]
    if required:
        lines += ["else {", f"    {empty}", "}"]
    return lines


def _accessor_hints(cls: _Class, *, setters: bool) -> list[str]:
    """One comment line per top-level field: the accessor to call and its type."""
    lines = []
    for node in cls.nodes:
        f = node.field
        need = "optional" if f.optional else "required"
        if node.kind == "scalar":
            call = (f"{setter_name(f.name)}(<{node.java_type}>)" if setters
                    else f"{getter_name(f.name)}() -> {node.java_type}")
        elif node.kind == "object":
            call = (f"{setter_name(f.name)}(new {cls.name}.{node.java_type}())" if setters
                    else f"{getter_name(f.name)}() -> {cls.name}.{node.java_type}")
        else:
            elem = node.java_type if node.kind == "list-scalar" else f"{cls.name}.{node.java_type}"
            call = (f"{getter_name(f.name)}().add(<{elem}>)" if setters
                    else f"{getter_name(f.name)}() -> List<{elem}>")
        lines.append(f"{call}  ({need})")
    return lines


@dataclass(frozen=True)
class LogicSources:
    """Rendered Java text for one sync activity (all generated except ``stub``)."""

    package: str
    generated: dict[str, str]   # filename -> text, always overwritten
    stub_name: str              # user-owned class file name
    stub: str                   # initial text of the user-owned class


def _pojo(package: str, cls: _Class, xml_class: str, *, read: bool, write: bool) -> str:
    """Render a public bean class with its imports and banner."""
    imports = ["java.util.ArrayList", "java.util.List", "java.math.BigDecimal"]
    if read:
        imports.append("org.genxdm.Model")
    if write:
        imports.append("org.genxdm.io.FragmentBuilder")
    body = _render_class(cls, read=read, write=write, outer=True, x=xml_class)
    return "\n".join(_header(package, imports) + _BANNER + body) + "\n"


def _sync_process_context_block() -> list[str]:
    """Fields and accessor holding the current job's ``ProcessContext``."""
    return [
        "    /** Process context of the job executing on this thread; set by the generated execute. */",
        "    private final ThreadLocal<ProcessContext<N>> currentProcessContext =",
        "            new ThreadLocal<ProcessContext<N>>();",
        "",
        "    /**",
        "     * The {@code ProcessContext} of the job currently executing on this thread;",
        "     * or {@code null} outside an execution (for example in engine-free unit tests,",
        "     * which call the typed {@code execute(...)} directly).",
        "     *",
        "     * <p>One activity instance serves concurrent jobs, so the context is held in a",
        "     * {@code ThreadLocal}: the generated {@code execute(N, ProcessContext)} sets it",
        "     * before calling the typed {@code execute(...)} and clears it in a {@code finally}",
        "     * block. Call it inside the typed method, on that thread; do not carry the",
        "     * returned context to other threads or retain it after the call returns.",
        "     *",
        "     * <p>Useful accessors include {@code getJobId()}, {@code getProcessInstanceId()},",
        "     * {@code getProcessId()}, {@code getActivityExecutionId()}, {@code getProcessName()},",
        "     * {@code getApplicationName()}, {@code getApplicationVersion()}, {@code getGroupType()},",
        "     * the group/loop/process/job resource accessors ({@code getProcessResource(String)},",
        "     * {@code getJobResource(String)}, {@code getProcessSerializableResource(String)}, ...),",
        "     * {@code getEventContext(String)}, {@code getXMLProcessingContext()},",
        "     * {@code getXMLTypedContext()} and {@code getTrackingInfo()}.",
        "     */",
        "    protected final ProcessContext<N> processContext() {",
        "        return currentProcessContext.get();",
        "    }",
        "",
    ]


def _sync_execute_method(activity: str, in_name: str, out_name: str, out_ns_guard: str,
                         fault_cls: _Class | None, fault_exc: str) -> list[str]:
    """Lifecycle no-ops plus the generated ``execute(N, ProcessContext)`` bridge."""
    return [
        "    @Override",
        "    public void init() throws ActivityLifecycleFault {",
        "        super.init();",
        "    }",
        "",
        "    @Override",
        "    public void destroy() {",
        "        super.destroy();",
        "    }",
        "",
        "    @Override",
        "    public N execute(final N input, final ProcessContext<N> processContext) throws ActivityFault {",
        "        currentProcessContext.set(processContext);",
        "        try {",
        "            final ProcessingContext<N> pc = processContext.getXMLProcessingContext();",
        "            final Model<N> model = pc.getModel();",
        f"            final {in_name} in = {in_name}.read(model, input);",
        f"            final {out_name} out = execute(in);",
        "            if (out == null) {",
        '                throw new ActivityFault(activityContext, "Activity logic returned no output");',
        "            }",
        "            final FragmentBuilder<N> b = pc.newFragmentBuilder();",
        f"            {out_ns_guard}",
        '            b.startDocument(null, "xml");',
        f'            b.startElement(ns, "{activity}Output", "ns0");',
        "            out.writeFields(b);",
        "            b.endElement();",
        "            b.endDocument();",
        "            return model.getFirstChildElement(b.getNode());",
        *([
            f"        }} catch ({fault_exc} e) {{",
            "            throw toActivityFault(e, processContext);",
        ] if fault_cls else []),
        "        } catch (ActivityFault e) {",
        "            throw e;",
        "        } catch (Exception e) {",
        "            throw new ActivityFault(activityContext,",
        "                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);",
        "        } finally {",
        "            currentProcessContext.remove();",
        "        }",
        "    }",
        "",
    ]


def _sync_base(*, package: str, activity: str, constants: str, in_name: str, out_name: str,
               base_name: str, out_ns_guard: str, fault_cls: _Class | None,
               fault_name: str, fault_exc: str) -> list[str]:
    """Render the generated ``<Activity>ActivityBase`` sync class."""
    base_imports = [
        "org.genxdm.Model", "org.genxdm.ProcessingContext", "org.genxdm.io.FragmentBuilder",
        "com.tibco.bw.runtime.ActivityFault", "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ProcessContext", "com.tibco.bw.runtime.SyncActivity",
        *(["javax.xml.namespace.QName"] if fault_cls else []),
    ]
    return _header(package, base_imports) + _BANNER + [
        "/**",
        f" * BW plumbing for the {activity} activity: decodes the input into {in_name},",
        f" * calls {{@link #execute({in_name})}} and encodes the returned {out_name}.",
        " */",
        f"public abstract class {base_name}<N> extends SyncActivity<N> implements {constants} {{",
        "",
        *_sync_process_context_block(),
        *_sync_execute_method(activity, in_name, out_name, out_ns_guard, fault_cls, fault_exc),
        *([""] + _fault_to_activity(activity, fault_name, fault_exc, indent="    ")
          if fault_cls else []),
        "",
        "    /** Implement the activity: map the typed input to the typed output. */",
        f"    protected abstract {out_name} execute({in_name} input) throws Exception;",
        "}",
        "",
    ]


def _default_sync_stub_body(out_name: str, in_hints: str, out_hints: str,
                            fault_name: str, fault_exc: str, has_fault: bool) -> str:
    """Default ``execute`` body of a sync stub, with hints for the fields."""
    return (
        f"        final {out_name} output = new {out_name}();\n"
        "        // TODO: implement the activity logic.\n"
        "        //\n"
        "        // Input (read these):\n"
        f"{in_hints}\n"
        "        //\n"
        "        // Output (fill these; required fields must be set or the activity faults):\n"
        f"{out_hints}\n"
        "        //\n"
        "        // Throw any exception to raise an activity fault.\n"
        + (f"        // To give the process fault data, build a {fault_name} and throw a\n"
           f"        // {fault_exc}(code, message, fault).\n" if has_fault else "")
        + "        return output;"
    )


def _sync_stub(*, package: str, activity: str, model_type: str, runtime_class: str,
               base_name: str, in_name: str, out_name: str, getters: str, body: str,
               shared_resource: tuple[str, str, str] | None) -> str:
    """Render the user-owned sync activity stub class."""
    doc_lines = [
        f" * Input and output types ({in_name}, {out_name}) and all BW plumbing live in",
        f" * the generated {base_name}.",
        " * Inside execute(...), the current job's ProcessContext is available via processContext().",
    ]
    return "\n".join(
        [*_stub_header(package, model_type, shared_resource),
         *_stub_class_head(
             activity=activity, kind="activity", doc_lines=doc_lines,
             runtime_class=runtime_class, base_name=base_name, model_type=model_type,
             getters=getters, shared_resource=shared_resource),
         "    @Override",
         f"    protected {out_name} execute(final {in_name} input) throws Exception {{",
         body,
         "    }",
         "}",
         ""])


def render_sync_logic(*, package: str, activity: str, constants: str, model_type: str,
                      runtime_class: str, input_fields: list[Field],
                      output_fields: list[Field], property_getters: list[str],
                      stub_body: str | None = None,
                      shared_resource: tuple[str, str, str] | None = None,
                      fault_fields: list[Field] | None = None) -> LogicSources:
    """Render the typed logic files for a default ``sync`` activity.

    ``shared_resource`` is ``(runtime class, model attribute, field name)`` for an
    activity bound to a shared resource; the stub then declares the field BW injects.
    ``fault_fields`` are the descriptor's ``fault:`` fields; when present the activity gets a
    typed ``<Activity>Fault`` bean and ``<Activity>FaultException`` that logic can throw to raise
    a fault whose data the process can read.
    """
    in_name, out_name = f"{activity}Input", f"{activity}Output"
    base_name = f"{activity}ActivityBase"
    xml_class = f"{activity}Xml"   # per activity: several activities may share one package
    # Top-level names that a nested class must not shadow.
    fault_name, fault_exc = f"{activity}Fault", f"{activity}FaultException"
    reserved = {xml_class, in_name, out_name, base_name}
    if fault_fields:
        reserved |= {fault_name, fault_exc}
    in_cls = _build_class(in_name, input_fields, reserved)
    out_cls = _build_class(out_name, output_fields, reserved)
    fault_cls = _build_class(fault_name, fault_fields, reserved) if fault_fields else None

    out_ns_guard = (
        "final String ns = activityContext.getActivityOutputType() == null ? \"\"\n"
        "                    : activityContext.getActivityOutputType().getTargetNamespace();")
    base = _sync_base(
        package=package, activity=activity, constants=constants, in_name=in_name,
        out_name=out_name, base_name=base_name, out_ns_guard=out_ns_guard,
        fault_cls=fault_cls, fault_name=fault_name, fault_exc=fault_exc)

    getters = _property_doc(property_getters)
    in_hints = _hint_block(_accessor_hints(in_cls, setters=False), "input")
    out_hints = _hint_block(_accessor_hints(out_cls, setters=True), "output")
    body = stub_body if stub_body is not None else _default_sync_stub_body(
        out_name, in_hints, out_hints, fault_name, fault_exc, fault_cls is not None)
    stub = _sync_stub(
        package=package, activity=activity, model_type=model_type,
        runtime_class=runtime_class, base_name=base_name, in_name=in_name,
        out_name=out_name, getters=getters, body=body, shared_resource=shared_resource)

    fault_doc = [
        f" * Throw this from {{@code execute}} to raise a {activity} fault whose data ({fault_name})",
        " * the process can read from the fault variable.",
    ]
    return LogicSources(
        package=package,
        generated={
            f"{xml_class}.java": _xml_text(package, xml_class),
            f"{in_name}.java": _pojo(package, in_cls, xml_class, read=True, write=False),
            f"{out_name}.java": _pojo(package, out_cls, xml_class, read=False, write=True),
            f"{base_name}.java": "\n".join(base),
            **({f"{fault_name}.java": _pojo(package, fault_cls, xml_class, read=False, write=True),
                f"{fault_exc}.java": _fault_exception(package, fault_name, fault_exc, fault_doc),
                } if fault_cls else {}),
        },
        stub_name=f"{runtime_class}.java",
        stub=stub,
    )
