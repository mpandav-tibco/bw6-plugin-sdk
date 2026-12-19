"""valuesFrom support: combo population helpers and the model-change refresh hook."""

from __future__ import annotations

from ..render_model import RenderModel
from .resources import _prop_is_resource_ref, _prop_resource_name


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
