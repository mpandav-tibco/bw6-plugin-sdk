"""Generate simple BW6 shared-resource projects from descriptor sharedResources.

This is a minimal, descriptor-driven implementation for scalar-field resources
(string/int/boolean/long/float/double/decimal). It generates model/design/runtime
Eclipse projects compatible with the existing build pipeline.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from .descriptor import Descriptor, SharedResource, Field
from .java_emitter import (
    Access, AnonClass, ArrayInit, Assign, BinOp, Block, Call, CallStmt, Cast, Catch,
    Class as JavaClass, Comment, Decl, Field as JavaField, For, ForC, If, Interface as JavaInterface,
    JavaFile, Lit, Method, New, Not, Param, Raw, Ref, Return, Ternary, Try, While,
    java_escape, render_member, render_statements,
)
from .render_model import RenderModel, as_render_model, build_render_model

JAVA_TYPE = {
    "string": "String",
    "password": "String",
    "int": "int", "integer": "int",
    "long": "long",
    "short": "short",
    "boolean": "boolean", "bool": "boolean",
    "float": "float",
    "double": "double",
    "decimal": "java.math.BigDecimal",
}
ECORE_TYPE = {
    "string": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "password": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "int": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "integer": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "long": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//ELong",
    "short": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EShort",
    "boolean": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "bool": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "float": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EFloat",
    "double": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EDouble",
    "decimal": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBigDecimal",
}
DEFAULT_LITERAL = {
    "string": "", "password": "",
    "int": "0", "integer": "0", "long": "0", "short": "0",
    "boolean": "false", "bool": "false",
    "float": "0.0", "double": "0.0", "decimal": "0",
}


def _jesc(s: str) -> str:
    return java_escape(str(s))


def _jfield(type_: str, name: str, init=None, modifiers=("private",)) -> str:
    """A field declaration line indented for a class body."""
    return render_member(JavaField(type_, name, init=init, modifiers=modifiers), level=1)


def _jstmt(*stmts, level: int = 2) -> str:
    """A statement block indented for a method body."""
    return render_statements(stmts, level=level)


def _humanize(name: str) -> str:
    import re
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    s = s.replace("_", " ").replace("-", " ").strip()
    return s[:1].upper() + s[1:] if s else str(name)


def _label(field) -> str:
    label = str(getattr(field, "label", "") or "").strip()
    name = str(getattr(field, "name", "") or "").strip()
    if not label or label.lower() == name.lower():
        return _humanize(name)
    return label


def _literal(name: str) -> str:
    import re
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _pkg(base: str, resource: SharedResource) -> str:
    return f"{base}.sharedresource.{resource.name.lower()}"


def _ns(descriptor: Descriptor, resource: SharedResource) -> str:
    return f"{descriptor.palette.namespace}/sharedresource/{resource.name.lower()}"


def _fix_binding_field_layout(code: str) -> str:
    """Give every SRAttributeBindingField explicit layout data.

    Without GridData the small literal/module-property chooser is laid out with
    zero width - it is clickable but invisible.
    """
    lines = code.splitlines()
    out = []
    for i, line in enumerate(lines):
        out.append(line)
        m = re.search(r'(\w+BindingField) = BWFieldFactory\.getInstance\(\)\.createSRAttributeBindingField\((.*)\);', line)
        if not m:
            continue
        name, call_args = m.group(1), m.group(2)
        # always pass the label to the binding field
        depth, argc = 0, 1
        for ch in call_args:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            elif ch == ',' and depth == 0:
                argc += 1
        if argc == 3:
            line = line[:m.start(2) + len(call_args)] + f', {name[:-len("BindingField")]}Label' + line[m.end(2):]
            out[-1] = line
        nxt = lines[i + 1] if i + 1 < len(lines) else ''
        if f'{name}.setLayoutData' not in nxt:
            out.append(f'        {name}.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));')
    binding_names = [re.search(r'(\w+BindingField) = ', line).group(1)
                     for line in out if re.search(r'(\w+BindingField) = ', line)]
    if binding_names:
        idx = next((i for i, line in enumerate(out) if 'void initBindings()' in line), None)
        if idx is not None:
            brace = next((i for i in range(idx, len(out)) if '{' in out[i]), None)
            if brace is not None:
                depth = 0
                insert_at = None
                for i in range(brace, len(out)):
                    depth += out[i].count('{') - out[i].count('}')
                    if depth == 0:
                        insert_at = i
                        break
                if insert_at is not None:
                    refresh = [f'        if ({name} != null) {{ {name}.refreshAvailableItems(); }}'
                               for name in binding_names]
                    out[insert_at:insert_at] = refresh
    return '\n'.join(out) + ('\n' if code.endswith('\n') else '')



def _keyvalue_create(fname: str, label: str, tooltip: str, *, table, cell) -> str:
    """Return the key/value table creation statements."""
    return _jstmt(
        Assign(Ref(f"{fname}Label"),
               Call(Ref("BWFieldFactory.getInstance()"), "createLabel",
                    [Ref("parent"), Lit(label), Lit(False)])),
        Decl("org.eclipse.swt.widgets.Composite", f"{fname}Cell",
             New("org.eclipse.swt.widgets.Composite", [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(cell, "setLayoutData",
                      [New("org.eclipse.swt.layout.GridData",
                           [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
                            Lit(True), Lit(False)])])),
        CallStmt(Call(cell, "setLayout",
                      [New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
        Assign(table, New("org.eclipse.swt.widgets.Table", [
            cell,
            BinOp(BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|", Ref("org.eclipse.swt.SWT.FULL_SELECTION")),
                  "|", Ref("org.eclipse.swt.SWT.MULTI")),
        ])),
        CallStmt(Call(table, "setHeaderVisible", [Lit(True)])),
        CallStmt(Call(table, "setLinesVisible", [Lit(True)])),
        CallStmt(Call(table, "setToolTipText", [Lit(tooltip)])),
        CallStmt(Call(table, "setLayoutData",
                      [New("org.eclipse.swt.layout.GridData",
                           [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
                            Lit(True), Lit(True), Lit(1), Lit(2)])])),
        Decl("org.eclipse.swt.widgets.TableColumn", f"{fname}NameCol",
             New("org.eclipse.swt.widgets.TableColumn", [table, Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(f"{fname}NameCol"), "setText", [Lit("Name")])),
        CallStmt(Call(Ref(f"{fname}NameCol"), "setWidth", [Lit(240)])),
        Decl("org.eclipse.swt.widgets.TableColumn", f"{fname}ValueCol",
             New("org.eclipse.swt.widgets.TableColumn", [table, Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(f"{fname}ValueCol"), "setText", [Lit("Value")])),
        CallStmt(Call(Ref(f"{fname}ValueCol"), "setWidth", [Lit(480)])),
        Assign(Ref(f"{fname}Add"),
               New("org.eclipse.swt.widgets.Button", [cell, Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{fname}Add"), "setText", [Lit("+")])),
        CallStmt(Call(Ref(f"{fname}Add"), "setLayoutData",
                      [New("org.eclipse.swt.layout.GridData",
                           [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
                            Lit(False), Lit(False)])])),
        Assign(Ref(f"{fname}Remove"),
               New("org.eclipse.swt.widgets.Button", [cell, Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{fname}Remove"), "setText", [Lit("-")])),
        CallStmt(Call(Ref(f"{fname}Remove"), "setLayoutData",
                      [New("org.eclipse.swt.layout.GridData",
                           [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.BEGINNING"),
                            Lit(False), Lit(False)])])),
    )


def _keyvalue_listeners(fname: str, table) -> tuple:
    """Return the key/value add, remove and double-click listeners."""
    add_listener = CallStmt(Call(Ref(f"{fname}Add"), "addSelectionListener", [AnonClass(
        "org.eclipse.swt.events.SelectionAdapter",
        members=(Method("void", "widgetSelected",
                        params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                        body=(
                            CallStmt(Call(
                                New("org.eclipse.swt.widgets.TableItem",
                                    [table, Ref("org.eclipse.swt.SWT.NONE")]),
                                "setText", [ArrayInit((Lit(""), Lit("")), type="String")])),
                            CallStmt(Call(None, f"save{fname}Rows", [])),
                        ),
                        modifiers=("public",), annotations=("Override",)),),
    )]))
    remove_listener = CallStmt(Call(Ref(f"{fname}Remove"), "addSelectionListener", [AnonClass(
        "org.eclipse.swt.events.SelectionAdapter",
        members=(Method("void", "widgetSelected",
                        params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                        body=(
                            For(Decl("int", "i"), Call(table, "getSelectionIndices", []),
                                body=(CallStmt(Call(table, "remove", [Ref("i")])),)),
                            CallStmt(Call(None, f"save{fname}Rows", [])),
                        ),
                        modifiers=("public",), annotations=("Override",)),),
    )]))
    double_click_listener = CallStmt(Call(table, "addListener", [
        Ref("org.eclipse.swt.SWT.MouseDoubleClick"),
        AnonClass("org.eclipse.swt.widgets.Listener", members=(
            Method("void", "handleEvent",
                   params=(Param("org.eclipse.swt.widgets.Event", "event"),),
                   body=(
                       Decl("org.eclipse.swt.widgets.TableItem[]", "items",
                            Call(table, "getSelection", [])),
                       If(BinOp(Access(Ref("items"), "length"), "==", Lit(0)),
                          then=(Return(),)),
                       Decl("int", "column", Lit(0)),
                       Raw(f'''for (int i = 0; i < {fname}Table.getColumnCount(); i++) {{
    if (items[0].getBounds(i).contains(event.x, event.y)) {{ column = i; break; }}
}}'''),
                       Decl("org.eclipse.jface.dialogs.InputDialog", "dialog",
                            New("org.eclipse.jface.dialogs.InputDialog", [
                                Call(Ref("parent"), "getShell", []),
                                Lit("Header"),
                                Ternary(BinOp(Ref("column"), "==", Lit(0)),
                                        Lit("Name"), Lit("Value")),
                                Call(Ref("items[0]"), "getText", [Ref("column")]),
                                Lit(None),
                            ])),
                       If(BinOp(Call(Ref("dialog"), "open", []), "==",
                                Ref("org.eclipse.jface.window.Window.OK")),
                          then=(
                              CallStmt(Call(Ref("items[0]"), "setText",
                                            [Ref("column"), Call(Ref("dialog"), "getValue", [])])),
                              CallStmt(Call(None, f"save{fname}Rows", [])),
                          )),
                   ),
                   modifiers=("public",), annotations=("Override",)),),
        ),
    ]))
    return add_listener, remove_listener, double_click_listener


def _keyvalue_methods(fname: str, literal: str, *, table) -> tuple:
    """Return the key/value load/save and JSON helper methods."""
    append = Call(Ref("sb"), "append", [Lit('"')])
    for arg in (
        Call(None, f"escape{fname}", [Call(Ref("item"), "getText", [Lit(0)])]),
        Lit('"'), Lit(":"), Lit('"'),
        Call(None, f"escape{fname}", [Call(Ref("item"), "getText", [Lit(1)])]),
        Lit('"'),
    ):
        append = Call(append, "append", [arg])

    load_rows = Method("void", f"load{fname}Rows", body=(
        CallStmt(Call(table, "removeAll", [])),
        Decl("Object", "raw", Call(Ref("getInput()"), "eGet", [Ref(literal)])),
        Decl("String", "json",
             Ternary(BinOp(Ref("raw"), "==", Lit(None)), Lit(""),
                     Call(Call(Ref("raw"), "toString", []), "trim", []))),
        If(Call(Ref("json"), "startsWith", [Lit("{")]),
           then=(Assign(Ref("json"), Call(Ref("json"), "substring", [Lit(1)])),)),
        If(Call(Ref("json"), "endsWith", [Lit("}")]),
           then=(Assign(Ref("json"), Call(Ref("json"), "substring",
                                         [Lit(0), BinOp(Call(Ref("json"), "length", []), "-", Lit(1))])),)),
        For(Decl("String", "part"), Call(None, f"splitJson{fname}", [Ref("json")]), body=(
            Decl("int", "index", Call(Ref("part"), "indexOf", [Lit(":")])),
            If(BinOp(Ref("index"), "<", Lit(0)), then=(Raw("continue;"),)),
            Decl("org.eclipse.swt.widgets.TableItem", "item",
                 New("org.eclipse.swt.widgets.TableItem", [table, Ref("org.eclipse.swt.SWT.NONE")])),
            CallStmt(Call(Ref("item"), "setText", [ArrayInit((
                Call(None, f"unquote{fname}", [Call(Ref("part"), "substring", [Lit(0), Ref("index")])]),
                Call(None, f"unquote{fname}", [Call(Ref("part"), "substring",
                                                     [BinOp(Ref("index"), "+", Lit(1))])]),
            ), type="String")])),
        )),
    ), modifiers=("private",))

    save_rows = Method("void", f"save{fname}Rows", body=(
        Decl("StringBuilder", "sb", New("StringBuilder", [Lit("{")])),
        For(Decl("org.eclipse.swt.widgets.TableItem", "item"), Call(table, "getItems", []), body=(
            If(Call(Call(Call(Ref("item"), "getText", [Lit(0)]), "trim", []), "isEmpty", []),
               then=(Raw("continue;"),)),
            If(BinOp(Call(Ref("sb"), "length", []), ">", Lit(1)),
               then=(CallStmt(Call(Ref("sb"), "append", [Lit(",")])),)),
            CallStmt(append),
        )),
        CallStmt(Call(Ref("sb"), "append", [Lit("}")])),
        CallStmt(Call(Ref("getInput()"), "eSet",
                      [Ref(literal), Call(Ref("sb"), "toString", [])])),
    ), modifiers=("private",))

    split_json = Method("java.util.List<String>", f"splitJson{fname}",
                        params=(Param("String", "value"),), body=(
        Decl("java.util.List<String>", "out", New("java.util.ArrayList<String>")),
        Decl("StringBuilder", "current", New("StringBuilder")),
        Decl("boolean", "quoted", Lit(False)),
        Raw('''for (int i = 0; i < value.length(); i++) {
    char c = value.charAt(i);
    if (c == '"') { quoted = !quoted; }
    if (c == ',' && !quoted) { out.add(current.toString()); current.setLength(0); }
    else { current.append(c); }
}'''),
        If(BinOp(Call(Ref("current"), "length", []), ">", Lit(0)),
           then=(CallStmt(Call(Ref("out"), "add", [Call(Ref("current"), "toString", [])])),)),
        Return(Ref("out")),
    ), modifiers=("private",))

    unquote = Method("String", f"unquote{fname}", params=(Param("String", "value"),), body=(
        Decl("String", "v", Call(Ref("value"), "trim", [])),
        If(Call(Ref("v"), "startsWith", [Lit('"')]),
           then=(Assign(Ref("v"), Call(Ref("v"), "substring", [Lit(1)])),)),
        If(Call(Ref("v"), "endsWith", [Lit('"')]),
           then=(Assign(Ref("v"), Call(Ref("v"), "substring",
                                    [Lit(0), BinOp(Call(Ref("v"), "length", []), "-", Lit(1))])),)),
        Return(Ref("v")),
    ), modifiers=("private",))

    escape = Method("String", f"escape{fname}", params=(Param("String", "value"),), body=(
        Return(Call(Call(Ref("value"), "replace", [Lit("\\"), Lit("\\\\")]),
                    "replace", [Lit('"'), Lit('\\"')])),
    ), modifiers=("private",))
    return load_rows, save_rows, split_json, unquote, escape


def _keyvalue_fragments(fname: str, literal: str, label: str, tooltip: str):
    """Name/value table that edits an EString holding a JSON object."""
    table = Ref(f"{fname}Table")
    cell = Ref(f"{fname}Cell")

    decl = "\n".join((
        _jfield("org.eclipse.swt.widgets.Table", f"{fname}Table"),
        _jfield("org.eclipse.swt.widgets.Button", f"{fname}Add"),
        _jfield("org.eclipse.swt.widgets.Button", f"{fname}Remove"),
    ))

    create = _keyvalue_create(fname, label, tooltip, table=table, cell=cell)

    add_listener, remove_listener, double_click_listener = _keyvalue_listeners(fname, table)

    bind = _jstmt(
        CallStmt(Call(None, f"load{fname}Rows", [])),
        add_listener,
        remove_listener,
        double_click_listener,
    )

    methods = _keyvalue_methods(fname, literal, table=table)
    return decl, create, bind, methods


def _write(path: Path, content: str) -> None:
    if path.suffix == '.java':
        content = _fix_binding_field_layout(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _feature(project: Path, fid: str, label: str, version: str, provider: str, plugins: list[str]) -> None:
    entries = "\n".join(
        f'   <plugin id="{pid}" version="{version}" download-size="0" install-size="0" unpack="false"/>'
        for pid in plugins
    )
    _write(project / "feature.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<feature id="{fid}" label="{label}" version="{version}" provider-name="{provider}">
{entries}
</feature>
''')
    _write(project / "build.properties", "bin.includes = feature.xml\n")


def _manifest(path: Path, lines: list[str]) -> None:
    _write(path, "\n".join(lines) + "\n")


def _flatten_fields(fields, prefix=""):
    out = []
    for f in fields:
        name = f"{prefix}{f.name}" if not prefix else f"{prefix}{_cap(f.name)}"
        if f.type == "object" and f.fields:
            # flatten nested object into scalar attributes (recursive)
            out.extend(_flatten_fields(f.fields, prefix=name))
            continue
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: handled as containment reference in model; expose a config string in runtime
                scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
                out.append((name, scalar))
                continue
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource field '{f.name}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource field '{f.name}': unsupported array itemType '{item_type}'")
            # represent scalar array as delimited string config value
            scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
            out.append((name, scalar))
            continue
        out.append((name, f))
    return out


def _validate(resource: SharedResource) -> None:
    def _validate_field(f: Field, path: str) -> None:
        if f.type == "object":
            if not f.fields:
                raise ValueError(f"shared resource {resource.name}: object field '{path}' must declare fields")
            for child in f.fields:
                _validate_field(child, f"{path}.{child.name}")
            return
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: children must be scalar
                for child in f.fields:
                    if child.type in {"object", "array"} or child.fields:
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': array-of-objects supports scalar child fields only")
                    if child.type not in JAVA_TYPE and not (child.type == "string" and child.enum):
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': unsupported type '{child.type}'")
                return
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource {resource.name}: field '{path}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource {resource.name}: field '{path}': unsupported array itemType '{item_type}'")
            return
        if f.type not in JAVA_TYPE and not (f.type == "string" and f.enum):
            raise ValueError(
                f"shared resource {resource.name}: field '{path}' has unsupported type '{f.type}' "
                "(supported: " + ", ".join(sorted(JAVA_TYPE)) + ", object, array(scalar))")

    for f in resource.fields:
        if f.name == "sharedState":
            raise ValueError(f"shared resource {resource.name}: field name 'sharedState' is reserved "
                             "(the generated resource exposes getSharedState())")
        _validate_field(f, f.name)


def _model_ecore_text(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    ns: str,
    array_object_names: set[str],
) -> str:
    """Return the model `.ecore` text."""
    # ecore
    def _esc(s):
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")
    flat = _flatten_fields(r.fields)
    features = []
    for fname, f in flat:
        if fname in array_object_names:
            continue  # emitted as a containment reference below
        default = f.default if hasattr(f, "default") else ""
        if default == "" and f.type not in ("string", "password"):
            default = DEFAULT_LITERAL.get(f.type, "")
        default_attr = f' defaultValueLiteral="{_esc(default)}"' if default != "" else ""
        mod = "true" if getattr(f, "module_property", True) else "false"
        control = "PasswordField" if f.type == "password" else ("ComboViewer" if f.enum else "TextBox")
        label = getattr(f, "label", None) or fname
        tooltip = getattr(f, "tooltip", "") or ""
        features.append(
            f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{fname}" eType="{ECORE_TYPE[f.type]}"{default_attr}>')
        features.append('      <eAnnotations source="dkcontrolconfig">')
        features.append(f'        <details key="sectionName" value="General"/>')
        features.append(f'        <details key="isRequired" value="{"false" if f.optional else "true"}"/>')
        features.append(f'        <details key="label" value="{_esc(label)}"/>')
        features.append(f'        <details key="isModelProperty" value="{mod}"/>')
        features.append(f'        <details key="control" value="{control}"/>')
        features.append(f'        <details key="value" value="{_esc(default)}"/>')
        if tooltip:
            features.append(f'        <details key="tooltip" value="{_esc(tooltip)}"/>')
        features.append('      </eAnnotations>')
        features.append('    </eStructuralFeatures>')

    # array-of-objects as containment references (BW6/EMF pattern)
    child_classes = []
    for f in r.fields:
        if f.type == "array" and f.fields:
            child_name = name + _cap(f.name) + "Entry"
            ref_name = f.name
            features.append(f'    <eStructuralFeatures xsi:type="ecore:EReference" name="{ref_name}" upperBound="-1" eType="#//{child_name}" containment="true"/>')
            features.append(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{ref_name}Str" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>')
            child_lines = [f'  <eClassifiers xsi:type="ecore:EClass" name="{child_name}">']
            for cf in f.fields:
                default = getattr(cf,"default","")
                default_attr = f' defaultValueLiteral="{_esc(default)}"' if default != "" else ""
                child_lines.append(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{cf.name}" eType="{ECORE_TYPE[cf.type]}"{default_attr}/>')
            child_lines.append('  </eClassifiers>')
            child_classes.append("\n".join(child_lines))
    child_block = ("\n" + "\n".join(child_classes)) if child_classes else ""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{lower}"
    nsURI="{ns}" nsPrefix="{lower}">
  <eClassifiers xsi:type="ecore:EClass" name="{name}">
{chr(10).join(features)}
  </eClassifiers>{child_block}
</ecore:EPackage>
'''


def _model_genmodel_text(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    pkg: str,
    prefix: str,
    array_object_names: set[str],
) -> str:
    """Return the model `.genmodel` text."""
    # genmodel
    gen_features = []
    for fname, f in _flatten_fields(r.fields):
        if fname in array_object_names:
            continue  # the containment reference genFeatures below replace it
        gen_features.append(
            f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{name}/{fname}"/>')
    for f in r.fields:
        if f.type == "array" and f.fields:
            ref_name = f.name
            child_name = name + _cap(f.name) + "Entry"
            gen_features.append(f'      <genFeatures property="None" children="true" createChild="true" ecoreFeature="ecore:EReference {lower}.sharedresource.ecore#//{name}/{ref_name}"/>')
            gen_features.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{name}/{ref_name}Str"/>')
    child_gen_classes = []
    for f in r.fields:
        if f.type == "array" and f.fields:
            child_name = name + _cap(f.name) + "Entry"
            cfs = []
            for cf in f.fields:
                cfs.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{child_name}/{cf.name}"/>')
            child_gen_classes.append(f'    <genClasses ecoreClass="{lower}.sharedresource.ecore#//{child_name}">\n' + "\n".join(cfs) + "\n    </genClasses>")

    child_gen_block = ("\n" + "\n".join(child_gen_classes)) if child_gen_classes else ""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<genmodel:GenModel xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore"
    xmlns:genmodel="http://www.eclipse.org/emf/2002/GenModel" modelDirectory="/{pkg}.model/src"
    modelPluginID="{pkg}.model" importerID="org.eclipse.emf.importer.ecore"
    bundleManifest="false" complianceLevel="17.0" copyrightFields="false" runtimeVersion="2.4">
  <genPackages prefix="{prefix}" basePackage="{pkg}"
      disposableProviderFactory="true" ecorePackage="{lower}.sharedresource.ecore#/">
    <genClasses ecoreClass="{lower}.sharedresource.ecore#//{name}">
{chr(10).join(gen_features)}
    </genClasses>{child_gen_block}
  </genPackages>
</genmodel:GenModel>
'''


def _model_plugin_xml(
    *,
    name: str,
    lower: str,
    pkg: str,
    prefix: str,
    ns: str,
) -> str:
    """Return the model `plugin.xml` text."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.0"?>
<plugin>
   <extension point="org.eclipse.emf.ecore.generated_package">
      <package uri="{ns}"
               class="{pkg}.{lower}.{prefix}Package"
               genModel="model/{lower}.sharedresource.genmodel"/>
   </extension>
   <extension point="org.eclipse.emf.ecore.extension_parser">
      <parser class="com.tibco.amf.model.sharedresource.jndi.util.JndiResourceFactoryImpl"
              type="{lower}Resource"/>
   </extension>
</plugin>
'''


def _model_provider_java(config_pkg: str, name: str) -> str:
    """Return the ConfigPropsProvider Java text."""
    return '''package @@CONFIG_PKG@@;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

import com.tibco.amf.model.sharedresource.jndi.NamedResource;
import com.tibco.bw.config.provider.impl.DefaultSharedResourceConfigPropsProvider;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EObject;

public class @@NAME@@ConfigPropsProvider extends DefaultSharedResourceConfigPropsProvider {

    public @@NAME@@ConfigPropsProvider(String providerType, Map<String, Object> providerMeta,
            NamedResource model) {
        super(providerType, providerMeta, model);
    }

    @Override
    public EAttribute getEAttributeFromPropertyId(byte id) {
        final List<EAttribute> attributes = configuration().eClass().getEAllAttributes();
        final int index = id - 11;
        return index >= 0 && index < attributes.size() ? attributes.get(index) : null;
    }

    @Override
    public Iterator<Byte> getPropertyIds() {
        final List<Byte> ids = new ArrayList<Byte>();
        final int count = configuration().eClass().getEAllAttributes().size();
        for (int i = 0; i < count; i++) {
            ids.add(Byte.valueOf((byte) (11 + i)));
        }
        return ids.iterator();
    }

    @Override
    public Object getPropertyValue(byte id) {
        if (id < 11) {
            return super.getPropertyValue(id);
        }
        final EAttribute attribute = getEAttributeFromPropertyId(id);
        return attribute == null ? null : configuration().eGet(attribute);
    }

    @Override
    public String getPropertyValueAsString(byte id) {
        final Object value = getPropertyValue(id);
        return value == null ? null : String.valueOf(value);
    }

    private EObject configuration() {
        return getModel().getConfiguration();
    }
}
'''.replace("@@CONFIG_PKG@@", config_pkg).replace("@@NAME@@", name)


def _model_provider_factory_java(config_pkg: str, name: str) -> str:
    """Return the ConfigPropsProviderFactory Java text."""
    return '''package @@CONFIG_PKG@@;

import com.tibco.amf.model.sharedresource.jndi.NamedResource;
import com.tibco.bw.config.provider.ConfigPropsProvider;
import com.tibco.bw.config.provider.impl.SharedResourceConfigPropsProviderFactoryImpl;

public class @@NAME@@ConfigPropsProviderFactory extends SharedResourceConfigPropsProviderFactoryImpl {

    @Override
    public ConfigPropsProvider getNewProvider(NamedResource model) {
        return new @@NAME@@ConfigPropsProvider(getSharedResourceType(),
                getSharedResourceTypeMeta(), model);
    }
}
'''.replace("@@CONFIG_PKG@@", config_pkg).replace("@@NAME@@", name)


def _model_provider_osgi_xml(
    *,
    lower: str,
    config_pkg: str,
    provider_factory: str,
    resource_type: str,
    runtime_iface: str,
) -> str:
    """Return the ConfigPropsProvider OSGi component XML."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0" immediate="false" name="bw.sharedresource.{lower}.ConfigPropsProviderFactory">
   <implementation class="{config_pkg}.{provider_factory}"/>
   <service>
      <provide interface="com.tibco.bw.config.provider.SharedResourceConfigPropsProviderFactory"/>
   </service>
   <property name="sharedResourceType" type="String" value="{resource_type}"/>
   <property name="interfaceType" type="String" value="{runtime_iface}"/>
   <property name="factoryPID" type="String" value="{resource_type}"/>
   <property name="sharedResourceTypeQName" type="String" value="{resource_type}"/>
</scr:component>
'''


def _model_manifest_lines(
    r: SharedResource,
    d: Descriptor,
    *,
    pkg: str,
    lower: str,
) -> list[str]:
    """Return the model `MANIFEST.MF` lines."""
    return [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Model",
        f"Bundle-SymbolicName: {pkg}.model;singleton:=true",
        f"Bundle-Version: {d.palette.version}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        "Bundle-ClassPath: .",
        f"Service-Component: OSGI-INF/{lower}ConfigPropsProvider.xml",
        f"Export-Package: {pkg}.{lower};version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.impl;version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.util;version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.amf.model.sharedresource.jndi;version=\"[1.0.0,3.0.0)\",",
        " com.tibco.amf.model.sharedresource.jndi.util;version=\"[1.0.0,3.0.0)\",",
        " com.tibco.bw.config;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.config.provider;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.config.provider.impl;version=\"[6.0.0,7.0.0)\",",
        " org.eclipse.emf.common;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.plugin;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.xmi;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.osgi.util,",
        " org.osgi.service.component;version=\"[1.3.0,2.0.0)\"",
    ]


def _model_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    prefix = _cap(lower)
    ns = _ns(d, r)
    proj = ws / f"{pkg}.model"
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}

    _write(proj / "model" / f"{lower}.sharedresource.ecore", _model_ecore_text(
        r,
        name=name,
        lower=lower,
        ns=ns,
        array_object_names=array_object_names,
    ))
    _write(proj / "model" / f"{lower}.sharedresource.genmodel", _model_genmodel_text(
        r,
        name=name,
        lower=lower,
        pkg=pkg,
        prefix=prefix,
        array_object_names=array_object_names,
    ))
    _write(proj / "plugin.xml", _model_plugin_xml(
        name=name,
        lower=lower,
        pkg=pkg,
        prefix=prefix,
        ns=ns,
    ))

    # ConfigPropsProvider: turns the .<lower>Resource EMF configuration into
    # ConfigurationAdmin properties. Native TIBCO SR model bundles ship the same
    # component; without it only .name/.type/.enabled reach the runtime config.
    config_pkg = f"{pkg}.config"
    provider = f"{name}ConfigPropsProvider"
    provider_factory = f"{name}ConfigPropsProviderFactory"
    provider_xml = f"{lower}ConfigPropsProvider.xml"
    resource_type = f"{{{ns}}}{name}"
    runtime_iface = f"{pkg}.runtime.{name}Resource"
    _write(proj / "src-custom" / config_pkg.replace(".", "/") / f"{provider}.java",
           _model_provider_java(config_pkg, name))
    _write(proj / "src-custom" / config_pkg.replace(".", "/") / f"{provider_factory}.java",
           _model_provider_factory_java(config_pkg, name))
    _write(proj / "OSGI-INF" / provider_xml, _model_provider_osgi_xml(
        lower=lower,
        config_pkg=config_pkg,
        provider_factory=provider_factory,
        resource_type=resource_type,
        runtime_iface=runtime_iface,
    ))

    _manifest(proj / "META-INF" / "MANIFEST.MF", _model_manifest_lines(
        r,
        d,
        pkg=pkg,
        lower=lower,
    ))
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               OSGI-INF/,\\n               model/\\nsource.. = src/,\\n               src-custom/\\n")


def _write_wizard(
    r: SharedResource,
    *,
    pkg: str,
    name: str,
    lower: str,
    ns: str,
    file_ext: str,
    wizard_pkg: str,
    wizard_dir: Path,
) -> None:
    """Write the `<Name>Wizard.java` design wizard."""
    # wizard
    setters = []
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}
    for fname, f in _flatten_fields(r.fields):
        if fname in array_object_names:
            continue  # containment lists have no scalar setter
        setter = "set" + _cap(fname)
        dval = (f.default if getattr(f, "default", "") else "")
        if f.type in ("string", "password"):
            val = dval or ("http://localhost:8080" if fname.lower() in ("baseurl", "url", "host", "endpoint") else "")
            setters.append(CallStmt(Call(Ref("connection"), setter, [Lit(val)])))
        elif f.type in ("int","integer","short","long"):
            default = dval if dval else DEFAULT_LITERAL.get(f.type, "0")
            if fname.lower() == "timeout" and not dval: default = "30000"
            setters.append(CallStmt(Call(Ref("connection"), setter, [Ref(default)])))
        elif f.type in ("boolean","bool"):
            dv = "true" if str(dval).lower() == "true" else "false"
            setters.append(CallStmt(Call(Ref("connection"), setter, [Ref(dv)])))
        elif f.type in ("float","double"):
            setters.append(CallStmt(Call(Ref("connection"), setter, [Ref(dval or "0.0")])))
        elif f.type == "decimal":
            setters.append(CallStmt(Call(Ref("connection"), setter, [New("java.math.BigDecimal", [Lit(dval or "0")])])))
    if not setters:
        setters.append(Comment("no scalar defaults"))
    _write(wizard_dir / f"{name}Wizard.java", JavaFile(
        package=wizard_pkg,
        imports=("javax.xml.namespace.QName",
                 "org.eclipse.emf.ecore.EObject",
                 f"{pkg}.{lower}.{name}",
                 f"{pkg}.{lower}.{_cap(lower)}Factory",
                 "com.tibco.bw.sharedresource.common.design.wizard.SharedResourceWizard"),
        types=(JavaClass(
            f"{name}Wizard", modifiers=("public",), extends="SharedResourceWizard",
            members=(
                JavaField("String", "TYPE_NAMESPACE", init=Lit(ns),
                          modifiers=("public", "static", "final")),
                JavaField("String", "FILE_EXTENSION", init=Lit(file_ext),
                          modifiers=("public", "static", "final")),
                Method("String", "getDefaultFilename", body=(Return(Lit(name)),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFileExtension", body=(Return(Ref("FILE_EXTENSION")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("EObject", "createConfigurationModelInstance",
                       body=(Decl(name, "connection",
                                  Call(Access(Ref(f"{_cap(lower)}Factory"), "eINSTANCE"),
                                       f"create{name}", [])),
                             *setters,
                             Return(Ref("connection"))),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFirstPageTitle", body=(Return(Lit(r.display_name)),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFirstPageDescription",
                       body=(Return(Lit(f"Configure the {r.display_name} shared resource.")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getImagePath",
                       body=(Return(Lit(f"icons/obj16/{lower}.png")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getHostPluginID", body=(Return(Lit(f"{pkg}.design")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("QName", "getType",
                       body=(Return(New("QName", [Ref("TYPE_NAMESPACE"), Lit(name)])),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getSRWizardTitle",
                       body=(Return(Lit(f"Create {r.display_name}")),),
                       modifiers=("protected",), annotations=("Override",)),
            ),
        ),),
    ).render())


def _write_page(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    section_pkg: str,
    section_dir: Path,
    scalar_section_classes: list[str],
    table_section_classes: list[str],
) -> None:
    """Write the `<Name>Page.java` design form page."""
    # page
    section_adds = tuple(
        CallStmt(Call(None, "addSectionControl", [Ref("body"), New(sc)]))
        for sc in (*scalar_section_classes, *table_section_classes)
    )
    _write(section_dir / f"{name}Page.java", JavaFile(
        package=section_pkg,
        imports=("org.eclipse.swt.widgets.Composite",
                 "org.eclipse.ui.forms.editor.FormEditor",
                 "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceFormPage"),
        types=(JavaClass(
            f"{name}Page", modifiers=("public",), extends="AbstractBWSharedResourceFormPage",
            members=(
                Method(None, f"{name}Page", params=(Param("FormEditor", "editor"),),
                       body=(CallStmt(Call(None, "super", [
                           Ref("editor"), Lit(f"{lower}.main"), Lit(r.display_name)])),),
                       modifiers=("public",)),
                Method("void", "addSections", params=(Param("Composite", "body"),),
                       body=section_adds, modifiers=("protected",), annotations=("Override",)),
                Method("String", "getSharedResourcePageHeader",
                       body=(Return(Lit(r.display_name)),),
                       modifiers=("public",), annotations=("Override",)),
            ),
        ),),
    ).render())


def _write_editor(
    *,
    editor_pkg: str,
    editor_dir: Path,
    section_pkg: str,
    name: str,
) -> str:
    """Write the `<Name>Editor.java` design editor and return its class name."""
    # editor
    editor_class = f"{editor_pkg}.{name}Editor"
    _write(editor_dir / f"{name}Editor.java", JavaFile(
        package=editor_pkg,
        imports=("org.eclipse.ui.PartInitException",
                 "com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor",
                 f"{section_pkg}.{name}Page"),
        types=(JavaClass(
            f"{name}Editor", modifiers=("public",), extends="AbstractSREditor",
            members=(
                Method("void", "addPages", modifiers=("protected",), annotations=("Override",),
                       body=(Try(
                           body=(CallStmt(Call(None, "addPage", [New(f"{name}Page", [Ref("this")])])),),
                           catches=(Catch("PartInitException e", (Raw("throw new RuntimeException(e);"),)),),
                       ),)),
            ),
        ),),
    ).render())
    return editor_class


def _plugin_xml(
    r: SharedResource,
    *,
    file_ext: str,
    name: str,
    ns: str,
    wizard_class: str,
    lower: str,
    wizard_pkg: str,
    editor_class: str,
    editor_pkg: str,
) -> str:
    """Return the design `plugin.xml` contents."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.0"?>
<plugin>
   <extension point="com.tibco.amf.design.sr.core.sharedResourceExtension">
      <srExtension fileExtension="{file_ext}" name="{name}"
            typeQName="{{{ns}}}{name}">
      </srExtension>
   </extension>
   <extension point="com.tibco.amf.design.sr.core.sharedResourceCreator">
      <sharedResourceCreator sharedResourceType="{file_ext}"
            wizard="{wizard_class}">
      </sharedResourceCreator>
   </extension>
   <extension point="com.tibco.bw.design.propertyType">
      <propertyTypeToITBinding implementationTypeID="implementation.bw"
            supportedPropertyType="{{{ns}}}{name}">
      </propertyTypeToITBinding>
      <propertyType QName="{{{ns}}}{name}"
            cellEditor="com.tibco.bw.sharedresource.common.design.internal.picker.SharedResourceCellEditor:{file_ext}"
            editControl="com.tibco.amf.design.sr.ui.internal.picker.SharedResourcePropertyValueViewer:{file_ext}"
            icon="icons/obj16/{lower}.png"
            typeDescription="{_jesc(r.display_name)} Shared Resource"
            typeLabel="{_jesc(r.display_name)}">
      </propertyType>
   </extension>
   <extension point="com.tibco.bw.sharedresource.common.design.BWSharedResource">
      <resourcetype resourceQName="{{{ns}}}{name}"></resourcetype>
   </extension>
   <extension point="com.tibco.xpd.resources.workingCopyIndexer">
      <indexer filePattern="{file_ext}" indexID="sr.index.{file_ext}"
            indexerClass="com.tibco.amf.design.sr.core.internal.wc.GenericSharedResourceIndexProvider">
      </indexer>
   </extension>
   <extension point="org.eclipse.ui.newWizards">
      <wizard category="com.tibco.new"
            class="{wizard_class}"
            descriptionImage="icons/obj48/{lower}.png"
            icon="icons/obj16/{lower}.png"
            id="{wizard_pkg}"
            name="{_jesc(r.display_name)}">
      </wizard>
   </extension>
   <extension point="org.eclipse.ui.editors">
      <editor
            class="{editor_class}"
            contributorClass="com.tibco.bw.sharedresource.common.design.forms.SREditorContributor"
            default="true"
            extensions="{file_ext}"
            icon="icons/obj16/{lower}.png"
            id="{editor_pkg}.{name}Editor"
            name="{_jesc(r.display_name)}">
      </editor>
   </extension>
   <extension point="org.eclipse.ui.navigator.navigatorContent">
      <commonWizard associatedExtensionId="com.tibco.xpd.projectExplorer.compositeContent"
            menuGroupId="shared-resources" type="new"
            wizardId="{wizard_pkg}">
         <enablement>
            <or>
               <and>
                  <instanceof value="com.tibco.xpd.resources.projectconfig.SpecialFolder"></instanceof>
                  <test property="com.tibco.xpd.resources.specialfolder.isOfKind"
                        value="com.tibco.amx.zion.resource"></test>
               </and>
               <and>
                  <instanceof value="org.eclipse.core.resources.IResource"></instanceof>
                  <test property="com.tibco.xpd.resources.specialfolder.isRootSpecialFolder"
                        value="com.tibco.amx.zion.resource"></test>
               </and>
            </or>
         </enablement>
      </commonWizard>
   </extension>
</plugin>
'''


def _write_design_templates(
    r: SharedResource,
    *,
    proj: Path,
    pkg: str,
    name: str,
) -> None:
    """Write `build.properties` and the design-time section templates."""
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               icons/\\nsource.. = src/\\n")


    # Optional starter template (non-compiled) for custom SR UI section/table editor.
    array_fields = [f for f in r.fields if f.type == "array" and f.fields]
    table_hint = ""
    if array_fields:
        af = array_fields[0]
        cols = ", ".join(cf.name for cf in af.fields)
        table_hint = f"""
// Array-of-objects field detected: {af.name}
// Suggested columns: {cols}
// Use a TableViewer with add/remove buttons and bind to EMF containment list.
"""
    _write(proj / "templates" / "SRSectionTemplate.java.txt", f"""// Optional starter template for a custom SR property section (BW design-time).
// Copy/rename into src and register via plugin.xml when you need custom UI.
// Non-registered by default (safe). Register in plugin.xml when ready.
package {pkg}.design.section;
{table_hint}
public class {name}Section {{
    // TODO: extend the appropriate BW SR section base class for your BW version
    // and bind fields from the SR EMF model.
    // For scalar fields: use BWFieldFactory/Text/PropertyField bindings.
    // For array-of-objects: TableViewer + EMF containment list ({', '.join(f.name for f in array_fields) if array_fields else 'none'}).
}}
""")
    _write(proj / "templates" / "plugin-xml-section-snippet.xml.txt", f"""<!-- Optional: register custom SR section (adjust extension point/class for BW version) -->
<!--
<extension point="org.eclipse.ui.views.properties.tabbed.propertySections">
  <propertySections contributorId="com.tibco.bw.core.design.process.editor">
    <propertySection
        class="{pkg}.design.section.{name}Section"
        id="{pkg}.design.section.{name}Section"
        tab="tibco.bw.activity.property.tab.general">
    </propertySection>
  </propertySections>
</extension>
-->
""")


def _write_design_icons(
    *,
    proj: Path,
    lower: str,
) -> None:
    """Copy the example icons, or write minimal placeholders."""
    # copy icons from existing template if present? generate simple placeholders by reusing generator icons
    # Create minimal png icons by copying from the apiconnection example if available at runtime is not possible.
    # We'll generate via generator._generate_icons-like approach by writing a tiny valid PNG? Easier: copy from example in repo.
    for size in ("16", "48"):
        dest = proj / "icons" / f"obj{size}" / f"{lower}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        # try to reuse example icon if names match-ish else copy any existing
        src_icon = Path(__file__).resolve().parent.parent / "examples" / "sharedresource-apiconnection" / "design" / "icons" / f"obj{size}" / "apiconnection.png"
        if src_icon.exists():
            shutil.copyfile(src_icon, dest)
        else:
            # minimal 1x1 transparent png
            import base64, zlib, struct
            def _png(w,h):
                raw = b"".join(b"\x00" + b"\xff\x00\x00\xff"*w for _ in range(h))
                def chunk(t,d):
                    c=struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff); return c
                return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
            dest.write_bytes(_png(int(size), int(size)))


def _table_columns(cols: list[Field], col_meta: dict) -> tuple:
    """Collect column constants, creates and label/value/set cases."""
    col_consts = []
    col_creates = []
    col_label_cases = []
    col_value_cases = []
    col_set_cases = []
    editor_creates = []
    for i, cf in enumerate(cols):
        meta = col_meta.get(cf.name, {})
        col_label = str(meta.get('label') or _label(cf))
        col_width = int(meta.get('width', 150) or 150)
        editor = str(meta.get('editor', 'text')).lower()
        col_name = _literal(cf.name)
        col_consts.append(JavaField("String", f"COL_{col_name}", init=Lit(col_label),
                                    modifiers=("private", "static", "final")))
        col_creates.extend((
            Decl("org.eclipse.swt.widgets.TableColumn", f"c{i}",
                 New("org.eclipse.swt.widgets.TableColumn",
                     [Ref("table"), Ref("org.eclipse.swt.SWT.LEFT")])),
            CallStmt(Call(Ref(f"c{i}"), "setText", [Ref(f"COL_{col_name}")])),
            CallStmt(Call(Ref(f"c{i}"), "setWidth", [Lit(col_width)])),
        ))
        getter = ("is" if cf.type in ("boolean", "bool") else "get") + _cap(cf.name)
        setter = "set" + _cap(cf.name)
        getter_call = Call(Ref("item"), getter, [])
        column = BinOp(Ref("columnIndex"), "==", Lit(i))
        if cf.type in ("boolean", "bool"):
            col_label_cases.append(If(column, then=(
                Return(Call(Ref("String"), "valueOf", [getter_call])),)))
        else:
            col_label_cases.append(If(column, then=(
                Return(Ternary(BinOp(getter_call, "==", Lit(None)), Lit(""),
                               Call(Ref("String"), "valueOf", [getter_call]))),)))
        if editor == 'checkbox':
            col_value_cases.append(If(column, then=(
                Return(Call(Ref("Boolean"), "valueOf", [getter_call])),)))
            editor_creates.append(Assign(
                Ref(f"editors[{i}]"),
                New("org.eclipse.jface.viewers.CheckboxCellEditor", [Ref("table")])))
        elif cf.type in ("boolean", "bool"):
            col_value_cases.append(If(column, then=(
                Return(Call(Ref("Boolean"), "valueOf", [getter_call])),)))
        else:
            col_value_cases.append(If(column, then=(
                Return(Ternary(BinOp(getter_call, "==", Lit(None)), Lit(""),
                               Call(Ref("String"), "valueOf", [getter_call]))),)))
            editor_creates.append(Assign(
                Ref(f"editors[{i}]"),
                New("org.eclipse.jface.viewers.TextCellEditor", [Ref("table")])))
        if cf.type in ("int", "integer", "short", "long"):
            col_set_cases.append(If(column, then=(
                Try(body=(CallStmt(Call(Ref("item"), setter,
                                       [Call(Ref("Integer"), "parseInt", [Ref("value")])])),),
                    catches=(Catch("Exception e",
                                   (CallStmt(Call(Ref("item"), setter, [Lit(0)])),)),)),
            )))
        elif cf.type in ("boolean", "bool"):
            col_set_cases.append(If(column, then=(
                CallStmt(Call(Ref("item"), setter,
                              [Call(Ref("Boolean"), "parseBoolean", [Ref("value")])])),)))
        else:
            col_set_cases.append(If(column, then=(
                CallStmt(Call(Ref("item"), setter, [Ref("value")])),)))
    return col_consts, col_creates, col_label_cases, col_value_cases, col_set_cases, editor_creates


def _table_label_provider(item_class: str, col_label_cases: list) -> AnonClass:
    """Build the table label provider."""
    return AnonClass("ITableLabelProvider", members=(
        Method("org.eclipse.swt.graphics.Image", "getColumnImage",
               params=(Param("Object", "element"), Param("int", "columnIndex")),
               body=(Return(Lit(None)),),
               modifiers=("public",), annotations=("Override",)),
        Method("String", "getColumnText",
               params=(Param("Object", "element"), Param("int", "columnIndex")),
               body=(
                   If(Not(BinOp(Ref("element"), "instanceof", Ref(item_class))),
                      then=(Return(Lit("")),)),
                   Decl(item_class, "item", Cast(item_class, Ref("element"))),
                   *col_label_cases,
                   Return(Lit("")),
               ),
               modifiers=("public",), annotations=("Override",)),
        Method("void", "addListener",
               params=(Param("ILabelProviderListener", "listener"),),
               body=(), modifiers=("public",), annotations=("Override",)),
        Method("void", "dispose", body=(),
               modifiers=("public",), annotations=("Override",)),
        Method("boolean", "isLabelProperty",
               params=(Param("Object", "element"), Param("String", "property")),
               body=(Return(Lit(True)),),
               modifiers=("public",), annotations=("Override",)),
        Method("void", "removeListener",
               params=(Param("ILabelProviderListener", "listener"),),
               body=(), modifiers=("public",), annotations=("Override",)),
    ))


def _table_cell_modifier(item_class: str, col_value_cases: list) -> AnonClass:
    """Build the table cell modifier."""
    return AnonClass("ICellModifier", members=(
        Method("boolean", "canModify",
               params=(Param("Object", "element"), Param("String", "property")),
               body=(Return(Not(Call(None, "isReadOnly", []))),),
               modifiers=("public",), annotations=("Override",)),
        Method("Object", "getValue",
               params=(Param("Object", "element"), Param("String", "property")),
               body=(
                   If(Not(BinOp(Ref("element"), "instanceof", Ref(item_class))),
                      then=(Return(Lit("")),)),
                   Decl(item_class, "item", Cast(item_class, Ref("element"))),
                   ForC(Decl("int", "columnIndex", Lit(0)),
                        BinOp(Ref("columnIndex"), "<", Access(Ref("props"), "length")),
                        "columnIndex++",
                        body=(
                            If(Not(Call(Ref("props[columnIndex]"), "equals",
                                        [Ref("property")])),
                               then=(Raw("continue;"),)),
                            *col_value_cases,
                        )),
                   Return(Lit("")),
               ),
               modifiers=("public",), annotations=("Override",)),
        Method("void", "modify",
               params=(Param("Object", "element"), Param("String", "property"),
                       Param("Object", "value")),
               body=(
                   Decl("Object", "target", Ternary(
                       BinOp(Ref("element"), "instanceof",
                             Ref("org.eclipse.swt.widgets.Item")),
                       Call(Cast("org.eclipse.swt.widgets.Item", Ref("element")),
                            "getData", []),
                       Ref("element"))),
                   If(Not(BinOp(Ref("target"), "instanceof", Ref(item_class))),
                      then=(Return(),)),
                   Decl(item_class, "item", Cast(item_class, Ref("target"))),
                   Decl("String", "s", Ternary(BinOp(Ref("value"), "==", Lit(None)),
                                               Lit(""),
                                               Call(Ref("String"), "valueOf",
                                                    [Ref("value")]))),
                   ForC(Decl("int", "columnIndex", Lit(0)),
                        BinOp(Ref("columnIndex"), "<", Access(Ref("props"), "length")),
                        "columnIndex++",
                        body=(
                            If(Not(Call(Ref("props[columnIndex]"), "equals",
                                        [Ref("property")])),
                               then=(Raw("continue;"),)),
                            Decl("int", "idx", Ref("columnIndex"), final=True),
                            Decl("String", "val", Ref("s"), final=True),
                            Decl("org.eclipse.emf.transaction.TransactionalEditingDomain",
                                 "domain", Call(None, "getTransactionalEditingDomain", [])),
                            If(BinOp(Ref("domain"), "!=", Lit(None)),
                               then=(CallStmt(Call(
                                   Call(Ref("domain"), "getCommandStack", []), "execute",
                                   [AnonClass(
                                       "org.eclipse.emf.transaction.RecordingCommand",
                                       args=(Ref("domain"),),
                                       members=(Method(
                                           "void", "doExecute",
                                           body=(CallStmt(Call(None, "applyColumn",
                                                               [Ref("item"), Ref("idx"),
                                                                Ref("val")])),),
                                           modifiers=("protected",),
                                           annotations=("Override",)),))])),),
                               else_=(CallStmt(Call(None, "applyColumn",
                                                   [Ref("item"), Ref("idx"),
                                                    Ref("val")])),)),
                        )),
                   CallStmt(Call(Ref("viewer"), "refresh", [Ref("item"), Lit(True)])),
               ),
               modifiers=("public",), annotations=("Override",)),
    ))


def _table_create_method(
    *,
    cols: list[Field],
    col_creates: list,
    editor_creates: list,
    label_provider: AnonClass,
    cell_modifier: AnonClass,
    ncols: int,
) -> Method:
    """Build the table section `createChildControl` method."""
    def _selection_listener(action: str) -> AnonClass:
        return AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
            Method("void", "widgetSelected",
                   params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                   body=(CallStmt(Call(None, action, [])),),
                   modifiers=("public",), annotations=("Override",)),
        ))

    return Method(
        "void", "createChildControl",
        params=(Param("FormToolkit", "toolkit"), Param("Composite", "parent")),
        body=(
            Decl("org.eclipse.swt.widgets.Composite", "container",
                 Call(Ref("toolkit"), "createComposite", [Ref("parent")])),
            CallStmt(Call(Ref("container"), "setLayoutData",
                          [New("org.eclipse.swt.layout.GridData",
                               [Ref("org.eclipse.swt.SWT.FILL"),
                                Ref("org.eclipse.swt.SWT.FILL"), Lit(True), Lit(True)])])),
            CallStmt(Call(Ref("container"), "setLayout",
                          [New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
            Decl("Table", "table", Call(Ref("toolkit"), "createTable", [
                Ref("container"),
                BinOp(BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|",
                            Ref("org.eclipse.swt.SWT.FULL_SELECTION")),
                      "|", Ref("org.eclipse.swt.SWT.MULTI")),
            ])),
            CallStmt(Call(Ref("table"), "setHeaderVisible", [Lit(True)])),
            CallStmt(Call(Ref("table"), "setLinesVisible", [Lit(True)])),
            Decl("org.eclipse.swt.layout.GridData", "gd",
                 New("org.eclipse.swt.layout.GridData",
                     [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
                      Lit(True), Lit(True)])),
            Assign(Access(Ref("gd"), "heightHint"), Lit(160)),
            CallStmt(Call(Ref("table"), "setLayoutData", [Ref("gd")])),
            *col_creates,
            Assign(Ref("viewer"), New("TableViewer", [Ref("table")])),
            CallStmt(Call(Ref("viewer"), "setContentProvider",
                          [Call(Ref("ArrayContentProvider"), "getInstance", [])])),
            CallStmt(Call(Ref("viewer"), "setLabelProvider", [label_provider])),
            Decl("String[]", "props",
                 ArrayInit(tuple(Ref(f"COL_{_literal(cf.name)}") for cf in cols),
                           type="String"), final=True),
            CallStmt(Call(Ref("viewer"), "setColumnProperties", [Ref("props")])),
            Decl("org.eclipse.jface.viewers.CellEditor[]", "editors",
                 Ref(f"new org.eclipse.jface.viewers.CellEditor[{ncols}]")),
            *editor_creates,
            CallStmt(Call(Ref("viewer"), "setCellEditors", [Ref("editors")])),
            CallStmt(Call(Ref("viewer"), "setCellModifier", [cell_modifier])),
            Decl("org.eclipse.swt.widgets.Composite", "buttons",
                 Call(Ref("toolkit"), "createComposite", [Ref("container")])),
            CallStmt(Call(Ref("buttons"), "setLayoutData",
                          [New("org.eclipse.swt.layout.GridData",
                               [Ref("org.eclipse.swt.SWT.FILL"),
                                Ref("org.eclipse.swt.SWT.TOP"), Lit(False), Lit(False)])])),
            CallStmt(Call(Ref("buttons"), "setLayout",
                          [New("org.eclipse.swt.layout.GridLayout", [Lit(1), Lit(True)])])),
            Decl("org.eclipse.swt.widgets.Button", "add",
                 Call(Ref("toolkit"), "createButton",
                      [Ref("buttons"), Lit("Add"), Ref("org.eclipse.swt.SWT.PUSH")])),
            CallStmt(Call(Ref("add"), "setLayoutData",
                          [New("org.eclipse.swt.layout.GridData",
                               [Ref("org.eclipse.swt.SWT.FILL"),
                                Ref("org.eclipse.swt.SWT.TOP"), Lit(False), Lit(False)])])),
            CallStmt(Call(Ref("add"), "addSelectionListener",
                          [_selection_listener("addRow")])),
            Decl("org.eclipse.swt.widgets.Button", "remove",
                 Call(Ref("toolkit"), "createButton",
                      [Ref("buttons"), Lit("Remove"), Ref("org.eclipse.swt.SWT.PUSH")])),
            CallStmt(Call(Ref("remove"), "setLayoutData",
                          [New("org.eclipse.swt.layout.GridData",
                               [Ref("org.eclipse.swt.SWT.FILL"),
                                Ref("org.eclipse.swt.SWT.TOP"), Lit(False), Lit(False)])])),
            CallStmt(Call(Ref("remove"), "addSelectionListener",
                          [_selection_listener("removeSelected")])),
        ),
        modifiers=("protected",), annotations=("Override",))


def _table_row_methods(
    af: Field,
    *,
    name: str,
    lower: str,
    item_class: str,
) -> tuple:
    """Build the add-row, remove-selected and init-bindings methods."""
    containment = f"get{_cap(af.name)}"
    add_row_method = Method(
        "void", "addRow", body=(
            Decl("Object", "input", Call(None, "getInput", [])),
            If(Not(BinOp(Ref("input"), "instanceof", Ref(name))), then=(Return(),)),
            Decl(name, "model", Cast(name, Ref("input")), final=True),
            Decl(item_class, "row",
                 Call(Ref(f"{_cap(lower)}Factory.eINSTANCE"), f"create{item_class}", []),
                 final=True),
            Decl("org.eclipse.emf.transaction.TransactionalEditingDomain", "domain",
                 Call(None, "getTransactionalEditingDomain", [])),
            If(BinOp(Ref("domain"), "!=", Lit(None)),
               then=(CallStmt(Call(
                   Call(Ref("domain"), "getCommandStack", []), "execute",
                   [AnonClass("org.eclipse.emf.transaction.RecordingCommand",
                              args=(Ref("domain"),),
                              members=(Method(
                                  "void", "doExecute",
                                  body=(CallStmt(Call(Call(Ref("model"), containment, []),
                                                     "add", [Ref("row")])),),
                                  modifiers=("protected",),
                                  annotations=("Override",)),))])),),
               else_=(CallStmt(Call(Call(Ref("model"), containment, []),
                                   "add", [Ref("row")])),)),
            CallStmt(Call(Ref("viewer"), "refresh", [])),
        ), modifiers=("private",))

    remove_method = Method(
        "void", "removeSelected", body=(
            Decl("Object", "input", Call(None, "getInput", [])),
            If(Not(BinOp(Ref("input"), "instanceof", Ref(name))), then=(Return(),)),
            Decl(name, "model", Cast(name, Ref("input")), final=True),
            Decl("org.eclipse.jface.viewers.IStructuredSelection", "sel",
                 Call(Ref("viewer"), "getStructuredSelection", [])),
            If(BinOp(BinOp(Ref("sel"), "==", Lit(None)), "||",
                     Call(Ref("sel"), "isEmpty", [])), then=(Return(),)),
            Decl("java.util.List<?>", "selected", Call(Ref("sel"), "toList", []), final=True),
            Decl("org.eclipse.emf.transaction.TransactionalEditingDomain", "domain",
                 Call(None, "getTransactionalEditingDomain", [])),
            If(BinOp(Ref("domain"), "!=", Lit(None)),
               then=(CallStmt(Call(
                   Call(Ref("domain"), "getCommandStack", []), "execute",
                   [AnonClass("org.eclipse.emf.transaction.RecordingCommand",
                              args=(Ref("domain"),),
                              members=(Method(
                                  "void", "doExecute",
                                  body=(CallStmt(Call(Call(Ref("model"), containment, []),
                                                     "removeAll", [Ref("selected")])),),
                                  modifiers=("protected",),
                                  annotations=("Override",)),))])),),
               else_=(CallStmt(Call(Call(Ref("model"), containment, []),
                                   "removeAll", [Ref("selected")])),)),
            CallStmt(Call(Ref("viewer"), "refresh", [])),
        ), modifiers=("private",))

    init_bindings_method = Method(
        "void", "initBindings", body=(
            Decl("Object", "input", Call(None, "getInput", [])),
            If(BinOp(Ref("input"), "instanceof", Ref(name)),
               then=(CallStmt(Call(Ref("viewer"), "setInput",
                                   [Call(Cast(name, Ref("input")), containment, [])])),)),
        ),
        modifiers=("protected",), annotations=("Override",))
    return add_row_method, remove_method, init_bindings_method


def _write_table_section(
    af: Field,
    *,
    name: str,
    lower: str,
    pkg: str,
    section_pkg: str,
    section_dir: Path,
) -> str:
    """Write one array-of-objects table section and return its class name."""
    ts_name = f"{name}{_cap(af.name)}Section"
    item_class = name + _cap(af.name) + "Entry"
    cols = af.fields
    col_meta = {str(c.get('name')): c for c in (getattr(af, 'columns', None) or []) if isinstance(c, dict)}
    col_consts, col_creates, col_label_cases, col_value_cases, col_set_cases, editor_creates = _table_columns(cols, col_meta)
    ncols = len(cols)

    label_provider = _table_label_provider(item_class, col_label_cases)
    cell_modifier = _table_cell_modifier(item_class, col_value_cases)

    create_method = _table_create_method(
        cols=cols,
        col_creates=col_creates,
        editor_creates=editor_creates,
        label_provider=label_provider,
        cell_modifier=cell_modifier,
        ncols=ncols,
    )

    add_row_method, remove_method, init_bindings_method = _table_row_methods(
        af,
        name=name,
        lower=lower,
        item_class=item_class,
    )

    _write(section_dir / f"{ts_name}.java", JavaFile(
        package=section_pkg,
        imports=(
            "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection",
            "org.eclipse.ui.forms.widgets.FormToolkit",
            "org.eclipse.swt.widgets.Composite",
            "org.eclipse.swt.widgets.Table",
            "org.eclipse.jface.viewers.*",
            f"{pkg}.{lower}.{name}",
            f"{pkg}.{lower}.{_cap(lower)}Factory",
            f"{pkg}.{lower}.{_cap(lower)}Package",
            f"{pkg}.{lower}.{item_class}",
        ),
        auto_imports=False,
        types=(JavaClass(ts_name, modifiers=("public",),
                         extends="AbstractBWSharedResourceSection",
                         members=(
                             *col_consts,
                             JavaField("TableViewer", "viewer", modifiers=("private",)),
                             Method("String", "getSectionHeaderLabel",
                                    body=(Return(Lit(getattr(af, 'label', None)
                                                     or _cap(af.name))),),
                                    modifiers=("public",), annotations=("Override",)),
                             create_method,
                             Method("void", "applyColumn",
                                    params=(Param(item_class, "item"),
                                            Param("int", "columnIndex"),
                                            Param("String", "value")),
                                    body=tuple(col_set_cases), modifiers=("private",)),
                             add_row_method,
                             remove_method,
                             init_bindings_method,
                         )),),
    ).render())

    return ts_name


def _scalar_group_prefix(f: Field, declared_groups: set) -> tuple:
    """Return the group-section prefix statements and parent composite for a field."""
    group_prefix = []
    create_parent = 'parent'
    _group = getattr(f, 'group', None)
    if _group:
        _gname = str(_group.get('name') or 'group')
        _gvar = 'group' + _cap(re.sub(r'[^A-Za-z0-9]+', '', _gname))
        if _gvar not in declared_groups:
            declared_groups.add(_gvar)
            _glabel = str(_group.get('label') or _gname)
            section_style = Ref("org.eclipse.ui.forms.widgets.Section.TWISTIE"
                                " | org.eclipse.ui.forms.widgets.Section.TITLE_BAR")
            if not _group.get('collapsed'):
                section_style = BinOp(section_style, "|",
                                      Ref("org.eclipse.ui.forms.widgets.Section.EXPANDED"))
            group_prefix.append(_jstmt(
                Decl("org.eclipse.ui.forms.widgets.Section", f"{_gvar}Section",
                     Call(Ref("toolkit"), "createSection", [Ref("parent"), section_style])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setText", [Lit(_glabel)])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setLayoutData",
                              [New("org.eclipse.swt.layout.GridData",
                                   [Ref("org.eclipse.swt.SWT.FILL"),
                                    Ref("org.eclipse.swt.SWT.FILL"),
                                    Lit(True), Lit(False), Lit(2), Lit(1)])])),
                Decl("org.eclipse.swt.widgets.Composite", f"{_gvar}Composite",
                     Call(Ref("toolkit"), "createComposite", [Ref(f"{_gvar}Section")])),
                CallStmt(Call(Ref(f"{_gvar}Composite"), "setLayout",
                              [New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setClient", [Ref(f"{_gvar}Composite")])),
            ))
        create_parent = _gvar + 'Composite'
    return group_prefix, create_parent


def _scalar_field_boolean(fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a boolean field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createAttributeBindingCheckButton", [Ref(f"{fname}Row"), Lit(label), Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Row"
    return ro_target


def _scalar_field_int(f: Field, fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for an integer field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createAttributeBindingSpinner", [Ref(f"{fname}Row"), Lit(label), Lit(tooltip), Lit("")]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    _val = getattr(f, 'validation', None) or {}
    _min, _max = _val.get('min'), _val.get('max')
    if _min is not None or _max is not None:
        try:
            _min_i = int(_min) if _min is not None else None
            _max_i = int(_max) if _max is not None else None
        except (TypeError, ValueError):
            _min_i = _max_i = None
        if _min_i is not None or _max_i is not None:
            _body = [Decl("org.eclipse.swt.widgets.Spinner", "_spinner",
                          Cast("org.eclipse.swt.widgets.Spinner",
                               Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)])))]
            if _min_i is not None:
                _body.append(CallStmt(Call(Ref("_spinner"), "setMinimum", [Lit(_min_i)])))
            if _max_i is not None:
                _body.append(CallStmt(Call(Ref("_spinner"), "setMaximum", [Lit(_max_i)])))
            field_binds.append(_jstmt(
                If(BinOp(Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]),
                         "instanceof", Ref("org.eclipse.swt.widgets.Spinner")),
                   then=tuple(_body)),
            ))
    ro_target = fname + "Row"
    return ro_target


def _scalar_field_resource(f: Field, fname: str, label: str, tooltip: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a resource-reference field; return its read-only target."""
    rtype = str(getattr(f, 'resource_type'))
    if rtype.startswith('{') and '}' in rtype:
        ns_r, local_r = rtype[1:].split('}', 1)
        prefix_r = ns_r.rstrip('/').split('/')[-1].lower() if '/' in ns_r else local_r.lower()
    else:
        ns_r, local_r, prefix_r = rtype, rtype, rtype.lower()
    qn_name = fname.upper() + '_QNAME'
    field_decls.append(_jfield("javax.xml.namespace.QName", qn_name, init=New("javax.xml.namespace.QName", [Lit(ns_r), Lit(local_r), Lit(prefix_r)]), modifiers=("protected", "static", "final")))
    prefix_name = _cap(fname)
    extension = (getattr(f, 'resource_file_extension', '')
                 or local_r[:1].lower() + local_r[1:] + 'Resource')
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    if getattr(f, 'resource_viewer', 'resource') == 'identity':
        field_decls.append(_jfield("com.tibco.bw.sharedresource.common.design.viewer.IdentityReferenceViewer", f"{fname}Viewer"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)])),
            CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])])),
            Assign(Ref(f"{fname}Viewer"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createIdentityReferenceViewer", [Ref("toolkit"), Ref(f"{fname}Row"), Lit(label), Lit(tooltip), Ref(qn_name), Lit(extension)])),
        ))
        field_binds.append(_jstmt(CallStmt(Call(None, "bindIndentityReference", [Ref(f"{fname}Viewer"), Ref(qn_name)]))))
        ro_target = fname + "Row"
    else:
        field_decls.append(_jfield("org.eclipse.ui.forms.widgets.ImageHyperlink", f"{fname}Link"))
        field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Control"))
        field_decls.append(_jfield("com.tibco.bw.sharedresource.common.design.viewer.BWResourceReferenceViewer", f"{fname}Viewer"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)])),
            CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])])),
            Assign(Ref(f"{fname}Link"), Call(Ref("toolkit"), "createImageHyperlink", [Ref(f"{fname}Row"), Ref("org.eclipse.swt.SWT.NONE")])),
            CallStmt(Call(Ref(f"{fname}Link"), "setText", [Lit(label)])),
            CallStmt(Call(Ref(f"{fname}Link"), "setToolTipText", [Lit(tooltip)])),
            Assign(Ref(f"{fname}Control"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref(f"{fname}Row"), Lit(2)])),
            Assign(Ref(f"{fname}Viewer"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createBWResourceReferenceViewer", [Ref("toolkit"), Ref(f"{fname}Control"), Ref(f"{fname}Link"), Lit(prefix_name), Ref(qn_name), Lit(extension)])),
        ))
        field_binds.append(_jstmt(CallStmt(Call(None, "bindBWNamedResourceReference", [Ref(f"{fname}Viewer"), Lit(prefix_name)]))))
        ro_target = fname + "Row"
    return ro_target


def _scalar_field_keyvalue(fname: str, literal: str, label: str, tooltip: str, *, field_decls: list, field_creates: list, field_binds: list, extra_methods: list) -> str:
    """Append declarations/creates/binds for a key/value field; return its read-only target."""
    _d, _c, _b, _m = _keyvalue_fragments(fname, literal, label, tooltip)
    field_decls.append(_d)
    field_creates.append(_c)
    field_binds.append(_b)
    extra_methods.extend(_m)
    ro_target = fname + "Cell"
    return ro_target


def _scalar_field_enum(f: Field, fname: str, label: str, tooltip: str, literal: str, modprop: bool, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for an enum field; return its read-only target."""
    enum_vals = list(getattr(f, 'enum', []) or [])
    if modprop:
        field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Cell"))
        field_decls.append(_jfield("org.eclipse.swt.custom.CCombo", f"{fname}Combo"))
        field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
            Assign(Ref(f"{fname}Cell"), New("org.eclipse.swt.widgets.Composite", [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")])),
            Decl("org.eclipse.swt.layout.GridLayout", f"{fname}CellLayout", New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])),
            Assign(Access(Ref(f"{fname}CellLayout"), "marginWidth"), Lit(0)),
            Assign(Access(Ref(f"{fname}CellLayout"), "marginHeight"), Lit(0)),
            Assign(Access(Ref(f"{fname}CellLayout"), "horizontalSpacing"), Lit(0)),
            CallStmt(Call(Ref(f"{fname}Cell"), "setLayout", [Ref(f"{fname}CellLayout")])),
            CallStmt(Call(Ref(f"{fname}Cell"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
            Assign(Ref(f"{fname}Combo"), New("org.eclipse.swt.custom.CCombo", [Ref(f"{fname}Cell"), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|", Ref("org.eclipse.swt.SWT.READ_ONLY"))])),
            CallStmt(Call(Ref(f"{fname}Combo"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        ))
        for ev in enum_vals:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "add", [Lit(str(ev))]))))
        if tooltip:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "setToolTipText", [Lit(tooltip)]))))
        field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("BWFieldFactory.getInstance()"), "createSRAttributeBindingField", [Ref(f"{fname}Cell"), Ref(f"{fname}Combo"), Ref("com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE"), Ref(f"{fname}Label")]))))
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}BindingField"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.LEFT"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(False), Lit(False)])]))))
        field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
        ro_target = fname + "Cell"
    else:
        field_decls.append(_jfield("org.eclipse.swt.custom.CCombo", f"{fname}Combo"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
            Assign(Ref(f"{fname}Combo"), New("org.eclipse.swt.custom.CCombo", [Ref("parent"), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|", Ref("org.eclipse.swt.SWT.READ_ONLY"))])),
            CallStmt(Call(Ref(f"{fname}Combo"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        ))
        for ev in enum_vals:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "add", [Lit(str(ev))]))))
        if tooltip:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "setToolTipText", [Lit(tooltip)]))))
        field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}Combo"), Ref("getInput()"), Ref(literal)]))))
        ro_target = fname + "Combo"
    return ro_target


def _scalar_field_file(fname: str, label: str, tooltip: str, literal: str, modprop: bool, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a file field; return its read-only target."""
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Cell"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Text", f"{fname}Text"))
    if modprop:
        field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_creates.append(_jstmt(
        Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
        Assign(Ref(f"{fname}Cell"), New("org.eclipse.swt.widgets.Composite", [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")])),
        Decl("org.eclipse.swt.layout.GridLayout", f"{fname}CellLayout", New("org.eclipse.swt.layout.GridLayout", [Lit(3 if modprop else 2), Lit(False)])),
        Assign(Access(Ref(f"{fname}CellLayout"), "marginWidth"), Lit(0)),
        Assign(Access(Ref(f"{fname}CellLayout"), "marginHeight"), Lit(0)),
        Assign(Access(Ref(f"{fname}CellLayout"), "horizontalSpacing"), Lit(4)),
        CallStmt(Call(Ref(f"{fname}Cell"), "setLayout", [Ref(f"{fname}CellLayout")])),
        CallStmt(Call(Ref(f"{fname}Cell"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        Assign(Ref(f"{fname}Text"), New("org.eclipse.swt.widgets.Text", [Ref(f"{fname}Cell"), Ref("org.eclipse.swt.SWT.BORDER")])),
        CallStmt(Call(Ref(f"{fname}Text"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
    ))
    if modprop:
        field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("BWFieldFactory.getInstance()"), "createSRAttributeBindingField", [Ref(f"{fname}Cell"), Ref(f"{fname}Text"), Ref("com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE"), Ref(f"{fname}Label")]))))
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}BindingField"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.LEFT"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(False), Lit(False)])]))))
    field_creates.append(_jstmt(
        Decl("org.eclipse.swt.widgets.Button", f"{fname}Browse",
             Call(Ref("toolkit"), "createButton",
                  [Ref(f"{fname}Cell"), Lit("Browse..."), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{fname}Browse"), "addSelectionListener", [AnonClass(
            "org.eclipse.swt.events.SelectionAdapter",
            members=(Method(
                "void", "widgetSelected",
                params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                body=(
                    Decl("org.eclipse.swt.widgets.FileDialog", "dlg",
                         New("org.eclipse.swt.widgets.FileDialog",
                             [Call(Ref("parent"), "getShell", []),
                              Ref("org.eclipse.swt.SWT.OPEN")])),
                    Decl("String", "p", Call(Ref("dlg"), "open", [])),
                    If(BinOp(Ref("p"), "!=", Lit(None)),
                       then=(CallStmt(Call(Ref(f"{fname}Text"), "setText",
                                           [Ref("p")])),)),
                ),
                modifiers=("public",), annotations=("Override",)),),
        )])),
    ))
    if tooltip:
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Text"), "setToolTipText", [Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}{'BindingField' if modprop else 'Text'}"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Cell"
    return ro_target


def _scalar_field_text(f: Field, fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a plain text field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    helper = 'createAttributeBindingPasswordText' if f.type == 'password' else 'createAttributeBindingText'
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), helper, [Ref(f"{fname}Row"), Lit(label), Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Row"
    _val = getattr(f, 'validation', None) or {}
    if _val.get('regex'):
        _controls = Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)])
        field_binds.append(_jstmt(
            If(BinOp(_controls, "instanceof", Ref("org.eclipse.swt.widgets.Text")),
               then=(
                   Decl("org.eclipse.swt.widgets.Text", f"{fname}Text",
                        Cast("org.eclipse.swt.widgets.Text", _controls), final=True),
                   CallStmt(Call(Ref(f"{fname}Text"), "addListener", [
                       Ref("org.eclipse.swt.SWT.Modify"),
                       AnonClass("org.eclipse.swt.widgets.Listener", members=(
                           Method(
                               "void", "handleEvent",
                               params=(Param("org.eclipse.swt.widgets.Event", "e"),),
                               body=(
                                   Decl("String", "_v",
                                        Call(Ref(f"{fname}Text"), "getText", [])),
                                   Decl("boolean", "_ok", BinOp(
                                       Call(Ref("_v"), "isEmpty", []), "||",
                                       Call(Ref("_v"), "matches",
                                            [Lit(str(_val['regex']))]))),
                                   CallStmt(Call(Ref(f"{fname}Text"),
                                                 "setToolTipText",
                                                 [Ternary(Ref("_ok"), Lit(""),
                                                          Lit(str(_val.get('message', 'Invalid value'))))])),
                               ),
                               modifiers=("public",), annotations=("Override",)),),
                   )])),
               )),
        ))
    if getattr(f, 'placeholder', ''):
        _text_control = Cast("org.eclipse.swt.widgets.Text",
                             Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]))
        field_creates.append(_jstmt(
            If(BinOp(Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]),
                     "instanceof", Ref("org.eclipse.swt.widgets.Text")),
               then=(CallStmt(Call(_text_control, "setMessage", [Lit(f.placeholder)])),)),
        ))
    return ro_target


def _scalar_field(
    f: Field,
    *,
    name: str,
    lower: str,
    needs_enable_helper: bool,
    field_decls: list,
    field_creates: list,
    field_binds: list,
    extra_methods: list,
    declared_groups: set,
) -> bool:
    """Build one field and return whether the enable helper is needed."""
    fname = f.name
    label = _label(f)
    tooltip = str(getattr(f, "tooltip", "") or "").strip()
    feature_accessor = f"get{name}_{_cap(fname)}"
    literal = f"{_cap(lower)}Package.eINSTANCE.{feature_accessor}()"
    modprop = bool(getattr(f, "module_property", True))
    ro_target = None
    create_start = len(field_creates)
    group_prefix, create_parent = _scalar_group_prefix(f, declared_groups)
    field_decls.append(_jfield("org.eclipse.swt.widgets.Label", f"{fname}Label"))
    if f.type in ("boolean", "bool"):
        ro_target = _scalar_field_boolean(fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif f.type in ("int", "integer", "short", "long"):
        ro_target = _scalar_field_int(f, fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif getattr(f, 'resource_type', None):
        ro_target = _scalar_field_resource(f, fname, label, tooltip, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif getattr(f, 'control', None) == 'keyvalue':
        ro_target = _scalar_field_keyvalue(fname, literal, label, tooltip, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds, extra_methods=extra_methods)
    elif getattr(f, 'enum', None) and f.type == 'string':
        ro_target = _scalar_field_enum(f, fname, label, tooltip, literal, modprop, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif f.type == 'file' or getattr(f, 'control', None) == 'file':
        ro_target = _scalar_field_file(fname, label, tooltip, literal, modprop, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    else:
        ro_target = _scalar_field_text(f, fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    # read-only controls are disabled after creation (value still binds and saves)
    if getattr(f, 'read_only', False) and ro_target:
        field_binds.append(_jstmt(CallStmt(Call(None, "setEnabledRecursive", [Ref(ro_target), Lit(False)]))))
        needs_enable_helper = True
    if group_prefix:
        field_creates[create_start:create_start] = group_prefix
    if create_parent != 'parent':
        for _i in range(create_start + len(group_prefix), len(field_creates)):
            field_creates[_i] = re.sub(r'\bparent\b', create_parent, field_creates[_i])
    return needs_enable_helper


def _scalar_rule_control(rule, fields_in_group: list[Field]):
    """Resolve the listen/read expressions for a rule controller field."""
    ctrl = rule.field
    read_expr = None
    listen_expr = None
    listen_kind = None  # selection | modify
    for ff in fields_in_group:
        if ff.name != ctrl:
            continue
        controls = Call(Ref(f"{ff.name}BindingField.getControls()"), "get", [Lit(0)])
        if getattr(ff, 'enum', None) and ff.type == 'string':
            listen_expr = Ref(ff.name + 'Combo')
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif ff.type in ('boolean', 'bool'):
            listen_expr = Cast('org.eclipse.swt.widgets.Button', controls)
            read_expr = Call(listen_expr, 'getSelection', [])
            listen_kind = 'selection'
        elif ff.type in ('int', 'integer', 'short', 'long'):
            listen_expr = Cast('org.eclipse.swt.widgets.Spinner', controls)
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif getattr(ff, 'control', None) == 'file':
            listen_expr = Ref(ff.name + 'Text')
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif getattr(ff, 'resource_type', None) or getattr(ff, 'control', None) == 'keyvalue':
            break  # cannot read this control's value reliably
        else:
            listen_expr = Cast('org.eclipse.swt.widgets.Text', controls)
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        break
    return listen_expr, read_expr, listen_kind


def _scalar_rule_condition(rule, read_expr, listen_kind):
    """Build the combined rule condition, or None when the rule has none."""
    conds = []
    if listen_kind == 'selection':
        if rule.equals is not None:
            conds.append(read_expr if str(rule.equals).lower() == 'true' else Not(read_expr))
        if rule.not_equals is not None:
            conds.append(Not(read_expr) if str(rule.not_equals).lower() == 'true' else read_expr)
    else:
        if rule.equals is not None:
            conds.append(Call(Lit(rule.equals), 'equals', [read_expr]))
        if rule.not_equals is not None:
            conds.append(Not(Call(Lit(rule.not_equals), 'equals', [read_expr])))
        if rule.in_values:
            conds.append(Call(Call(Ref('java.util.Arrays'), 'asList',
                                   [Lit(v) for v in rule.in_values]),
                              'contains', [read_expr]))
    if not conds:
        return None
    cond = conds[0]
    for extra in conds[1:]:
        cond = BinOp(cond, '&&', extra)
    return cond


def _scalar_rule_update(
    f: Field,
    mode: str,
    rule,
    local: str,
    fields_in_group: list[Field],
    *,
    vis_updates: list,
    controller_widgets: set,
) -> None:
    """Append the visibility/enablement update for one declared rule."""
    listen_expr, read_expr, listen_kind = _scalar_rule_control(rule, fields_in_group)
    if read_expr is None:
        return
    listen_text = listen_expr.render()
    if isinstance(listen_expr, (Cast, BinOp, Ternary)):
        listen_text = f"({listen_text})"
    controller_widgets.add((listen_text, listen_kind))
    if getattr(f, 'control', None) == 'keyvalue':
        return
    if getattr(f,'resource_type',None):
        target = f.name + 'Field.getViewer().getControl()'
    elif getattr(f,'enum',None) and f.type=='string':
        target = f.name + 'Combo'
    elif getattr(f,'control',None) == 'file':
        target = f.name + 'Cell'
    else:
        target = f.name + 'Row'
    cond = _scalar_rule_condition(rule, read_expr, listen_kind)
    if cond is None:
        return
    # for module-prop fields wrapped in a cell, hide the whole cell composite
    is_helper = (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool')
                 and not getattr(f, 'resource_type', None)
                 and not getattr(f, 'enum', None) and not getattr(f, 'control', None) == 'file')
    is_modprop_cell = (not is_helper) and (
        (f.type in ('string','password','int','integer','short','long','boolean','bool','file') and getattr(f,'module_property',True) and not getattr(f,'resource_type',None))
        or (getattr(f,'enum',None) and f.type == 'string' and getattr(f,'module_property',True))
        or (f.type == 'file')
    )
    if is_helper:
        ctrl_to_hide = f.name + 'Row'
    elif is_modprop_cell:
        ctrl_to_hide = f.name + 'Cell'
    elif getattr(f,'resource_type',None):
        ctrl_to_hide = f.name + 'Row'
    else:
        ctrl_to_hide = target
    if mode == 'required':
        _req_label = _label(f)
        label_expr = (f.name + 'BindingField.getFieldLabel()' if is_helper
                      else f.name + 'Link' if getattr(f, 'resource_type', None)
                      else f.name + 'Label')
        vis_updates.append(Block((
            Decl("boolean", local, cond),
            If(BinOp(Ref(label_expr), "!=", Lit(None)),
               then=(CallStmt(Call(Ref(label_expr), "setText",
                                  [Ternary(Ref(local), Lit(f"{_req_label} *"), Lit(_req_label))])),)),
        )))
    elif mode == 'enabled':
        vis_updates.append(Block((
            Decl("boolean", local, cond),
            If(BinOp(Ref(ctrl_to_hide), "!=", Lit(None)),
               then=(CallStmt(Call(None, "setEnabledRecursive",
                                  [Ref(ctrl_to_hide), Ref(local)])),)),
        )))
    else:
        _label_ctrl = (f.name + 'BindingField.getFieldLabel()' if is_helper
                       else f.name + 'Label')
        _target_ctrl = Cast("org.eclipse.swt.widgets.Control", Ref(ctrl_to_hide))
        vis_updates.append(Block((
            Decl("boolean", local, cond),
            If(BinOp(Ref(_label_ctrl), "!=", Lit(None)),
               then=(
                   CallStmt(Call(Ref(_label_ctrl), "setVisible", [Ref(local)])),
                   If(BinOp(Call(Ref(_label_ctrl), "getLayoutData", []), "instanceof",
                            Ref("org.eclipse.swt.layout.GridData")),
                      then=(Assign(Access(Cast("org.eclipse.swt.layout.GridData",
                                               Call(Ref(_label_ctrl), "getLayoutData", [])),
                                          "exclude"),
                                   Not(Ref(local))),)),
               )),
            If(BinOp(Ref(ctrl_to_hide), "!=", Lit(None)),
               then=(
                   CallStmt(Call(_target_ctrl, "setVisible", [Ref(local)])),
                   CallStmt(Call(_target_ctrl, "setEnabled", [Ref(local)])),
                   If(BinOp(Call(_target_ctrl, "getLayoutData", []), "instanceof",
                            Ref("org.eclipse.swt.layout.GridData")),
                      then=(Assign(Access(Cast("org.eclipse.swt.layout.GridData",
                                               Call(_target_ctrl, "getLayoutData", [])),
                                          "exclude"),
                                   Not(Ref(local))),)),
               )),
        )))


def _scalar_rules(fields_in_group: list[Field]) -> tuple:
    """Collect declared rules and build their visibility/enablement updates."""
    # visibility/enablement rules: every declared rule applies independently.
    # visibleWhen toggles visibility + layout exclusion, enabledWhen toggles
    # enablement recursively and requiredWhen toggles the " *" label marker.
    # A hidden field still gets its enabled/required updates: they are
    # harmless while invisible and the state is already correct when the
    # field becomes visible again.
    vis_updates = []
    controller_widgets = set()
    rules_to_apply = []
    for f in fields_in_group:
        declared = []
        for mode, attr in (
            ('visible', 'visible_when'),
            ('enabled', 'enabled_when'),
            ('required', 'required_when'),
        ):
            rule = getattr(f, attr, None)
            if rule:
                declared.append((mode, rule))
        for mode, rule in declared:
            # Single-rule fields keep the original `_v` local; combined
            # rules get distinct names so no block can shadow another.
            local = '_v' if len(declared) == 1 else {
                'visible': '_vis', 'enabled': '_en', 'required': '_req'}[mode]
            rules_to_apply.append((f, mode, rule, local))
    for f, mode, rule, local in rules_to_apply:
        _scalar_rule_update(f, mode, rule, local, fields_in_group, vis_updates=vis_updates, controller_widgets=controller_widgets)
    return vis_updates, controller_widgets


def _scalar_visibility(vis_updates: list, controller_widgets: set) -> tuple:
    """Build the visibility methods, hook and controller listeners."""
    vis_methods = []
    vis_hook = None
    vis_listeners = []
    if vis_updates:
        # layout refresh omitted (section API differs across BW versions)
        vis_methods.append(Method(
            "void", "updateVisibility",
            body=(*vis_updates, CallStmt(Call(None, "refreshLayout", []))),
            modifiers=("private",)))
        vis_methods.append(Method(
            "void", "refreshLayout",
            body=(
                If(BinOp(BinOp(Ref("parentComposite"), "==", Lit(None)), "||",
                         Call(Ref("parentComposite"), "isDisposed", [])),
                   then=(Return(),)),
                Decl("org.eclipse.swt.widgets.Composite", "_c", Ref("parentComposite")),
                While(BinOp(Call(Ref("_c"), "getParent", []), "instanceof",
                            Ref("org.eclipse.swt.widgets.Composite")),
                      body=(Assign(Ref("_c"), Cast("org.eclipse.swt.widgets.Composite",
                                                  Call(Ref("_c"), "getParent", []))),)),
                CallStmt(Call(Ref("_c"), "layout", [Lit(True), Lit(True)])),
            ),
            modifiers=("private",)))
        vis_hook = CallStmt(Call(None, "updateVisibility", []))
        for cw, kind in sorted(controller_widgets):
            selection_listener = Method(
                "void", "widgetSelected",
                params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                body=(CallStmt(Call(None, "updateVisibility", [])),),
                modifiers=("public",), annotations=("Override",))
            if kind == 'selection':
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addSelectionListener",
                                       [AnonClass("org.eclipse.swt.events.SelectionAdapter",
                                                  members=(selection_listener,))])),)))
            else:
                modify_listener = Method(
                    "void", "modifyText",
                    params=(Param("org.eclipse.swt.events.ModifyEvent", "e"),),
                    body=(CallStmt(Call(None, "updateVisibility", [])),),
                    modifiers=("public",), annotations=("Override",))
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addModifyListener",
                                       [AnonClass("org.eclipse.swt.events.ModifyListener",
                                                  members=(modify_listener,))])),)))
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addSelectionListener",
                                       [AnonClass("org.eclipse.swt.events.SelectionAdapter",
                                                  members=(selection_listener,))])),)))
    return vis_methods, vis_hook, vis_listeners


def _scalar_enable_helper(fields_in_group: list[Field], needs_enable_helper: bool, extra_methods: list) -> bool:
    """Append the recursive enable helper when needed; return whether it is needed."""
    if any(getattr(f, 'enabled_when', None) for f in fields_in_group):
        needs_enable_helper = True
    if needs_enable_helper:
        extra_methods.append(Method(
            "void", "setEnabledRecursive",
            params=(Param("org.eclipse.swt.widgets.Control", "_c"),
                    Param("boolean", "_enabled")),
            body=(
                If(BinOp(BinOp(Ref("_c"), "==", Lit(None)), "||",
                         Call(Ref("_c"), "isDisposed", [])),
                   then=(Return(),)),
                CallStmt(Call(Ref("_c"), "setEnabled", [Ref("_enabled")])),
                If(BinOp(Ref("_c"), "instanceof", Ref("org.eclipse.swt.widgets.Composite")),
                   then=(For(Decl("org.eclipse.swt.widgets.Control", "_child"),
                             Call(Cast("org.eclipse.swt.widgets.Composite", Ref("_c")),
                                  "getChildren", []),
                             body=(CallStmt(Call(None, "setEnabledRecursive",
                                                 [Ref("_child"), Ref("_enabled")])),)),)),
            ),
            modifiers=("private", "static")))
    return needs_enable_helper


def _scalar_value_maps(fields_in_group: list[Field], *, name: str, lower: str, field_binds: list) -> None:
    """Append value-map listeners to the field bindings."""
    # value maps: changing one field updates another (e.g. scheme -> port)
    for f in fields_in_group:
        vmap = getattr(f, 'value_map', None)
        if not isinstance(vmap, dict):
            continue
        controller = next((x for x in fields_in_group if x.name == vmap.get('field')), None)
        if controller is None:
            continue
        if getattr(controller, 'enum', None) and controller.type == 'string':
            ctrl = f"{controller.name}Combo"
        else:
            ctrl = f"{controller.name}BindingField.getControls().get(0)"
        if f.type in ('int', 'integer', 'short', 'long'):
            target = Cast("org.eclipse.swt.widgets.Spinner",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setSelection"
        elif f.type in ('boolean', 'bool'):
            target = Cast("org.eclipse.swt.widgets.Button",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setSelection"
        else:
            target = Cast("org.eclipse.swt.widgets.Text",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setText"
        target_literal = f"{_cap(lower)}Package.eINSTANCE.get{name}_{_cap(f.name)}()"
        map_cases = []
        for key, value in (vmap.get('values') or {}).items():
            if f.type in ('int', 'integer', 'short', 'long'):
                model_value = Call(Ref("Integer"), "valueOf", [Lit(int(value))])
            elif f.type in ('boolean', 'bool'):
                model_value = Call(Ref("Boolean"), "valueOf",
                                   [Lit(str(value).lower() == 'true')])
            else:
                model_value = Lit(str(value))
            map_cases.append(If(
                Call(Lit(str(key)), "equals", [Ref("_value")]),
                then=(CallStmt(Call(target, setter, [Ref(str(value))])),
                      CallStmt(Call(Ref("getInput()"), "eSet",
                                    [Ref(target_literal), model_value]))),
            ))
        map_listener = Method(
            "void", "widgetSelected",
            params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
            body=(Decl("String", "_value", Call(Ref(ctrl), "getText", [])), *map_cases),
            modifiers=("public",), annotations=("Override",))
        field_binds.append(render_statements((CallStmt(Call(
            Ref(ctrl), "addSelectionListener",
            [AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(map_listener,))])),),
            level=2))


def _write_scalar_section(
    sec_name: str,
    fields_in_group: list[Field],
    *,
    name: str,
    lower: str,
    pkg: str,
    section_pkg: str,
    section_dir: Path,
) -> str | None:
    """Write one scalar section and return its class name (None if empty)."""
    fields_in_group = [f for f in fields_in_group if not getattr(f, 'hidden', False)]
    if not fields_in_group:
        return None
    sec_id = _cap(re.sub(r'[^A-Za-z0-9]+', '', sec_name)) or 'General'
    class_name = f"{name}MainSection" if sec_id.lower() == 'general' else f"{name}{sec_id}Section"

    field_decls = []
    field_creates = []
    field_binds = []
    extra_methods = []
    declared_groups = set()
    needs_enable_helper = False
    for f in fields_in_group:
        needs_enable_helper = _scalar_field(
            f,
            name=name,
            lower=lower,
            needs_enable_helper=needs_enable_helper,
            field_decls=field_decls,
            field_creates=field_creates,
            field_binds=field_binds,
            extra_methods=extra_methods,
            declared_groups=declared_groups,
        )

    vis_updates, controller_widgets = _scalar_rules(fields_in_group)

    vis_methods, vis_hook, vis_listeners = _scalar_visibility(vis_updates, controller_widgets)

    needs_enable_helper = _scalar_enable_helper(fields_in_group, needs_enable_helper, extra_methods)

    _scalar_value_maps(fields_in_group, name=name, lower=lower, field_binds=field_binds)

    decls_s = "\n".join(field_decls) if field_decls else "    // no scalar fields"
    creates_s = "\n".join(field_creates) if field_creates else "        // no scalar fields"
    binds_s = "\n".join(field_binds) if field_binds else "        // no bindings"
    if vis_hook is not None:
        binds_s += "\n" + render_statements((vis_hook,), level=2)
    for listener in vis_listeners:
        binds_s += "\n" + render_statements((listener,), level=2)
    section_label = sec_name if sec_name else "General"

    members = [
        Raw(decls_s, indent=False),
        JavaField("org.eclipse.swt.widgets.Composite", "parentComposite", modifiers=("private",)),
        Method("String", "getSectionHeaderLabel", body=(Return(Lit(section_label)),),
               modifiers=("public",), annotations=("Override",)),
        Method("void", "createChildControl",
               params=(Param("FormToolkit", "toolkit"), Param("Composite", "parent")),
               body=(Assign(Ref("parentComposite"), Ref("parent")),
                     Raw(creates_s, indent=False)),
               modifiers=("protected",), annotations=("Override",)),
        Method("void", "initBindings", body=(Raw(binds_s, indent=False),),
               modifiers=("protected",), annotations=("Override",)),
        *vis_methods,
        *extra_methods,
    ]
    _write(section_dir / f"{class_name}.java", JavaFile(
        package=section_pkg,
        imports=("com.tibco.bw.design.field.BWFieldFactory",
                 "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection",
                 "org.eclipse.ui.forms.widgets.FormToolkit",
                 "org.eclipse.swt.widgets.Composite",
                 f"{pkg}.{lower}.{_cap(lower)}Package"),
        types=(JavaClass(class_name, modifiers=("public",),
                         extends="AbstractBWSharedResourceSection",
                         members=tuple(members)),),
    ).render())

    return class_name


def _design_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    ns = _ns(d, r)
    proj = ws / f"{pkg}.design"
    file_ext = f"{lower}Resource"
    wizard_class = f"{pkg}.design.wizard.{name}Wizard"
    wizard_pkg = f"{pkg}.design.wizard"
    wizard_dir = proj / "src" / wizard_pkg.replace(".", "/")
    section_pkg = f"{pkg}.design.sections"
    section_dir = proj / "src" / section_pkg.replace(".", "/")
    editor_pkg = f"{pkg}.design.editor"
    editor_dir = proj / "src" / editor_pkg.replace(".", "/")

    _write_wizard(
        r=r,
        pkg=pkg,
        name=name,
        lower=lower,
        ns=ns,
        file_ext=file_ext,
        wizard_pkg=wizard_pkg,
        wizard_dir=wizard_dir,
    )

    # --- sections / editor generation (auto-registered) ---
    array_fields = [f for f in r.fields if f.type == "array" and f.fields]
    scalar_fields = [f for f in r.fields if not (f.type == "array" and f.fields)]

    # group scalar fields by section name (preserve order)
    groups = []
    seen_groups = {}
    for f in scalar_fields:
        sec = str(getattr(f, 'section', 'General') or 'General')
        if sec not in seen_groups:
            seen_groups[sec] = []
            groups.append((sec, seen_groups[sec]))
        seen_groups[sec].append(f)

    # priority: higher first, declaration order breaks ties (stable sort)
    for _sec_name, _group_fields in groups:
        _group_fields.sort(key=lambda f: -int(getattr(f, 'priority', 0) or 0))

    scalar_section_classes = []
    for sec_name, fields_in_group in groups:
        class_name = _write_scalar_section(
            sec_name,
            fields_in_group,
            name=name,
            lower=lower,
            pkg=pkg,
            section_pkg=section_pkg,
            section_dir=section_dir,
        )
        if class_name is not None:
            scalar_section_classes.append(class_name)

    # table sections for array-of-objects
    table_section_classes = []
    for af in array_fields:
        table_section_classes.append(_write_table_section(
            af,
            name=name,
            lower=lower,
            pkg=pkg,
            section_pkg=section_pkg,
            section_dir=section_dir,
        ))

    _write_page(
        r=r,
        name=name,
        lower=lower,
        section_pkg=section_pkg,
        section_dir=section_dir,
        scalar_section_classes=scalar_section_classes,
        table_section_classes=table_section_classes,
    )

    editor_class = _write_editor(
        editor_pkg=editor_pkg,
        editor_dir=editor_dir,
        section_pkg=section_pkg,
        name=name,
    )

    _write(proj / "plugin.xml", _plugin_xml(
        r=r,
        file_ext=file_ext,
        name=name,
        ns=ns,
        wizard_class=wizard_class,
        lower=lower,
        wizard_pkg=wizard_pkg,
        editor_class=editor_class,
        editor_pkg=editor_pkg,
    ))
    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Design",
        f"Bundle-SymbolicName: {pkg}.design;singleton:=true",
        f"Bundle-Version: {d.palette.version}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        "Bundle-ActivationPolicy: lazy",
        "Require-Bundle: com.tibco.bw.design;bundle-version=\"[6.3.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.common.design;bundle-version=\"[6.3.0,7.0.0)\",",
        " com.tibco.amf.design.sr.core;bundle-version=\"[1.5.0,2.0.0)\",",
        " com.tibco.xpd.ui.properties,",
        " org.eclipse.ui,",
        " org.eclipse.ui.forms,",
        " org.eclipse.ui.editors,",
        " org.eclipse.ui.navigator,",
        " org.eclipse.emf.edit,",
        " org.eclipse.jface,",
        " org.eclipse.jface.databinding,",
        " org.eclipse.core.databinding,",
        " org.eclipse.core.databinding.property,",
        " org.eclipse.core.resources,",
        " org.eclipse.emf.ecore,",
        " org.eclipse.emf.transaction",
        f"Import-Package: {pkg}.{lower};version=\"[{d.palette.version},2.0.0)\",",
        " com.tibco.amf.model.sharedresource.jndi;version=\"[1.0.0,3.0.0)\",",
        " org.eclipse.emf.common.command;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.xsd;version=\"[2.0.0,3.0.0)\"",
    ])
    _write_design_templates(
        r=r,
        proj=proj,
        pkg=pkg,
        name=name,
    )
    _write_design_icons(
        proj=proj,
        lower=lower,
    )

# Activities of one palette live in separate bundles, so a static in shared code exists once per bundle.
# The resource object is the one thing they all hold, so it carries the state they must share
# (an HTTP client and its connection pool, a cached token). Keep only JDK types in it.
_SHARED_STATE_TYPE = "java.util.concurrent.ConcurrentMap<String, Object>"
_RESOURCE_REFERENCE = "com.tibco.bw.sharedresource.runtime.ResourceReference"


def _reference_dependency_code(fname: str, f: Field, impl: str) -> str:
    """Statements that make BW hand the shared resource picked in `fname` to the resource.

    This is how TIBCO's own HTTP Client resource receives its SSL Client, Identity and OAuth resources: a
    dependency filtered on the picked resource's name, with bind/unbind methods on the resource object.
    """
    rtype = str(f.resource_type)
    cap = _cap(fname)
    # a reference the user must fill in is mandatory; BW then reports the resource as unresolved without it
    cardinality = "OPTIONAL_SINGULAR" if getattr(f, "optional", False) else "MANDATORY_SINGULAR"
    code = f"""final String {fname}Name = {impl}.referenceName(config, "{rtype}", "{fname}");
                if (!{fname}Name.isEmpty()) {{
                    builder.withReference(ResourceDependencyBuilder.builder()
                            .withName("{fname}")
                            .withInterface(ResourceReference.class)
                            .withTargetFilter("(.name=" + {fname}Name + ")")
                            .withBindMethod("bind{cap}Reference")
                            .withUnbindMethod("unbind{cap}Reference")
                            .withCardinality(ResourceDependencyDescriptor.Cardinality.{cardinality})
                            .withUpdatePolicy(ResourceDependencyDescriptor.UpdatePolicy.DYNAMIC)
                            .build());
                }}"""
    return "\n".join(line[16:] if line.startswith(" " * 16) else line for line in code.splitlines())


# The name of the resource picked in a reference field. Studio stores it either in the list of identity
# references (typed by resource type) or as `.resourceref.<attribute>.value`.
_REFERENCE_NAME_CODE = (
    "final Object identities = config.get(\".identityReferences\");\n"
    "        if (identities instanceof Iterable) {\n"
    "            for (Object entry : (Iterable<?>) identities) {\n"
    "                if (entry instanceof String[]) {\n"
    "                    final String[] pair = (String[]) entry;\n"
    "                    if (pair.length > 1 && type.equals(pair[0]) && pair[1] != null && !pair[1].isEmpty()) {\n"
    "                        return pair[1];\n"
    "                    }\n"
    "                }\n"
    "            }\n"
    "        }\n"
    "        final String capital = Character.toUpperCase(attribute.charAt(0)) + attribute.substring(1);\n"
    "        for (String key : new String[] {\".resourceref.\" + attribute + \".value\", \".resourceref.\" + capital + \".value\"}) {\n"
    "            final Object value = config.get(key);\n"
    "            if (value instanceof String && !((String) value).isEmpty()) {\n"
    "                return (String) value;\n"
    "            }\n"
    "        }\n"
    "        return \"\";")


def _runtime_interface(
    r: SharedResource,
    ref_fields: list[tuple[str, Field]],
    *,
    iface: str,
    runtime_pkg: str,
) -> JavaFile:
    """Return the runtime resource interface."""
    # interface
    methods = (*(
        Method(JAVA_TYPE[f.type], f"get{_cap(fname)}", body=None)
        for fname, f in _flatten_fields(r.fields)
    ), *(
        # the BW shared resource picked in this field, once BW has bound it (null while unbound)
        Method(_RESOURCE_REFERENCE, f"get{_cap(fname)}Reference", body=None)
        for fname, _f in ref_fields
    ), Method(_SHARED_STATE_TYPE, "getSharedState", body=None))
    return JavaFile(
        package=runtime_pkg,
        types=(JavaInterface(iface, members=methods),),
    )


def _runtime_impl_fields(r: SharedResource) -> tuple[list, list, list, list]:
    """Collect impl fields, constructor assigns, getters and toString parts."""
    impl_fields = []
    ctor_assigns = []
    getters = []
    to_string_parts = []
    for fname, f in _flatten_fields(r.fields):
        jt = JAVA_TYPE[f.type]
        impl_fields.append(JavaField(jt, fname, modifiers=("private", "final")))
        if f.type in ("string", "password"):
            dval = (f.default if getattr(f, "default", "") else "")
            value = Call(None, "string", [Ref("config"), Lit(fname), Lit(dval)])
            if getattr(f, "resource_type", None):
                # the picked resource's name is stored as `.resourceref.<Attribute>.value`, not under the field name
                value = Call(None, "referenceName", [Ref("config"), Lit(str(f.resource_type)), Lit(fname)])
            if f.type == "password":
                # Studio stores passwords obfuscated (#!...); plain text passes through unchanged.
                value = Call(Ref("context"), "getDecryptedPasswordValue", [value])
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), value))
        elif f.type in ("int","integer","short","long"):
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "integer", [Ref("config"), Lit(fname), Ref(str(dval))])))
        elif f.type in ("boolean","bool"):
            dval = "true" if str(getattr(f, "default", "")).lower() == "true" else "false"
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "bool", [Ref("config"), Lit(fname), Ref(dval)])))
        elif f.type in ("float","double"):
            dval = (f.default if getattr(f, "default", "") else "0.0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "decimal", [Ref("config"), Lit(fname), Ref(str(dval))])))
        elif f.type == "decimal":
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(Assign(Ref(f"this.{fname}"), Call(None, "bd", [Ref("config"), Lit(fname), Lit(dval)])))
        getters.append(Method(jt, f"get{_cap(fname)}", body=(Return(Ref(fname)),),
                              modifiers=("public",), annotations=("Override",)))
        if f.type != "password" and fname.lower() not in ("password","apikey","secret","token","authorization"):
            to_string_parts.append(fname)
    return impl_fields, ctor_assigns, getters, to_string_parts


def _runtime_to_string(name: str, to_string_parts: list[str]):
    """Build the impl `toString` expression."""
    if to_string_parts:
        to_string = Lit(f"{name} [")
        for i, part in enumerate(to_string_parts):
            if i:
                to_string = BinOp(to_string, "+", Lit(", "))
            to_string = BinOp(to_string, "+", BinOp(Lit(f"{part}="), "+", Ref(part)))
        to_string = BinOp(to_string, "+", Lit("]"))
    else:
        to_string = Lit(name)
    return to_string


def _runtime_helpers(ref_fields: list[tuple[str, Field]]) -> tuple:
    """Build the impl private static helper methods."""
    map_param = Param("Map<String, ?>", "config")
    helpers = (
        Method("String", "string",
               params=(map_param, Param("String", "key"), Param("String", "fallback")),
               body=(
                   Decl("Object", "value",
                        Ternary(BinOp(Ref("config"), "==", Lit(None)), Lit(None),
                                Call(Ref("config"), "get", [Ref("key")]))),
                   Return(Ternary(BinOp(Ref("value"), "==", Lit(None)), Ref("fallback"),
                                  Call(Ref("String"), "valueOf", [Ref("value")]))),
               ),
               modifiers=("private", "static")),
        Method("int", "integer",
               params=(map_param, Param("String", "key"), Param("int", "fallback")),
               body=(
                   Try(
                       body=(Return(Call(Ref("Integer"), "parseInt", [
                           Call(None, "string", [Ref("config"), Ref("key"),
                                                 Call(Ref("String"), "valueOf", [Ref("fallback")])])])),),
                       catches=(Catch("NumberFormatException e", (Return(Ref("fallback")),)),),
                   ),
               ),
               modifiers=("private", "static")),
        Method("boolean", "bool",
               params=(map_param, Param("String", "key"), Param("boolean", "fallback")),
               body=(
                   Decl("Object", "value",
                        Ternary(BinOp(Ref("config"), "==", Lit(None)), Lit(None),
                                Call(Ref("config"), "get", [Ref("key")]))),
                   If(BinOp(Ref("value"), "==", Lit(None)), then=(Return(Ref("fallback")),)),
                   Return(Call(Ref("Boolean"), "parseBoolean",
                               [Call(Ref("String"), "valueOf", [Ref("value")])])),
               ),
               modifiers=("private", "static")),
        Method("double", "decimal",
               params=(map_param, Param("String", "key"), Param("double", "fallback")),
               body=(
                   Try(
                       body=(Return(Call(Ref("Double"), "parseDouble", [
                           Call(None, "string", [Ref("config"), Ref("key"),
                                                 Call(Ref("String"), "valueOf", [Ref("fallback")])])])),),
                       catches=(Catch("NumberFormatException e", (Return(Ref("fallback")),)),),
                   ),
               ),
               modifiers=("private", "static")),
        Method("java.math.BigDecimal", "bd",
               params=(map_param, Param("String", "key")),
               body=(
                   Try(
                       body=(Return(New("java.math.BigDecimal", [
                           Call(None, "string", [Ref("config"), Ref("key"), Lit("0")])])),),
                       catches=(Catch("NumberFormatException e",
                                      (Return(Ref("java.math.BigDecimal.ZERO")),)),),
                   ),
               ),
               modifiers=("private", "static")),
    )

    if ref_fields:
        helpers = (*helpers, Method(
            "String", "referenceName",
            params=(Param("Map<String, ?>", "config"), Param("String", "type"), Param("String", "attribute")),
            body=(Raw(_REFERENCE_NAME_CODE),), modifiers=("static",)))
    return helpers


def _runtime_reference_members(ref_fields: list[tuple[str, Field]]) -> list:
    """Build the impl reference bind/unbind/getter members."""
    reference_members = []
    for fname, _f in ref_fields:
        cap = _cap(fname)
        reference_members += [
            JavaField(_RESOURCE_REFERENCE, f"{fname}Reference", modifiers=("private", "volatile")),
            # called by BW (named in the dependency the factory declares) when the picked resource appears,
            # changes or goes away
            Method("void", f"bind{cap}Reference", params=(Param(_RESOURCE_REFERENCE, "reference"),),
                   body=(Assign(Ref(f"this.{fname}Reference"), Ref("reference")),), modifiers=("public",)),
            Method("void", f"unbind{cap}Reference",
                   body=(Assign(Ref(f"this.{fname}Reference"), Lit(None)),), modifiers=("public",)),
            Method(_RESOURCE_REFERENCE, f"get{cap}Reference", body=(Return(Ref(f"{fname}Reference")),),
                   modifiers=("public",), annotations=("Override",)),
        ]
    return reference_members


def _runtime_impl(
    r: SharedResource,
    ref_fields: list[tuple[str, Field]],
    *,
    name: str,
    iface: str,
    impl: str,
    runtime_pkg: str,
) -> JavaFile:
    """Return the runtime resource implementation class."""
    # impl
    impl_fields, ctor_assigns, getters, to_string_parts = _runtime_impl_fields(r)
    to_string = _runtime_to_string(name, to_string_parts)
    helpers = _runtime_helpers(ref_fields)
    ctor = Method(None, impl, params=(Param("SharedResourceContext", "context"),),
                  body=(Decl("Map<String, ?>", "config",
                             Call(Ref("context"), "getSharedResourceConfiguration", [])),
                        *ctor_assigns),
                  modifiers=("public",))
    shared_state_field = JavaField(_SHARED_STATE_TYPE, "sharedState", modifiers=("private", "final"),
                                   init=New("java.util.concurrent.ConcurrentHashMap<String, Object>", []))
    shared_state_getter = Method(_SHARED_STATE_TYPE, "getSharedState", body=(Return(Ref("sharedState")),),
                                 modifiers=("public",), annotations=("Override",))
    reference_members = _runtime_reference_members(ref_fields)
    to_string_method = Method("String", "toString", body=(Return(to_string),),
                              modifiers=("public",), annotations=("Override",))
    return JavaFile(
        package=runtime_pkg,
        imports=("java.util.Map",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext"),
        types=(JavaClass(impl, modifiers=("public",), implements=(iface,),
                         members=(*impl_fields, shared_state_field, *reference_members, ctor, *helpers, *getters,
                                  shared_state_getter, to_string_method)),),
    )


def _runtime_factory_create(
    context_param: Param,
    *,
    iface: str,
    impl: str,
    factory: str,
    fault: str,
) -> Method:
    """Build the factory `create` method."""
    return Method("ResourceDependencyHandler", "create", params=(context_param,),
           throws=(fault,), modifiers=("public",), annotations=("Override",),
           body=(
               Decl(iface, "resource", New(impl, [Ref("context")])),
               Decl("BundleContext", "bundleContext",
                    Call(Call(Ref("FrameworkUtil"), "getBundle",
                              [Access(Ref(factory), "class")]),
                         "getBundleContext", [])),
               Decl("Dictionary<String, Object>", "properties",
                    New("java.util.Hashtable<String, Object>")),
               CallStmt(Call(Ref("properties"), "put",
                             [Lit("resource.type"), Ref("RESOURCE_TYPE")])),
               CallStmt(Call(Ref("properties"), "put",
                             [Lit("resource.name"),
                              Call(Ref("context"), "getSharedResourceName", [])])),
               Assign(Ref("registration"),
                      Call(Ref("bundleContext"), "registerService",
                           [Call(Access(Ref(iface), "class"), "getName", []),
                            Ref("resource"), Ref("properties")])),
               # Build the dependency handler ourselves (this is what TIBCO's own
               # SharedResourceFactory implementations do): the runtime only hands
               # one to SharedResourceContext after create() returns, and newer BW
               # versions no longer expose it there at all.
               Assign(Ref("handler"),
                      Call(Ref("this"), "buildHandler",
                           [Ref("context"), Ref("resource")])),
               Return(Ref("handler")),
           ))


def _runtime_factory_build_handler(
    context_param: Param,
    *,
    iface: str,
    impl: str,
    ref_fields: list[tuple[str, Field]],
) -> Method:
    """Build the factory `buildHandler` method."""
    return Method("ResourceDependencyHandler", "buildHandler",
           params=(context_param, Param("Object", "resource")),
           modifiers=("private",),
           body=(Try(
               body=(
                   Decl("Map<String, Object>", "config", Cast(
                       "Map<String, Object>",
                       Call(Ref("context"), "getSharedResourceConfiguration", []))),
                   Decl("ResourceReferenceDescriptorBuilder", "builder",
                        Call(Call(Call(Call(Call(
                            Call(Ref("ResourceReferenceDescriptorBuilder"), "builder", []),
                            "withName", [Call(Ref("context"), "getSharedResourceName", [])]),
                            "withType", [Ref("RESOURCE_TYPE")]),
                            "withResource", [Ref("resource")]),
                            "withConfiguration", [Ref("config")]),
                            "withBusinessInterface",
                            [Call(Access(Ref(iface), "class"), "getName", [])])),
                   *(Raw(_reference_dependency_code(fname, f, impl)) for fname, f in ref_fields),
                   Decl("ResourceReferenceDescriptor", "descriptor", Call(Ref("builder"), "build", [])),
                   Return(New("ResourceDependencyHandler", [Ref("descriptor")])),
               ),
               catches=(Catch("ResourceException e",
                              (Raw("throw new IllegalStateException(e);"),)),),
           ),))


def _runtime_factory(
    *,
    name: str,
    ns: str,
    iface: str,
    impl: str,
    factory: str,
    runtime_pkg: str,
    ref_fields: list[tuple[str, Field]],
) -> JavaFile:
    """Return the runtime resource factory class."""
    # factory
    fault = "SharedResourceLifeCycleFault"
    context_param = Param("SharedResourceContext", "context")
    return JavaFile(
        package=runtime_pkg,
        imports=("java.util.Dictionary", "java.util.Hashtable", "java.util.Map",
                 "org.osgi.framework.BundleContext", "org.osgi.framework.FrameworkUtil",
                 "org.osgi.framework.ServiceRegistration",
                 "com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler",
                 "com.tibco.bw.sharedresource.runtime.ResourceDependencyDescriptor",
                 "com.tibco.bw.sharedresource.runtime.ResourceReference",
                 "com.tibco.bw.sharedresource.runtime.ResourceReferenceDescriptor",
                 "com.tibco.bw.sharedresource.runtime.builder.ResourceDependencyBuilder",
                 "com.tibco.bw.sharedresource.runtime.builder.ResourceReferenceDescriptorBuilder",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext",
                 "com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory",
                 "com.tibco.bw.sharedresource.runtime.exception.ResourceException",
                 f"com.tibco.bw.sharedresource.runtime.configuration.{fault}"),
        types=(JavaClass(
            factory, modifiers=("public",), implements=("SharedResourceFactory",),
            members=(
                JavaField("String", "RESOURCE_TYPE", init=Lit(f"{{{ns}}}{name}"),
                          modifiers=("static", "final")),
                JavaField("ServiceRegistration<?>", "registration", modifiers=("private",)),
                JavaField("ResourceDependencyHandler", "handler", modifiers=("private",)),
                Method("String", "getName", body=(Return(Lit(name)),),
                       modifiers=("public",), annotations=("Override",)),
                _runtime_factory_create(
                    context_param,
                    iface=iface,
                    impl=impl,
                    factory=factory,
                    fault=fault,
                ),
                _runtime_factory_build_handler(
                    context_param,
                    iface=iface,
                    impl=impl,
                    ref_fields=ref_fields,
                ),
                Method("void", "start", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",), body=()),
                Method("void", "stop", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",), body=()),
                Method("ResourceDependencyHandler", "update", params=(context_param,),
                       throws=(fault,), modifiers=("public",), annotations=("Override",),
                       body=(
                           If(BinOp(Ref("handler"), "!=", Lit(None)),
                              then=(Return(Ref("handler")),)),
                           Decl("Object", "instance",
                                Call(Ref("context"), "getSharedResourceInstance", [])),
                           If(BinOp(Ref("instance"), "==", Lit(None)),
                              then=(Return(Lit(None)),)),
                           Assign(Ref("handler"),
                                  Call(Ref("this"), "buildHandler",
                                       [Ref("context"), Ref("instance")])),
                           Return(Ref("handler")),
                       )),
                Method("void", "delete", params=(context_param,), throws=(fault,),
                       modifiers=("public",), annotations=("Override",),
                       body=(If(BinOp(Ref("registration"), "!=", Lit(None)),
                                then=(CallStmt(Call(Ref("registration"), "unregister", [])),
                                      Assign(Ref("registration"), Lit(None)))),)),
            ),
        ),),
    )


def _runtime_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    ns = _ns(d, r)
    proj = ws / f"{pkg}.runtime"
    runtime_pkg = f"{pkg}.runtime"
    rdir = proj / "src" / runtime_pkg.replace(".", "/")
    iface = f"{name}Resource"
    impl = f"{name}ResourceImpl"
    factory = f"{name}ResourceFactory"

    ref_fields = [(fname, f) for fname, f in _flatten_fields(r.fields) if getattr(f, "resource_type", None)]

    _write(rdir / f"{iface}.java", _runtime_interface(
        r,
        ref_fields,
        iface=iface,
        runtime_pkg=runtime_pkg,
    ).render())

    _write(rdir / f"{impl}.java", _runtime_impl(
        r,
        ref_fields,
        name=name,
        iface=iface,
        impl=impl,
        runtime_pkg=runtime_pkg,
    ).render())

    _write(rdir / f"{factory}.java", _runtime_factory(
        name=name,
        ns=ns,
        iface=iface,
        impl=impl,
        factory=factory,
        runtime_pkg=runtime_pkg,
        ref_fields=ref_fields,
    ).render())

    _write(proj / "OSGI-INF" / f"{lower}factory.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0"
      name="bw.sharedresource.{lower}" configuration-policy="optional">
   <implementation class="{runtime_pkg}.{factory}"/>
   <service>
      <provide interface="com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory"/>
   </service>
   <property name="resource.type" type="String" value="{{{ns}}}{name}"/>
</scr:component>
''')

    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Runtime",
        f"Bundle-SymbolicName: {pkg}.runtime",
        f"Bundle-Version: {d.palette.version}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        f"Service-Component: OSGI-INF/{lower}factory.xml",
        f"Export-Package: {runtime_pkg};version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.bw.sharedresource.runtime;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.builder;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.configuration;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.exception;version=\"[6.0.0,7.0.0)\",",
        " org.osgi.framework;version=\"[1.8.0,2.0.0)\",",
        " org.osgi.service.component;version=\"[1.3.0,2.0.0)\"",
    ])
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               OSGI-INF/\\nsource.. = src/\\n")


def generate_shared_resources(descriptor: Descriptor | RenderModel, workspace: Path) -> list[Path]:
    """Generate shared-resource projects into workspace. Returns created project dirs."""
    rm = as_render_model(descriptor)
    created: list[Path] = []
    for r in rm.shared_resources:
        _validate(r)
        _model_project(workspace, rm, r)
        _design_project(workspace, rm, r)
        _runtime_project(workspace, rm, r)
        pkg = _pkg(rm.palette.package, r)
        # features
        for suffix, label, plugins in [
            ("model.feature", f"{r.display_name} Model", [f"{pkg}.model"]),
            ("design.feature", f"{r.display_name} Design", [f"{pkg}.model", f"{pkg}.design"]),
            ("runtime.feature", f"{r.display_name} Runtime", [f"{pkg}.model", f"{pkg}.runtime"]),
        ]:
            proj = workspace / f"{pkg}.{suffix}"
            _feature(proj, f"{pkg}.{suffix}", label, rm.palette.version, rm.palette.provider, plugins)
            created.append(proj)
        for suffix in ("model", "design", "runtime"):
            created.append(workspace / f"{pkg}.{suffix}")
    return created
