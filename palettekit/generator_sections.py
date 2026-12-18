"""Section/resource-context generation helpers for palette activities."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .custom_tabs import design_package
from .descriptor import (
    Descriptor,
    Property,
    ValueSource,
    implicit_resource_picker,
    is_resource_ref_property,
)
from .java_emitter import (
    Access,
    AnonClass,
    ArrayInit,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Comment,
    Decl,
    Expr,
    If,
    Lit,
    Method,
    New,
    Not,
    Param,
    Raw,
    Ref,
    Return,
    Stmt,
    Ternary,
    While,
    java_string,
    render_member,
    render_statements,
)
from .java_emitter import Field as JavaField
from .property_buttons import handler_class_name
from .render_model import RenderModel, as_render_model
from .sharedresource.sections import _scalar_enable_helper, _scalar_rule_condition

_SPINNER_TYPES = {"int", "integer", "short"}

# Control kinds whose SWT value type differs from the string-typed model
# attribute, mapped to the (target-to-model, model-to-target) converter
# helpers of the generated ControlConverters class. A spinner's selection is
# an Integer and a check box's is a Boolean, while the ecore attribute is an
# EString (see _ecore_type in generator_model).
_CONVERTER_METHODS = {
    "spinner": ("spinnerTargetToModel", "spinnerModelToTarget"),
    "checkbox": ("checkBoxTargetToModel", "checkBoxModelToTarget"),
}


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
    return is_resource_ref_property(rm.activity, prop)


def _prop_resource_name(rm: RenderModel, prop) -> str | None:
    if getattr(prop, 'resource', None):
        return prop.resource
    picker = implicit_resource_picker(rm.activity)
    if picker is not None and picker.name == prop.name:
        return rm.activity.resource
    return None


_CONTROL_KINDS = {
    "checkbox": "checkbox",
    "radio": "radio",
    "spinner": "spinner",
    "combo": "combo",
    "password": "password",
    "file": "file",
    "directory": "directory",
    "datetime": "datetime",
}


def _control_name(prop) -> str:
    """Canonical control name of a property (``activityReference`` stays camelCase)."""
    control = str(getattr(prop, "control", None) or "").strip().lower()
    return "activityReference" if control == "activityreference" else control


def _property_kind(prop) -> str:
    """Pick the native SWT control for a property (before module wrapping).

    Precedence is unchanged: a boolean type is a checkbox even when another
    control is declared, a declared checkbox/radio/spinner/combo beats enum
    ``combo``, and a numeric type with no declared control is a spinner
    ahead of ``combo``. Table/activity-reference/button controls are
    structural (a row list / an activity name / a click action), never a
    checkbox, so they win first.
    """
    ptype = getattr(prop, "type", "string")
    control = _control_name(prop)
    enum = list(getattr(prop, "enum", []) or [])
    values_from = getattr(prop, "values_from", None)
    if control in ("table", "activityReference", "button"):
        return control
    if ptype in ("boolean", "bool"):
        return "checkbox"
    if control in ("checkbox", "radio", "spinner", "combo", "file", "directory", "datetime"):
        return control
    if ptype in _SPINNER_TYPES and not control:
        return "spinner"
    if enum or values_from:
        return "combo"
    return _CONTROL_KINDS.get(control, "password" if ptype == "password" else "text")


def _primitive_qname(prop, kind: str) -> str:
    ptype = getattr(prop, "type", "string")
    if kind == "checkbox":
        return "BOOLEAN_PRIMITIVE"
    if kind == "spinner":
        return "INTEGER_PRIMITIVE"
    if kind == "password":
        return "PASSWORD_PRIMITIVE"
    if kind in ("file", "directory", "datetime", "table", "activityReference"):
        return "STRING_PRIMITIVE"
    if ptype in ("double", "float", "decimal"):
        return "DOUBLE_PRIMITIVE"
    return "STRING_PRIMITIVE"


def _populate_method(control: str, camel: str, prop, literal: str, activity_name: str,
                     resource_property=None) -> str:
    """Java helper that fills a combo from a property or shared-resource field.

    A shared-resource value source resolves the process property through the
    activity's resource-reference attribute (a PropertyField stores the *BPEL
    variable name* there, e.g. ``ClientProperty``), not the shared-resource
    name. The declared resource name remains as a fallback for models whose
    attribute already holds it.
    """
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
            "        org.eclipse.emf.ecore.EObject _resource = null;",
        ]
        if resource_property is not None:
            ref_camel = resource_property.name[:1].upper() + resource_property.name[1:]
            lines += [
                f"        String _resourceName = _model.get{ref_camel}();",
                "        if (_resourceName != null && !_resourceName.isEmpty()) {",
                "            _resource = "
                "com.tibco.bw.design.util.BWResourceUtil.getSharedResourceEObject("
                "getInput(), _resourceName);",
                "        }",
            ]
        lines += [
            "        if (_resource == null) {",
            "            _resource = "
            "com.tibco.bw.design.util.BWResourceUtil.getSharedResourceEObject("
            f'getInput(), "{source.resource}");',
            "        }",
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


def _values_resource_property(rm: RenderModel, prop):
    """The resource-reference property a shared-resource value source reads.

    The PropertyField of that property stores the BPEL process-property name
    in the activity model, so the valuesFrom refresh must resolve the shared
    resource through it.
    """
    source = prop.values_from
    if not source or not source.resource:
        return None
    return next((p for p in rm.activity.properties
                 if _prop_is_resource_ref(rm, p)
                 and _prop_resource_name(rm, p) == source.resource), None)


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


def _values_refresh_dispatch(dynamic: list) -> str:
    return "\n".join(
        f"        if ({p.name} != null && !{p.name}.isDisposed()) {{\n"
        f"            populate{p.name[:1].upper() + p.name[1:]}Values();\n"
        "        }"
        for p in dynamic
    )


def _values_watch_lines(condition: str) -> list[str]:
    """Java lines for ``watchValues()`` plus the ``dispose()`` override."""
    return [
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
        "                    org.eclipse.swt.widgets.Display _display = org.eclipse.swt.widgets.Display.getDefault();",
        "                    if (_display != null && _display.getThread() != Thread.currentThread()) {",
        "                        _display.asyncExec(new Runnable() {",
        "                            @Override",
        "                            public void run() {",
        "                                refreshValues();",
        "                            }",
        "                        });",
        "                    } else {",
        "                        refreshValues();",
        "                    }",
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
    lines = [
        "    private org.eclipse.emf.common.notify.Adapter valuesRefreshAdapter;",
        "    private org.eclipse.emf.ecore.EObject valuesRefreshInput;",
        "",
        "    private void refreshValues() {",
        _values_refresh_dispatch(dynamic),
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
        lines += _values_watch_lines(condition)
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


@dataclass
class _SectionContext:
    """Accumulated Java snippets for one section, plus the render model."""

    rm: RenderModel
    decls: list[str] = field(default_factory=list)
    binds: list[str] = field(default_factory=list)
    creates: list[str] = field(default_factory=list)
    helpers: list[str] = field(default_factory=list)
    qnames: list[str] = field(default_factory=list)
    seen_qnames: set[str] = field(default_factory=set)

    def field_decl(self, type_: str, name: str, init: Expr | None = None,
                   modifiers: tuple[str, ...] = ("private",)) -> str:
        return render_member(JavaField(type_, name, init=init, modifiers=modifiers), level=1)

    def statements(self, *stmts: Stmt) -> str:
        return render_statements(stmts, level=2)

    def label_create(self, prop: Property, module: bool, parent_name: str,
                     hold_label: bool) -> str:
        expr = Call(Ref("BWFieldFactory.getInstance()"), "createLabel",
                    [Ref(parent_name), Lit(prop.label), Lit(module)])
        if hold_label:
            return self.statements(Assign(Ref(f"{prop.name}Label"), expr))
        return self.statements(CallStmt(expr))

    def bind_call(self, prop: Property, *args: Expr) -> str:
        return self.statements(
            CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(prop.name), *args])))

    def tooltip(self, control: str, prop: Property) -> str | None:
        if not prop.tooltip:
            return None
        return self.statements(CallStmt(Call(Ref(control), "setToolTipText", [Lit(prop.tooltip)])))


@dataclass
class _PropContext:
    """Per-property values derived once before the per-kind emitters run."""

    prop: Property
    camel: str
    literal: str
    enum_vals: list[str]
    module_prop: bool
    values_from: ValueSource | None
    validation: dict[str, Any]
    kind: str
    parent_name: str
    hold_label: bool
    is_target: bool
    file_extensions: list[str] = field(default_factory=list)
    file_dialog_title: str = ""
    columns: list = field(default_factory=list)
    activity_filter: list[str] = field(default_factory=list)


def _prop_str_list(prop, attr: str) -> list[str]:
    return [str(v) for v in (getattr(prop, attr, None) or [])]


def _make_prop_context(ctx: _SectionContext, prop: Property) -> _PropContext:
    camel = prop.name[:1].upper() + prop.name[1:]
    literal = f"{ctx.rm.descriptor.palette.name}Package.eINSTANCE.get{ctx.rm.activity.name}_{camel}()"
    module_prop = bool(getattr(prop, "module_property", True))
    kind = _property_kind(prop)
    # BW has no module-property radio primitive: keep the values but show
    # them as a combo when a module property must be bindable.
    if kind == "radio" and module_prop:
        kind = "combo"
    # Only a property targeted by a rule changes shape: it moves into a
    # row composite (label, control and binding wrapper alike) so the
    # whole row can be shown, hidden or disabled by updateVisibility().
    is_target = bool(_activity_rule_declarations(prop))
    return _PropContext(
        prop=prop,
        camel=camel,
        literal=literal,
        enum_vals=list(getattr(prop, "enum", []) or []),
        module_prop=module_prop,
        values_from=getattr(prop, "values_from", None),
        validation=getattr(prop, "validation", None) or {},
        kind=kind,
        parent_name=f"{prop.name}Row" if is_target else "parent",
        hold_label=bool(getattr(prop, "required_when", None)),
        is_target=is_target,
        file_extensions=_prop_str_list(prop, "file_extensions"),
        file_dialog_title=str(getattr(prop, "file_dialog_title", "") or ""),
        columns=list(getattr(prop, "columns", None) or []),
        activity_filter=_prop_str_list(prop, "activity_filter"),
    )


def _emit_parent_composite(ctx: _SectionContext) -> None:
    ctx.decls.append(ctx.field_decl("Composite", "parentComposite"))
    ctx.creates.append(ctx.statements(Assign(Ref("parentComposite"), Ref("parent"))))


def _emit_target_row(ctx: _SectionContext, pc: _PropContext) -> None:
    if not pc.is_target:
        return
    prop = pc.prop
    ctx.decls.append(ctx.field_decl("Composite", pc.parent_name))
    if pc.hold_label:
        ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Label", f"{prop.name}Label"))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.parent_name), Call(
        Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(pc.parent_name), "setLayoutData", [New(
        "org.eclipse.swt.layout.GridData",
        [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
         Lit(True), Lit(False), Lit(2), Lit(1)])]))))


def _resource_qname_parts(rm: RenderModel, prop: Property) -> tuple[str, str, str]:
    rtype = getattr(prop, "resource_type", None)
    if rtype:
        # external BW shared resource QName: {ns}LocalName
        if rtype.startswith("{") and "}" in rtype:
            ns, local = rtype[1:].split("}", 1)
            return ns, local, local.lower()
        return rtype, rtype, rtype.lower()
    return _resource_qname(rm, _prop_resource_name(rm, prop))


def _emit_resource_ref(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    ns, local, prefix = _resource_qname_parts(ctx.rm, prop)
    qn = _qname_const_name(prop.name)
    if qn not in ctx.seen_qnames:
        ctx.qnames.append(ctx.field_decl(
            "QName", qn, init=New("QName", [Lit(ns), Lit(local), Lit(prefix)]),
            modifiers=("protected", "static", "final")))
        ctx.seen_qnames.add(qn)
    ctx.decls.append(ctx.field_decl("PropertyField", prop.name))
    ctx.binds.append(ctx.bind_call(
        prop, Ref(pc.literal), Ref("getInput()"),
        Call(Ref("BWFieldFactory.getInstance()"),
             "getPropertyTargetToModelUpdateValueStrategy", []), Lit(None)))
    ctx.creates.append(ctx.label_create(prop, True, pc.parent_name, pc.hold_label))
    ctx.creates.append(ctx.statements(Assign(Ref(prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createPropertyField",
        [Ref(pc.parent_name), Ref("BWDesignConstants.PROPERTY"), Ref(qn)]))))
    ctx.creates.append(ctx.statements(
        CallStmt(Call(Ref(prop.name), "setDefaultPropertyPrefix", [Lit(pc.camel)]))))
    tip = ctx.tooltip(f"{prop.name}.getViewer().getControl()", prop)
    if tip:
        ctx.creates.append(tip)


def _emit_radio(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    group_name = prop.name + "Group"
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Composite", group_name))
    for i in range(len(pc.enum_vals)):
        ctx.decls.append(ctx.field_decl(
            "org.eclipse.swt.widgets.Button", f"{prop.name}Radio{i}"))
    ctx.creates.append(ctx.label_create(prop, False, pc.parent_name, pc.hold_label))
    ctx.creates.append(ctx.statements(Assign(Ref(group_name), New(
        "org.eclipse.swt.widgets.Composite", [Ref(pc.parent_name), Ref("org.eclipse.swt.SWT.NONE")]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(group_name), "setLayout", [New(
        "org.eclipse.swt.layout.RowLayout", [Ref("org.eclipse.swt.SWT.HORIZONTAL")])]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(group_name), "setLayoutData", [New(
        "org.eclipse.swt.layout.GridData",
        [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
         Lit(True), Lit(False)])]))))
    for i, ev in enumerate(pc.enum_vals):
        ctx.creates.append(ctx.statements(Assign(Ref(f"{prop.name}Radio{i}"), New(
            "org.eclipse.swt.widgets.Button", [Ref(group_name), Ref("org.eclipse.swt.SWT.RADIO")]))))
        ctx.creates.append(ctx.statements(CallStmt(Call(
            Ref(f"{prop.name}Radio{i}"), "setText", [Lit(ev)]))))
        if prop.tooltip:
            ctx.creates.append(ctx.statements(CallStmt(Call(
                Ref(f"{prop.name}Radio{i}"), "setToolTipText", [Lit(prop.tooltip)]))))
    # manual binding: set selection from model and listen
    ctx.binds.append(ctx.statements(Comment(f"radio binding for {prop.name}")))
    for i, ev in enumerate(pc.enum_vals):
        ctx.binds.append(ctx.statements(CallStmt(Call(
            Ref(f"{prop.name}Radio{i}"), "setSelection",
            [Call(Ref(java_string(ev)), "equals",
                  [Call(Ref("String"), "valueOf",
                        [Call(Ref("getInput()"), "eGet", [Ref(pc.literal)])])])]))))
        ctx.binds.append(render_statements([Raw(
            f'{prop.name}Radio{i}.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() '
            f'{{ @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) '
            f'{{ if ({prop.name}Radio{i}.getSelection()) '
            f'{{ getInput().eSet({pc.literal}, {java_string(ev)}); }} }} }});'
        )], level=2))


def _emit_checkbox(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl("Button", pc.prop.name))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createCheckBox", [Ref(pc.parent_name)]))))


def _emit_spinner(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl("Spinner", pc.prop.name))
    min_v = int(pc.validation.get("min", 0) or 0)
    max_v = int(pc.validation.get("max", 2147483647) or 2147483647)
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createSpinner",
        [Ref(pc.parent_name), Lit(0), Ref("org.eclipse.swt.SWT.BORDER")]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(pc.prop.name), "setMinimum", [Lit(min_v)]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(pc.prop.name), "setMaximum", [Lit(max_v)]))))
    ctx.creates.append(ctx.statements(
        CallStmt(Call(Ref(pc.prop.name), "setTextLimit", [Lit(12)]))))


def _emit_combo(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl("CCombo", pc.prop.name))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), New(
        "org.eclipse.swt.custom.CCombo",
        [Ref(pc.parent_name), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|",
                                    Ref("org.eclipse.swt.SWT.READ_ONLY"))]))))
    ctx.creates.append(ctx.statements(CallStmt(Call(Ref(pc.prop.name), "setLayoutData", [New(
        "org.eclipse.swt.layout.GridData",
        [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"),
         Lit(True), Lit(False)])]))))
    for ev in pc.enum_vals:
        ctx.creates.append(ctx.statements(CallStmt(Call(Ref(pc.prop.name), "add", [Lit(ev)]))))
    if pc.values_from:
        helper = f"populate{pc.camel}Values"
        ctx.creates.append(ctx.statements(CallStmt(Call(None, helper))))
        ctx.helpers.append(_populate_method(
            pc.prop.name, pc.camel, pc.prop, pc.literal, ctx.rm.activity.name,
            _values_resource_property(ctx.rm, pc.prop)))


def _emit_password(ctx: _SectionContext, pc: _PropContext) -> None:
    if pc.module_prop:
        ctx.decls.append(ctx.field_decl("PasswordField", pc.prop.name))
        ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
            Ref("BWFieldFactory.getInstance()"), "createPasswordField", [Ref(pc.parent_name)]))))
    else:
        ctx.decls.append(ctx.field_decl("Text", pc.prop.name))
        ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
            Ref("BWFieldFactory.getInstance()"), "createTextBox", [Ref(pc.parent_name)]))))
        ctx.creates.append(ctx.statements(
            CallStmt(Call(Ref(pc.prop.name), "setEchoChar", [Ref("'*'")]))))


def _emit_text(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl("Text", pc.prop.name))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createTextBox", [Ref(pc.parent_name)]))))


def _picker_title(pc: _PropContext) -> str:
    return pc.file_dialog_title or pc.prop.label


def _emit_file(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.FilePickerField", pc.prop.name))
    filters = ArrayInit(tuple(Lit(e) for e in pc.file_extensions), type="String")
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createFilePickerField",
        [Ref(pc.parent_name), filters, Lit(_picker_title(pc))]))))
    if pc.prop.tooltip:
        ctx.creates.append(ctx.statements(CallStmt(Call(
            Call(Ref(pc.prop.name), "getTextField", []), "setToolTipText",
            [Lit(pc.prop.tooltip)]))))


def _emit_directory(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.DirectoryPickerField", pc.prop.name))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createDirectoryPickerField",
        [Ref(pc.parent_name), Lit(_picker_title(pc))]))))
    if pc.prop.tooltip:
        ctx.creates.append(ctx.statements(CallStmt(Call(
            Call(Ref(pc.prop.name), "getTextField", []), "setToolTipText",
            [Lit(pc.prop.tooltip)]))))


def _datetime_sync_helper(pc: _PropContext) -> str:
    """Java helper syncing a datetime model string into the calendar/time widgets."""
    name, camel, literal = pc.prop.name, pc.camel, pc.literal
    return "\n".join([
        f"    private void sync{camel}FromModel() {{",
        f"        Object _raw = getInput() == null ? null : getInput().eGet({literal});",
        "        if (_raw == null) {",
        "            return;",
        "        }",
        "        String _value = String.valueOf(_raw).trim();",
        "        if (_value.isEmpty()) {",
        "            return;",
        "        }",
        "        try {",
        "            java.time.LocalDateTime _parsed = java.time.LocalDateTime.parse(_value, "
        "java.time.format.DateTimeFormatter.ofPattern(\"yyyy-MM-dd'T'HH:mm:ss\"));",
        f"            {name}.getCalenderDate().setDate(_parsed.getYear(), "
        "_parsed.getMonthValue() - 1, _parsed.getDayOfMonth());",
        f"            {name}.getTime().setTime(_parsed.getHour(), _parsed.getMinute(), "
        "_parsed.getSecond());",
        "        } catch (RuntimeException e) {",
        "            return;",
        "        }",
        "    }",
    ])


def _datetime_store_helper(pc: _PropContext) -> str:
    """Java helper writing the calendar/time widgets back as an ISO-8601 string."""
    name, camel, literal = pc.prop.name, pc.camel, pc.literal
    return "\n".join([
        f"    private void store{camel}ToModel() {{",
        "        if (getInput() == null) {",
        "            return;",
        "        }",
        "        java.time.LocalDateTime _value = java.time.LocalDateTime.of(",
        f"                {name}.getCalenderDate().getYear(), "
        f"{name}.getCalenderDate().getMonth() + 1, {name}.getCalenderDate().getDay(),",
        f"                {name}.getTime().getHours(), {name}.getTime().getMinutes(), "
        f"{name}.getTime().getSeconds());",
        "        getInput().eSet(" + literal + ", _value.format("
        "java.time.format.DateTimeFormatter.ofPattern(\"yyyy-MM-dd'T'HH:mm:ss\")));",
        "    }",
    ])


def _emit_datetime(ctx: _SectionContext, pc: _PropContext) -> None:
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.CalenderTimeField", pc.prop.name))
    ctx.creates.append(ctx.statements(Assign(Ref(pc.prop.name), Call(
        Ref("BWFieldFactory.getInstance()"), "createCalenderTime", [Ref(pc.parent_name)]))))
    if pc.prop.tooltip:
        for accessor in ("getCalenderDate", "getTime"):
            ctx.creates.append(ctx.statements(CallStmt(Call(
                Call(Ref(pc.prop.name), accessor, []), "setToolTipText",
                [Lit(pc.prop.tooltip)]))))
    ctx.helpers.append(_datetime_sync_helper(pc))
    ctx.helpers.append(_datetime_store_helper(pc))


def _model_package_name(rm: RenderModel) -> str:
    p = rm.palette
    return f"{p.package}.palette.{p.name.lower()}.model.{p.name.lower()}"


def _entry_type_name(ctx: _SectionContext, pc: _PropContext) -> str:
    return f"{ctx.rm.activity.name}{pc.camel}Entry"


def _column_text(column, key: str, default: str = "") -> str:
    value = column.get(key, default) if isinstance(column, dict) else getattr(column, key, default)
    return str(value or default)


def _column_label(column) -> str:
    return _column_text(column, "label") or _column_text(column, "name")


def _column_is_boolean(column) -> bool:
    return _column_text(column, "type", "string").lower() in ("boolean", "bool")


def _column_is_checkbox(column) -> bool:
    editor = _column_text(column, "editor").lower()
    return editor == "checkbox" or (not editor and _column_is_boolean(column))


def _column_getter(column) -> str:
    cap = _column_text(column, "name")
    cap = cap[:1].upper() + cap[1:]
    return ("is" if _column_is_boolean(column) else "get") + cap


_PRIMITIVE_COLUMN_TYPES = {"int", "integer", "long", "short", "double", "float"}


def _column_display(item_var: str, column) -> str:
    """Java expression rendering one row cell as text (primitive-safe)."""
    getter = _column_getter(column)
    if _column_is_boolean(column):
        return f"String.valueOf({item_var}.{getter}())"
    if _column_text(column, "type", "string").lower() in _PRIMITIVE_COLUMN_TYPES:
        return f"String.valueOf({item_var}.{getter}())"
    return f'{item_var}.{getter}() == null ? "" : String.valueOf({item_var}.{getter}())'


def _table_label_provider(pc: _PropContext, entry_fqn: str) -> str:
    lines = [
        f"{pc.prop.name}.setLableProvider(new org.eclipse.jface.viewers.ITableLabelProvider() {{",
        "    @Override",
        "    public void addListener(org.eclipse.jface.viewers.ILabelProviderListener listener) {",
        "    }",
        "    @Override",
        "    public void removeListener(org.eclipse.jface.viewers.ILabelProviderListener listener) {",
        "    }",
        "    @Override",
        "    public void dispose() {",
        "    }",
        "    @Override",
        "    public boolean isLabelProperty(Object element, String property) {",
        "        return true;",
        "    }",
        "    @Override",
        "    public org.eclipse.swt.graphics.Image getColumnImage(Object element, int columnIndex) {",
        "        return null;",
        "    }",
        "    @Override",
        "    public String getColumnText(Object element, int columnIndex) {",
        f"        if (!(element instanceof {entry_fqn})) {{",
        '            return "";',
        "        }",
        f"        {entry_fqn} item = ({entry_fqn}) element;",
    ]
    for i, column in enumerate(pc.columns):
        expr = _column_display("item", column)
        lines += [f"        if (columnIndex == {i}) {{", f"            return {expr};", "        }"]
    lines += ['        return "";', "    }", "});"]
    return "\n".join(lines)


# Descriptor type -> (parse expression, fallback) for cell edits.
_COLUMN_PARSE = {
    "int": ("Integer.parseInt(value)", "0"),
    "integer": ("Integer.parseInt(value)", "0"),
    "short": ("Short.parseShort(value)", "(short) 0"),
    "long": ("Long.parseLong(value)", "0L"),
    "double": ("Double.parseDouble(value)", "0.0"),
    "float": ("Float.parseFloat(value)", "0f"),
    "decimal": ("new java.math.BigDecimal(value)", "java.math.BigDecimal.ZERO"),
}


def _apply_column_body(pc: _PropContext) -> list[str]:
    lines = []
    for i, column in enumerate(pc.columns):
        cap = _column_text(column, "name")
        setter = "set" + cap[:1].upper() + cap[1:]
        ctype = _column_text(column, "type", "string").lower()
        if _column_is_boolean(column):
            body = [f"item.{setter}(Boolean.parseBoolean(value));"]
        elif ctype in _COLUMN_PARSE:
            parse, fallback = _COLUMN_PARSE[ctype]
            body = ["try {", f"    item.{setter}({parse});", "} catch (Exception e) {",
                    f"    item.{setter}({fallback});", "}"]
        else:
            body = [f"item.{setter}(value);"]
        prefix = "if" if i == 0 else "} else if"
        lines.append(f"    {prefix} (columnIndex == {i}) {{")
        lines += [f"        {line}" for line in body]
    return lines


def _table_helpers(ctx: _SectionContext, pc: _PropContext) -> list[str]:
    """Class-level helpers for one table property (index, apply, add, remove)."""
    name, camel = pc.prop.name, pc.camel
    entry_fqn = f"{_model_package_name(ctx.rm)}.{_entry_type_name(ctx, pc)}"
    factory_fqn = f"{_model_package_name(ctx.rm)}.{ctx.rm.palette.name}Factory"
    activity = ctx.rm.activity.name
    lines = [
        f"    private int {name}ColumnIndex(String property) {{"]
    for i, column in enumerate(pc.columns):
        lines.append(f"        if ({java_string(_column_label(column))}.equals(property)) {{")
        lines.append(f"            return {i};")
        lines.append("        }")
    lines += ["        return -1;", "    }", ""]

    lines.append(f"    private void apply{camel}Column({entry_fqn} item, int columnIndex, String value) {{")
    lines += _apply_column_body(pc)
    if pc.columns:
        lines.append("    }")
    lines.append("    }")
    lines.append("")

    lines += [
        f"    private void add{camel}Row() {{",
        f"        if (!(getInput() instanceof {activity})) {{",
        "            return;",
        "        }",
        f"        final {activity} model = ({activity}) getInput();",
        f"        final {entry_fqn} row = {factory_fqn}.eINSTANCE.create{_entry_type_name(ctx, pc)}();",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    model.get{camel}().add(row);",
        "                }",
        "            });",
        "        } else {",
        f"            model.get{camel}().add(row);",
        "        }",
        f"        {name}.getViewer().refresh();",
        "    }",
        "",
        f"    private void remove{camel}Selected() {{",
        f"        if (!(getInput() instanceof {activity})) {{",
        "            return;",
        "        }",
        f"        final {activity} model = ({activity}) getInput();",
        "        final java.util.List<?> selected = ((org.eclipse.jface.viewers.IStructuredSelection)",
        f"                {name}.getViewer().getSelection()).toList();",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    model.get{camel}().removeAll(selected);",
        "                }",
        "            });",
        "        } else {",
        f"            model.get{camel}().removeAll(selected);",
        "        }",
        f"        {name}.getViewer().refresh();",
        "    }",
    ]
    return ["\n".join(lines)]


def _table_cell_modifier(pc: _PropContext, entry_fqn: str) -> str:
    name = pc.prop.name
    lines = [
        f"{name}.setCellModifier(new org.eclipse.jface.viewers.ICellModifier() {{",
        "    @Override",
        "    public boolean canModify(Object element, String property) {",
        "        return true;",
        "    }",
        "    @Override",
        "    public Object getValue(Object element, String property) {",
        f"        if (!(element instanceof {entry_fqn})) {{",
        '            return "";',
        "        }",
        f"        {entry_fqn} item = ({entry_fqn}) element;",
        f"        int columnIndex = {name}ColumnIndex(property);",
    ]
    for i, column in enumerate(pc.columns):
        getter = _column_getter(column)
        ctype = _column_text(column, "type", "string").lower()
        if (_column_is_checkbox(column)
                and ctype in ("boolean", "bool", "string", "password")) \
                or _column_is_boolean(column):
            expr = f"Boolean.valueOf(item.{getter}())"
        else:
            expr = _column_display("item", column)
        lines += [f"        if (columnIndex == {i}) {{", f"            return {expr};", "        }"]
    lines += [
        '        return "";',
        "    }",
        "    @Override",
        "    public void modify(Object element, String property, Object value) {",
        "        Object target = element instanceof org.eclipse.swt.widgets.Item",
        "                ? ((org.eclipse.swt.widgets.Item) element).getData() : element;",
        f"        if (!(target instanceof {entry_fqn})) {{",
        "            return;",
        "        }",
        f"        final {entry_fqn} item = ({entry_fqn}) target;",
        '        final String s = value == null ? "" : String.valueOf(value);',
        f"        final int columnIndex = {name}ColumnIndex(property);",
        "        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getEditingDomain();",
        "        if (domain != null) {",
        "            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {",
        "                @Override",
        "                protected void doExecute() {",
        f"                    apply{pc.camel}Column(item, columnIndex, s);",
        "                }",
        "            });",
        "        } else {",
        f"            apply{pc.camel}Column(item, columnIndex, s);",
        "        }",
        f"        {name}.getViewer().refresh(item);",
        "    }",
        "});",
    ]
    return "\n".join(lines)


def _emit_table(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    entry_fqn = f"{_model_package_name(ctx.rm)}.{_entry_type_name(ctx, pc)}"
    ctx.decls.append(ctx.field_decl(
        "com.tibco.bw.design.field.TableField", prop.name))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Composite", f"{prop.name}Cell"))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Button", f"{prop.name}Add"))
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Button", f"{prop.name}Remove"))
    labels = ArrayInit(tuple(Lit(_column_label(c)) for c in pc.columns), type="String")
    editors = ArrayInit(tuple(
        New("org.eclipse.jface.viewers.CheckboxCellEditor" if _column_is_checkbox(c)
            else "org.eclipse.jface.viewers.TextCellEditor", [Ref(prop.name)])
        for c in pc.columns), type="org.eclipse.jface.viewers.CellEditor")
    ctx.creates.append(ctx.statements(
        Assign(Ref(f"{prop.name}Cell"), New(
            "org.eclipse.swt.widgets.Composite",
            [Ref(pc.parent_name), Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(f"{prop.name}Cell"), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
             Lit(True), Lit(False)])])),
        CallStmt(Call(Ref(f"{prop.name}Cell"), "setLayout", [New(
            "org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
        Assign(Ref(prop.name), Call(
            Ref("BWFieldFactory.getInstance()"), "createTableField",
            [Ref(f"{prop.name}Cell"), labels])),
        CallStmt(Call(Ref(prop.name), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.FILL"),
             Lit(True), Lit(True)])])),
        CallStmt(Call(Ref(prop.name), "setContentProvider",
                      [Call(Ref("org.eclipse.jface.viewers.ArrayContentProvider"),
                            "getInstance", [])])),
    ))
    for i, column in enumerate(pc.columns):
        width = column.get("width", 0) if isinstance(column, dict) else getattr(column, "width", 0)
        if width:
            ctx.creates.append(ctx.statements(Raw(
                f"{prop.name}.getColumns().get({i}).getColumn().setWidth({int(width)});")))
    ctx.creates.append(ctx.statements(Raw(_table_label_provider(pc, entry_fqn))))
    ctx.creates.append(ctx.statements(CallStmt(Call(
        Ref(prop.name), "setCellEditors", [editors]))))
    ctx.creates.append(ctx.statements(Raw(_table_cell_modifier(pc, entry_fqn))))
    _emit_table_buttons(ctx, pc)
    ctx.helpers.extend(_table_helpers(ctx, pc))


def _button_listener(action: str) -> AnonClass:
    return AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
        Method("void", "widgetSelected",
               params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
               body=(CallStmt(Call(None, action, [])),),
               modifiers=("public",), annotations=("Override",)),))


def _emit_table_buttons(ctx: _SectionContext, pc: _PropContext) -> None:
    prop = pc.prop
    buttons = f"{prop.name}Buttons"
    ctx.decls.append(ctx.field_decl("org.eclipse.swt.widgets.Composite", buttons))
    ctx.creates.append(ctx.statements(
        Assign(Ref(buttons), New("org.eclipse.swt.widgets.Composite",
                                 [Ref(f"{prop.name}Cell"), Ref("org.eclipse.swt.SWT.NONE")])),
        CallStmt(Call(Ref(buttons), "setLayoutData", [New(
            "org.eclipse.swt.layout.GridData",
            [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.BEGINNING"),
             Lit(False), Lit(False)])])),
        CallStmt(Call(Ref(buttons), "setLayout", [New(
            "org.eclipse.swt.layout.RowLayout",
            [Ref("org.eclipse.swt.SWT.VERTICAL")])])),
        Assign(Ref(f"{prop.name}Add"), New(
            "org.eclipse.swt.widgets.Button",
            [Ref(buttons), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{prop.name}Add"), "setText", [Lit("+")])),
        CallStmt(Call(Ref(f"{prop.name}Add"), "addSelectionListener",
                     [_button_listener(f"add{pc.camel}Row")])),
        Assign(Ref(f"{prop.name}Remove"), New(
            "org.eclipse.swt.widgets.Button",
            [Ref(buttons), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{prop.name}Remove"), "setText", [Lit("-")])),
        CallStmt(Call(Ref(f"{prop.name}Remove"), "addSelectionListener",
                     [_button_listener(f"remove{pc.camel}Selected")])),
    ))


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


def _finish_section(ctx: _SectionContext, props: list, vis_updates: list,
                    controller_widgets: set) -> None:
    refresh_code, needs_watch = _values_refresh_code(ctx.rm, props)
    if refresh_code:
        ctx.helpers.append(refresh_code)
    if needs_watch:
        ctx.creates.append(ctx.statements(CallStmt(Call(None, "watchValues"))))
    if not vis_updates:
        return
    for method in _activity_visibility_methods(vis_updates):
        ctx.helpers.append(render_member(method, level=1))
    extra_methods: list = []
    _scalar_enable_helper(props, False, extra_methods)
    for method in extra_methods:
        ctx.helpers.append(render_member(method, level=1))
    ctx.binds.append(ctx.statements(CallStmt(Call(None, "updateVisibility"))))
    for listener in _activity_rule_listeners(controller_widgets):
        ctx.binds.append(ctx.statements(listener))


def section_code(rm: RenderModel, props: list) -> dict[str, str]:
    rm = as_render_model(rm)
    ctx = _SectionContext(rm=rm)
    vis_updates, controller_widgets = _activity_rule_updates(rm, props)
    if vis_updates:
        _emit_parent_composite(ctx)
    for prop in props:
        pc = _make_prop_context(ctx, prop)
        _emit_target_row(ctx, pc)
        _emit_property(ctx, pc)
    _finish_section(ctx, props, vis_updates, controller_widgets)
    return {
        "qnames": "\n".join(ctx.qnames),
        "decl": "\n".join(ctx.decls) if ctx.decls else "    // no properties",
        "bind": "\n".join(ctx.binds) if ctx.binds else "        // no properties",
        "create": "\n".join(ctx.creates) if ctx.creates else "        // no properties",
        "helpers": "\n\n".join(ctx.helpers),
    }


def _runtime_resource_name(rm: RenderModel) -> str | None:
    if rm.activity.resource:
        return rm.activity.resource
    # try property-level ref
    for p in rm.activity.properties:
        rn = getattr(p, "resource", None) or getattr(p, "resource_ref", None)
        if rn:
            return rn
    return None


def _empty_resource_ctx(rm: RenderModel) -> dict[str, str]:
    a = rm.activity
    return {
        "RESOURCE_CLASS": "",
        "RESOURCE_PACKAGE": "",
        "RESOURCE_IMPORT": "",
        "RESOURCE_RUNTIME_IMPORT": "",
        "RESOURCE_PROPERTY_GETTER": "get" + (a.property.name[:1].upper() + a.property.name[1:]),
        "RESOURCE_NAME": "",
    }


def _exact_ref_property(rm: RenderModel, rname: str) -> Property | None:
    for p in rm.activity.properties:
        if getattr(p, "resource", None) == rname or getattr(p, "resource_ref", None) == rname:
            return p
    return None


def _named_ref_property(rm: RenderModel, rname: str) -> Property | None:
    # common convention: property name equals lowercased resource name
    for p in rm.activity.properties:
        if p.name.lower() == rname.lower()[:1].lower() + rname[1:].lower() \
                or p.name.lower() == rname.lower():
            return p
    return None


def _ref_property(rm: RenderModel, rname: str) -> Property | None:
    exact = _exact_ref_property(rm, rname)
    if exact is not None:
        return exact
    named = _named_ref_property(rm, rname)
    if named is not None:
        return named
    return rm.activity.properties[0] if rm.activity.properties else None


def _resource_getter(ref_prop: Property | None) -> str:
    if ref_prop is None:
        return "getProperty"
    return "get" + (ref_prop.name[:1].upper() + ref_prop.name[1:])


def _sr_runtime_import(rm: RenderModel, rname: str) -> str:
    # A resource that lets the user pick other BW shared resources hands them to the activity as
    # com.tibco.bw.sharedresource.runtime.ResourceReference, so the activity bundle must see that package.
    shared = next((r for r in rm.shared_resources if r.name == rname), None)
    picks_resources = shared is not None and any(
        getattr(f, "resource_type", None) for f in _all_fields(shared.fields))
    return ',\n com.tibco.bw.sharedresource.runtime;version="[6.0.0,7.0.0)"' if picks_resources else ""


def resource_runtime_ctx(rm: RenderModel | Descriptor) -> dict[str, str]:
    rm = as_render_model(rm)
    descriptor = rm.descriptor
    rname = _runtime_resource_name(rm)
    if not rname:
        return _empty_resource_ctx(rm)
    pkg = f"{descriptor.palette.package}.sharedresource.{rname.lower()}.runtime"
    cls = f"{rname}Resource"
    getter = _resource_getter(_ref_property(rm, rname))
    return {
        "RESOURCE_CLASS": cls,
        "RESOURCE_PACKAGE": pkg,
        "RESOURCE_IMPORT": f"import {pkg}.{cls};",
        "RESOURCE_RUNTIME_IMPORT": (
            f',\n {pkg};version="[{descriptor.palette.version},2.0.0)"'
        ) + _sr_runtime_import(rm, rname),
        "RESOURCE_PROPERTY_GETTER": getter,
        "RESOURCE_NAME": rname,
    }


def _all_fields(fields):
    """Fields of a shared resource including those nested in object fields."""
    for f in fields:
        yield f
        yield from _all_fields(getattr(f, "fields", None) or [])
