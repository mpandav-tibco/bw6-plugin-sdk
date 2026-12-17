"""Model-bundle generation for shared resources."""
from __future__ import annotations

from pathlib import Path

from ..descriptor import Descriptor, SharedResource
from ..render_model import RenderModel
from .common import (
    DEFAULT_LITERAL,
    ECORE_TYPE,
    _cap,
    _flatten_fields,
    _manifest,
    _ns,
    _pkg,
    _write,
    qualified_version,
)


def _model_ecore_text(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    ns: str,
    array_object_names: set[str],
) -> str:
    """Return the model `.ecore` text."""
    # ecore
    def _esc(s):
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")
    flat = _flatten_fields(r.fields)
    features = []
    for fname, f in flat:
        if fname in array_object_names:
            continue  # emitted as a containment reference below
        default = f.default if hasattr(f, "default") else ""
        if default == "" and f.type not in ("string", "password"):
            default = DEFAULT_LITERAL.get(f.type, "")
        default_attr = f' defaultValueLiteral="{_esc(default)}"' if default != "" else ""
        mod = "true" if getattr(f, "module_property", True) else "false"
        control = "PasswordField" if f.type == "password" else ("ComboViewer" if f.enum else "TextBox")
        label = getattr(f, "label", None) or fname
        tooltip = getattr(f, "tooltip", "") or ""
        features.append(
            f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{fname}" eType="{ECORE_TYPE[f.type]}"{default_attr}>')
        features.append('      <eAnnotations source="dkcontrolconfig">')
        features.append('        <details key="sectionName" value="General"/>')
        features.append(f'        <details key="isRequired" value="{"false" if f.optional else "true"}"/>')
        features.append(f'        <details key="label" value="{_esc(label)}"/>')
        features.append(f'        <details key="isModelProperty" value="{mod}"/>')
        features.append(f'        <details key="control" value="{control}"/>')
        features.append(f'        <details key="value" value="{_esc(default)}"/>')
        if tooltip:
            features.append(f'        <details key="tooltip" value="{_esc(tooltip)}"/>')
        features.append('      </eAnnotations>')
        features.append('    </eStructuralFeatures>')

    # array-of-objects as containment references (BW6/EMF pattern)
    child_classes = []
    for f in r.fields:
        if f.type == "array" and f.fields:
            child_name = name + _cap(f.name) + "Entry"
            ref_name = f.name
            features.append(f'    <eStructuralFeatures xsi:type="ecore:EReference" name="{ref_name}" upperBound="-1" eType="#//{child_name}" containment="true"/>')
            features.append(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{ref_name}Str" eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>')
            child_lines = [f'  <eClassifiers xsi:type="ecore:EClass" name="{child_name}">']
            for cf in f.fields:
                default = getattr(cf,"default","")
                default_attr = f' defaultValueLiteral="{_esc(default)}"' if default != "" else ""
                child_lines.append(f'    <eStructuralFeatures xsi:type="ecore:EAttribute" name="{cf.name}" eType="{ECORE_TYPE[cf.type]}"{default_attr}/>')
            child_lines.append('  </eClassifiers>')
            child_classes.append("\n".join(child_lines))
    child_block = ("\n" + "\n".join(child_classes)) if child_classes else ""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{lower}"
    nsURI="{ns}" nsPrefix="{lower}">
  <eClassifiers xsi:type="ecore:EClass" name="{name}">
{chr(10).join(features)}
  </eClassifiers>{child_block}
</ecore:EPackage>
'''


def _model_genmodel_text(
    r: SharedResource,
    *,
    name: str,
    lower: str,
    pkg: str,
    prefix: str,
    array_object_names: set[str],
) -> str:
    """Return the model `.genmodel` text."""
    # genmodel
    gen_features = []
    for fname, _f in _flatten_fields(r.fields):
        if fname in array_object_names:
            continue  # the containment reference genFeatures below replace it
        gen_features.append(
            f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{name}/{fname}"/>')
    for f in r.fields:
        if f.type == "array" and f.fields:
            ref_name = f.name
            child_name = name + _cap(f.name) + "Entry"
            gen_features.append(f'      <genFeatures property="None" children="true" createChild="true" ecoreFeature="ecore:EReference {lower}.sharedresource.ecore#//{name}/{ref_name}"/>')
            gen_features.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{name}/{ref_name}Str"/>')
    child_gen_classes = []
    for f in r.fields:
        if f.type == "array" and f.fields:
            child_name = name + _cap(f.name) + "Entry"
            cfs = []
            for cf in f.fields:
                cfs.append(f'      <genFeatures createChild="false" ecoreFeature="ecore:EAttribute {lower}.sharedresource.ecore#//{child_name}/{cf.name}"/>')
            child_gen_classes.append(f'    <genClasses ecoreClass="{lower}.sharedresource.ecore#//{child_name}">\n' + "\n".join(cfs) + "\n    </genClasses>")

    child_gen_block = ("\n" + "\n".join(child_gen_classes)) if child_gen_classes else ""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<genmodel:GenModel xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore"
    xmlns:genmodel="http://www.eclipse.org/emf/2002/GenModel" modelDirectory="/{pkg}.model/src"
    modelPluginID="{pkg}.model" importerID="org.eclipse.emf.importer.ecore"
    bundleManifest="false" complianceLevel="17.0" copyrightFields="false" runtimeVersion="2.4">
  <genPackages prefix="{prefix}" basePackage="{pkg}"
      disposableProviderFactory="true" ecorePackage="{lower}.sharedresource.ecore#/">
    <genClasses ecoreClass="{lower}.sharedresource.ecore#//{name}">
{chr(10).join(gen_features)}
    </genClasses>{child_gen_block}
  </genPackages>
</genmodel:GenModel>
'''


def _model_plugin_xml(
    *,
    name: str,
    lower: str,
    pkg: str,
    prefix: str,
    ns: str,
) -> str:
    """Return the model `plugin.xml` text."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.0"?>
<plugin>
   <extension point="org.eclipse.emf.ecore.generated_package">
      <package uri="{ns}"
               class="{pkg}.{lower}.{prefix}Package"
               genModel="model/{lower}.sharedresource.genmodel"/>
   </extension>
   <extension point="org.eclipse.emf.ecore.extension_parser">
      <parser class="com.tibco.amf.model.sharedresource.jndi.util.JndiResourceFactoryImpl"
              type="{lower}Resource"/>
   </extension>
</plugin>
'''


def _model_provider_java(config_pkg: str, name: str) -> str:
    """Return the ConfigPropsProvider Java text."""
    return '''package @@CONFIG_PKG@@;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

import com.tibco.amf.model.sharedresource.jndi.NamedResource;
import com.tibco.bw.config.provider.impl.DefaultSharedResourceConfigPropsProvider;

import org.eclipse.emf.ecore.EAttribute;
import org.eclipse.emf.ecore.EObject;

public class @@NAME@@ConfigPropsProvider extends DefaultSharedResourceConfigPropsProvider {

    public @@NAME@@ConfigPropsProvider(String providerType, Map<String, Object> providerMeta,
            NamedResource model) {
        super(providerType, providerMeta, model);
    }

    @Override
    public EAttribute getEAttributeFromPropertyId(byte id) {
        final List<EAttribute> attributes = configuration().eClass().getEAllAttributes();
        final int index = id - 11;
        return index >= 0 && index < attributes.size() ? attributes.get(index) : null;
    }

    @Override
    public Iterator<Byte> getPropertyIds() {
        final List<Byte> ids = new ArrayList<Byte>();
        final int count = configuration().eClass().getEAllAttributes().size();
        for (int i = 0; i < count; i++) {
            ids.add(Byte.valueOf((byte) (11 + i)));
        }
        return ids.iterator();
    }

    @Override
    public Object getPropertyValue(byte id) {
        if (id < 11) {
            return super.getPropertyValue(id);
        }
        final EAttribute attribute = getEAttributeFromPropertyId(id);
        return attribute == null ? null : configuration().eGet(attribute);
    }

    @Override
    public String getPropertyValueAsString(byte id) {
        final Object value = getPropertyValue(id);
        return value == null ? null : String.valueOf(value);
    }

    private EObject configuration() {
        return getModel().getConfiguration();
    }
}
'''.replace("@@CONFIG_PKG@@", config_pkg).replace("@@NAME@@", name)


def _model_provider_factory_java(config_pkg: str, name: str) -> str:
    """Return the ConfigPropsProviderFactory Java text."""
    return '''package @@CONFIG_PKG@@;

import com.tibco.amf.model.sharedresource.jndi.NamedResource;
import com.tibco.bw.config.provider.ConfigPropsProvider;
import com.tibco.bw.config.provider.impl.SharedResourceConfigPropsProviderFactoryImpl;

public class @@NAME@@ConfigPropsProviderFactory extends SharedResourceConfigPropsProviderFactoryImpl {

    @Override
    public ConfigPropsProvider getNewProvider(NamedResource model) {
        return new @@NAME@@ConfigPropsProvider(getSharedResourceType(),
                getSharedResourceTypeMeta(), model);
    }
}
'''.replace("@@CONFIG_PKG@@", config_pkg).replace("@@NAME@@", name)


def _model_provider_osgi_xml(
    *,
    lower: str,
    config_pkg: str,
    provider_factory: str,
    resource_type: str,
    runtime_iface: str,
) -> str:
    """Return the ConfigPropsProvider OSGi component XML."""
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0" immediate="false" name="bw.sharedresource.{lower}.ConfigPropsProviderFactory">
   <implementation class="{config_pkg}.{provider_factory}"/>
   <service>
      <provide interface="com.tibco.bw.config.provider.SharedResourceConfigPropsProviderFactory"/>
   </service>
   <property name="sharedResourceType" type="String" value="{resource_type}"/>
   <property name="interfaceType" type="String" value="{runtime_iface}"/>
   <property name="factoryPID" type="String" value="{resource_type}"/>
   <property name="sharedResourceTypeQName" type="String" value="{resource_type}"/>
</scr:component>
'''


def _model_manifest_lines(
    r: SharedResource,
    d: Descriptor,
    *,
    pkg: str,
    lower: str,
) -> list[str]:
    """Return the model `MANIFEST.MF` lines."""
    return [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Model",
        f"Bundle-SymbolicName: {pkg}.model;singleton:=true",
        f"Bundle-Version: {qualified_version(d.palette.version)}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        "Bundle-ActivationPolicy: lazy",
        "Bundle-ClassPath: .",
        f"Service-Component: OSGI-INF/{lower}ConfigPropsProvider.xml",
        f"Export-Package: {pkg}.{lower};version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.impl;version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.util;version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.amf.model.sharedresource.jndi;version=\"[1.0.0,3.0.0)\",",
        " com.tibco.amf.model.sharedresource.jndi.util;version=\"[1.0.0,3.0.0)\",",
        " com.tibco.bw.config;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.config.provider;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.config.provider.impl;version=\"[6.0.0,7.0.0)\",",
        " org.eclipse.emf.common;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.plugin;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.xmi;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.osgi.util,",
        " org.osgi.service.component;version=\"[1.3.0,2.0.0)\"",
        f"Provide-Capability: com.tibco.bw.sharedresource.model; name=bw.{lower}",
    ]


def _model_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    prefix = _cap(lower)
    ns = _ns(d, r)
    proj = ws / f"{pkg}.model"
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}

    _write(proj / "model" / f"{lower}.sharedresource.ecore", _model_ecore_text(
        r,
        name=name,
        lower=lower,
        ns=ns,
        array_object_names=array_object_names,
    ))
    _write(proj / "model" / f"{lower}.sharedresource.genmodel", _model_genmodel_text(
        r,
        name=name,
        lower=lower,
        pkg=pkg,
        prefix=prefix,
        array_object_names=array_object_names,
    ))
    _write(proj / "plugin.xml", _model_plugin_xml(
        name=name,
        lower=lower,
        pkg=pkg,
        prefix=prefix,
        ns=ns,
    ))

    # ConfigPropsProvider: turns the .<lower>Resource EMF configuration into
    # ConfigurationAdmin properties. Native TIBCO SR model bundles ship the same
    # component; without it only .name/.type/.enabled reach the runtime config.
    config_pkg = f"{pkg}.config"
    provider = f"{name}ConfigPropsProvider"
    provider_factory = f"{name}ConfigPropsProviderFactory"
    provider_xml = f"{lower}ConfigPropsProvider.xml"
    resource_type = f"{{{ns}}}{name}"
    runtime_iface = f"{pkg}.runtime.{name}Resource"
    _write(proj / "src-custom" / config_pkg.replace(".", "/") / f"{provider}.java",
           _model_provider_java(config_pkg, name))
    _write(proj / "src-custom" / config_pkg.replace(".", "/") / f"{provider_factory}.java",
           _model_provider_factory_java(config_pkg, name))
    _write(proj / "OSGI-INF" / provider_xml, _model_provider_osgi_xml(
        lower=lower,
        config_pkg=config_pkg,
        provider_factory=provider_factory,
        resource_type=resource_type,
        runtime_iface=runtime_iface,
    ))

    _manifest(proj / "META-INF" / "MANIFEST.MF", _model_manifest_lines(
        r,
        d,
        pkg=pkg,
        lower=lower,
    ))
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               OSGI-INF/,\\n               model/\\nsource.. = src/,\\n               src-custom/\\n")
