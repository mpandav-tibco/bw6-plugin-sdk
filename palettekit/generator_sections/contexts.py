"""Accumulated rendering contexts for one section and one property."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..descriptor import Property, ValueSource
from ..java_emitter import (
    Assign,
    Call,
    CallStmt,
    Expr,
    Lit,
    New,
    Ref,
    Stmt,
    render_member,
    render_statements,
)
from ..java_emitter import Field as JavaField
from ..render_model import RenderModel
from .helpers import _activity_rule_declarations, _property_kind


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

