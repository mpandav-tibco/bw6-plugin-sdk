"""visible_when/enabled_when/required_when rules: visibility updates and listeners."""

from __future__ import annotations

from ..java_emitter import (
    Access,
    AnonClass,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Decl,
    If,
    Lit,
    Method,
    Not,
    Param,
    Ref,
    Return,
    Ternary,
    While,
)
from ..render_model import RenderModel
from ..sharedresource.sections import _scalar_rule_condition
from .kinds import _property_kind
from .resources import _prop_is_resource_ref


def _activity_rule_declarations(prop) -> list:
    """Declared (mode, rule) pairs for a property, in SR order."""
    declared = []
    for mode, attr in (("visible", "visible_when"),
                       ("enabled", "enabled_when"),
                       ("required", "required_when")):
        rule = getattr(prop, attr, None)
        if rule:
            declared.append((mode, rule))
    return declared


def _activity_rule_controller(rm: RenderModel, props: list, rule):
    """Resolve ``(widget, listen_kind, read_expr, cond_kind)`` for a controller.

    ``listen_kind`` is the SWT listener to register (selection for a
    checkbox/combo, modify for text); ``cond_kind`` is what
    ``_scalar_rule_condition`` discriminates on -- only a checkbox reads as a
    boolean, a combo reads as its selected text.
    """
    ctrl = next((p for p in props if p.name == rule.field), None)
    if ctrl is None or _prop_is_resource_ref(rm, ctrl):
        return None
    kind = _property_kind(ctrl)
    module_prop = bool(getattr(ctrl, "module_property", True))
    if kind == "radio" and module_prop:
        kind = "combo"
    if kind == "checkbox":
        return ctrl.name, "selection", Call(Ref(ctrl.name), "getSelection", []), "selection"
    if kind == "combo":
        return ctrl.name, "selection", Call(Ref(ctrl.name), "getText", []), "modify"
    if kind == "text":
        return ctrl.name, "modify", Call(Ref(ctrl.name), "getText", []), "modify"
    return None


def _activity_rule_updates(rm: RenderModel, props: list):
    """Build ``updateVisibility`` blocks and the controller widgets to listen to."""
    vis_updates: list = []
    controller_widgets: set = set()
    grid_data = "org.eclipse.swt.layout.GridData"
    for prop in props:
        declared = _activity_rule_declarations(prop)
        for mode, rule in declared:
            local = "_v" if len(declared) == 1 else {
                "visible": "_vis", "enabled": "_en", "required": "_req"}[mode]
            resolved = _activity_rule_controller(rm, props, rule)
            if resolved is None:
                continue
            widget, listen_kind, read_expr, cond_kind = resolved
            cond = _scalar_rule_condition(rule, read_expr, cond_kind)
            if cond is None:
                continue
            controller_widgets.add((widget, listen_kind))
            row = f"{prop.name}Row"
            if mode == "required":
                label = f"{prop.name}Label"
                vis_updates.append(Block((
                    Decl("boolean", local, cond),
                    If(BinOp(Ref(label), "!=", Lit(None)),
                       then=(CallStmt(Call(Ref(label), "setText", [
                           Ternary(Ref(local), Lit(f"{prop.label} *"),
                                   Lit(prop.label))])),)),
                )))
            elif mode == "enabled":
                vis_updates.append(Block((
                    Decl("boolean", local, cond),
                    If(BinOp(Ref(row), "!=", Lit(None)),
                       then=(CallStmt(Call(None, "setEnabledRecursive",
                                           [Ref(row), Ref(local)])),)),
                )))
            else:
                vis_updates.append(Block((
                    Decl("boolean", local, cond),
                    If(BinOp(Ref(row), "!=", Lit(None)),
                       then=(
                           CallStmt(Call(Ref(row), "setVisible", [Ref(local)])),
                           If(BinOp(Call(Ref(row), "getLayoutData", []), "instanceof",
                                    Ref(grid_data)),
                              then=(Assign(Access(Cast(grid_data, Call(
                                  Ref(row), "getLayoutData", [])), "exclude"),
                                  Not(Ref(local))),)),
                       )),
                )))
    return vis_updates, controller_widgets


def _activity_visibility_methods(vis_updates: list) -> list:
    """``updateVisibility()``/``refreshLayout()`` methods, as in shared resources."""
    if not vis_updates:
        return []
    return [
        Method("void", "updateVisibility",
               body=(*vis_updates, CallStmt(Call(None, "refreshLayout", []))),
               modifiers=("private",)),
        Method(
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
            modifiers=("private",)),
    ]


def _activity_rule_listeners(controller_widgets: set) -> list:
    """Controller listeners that re-run ``updateVisibility()`` on change."""
    listeners = []
    selection_listener = Method(
        "void", "widgetSelected",
        params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
        body=(CallStmt(Call(None, "updateVisibility", [])),),
        modifiers=("public",), annotations=("Override",))
    modify_listener = Method(
        "void", "modifyText",
        params=(Param("org.eclipse.swt.events.ModifyEvent", "e"),),
        body=(CallStmt(Call(None, "updateVisibility", [])),),
        modifiers=("public",), annotations=("Override",))
    for widget, listen_kind in sorted(controller_widgets):
        if listen_kind == "selection":
            listeners.append(If(
                BinOp(Ref(widget), "!=", Lit(None)),
                then=(CallStmt(Call(Ref(widget), "addSelectionListener",
                                    [AnonClass("org.eclipse.swt.events.SelectionAdapter",
                                               members=(selection_listener,))])),)))
        else:
            listeners.append(If(
                BinOp(Ref(widget), "!=", Lit(None)),
                then=(CallStmt(Call(Ref(widget), "addModifyListener",
                                    [AnonClass("org.eclipse.swt.events.ModifyListener",
                                               members=(modify_listener,))])),)))
    return listeners
