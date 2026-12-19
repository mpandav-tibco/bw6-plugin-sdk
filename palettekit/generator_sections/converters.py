"""Control converter code generation for spinner/check-box bindings."""

from __future__ import annotations

from ..custom_tabs import design_package
from ..render_model import RenderModel, as_render_model
from .helpers import _CONVERTER_METHODS, _prop_is_resource_ref, _property_kind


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
