"""Hand-written custom form sections for shared resources.

Generated SR sections extend ``AbstractBWSharedResourceSection`` and are
registered by the generated form page (``addSectionControl`` in
``<Resource>Page.addSections``), not by a ``plugin.xml`` extension point.
A custom section follows the same mechanism: PaletteKit creates a
compiling skeleton once under ``logic/design/`` (user-owned, never
overwritten, package/import lines kept in sync on copy), copies it into
the SR design bundle next to the generated sections, and the generated
page instantiates it after the generated sections.
"""

from __future__ import annotations

import re
from pathlib import Path

from .. import output
from ..descriptor import CustomSection, Field, SharedResource
from ..java_emitter import java_string
from ..render_model import RenderModel
from .common import _cap, _flatten_fields, _label, _pkg

_PACKAGE_LINE = re.compile(r"^(\s*)package\s+[\w.]+\s*;", re.MULTILINE)
_PACKAGE_IMPORT = re.compile(
    r"^(\s*)import\s+[\w.]+\.sharedresource\.[\w.]+Package\s*;", re.MULTILINE)


def design_package(rm: RenderModel, resource: SharedResource) -> str:
    return f"{_pkg(rm.palette.package, resource)}.design.sections"


def section_class_name(resource_name: str, section_name: str) -> str:
    return f"{resource_name}{section_name}Section"


def _model_package(resource: SharedResource, pkg: str) -> str:
    lower = resource.name.lower()
    return f"{pkg}.{lower}.{_cap(lower)}Package"


def _feature_literal(resource: SharedResource, field: Field) -> str:
    lower = resource.name.lower()
    return f"{_cap(lower)}Package.eINSTANCE.get{resource.name}_{_cap(field.name)}()"


def _first_scalar_field(resource: SharedResource,
                        section: CustomSection) -> Field | None:
    """First custom-section field with a scalar EMF attribute, if any."""
    for fname, field in _flatten_fields(resource.fields):
        if fname == field.name and field.section == section.name \
                and field.type not in ("object", "array"):
            return field
    return None


def _binding_helper(field: Field) -> str:
    if field.type == "password":
        return "createAttributeBindingPasswordText"
    if field.type in ("boolean", "bool"):
        return "createAttributeBindingCheckButton"
    if field.type in ("int", "integer", "short", "long"):
        return "createAttributeBindingSpinner"
    return "createAttributeBindingText"


def _example_lines(resource: SharedResource, section: CustomSection) -> list[str]:
    """Commented example binding the section's first scalar field, if any."""
    field = _first_scalar_field(resource, section)
    if field is None:
        return [
            "        // No fields are declared on this section yet. Fields",
            f"        // declared with `section: {section.name}` appear in the",
            "        // resource model only; create their controls here and",
            "        // bind them in initBindings().",
        ]
    helper = _binding_helper(field)
    extra = ', ""' if helper == "createAttributeBindingSpinner" else ""
    literal = _feature_literal(resource, field)
    label = java_string(_label(field))
    tooltip = java_string(str(getattr(field, "tooltip", "") or ""))
    return [
        f"        // Example: a control bound to the '{field.name}' model field.",
        "        // Declare these fields in the class:",
        f"        //     private SRAttributeBindingField {field.name}BindingField;",
        f"        //     private Composite {field.name}Row;",
        "        // Create the control here:",
        f"        //     {field.name}Row = BWFieldFactory.getInstance().createComposite(parent, 2);",
        f"        //     {field.name}Row.setLayoutData(new org.eclipse.swt.layout.GridData("
        "org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));",
        f"        //     {field.name}BindingField = BWSRFieldFactory.{helper}(",
        f"        //             {field.name}Row, {label}, {tooltip}{extra});",
        "        // Then bind it in initBindings():",
        f"        //     getBindingManager().bind({field.name}BindingField, getInput(),",
        f"        //             {literal});",
    ]


def render_custom_section_stub(rm: RenderModel, resource: SharedResource,
                               section: CustomSection) -> str:
    """Compiling skeleton for one hand-written custom SR section class."""
    pkg = _pkg(rm.palette.package, resource)
    cls = section_class_name(resource.name, section.name)
    field = _first_scalar_field(resource, section)
    imports = [
        "import org.eclipse.swt.widgets.Composite;",
        "import org.eclipse.ui.forms.widgets.FormToolkit;",
        "",
        "import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection;",
    ]
    if field is not None:
        imports = [
            "import org.eclipse.swt.widgets.Composite;",
            "import org.eclipse.ui.forms.widgets.FormToolkit;",
            "",
            "import com.tibco.bw.design.field.BWFieldFactory;",
            "import com.tibco.bw.design.field.SRAttributeBindingField;",
            "import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection;",
            "import com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory;",
            "",
            f"import {_model_package(resource, pkg)};",
        ]
    lines = [
        f"package {design_package(rm, resource)};",
        "",
        *imports,
        "",
        "/**",
        f" * The hand-written {section.name} section of the {resource.name} shared resource.",
        " *",
        " * <p>PaletteKit creates this file once under {@code logic/design/} and",
        " * never overwrites it; edit it freely. Fields declared with",
        f" * {{@code section: {section.name}}} exist in the resource model only, so",
        " * create their controls in {@code createChildControl} and bind them in",
        " * {@code initBindings()}.</p>",
        " */",
        f"public class {cls} extends AbstractBWSharedResourceSection {{",
        "",
        "    @Override",
        "    public String getSectionHeaderLabel() {",
        f"        return {java_string(section.label)};",
        "    }",
        "",
        "    @Override",
        "    protected void createChildControl(FormToolkit toolkit, Composite parent) {",
        *_example_lines(resource, section),
        "    }",
        "",
        "    @Override",
        "    protected void initBindings() {",
        "        // Bind your controls to the model here.",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def _logic_dir(rm: RenderModel) -> Path | None:
    return Path(rm.source).resolve().parent / "logic" if rm.source else None


def _normalised(text: str, rm: RenderModel, resource: SharedResource) -> str:
    """Keep a user file's package and model-package import compiling."""
    section_pkg = design_package(rm, resource)
    model_pkg = _model_package(resource, _pkg(rm.palette.package, resource))
    if _PACKAGE_LINE.search(text):
        text = _PACKAGE_LINE.sub(
            lambda m: f"{m.group(1)}package {section_pkg};", text, count=1)
    else:
        text = f"package {section_pkg};\n\n{text}"
    return _PACKAGE_IMPORT.sub(
        lambda m: f"{m.group(1)}import {model_pkg};", text)


def custom_section_text(rm: RenderModel, resource: SharedResource,
                        section: CustomSection) -> str:
    """User-owned stub text: the author's file once created, else a skeleton."""
    logic = _logic_dir(rm)
    if logic is None:
        return render_custom_section_stub(rm, resource, section)
    cls = section_class_name(resource.name, section.name)
    path = logic / "design" / f"{cls}.java"
    if path.is_file():
        return _normalised(
            path.read_text(encoding="utf-8", errors="surrogateescape"),
            rm, resource)
    text = render_custom_section_stub(rm, resource, section)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="surrogateescape", newline="\n")
    output.info(f"created {path} - this file is yours; it is never overwritten")
    return text


def write_custom_sections(rm: RenderModel, resource: SharedResource, *,
                          section_dir: Path) -> list[str]:
    """Copy each hand-written custom section into the design bundle.

    Returns the section class names in declaration order so the form page
    can register them exactly like the generated sections.
    """
    classes: list[str] = []
    for section in resource.custom_sections:
        cls = section_class_name(resource.name, section.name)
        text = custom_section_text(rm, resource, section)
        section_dir.mkdir(parents=True, exist_ok=True)
        # Written directly (not via common._write): the user's code must be
        # copied verbatim, without the generated-section binding fixups.
        (section_dir / f"{cls}.java").write_text(
            text, encoding="utf-8", errors="surrogateescape", newline="\n")
        classes.append(cls)
    return classes
