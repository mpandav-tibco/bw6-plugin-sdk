"""Section/resource-context generation helpers for palette activities."""

from __future__ import annotations

from .descriptor import Descriptor
from .java_emitter import (
    Access, Assign, BinOp, Call, CallStmt, Comment, Field as JavaField, Lit, New, Raw, Ref,
    java_string, render_member, render_statements,
)
from .render_model import RenderModel, as_render_model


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

    def field(type_, name, init=None, modifiers=("private",)):
        return render_member(JavaField(type_, name, init=init, modifiers=modifiers), level=1)

    def stmt(*stmts):
        return render_statements(stmts, level=2)

    def label_create(prop, module: bool):
        return stmt(CallStmt(Call(Ref("BWFieldFactory.getInstance()"), "createLabel",
                                 [Ref("parent"), Lit(prop.label), Lit(module)])))

    def bind(prop, *args):
        return stmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(prop.name), *args])))

    for prop in props:
        camel = prop.name[:1].upper() + prop.name[1:]
        literal = f"{descriptor.palette.name}Package.eINSTANCE.get{a.name}_{camel}()"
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
                qnames.append(field("QName", qn,
                                    init=New("QName", [Lit(ns), Lit(local), Lit(prefix)]),
                                    modifiers=("protected", "static", "final")))
                seen_qnames.add(qn)
            decls.append(field("PropertyField", prop.name))
            binds.append(bind(prop, Ref(literal), Ref("getInput()"),
                              Call(Ref("BWFieldFactory.getInstance()"),
                                   "getPropertyTargetToModelUpdateValueStrategy", []),
                              Lit(None)))
            creates.append(label_create(prop, True))
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createPropertyField",
                [Ref("parent"), Ref("BWDesignConstants.PROPERTY"), Ref(qn)]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setDefaultPropertyPrefix", [Lit(camel)]))))
            if prop.tooltip:
                creates.append(stmt(CallStmt(Call(
                    Call(Call(Ref(prop.name), "getViewer", []), "getControl", []),
                    "setToolTipText", [Lit(prop.tooltip)]))))
            continue

        # Boolean -> checkbox (or module-property boolean field)
        if ptype in ("boolean", "bool") or control == "checkbox":
            if module_prop and control != "checkbox":
                qn = _qname_const_name(prop.name)
                if qn not in seen_qnames:
                    qnames.append(field("QName", qn,
                                        init=Ref("PropertyTypeQnameConstants.BOOLEAN_PRIMITIVE"),
                                        modifiers=("protected", "static", "final")))
                    seen_qnames.add(qn)
                decls.append(field("PropertyField", prop.name))
                binds.append(bind(prop, Ref(literal), Ref("getInput()"),
                                  Call(Ref("BWFieldFactory.getInstance()"),
                                       "getPropertyTargetToModelUpdateValueStrategy", []),
                                  Lit(None)))
                creates.append(label_create(prop, True))
                creates.append(stmt(Assign(Ref(prop.name), Call(
                    Ref("BWFieldFactory.getInstance()"), "createPropertyField",
                    [Ref("parent"), Ref("BWDesignConstants.PROPERTY"), Ref(qn)]))))
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "setDefaultPropertyPrefix", [Lit(camel)]))))
                if prop.tooltip:
                    creates.append(stmt(CallStmt(Call(
                        Call(Call(Ref(prop.name), "getViewer", []), "getControl", []),
                        "setToolTipText", [Lit(prop.tooltip)]))))
            else:
                decls.append(field("Button", prop.name))
                binds.append(bind(prop, Ref(literal), Ref("getInput()"), Lit(None), Lit(None)))
                creates.append(label_create(prop, False))
                creates.append(stmt(Assign(Ref(prop.name), Call(
                    Ref("BWFieldFactory.getInstance()"), "createCheckBox", [Ref("parent")]))))
                if prop.tooltip:
                    creates.append(stmt(CallStmt(Call(Ref(prop.name), "setToolTipText",
                                                     [Lit(prop.tooltip)]))))
            continue

        # Enum/combo
        if enum_vals and (control in (None, "", "combo")):
            decls.append(field("CCombo", prop.name))
            binds.append(bind(prop, Ref("getInput()"), Ref(literal)))
            creates.append(label_create(prop, True))
            creates.append(stmt(Assign(Ref(prop.name), New(
                "org.eclipse.swt.custom.CCombo",
                [Ref("parent"), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|",
                                      Ref("org.eclipse.swt.SWT.READ_ONLY"))]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setLayoutData", [New(
                "org.eclipse.swt.layout.GridData",
                [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
                 Lit(True), Lit(False)])]))))
            for ev in enum_vals:
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "add", [Lit(ev)]))))
            if prop.tooltip:
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "setToolTipText",
                                                 [Lit(prop.tooltip)]))))
            continue

        # Radio (enum + control=radio)
        if enum_vals and control == "radio":
            group_name = prop.name + "Group"
            decls.append(field("org.eclipse.swt.widgets.Composite", group_name))
            for i, ev in enumerate(enum_vals):
                decls.append(field("org.eclipse.swt.widgets.Button", f"{prop.name}Radio{i}"))
            creates.append(label_create(prop, True))
            creates.append(stmt(Assign(Ref(group_name), New(
                "org.eclipse.swt.widgets.Composite",
                [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")]))))
            creates.append(stmt(CallStmt(Call(Ref(group_name), "setLayout", [New(
                "org.eclipse.swt.layout.RowLayout",
                [Ref("org.eclipse.swt.SWT.HORIZONTAL")])]))))
            creates.append(stmt(CallStmt(Call(Ref(group_name), "setLayoutData", [New(
                "org.eclipse.swt.layout.GridData",
                [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
                 Lit(True), Lit(False)])]))))
            for i, ev in enumerate(enum_vals):
                creates.append(stmt(Assign(Ref(f"{prop.name}Radio{i}"), New(
                    "org.eclipse.swt.widgets.Button",
                    [Ref(group_name), Ref("org.eclipse.swt.SWT.RADIO")]))))
                creates.append(stmt(CallStmt(Call(Ref(f"{prop.name}Radio{i}"), "setText",
                                                 [Lit(ev)]))))
                if prop.tooltip:
                    creates.append(stmt(CallStmt(Call(Ref(f"{prop.name}Radio{i}"),
                                                     "setToolTipText", [Lit(prop.tooltip)]))))
            # manual binding: set selection from model and listen
            binds.append(stmt(Comment(f"radio binding for {prop.name}")))
            for i, ev in enumerate(enum_vals):
                binds.append(stmt(CallStmt(Call(
                    Ref(f"{prop.name}Radio{i}"), "setSelection",
                    [Call(Ref(java_string(ev)), "equals",
                          [Call(Ref("String"), "valueOf",
                                [Call(Ref("getInput()"), "eGet", [Ref(literal)])])])]))))
                binds.append(render_statements([Raw(
                    f'{prop.name}Radio{i}.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() '
                    f'{{ @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) '
                    f'{{ if ({prop.name}Radio{i}.getSelection()) '
                    f'{{ getInput().eSet({literal}, {java_string(ev)}); }} }} }});'
                )], level=2))
            continue

        # Password/string with module property (default)
        if module_prop:
            qn = _qname_const_name(prop.name)
            qname_type = ("PropertyTypeQnameConstants.PASSWORD_PRIMITIVE"
                          if ptype == "password" else "PropertyTypeQnameConstants.STRING_PRIMITIVE")
            if qn not in seen_qnames:
                qnames.append(field("QName", qn, init=Ref(qname_type),
                                    modifiers=("protected", "static", "final")))
                seen_qnames.add(qn)
            decls.append(field("PropertyField", prop.name))
            binds.append(bind(prop, Ref(literal), Ref("getInput()"),
                              Call(Ref("BWFieldFactory.getInstance()"),
                                   "getPropertyTargetToModelUpdateValueStrategy", []),
                              Lit(None)))
            creates.append(label_create(prop, True))
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createPropertyField",
                [Ref("parent"), Ref("BWDesignConstants.PROPERTY"), Ref(qn)]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setDefaultPropertyPrefix", [Lit(camel)]))))
            if prop.tooltip:
                creates.append(stmt(CallStmt(Call(
                    Call(Call(Ref(prop.name), "getViewer", []), "getControl", []),
                    "setToolTipText", [Lit(prop.tooltip)]))))
        else:
            decls.append(field("Text", prop.name))
            binds.append(bind(prop, Ref(literal), Ref("getInput()"), Lit(None), Lit(None)))
            creates.append(label_create(prop, True))
            method = "createPasswordField" if ptype == "password" else "createTextBox"
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), method, [Ref("parent")]))))
            if prop.tooltip:
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "setToolTipText",
                                                 [Lit(prop.tooltip)]))))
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
    # A resource that lets the user pick other BW shared resources hands them to the activity as
    # com.tibco.bw.sharedresource.runtime.ResourceReference, so the activity bundle must see that package.
    shared = next((r for r in getattr(descriptor, "shared_resources", []) or [] if r.name == rname), None)
    picks_resources = shared is not None and any(getattr(f, "resource_type", None) for f in _all_fields(shared.fields))
    sr_runtime_import = ',\n com.tibco.bw.sharedresource.runtime;version="[6.0.0,7.0.0)"' if picks_resources else ""
    return {
        "RESOURCE_CLASS": cls,
        "RESOURCE_PACKAGE": pkg,
        "RESOURCE_IMPORT": f"import {pkg}.{cls};" if pkg and cls else "",
        "RESOURCE_RUNTIME_IMPORT": (f',\n {pkg};version="[{descriptor.palette.version},2.0.0)"' if pkg else "") + sr_runtime_import,
        "RESOURCE_PROPERTY_GETTER": getter,
        "RESOURCE_NAME": rname,
    }


def _all_fields(fields):
    """Fields of a shared resource including those nested in object fields."""
    for f in fields:
        yield f
        yield from _all_fields(getattr(f, "fields", None) or [])
