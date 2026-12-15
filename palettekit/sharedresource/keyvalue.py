"""Key/value fragment builders for shared-resource sections."""
from __future__ import annotations

from ..java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Decl,
    For,
    If,
    Lit,
    Method,
    New,
    Param,
    Raw,
    Ref,
    Return,
    Ternary,
)
from .common import _jfield, _jstmt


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
