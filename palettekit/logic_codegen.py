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


def _header(package: str, extra_imports: list[str]) -> list[str]:
    lines = [f"package {package};", ""]
    lines += [f"import {i};" for i in sorted(set(extra_imports))]
    if extra_imports:
        lines.append("")
    return lines


_BANNER = [
    "/*",
    " * GENERATED by PaletteKit from palette.yaml - DO NOT EDIT.",
    " * This file is rewritten on every generate/build. Put your logic in the",
    " * user-owned activity class under logic/ next to palette.yaml.",
    " */",
]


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

    xml_text = "\n".join(
        _header(package, ["org.genxdm.Model", "org.genxdm.io.FragmentBuilder"]) + _BANNER + [
            f"final class {xml_class} {{",
            f"    private {xml_class}() {{ }}",
            "",
            "    /** Text of the first child element called {@code name}, or null when absent. */",
            "    static <N> String text(final Model<N> model, final N parent, final String name) {",
            "        if (parent == null) {",
            "            return null;",
            "        }",
            "        final N child = model.getFirstChildElementByName(parent, null, name);",
            "        return child == null ? null : model.getStringValue(child);",
            "    }",
            "",
            "    static void element(final FragmentBuilder<?> b, final String name, final String value) {",
            '        b.startElement("", name, "");',
            '        b.text(value == null ? "" : value);',
            "        b.endElement();",
            "    }",
            "}",
            "",
        ])

    def pojo(cls: _Class, *, read: bool, write: bool) -> str:
        imports = ["java.util.ArrayList", "java.util.List", "java.math.BigDecimal"]
        if read:
            imports.append("org.genxdm.Model")
        if write:
            imports.append("org.genxdm.io.FragmentBuilder")
        body = _render_class(cls, read=read, write=write, outer=True, x=xml_class)
        return "\n".join(_header(package, imports) + _BANNER + body) + "\n"

    def fault_exception() -> str:
        lines = _header(package, []) + _BANNER + [
            "/**",
            f" * Throw this from {{@code execute}} to raise a {activity} fault whose data ({fault_name})",
            " * the process can read from the fault variable.",
            " */",
            f"public class {fault_exc} extends Exception {{",
            "    private static final long serialVersionUID = 1L;",
            "",
            "    private final String code;",
            f"    private final transient {fault_name} data;",
            "",
            f"    public {fault_exc}(final String code, final String message, final {fault_name} data) {{",
            "        this(code, message, data, null);",
            "    }",
            "",
            f"    public {fault_exc}(final String code, final String message, final {fault_name} data,",
            "            final Throwable cause) {",
            "        super(message, cause);",
            "        this.code = code;",
            "        this.data = data;",
            "    }",
            "",
            "    /** Short fault code shown by the engine (for example an error identifier). */",
            "    public String getCode() {",
            "        return code;",
            "    }",
            "",
            "    /** The fault data the process sees, or null. */",
            f"    public {fault_name} getData() {{",
            "        return data;",
            "    }",
            "}",
            "",
        ]
        return "\n".join(lines)

    out_ns_guard = (
        "final String ns = activityContext.getActivityOutputType() == null ? \"\"\n"
        "                    : activityContext.getActivityOutputType().getTargetNamespace();")
    base_imports = [
        "org.genxdm.Model", "org.genxdm.ProcessingContext", "org.genxdm.io.FragmentBuilder",
        "com.tibco.bw.runtime.ActivityFault", "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ProcessContext", "com.tibco.bw.runtime.SyncActivity",
        *(["javax.xml.namespace.QName"] if fault_cls else []),
    ]
    base = _header(package, base_imports) + _BANNER + [
        "/**",
        f" * BW plumbing for the {activity} activity: decodes the input into {in_name},",
        f" * calls {{@link #execute({in_name})}} and encodes the returned {out_name}.",
        " */",
        f"public abstract class {base_name}<N> extends SyncActivity<N> implements {constants} {{",
        "",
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
        "            b.startDocument(null, \"xml\");",
        f"            b.startElement(ns, \"{activity}Output\", \"ns0\");",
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
        *([
            "",
            f"    /** Encodes the fault data of a thrown {fault_exc} so the process can read it. */",
            f"    private ActivityFault toActivityFault(final {fault_exc} e,",
            "            final ProcessContext<N> processContext) {",
            "        final ProcessingContext<N> pc = processContext.getXMLProcessingContext();",
            "        final Model<N> model = pc.getModel();",
            "        final FragmentBuilder<N> b = pc.newFragmentBuilder();",
            "        final String ns = activityContext.getActivityOutputType() == null ? \"\"",
            "                : activityContext.getActivityOutputType().getTargetNamespace();",
            "        b.startDocument(null, \"xml\");",
            f"        b.startElement(ns, \"{fault_name}\", \"ns0\");",
            "        if (e.getData() != null) {",
            "            e.getData().writeFields(b);",
            "        }",
            "        b.endElement();",
            "        b.endDocument();",
            "        return new ActivityFault(activityContext, e.getCode(), e.getMessage(),",
            f"                model.getFirstChildElement(b.getNode()), new QName(ns, \"{fault_name}\"), e.getCause());",
            "    }",
        ] if fault_cls else []),
        "",
        "    /** Implement the activity: map the typed input to the typed output. */",
        f"    protected abstract {out_name} execute({in_name} input) throws Exception;",
        "}",
        "",
    ]

    getters = "\n".join(f" *   {g}" for g in property_getters) or " *   (this activity declares no properties)"
    in_hints = "\n".join(f"        //   input.{h}" for h in _accessor_hints(in_cls, setters=False)) \
        or "        //   (no input fields)"
    out_hints = "\n".join(f"        //   output.{h}" for h in _accessor_hints(out_cls, setters=True)) \
        or "        //   (no output fields)"
    body = stub_body if stub_body is not None else (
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
           f"        // {fault_exc}(code, message, fault).\n" if fault_cls else "")
        + "        return output;")
    resource_imports = [f"import {shared_resource[0]};"] if shared_resource else []
    resource_field = (
        ["    /** The shared resource picked in this activity's resource property; injected by BW. */",
         f'    @Property(name = "{shared_resource[1]}")',
         f"    public {shared_resource[0].rsplit('.', 1)[-1]} {shared_resource[2]};",
         ""] if shared_resource else [])
    stub = "\n".join(
        [f"package {package};", "",
         f"import {model_type};",
         *resource_imports,
         "import com.tibco.bw.runtime.annotation.Property;", "",
         "/**",
         f" * Logic of the {activity} activity - YOURS to edit.",
         " *",
         " * PaletteKit created this file once and never overwrites it (the package line",
         " * is kept in sync by the build; leave it as is).",
         f" * Input and output types ({in_name}, {out_name}) and all BW plumbing live in",
         f" * the generated {base_name}.",
         " * Inside execute(...), the current job's ProcessContext is available via processContext().",
         " *",
         " * Activity properties available through activityConfig:",
         getters,
         " */",
         f"public class {runtime_class}<N> extends {base_name}<N> {{",
         "",
         "    @Property",
         f"    public {model_type.rsplit('.', 1)[-1]} activityConfig;",
         "",
         *resource_field,
         "    @Override",
         f"    protected {out_name} execute(final {in_name} input) throws Exception {{",
         body,
         "    }",
         "}",
         ""])
    return LogicSources(
        package=package,
        generated={
            f"{xml_class}.java": xml_text if xml_text.endswith("\n") else xml_text + "\n",
            f"{in_name}.java": pojo(in_cls, read=True, write=False),
            f"{out_name}.java": pojo(out_cls, read=False, write=True),
            f"{base_name}.java": "\n".join(base),
            **({f"{fault_name}.java": pojo(fault_cls, read=False, write=True),
                f"{fault_exc}.java": fault_exception(),
                } if fault_cls else {}),
        },
        stub_name=f"{runtime_class}.java",
        stub=stub,
    )
