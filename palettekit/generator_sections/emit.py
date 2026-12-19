"""Property emission dispatch: resource reference, radio, plain control, then binding."""

from __future__ import annotations

from .binding import _emit_binding
from .buttons import _emit_button
from .context import _PropContext, _SectionContext
from .controls import (
    _emit_activity_reference,
    _emit_checkbox,
    _emit_combo,
    _emit_datetime,
    _emit_directory,
    _emit_file,
    _emit_password,
    _emit_radio,
    _emit_spinner,
    _emit_text,
)
from .resources import _emit_resource_ref, _prop_is_resource_ref
from .table import _emit_table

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
