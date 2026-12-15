"""EMF model (ecore/genmodel) generation for activity projects."""

from __future__ import annotations

from pathlib import Path

from .descriptor import Descriptor
from .render_model import RenderModel, as_render_model


def _xml_escape(value: str) -> str:
    return (str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def _ecore_type(prop_type: str) -> str:
    return "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"


# Descriptor scalar type -> EMF EDataType (for table row attributes).
_COLUMN_ECORE_TYPES = {
    "string": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "password": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString",
    "int": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "integer": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt",
    "long": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//ELong",
    "short": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EShort",
    "boolean": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "bool": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBoolean",
    "float": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EFloat",
    "double": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EDouble",
    "decimal": "ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EBigDecimal",
}


def _is_table(prop) -> bool:
    return (getattr(prop, "control", None) or "").lower() == "table"


def _is_button(prop) -> bool:
    # A button is a design-time action, not a model attribute: no feature.
    return (getattr(prop, "control", None) or "").strip().lower() == "button"


def _column_value(column, key: str, default: str = "") -> str:
    value = column.get(key, default) if isinstance(column, dict) else getattr(column, key, default)
    return str(value or default)


def _entry_class_name(activity_name: str, prop) -> str:
    camel = prop.name[:1].upper() + prop.name[1:]
    return f"{activity_name}{camel}Entry"


def _table_feature_line(activity_name: str, prop) -> str:
    camel = prop.name[:1].upper() + prop.name[1:]
    entry = _entry_class_name(activity_name, prop)
    return (f'    <eStructuralFeatures xsi:type="ecore:EReference" name="{camel}"'
            f' upperBound="-1" eType="#//{entry}" containment="true"/>')


def _attribute_feature_lines(prop, section: str) -> list[str]:
    camel = prop.name[:1].upper() + prop.name[1:]
    default_attr = (
        f' defaultValueLiteral="{_xml_escape(prop.default)}"' if prop.default != "" else ""
    )
    return [
        f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{camel}"'
        f' eType="{_ecore_type(prop.type)}"{default_attr}>',
        '      <eAnnotations source="dkcontrolconfig">',
        f'        <details key="sectionName" value="{section}"/>',
        '        <details key="isRequired" value="false"/>',
        f'        <details key="label" value="{_xml_escape(prop.label)}"/>',
        f'        <details key="isModelProperty" value="{"true" if prop.module_property else "false"}"/>',
        '        <details key="control" value="TextBox"/>',
        f'        <details key="value" value="{_xml_escape(prop.default)}"/>',
        f'        <details key="tooltip" value="{_xml_escape(prop.tooltip)}"/>',
        '      </eAnnotations>',
        '    </eStructuralFeatures>',
    ]


def _entry_ecore_lines(activity_name: str, prop) -> list[str]:
    entry = _entry_class_name(activity_name, prop)
    lines = [f'  <eClassifiers xsi:type="ecore:EClass" name="{entry}">']
    for column in getattr(prop, "columns", None) or []:
        ctype = _column_value(column, "type", "string").lower()
        etype = _COLUMN_ECORE_TYPES.get(ctype, _COLUMN_ECORE_TYPES["string"])
        lines.append(
            f'    <eStructuralFeatures xsi:type="ecore:EAttribute"'
            f' name="{_xml_escape(_column_value(column, "name"))}" eType="{etype}"/>')
    lines.append('  </eClassifiers>')
    return lines


def _ecore_lines(activity_name: str, props: list, activity_type: str,
                 palette_lower: str, namespace: str) -> list[str]:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
        f'    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{palette_lower}" nsURI="{namespace}" nsPrefix="{palette_lower}">',
        f'  <eClassifiers xsi:type="ecore:EClass" name="{activity_name}">',
        '    <eAnnotations source="dkactivityconfig">',
        f'      <details key="activitytype" value="{activity_type}"/>',
        '      <details key="schemaType" value="XSD Editor"/>',
        f'      <details key="schemaFile" value="{activity_name}Schema.xsd"/>',
        f'      <details key="inputelementname" value="{activity_name}Input"/>',
        f'      <details key="outputelementname" value="{activity_name}Output"/>',
        f'      <details key="faultelementname" value="{activity_name}Fault"/>',
        '      <details key="helpdocuuid" value="49c77885-49cb-400b-8456-55dfbad697b7"/>',
        '    </eAnnotations>',
    ]
    for prop in props:
        if _is_button(prop):
            continue
        if _is_table(prop):
            lines.append(_table_feature_line(activity_name, prop))
        else:
            section = _section_name(prop)
            lines += _attribute_feature_lines(prop, section)

    # keep AdvancedConfig and QName fields for compatibility
    if not any(prop.name == "advancedConfig" for prop in props):
        lines += [
            '    <eStructuralFeatures xsi:type="ecore:EAttribute" name="AdvancedConfig" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>',
        ]
    lines += [
        '    <eStructuralFeatures xsi:type="ecore:EAttribute" name="OutputElementQName"',
        '        eType="ecore:EDataType platform:/plugin/org.eclipse.emf.ecore/model/XMLType.ecore#//QName"/>',
        '    <eStructuralFeatures xsi:type="ecore:EAttribute" name="InputElementQName"',
        '        eType="ecore:EDataType platform:/plugin/org.eclipse.emf.ecore/model/XMLType.ecore#//QName"/>',
        '  </eClassifiers>',
    ]
    for prop in props:
        if _is_table(prop):
            lines += _entry_ecore_lines(activity_name, prop)
    lines += [
        '</ecore:EPackage>',
        '',
    ]
    return lines


def _genmodel_feature_lines(palette_lower: str, activity_name: str, props: list) -> list[str]:
    gen = []
    for prop in props:
        if _is_button(prop):
            continue
        camel = prop.name[:1].upper() + prop.name[1:]
        if _is_table(prop):
            gen.append(
                f'      <genFeatures property="None" children="true" createChild="true"'
                f' ecoreFeature="ecore:EReference {palette_lower}.activity.ecore#//{activity_name}/{camel}"/>')
        else:
            gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {palette_lower}.activity.ecore#//{activity_name}/{camel}"/>')
    return gen


def _genmodel_entry_lines(palette_lower: str, activity_name: str, props: list) -> list[str]:
    lines = []
    for prop in props:
        if not _is_table(prop):
            continue
        entry = _entry_class_name(activity_name, prop)
        lines.append(f'    <genClasses ecoreClass="{palette_lower}.activity.ecore#//{entry}">')
        for column in getattr(prop, "columns", None) or []:
            lines.append(
                f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute'
                f' {palette_lower}.activity.ecore#//{entry}/{_column_value(column, "name")}"/>')
        lines.append('    </genClasses>')
    return lines


def _section_name(prop) -> str:
    if prop.tab == "advanced":
        return "Advanced"
    if prop.tab == "general":
        return "General"
    return prop.tab


def write_model_files(rm: RenderModel | Descriptor, out_dir: Path) -> None:
    rm = as_render_model(rm)
    a = rm.activity
    p = rm.palette
    model_dir = out_dir / f"{p.package}.palette.{p.name.lower()}.model" / "model"
    model_dir.mkdir(parents=True, exist_ok=True)
    ns = p.namespace

    # collect properties (general then advanced), de-dupe preserving order
    props = []
    seen = set()
    for prop in a.properties:
        if prop.name in seen:
            continue
        seen.add(prop.name)
        props.append(prop)

    # ecore
    activity_type = {"sync": "Synchronous", "async": "Asynchronous", "starter": "Process Starter", "signalin": "Signal-In"}.get(a.kind, "Synchronous")
    lines = _ecore_lines(a.name, props, activity_type, p.name.lower(), ns)
    (model_dir / f"{p.name.lower()}.activity.ecore").write_text("\n".join(lines))

    # genmodel
    gen = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<genmodel:GenModel xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore"',
        f'    xmlns:genmodel="http://www.eclipse.org/emf/2002/GenModel" modelDirectory="/{p.package}.palette.{p.name.lower()}.model/src" modelPluginID="{p.package}.palette.{p.name.lower()}.model" modelName="{p.name}"',
        '    importerID="org.eclipse.emf.importer.ecore" bundleManifest="false" complianceLevel="6.0" copyrightFields="false" runtimeVersion="2.4" usedGenPackages="platform:/plugin/org.eclipse.emf.ecore/model/XMLType.genmodel#//type">',
        f'  <genPackages prefix="{p.name}" basePackage="{p.package}.palette.{p.name.lower()}.model" disposableProviderFactory="true" ecorePackage="{p.name.lower()}.activity.ecore#/">',
        f'    <genClasses ecoreClass="{p.name.lower()}.activity.ecore#//{a.name}">',
    ]
    gen += _genmodel_feature_lines(p.name.lower(), a.name, props)
    if not any(prop.name == "advancedConfig" for prop in props):
        gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/AdvancedConfig"/>')
    gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/OutputElementQName"/>')
    gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/InputElementQName"/>')
    gen.append('    </genClasses>')
    gen += _genmodel_entry_lines(p.name.lower(), a.name, props)
    gen += [
        '  </genPackages>',
        '</genmodel:GenModel>',
        '',
    ]
    (model_dir / f"{p.name.lower()}.activity.genmodel").write_text("\n".join(gen))
