"""Table section generation for shared resources."""
from __future__ import annotations

from pathlib import Path

from ...descriptor import Field
from ...java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Cast,
    Catch,
    Decl,
    ForC,
    If,
    JavaFile,
    Lit,
    Method,
    New,
    Not,
    Param,
    Raw,
    Ref,
    Return,
    Stmt,
    Ternary,
    Try,
)
from ...java_emitter import Class as JavaClass
from ...java_emitter import Field as JavaField
from ..common import _cap, _label, _literal, _write


def _table_columns(cols: list[Field], col_meta: dict) -> tuple:
    """Collect column constants, creates and label/value/set cases."""
    col_consts = []
    col_creates: list[Stmt] = []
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
