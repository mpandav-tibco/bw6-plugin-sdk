"""Descriptor-to-metadata conversion for the demo application."""

from __future__ import annotations

from .model import (
    DemoActivity,
    DemoApp,
    DemoInput,
    DemoResource,
    DemoResourceBinding,
    activity_type_id,
    sample_value,
)
from .resources import _resource_for_property, _resource_variable


def _input_nodes(fields) -> tuple[DemoInput, ...]:
    """Input binding nodes for *fields*, with a sample value on every leaf.

    Scalar fields become one ``xsl:value-of`` cell; objects nest their
    sub-fields; arrays repeat their ``itemName`` element with the item's
    leaves.  Optional fields are populated too, so the demo exercises more of
    the activity's shape.
    """
    return tuple(_input_node(field) for field in fields or ())


def _input_node(field) -> DemoInput:
    """One input node for a descriptor field (recursing through composites)."""
    ftype = str(field.type or "string").lower()
    if ftype == "object":
        return DemoInput(field.name, children=_input_nodes(field.fields))
    if ftype == "array":
        item_name = field.item_name or "item"
        if field.fields:
            return DemoInput(
                field.name,
                children=(DemoInput(item_name,
                                    children=_input_nodes(field.fields)),))
        return DemoInput(
            field.name,
            children=(DemoInput(item_name,
                                value=sample_value(field.item_type),
                                type_name=field.item_type),))
    return DemoInput(field.name, value=sample_value(
        field.type, field.default, options=field.enum or ()),
        type_name=field.type)


def demo_app_from_descriptor(descriptor, *, name: str | None = None) -> DemoApp:
    """Build the console metadata for ``descriptor``.

    The descriptor is the SDK's activity metadata source: palette/activity
    names give the QName, ``kind`` says starter vs activity, properties and
    input fields give the values to configure.  Table properties are skipped:
    they hold typed containment rows, not a scalar sample value, and no
    validator requires a row to be present. Button properties are skipped
    too: they are design-time actions with no model value to configure.

    A shared-resource picker property is bound to a process property variable
    and gets a sample shared-resource instance (see :func:`DemoResource`), so
    the generated demo can be deployed instead of referencing an unset
    resource.
    """
    shared = {resource.name: resource
              for resource in getattr(descriptor, "shared_resources", None) or ()}
    resources: dict[str, DemoResource] = {}
    variables: dict[str, tuple[str, str]] = {}
    activities = []
    for activity in descriptor.activities:
        properties = []
        bindings = []
        for prop in activity.properties:
            if str(prop.control or "").strip().lower() in ("table", "button"):
                continue
            resource = _resource_for_property(descriptor, shared, activity, prop)
            if resource is not None:
                resources.setdefault(resource.name, resource)
                variable = _resource_variable(prop.name, resource, variables)
                bindings.append(DemoResourceBinding(
                    variable=variable, resource=resource.name,
                    type_qname=resource.type_qname))
                properties.append((prop.name, variable))
                continue
            properties.append((prop.name, sample_value(
                prop.type, prop.default, control=prop.control,
                options=prop.enum or ())))
        activities.append(DemoActivity(
            name=activity.name,
            type_id=activity_type_id(descriptor.palette.name, activity.name),
            kind=activity.kind,
            properties=tuple(properties),
            inputs=_input_nodes(activity.input),
            outputs=tuple(field.name for field in activity.output),
            resource_bindings=tuple(bindings),
        ))
    return DemoApp(
        name=name or f"{descriptor.palette.name}Demo",
        palette_name=descriptor.palette.name,
        version=descriptor.palette.version,
        activities=tuple(activities),
        resources=tuple(resources.values()),
    )
