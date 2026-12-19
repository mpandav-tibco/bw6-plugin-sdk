"""Emitters for plain SWT controls (text, combo, radio, pickers, ...)."""

from __future__ import annotations

from ..descriptor import Property
from ..java_emitter import (
    ArrayInit,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Comment,
    Lit,
    New,
    Raw,
    Ref,
    java_string,
    render_statements,
)
from ..render_model import RenderModel
from .contexts import _PropContext, _SectionContext
from .helpers import (
    _populate_method,
    _prop_resource_name,
    _qname_const_name,
    _resource_qname,
    _values_resource_property,
)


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


