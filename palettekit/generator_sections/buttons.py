"""Button emitters: the row add/remove listener and a push button with its handler."""

from __future__ import annotations

from ..java_emitter import (
    AnonClass,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Cast,
    Decl,
    If,
    Lit,
    Method,
    New,
    Not,
    Param,
    Ref,
    Return,
    render_member,
)
from ..property_buttons import handler_class_name
from .context import _PropContext, _SectionContext


def _button_listener(action: str) -> AnonClass:
    return AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
        Method("void", "widgetSelected",
               params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
               body=(CallStmt(Call(None, action, [])),),
               modifiers=("public",), annotations=("Override",)),))


def _button_click_method(ctx: _SectionContext, pc: _PropContext) -> Method:
    """``on<Property>Clicked`` dispatching to the user-owned button handler.

    The handler receives the button's shell and the model (``getInput()``
    cast to the activity type). When the section has a transactional editing
    domain the call runs inside a recording command, so plain model setters
    in the handler are transactional and undoable; without a domain (no
    workbench editing context) the handler is called directly.
    """
    prop = pc.prop
    activity = ctx.rm.activity.name
    handler = handler_class_name(activity, prop.name)
    invoke = CallStmt(Call(New(handler), "onClick", [Ref("shell"), Ref("model")]))
    command = AnonClass(
        "org.eclipse.emf.transaction.RecordingCommand",
        args=(Ref("domain"),),
        members=(Method("void", "doExecute", body=(invoke,),
                        modifiers=("protected",), annotations=("Override",)),))
    body = (
        If(BinOp(Call(None, "getInput", []), "==", Lit(None)), then=(Return(),)),
        If(Not(BinOp(Call(None, "getInput", []), "instanceof", Ref(activity))),
           then=(Return(),)),
        Decl(activity, "model", Cast(activity, Call(None, "getInput", [])), final=True),
        Decl("org.eclipse.swt.widgets.Shell", "shell",
             Call(Ref(prop.name), "getShell", []), final=True),
        Decl("org.eclipse.emf.transaction.TransactionalEditingDomain", "domain",
             Call(None, "getEditingDomain", []), final=True),
        If(BinOp(Ref("domain"), "!=", Lit(None)),
           then=(CallStmt(Call(Call(Ref("domain"), "getCommandStack", []),
                               "execute", [command])),),
           else_=(invoke,)),
    )
    return Method("void", f"on{pc.camel}Clicked", body=body, modifiers=("private",))


def _emit_button(ctx: _SectionContext, pc: _PropContext) -> None:
    """SWT push button: its label is the button text, its tooltip the hover text."""
    prop = pc.prop
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Button", prop.name))
    ctx.creates.append(ctx.statements(
        Assign(Ref(prop.name), Call(
            Ref("BWFieldFactory.getInstance()"), "createButton",
            [Ref(pc.parent_name), Lit(prop.label), Lit(prop.tooltip), Lit(None)])),
        CallStmt(Call(Ref(prop.name), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
             Lit(True), Lit(False), Lit(2), Lit(1)])])),
        CallStmt(Call(Ref(prop.name), "addSelectionListener",
                      [_button_listener(f"on{pc.camel}Clicked")])),
    ))
    ctx.helpers.append(render_member(_button_click_method(ctx, pc), level=1))
