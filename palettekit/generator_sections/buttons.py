"""Activity-reference, button and plain-control dispatch emitters."""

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
    Raw,
    Ref,
    Return,
    java_string,
    render_member,
)
from ..property_buttons import handler_class_name
from .contexts import _PropContext, _SectionContext
from .controls import (
    _emit_checkbox,
    _emit_combo,
    _emit_datetime,
    _emit_directory,
    _emit_file,
    _emit_password,
    _emit_spinner,
    _emit_text,
)
from .helpers import _button_listener
from .tables import _emit_table


def _emit_activity_reference(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.ActivityReferenceField", prop.name))
    if pc.activity_filter:
        allowed = ", ".join(java_string(a) for a in pc.activity_filter)
        body = [
            "        if (toTest == null) {",
            "            return false;",
            "        }",
            "        String typeName = toTest instanceof org.eclipse.emf.ecore.EObject",
            "                ? ((org.eclipse.emf.ecore.EObject) toTest).eClass().getName()",
            "                : toTest.getClass().getSimpleName();",
            f"        return java.util.Arrays.asList({allowed}).contains(typeName);",
        ]
    else:
        body = ["        return true;"]
    code = "\n".join([
        f"{prop.name} = BWFieldFactory.getInstance().createActivityReferenceField("
        f"{pc.parent_name}, new org.eclipse.jface.viewers.IFilter() {{",
        "    @Override",
        "    public boolean select(Object toTest) {",
        *body,
        "    }",
        "});",
    ])
    ctx.creates.append(ctx.statements(Raw(code)))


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


# One emitter per plain control kind; add an entry here for a new kind.
_PLAIN_EMITTERS = {
    "checkbox": _emit_checkbox,
    "spinner": _emit_spinner,
    "combo": _emit_combo,
    "password": _emit_password,
    "file": _emit_file,
    "directory": _emit_directory,
    "datetime": _emit_datetime,
    "table": _emit_table,
    "activityReference": _emit_activity_reference,
    "button": _emit_button,
}


def _emit_plain_control(ctx: _SectionContext, pc: _PropContext) -> None:
    """Label plus the control for a non-resource, non-radio property.

    A button has no separate label: the property label is the button text.
    """
    if pc.kind != "button":
        ctx.creates.append(
            ctx.label_create(pc.prop, pc.module_prop, pc.parent_name, pc.hold_label))
    _PLAIN_EMITTERS.get(pc.kind, _emit_text)(ctx, pc)
