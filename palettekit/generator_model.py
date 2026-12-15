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
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"',
        f'    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{p.name.lower()}" nsURI="{ns}" nsPrefix="{p.name.lower()}">',
        f'  <eClassifiers xsi:type="ecore:EClass" name="{a.name}">',
        '    <eAnnotations source="dkactivityconfig">',
        f'      <details key="activitytype" value="{activity_type}"/>',
        '      <details key="schemaType" value="XSD Editor"/>',
        f'      <details key="schemaFile" value="{a.name}Schema.xsd"/>',
        f'      <details key="inputelementname" value="{a.name}Input"/>',
        f'      <details key="outputelementname" value="{a.name}Output"/>',
        f'      <details key="faultelementname" value="{a.name}Fault"/>',
        '      <details key="helpdocuuid" value="49c77885-49cb-400b-8456-55dfbad697b7"/>',
        '    </eAnnotations>',
    ]
    for prop in props:
        section = "Advanced" if prop.tab == "advanced" else "General"
        caml = prop.name[:1].upper() + prop.name[1:]
        default_attr = (
            f' defaultValueLiteral="{_xml_escape(prop.default)}"' if prop.default != "" else ""
        )
        lines += [
            f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{caml}"'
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
        '</ecore:EPackage>',
        '',
    ]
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
    for prop in props:
        caml = prop.name[:1].upper() + prop.name[1:]
        gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/{caml}"/>')
    if not any(prop.name == "advancedConfig" for prop in props):
        gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/AdvancedConfig"/>')
    gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/OutputElementQName"/>')
    gen.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {p.name.lower()}.activity.ecore#//{a.name}/InputElementQName"/>')
    gen += [
        '    </genClasses>',
        '  </genPackages>',
        '</genmodel:GenModel>',
        '',
    ]
    (model_dir / f"{p.name.lower()}.activity.genmodel").write_text("\n".join(gen))
