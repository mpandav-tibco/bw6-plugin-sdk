"""Shared-resource references: QNames, resource lookup and the property-field emitter."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..descriptor import Property, implicit_resource_picker, is_resource_ref_property
from ..java_emitter import Assign, Call, CallStmt, Lit, New, Ref
from ..render_model import RenderModel

if TYPE_CHECKING:
    from .context import _PropContext, _SectionContext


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
