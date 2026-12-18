"""Sample shared-resource instances for the demo BW application."""

from __future__ import annotations

import re
from pathlib import Path

from .model import (
    DemoApp,
    DemoResource,
    DemoResourceBinding,
    DemoResourceField,
    _split_qname,
    sample_value,
)
from .xmlutil import _escape_xml_attr, _xml_text


def _resource_extension(local_name: str) -> str:
    """Native file extension for an external resource type, best effort.

    Palette-owned resources know their extension (``<name>Resource``); an
    external QName only carries the model type, so strip the usual
    ``Configuration`` suffix and lower the first letter
    (``SSLClientConfiguration`` -> ``sslClientResource``).
    """
    stem = (local_name[:-len("Configuration")]
            if local_name.endswith("Configuration") else local_name)
    acronym = re.match(r"^([A-Z]+)(?=[A-Z][a-z])", stem)
    if acronym:
        stem = acronym.group(1).lower() + stem[acronym.end():]
    else:
        stem = stem[:1].lower() + stem[1:]
    return stem + "Resource"


def _resource_field(field) -> DemoResourceField | None:
    """One sample configuration entry for a shared-resource descriptor field."""
    ftype = str(field.type or "string").lower()
    if getattr(field, "resource_type", None):
        # A reference to another shared resource: creating that instance is a
        # separate dependency, so leave the (optional) picker unset.
        return None
    if ftype == "object":
        return DemoResourceField(field.name, children=_resource_fields(field.fields))
    if ftype == "array":
        if field.fields:
            return DemoResourceField(field.name,
                                     children=_resource_fields(field.fields))
        return DemoResourceField(
            field.name, value=sample_value(field.item_type),
            type_name=field.item_type, many=True)
    return DemoResourceField(
        field.name,
        value=sample_value(field.type, field.default,
                           control=field.control, options=field.enum or ()),
        type_name=field.type)


def _resource_fields(fields) -> tuple[DemoResourceField, ...]:
    entries = (_resource_field(field) for field in fields or ())
    return tuple(entry for entry in entries if entry is not None)


def _picked_resource_name(activity, prop) -> str | None:
    """Shared-resource name a picker property is bound to (explicit or shorthand)."""
    from ..descriptor import implicit_resource_picker

    if getattr(prop, "resource", None):
        return prop.resource
    picker = implicit_resource_picker(activity)
    if picker is not None and picker.name == prop.name:
        return activity.resource
    return None


def _resource_for_property(descriptor, shared: dict, activity, prop) -> DemoResource | None:
    """The sample shared-resource instance a resource-picker property needs."""
    from ..descriptor import is_resource_ref_property

    if not is_resource_ref_property(activity, prop):
        return None
    resource_name = _picked_resource_name(activity, prop)
    resource = shared.get(resource_name) if resource_name else None
    if resource is not None:
        namespace = (f"{descriptor.palette.namespace}"
                     f"/sharedresource/{resource.name.lower()}")
        return DemoResource(
            name=resource.name,
            type_qname=f"{{{namespace}}}{resource.name}",
            file_extension=f"{resource.name.lower()}Resource",
            fields=_resource_fields(resource.fields),
        )
    if getattr(prop, "resource_type", None):
        _namespace, local = _split_qname(prop.resource_type)
        return DemoResource(
            name=local,
            type_qname=str(prop.resource_type),
            file_extension=_resource_extension(local),
        )
    return None


def _resource_variable(prop_name: str, resource: DemoResource,
                       used: dict[str, tuple[str, str]]) -> str:
    """A deterministic, unique process-variable name for a picker property."""
    base = f"{prop_name}Property"
    candidate = base
    index = 2
    while candidate in used and used[candidate] != (resource.name,
                                                    resource.type_qname):
        candidate = f"{base}{index}"
        index += 1
    used[candidate] = (resource.name, resource.type_qname)
    return candidate


def _xml_prefix(local_name: str) -> str:
    prefix = re.sub(r"[^A-Za-z0-9_.-]", "", local_name.lower()) or "resource"
    return prefix if prefix[0].isalpha() or prefix[0] == "_" else f"r{prefix}"


def _xml_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)


def _resource_entries(fields: tuple[DemoResourceField, ...],
                      path: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Scalar attributes and nested elements for one configuration level."""
    attrs: list[tuple[str, str]] = []
    children: list[str] = []
    for position, field in enumerate(fields):
        if field.children or field.many:
            child_path = f"{path}_{field.name}_{position}"
            inner_attrs, inner_children = _resource_entries(
                field.children, child_path)
            rendered_attrs = "".join(
                f' {name}="{_escape_xml_attr(value)}"'
                for name, value in inner_attrs)
            if field.many and not field.children:
                children.append(
                    f"<{field.name}>{_xml_text(field.value or '')}</{field.name}>")
            elif inner_children:
                children.append(
                    f'<{field.name} xmi:id="_{_xml_id(child_path)}"'
                    f'{rendered_attrs}>{"".join(inner_children)}</{field.name}>')
            else:
                children.append(
                    f'<{field.name} xmi:id="_{_xml_id(child_path)}"'
                    f'{rendered_attrs}/>')
        else:
            attrs.append((field.name, field.value or ""))
    return attrs, children


def resource_text(resource: DemoResource, module_package: str) -> str:
    """The ``jndi:namedResource`` document for a sample shared resource."""
    namespace, local = _split_qname(resource.type_qname)
    prefix = _xml_prefix(local)
    attrs, children = _resource_entries(resource.fields, resource.name)
    rendered_attrs = "".join(
        f' {name}="{_escape_xml_attr(value)}"' for name, value in attrs)
    jndi_name = f"{module_package}.{resource.name}"
    configuration = (
        f'<jndi:configuration xsi:type="{prefix}:{local}" '
        f'xmi:id="_{_xml_id(resource.name)}Configuration"{rendered_attrs}>'
        f'{"".join(children)}</jndi:configuration>'
        if children else
        f'<jndi:configuration xsi:type="{prefix}:{local}" '
        f'xmi:id="_{_xml_id(resource.name)}Configuration"{rendered_attrs}/>')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<jndi:namedResource xmi:version="2.0" '
        'xmlns:xmi="http://www.omg.org/XMI" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        f'xmlns:{prefix}="{_escape_xml_attr(namespace)}" '
        'xmlns:jndi="http://xsd.tns.tibco.com/amf/models/sharedresource/jndi" '
        f'xmi:id="_{_xml_id(resource.name)}" '
        f'name="{_escape_xml_attr(jndi_name)}" type="{prefix}:{local}">\n'
        f'  {configuration}\n'
        '</jndi:namedResource>\n')


def _write_demo_resources(app: DemoApp, module_dir: Path) -> tuple[Path, ...]:
    """Write the sample shared-resource instances into the demo module."""
    if not app.resources:
        return ()
    package = app.package or app.name.lower()
    base = Path(module_dir) / "Resources" / Path(*package.split("."))
    written = []
    for resource in app.resources:
        path = base / f"{resource.name}.{resource.file_extension}"
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(resource_text(resource, package), encoding="utf-8")
        written.append(path)
    return tuple(written)


def _resource_bindings(app: DemoApp) -> list[DemoResourceBinding]:
    bindings: dict[str, DemoResourceBinding] = {}
    for activity in app.activities:
        for binding in activity.resource_bindings:
            bindings.setdefault(binding.variable, binding)
    return list(bindings.values())


def _add_resource_variables(text: str, app: DemoApp) -> str:
    """Declare process property variables pointing at the sample resources."""
    bindings = [
        binding for binding in _resource_bindings(app)
        if not re.search(
            rf'<bpws:variable\b[^>]*\bname="{re.escape(binding.variable)}"', text)
    ]
    if not bindings:
        return text
    package = app.package or app.name.lower()
    variables = "".join(
        f'<bpws:variable name="{_escape_xml_attr(binding.variable)}" '
        'sca-bpel:hotUpdate="true" sca-bpel:privateProperty="false" '
        'sca-bpel:property="yes" '
        f'sca-bpel:sharedResourceType="{_escape_xml_attr(binding.type_qname)}" '
        'type="xsd:string">'
        f'<bpws:from><bpws:literal>{_xml_text(f"{package}.{binding.resource}")}'
        '</bpws:literal></bpws:from></bpws:variable>'
        for binding in bindings)
    anchor = "</bpws:variables>"
    position = text.find(anchor)
    if position >= 0:
        return text[:position] + variables + text[position:]
    root = re.search(r"<bpws:process\b[^>]*>", text)
    scope = root.group(0) if root else text
    declarations = ""
    if "xmlns:sca-bpel=" not in scope:
        declarations += (' xmlns:sca-bpel='
                         '"http://docs.oasis-open.org/ns/opencsa/sca-bpel/200801"')
    if "xmlns:xsd=" not in scope:
        declarations += ' xmlns:xsd="http://www.w3.org/2001/XMLSchema"'
    variables_element = f"<bpws:variables{declarations}>{variables}</bpws:variables>"
    process_info = re.search(r"<tibex:ProcessInfo\b[^>]*?/>", text)
    if process_info:
        at = process_info.end()
    elif root:
        at = root.end()
    else:
        return text
    return text[:at] + variables_element + text[at:]
