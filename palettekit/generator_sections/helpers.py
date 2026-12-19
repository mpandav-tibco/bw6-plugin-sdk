"""Shared low-level helpers for the generator section emitters."""

from __future__ import annotations

from ..descriptor import implicit_resource_picker, is_resource_ref_property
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


def _button_listener(action: str) -> AnonClass:
    return AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(
        Method("void", "widgetSelected",
               params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
               body=(CallStmt(Call(None, action, [])),),
               modifiers=("public",), annotations=("Override",)),))
