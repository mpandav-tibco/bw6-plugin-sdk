"""Per-property orchestration and control bindings."""

from __future__ import annotations

from ..java_emitter import (
    AnonClass,
    Assign,
    Call,
    CallStmt,
    Expr,
    Lit,
    Method,
    Param,
    Raw,
    Ref,
)
from .buttons import _emit_plain_control
from .contexts import _PropContext, _SectionContext
from .controls import _emit_radio, _emit_resource_ref
from .helpers import _CONVERTER_METHODS, _primitive_qname, _prop_is_resource_ref


def _emit_datetime_binding(ctx: _SectionContext, pc: _PropContext) -> None:
    """Manual binding for datetime: CalenderTimeField has no value property."""
    prop = pc.prop
    ctx.binds.append(ctx.statements(CallStmt(Call(None, f"sync{pc.camel}FromModel"))))
    listener = AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
        Method("void", "widgetSelected",
               params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
               body=(CallStmt(Call(None, f"store{pc.camel}ToModel")),),
               modifiers=("public",), annotations=("Override",)),))
    for accessor in ("getCalenderDate", "getTime"):
        ctx.binds.append(ctx.statements(CallStmt(Call(
            Call(Ref(prop.name), accessor, []), "addSelectionListener", [listener]))))


def _bind_control(ctx: _SectionContext, control: Expr, feature: Expr, kind: str) -> str:
    """Bind a control to its model attribute, converting spinner/check-box values.

    The spinner and check-box SWT observables carry an Integer/Boolean while
    the ecore attribute is an EString, so those two kinds use the five-argument
    ``bind(Control, EStructuralFeature, EObject, targetToModel, modelToTarget)``
    overload with converters. Every other control keeps the three-argument
    overload (control, model object, feature).
    """
    if kind in _CONVERTER_METHODS:
        target_to_model, model_to_target = _CONVERTER_METHODS[kind]
        return ctx.statements(CallStmt(Call(
            Ref("getBindingManager()"), "bind",
            [control, feature, Ref("getInput()"),
             Call(Ref("ControlConverters"), target_to_model, []),
             Call(Ref("ControlConverters"), model_to_target, [])])))
    return ctx.statements(CallStmt(Call(
        Ref("getBindingManager()"), "bind", [control, Ref("getInput()"), feature])))

def _emit_binding(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    if pc.kind == "button":
        return  # no model attribute to bind; clicks go to the handler
    if pc.kind == "datetime":
        _emit_datetime_binding(ctx, pc)
        return
    if pc.kind == "table":
        activity = ctx.rm.activity.name
        ctx.binds.append(ctx.statements(Raw(
            f"if ({prop.name} != null && getInput() instanceof {activity}) {{\n"
            f"    {prop.name}.getViewer().setInput((({activity}) getInput()).get{pc.camel}());\n"
            "}")))
        return
    if pc.kind == "activityReference":
        ctx.binds.append(ctx.bind_call(
            prop, Ref(pc.literal), Ref("getInput()"),
            Call(Ref("BWFieldFactory.getInstance()"),
                 "getActivityTargetToModelUpdateValueStrategy", []), Lit(None)))
        return
    if pc.module_prop:
        wrapper = prop.name + "Field"
        ctx.decls.append(ctx.field_decl("AttributeBindingField", wrapper))
        ctx.creates.append(ctx.statements(Assign(Ref(wrapper), Call(
            Ref("BWFieldFactory.getInstance()"), "createAttributeBindingField",
            [Ref(pc.parent_name), Ref("AttributeBindingField.getAllModes()"), Ref(prop.name),
             Ref(f"PropertyTypeQnameConstants.{_primitive_qname(prop, pc.kind)}"), Lit(False)]))))
        ctx.creates.append(ctx.statements(CallStmt(Call(
            Ref(wrapper), "setDefaultPropertyPrefix", [Lit(pc.camel)]))))
        ctx.binds.append(_bind_control(ctx, Ref(wrapper), Ref(pc.literal), pc.kind))
    else:
        ctx.binds.append(_bind_control(ctx, Ref(prop.name), Ref(pc.literal), pc.kind))


def _emit_property(ctx: _SectionContext, pc: _PropContext) -> None:
    if _prop_is_resource_ref(ctx.rm, pc.prop):
        _emit_resource_ref(ctx, pc)
        return
    if pc.kind == "radio":
        _emit_radio(ctx, pc)
        return
    if pc.kind == "button":
        # The tooltip is the createButton argument; nothing else to emit.
        _emit_plain_control(ctx, pc)
        _emit_binding(ctx, pc)
        return
    _emit_plain_control(ctx, pc)
    tip = ctx.tooltip(pc.prop.name, pc.prop)
    if tip:
        ctx.creates.append(tip)
    _emit_binding(ctx, pc)
