"""Design-time section generation for shared resources."""
from __future__ import annotations

import re
from pathlib import Path

from ..descriptor import Field
from ..java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Catch,
    Decl,
    Expr,
    For,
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
    TypeDecl,
    While,
    render_statements,
)
from ..java_emitter import Class as JavaClass
from ..java_emitter import Field as JavaField
from .common import _cap, _jfield, _jstmt, _label, _literal, _write
from .keyvalue import _keyvalue_fragments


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
            section_style: Expr = Ref("org.eclipse.ui.forms.widgets.Section.TWISTIE"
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
            _body: list[Stmt] = [Decl("org.eclipse.swt.widgets.Spinner", "_spinner",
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
    rtype = str(f.resource_type)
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
                                       Call(Call(Call(Ref("java.util.regex.Pattern"),
                                                     "compile", [Lit(str(_val['regex']))]),
                                                  "matcher", [Ref("_v")]),
                                            "find", []))),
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
    read_expr: Expr | None = None
    listen_expr: Expr | None = None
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


def _scalar_rule_target(f: Field) -> str:
    """The control expression a rule toggles for a field of this kind."""
    if getattr(f, 'resource_type', None):
        return f.name + 'Field.getViewer().getControl()'
    if getattr(f, 'enum', None) and f.type == 'string':
        return f.name + 'Combo'
    if getattr(f, 'control', None) == 'file':
        return f.name + 'Cell'
    return f.name + 'Row'


def _scalar_is_helper_field(f: Field) -> bool:
    """Whether the field is drawn with a BWFieldFactory helper row."""
    return (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool')
            and not getattr(f, 'resource_type', None)
            and not getattr(f, 'enum', None) and getattr(f, 'control', None) != 'file')


def _scalar_is_modprop_cell(f: Field, is_helper: bool) -> bool:
    """Whether a module-property field is wrapped in a cell composite."""
    if is_helper:
        return False
    return (
        (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool', 'file')
         and getattr(f, 'module_property', True) and not getattr(f, 'resource_type', None))
        or (getattr(f, 'enum', None) and f.type == 'string' and getattr(f, 'module_property', True))
        or (f.type == 'file')
    )


def _scalar_hide_target(f: Field, target: str) -> tuple[bool, str]:
    """Return ``(is_helper, control expression to hide/toggle)`` for a field."""
    # for module-prop fields wrapped in a cell, hide the whole cell composite
    is_helper = _scalar_is_helper_field(f)
    if is_helper:
        return True, f.name + 'Row'
    if _scalar_is_modprop_cell(f, is_helper):
        return False, f.name + 'Cell'
    if getattr(f, 'resource_type', None):
        return False, f.name + 'Row'
    return False, target


def _scalar_required_block(f: Field, local: str, cond, is_helper: bool) -> Block:
    _req_label = _label(f)
    label_expr = (f.name + 'BindingField.getFieldLabel()' if is_helper
                  else f.name + 'Link' if getattr(f, 'resource_type', None)
                  else f.name + 'Label')
    if is_helper:
        # BWSRFieldFactory discards the label for some controls (for example
        # the password field), so getFieldLabel() can be null. Fall back to
        # the first Label in the field's row so requiredWhen still marks it.
        label_var = '_' + f.name + 'Label'
        return Block((
            Decl("boolean", local, cond),
            Decl("org.eclipse.swt.widgets.Label", label_var, Ref(label_expr)),
            If(BinOp(Ref(label_var), "==", Lit(None)),
               then=(Assign(Ref(label_var),
                            Call(None, "rowLabel", [Ref(f.name + 'Row')])),)),
            If(BinOp(Ref(label_var), "!=", Lit(None)),
               then=(CallStmt(Call(Ref(label_var), "setText",
                                   [Ternary(Ref(local), Lit(f"{_req_label} *"),
                                            Lit(_req_label))])),)),
        ))
    return Block((
        Decl("boolean", local, cond),
        If(BinOp(Ref(label_expr), "!=", Lit(None)),
           then=(CallStmt(Call(Ref(label_expr), "setText",
                               [Ternary(Ref(local), Lit(f"{_req_label} *"), Lit(_req_label))])),)),
    ))


def _scalar_enabled_block(local: str, cond, ctrl_to_hide: str) -> Block:
    return Block((
        Decl("boolean", local, cond),
        If(BinOp(Ref(ctrl_to_hide), "!=", Lit(None)),
           then=(CallStmt(Call(None, "setEnabledRecursive",
                               [Ref(ctrl_to_hide), Ref(local)])),)),
    ))


def _scalar_visible_block(f: Field, local: str, cond, is_helper: bool,
                          ctrl_to_hide: str) -> Block:
    _label_ctrl = (f.name + 'BindingField.getFieldLabel()' if is_helper
                   else f.name + 'Label')
    _target_ctrl = Cast("org.eclipse.swt.widgets.Control", Ref(ctrl_to_hide))
    return Block((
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
    ))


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
    target = _scalar_rule_target(f)
    cond = _scalar_rule_condition(rule, read_expr, listen_kind)
    if cond is None:
        return
    is_helper, ctrl_to_hide = _scalar_hide_target(f, target)
    if mode == 'required':
        vis_updates.append(_scalar_required_block(f, local, cond, is_helper))
    elif mode == 'enabled':
        vis_updates.append(_scalar_enabled_block(local, cond, ctrl_to_hide))
    else:
        vis_updates.append(_scalar_visible_block(f, local, cond, is_helper, ctrl_to_hide))


def _scalar_rules(fields_in_group: list[Field]) -> tuple:
    """Collect declared rules and build their visibility/enablement updates."""
    # visibility/enablement rules: every declared rule applies independently.
    # visibleWhen toggles visibility + layout exclusion, enabledWhen toggles
    # enablement recursively and requiredWhen toggles the " *" label marker.
    # A hidden field still gets its enabled/required updates: they are
    # harmless while invisible and the state is already correct when the
    # field becomes visible again.
    vis_updates: list[Block] = []
    controller_widgets: set[tuple[str, str | None]] = set()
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
    needs_row_label = any(mode == 'required' and _scalar_is_helper_field(f)
                          for f, mode, _rule, _local in rules_to_apply)
    return vis_updates, controller_widgets, needs_row_label


def _row_label_method() -> Method:
    """A helper returning the first Label in a row (requiredWhen fallback)."""
    return Method(
        "org.eclipse.swt.widgets.Label", "rowLabel",
        params=(Param("org.eclipse.swt.widgets.Composite", "row"),),
        body=(
            For(Decl("org.eclipse.swt.widgets.Control", "_c"),
                Call(Ref("row"), "getChildren", []),
                body=(
                    If(BinOp(Ref("_c"), "instanceof",
                             Ref("org.eclipse.swt.widgets.Label")),
                       then=(Return(Cast("org.eclipse.swt.widgets.Label",
                                         Ref("_c"))),)),
                )),
            Return(Lit(None)),
        ),
        modifiers=("private", "static"))


def _scalar_visibility(vis_updates: list, controller_widgets: set,
                       needs_row_label: bool = False) -> tuple:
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
        if needs_row_label:
            vis_methods.append(_row_label_method())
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
                model_value: Expr = Call(Ref("Integer"), "valueOf", [Lit(int(value))])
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

    field_decls: list[str] = []
    field_creates: list[str] = []
    field_binds: list[str] = []
    extra_methods: list[Method] = []
    declared_groups: set[str] = set()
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

    vis_updates, controller_widgets, needs_row_label = _scalar_rules(fields_in_group)

    vis_methods, vis_hook, vis_listeners = _scalar_visibility(vis_updates, controller_widgets, needs_row_label)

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

    members: list[JavaField | Method | TypeDecl | Raw] = [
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
