"""Section/resource-context generation helpers for palette activities."""

from __future__ import annotations

from .descriptor import Descriptor
from .render_model import RenderModel, as_render_model


def _java_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t") + '"'


def _java_literal(value: str) -> str:
    return _java_string(value)


def _qname_const_name(prop_name: str) -> str:
    return prop_name.upper() + "_QNAME"


def _resource_qname(rm: RenderModel, resource_name: str | None) -> tuple[str, str, str]:
    # Resolve to declared shared resource when present; fall back to BW JavaGlobalInstance.
    if resource_name:
        for r in rm.shared_resources:
            if r.name == resource_name:
                ns = f"{rm.palette.namespace}/sharedresource/{r.name.lower()}"
                return ns, r.name, r.name.lower()
    return "http://ns.tibco.com/bw/palette/javasharedresource", "JavaGlobalInstanceResource", "javasharedresource"


def _prop_is_resource_ref(rm: RenderModel, prop) -> bool:
    a = rm.activity
    # explicit per-property resource/resourceType wins; else activity-level resource applies to first general property
    if getattr(prop, 'resource', None) or getattr(prop, 'resource_type', None):
        return True
    if a.resource and prop == (a.general_properties[0] if a.general_properties else a.property):
        return True
    return False


def _prop_resource_name(rm: RenderModel, prop) -> str | None:
    a = rm.activity
    if getattr(prop, 'resource', None):
        return prop.resource
    if a.resource and prop == (a.general_properties[0] if a.general_properties else a.property):
        return a.resource
    return None


def section_code(rm: RenderModel, props: list) -> dict[str, str]:
    rm = as_render_model(rm)
    a = rm.activity
    descriptor = rm.descriptor
    decls = []
    binds = []
    creates = []
    qnames = []
    seen_qnames = set()
    for prop in props:
        camel = prop.name[:1].upper() + prop.name[1:]
        literal = f"{descriptor.palette.name}Package.eINSTANCE.get{a.name}_{camel}()"
        label = _java_literal(prop.label)
        tooltip = _java_literal(prop.tooltip)
        ptype = getattr(prop, "type", "string")
        control = getattr(prop, "control", None)
        enum_vals = list(getattr(prop, "enum", []) or [])
        module_prop = bool(getattr(prop, "module_property", True))

        if _prop_is_resource_ref(rm, prop):
            rname = _prop_resource_name(rm, prop)
            rtype = getattr(prop, "resource_type", None)
            if rtype:
                # external BW shared resource QName: {ns}LocalName
                if rtype.startswith("{") and "}" in rtype:
                    ns, local = rtype[1:].split("}", 1)
                    prefix = local.lower()
                else:
                    ns, local, prefix = rtype, rtype, rtype.lower()
            else:
                ns, local, prefix = _resource_qname(rm, rname)
            qn = _qname_const_name(prop.name)
            if qn not in seen_qnames:
                qnames.append(f'    protected static final QName {qn} = new QName("{ns}", "{local}", "{prefix}");')
                seen_qnames.add(qn)
            decls.append(f"    private PropertyField {prop.name};")
            binds.append(
                f"        getBindingManager().bind({prop.name}, {literal}, getInput(), "
                "BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);")
            creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
            creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, {qn});")
            creates.append(f'        {prop.name}.setDefaultPropertyPrefix("{camel}");')
            if prop.tooltip:
                creates.append(f'        {prop.name}.getViewer().getControl().setToolTipText({tooltip});')
            continue

        # Boolean -> checkbox (or module-property boolean field)
        if ptype in ("boolean", "bool") or control == "checkbox":
            if module_prop and control != "checkbox":
                qn = _qname_const_name(prop.name)
                if qn not in seen_qnames:
                    qnames.append(f'    protected static final QName {qn} = PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE;')
                    seen_qnames.add(qn)
                decls.append(f"    private PropertyField {prop.name};")
                binds.append(
                    f"        getBindingManager().bind({prop.name}, {literal}, getInput(), "
                    "BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);")
                creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
                creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, {qn});")
                creates.append(f'        {prop.name}.setDefaultPropertyPrefix("{camel}");')
                if prop.tooltip:
                    creates.append(f'        {prop.name}.getViewer().getControl().setToolTipText({tooltip});')
            else:
                decls.append(f"    private Button {prop.name};")
                binds.append(f"        getBindingManager().bind({prop.name}, {literal}, getInput(), null, null);")
                creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, false);')
                creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createCheckBox(parent);")
                if prop.tooltip:
                    creates.append(f'        {prop.name}.setToolTipText({tooltip});')
            continue

        # Enum/combo
        if enum_vals and (control in (None, "", "combo")):
            decls.append(f"    private CCombo {prop.name};")
            binds.append(f"        getBindingManager().bind({prop.name}, getInput(), {literal});")
            creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
            creates.append(f"        {prop.name} = new org.eclipse.swt.custom.CCombo(parent, org.eclipse.swt.SWT.BORDER | org.eclipse.swt.SWT.READ_ONLY);")
            creates.append(f"        {prop.name}.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));")
            for ev in enum_vals:
                creates.append(f'        {prop.name}.add({_java_literal(ev)});')
            if prop.tooltip:
                creates.append(f'        {prop.name}.setToolTipText({tooltip});')
            continue

        # Radio (enum + control=radio)
        if enum_vals and control == "radio":
            group_name = prop.name + "Group"
            decls.append(f"    private org.eclipse.swt.widgets.Composite {group_name};")
            for i, ev in enumerate(enum_vals):
                decls.append(f"    private org.eclipse.swt.widgets.Button {prop.name}Radio{i};")
            creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
            creates.append(f"        {group_name} = new org.eclipse.swt.widgets.Composite(parent, org.eclipse.swt.SWT.NONE);")
            creates.append(f"        {group_name}.setLayout(new org.eclipse.swt.layout.RowLayout(org.eclipse.swt.SWT.HORIZONTAL));")
            creates.append(f"        {group_name}.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));")
            for i, ev in enumerate(enum_vals):
                creates.append(f"        {prop.name}Radio{i} = new org.eclipse.swt.widgets.Button({group_name}, org.eclipse.swt.SWT.RADIO);")
                creates.append(f"        {prop.name}Radio{i}.setText({_java_literal(ev)});")
                if prop.tooltip:
                    creates.append(f"        {prop.name}Radio{i}.setToolTipText({tooltip});")
            # manual binding: set selection from model and listen
            binds.append(f"        // radio binding for {prop.name}")
            for i, ev in enumerate(enum_vals):
                binds.append(f"        {prop.name}Radio{i}.setSelection({_java_literal(ev)}.equals(String.valueOf(getInput().eGet({literal}))));")
                binds.append(f"        {prop.name}Radio{i}.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{ @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{ if ({prop.name}Radio{i}.getSelection()) {{ getInput().eSet({literal}, {_java_literal(ev)}); }} }} }});")
            continue

        # Password/string with module property (default)
        if module_prop:
            qn = _qname_const_name(prop.name)
            qname_type = "PropertyTypeQnameConstants.PASSWORD_PRIMITIVE" if ptype == "password" else "PropertyTypeQnameConstants.STRING_PRIMITIVE"
            if qn not in seen_qnames:
                qnames.append(f'    protected static final QName {qn} = {qname_type};')
                seen_qnames.add(qn)
            decls.append(f"    private PropertyField {prop.name};")
            binds.append(
                f"        getBindingManager().bind({prop.name}, {literal}, getInput(), "
                "BWFieldFactory.getInstance().getPropertyTargetToModelUpdateValueStrategy(), null);")
            creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
            creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createPropertyField(parent, BWDesignConstants.PROPERTY, {qn});")
            creates.append(f'        {prop.name}.setDefaultPropertyPrefix("{camel}");')
            if prop.tooltip:
                creates.append(f'        {prop.name}.getViewer().getControl().setToolTipText({tooltip});')
        else:
            if ptype == "password":
                decls.append(f"    private Text {prop.name};")
                binds.append(f"        getBindingManager().bind({prop.name}, {literal}, getInput(), null, null);")
                creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
                creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createPasswordField(parent);")
            else:
                decls.append(f"    private Text {prop.name};")
                binds.append(f"        getBindingManager().bind({prop.name}, {literal}, getInput(), null, null);")
                creates.append(f'        BWFieldFactory.getInstance().createLabel(parent, {label}, true);')
                creates.append(f"        {prop.name} = BWFieldFactory.getInstance().createTextBox(parent);")
            if prop.tooltip:
                creates.append(f'        {prop.name}.setToolTipText({tooltip});')
    return {
        "qnames": "\n".join(qnames),
        "decl": "\n".join(decls) if decls else "    // no properties",
        "bind": "\n".join(binds) if binds else "        // no properties",
        "create": "\n".join(creates) if creates else "        // no properties",
    }


def resource_runtime_ctx(rm: RenderModel | Descriptor) -> dict[str, str]:
    rm = as_render_model(rm)
    descriptor = rm.descriptor
    a = rm.activity
    rname = a.resource
    if not rname:
        # try property-level ref
        for p in a.properties:
            rn = getattr(p, "resource", None) or getattr(p, "resource_ref", None)
            if rn:
                rname = rn
                break
    if not rname:
        return {
            "RESOURCE_CLASS": "",
            "RESOURCE_PACKAGE": "",
            "RESOURCE_IMPORT": "",
            "RESOURCE_RUNTIME_IMPORT": "",
            "RESOURCE_PROPERTY_GETTER": "get" + (a.property.name[:1].upper() + a.property.name[1:]),
            "RESOURCE_NAME": "",
        }
    pkg = f"{descriptor.palette.package}.sharedresource.{rname.lower()}.runtime" if rname else ""
    cls = f"{rname}Resource" if rname else ""
    # find ref property
    ref_prop = None
    for p in a.properties:
        if getattr(p, "resource", None) == rname or getattr(p, "resource_ref", None) == rname:
            ref_prop = p
            break
    if ref_prop is None:
        # common convention: property name equals lowercased resource name
        for p in a.properties:
            if p.name.lower() == rname.lower()[:1].lower() + rname[1:].lower() or p.name.lower() == rname.lower():
                ref_prop = p
                break
    if ref_prop is None and a.properties:
        ref_prop = a.properties[0]
    getter = "get" + (ref_prop.name[:1].upper() + ref_prop.name[1:]) if ref_prop else "getProperty"
    return {
        "RESOURCE_CLASS": cls,
        "RESOURCE_PACKAGE": pkg,
        "RESOURCE_IMPORT": f"import {pkg}.{cls};" if pkg and cls else "",
        "RESOURCE_RUNTIME_IMPORT": f',\n {pkg};version="[{descriptor.palette.version},2.0.0)"' if pkg else "",
        "RESOURCE_PROPERTY_GETTER": getter,
        "RESOURCE_NAME": rname,
    }
