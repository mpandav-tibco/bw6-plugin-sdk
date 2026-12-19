"""Design-bundle generation for shared resources."""
from __future__ import annotations

import shutil
from pathlib import Path

from ..descriptor import Descriptor, Field, SharedResource
from ..icons import write_icon_variants
from ..java_emitter import (
    Access,
    Call,
    CallStmt,
    Catch,
    Comment,
    Decl,
    JavaFile,
    Lit,
    Method,
    New,
    Param,
    Raw,
    Ref,
    Return,
    Stmt,
    Try,
)
from ..java_emitter import Class as JavaClass
from ..java_emitter import Field as JavaField
from ..render_model import RenderModel
from .common import (
    DEFAULT_LITERAL,
    _cap,
    _flatten_fields,
    _jesc,
    _manifest,
    _ns,
    _pkg,
    _write,
    qualified_version,
)
from .custom_sections import write_custom_sections
from .sections import _write_scalar_section, _write_table_section
from .test_connection import write_test_connection


def _write_wizard(
    r: SharedResource,
    *,
    pkg: str,
    name: str,
    lower: str,
    ns: str,
    file_ext: str,
    wizard_pkg: str,
    wizard_dir: Path,
) -> None:
    """Write the `<Name>Wizard.java` design wizard."""
    setters = _wizard_setters(r)
    _write(wizard_dir / f"{name}Wizard.java", _wizard_java_file(
        r, pkg=pkg, name=name, lower=lower, ns=ns, file_ext=file_ext,
        wizard_pkg=wizard_pkg, setters=setters).render())


def _wizard_connection_call(setter: str, argument: Lit | Ref | New) -> CallStmt:
    return CallStmt(Call(Ref("connection"), setter, [argument]))


def _wizard_string_setter(fname: str, setter: str, dval: str) -> Stmt:
    val = dval or ("http://localhost:8080" if fname.lower() in ("baseurl", "url", "host", "endpoint") else "")
    return _wizard_connection_call(setter, Lit(val))


def _wizard_int_setter(fname: str, f: Field, setter: str, dval: str) -> Stmt:
    default = dval if dval else DEFAULT_LITERAL.get(f.type, "0")
    if fname.lower() == "timeout" and not dval:
        default = "30000"
    return _wizard_connection_call(setter, Ref(default))


def _wizard_bool_setter(setter: str, dval: str) -> Stmt:
    dv = "true" if str(dval).lower() == "true" else "false"
    return _wizard_connection_call(setter, Ref(dv))


def _wizard_float_setter(setter: str, dval: str) -> Stmt:
    return _wizard_connection_call(setter, Ref(dval or "0.0"))


def _wizard_decimal_setter(setter: str, dval: str) -> Stmt:
    return _wizard_connection_call(setter, New("java.math.BigDecimal", [Lit(dval or "0")]))


def _wizard_setter(fname: str, f: Field) -> Stmt | None:
    """Build the scalar-default setter call for one flattened field, if any."""
    setter = "set" + _cap(fname)
    dval = (f.default if getattr(f, "default", "") else "")
    if f.type in ("string", "password"):
        return _wizard_string_setter(fname, setter, dval)
    if f.type in ("int", "integer", "short", "long"):
        return _wizard_int_setter(fname, f, setter, dval)
    if f.type in ("boolean", "bool"):
        return _wizard_bool_setter(setter, dval)
    if f.type in ("float", "double"):
        return _wizard_float_setter(setter, dval)
    if f.type == "decimal":
        return _wizard_decimal_setter(setter, dval)
    return None


def _wizard_setters(r: SharedResource) -> list[Stmt]:
    setters: list[Stmt] = []
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}
    for fname, f in _flatten_fields(r.fields):
        if fname in array_object_names:
            continue  # containment lists have no scalar setter
        setter = _wizard_setter(fname, f)
        if setter is not None:
            setters.append(setter)
    if not setters:
        setters.append(Comment("no scalar defaults"))
    return setters


def _wizard_java_file(
    r: SharedResource,
    *,
    pkg: str,
    name: str,
    lower: str,
    ns: str,
    file_ext: str,
    wizard_pkg: str,
    setters: list[Stmt],
) -> JavaFile:
    return JavaFile(
        package=wizard_pkg,
        imports=("javax.xml.namespace.QName",
                 "org.eclipse.emf.ecore.EObject",
                 f"{pkg}.{lower}.{name}",
                 f"{pkg}.{lower}.{_cap(lower)}Factory",
                 "com.tibco.bw.sharedresource.common.design.wizard.SharedResourceWizard"),
        types=(JavaClass(
            f"{name}Wizard", modifiers=("public",), extends="SharedResourceWizard",
            members=(
                JavaField("String", "TYPE_NAMESPACE", init=Lit(ns),
                          modifiers=("public", "static", "final")),
                JavaField("String", "FILE_EXTENSION", init=Lit(file_ext),
                          modifiers=("public", "static", "final")),
                Method("String", "getDefaultFilename", body=(Return(Lit(name)),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFileExtension", body=(Return(Ref("FILE_EXTENSION")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("EObject", "createConfigurationModelInstance",
                       body=(Decl(name, "connection",
                                  Call(Access(Ref(f"{_cap(lower)}Factory"), "eINSTANCE"),
                                       f"create{name}", [])),
                             *setters,
                             Return(Ref("connection"))),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFirstPageTitle", body=(Return(Lit(r.display_name)),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getFirstPageDescription",
                       body=(Return(Lit(f"Configure the {r.display_name} shared resource.")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getImagePath",
                       body=(Return(Lit(f"icons/obj16/{lower}.png")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getHostPluginID", body=(Return(Lit(f"{pkg}.design")),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("QName", "getType",
                       body=(Return(New("QName", [Ref("TYPE_NAMESPACE"), Lit(name)])),),
                       modifiers=("protected",), annotations=("Override",)),
                Method("String", "getSRWizardTitle",
                       body=(Return(Lit(f"Create {r.display_name}")),),
                       modifiers=("protected",), annotations=("Override",)),
            ),
        ),),
    )


def _write_page(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    section_pkg: str,
    section_dir: Path,
    scalar_section_classes: list[str],
    table_section_classes: list[str],
    custom_section_classes: list[str] | None = None,
    test_connection_section_classes: list[str] | None = None,
) -> None:
    """Write the `<Name>Page.java` design form page."""
    # page
    section_adds = tuple(
        CallStmt(Call(None, "addSectionControl", [Ref("body"), New(sc)]))
        for sc in (*scalar_section_classes, *table_section_classes,
                   *(custom_section_classes or []),
                   *(test_connection_section_classes or []))
    )
    _write(section_dir / f"{name}Page.java", JavaFile(
        package=section_pkg,
        imports=("org.eclipse.swt.widgets.Composite",
                 "org.eclipse.ui.forms.editor.FormEditor",
                 "com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceFormPage"),
        types=(JavaClass(
            f"{name}Page", modifiers=("public",), extends="AbstractBWSharedResourceFormPage",
            members=(
                Method(None, f"{name}Page", params=(Param("FormEditor", "editor"),),
                       body=(CallStmt(Call(None, "super", [
                           Ref("editor"), Lit(f"{lower}.main"), Lit(r.display_name)])),),
                       modifiers=("public",)),
                Method("void", "addSections", params=(Param("Composite", "body"),),
                       body=section_adds, modifiers=("protected",), annotations=("Override",)),
                Method("String", "getSharedResourcePageHeader",
                       body=(Return(Lit(r.display_name)),),
                       modifiers=("public",), annotations=("Override",)),
            ),
        ),),
    ).render())


def _write_editor(
    *,
    editor_pkg: str,
    editor_dir: Path,
    section_pkg: str,
    name: str,
) -> str:
    """Write the `<Name>Editor.java` design editor and return its class name."""
    # editor
    editor_class = f"{editor_pkg}.{name}Editor"
    _write(editor_dir / f"{name}Editor.java", JavaFile(
        package=editor_pkg,
        imports=("org.eclipse.ui.PartInitException",
                 "com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor",
                 f"{section_pkg}.{name}Page"),
        types=(JavaClass(
            f"{name}Editor", modifiers=("public",), extends="AbstractSREditor",
            members=(
                Method("void", "addPages", modifiers=("protected",), annotations=("Override",),
                       body=(Try(
                           body=(CallStmt(Call(None, "addPage", [New(f"{name}Page", [Ref("this")])])),),
                           catches=(Catch("PartInitException e", (Raw("throw new RuntimeException(e);"),)),),
                       ),)),
            ),
        ),),
    ).render())
    return editor_class


def _plugin_xml(
    r: SharedResource,
    *,
    file_ext: str,
    name: str,
    ns: str,
    wizard_class: str,
    lower: str,
    wizard_pkg: str,
    editor_class: str,
    editor_pkg: str,
) -> str:
    """Return the design `plugin.xml` contents."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.0"?>
<plugin>
   <extension point="com.tibco.amf.design.sr.core.sharedResourceExtension">
      <srExtension fileExtension="{file_ext}" name="{name}"
            typeQName="{{{ns}}}{name}">
      </srExtension>
   </extension>
   <extension point="com.tibco.amf.design.sr.core.sharedResourceCreator">
      <sharedResourceCreator sharedResourceType="{file_ext}"
            wizard="{wizard_class}">
      </sharedResourceCreator>
   </extension>
   <extension point="com.tibco.bw.design.propertyType">
      <propertyTypeToITBinding implementationTypeID="implementation.bw"
            supportedPropertyType="{{{ns}}}{name}">
      </propertyTypeToITBinding>
      <propertyType QName="{{{ns}}}{name}"
            cellEditor="com.tibco.bw.sharedresource.common.design.internal.picker.SharedResourceCellEditor:{file_ext}"
            editControl="com.tibco.amf.design.sr.ui.internal.picker.SharedResourcePropertyValueViewer:{file_ext}"
            icon="icons/obj16/{lower}.png"
            typeDescription="{_jesc(r.display_name)} Shared Resource"
            typeLabel="{_jesc(r.display_name)}">
      </propertyType>
   </extension>
   <extension point="com.tibco.bw.sharedresource.common.design.BWSharedResource">
      <resourcetype resourceQName="{{{ns}}}{name}">
         <requirement requirementName="bw.{lower}"
               requirementNamespace="com.tibco.bw.sharedresource.model">
         </requirement>
      </resourcetype>
   </extension>
   <extension point="com.tibco.xpd.resources.workingCopyIndexer">
      <indexer filePattern="{file_ext}" indexID="sr.index.{file_ext}"
            indexerClass="com.tibco.amf.design.sr.core.internal.wc.GenericSharedResourceIndexProvider">
      </indexer>
   </extension>
   <extension point="org.eclipse.ui.newWizards">
      <wizard category="com.tibco.new"
            class="{wizard_class}"
            descriptionImage="icons/obj48/{lower}.png"
            icon="icons/obj16/{lower}.png"
            id="{wizard_pkg}"
            name="{_jesc(r.display_name)}">
      </wizard>
   </extension>
   <extension point="org.eclipse.ui.editors">
      <editor
            class="{editor_class}"
            contributorClass="com.tibco.bw.sharedresource.common.design.forms.SREditorContributor"
            default="true"
            extensions="{file_ext}"
            icon="icons/obj16/{lower}.png"
            id="{editor_pkg}.{name}Editor"
            name="{_jesc(r.display_name)}">
      </editor>
   </extension>
   <extension point="org.eclipse.ui.navigator.navigatorContent">
      <commonWizard associatedExtensionId="com.tibco.xpd.projectExplorer.compositeContent"
            menuGroupId="shared-resources" type="new"
            wizardId="{wizard_pkg}">
         <enablement>
            <or>
               <and>
                  <instanceof value="com.tibco.xpd.resources.projectconfig.SpecialFolder"></instanceof>
                  <test property="com.tibco.xpd.resources.specialfolder.isOfKind"
                        value="com.tibco.amx.zion.resource"></test>
               </and>
               <and>
                  <instanceof value="org.eclipse.core.resources.IResource"></instanceof>
                  <test property="com.tibco.xpd.resources.specialfolder.isRootSpecialFolder"
                        value="com.tibco.amx.zion.resource"></test>
               </and>
            </or>
         </enablement>
      </commonWizard>
   </extension>
</plugin>
'''


def _write_design_templates(
    r: SharedResource,
    *,
    proj: Path,
    pkg: str,
    name: str,
) -> None:
    """Write `build.properties` and the design-time section templates."""
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               icons/\\nsource.. = src/\\n")

    if r.custom_sections:
        # The compiling, registered user-owned stubs under logic/design/
        # replace the non-compiled starter templates for this resource.
        return

    # Optional starter template (non-compiled) for custom SR UI section/table editor.
    array_fields = [f for f in r.fields if f.type == "array" and f.fields]
    table_hint = ""
    if array_fields:
        af = array_fields[0]
        cols = ", ".join(cf.name for cf in af.fields)
        table_hint = f"""
// Array-of-objects field detected: {af.name}
// Suggested columns: {cols}
// Use a TableViewer with add/remove buttons and bind to EMF containment list.
"""
    _write(proj / "templates" / "SRSectionTemplate.java.txt", f"""// Optional starter template for a custom SR property section (BW design-time).
// Copy/rename into src and register via plugin.xml when you need custom UI.
// Non-registered by default (safe). Register in plugin.xml when ready.
package {pkg}.design.section;
{table_hint}
public class {name}Section {{
    // TODO: extend the appropriate BW SR section base class for your BW version
    // and bind fields from the SR EMF model.
    // For scalar fields: use BWFieldFactory/Text/PropertyField bindings.
    // For array-of-objects: TableViewer + EMF containment list ({', '.join(f.name for f in array_fields) if array_fields else 'none'}).
}}
""")
    _write(proj / "templates" / "plugin-xml-section-snippet.xml.txt", f"""<!-- Optional: register custom SR section (adjust extension point/class for BW version) -->
<!--
<extension point="org.eclipse.ui.views.properties.tabbed.propertySections">
  <propertySections contributorId="com.tibco.bw.core.design.process.editor">
    <propertySection
        class="{pkg}.design.section.{name}Section"
        id="{pkg}.design.section.{name}Section"
        tab="tibco.bw.activity.property.tab.general">
    </propertySection>
  </propertySections>
</extension>
-->
""")


def _write_design_icons(
    *,
    proj: Path,
    lower: str,
    icon: Path | None = None,
    label: str = "shared resource icon",
) -> None:
    """Copy the example icons, or write minimal placeholders.

    A descriptor ``icon`` replaces both slots (16/48) the design
    ``plugin.xml`` references.
    """
    if icon is not None:
        targets = [(16, proj / "icons" / "obj16" / f"{lower}.png"),
                   (48, proj / "icons" / "obj48" / f"{lower}.png")]
        write_icon_variants(Path(icon), targets, label=label)
        return
    # No descriptor icon: reuse the canonical shared-resource icons shipped in
    # the package; fall back to a minimal transparent PNG if they are missing.
    for size in ("16", "48"):
        dest = proj / "icons" / f"obj{size}" / f"{lower}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Prefer the canonical icons shipped inside the PaletteKit package so a
        # palette can be built without a source checkout of the examples tree.
        src_icon = Path(__file__).resolve().parent / "icons" / f"obj{size}" / "apiconnection.png"
        if src_icon.exists():
            shutil.copyfile(src_icon, dest)
        else:
            # minimal 1x1 transparent png
            import struct
            import zlib
            def _png(w,h):
                raw = b"".join(b"\x00" + b"\xff\x00\x00\xff"*w for _ in range(h))
                def chunk(t,d):
                    c=struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
                    return c
                return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
            dest.write_bytes(_png(int(size), int(size)))


def _generated_fields(r: SharedResource) -> tuple[list[Field], list[Field]]:
    """Return (array-of-object table fields, scalar fields) outside custom sections."""
    custom_names = {s.name for s in r.custom_sections}
    array_fields = [f for f in r.fields
                    if f.type == "array" and f.fields and f.section not in custom_names]
    scalar_fields = [f for f in r.fields
                     if not (f.type == "array" and f.fields)
                     and f.section not in custom_names]
    return array_fields, scalar_fields


def _group_scalar_fields(scalar_fields: list[Field]) -> list[tuple[str, list[Field]]]:
    """Group scalar fields by section name, highest priority first."""
    groups: list[tuple[str, list[Field]]] = []
    seen_groups: dict[str, list[Field]] = {}
    for f in scalar_fields:
        sec = str(getattr(f, 'section', 'General') or 'General')
        if sec not in seen_groups:
            seen_groups[sec] = []
            groups.append((sec, seen_groups[sec]))
        seen_groups[sec].append(f)
    # priority: higher first, declaration order breaks ties (stable sort)
    for _sec_name, group_fields in groups:
        group_fields.sort(key=lambda f: -int(getattr(f, 'priority', 0) or 0))
    return groups


def _write_scalar_sections(
    groups: list[tuple[str, list[Field]]],
    *,
    name: str,
    lower: str,
    pkg: str,
    section_pkg: str,
    section_dir: Path,
) -> list[str]:
    """Write one section per scalar field group; return the class names."""
    scalar_section_classes = []
    for sec_name, fields_in_group in groups:
        class_name = _write_scalar_section(
            sec_name,
            fields_in_group,
            name=name,
            lower=lower,
            pkg=pkg,
            section_pkg=section_pkg,
            section_dir=section_dir,
        )
        if class_name is not None:
            scalar_section_classes.append(class_name)
    return scalar_section_classes


def _write_table_sections(
    array_fields: list[Field],
    *,
    name: str,
    lower: str,
    pkg: str,
    section_pkg: str,
    section_dir: Path,
) -> list[str]:
    """Write one table section per array-of-objects field; return the class names."""
    table_section_classes = []
    for af in array_fields:
        table_section_classes.append(_write_table_section(
            af,
            name=name,
            lower=lower,
            pkg=pkg,
            section_pkg=section_pkg,
            section_dir=section_dir,
        ))
    return table_section_classes


def _write_design_manifest(
    proj: Path,
    d: Descriptor,
    r: SharedResource,
    *,
    pkg: str,
    lower: str,
) -> None:
    """Write the design bundle MANIFEST.MF."""
    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Design",
        f"Bundle-SymbolicName: {pkg}.design;singleton:=true",
        f"Bundle-Version: {qualified_version(d.palette.version)}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        "Bundle-ActivationPolicy: lazy",
        "Require-Bundle: com.tibco.bw.design;bundle-version=\"[6.3.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.common.design;bundle-version=\"[6.3.0,7.0.0)\",",
        " com.tibco.amf.design.sr.core;bundle-version=\"[1.5.0,2.0.0)\",",
        " com.tibco.xpd.ui.properties,",
        " org.eclipse.ui,",
        " org.eclipse.ui.forms,",
        " org.eclipse.ui.editors,",
        " org.eclipse.ui.navigator,",
        " org.eclipse.emf.edit,",
        " org.eclipse.jface,",
        " org.eclipse.jface.databinding,",
        " org.eclipse.core.databinding,",
        " org.eclipse.core.databinding.property,",
        " org.eclipse.core.resources,",
        " org.eclipse.emf.ecore,",
        " org.eclipse.emf.transaction",
        f"Import-Package: {pkg}.{lower};version=\"[{d.palette.version},2.0.0)\",",
        " com.tibco.amf.model.sharedresource.jndi;version=\"[1.0.0,3.0.0)\",",
        " org.eclipse.emf.common.command;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.xsd;version=\"[2.0.0,3.0.0)\"",
    ])


def _design_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    ns = _ns(d, r)
    proj = ws / f"{pkg}.design"
    file_ext = f"{lower}Resource"
    wizard_class = f"{pkg}.design.wizard.{name}Wizard"
    wizard_pkg = f"{pkg}.design.wizard"
    wizard_dir = proj / "src" / wizard_pkg.replace(".", "/")
    section_pkg = f"{pkg}.design.sections"
    section_dir = proj / "src" / section_pkg.replace(".", "/")
    editor_pkg = f"{pkg}.design.editor"
    editor_dir = proj / "src" / editor_pkg.replace(".", "/")

    _write_wizard(
        r=r,
        pkg=pkg,
        name=name,
        lower=lower,
        ns=ns,
        file_ext=file_ext,
        wizard_pkg=wizard_pkg,
        wizard_dir=wizard_dir,
    )

    # --- sections / editor generation (auto-registered) ---
    array_fields, scalar_fields = _generated_fields(r)
    groups = _group_scalar_fields(scalar_fields)
    scalar_section_classes = _write_scalar_sections(
        groups, name=name, lower=lower, pkg=pkg,
        section_pkg=section_pkg, section_dir=section_dir)
    table_section_classes = _write_table_sections(
        array_fields, name=name, lower=lower, pkg=pkg,
        section_pkg=section_pkg, section_dir=section_dir)
    custom_section_classes = write_custom_sections(rm, r, section_dir=section_dir)
    # The test-connection section goes last, under the resource's fields.
    test_connection_class = write_test_connection(rm, r, section_dir=section_dir)

    _write_page(
        r=r,
        name=name,
        lower=lower,
        section_pkg=section_pkg,
        section_dir=section_dir,
        scalar_section_classes=scalar_section_classes,
        table_section_classes=table_section_classes,
        custom_section_classes=custom_section_classes,
        test_connection_section_classes=(
            [test_connection_class] if test_connection_class else []),
    )

    editor_class = _write_editor(
        editor_pkg=editor_pkg,
        editor_dir=editor_dir,
        section_pkg=section_pkg,
        name=name,
    )

    _write(proj / "plugin.xml", _plugin_xml(
        r=r,
        file_ext=file_ext,
        name=name,
        ns=ns,
        wizard_class=wizard_class,
        lower=lower,
        wizard_pkg=wizard_pkg,
        editor_class=editor_class,
        editor_pkg=editor_pkg,
    ))
    _write_design_manifest(proj, d, r, pkg=pkg, lower=lower)
    _write_design_templates(
        r=r,
        proj=proj,
        pkg=pkg,
        name=name,
    )
    _write_design_icons(
        proj=proj,
        lower=lower,
        icon=getattr(r, "icon", None),
        label=f"shared resource {r.name}.icon",
    )
