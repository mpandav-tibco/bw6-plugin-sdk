"""Section/resource-context generation helpers for palette activities."""

from __future__ import annotations

from .descriptor import Descriptor
from .java_emitter import (
    Access,
    AnonClass,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Comment,
    Decl,
    If,
    Lit,
    Method,
    New,
    Not,
    Param,
    Raw,
    Ref,
    Return,
    Ternary,
    While,
    java_string,
    render_member,
    render_statements,
)
from .java_emitter import Field as JavaField
from .render_model import RenderModel, as_render_model
from .sharedresource.sections import _scalar_enable_helper, _scalar_rule_condition

_SPINNER_TYPES = {"int", "integer", "short"}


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


def _looks_like_plain_property(prop) -> bool:
    """True when a property declares its own control instead of a resource ref."""
    return bool(getattr(prop, "control", None)
                or getattr(prop, "enum", None)
                or getattr(prop, "values_from", None))


def _prop_is_resource_ref(rm: RenderModel, prop) -> bool:
    a = rm.activity
    # Explicit per-property resource/resourceType always wins.
    if getattr(prop, 'resource', None) or getattr(prop, 'resource_type', None):
        return True
    # Activity-level resource applies to the first general property only when
    # that property does not declare a control of its own (a combo, spinner,
    # enum, ... must never silently become a resource chooser).
    return bool(a.resource and not _looks_like_plain_property(prop)
                and prop == (a.general_properties[0] if a.general_properties else a.property))


def _prop_resource_name(rm: RenderModel, prop) -> str | None:
    a = rm.activity
    if getattr(prop, 'resource', None):
        return prop.resource
    if a.resource and not _looks_like_plain_property(prop) \
            and prop == (a.general_properties[0] if a.general_properties else a.property):
        return a.resource
    return None


def _property_kind(prop) -> str:
    """Pick the native SWT control for a property (before module wrapping)."""
    ptype = getattr(prop, "type", "string")
    control = (getattr(prop, "control", None) or "").lower()
    enum = list(getattr(prop, "enum", []) or [])
    values_from = getattr(prop, "values_from", None)
    if ptype in ("boolean", "bool") or control == "checkbox":
        return "checkbox"
    if control == "radio":
        return "radio"
    if control == "spinner" or (ptype in _SPINNER_TYPES and not control):
        return "spinner"
    if control == "combo" or enum or values_from:
        return "combo"
    if control == "password" or ptype == "password":
        return "password"
    return "text"


def _primitive_qname(prop, kind: str) -> str:
    ptype = getattr(prop, "type", "string")
    if kind == "checkbox":
        return "BOOLEAN_PRIMITIVE"
    if kind == "spinner":
        return "INTEGER_PRIMITIVE"
    if kind == "password":
        return "PASSWORD_PRIMITIVE"
    if ptype in ("double", "float", "decimal"):
        return "DOUBLE_PRIMITIVE"
    return "STRING_PRIMITIVE"


def _populate_method(control: str, camel: str, prop, literal: str, activity_name: str) -> str:
    """Java helper that fills a combo from a property or shared-resource field."""
    source = prop.values_from
    lines = [
        f"    private void populate{camel}Values() {{",
        f"        if ({control} == null || {control}.isDisposed()) {{",
        "            return;",
        "        }",
        f"        if (!(getInput() instanceof {activity_name})) {{",
        "            return;",
        "        }",
        f"        {activity_name} _model = ({activity_name}) getInput();",
        f"        String _current = _model.get{camel}();",
        f"        {control}.removeAll();",
        "        Object _value = null;",
    ]
    if source.resource:
        lines += [
            '        org.eclipse.emf.ecore.EObject _resource = '
            'com.tibco.bw.design.util.BWResourceUtil.getSharedResourceEObject('
            f'getInput(), "{source.resource}");',
            "        if (_resource != null) {",
            "            org.eclipse.emf.ecore.EStructuralFeature _feature = "
            f'_resource.eClass().getEStructuralFeature("{source.field}");',
            "            if (_feature != null) {",
            "                _value = _resource.eGet(_feature);",
            "            }",
            "        }",
        ]
    else:
        lines.append(f"        _value = getInput().eGet({literal});")
    lines += [
        "        if (_value instanceof java.util.Collection<?>) {",
        "            for (Object _item : (java.util.Collection<?>) _value) {",
        "                if (_item != null) {",
        f"                    {control}.add(String.valueOf(_item));",
        "                }",
        "            }",
        "        } else if (_value != null) {",
        '            for (String _item : String.valueOf(_value).split("[,;\\\\n]")) {',
        "                if (!_item.trim().isEmpty()) {",
        f"                    {control}.add(_item.trim());",
        "                }",
        "            }",
        "        }",
        "        if (_current != null && !_current.isEmpty()) {",
        f"            int _index = {control}.indexOf(_current);",
        "            if (_index < 0) {",
        f"                {control}.add(_current);",
        f"                _index = {control}.indexOf(_current);",
        "            }",
        f"            {control}.select(_index);",
        "        }",
        "    }",
    ]
    return "\n".join(lines)


def _source_features(rm: RenderModel, prop) -> list[str]:
    """EMF feature literals whose change should repopulate a valuesFrom combo."""
    a = rm.activity
    descriptor = rm.descriptor
    source = prop.values_from

    def literal(p) -> str:
        camel = p.name[:1].upper() + p.name[1:]
        return f"{descriptor.palette.name}Package.eINSTANCE.get{a.name}_{camel}()"

    if source.property:
        match = next((p for p in a.properties if p.name == source.property), None)
        return [literal(match)] if match else []
    if source.resource:
        match = next((p for p in a.properties
                      if _prop_is_resource_ref(rm, p)
                      and _prop_resource_name(rm, p) == source.resource), None)
        return [literal(match)] if match else []
    return []


def _values_refresh_code(rm: RenderModel, props: list) -> tuple[str, bool]:
    """Refresh code for valuesFrom combos: a refresh() hook plus a model adapter.

    Returns the Java helper block and whether the ``watchValues`` call is needed.
    The adapter repopulates a combo when its source property (or the shared
    resource reference it reads) changes; refresh() covers everything else,
    such as a shared-resource editor changing a field value.
    """
    dynamic = [p for p in props if getattr(p, "values_from", None)]
    if not dynamic:
        return "", False
    features: list[str] = []
    for prop in dynamic:
        for feature in _source_features(rm, prop):
            if feature not in features:
                features.append(feature)
    dispatch = "\n".join(
        f"        if ({p.name} != null && !{p.name}.isDisposed()) {{\n"
        f"            populate{p.name[:1].upper() + p.name[1:]}Values();\n"
        "        }"
        for p in dynamic
    )
    lines = [
        "    private org.eclipse.emf.common.notify.Adapter valuesRefreshAdapter;",
        "    private org.eclipse.emf.ecore.EObject valuesRefreshInput;",
        "",
        "    private void refreshValues() {",
        dispatch,
        "    }",
        "",
        "    @Override",
        "    public void refresh() {",
        "        super.refresh();",
        "        watchValues();",
        "        refreshValues();",
        "    }",
    ]
    if features:
        condition = "\n                || ".join(f"_feature == {f}" for f in features)
        lines += [
            "",
            "    private void watchValues() {",
            "        if (valuesRefreshInput == getInput()) {",
            "            return;",
            "        }",
            "        if (valuesRefreshAdapter != null && valuesRefreshInput != null) {",
            "            valuesRefreshInput.eAdapters().remove(valuesRefreshAdapter);",
            "            valuesRefreshAdapter = null;",
            "        }",
            "        valuesRefreshInput = getInput();",
            "        if (valuesRefreshInput == null) {",
            "            return;",
            "        }",
            "        valuesRefreshAdapter = new org.eclipse.emf.common.notify.Adapter() {",
            "            @Override",
            "            public void notifyChanged(org.eclipse.emf.common.notify.Notification notification) {",
            "                Object _feature = notification.getFeature();",
            f"                if ({condition}) {{",
            "                    refreshValues();",
            "                }",
            "            }",
            "",
            "            @Override",
            "            public org.eclipse.emf.common.notify.Notifier getTarget() {",
            "                return valuesRefreshInput;",
            "            }",
            "",
            "            @Override",
            "            public void setTarget(org.eclipse.emf.common.notify.Notifier target) {",
            "            }",
            "",
            "            @Override",
            "            public boolean isAdapterForType(Object type) {",
            "                return false;",
            "            }",
            "        };",
            "        valuesRefreshInput.eAdapters().add(valuesRefreshAdapter);",
            "    }",
            "",
            "    @Override",
            "    public void dispose() {",
            "        if (valuesRefreshAdapter != null && valuesRefreshInput != null) {",
            "            valuesRefreshInput.eAdapters().remove(valuesRefreshAdapter);",
            "            valuesRefreshAdapter = null;",
            "            valuesRefreshInput = null;",
            "        }",
            "        super.dispose();",
            "    }",
        ]
    else:
        lines += [
            "",
            "    private void watchValues() {",
            "    }",
        ]
    return "\n".join(lines), bool(features)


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


def section_code(rm: RenderModel, props: list) -> dict[str, str]:
    rm = as_render_model(rm)
    a = rm.activity
    descriptor = rm.descriptor
    decls = []
    binds = []
    creates = []
    helpers = []
    qnames = []
    seen_qnames = set()

    def field(type_, name, init=None, modifiers=("private",)):
        return render_member(JavaField(type_, name, init=init, modifiers=modifiers), level=1)

    def stmt(*stmts):
        return render_statements(stmts, level=2)

    def label_create(prop, module: bool, parent_name: str = "parent", hold_label: bool = False):
        expr = Call(Ref("BWFieldFactory.getInstance()"), "createLabel",
                    [Ref(parent_name), Lit(prop.label), Lit(module)])
        if hold_label:
            return stmt(Assign(Ref(f"{prop.name}Label"), expr))
        return stmt(CallStmt(expr))

    def bind(prop, *args):
        return stmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(prop.name), *args])))

    def tooltip(control, prop):
        if not prop.tooltip:
            return None
        return stmt(CallStmt(Call(Ref(control), "setToolTipText", [Lit(prop.tooltip)])))

    vis_updates, controller_widgets = _activity_rule_updates(rm, props)
    if vis_updates:
        decls.append(field("Composite", "parentComposite"))
        creates.append(stmt(Assign(Ref("parentComposite"), Ref("parent"))))

    for prop in props:
        camel = prop.name[:1].upper() + prop.name[1:]
        literal = f"{descriptor.palette.name}Package.eINSTANCE.get{a.name}_{camel}()"
        enum_vals = list(getattr(prop, "enum", []) or [])
        module_prop = bool(getattr(prop, "module_property", True))
        values_from = getattr(prop, "values_from", None)
        validation = getattr(prop, "validation", None) or {}
        # Only a property targeted by a rule changes shape: it moves into a
        # row composite (label, control and binding wrapper alike) so the
        # whole row can be shown, hidden or disabled by updateVisibility().
        is_target = bool(_activity_rule_declarations(prop))
        parent_name = f"{prop.name}Row" if is_target else "parent"
        hold_label = bool(getattr(prop, "required_when", None))
        if is_target:
            decls.append(field("Composite", parent_name))
            if hold_label:
                decls.append(field("org.eclipse.swt.widgets.Label", f"{prop.name}Label"))
            creates.append(stmt(Assign(Ref(parent_name), Call(
                Ref("BWFieldFactory.getInstance()"), "createComposite",
                [Ref("parent"), Lit(2)]))))
            creates.append(stmt(CallStmt(Call(Ref(parent_name), "setLayoutData", [New(
                "org.eclipse.swt.layout.GridData",
                [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
                 Lit(True), Lit(False), Lit(2), Lit(1)])]))))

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
            creates.append(label_create(prop, True, parent_name, hold_label))
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createPropertyField",
                [Ref(parent_name), Ref("BWDesignConstants.PROPERTY"), Ref(qn)]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setDefaultPropertyPrefix", [Lit(camel)]))))
            tip = tooltip(f"{prop.name}.getViewer().getControl()", prop)
            if tip:
                creates.append(tip)
            continue

        kind = _property_kind(prop)
        # BW has no module-property radio primitive: keep the values but show
        # them as a combo when a module property must be bindable.
        if kind == "radio" and module_prop:
            kind = "combo"

        if kind == "radio":
            group_name = prop.name + "Group"
            decls.append(field("org.eclipse.swt.widgets.Composite", group_name))
            for i, _ev in enumerate(enum_vals):
                decls.append(field("org.eclipse.swt.widgets.Button", f"{prop.name}Radio{i}"))
            creates.append(label_create(prop, False, parent_name, hold_label))
            creates.append(stmt(Assign(Ref(group_name), New(
                "org.eclipse.swt.widgets.Composite",
                [Ref(parent_name), Ref("org.eclipse.swt.SWT.NONE")]))))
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

        creates.append(label_create(prop, module_prop, parent_name, hold_label))

        if kind == "checkbox":
            decls.append(field("Button", prop.name))
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createCheckBox", [Ref(parent_name)]))))
        elif kind == "spinner":
            decls.append(field("Spinner", prop.name))
            min_v = int(validation.get("min", 0) or 0)
            max_v = int(validation.get("max", 2147483647) or 2147483647)
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createSpinner",
                [Ref(parent_name), Lit(0), Ref("org.eclipse.swt.SWT.BORDER")]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setMinimum", [Lit(min_v)]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setMaximum", [Lit(max_v)]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setTextLimit", [Lit(12)]))))
        elif kind == "combo":
            decls.append(field("CCombo", prop.name))
            creates.append(stmt(Assign(Ref(prop.name), New(
                "org.eclipse.swt.custom.CCombo",
                [Ref(parent_name), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|",
                                         Ref("org.eclipse.swt.SWT.READ_ONLY"))]))))
            creates.append(stmt(CallStmt(Call(Ref(prop.name), "setLayoutData", [New(
                "org.eclipse.swt.layout.GridData",
                [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
                 Lit(True), Lit(False)])]))))
            for ev in enum_vals:
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "add", [Lit(ev)]))))
            if values_from:
                helper = f"populate{camel}Values"
                creates.append(stmt(CallStmt(Call(None, helper))))
                helpers.append(_populate_method(prop.name, camel, prop, literal, a.name))
        elif kind == "password":
            if module_prop:
                decls.append(field("PasswordField", prop.name))
                creates.append(stmt(Assign(Ref(prop.name), Call(
                    Ref("BWFieldFactory.getInstance()"), "createPasswordField", [Ref(parent_name)]))))
            else:
                decls.append(field("Text", prop.name))
                creates.append(stmt(Assign(Ref(prop.name), Call(
                    Ref("BWFieldFactory.getInstance()"), "createTextBox", [Ref(parent_name)]))))
                creates.append(stmt(CallStmt(Call(Ref(prop.name), "setEchoChar", [Ref("'*'")]))))
        else:
            decls.append(field("Text", prop.name))
            creates.append(stmt(Assign(Ref(prop.name), Call(
                Ref("BWFieldFactory.getInstance()"), "createTextBox", [Ref(parent_name)]))))

        tip = tooltip(prop.name, prop)
        if tip:
            creates.append(tip)

        if module_prop:
            wrapper = prop.name + "Field"
            decls.append(field("AttributeBindingField", wrapper))
            creates.append(stmt(Assign(Ref(wrapper), Call(
                Ref("BWFieldFactory.getInstance()"), "createAttributeBindingField",
                [Ref(parent_name), Ref("AttributeBindingField.getAllModes()"), Ref(prop.name),
                 Ref(f"PropertyTypeQnameConstants.{_primitive_qname(prop, kind)}"), Lit(False)]))))
            creates.append(stmt(CallStmt(Call(Ref(wrapper), "setDefaultPropertyPrefix", [Lit(camel)]))))
            binds.append(stmt(CallStmt(Call(Ref("getBindingManager()"), "bind",
                                           [Ref(wrapper), Ref("getInput()"), Ref(literal)]))))
        else:
            binds.append(stmt(CallStmt(Call(Ref("getBindingManager()"), "bind",
                                           [Ref(prop.name), Ref("getInput()"), Ref(literal)]))))

    refresh_code, needs_watch = _values_refresh_code(rm, props)
    if refresh_code:
        helpers.append(refresh_code)
    if needs_watch:
        creates.append(stmt(CallStmt(Call(None, "watchValues"))))

    if vis_updates:
        for method in _activity_visibility_methods(vis_updates):
            helpers.append(render_member(method, level=1))
        extra_methods: list = []
        _scalar_enable_helper(props, False, extra_methods)
        for method in extra_methods:
            helpers.append(render_member(method, level=1))
        binds.append(stmt(CallStmt(Call(None, "updateVisibility"))))
        for listener in _activity_rule_listeners(controller_widgets):
            binds.append(stmt(listener))

    return {
        "qnames": "\n".join(qnames),
        "decl": "\n".join(decls) if decls else "    // no properties",
        "bind": "\n".join(binds) if binds else "        // no properties",
        "create": "\n".join(creates) if creates else "        // no properties",
        "helpers": "\n\n".join(helpers),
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
