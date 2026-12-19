"""Shared-resource runtime context used by the activity manifest templates."""

from __future__ import annotations

from ..descriptor import Descriptor, Property
from ..render_model import RenderModel, as_render_model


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
