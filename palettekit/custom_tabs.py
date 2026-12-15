"""Hand-written custom property tabs: stub text and ``plugin.xml`` fragments.

PaletteKit generates the General/Advanced sections itself. A custom tab is
different: the palette author hand-writes the section class, so PaletteKit
creates a compiling skeleton once under ``logic/design/`` (user-owned, never
overwritten), copies it into the design bundle, and registers it in the
design ``plugin.xml`` as a ``propertySection`` belonging to a new
``propertyTab`` whose label is the tab's ``label``.
"""

from __future__ import annotations

from .descriptor import CustomTab
from .java_emitter import java_string
from .render_model import RenderModel, as_render_model


def design_package(rm: RenderModel) -> str:
    palette = rm.palette
    return f"{palette.package}.palette.{palette.name.lower()}.design.{rm.activity.name.lower()}"


def _model_package(rm: RenderModel) -> str:
    palette = rm.palette.name.lower()
    return f"{rm.palette.package}.palette.{palette}.model.{palette}"


def section_class_name(activity_name: str, tab_name: str) -> str:
    return f"{activity_name}{tab_name}Section"


def section_class(rm: RenderModel, tab: CustomTab) -> str:
    return f"{design_package(rm)}.{section_class_name(rm.activity.name, tab.name)}"


def tab_id(rm: RenderModel, tab: CustomTab) -> str:
    palette = rm.palette.name.lower()
    activity = rm.activity.name.lower()
    return f"bw.{palette}.{activity}.{tab.name.lower()}"


def _xml_escape(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _properties_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _example_lines(rm: RenderModel, tab: CustomTab) -> list[str]:
    """Commented example binding the tab's first model property, if any."""
    props = rm.activity.custom_properties(tab.name)
    if not props:
        return [
            "        // No properties are declared on this tab yet. Properties",
            "        // declared with `tab: " + tab.name + "` appear in the activity",
            "        // model only; create their controls here and bind them in",
            "        // initBindings().",
        ]
    prop = props[0]
    camel = _cap(prop.name)
    package_type = f"{rm.palette.name}Package"
    literal = f"{package_type}.eINSTANCE.get{rm.activity.name}_{camel}()"
    lines = [
        f"        // Example: a text control bound to the '{prop.name}' model property.",
        "        // Declare these fields in the class:",
        f"        //     private Text {prop.name};",
        f"        //     private AttributeBindingField {prop.name}Field;",
        "        // Create the control here:",
        f"        //     BWFieldFactory.getInstance().createLabel(parent, {java_string(prop.label)}, true);",
        f"        //     {prop.name} = BWFieldFactory.getInstance().createTextBox(parent);",
        f"        //     {prop.name}Field = BWFieldFactory.getInstance().createAttributeBindingField(",
        f"        //             parent, AttributeBindingField.getAllModes(), {prop.name},",
        "        //             PropertyTypeQnameConstants.STRING_PRIMITIVE, false);",
        f'        //     {prop.name}Field.setDefaultPropertyPrefix("{camel}");',
        "        // Then bind it in initBindings():",
        f"        //     getBindingManager().bind({prop.name}Field, getInput(),",
        f"        //             {literal});",
    ]
    return lines


def render_custom_section_stub(rm: RenderModel, tab: CustomTab) -> str:
    """Compiling skeleton for one hand-written custom-tab section class."""
    rm = as_render_model(rm)
    activity = rm.activity
    cls = section_class_name(activity.name, tab.name)
    model_type = f"{_model_package(rm)}.{activity.name}"
    props = activity.custom_properties(tab.name)
    swt_imports = ["import org.eclipse.swt.widgets.Composite;"]
    bw_imports = [
        "import com.tibco.bw.design.field.BWFieldFactory;",
        "import com.tibco.bw.design.propertysection.AbstractBWTransactionalSection;",
    ]
    model_imports = [f"import {model_type};"]
    if props:
        swt_imports.append("import org.eclipse.swt.widgets.Text;")
        bw_imports = [
            "import com.tibco.bw.design.field.AttributeBindingField;",
            "import com.tibco.bw.design.field.BWFieldFactory;",
            "import com.tibco.bw.design.propertysection.AbstractBWTransactionalSection;",
            "import com.tibco.bw.design.util.PropertyTypeQnameConstants;",
        ]
        model_imports.append(f"import {_model_package(rm)}.{rm.palette.name}Package;")
    lines = [
        f"package {design_package(rm)};",
        "",
        *swt_imports,
        "",
        *bw_imports,
        "",
        *model_imports,
        "",
        "/**",
        f" * The hand-written {tab.name} tab of the {activity.name} activity.",
        " *",
        " * <p>PaletteKit creates this file once under {@code logic/design/} and",
        " * never overwrites it; edit it freely. Properties declared with",
        " * {@code tab: " + tab.name + "} exist in the activity model only, so create",
        " * their controls in {@code doCreateControl} and bind them in",
        " * {@code initBindings()}.</p>",
        " */",
        f"public class {cls} extends AbstractBWTransactionalSection {{",
        "",
        "    @Override",
        "    protected Class<?> getModelClass() {",
        f"        return {activity.name}.class;",
        "    }",
        "",
        "    @Override",
        "    protected void initBindings() {",
        "        // Bind your controls to the model here.",
        "    }",
        "",
        "    @Override",
        "    protected Composite doCreateControl(final Composite root) {",
        "        Composite parent = BWFieldFactory.getInstance().createComposite(root, 2);",
        *_example_lines(rm, tab),
        "        return parent;",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def _property_section_block(rm: RenderModel, tab: CustomTab) -> str:
    cls = _xml_escape(section_class(rm, tab))
    tid = _xml_escape(tab_id(rm, tab))
    return "\n".join([
        "         <propertySection",
        f'               class="{cls}"',
        f'               filter="{cls}"',
        f'               id="{tid}"',
        f'               tab="{tid}">',
        "         </propertySection>",
    ])


def custom_property_sections(rm: RenderModel) -> str:
    """``propertySection`` entries for the custom tabs (empty when none)."""
    rm = as_render_model(rm)
    return "\n".join(_property_section_block(rm, tab) for tab in rm.activity.custom_tabs)


def _property_tab_block(rm: RenderModel, tab: CustomTab) -> str:
    tid = _xml_escape(tab_id(rm, tab))
    return "\n".join([
        "         <propertyTab",
        '               afterTab="tibco.bw.activity.property.tab.general"',
        '               category="primary"',
        f'               id="{tid}"',
        f'               label="%{tid}">',
        "         </propertyTab>",
    ])


def custom_property_tabs(rm: RenderModel) -> str:
    """The ``propertyTabs`` extension for the custom tabs (empty when none)."""
    rm = as_render_model(rm)
    if not rm.activity.custom_tabs:
        return ""
    lines = [
        "   <extension",
        '         point="org.eclipse.ui.views.properties.tabbed.propertyTabs">',
        "      <propertyTabs",
        '            contributorId="com.tibco.bw.core.design.process.editor">',
        *(_property_tab_block(rm, tab) for tab in rm.activity.custom_tabs),
        "      </propertyTabs>",
        "   </extension>",
    ]
    return "\n".join(lines) + "\n"


def custom_tab_labels(rm: RenderModel) -> str:
    """``plugin.properties`` entries resolving the custom tab labels."""
    rm = as_render_model(rm)
    entries = [f"{tab_id(rm, tab)} = {_properties_escape(tab.label)}"
               for tab in rm.activity.custom_tabs]
    return "\n" + "\n".join(entries) if entries else ""
