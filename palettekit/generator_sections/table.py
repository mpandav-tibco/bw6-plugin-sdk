"""Table property emitters: columns, label provider, cell modifier and row helpers."""

from __future__ import annotations

from ..java_emitter import (
    ArrayInit,
    Assign,
    Call,
    CallStmt,
    Lit,
    New,
    Raw,
    Ref,
    java_string,
)
from ..render_model import RenderModel
from .buttons import _button_listener
from .context import _PropContext, _SectionContext


def _model_package_name(rm: RenderModel) -> str:
    p = rm.palette
    return f"{p.package}.palette.{p.name.lower()}.model.{p.name.lower()}"


def _entry_type_name(ctx: _SectionContext, pc: _PropContext) -> str:
    return f"{ctx.rm.activity.name}{pc.camel}Entry"


def _column_text(column, key: str, default: str = "") -> str:
    value = column.get(key, default) if isinstance(column, dict) else getattr(column, key, default)
    return str(value or default)


def _column_label(column) -> str:
    return _column_text(column, "label") or _column_text(column, "name")


def _column_is_boolean(column) -> bool:
    return _column_text(column, "type", "string").lower() in ("boolean", "bool")


def _column_is_checkbox(column) -> bool:
    editor = _column_text(column, "editor").lower()
    return editor == "checkbox" or (not editor and _column_is_boolean(column))


def _column_getter(column) -> str:
    cap = _column_text(column, "name")
    cap = cap[:1].upper() + cap[1:]
    return ("is" if _column_is_boolean(column) else "get") + cap


_PRIMITIVE_COLUMN_TYPES = {"int", "integer", "long", "short", "double", "float"}


def _column_display(item_var: str, column) -> str:
    """Java expression rendering one row cell as text (primitive-safe)."""
    getter = _column_getter(column)
    if _column_is_boolean(column):
        return f"String.valueOf({item_var}.{getter}())"
    if _column_text(column, "type", "string").lower() in _PRIMITIVE_COLUMN_TYPES:
        return f"String.valueOf({item_var}.{getter}())"
    return f'{item_var}.{getter}() == null ? "" : String.valueOf({item_var}.{getter}())'


def _table_label_provider(pc: _PropContext, entry_fqn: str) -> str:
    lines = [
        f"{pc.prop.name}.setLableProvider(new org.eclipse.jface.viewers.ITableLabelProvider() {{",
        "    @Override",
        "    public void addListener(org.eclipse.jface.viewers.ILabelProviderListener listener) {",
        "    }",
        "    @Override",
        "    public void removeListener(org.eclipse.jface.viewers.ILabelProviderListener listener) {",
        "    }",
        "    @Override",
        "    public void dispose() {",
        "    }",
        "    @Override",
        "    public boolean isLabelProperty(Object element, String property) {",
        "        return true;",
        "    }",
        "    @Override",
        "    public org.eclipse.swt.graphics.Image getColumnImage(Object element, int columnIndex) {",
        "        return null;",
        "    }",
        "    @Override",
        "    public String getColumnText(Object element, int columnIndex) {",
        f"        if (!(element instanceof {entry_fqn})) {{",
        '            return "";',
        "        }",
        f"        {entry_fqn} item = ({entry_fqn}) element;",
    ]
    for i, column in enumerate(pc.columns):
        expr = _column_display("item", column)
        lines += [f"        if (columnIndex == {i}) {{", f"            return {expr};", "        }"]
    lines += ['        return "";', "    }", "});"]
    return "\n".join(lines)


# Descriptor type -> (parse expression, fallback) for cell edits.
_COLUMN_PARSE = {
    "int": ("Integer.parseInt(value)", "0"),
    "integer": ("Integer.parseInt(value)", "0"),
    "short": ("Short.parseShort(value)", "(short) 0"),
    "long": ("Long.parseLong(value)", "0L"),
    "double": ("Double.parseDouble(value)", "0.0"),
    "float": ("Float.parseFloat(value)", "0f"),
    "decimal": ("new java.math.BigDecimal(value)", "java.math.BigDecimal.ZERO"),
}


def _apply_column_body(pc: _PropContext) -> list[str]:
    lines = []
    for i, column in enumerate(pc.columns):
        cap = _column_text(column, "name")
        setter = "set" + cap[:1].upper() + cap[1:]
        ctype = _column_text(column, "type", "string").lower()
        if _column_is_boolean(column):
            body = [f"item.{setter}(Boolean.parseBoolean(value));"]
        elif ctype in _COLUMN_PARSE:
            parse, fallback = _COLUMN_PARSE[ctype]
            body = ["try {", f"    item.{setter}({parse});", "} catch (Exception e) {",
                    f"    item.{setter}({fallback});", "}"]
        else:
            body = [f"item.{setter}(value);"]
        prefix = "if" if i == 0 else "} else if"
        lines.append(f"    {prefix} (columnIndex == {i}) {{")
        lines += [f"        {line}" for line in body]
    return lines


def _table_helpers(ctx: _SectionContext, pc: _PropContext) -> list[str]:
    """Class-level helpers for one table property (index, apply, add, remove)."""
    name, camel = pc.prop.name, pc.camel
    entry_fqn = f"{_model_package_name(ctx.rm)}.{_entry_type_name(ctx, pc)}"
    factory_fqn = f"{_model_package_name(ctx.rm)}.{ctx.rm.palette.name}Factory"
    activity = ctx.rm.activity.name
    lines = [
        f"    private int {name}ColumnIndex(String property) {{"]
    for i, column in enumerate(pc.columns):
        lines.append(f"        if ({java_string(_column_label(column))}.equals(property)) {{")
        lines.append(f"            return {i};")
        lines.append("        }")
    lines += ["        return -1;", "    }", ""]

    lines.append(f"    private void apply{camel}Column({entry_fqn} item, int columnIndex, String value) {{")
    lines += _apply_column_body(pc)
    if pc.columns:
        lines.append("    }")
    lines.append("    }")
    lines.append("")

    lines += [
        f"    private void add{camel}Row() {{",
        f"        if (!(getInput() instanceof {activity})) {{",
        "            return;",
        "        }",
        f"        final {activity} model = ({activity}) getInput();",
        f"        final {entry_fqn} row = {factory_fqn}.eINSTANCE.create{_entry_type_name(ctx, pc)}();",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    model.get{camel}().add(row);",
        "                }",
        "            });",
        "        } else {",
        f"            model.get{camel}().add(row);",
        "        }",
        f"        {name}.getViewer().refresh();",
        "    }",
        "",
        f"    private void remove{camel}Selected() {{",
        f"        if (!(getInput() instanceof {activity})) {{",
        "            return;",
        "        }",
        f"        final {activity} model = ({activity}) getInput();",
        "        final java.util.List<?> selected = ((org.eclipse.jface.viewers.IStructuredSelection)",
        f"                {name}.getViewer().getSelection()).toList();",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    model.get{camel}().removeAll(selected);",
        "                }",
        "            });",
        "        } else {",
        f"            model.get{camel}().removeAll(selected);",
        "        }",
        f"        {name}.getViewer().refresh();",
        "    }",
    ]
    return ["\n".join(lines)]


def _table_cell_modifier(pc: _PropContext, entry_fqn: str) -> str:
    name = pc.prop.name
    lines = [
        f"{name}.setCellModifier(new org.eclipse.jface.viewers.ICellModifier() {{",
        "    @Override",
        "    public boolean canModify(Object element, String property) {",
        "        return true;",
        "    }",
        "    @Override",
        "    public Object getValue(Object element, String property) {",
        f"        if (!(element instanceof {entry_fqn})) {{",
        '            return "";',
        "        }",
        f"        {entry_fqn} item = ({entry_fqn}) element;",
        f"        int columnIndex = {name}ColumnIndex(property);",
    ]
    for i, column in enumerate(pc.columns):
        getter = _column_getter(column)
        ctype = _column_text(column, "type", "string").lower()
        if (_column_is_checkbox(column)
                and ctype in ("boolean", "bool", "string", "password")) \
                or _column_is_boolean(column):
            expr = f"Boolean.valueOf(item.{getter}())"
        else:
            expr = _column_display("item", column)
        lines += [f"        if (columnIndex == {i}) {{", f"            return {expr};", "        }"]
    lines += [
        '        return "";',
        "    }",
        "    @Override",
        "    public void modify(Object element, String property, Object value) {",
        "        Object target = element instanceof org.eclipse.swt.widgets.Item",
        "                ? ((org.eclipse.swt.widgets.Item) element).getData() : element;",
        f"        if (!(target instanceof {entry_fqn})) {{",
        "            return;",
        "        }",
        f"        final {entry_fqn} item = ({entry_fqn}) target;",
        '        final String s = value == null ? "" : String.valueOf(value);',
        f"        final int columnIndex = {name}ColumnIndex(property);",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    apply{pc.camel}Column(item, columnIndex, s);",
        "                }",
        "            });",
        "        } else {",
        f"            apply{pc.camel}Column(item, columnIndex, s);",
        "        }",
        f"        {name}.getViewer().refresh(item);",
        "    }",
        "});",
    ]
    return "\n".join(lines)


def _emit_table(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    entry_fqn = f"{_model_package_name(ctx.rm)}.{_entry_type_name(ctx, pc)}"
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.TableField", prop.name))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Composite", f"{prop.name}Cell"))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Button", f"{prop.name}Add"))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Button", f"{prop.name}Remove"))
    labels = ArrayInit(tuple(Lit(_column_label(c)) for c in pc.columns), type="String")
    editors = ArrayInit(tuple(
        New("org.eclipse.jface.viewers.CheckboxCellEditor" if _column_is_checkbox(c)
            else "org.eclipse.jface.viewers.TextCellEditor", [Ref(prop.name)])
        for c in pc.columns), type="org.eclipse.jface.viewers.CellEditor")
    ctx.creates.append(ctx.statements(
        Assign(Ref(f"{prop.name}Cell"), New(
            "org.eclipse.swt.widgets.Composite",
            [Ref(pc.parent_name), Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(f"{prop.name}Cell"), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
             Lit(True), Lit(False)])])),
        CallStmt(Call(Ref(f"{prop.name}Cell"), "setLayout", [New(
            "org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
        Assign(Ref(prop.name), Call(
            Ref("BWFieldFactory.getInstance()"), "createTableField",
            [Ref(f"{prop.name}Cell"), labels])),
        CallStmt(Call(Ref(prop.name), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
             Lit(True), Lit(True)])])),
        CallStmt(Call(Ref(prop.name), "setContentProvider",
                      [Call(Ref("org.eclipse.jface.viewers.ArrayContentProvider"),
                            "getInstance", [])])),
    ))
    for i, column in enumerate(pc.columns):
        width = column.get("width", 0) if isinstance(column, dict) else getattr(column, "width", 0)
        if width:
            ctx.creates.append(ctx.statements(Raw(
                f"{prop.name}.getColumns().get({i}).getColumn().setWidth({int(width)});")))
    ctx.creates.append(ctx.statements(Raw(_table_label_provider(pc, entry_fqn))))
    ctx.creates.append(ctx.statements(CallStmt(Call(
        Ref(prop.name), "setCellEditors", [editors]))))
    ctx.creates.append(ctx.statements(Raw(_table_cell_modifier(pc, entry_fqn))))
    _emit_table_buttons(ctx, pc)
    ctx.helpers.extend(_table_helpers(ctx, pc))


def _emit_table_buttons(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    buttons = f"{prop.name}Buttons"
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Composite", buttons))
    ctx.creates.append(ctx.statements(
        Assign(Ref(buttons), New("org.eclipse.swt.widgets.Composite",
                                 [Ref(f"{prop.name}Cell"), Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(buttons), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.BEGINNING"),
             Lit(False), Lit(False)])])),
        CallStmt(Call(Ref(buttons), "setLayout", [New(
            "org.eclipse.swt.layout.RowLayout",
            [Ref("org.eclipse.swt.SWT.VERTICAL")])])),
        Assign(Ref(f"{prop.name}Add"), New(
            "org.eclipse.swt.widgets.Button",
            [Ref(buttons), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{prop.name}Add"), "setText", [Lit("+")])),
        CallStmt(Call(Ref(f"{prop.name}Add"), "addSelectionListener",
                     [_button_listener(f"add{pc.camel}Row")])),
        Assign(Ref(f"{prop.name}Remove"), New(
            "org.eclipse.swt.widgets.Button",
            [Ref(buttons), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{prop.name}Remove"), "setText", [Lit("-")])),
        CallStmt(Call(Ref(f"{prop.name}Remove"), "addSelectionListener",
                     [_button_listener(f"remove{pc.camel}Selected")])),
    ))
