"""Model bindings, including the ControlConverters helpers for spinner/check-box values."""

from __future__ import annotations

from ..custom_tabs import design_package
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
from ..render_model import RenderModel, as_render_model
from .context import _PropContext, _SectionContext
from .kinds import _primitive_qname, _property_kind
from .resources import _prop_is_resource_ref

# Control kinds whose SWT value type differs from the string-typed model
# attribute, mapped to the (target-to-model, model-to-target) converter
# helpers of the generated ControlConverters class. A spinner's selection is
# an Integer and a check box's is a Boolean, while the ecore attribute is an
# EString (see _ecore_type in generator_model).
_CONVERTER_METHODS = {
    "spinner": ("spinnerTargetToModel", "spinnerModelToTarget"),
    "checkbox": ("checkBoxTargetToModel", "checkBoxModelToTarget"),
}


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


def _binds_converted_control(rm: RenderModel, prop) -> bool:
    """Whether this property's binding is the converter (spinner/check box) one."""
    if _prop_is_resource_ref(rm, prop):
        return False  # becomes a PropertyField, whatever its type
    kind = _property_kind(prop)
    if kind == "radio" and bool(getattr(prop, "module_property", True)):
        kind = "combo"  # no module-property radio primitive
    return kind in _CONVERTER_METHODS


def control_converters_needed(rm: RenderModel) -> bool:
    """Whether a generated section binds a spinner or a check box."""
    return any(_binds_converted_control(rm, p)
               for p in (*rm.activity.general_properties, *rm.activity.advanced_properties))


def control_converters_code(rm: RenderModel) -> str:
    """Java helper converting spinner/check-box values to and from the string model."""
    rm = as_render_model(rm)
    return "\n".join([
        f"package {design_package(rm)};",
        "",
        "/**",
        " * Converters between the editor controls and the string-typed activity model.",
        " *",
        " * <p>Spinner and check-box properties are stored as EString attributes, but the",
        " * SWT controls expose an Integer or Boolean selection. These update strategies",
        " * convert between the two so the model always holds a string.</p>",
        " */",
        "public final class ControlConverters {",
        "",
        "    private ControlConverters() {",
        "    }",
        "",
        "    /** Spinner selection to the model string. */",
        "    public static org.eclipse.core.databinding.UpdateValueStrategy spinnerTargetToModel() {",
        "        org.eclipse.core.databinding.UpdateValueStrategy strategy =",
        "                new org.eclipse.core.databinding.UpdateValueStrategy();",
        "        strategy.setConverter(new org.eclipse.core.databinding.conversion.Converter<Integer, String>(",
        "                Integer.class, String.class) {",
        "            @Override",
        "            public String convert(Integer fromObject) {",
        "                return fromObject == null ? \"0\" : String.valueOf(fromObject);",
        "            }",
        "        });",
        "        return strategy;",
        "    }",
        "",
        "    /** Model string to the spinner selection (empty or invalid text is 0). */",
        "    public static org.eclipse.core.databinding.UpdateValueStrategy spinnerModelToTarget() {",
        "        org.eclipse.core.databinding.UpdateValueStrategy strategy =",
        "                new org.eclipse.core.databinding.UpdateValueStrategy();",
        "        strategy.setConverter(new org.eclipse.core.databinding.conversion.Converter<String, Integer>(",
        "                String.class, Integer.class) {",
        "            @Override",
        "            public Integer convert(String fromObject) {",
        "                if (fromObject == null || fromObject.trim().isEmpty()) {",
        "                    return Integer.valueOf(0);",
        "                }",
        "                try {",
        "                    return Integer.valueOf(fromObject.trim());",
        "                } catch (NumberFormatException e) {",
        "                    return Integer.valueOf(0);",
        "                }",
        "            }",
        "        });",
        "        return strategy;",
        "    }",
        "",
        "    /** Check-box selection to the model string (\"true\" or \"false\"). */",
        "    public static org.eclipse.core.databinding.UpdateValueStrategy checkBoxTargetToModel() {",
        "        org.eclipse.core.databinding.UpdateValueStrategy strategy =",
        "                new org.eclipse.core.databinding.UpdateValueStrategy();",
        "        strategy.setConverter(new org.eclipse.core.databinding.conversion.Converter<Boolean, String>(",
        "                Boolean.class, String.class) {",
        "            @Override",
        "            public String convert(Boolean fromObject) {",
        "                return Boolean.toString(Boolean.TRUE.equals(fromObject));",
        "            }",
        "        });",
        "        return strategy;",
        "    }",
        "",
        "    /** Model string to the check-box selection (null and anything but \"true\" are false). */",
        "    public static org.eclipse.core.databinding.UpdateValueStrategy checkBoxModelToTarget() {",
        "        org.eclipse.core.databinding.UpdateValueStrategy strategy =",
        "                new org.eclipse.core.databinding.UpdateValueStrategy();",
        "        strategy.setConverter(new org.eclipse.core.databinding.conversion.Converter<String, Boolean>(",
        "                String.class, Boolean.class) {",
        "            @Override",
        "            public Boolean convert(String fromObject) {",
        "                return Boolean.valueOf(Boolean.parseBoolean(fromObject));",
        "            }",
        "        });",
        "        return strategy;",
        "    }",
        "}",
        "",
    ])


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
