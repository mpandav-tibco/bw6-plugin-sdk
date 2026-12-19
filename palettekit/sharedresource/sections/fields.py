"""Scalar field builders for shared-resource sections."""
from __future__ import annotations

import re

from ...descriptor import Field
from ...java_emitter import (
    Access,
    AnonClass,
    Assign,
    BinOp,
    Call,
    CallStmt,
    Cast,
    Decl,
    Expr,
    If,
    Lit,
    Method,
    New,
    Param,
    Ref,
    Stmt,
    Ternary,
)
from ..common import _cap, _jfield, _jstmt, _label
from ..keyvalue import _keyvalue_fragments


def _scalar_group_prefix(f: Field, declared_groups: set) -> tuple:
    """Return the group-section prefix statements and parent composite for a field."""
    group_prefix = []
    create_parent = 'parent'
    _group = getattr(f, 'group', None)
    if _group:
        _gname = str(_group.get('name') or 'group')
        _gvar = 'group' + _cap(re.sub(r'[^A-Za-z0-9]+', '', _gname))
        if _gvar not in declared_groups:
            declared_groups.add(_gvar)
            _glabel = str(_group.get('label') or _gname)
            section_style: Expr = Ref("org.eclipse.ui.forms.widgets.Section.TWISTIE"
                                " | org.eclipse.ui.forms.widgets.Section.TITLE_BAR")
            if not _group.get('collapsed'):
                section_style = BinOp(section_style, "|",
                                      Ref("org.eclipse.ui.forms.widgets.Section.EXPANDED"))
            group_prefix.append(_jstmt(
                Decl("org.eclipse.ui.forms.widgets.Section", f"{_gvar}Section",
                     Call(Ref("toolkit"), "createSection", [Ref("parent"), section_style])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setText", [Lit(_glabel)])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setLayoutData",
                              [New("org.eclipse.swt.layout.GridData",
                                   [Ref("org.eclipse.swt.SWT.FILL"),
                                    Ref("org.eclipse.swt.SWT.FILL"),
                                    Lit(True), Lit(False), Lit(2), Lit(1)])])),
                Decl("org.eclipse.swt.widgets.Composite", f"{_gvar}Composite",
                     Call(Ref("toolkit"), "createComposite", [Ref(f"{_gvar}Section")])),
                CallStmt(Call(Ref(f"{_gvar}Composite"), "setLayout",
                              [New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])])),
                CallStmt(Call(Ref(f"{_gvar}Section"), "setClient", [Ref(f"{_gvar}Composite")])),
            ))
        create_parent = _gvar + 'Composite'
    return group_prefix, create_parent


def _scalar_field_boolean(fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a boolean field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createAttributeBindingCheckButton", [Ref(f"{fname}Row"), Lit(label), Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Row"
    return ro_target


def _scalar_field_int(f: Field, fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for an integer field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createAttributeBindingSpinner", [Ref(f"{fname}Row"), Lit(label), Lit(tooltip), Lit("")]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    _val = getattr(f, 'validation', None) or {}
    _min, _max = _val.get('min'), _val.get('max')
    if _min is not None or _max is not None:
        try:
            _min_i = int(_min) if _min is not None else None
            _max_i = int(_max) if _max is not None else None
        except (TypeError, ValueError):
            _min_i = _max_i = None
        if _min_i is not None or _max_i is not None:
            _body: list[Stmt] = [Decl("org.eclipse.swt.widgets.Spinner", "_spinner",
                          Cast("org.eclipse.swt.widgets.Spinner",
                               Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)])))]
            if _min_i is not None:
                _body.append(CallStmt(Call(Ref("_spinner"), "setMinimum", [Lit(_min_i)])))
            if _max_i is not None:
                _body.append(CallStmt(Call(Ref("_spinner"), "setMaximum", [Lit(_max_i)])))
            field_binds.append(_jstmt(
                If(BinOp(Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]),
                         "instanceof", Ref("org.eclipse.swt.widgets.Spinner")),
                   then=tuple(_body)),
            ))
    ro_target = fname + "Row"
    return ro_target


def _scalar_field_resource(f: Field, fname: str, label: str, tooltip: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a resource-reference field; return its read-only target."""
    rtype = str(f.resource_type)
    if rtype.startswith('{') and '}' in rtype:
        ns_r, local_r = rtype[1:].split('}', 1)
        prefix_r = ns_r.rstrip('/').split('/')[-1].lower() if '/' in ns_r else local_r.lower()
    else:
        ns_r, local_r, prefix_r = rtype, rtype, rtype.lower()
    qn_name = fname.upper() + '_QNAME'
    field_decls.append(_jfield("javax.xml.namespace.QName", qn_name, init=New("javax.xml.namespace.QName", [Lit(ns_r), Lit(local_r), Lit(prefix_r)]), modifiers=("protected", "static", "final")))
    prefix_name = _cap(fname)
    extension = (getattr(f, 'resource_file_extension', '')
                 or local_r[:1].lower() + local_r[1:] + 'Resource')
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    if getattr(f, 'resource_viewer', 'resource') == 'identity':
        field_decls.append(_jfield("com.tibco.bw.sharedresource.common.design.viewer.IdentityReferenceViewer", f"{fname}Viewer"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)])),
            CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])])),
            Assign(Ref(f"{fname}Viewer"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createIdentityReferenceViewer", [Ref("toolkit"), Ref(f"{fname}Row"), Lit(label), Lit(tooltip), Ref(qn_name), Lit(extension)])),
        ))
        field_binds.append(_jstmt(CallStmt(Call(None, "bindIndentityReference", [Ref(f"{fname}Viewer"), Ref(qn_name)]))))
        ro_target = fname + "Row"
    else:
        field_decls.append(_jfield("org.eclipse.ui.forms.widgets.ImageHyperlink", f"{fname}Link"))
        field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Control"))
        field_decls.append(_jfield("com.tibco.bw.sharedresource.common.design.viewer.BWResourceReferenceViewer", f"{fname}Viewer"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)])),
            CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])])),
            Assign(Ref(f"{fname}Link"), Call(Ref("toolkit"), "createImageHyperlink", [Ref(f"{fname}Row"), Ref("org.eclipse.swt.SWT.NONE")])),
            CallStmt(Call(Ref(f"{fname}Link"), "setText", [Lit(label)])),
            CallStmt(Call(Ref(f"{fname}Link"), "setToolTipText", [Lit(tooltip)])),
            Assign(Ref(f"{fname}Control"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref(f"{fname}Row"), Lit(2)])),
            Assign(Ref(f"{fname}Viewer"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), "createBWResourceReferenceViewer", [Ref("toolkit"), Ref(f"{fname}Control"), Ref(f"{fname}Link"), Lit(prefix_name), Ref(qn_name), Lit(extension)])),
        ))
        field_binds.append(_jstmt(CallStmt(Call(None, "bindBWNamedResourceReference", [Ref(f"{fname}Viewer"), Lit(prefix_name)]))))
        ro_target = fname + "Row"
    return ro_target


def _scalar_field_keyvalue(fname: str, literal: str, label: str, tooltip: str, *, field_decls: list, field_creates: list, field_binds: list, extra_methods: list) -> str:
    """Append declarations/creates/binds for a key/value field; return its read-only target."""
    _d, _c, _b, _m = _keyvalue_fragments(fname, literal, label, tooltip)
    field_decls.append(_d)
    field_creates.append(_c)
    field_binds.append(_b)
    extra_methods.extend(_m)
    ro_target = fname + "Cell"
    return ro_target


def _scalar_field_enum(f: Field, fname: str, label: str, tooltip: str, literal: str, modprop: bool, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for an enum field; return its read-only target."""
    enum_vals = list(getattr(f, 'enum', []) or [])
    if modprop:
        field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Cell"))
        field_decls.append(_jfield("org.eclipse.swt.custom.CCombo", f"{fname}Combo"))
        field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
            Assign(Ref(f"{fname}Cell"), New("org.eclipse.swt.widgets.Composite", [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")])),
            Decl("org.eclipse.swt.layout.GridLayout", f"{fname}CellLayout", New("org.eclipse.swt.layout.GridLayout", [Lit(2), Lit(False)])),
            Assign(Access(Ref(f"{fname}CellLayout"), "marginWidth"), Lit(0)),
            Assign(Access(Ref(f"{fname}CellLayout"), "marginHeight"), Lit(0)),
            Assign(Access(Ref(f"{fname}CellLayout"), "horizontalSpacing"), Lit(0)),
            CallStmt(Call(Ref(f"{fname}Cell"), "setLayout", [Ref(f"{fname}CellLayout")])),
            CallStmt(Call(Ref(f"{fname}Cell"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
            Assign(Ref(f"{fname}Combo"), New("org.eclipse.swt.custom.CCombo", [Ref(f"{fname}Cell"), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|", Ref("org.eclipse.swt.SWT.READ_ONLY"))])),
            CallStmt(Call(Ref(f"{fname}Combo"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        ))
        for ev in enum_vals:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "add", [Lit(str(ev))]))))
        if tooltip:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "setToolTipText", [Lit(tooltip)]))))
        field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("BWFieldFactory.getInstance()"), "createSRAttributeBindingField", [Ref(f"{fname}Cell"), Ref(f"{fname}Combo"), Ref("com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE"), Ref(f"{fname}Label")]))))
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}BindingField"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.LEFT"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(False), Lit(False)])]))))
        field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
        ro_target = fname + "Cell"
    else:
        field_decls.append(_jfield("org.eclipse.swt.custom.CCombo", f"{fname}Combo"))
        field_creates.append(_jstmt(
            Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
            Assign(Ref(f"{fname}Combo"), New("org.eclipse.swt.custom.CCombo", [Ref("parent"), BinOp(Ref("org.eclipse.swt.SWT.BORDER"), "|", Ref("org.eclipse.swt.SWT.READ_ONLY"))])),
            CallStmt(Call(Ref(f"{fname}Combo"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        ))
        for ev in enum_vals:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "add", [Lit(str(ev))]))))
        if tooltip:
            field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Combo"), "setToolTipText", [Lit(tooltip)]))))
        field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}Combo"), Ref("getInput()"), Ref(literal)]))))
        ro_target = fname + "Combo"
    return ro_target


def _scalar_field_file(fname: str, label: str, tooltip: str, literal: str, modprop: bool, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a file field; return its read-only target."""
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Cell"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Text", f"{fname}Text"))
    if modprop:
        field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_creates.append(_jstmt(
        Assign(Ref(f"{fname}Label"), Call(Ref("BWFieldFactory.getInstance()"), "createLabel", [Ref("parent"), Lit(label), Lit(False)])),
        Assign(Ref(f"{fname}Cell"), New("org.eclipse.swt.widgets.Composite", [Ref("parent"), Ref("org.eclipse.swt.SWT.NONE")])),
        Decl("org.eclipse.swt.layout.GridLayout", f"{fname}CellLayout", New("org.eclipse.swt.layout.GridLayout", [Lit(3 if modprop else 2), Lit(False)])),
        Assign(Access(Ref(f"{fname}CellLayout"), "marginWidth"), Lit(0)),
        Assign(Access(Ref(f"{fname}CellLayout"), "marginHeight"), Lit(0)),
        Assign(Access(Ref(f"{fname}CellLayout"), "horizontalSpacing"), Lit(4)),
        CallStmt(Call(Ref(f"{fname}Cell"), "setLayout", [Ref(f"{fname}CellLayout")])),
        CallStmt(Call(Ref(f"{fname}Cell"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
        Assign(Ref(f"{fname}Text"), New("org.eclipse.swt.widgets.Text", [Ref(f"{fname}Cell"), Ref("org.eclipse.swt.SWT.BORDER")])),
        CallStmt(Call(Ref(f"{fname}Text"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False)])])),
    ))
    if modprop:
        field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("BWFieldFactory.getInstance()"), "createSRAttributeBindingField", [Ref(f"{fname}Cell"), Ref(f"{fname}Text"), Ref("com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE"), Ref(f"{fname}Label")]))))
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}BindingField"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.LEFT"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(False), Lit(False)])]))))
    field_creates.append(_jstmt(
        Decl("org.eclipse.swt.widgets.Button", f"{fname}Browse",
             Call(Ref("toolkit"), "createButton",
                  [Ref(f"{fname}Cell"), Lit("Browse..."), Ref("org.eclipse.swt.SWT.PUSH")])),
        CallStmt(Call(Ref(f"{fname}Browse"), "addSelectionListener", [AnonClass(
            "org.eclipse.swt.events.SelectionAdapter",
            members=(Method(
                "void", "widgetSelected",
                params=(Param("org.eclipse.swt.events.SelectionEvent", "e"),),
                body=(
                    Decl("org.eclipse.swt.widgets.FileDialog", "dlg",
                         New("org.eclipse.swt.widgets.FileDialog",
                             [Call(Ref("parent"), "getShell", []),
                              Ref("org.eclipse.swt.SWT.OPEN")])),
                    Decl("String", "p", Call(Ref("dlg"), "open", [])),
                    If(BinOp(Ref("p"), "!=", Lit(None)),
                       then=(CallStmt(Call(Ref(f"{fname}Text"), "setText",
                                           [Ref("p")])),)),
                ),
                modifiers=("public",), annotations=("Override",)),),
        )])),
    ))
    if tooltip:
        field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Text"), "setToolTipText", [Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}{'BindingField' if modprop else 'Text'}"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Cell"
    return ro_target


def _scalar_field_text(f: Field, fname: str, label: str, tooltip: str, literal: str, *, field_decls: list, field_creates: list, field_binds: list) -> str:
    """Append declarations/creates/binds for a plain text field; return its read-only target."""
    field_decls.append(_jfield("com.tibco.bw.design.field.SRAttributeBindingField", f"{fname}BindingField"))
    field_decls.append(_jfield("org.eclipse.swt.widgets.Composite", f"{fname}Row"))
    helper = 'createAttributeBindingPasswordText' if f.type == 'password' else 'createAttributeBindingText'
    field_creates.append(_jstmt(Assign(Ref(f"{fname}Row"), Call(Ref("BWFieldFactory.getInstance()"), "createComposite", [Ref("parent"), Lit(2)]))))
    field_creates.append(_jstmt(CallStmt(Call(Ref(f"{fname}Row"), "setLayoutData", [New("org.eclipse.swt.layout.GridData", [Ref("org.eclipse.swt.SWT.FILL"), Ref("org.eclipse.swt.SWT.CENTER"), Lit(True), Lit(False), Lit(2), Lit(1)])]))))
    field_creates.append(_jstmt(Assign(Ref(f"{fname}BindingField"), Call(Ref("com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory"), helper, [Ref(f"{fname}Row"), Lit(label), Lit(tooltip)]))))
    field_binds.append(_jstmt(CallStmt(Call(Ref("getBindingManager()"), "bind", [Ref(f"{fname}BindingField"), Ref("getInput()"), Ref(literal)]))))
    ro_target = fname + "Row"
    _val = getattr(f, 'validation', None) or {}
    if _val.get('regex'):
        _controls = Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)])
        field_binds.append(_jstmt(
            If(BinOp(_controls, "instanceof", Ref("org.eclipse.swt.widgets.Text")),
               then=(
                   Decl("org.eclipse.swt.widgets.Text", f"{fname}Text",
                        Cast("org.eclipse.swt.widgets.Text", _controls), final=True),
                   CallStmt(Call(Ref(f"{fname}Text"), "addListener", [
                       Ref("org.eclipse.swt.SWT.Modify"),
                       AnonClass("org.eclipse.swt.widgets.Listener", members=(
                           Method(
                               "void", "handleEvent",
                               params=(Param("org.eclipse.swt.widgets.Event", "e"),),
                               body=(
                                   Decl("String", "_v",
                                        Call(Ref(f"{fname}Text"), "getText", [])),
                                   Decl("boolean", "_ok", BinOp(
                                       Call(Ref("_v"), "isEmpty", []), "||",
                                       Call(Call(Call(Ref("java.util.regex.Pattern"),
                                                     "compile", [Lit(str(_val['regex']))]),
                                                  "matcher", [Ref("_v")]),
                                            "find", []))),
                                   CallStmt(Call(Ref(f"{fname}Text"),
                                                 "setToolTipText",
                                                 [Ternary(Ref("_ok"), Lit(""),
                                                          Lit(str(_val.get('message', 'Invalid value'))))])),
                               ),
                               modifiers=("public",), annotations=("Override",)),),
                   )])),
               )),
        ))
    if getattr(f, 'placeholder', ''):
        _text_control = Cast("org.eclipse.swt.widgets.Text",
                             Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]))
        field_creates.append(_jstmt(
            If(BinOp(Call(Ref(f"{fname}BindingField.getControls()"), "get", [Lit(0)]),
                     "instanceof", Ref("org.eclipse.swt.widgets.Text")),
               then=(CallStmt(Call(_text_control, "setMessage", [Lit(f.placeholder)])),)),
        ))
    return ro_target


def _scalar_field(
    f: Field,
    *,
    name: str,
    lower: str,
    needs_enable_helper: bool,
    field_decls: list,
    field_creates: list,
    field_binds: list,
    extra_methods: list,
    declared_groups: set,
) -> bool:
    """Build one field and return whether the enable helper is needed."""
    fname = f.name
    label = _label(f)
    tooltip = str(getattr(f, "tooltip", "") or "").strip()
    feature_accessor = f"get{name}_{_cap(fname)}"
    literal = f"{_cap(lower)}Package.eINSTANCE.{feature_accessor}()"
    modprop = bool(getattr(f, "module_property", True))
    ro_target = None
    create_start = len(field_creates)
    group_prefix, create_parent = _scalar_group_prefix(f, declared_groups)
    field_decls.append(_jfield("org.eclipse.swt.widgets.Label", f"{fname}Label"))
    if f.type in ("boolean", "bool"):
        ro_target = _scalar_field_boolean(fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif f.type in ("int", "integer", "short", "long"):
        ro_target = _scalar_field_int(f, fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif getattr(f, 'resource_type', None):
        ro_target = _scalar_field_resource(f, fname, label, tooltip, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif getattr(f, 'control', None) == 'keyvalue':
        ro_target = _scalar_field_keyvalue(fname, literal, label, tooltip, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds, extra_methods=extra_methods)
    elif getattr(f, 'enum', None) and f.type == 'string':
        ro_target = _scalar_field_enum(f, fname, label, tooltip, literal, modprop, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    elif f.type == 'file' or getattr(f, 'control', None) == 'file':
        ro_target = _scalar_field_file(fname, label, tooltip, literal, modprop, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    else:
        ro_target = _scalar_field_text(f, fname, label, tooltip, literal, field_decls=field_decls, field_creates=field_creates, field_binds=field_binds)
    # read-only controls are disabled after creation (value still binds and saves)
    if getattr(f, 'read_only', False) and ro_target:
        field_binds.append(_jstmt(CallStmt(Call(None, "setEnabledRecursive", [Ref(ro_target), Lit(False)]))))
        needs_enable_helper = True
    if group_prefix:
        field_creates[create_start:create_start] = group_prefix
    if create_parent != 'parent':
        for _i in range(create_start + len(group_prefix), len(field_creates)):
            field_creates[_i] = re.sub(r'\bparent\b', create_parent, field_creates[_i])
    return needs_enable_helper
