"""Visibility and enablement rule builders for shared-resource sections."""
from __future__ import annotations

from ...descriptor import Field
from ...java_emitter import (
    Access,
    AnonClass,
    Assign,
    BinOp,
    Block,
    Call,
    CallStmt,
    Cast,
    Decl,
    Expr,
    For,
    If,
    Lit,
    Method,
    Not,
    Param,
    Ref,
    Return,
    Ternary,
    While,
    render_statements,
)
from ..common import _cap, _label


def _scalar_rule_control(rule, fields_in_group: list[Field]):
    """Resolve the listen/read expressions for a rule controller field."""
    ctrl = rule.field
    read_expr: Expr | None = None
    listen_expr: Expr | None = None
    listen_kind = None  # selection | modify
    for ff in fields_in_group:
        if ff.name != ctrl:
            continue
        controls = Call(Ref(f"{ff.name}BindingField.getControls()"), "get", [Lit(0)])
        if getattr(ff, 'enum', None) and ff.type == 'string':
            listen_expr = Ref(ff.name + 'Combo')
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif ff.type in ('boolean', 'bool'):
            listen_expr = Cast('org.eclipse.swt.widgets.Button', controls)
            read_expr = Call(listen_expr, 'getSelection', [])
            listen_kind = 'selection'
        elif ff.type in ('int', 'integer', 'short', 'long'):
            listen_expr = Cast('org.eclipse.swt.widgets.Spinner', controls)
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif getattr(ff, 'control', None) == 'file':
            listen_expr = Ref(ff.name + 'Text')
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        elif getattr(ff, 'resource_type', None) or getattr(ff, 'control', None) == 'keyvalue':
            break  # cannot read this control's value reliably
        else:
            listen_expr = Cast('org.eclipse.swt.widgets.Text', controls)
            read_expr = Call(listen_expr, 'getText', [])
            listen_kind = 'modify'
        break
    return listen_expr, read_expr, listen_kind


def _scalar_rule_condition(rule, read_expr, listen_kind):
    """Build the combined rule condition, or None when the rule has none."""
    conds = []
    if listen_kind == 'selection':
        if rule.equals is not None:
            conds.append(read_expr if str(rule.equals).lower() == 'true' else Not(read_expr))
        if rule.not_equals is not None:
            conds.append(Not(read_expr) if str(rule.not_equals).lower() == 'true' else read_expr)
    else:
        if rule.equals is not None:
            conds.append(Call(Lit(rule.equals), 'equals', [read_expr]))
        if rule.not_equals is not None:
            conds.append(Not(Call(Lit(rule.not_equals), 'equals', [read_expr])))
        if rule.in_values:
            conds.append(Call(Call(Ref('java.util.Arrays'), 'asList',
                                   [Lit(v) for v in rule.in_values]),
                              'contains', [read_expr]))
    if not conds:
        return None
    cond = conds[0]
    for extra in conds[1:]:
        cond = BinOp(cond, '&&', extra)
    return cond


def _scalar_rule_target(f: Field) -> str:
    """The control expression a rule toggles for a field of this kind."""
    if getattr(f, 'resource_type', None):
        return f.name + 'Field.getViewer().getControl()'
    if getattr(f, 'enum', None) and f.type == 'string':
        return f.name + 'Combo'
    if getattr(f, 'control', None) == 'file':
        return f.name + 'Cell'
    return f.name + 'Row'


def _scalar_is_helper_field(f: Field) -> bool:
    """Whether the field is drawn with a BWFieldFactory helper row."""
    return (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool')
            and not getattr(f, 'resource_type', None)
            and not getattr(f, 'enum', None) and getattr(f, 'control', None) != 'file')


def _scalar_is_modprop_cell(f: Field, is_helper: bool) -> bool:
    """Whether a module-property field is wrapped in a cell composite."""
    if is_helper:
        return False
    return (
        (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool', 'file')
         and getattr(f, 'module_property', True) and not getattr(f, 'resource_type', None))
        or (getattr(f, 'enum', None) and f.type == 'string' and getattr(f, 'module_property', True))
        or (f.type == 'file')
    )


def _scalar_hide_target(f: Field, target: str) -> tuple[bool, str]:
    """Return ``(is_helper, control expression to hide/toggle)`` for a field."""
    # for module-prop fields wrapped in a cell, hide the whole cell composite
    is_helper = _scalar_is_helper_field(f)
    if is_helper:
        return True, f.name + 'Row'
    if _scalar_is_modprop_cell(f, is_helper):
        return False, f.name + 'Cell'
    if getattr(f, 'resource_type', None):
        return False, f.name + 'Row'
    return False, target


def _scalar_required_block(f: Field, local: str, cond, is_helper: bool) -> Block:
    _req_label = _label(f)
    label_expr = (f.name + 'BindingField.getFieldLabel()' if is_helper
                  else f.name + 'Link' if getattr(f, 'resource_type', None)
                  else f.name + 'Label')
    if is_helper:
        # BWSRFieldFactory discards the label for some controls (for example
        # the password field), so getFieldLabel() can be null. Fall back to
        # the first Label in the field's row so requiredWhen still marks it.
        label_var = '_' + f.name + 'Label'
        return Block((
            Decl("boolean", local, cond),
            Decl("org.eclipse.swt.widgets.Label", label_var, Ref(label_expr)),
            If(BinOp(Ref(label_var), "==", Lit(None)),
               then=(Assign(Ref(label_var),
                            Call(None, "rowLabel", [Ref(f.name + 'Row')])),)),
            If(BinOp(Ref(label_var), "!=", Lit(None)),
               then=(CallStmt(Call(Ref(label_var), "setText",
                                   [Ternary(Ref(local), Lit(f"{_req_label} *"),
                                            Lit(_req_label))])),)),
        ))
    return Block((
        Decl("boolean", local, cond),
        If(BinOp(Ref(label_expr), "!=", Lit(None)),
           then=(CallStmt(Call(Ref(label_expr), "setText",
                               [Ternary(Ref(local), Lit(f"{_req_label} *"), Lit(_req_label))])),)),
    ))


def _scalar_enabled_block(local: str, cond, ctrl_to_hide: str) -> Block:
    return Block((
        Decl("boolean", local, cond),
        If(BinOp(Ref(ctrl_to_hide), "!=", Lit(None)),
           then=(CallStmt(Call(None, "setEnabledRecursive",
                               [Ref(ctrl_to_hide), Ref(local)])),)),
    ))


def _scalar_visible_block(f: Field, local: str, cond, is_helper: bool,
                          ctrl_to_hide: str) -> Block:
    _label_ctrl = (f.name + 'BindingField.getFieldLabel()' if is_helper
                   else f.name + 'Label')
    _target_ctrl = Cast("org.eclipse.swt.widgets.Control", Ref(ctrl_to_hide))
    return Block((
        Decl("boolean", local, cond),
        If(BinOp(Ref(_label_ctrl), "!=", Lit(None)),
           then=(
               CallStmt(Call(Ref(_label_ctrl), "setVisible", [Ref(local)])),
               If(BinOp(Call(Ref(_label_ctrl), "getLayoutData", []), "instanceof",
                        Ref("org.eclipse.swt.layout.GridData")),
                  then=(Assign(Access(Cast("org.eclipse.swt.layout.GridData",
                                           Call(Ref(_label_ctrl), "getLayoutData", [])),
                                      "exclude"),
                               Not(Ref(local))),)),
           )),
        If(BinOp(Ref(ctrl_to_hide), "!=", Lit(None)),
           then=(
               CallStmt(Call(_target_ctrl, "setVisible", [Ref(local)])),
               CallStmt(Call(_target_ctrl, "setEnabled", [Ref(local)])),
               If(BinOp(Call(_target_ctrl, "getLayoutData", []), "instanceof",
                        Ref("org.eclipse.swt.layout.GridData")),
                  then=(Assign(Access(Cast("org.eclipse.swt.layout.GridData",
                                           Call(_target_ctrl, "getLayoutData", [])),
                                      "exclude"),
                               Not(Ref(local))),)),
           )),
    ))


def _scalar_rule_update(
    f: Field,
    mode: str,
    rule,
    local: str,
    fields_in_group: list[Field],
    *,
    vis_updates: list,
    controller_widgets: set,
) -> None:
    """Append the visibility/enablement update for one declared rule."""
    listen_expr, read_expr, listen_kind = _scalar_rule_control(rule, fields_in_group)
    if read_expr is None:
        return
    listen_text = listen_expr.render()
    if isinstance(listen_expr, (Cast, BinOp, Ternary)):
        listen_text = f"({listen_text})"
    controller_widgets.add((listen_text, listen_kind))
    if getattr(f, 'control', None) == 'keyvalue':
        return
    target = _scalar_rule_target(f)
    cond = _scalar_rule_condition(rule, read_expr, listen_kind)
    if cond is None:
        return
    is_helper, ctrl_to_hide = _scalar_hide_target(f, target)
    if mode == 'required':
        vis_updates.append(_scalar_required_block(f, local, cond, is_helper))
    elif mode == 'enabled':
        vis_updates.append(_scalar_enabled_block(local, cond, ctrl_to_hide))
    else:
        vis_updates.append(_scalar_visible_block(f, local, cond, is_helper, ctrl_to_hide))


def _scalar_rules(fields_in_group: list[Field]) -> tuple:
    """Collect declared rules and build their visibility/enablement updates."""
    # visibility/enablement rules: every declared rule applies independently.
    # visibleWhen toggles visibility + layout exclusion, enabledWhen toggles
    # enablement recursively and requiredWhen toggles the " *" label marker.
    # A hidden field still gets its enabled/required updates: they are
    # harmless while invisible and the state is already correct when the
    # field becomes visible again.
    vis_updates: list[Block] = []
    controller_widgets: set[tuple[str, str | None]] = set()
    rules_to_apply = []
    for f in fields_in_group:
        declared = []
        for mode, attr in (
            ('visible', 'visible_when'),
            ('enabled', 'enabled_when'),
            ('required', 'required_when'),
        ):
            rule = getattr(f, attr, None)
            if rule:
                declared.append((mode, rule))
        for mode, rule in declared:
            # Single-rule fields keep the original `_v` local; combined
            # rules get distinct names so no block can shadow another.
            local = '_v' if len(declared) == 1 else {
                'visible': '_vis', 'enabled': '_en', 'required': '_req'}[mode]
            rules_to_apply.append((f, mode, rule, local))
    for f, mode, rule, local in rules_to_apply:
        _scalar_rule_update(f, mode, rule, local, fields_in_group, vis_updates=vis_updates, controller_widgets=controller_widgets)
    needs_row_label = any(mode == 'required' and _scalar_is_helper_field(f)
                          for f, mode, _rule, _local in rules_to_apply)
    return vis_updates, controller_widgets, needs_row_label


def _row_label_method() -> Method:
    """A helper returning the first Label in a row (requiredWhen fallback)."""
    return Method(
        "org.eclipse.swt.widgets.Label", "rowLabel",
        params=(Param("org.eclipse.swt.widgets.Composite", "row"),),
        body=(
            For(Decl("org.eclipse.swt.widgets.Control", "_c"),
                Call(Ref("row"), "getChildren", []),
                body=(
                    If(BinOp(Ref("_c"), "instanceof",
                             Ref("org.eclipse.swt.widgets.Label")),
                       then=(Return(Cast("org.eclipse.swt.widgets.Label",
                                         Ref("_c"))),)),
                )),
            Return(Lit(None)),
        ),
        modifiers=("private", "static"))


def _scalar_visibility(vis_updates: list, controller_widgets: set,
                       needs_row_label: bool = False) -> tuple:
    """Build the visibility methods, hook and controller listeners."""
    vis_methods = []
    vis_hook = None
    vis_listeners = []
    if vis_updates:
        # layout refresh omitted (section API differs across BW versions)
        vis_methods.append(Method(
            "void", "updateVisibility",
            body=(*vis_updates, CallStmt(Call(None, "refreshLayout", []))),
            modifiers=("private",)))
        vis_methods.append(Method(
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
            modifiers=("private",)))
        if needs_row_label:
            vis_methods.append(_row_label_method())
        vis_hook = CallStmt(Call(None, "updateVisibility", []))
        for cw, kind in sorted(controller_widgets):
            selection_listener = Method(
                "void", "widgetSelected",
                params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                body=(CallStmt(Call(None, "updateVisibility", [])),),
                modifiers=("public",), annotations=("Override",))
            if kind == 'selection':
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addSelectionListener",
                                       [AnonClass("org.eclipse.swt.events.SelectionAdapter",
                                                  members=(selection_listener,))])),)))
            else:
                modify_listener = Method(
                    "void", "modifyText",
                    params=(Param("org.eclipse.swt.events.ModifyEvent", "e"),),
                    body=(CallStmt(Call(None, "updateVisibility", [])),),
                    modifiers=("public",), annotations=("Override",))
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addModifyListener",
                                       [AnonClass("org.eclipse.swt.events.ModifyListener",
                                                  members=(modify_listener,))])),)))
                vis_listeners.append(If(
                    BinOp(Ref(cw), "!=", Lit(None)),
                    then=(CallStmt(Call(Ref(cw), "addSelectionListener",
                                       [AnonClass("org.eclipse.swt.events.SelectionAdapter",
                                                  members=(selection_listener,))])),)))
    return vis_methods, vis_hook, vis_listeners


def _scalar_enable_helper(fields_in_group: list[Field], needs_enable_helper: bool, extra_methods: list) -> bool:
    """Append the recursive enable helper when needed; return whether it is needed."""
    if any(getattr(f, 'enabled_when', None) for f in fields_in_group):
        needs_enable_helper = True
    if needs_enable_helper:
        extra_methods.append(Method(
            "void", "setEnabledRecursive",
            params=(Param("org.eclipse.swt.widgets.Control", "_c"),
                    Param("boolean", "_enabled")),
            body=(
                If(BinOp(BinOp(Ref("_c"), "==", Lit(None)), "||",
                         Call(Ref("_c"), "isDisposed", [])),
                   then=(Return(),)),
                CallStmt(Call(Ref("_c"), "setEnabled", [Ref("_enabled")])),
                If(BinOp(Ref("_c"), "instanceof", Ref("org.eclipse.swt.widgets.Composite")),
                   then=(For(Decl("org.eclipse.swt.widgets.Control", "_child"),
                             Call(Cast("org.eclipse.swt.widgets.Composite", Ref("_c")),
                                  "getChildren", []),
                             body=(CallStmt(Call(None, "setEnabledRecursive",
                                                 [Ref("_child"), Ref("_enabled")])),)),)),
            ),
            modifiers=("private", "static")))
    return needs_enable_helper


def _scalar_value_maps(fields_in_group: list[Field], *, name: str, lower: str, field_binds: list) -> None:
    """Append value-map listeners to the field bindings."""
    # value maps: changing one field updates another (e.g. scheme -> port)
    for f in fields_in_group:
        vmap = getattr(f, 'value_map', None)
        if not isinstance(vmap, dict):
            continue
        controller = next((x for x in fields_in_group if x.name == vmap.get('field')), None)
        if controller is None:
            continue
        if getattr(controller, 'enum', None) and controller.type == 'string':
            ctrl = f"{controller.name}Combo"
        else:
            ctrl = f"{controller.name}BindingField.getControls().get(0)"
        if f.type in ('int', 'integer', 'short', 'long'):
            target = Cast("org.eclipse.swt.widgets.Spinner",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setSelection"
        elif f.type in ('boolean', 'bool'):
            target = Cast("org.eclipse.swt.widgets.Button",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setSelection"
        else:
            target = Cast("org.eclipse.swt.widgets.Text",
                          Call(Ref(f"{f.name}BindingField.getControls()"), "get", [Lit(0)]))
            setter = "setText"
        target_literal = f"{_cap(lower)}Package.eINSTANCE.get{name}_{_cap(f.name)}()"
        map_cases = []
        for key, value in (vmap.get('values') or {}).items():
            if f.type in ('int', 'integer', 'short', 'long'):
                model_value: Expr = Call(Ref("Integer"), "valueOf", [Lit(int(value))])
            elif f.type in ('boolean', 'bool'):
                model_value = Call(Ref("Boolean"), "valueOf",
                                   [Lit(str(value).lower() == 'true')])
            else:
                model_value = Lit(str(value))
            map_cases.append(If(
                Call(Lit(str(key)), "equals", [Ref("_value")]),
                then=(CallStmt(Call(target, setter, [Ref(str(value))])),
                      CallStmt(Call(Ref("getInput()"), "eSet",
                                    [Ref(target_literal), model_value]))),
            ))
        map_listener = Method(
            "void", "widgetSelected",
            params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
            body=(Decl("String", "_value", Call(Ref(ctrl), "getText", [])), *map_cases),
            modifiers=("public",), annotations=("Override",))
        field_binds.append(render_statements((CallStmt(Call(
            Ref(ctrl), "addSelectionListener",
            [AnonClass("org.eclipse.swt.events.SelectionAdapter", members=(map_listener,))])),),
            level=2))
