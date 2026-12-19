"""Form-page assembly for shared-resource sections."""
from __future__ import annotations

import re
from pathlib import Path

from ...descriptor import Field
from ...java_emitter import (
    Assign,
    JavaFile,
    Lit,
    Method,
    Param,
    Raw,
    Ref,
    Return,
    TypeDecl,
    render_statements,
)
from ...java_emitter import Class as JavaClass
from ...java_emitter import Field as JavaField
from ..common import _cap, _write
from ._fields import _scalar_field
from ._rules import (
    _scalar_enable_helper,
    _scalar_rules,
    _scalar_value_maps,
    _scalar_visibility,
)


def _write_scalar_section(
    sec_name: str,
    fields_in_group: list[Field],
    *,
    name: str,
    lower: str,
    pkg: str,
    section_pkg: str,
    section_dir: Path,
) -> str | None:
    """Write one scalar section and return its class name (None if empty)."""
    fields_in_group = [f for f in fields_in_group if not getattr(f, 'hidden', False)]
    if not fields_in_group:
        return None
    sec_id = _cap(re.sub(r'[^A-Za-z0-9]+', '', sec_name)) or 'General'
    class_name = f"{name}MainSection" if sec_id.lower() == 'general' else f"{name}{sec_id}Section"

    field_decls: list[str] = []
    field_creates: list[str] = []
    field_binds: list[str] = []
    extra_methods: list[Method] = []
    declared_groups: set[str] = set()
    needs_enable_helper = False
    for f in fields_in_group:
        needs_enable_helper = _scalar_field(
            f,
            name=name,
            lower=lower,
            needs_enable_helper=needs_enable_helper,
            field_decls=field_decls,
            field_creates=field_creates,
            field_binds=field_binds,
            extra_methods=extra_methods,
            declared_groups=declared_groups,
        )

    vis_updates, controller_widgets, needs_row_label = _scalar_rules(fields_in_group)

    vis_methods, vis_hook, vis_listeners = _scalar_visibility(vis_updates, controller_widgets, needs_row_label)

    needs_enable_helper = _scalar_enable_helper(fields_in_group, needs_enable_helper, extra_methods)

    _scalar_value_maps(fields_in_group, name=name, lower=lower, field_binds=field_binds)

    decls_s = "\n".join(field_decls) if field_decls else "    // no scalar fields"
    creates_s = "\n".join(field_creates) if field_creates else "        // no scalar fields"
    binds_s = "\n".join(field_binds) if field_binds else "        // no bindings"
    if vis_hook is not None:
        binds_s += "\n" + render_statements((vis_hook,), level=2)
    for listener in vis_listeners:
        binds_s += "\n" + render_statements((listener,), level=2)
    section_label = sec_name if sec_name else "General"

    members: list[JavaField | Method | TypeDecl | Raw] = [
        Raw(decls_s, indent=False),
        JavaField("org.eclipse.swt.widgets.Composite", "parentComposite", modifiers=("private",)),
        Method("String", "getSectionHeaderLabel", body=(Return(Lit(section_label)),),
               modifiers=("public",), annotations=("Override",)),
        Method("void", "createChildControl",
               params=(Param("FormToolkit", "toolkit"), Param("Composite", "parent")),
               body=(Assign(Ref("parentComposite"), Ref("parent")),
                     Raw(creates_s, indent=False)),
               modifiers=("protected",), annotations=("Override",)),
        Method("void", "initBindings", body=(Raw(binds_s, indent=False),),
               modifiers=("protected",), annotations=("Override",)),
        *vis_methods,
        *extra_methods,
    ]
    _write(section_dir / f"{class_name}.java", JavaFile(
        package=section_pkg,
        imports=("com.tibco.bw.design.field.BWFieldFactory",
                 "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection",
                 "org.eclipse.ui.forms.widgets.FormToolkit",
                 "org.eclipse.swt.widgets.Composite",
                 f"{pkg}.{lower}.{_cap(lower)}Package"),
        types=(JavaClass(class_name, modifiers=("public",),
                         extends="AbstractBWSharedResourceSection",
                         members=tuple(members)),),
    ).render())

    return class_name
