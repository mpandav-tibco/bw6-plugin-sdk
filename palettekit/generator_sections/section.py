"""Section assembly: build the Java snippets of one activity property section."""

from __future__ import annotations

from ..java_emitter import Assign, Call, CallStmt, Lit, New, Ref, render_member
from ..render_model import RenderModel, as_render_model
from ..sharedresource.sections import _scalar_enable_helper
from .context import _make_prop_context, _PropContext, _SectionContext
from .emit import _emit_property
from .rules import (
    _activity_rule_listeners,
    _activity_rule_updates,
    _activity_visibility_methods,
)
from .values import _values_refresh_code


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
