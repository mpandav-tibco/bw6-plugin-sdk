"""Generate simple BW6 shared-resource projects from descriptor sharedResources.

This is a minimal, descriptor-driven implementation for scalar-field resources
(string/int/boolean/long/float/double/decimal). It generates model/design/runtime
Eclipse projects compatible with the existing build pipeline.
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from .descriptor import Descriptor, SharedResource, Field
from .render_model import RenderModel, as_render_model, build_render_model

JAVA_TYPE = {
    "string": "String",
    "password": "String",
    "int": "int", "integer": "int",
    "long": "long",
    "short": "short",
    "boolean": "boolean", "bool": "boolean",
    "float": "float",
    "double": "double",
    "decimal": "java.math.BigDecimal",
}
ECORE_TYPE = {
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
DEFAULT_LITERAL = {
    "string": "", "password": "",
    "int": "0", "integer": "0", "long": "0", "short": "0",
    "boolean": "false", "bool": "false",
    "float": "0.0", "double": "0.0", "decimal": "0",
}


def _jesc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")


def _humanize(name: str) -> str:
    import re
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(name))
    s = s.replace("_", " ").replace("-", " ").strip()
    return s[:1].upper() + s[1:] if s else str(name)


def _label(field) -> str:
    label = str(getattr(field, "label", "") or "").strip()
    name = str(getattr(field, "name", "") or "").strip()
    if not label or label.lower() == name.lower():
        return _humanize(name)
    return label


def _literal(name: str) -> str:
    import re
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).upper()


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _pkg(base: str, resource: SharedResource) -> str:
    return f"{base}.sharedresource.{resource.name.lower()}"


def _ns(descriptor: Descriptor, resource: SharedResource) -> str:
    return f"{descriptor.palette.namespace}/sharedresource/{resource.name.lower()}"


def _fix_binding_field_layout(code: str) -> str:
    """Give every SRAttributeBindingField explicit layout data.

    Without GridData the small literal/module-property chooser is laid out with
    zero width - it is clickable but invisible.
    """
    lines = code.splitlines()
    out = []
    for i, line in enumerate(lines):
        out.append(line)
        m = re.search(r'(\w+BindingField) = BWFieldFactory\.getInstance\(\)\.createSRAttributeBindingField\((.*)\);', line)
        if not m:
            continue
        name, call_args = m.group(1), m.group(2)
        # always pass the label to the binding field
        depth, argc = 0, 1
        for ch in call_args:
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            elif ch == ',' and depth == 0:
                argc += 1
        if argc == 3:
            line = line[:m.start(2) + len(call_args)] + f', {name[:-len("BindingField")]}Label' + line[m.end(2):]
            out[-1] = line
        nxt = lines[i + 1] if i + 1 < len(lines) else ''
        if f'{name}.setLayoutData' not in nxt:
            out.append(f'        {name}.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));')
    binding_names = [re.search(r'(\w+BindingField) = ', line).group(1)
                     for line in out if re.search(r'(\w+BindingField) = ', line)]
    if binding_names:
        idx = next((i for i, line in enumerate(out) if 'void initBindings()' in line), None)
        if idx is not None:
            brace = next((i for i in range(idx, len(out)) if '{' in out[i]), None)
            if brace is not None:
                depth = 0
                insert_at = None
                for i in range(brace, len(out)):
                    depth += out[i].count('{') - out[i].count('}')
                    if depth == 0:
                        insert_at = i
                        break
                if insert_at is not None:
                    refresh = [f'        if ({name} != null) {{ {name}.refreshAvailableItems(); }}'
                               for name in binding_names]
                    out[insert_at:insert_at] = refresh
    return '\n'.join(out) + ('\n' if code.endswith('\n') else '')



def _keyvalue_fragments(fname: str, literal: str, label: str, tooltip: str):
    # Name/value table that edits an EString holding a JSON object.
    decl = f'''    private org.eclipse.swt.widgets.Table {fname}Table;
    private org.eclipse.swt.widgets.Button {fname}Add;
    private org.eclipse.swt.widgets.Button {fname}Remove;'''

    create = f'''        {fname}Label = BWFieldFactory.getInstance().createLabel(parent, "{label}", false);
        org.eclipse.swt.widgets.Composite {fname}Cell = new org.eclipse.swt.widgets.Composite(parent, org.eclipse.swt.SWT.NONE);
        {fname}Cell.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.FILL, true, false));
        {fname}Cell.setLayout(new org.eclipse.swt.layout.GridLayout(2, false));
        {fname}Table = new org.eclipse.swt.widgets.Table({fname}Cell, org.eclipse.swt.SWT.BORDER | org.eclipse.swt.SWT.FULL_SELECTION | org.eclipse.swt.SWT.MULTI);
        {fname}Table.setHeaderVisible(true);
        {fname}Table.setLinesVisible(true);
        {fname}Table.setToolTipText("{tooltip}");
        {fname}Table.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.FILL, true, true, 1, 2));
        org.eclipse.swt.widgets.TableColumn {fname}NameCol = new org.eclipse.swt.widgets.TableColumn({fname}Table, org.eclipse.swt.SWT.NONE);
        {fname}NameCol.setText("Name");
        {fname}NameCol.setWidth(240);
        org.eclipse.swt.widgets.TableColumn {fname}ValueCol = new org.eclipse.swt.widgets.TableColumn({fname}Table, org.eclipse.swt.SWT.NONE);
        {fname}ValueCol.setText("Value");
        {fname}ValueCol.setWidth(480);
        {fname}Add = new org.eclipse.swt.widgets.Button({fname}Cell, org.eclipse.swt.SWT.PUSH);
        {fname}Add.setText("+");
        {fname}Add.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, false, false));
        {fname}Remove = new org.eclipse.swt.widgets.Button({fname}Cell, org.eclipse.swt.SWT.PUSH);
        {fname}Remove.setText("-");
        {fname}Remove.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.BEGINNING, false, false));'''

    bind = f'''        load{fname}Rows();
        {fname}Add.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{
            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{
                new org.eclipse.swt.widgets.TableItem({fname}Table, org.eclipse.swt.SWT.NONE).setText(new String[] {{"", ""}});
                save{fname}Rows();
            }}
        }});
        {fname}Remove.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{
            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{
                for (int i : {fname}Table.getSelectionIndices()) {{ {fname}Table.remove(i); }}
                save{fname}Rows();
            }}
        }});
        {fname}Table.addListener(org.eclipse.swt.SWT.MouseDoubleClick, new org.eclipse.swt.widgets.Listener() {{
            @Override public void handleEvent(org.eclipse.swt.widgets.Event event) {{
                org.eclipse.swt.widgets.TableItem[] items = {fname}Table.getSelection();
                if (items.length == 0) {{ return; }}
                int column = 0;
                for (int i = 0; i < {fname}Table.getColumnCount(); i++) {{
                    if (items[0].getBounds(i).contains(event.x, event.y)) {{ column = i; break; }}
                }}
                org.eclipse.jface.dialogs.InputDialog dialog = new org.eclipse.jface.dialogs.InputDialog(
                        parent.getShell(), "Header", column == 0 ? "Name" : "Value",
                        items[0].getText(column), null);
                if (dialog.open() == org.eclipse.jface.window.Window.OK) {{
                    items[0].setText(column, dialog.getValue());
                    save{fname}Rows();
                }}
            }}
        }});'''

    methods = r'''    private void load__FNAME__Rows() {
        __FNAME__Table.removeAll();
        Object raw = getInput().eGet(__LITERAL__);
        String json = raw == null ? "" : raw.toString().trim();
        if (json.startsWith("{")) { json = json.substring(1); }
        if (json.endsWith("}")) { json = json.substring(0, json.length() - 1); }
        for (String part : splitJson__FNAME__(json)) {
            int index = part.indexOf(':');
            if (index < 0) { continue; }
            org.eclipse.swt.widgets.TableItem item = new org.eclipse.swt.widgets.TableItem(
                    __FNAME__Table, org.eclipse.swt.SWT.NONE);
            item.setText(new String[] {
                unquote__FNAME__(part.substring(0, index)),
                unquote__FNAME__(part.substring(index + 1))
            });
        }
    }

    private void save__FNAME__Rows() {
        StringBuilder sb = new StringBuilder("{");
        for (org.eclipse.swt.widgets.TableItem item : __FNAME__Table.getItems()) {
            if (item.getText(0).trim().isEmpty()) { continue; }
            if (sb.length() > 1) { sb.append(','); }
            sb.append('"').append(escape__FNAME__(item.getText(0))).append('"')
              .append(':').append('"').append(escape__FNAME__(item.getText(1))).append('"');
        }
        sb.append('}');
        getInput().eSet(__LITERAL__, sb.toString());
    }

    private java.util.List<String> splitJson__FNAME__(String value) {
        java.util.List<String> out = new java.util.ArrayList<String>();
        StringBuilder current = new StringBuilder();
        boolean quoted = false;
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '"') { quoted = !quoted; }
            if (c == ',' && !quoted) { out.add(current.toString()); current.setLength(0); }
            else { current.append(c); }
        }
        if (current.length() > 0) { out.add(current.toString()); }
        return out;
    }

    private String unquote__FNAME__(String value) {
        String v = value.trim();
        if (v.startsWith("\"")) { v = v.substring(1); }
        if (v.endsWith("\"")) { v = v.substring(0, v.length() - 1); }
        return v;
    }

    private String escape__FNAME__(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }
'''.replace('__FNAME__', fname).replace('__LITERAL__', literal)
    return decl, create, bind, methods


def _write(path: Path, content: str) -> None:
    if path.suffix == '.java':
        content = _fix_binding_field_layout(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def _feature(project: Path, fid: str, label: str, version: str, provider: str, plugins: list[str]) -> None:
    entries = "\n".join(
        f'   <plugin id="{pid}" version="{version}" download-size="0" install-size="0" unpack="false"/>'
        for pid in plugins
    )
    _write(project / "feature.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<feature id="{fid}" label="{label}" version="{version}" provider-name="{provider}">
{entries}
</feature>
''')
    _write(project / "build.properties", "bin.includes = feature.xml\n")


def _manifest(path: Path, lines: list[str]) -> None:
    _write(path, "\n".join(lines) + "\n")


def _flatten_fields(fields, prefix=""):
    out = []
    for f in fields:
        name = f"{prefix}{f.name}" if not prefix else f"{prefix}{_cap(f.name)}"
        if f.type == "object" and f.fields:
            # flatten nested object into scalar attributes (recursive)
            out.extend(_flatten_fields(f.fields, prefix=name))
            continue
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: handled as containment reference in model; expose a config string in runtime
                scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
                out.append((name, scalar))
                continue
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource field '{f.name}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource field '{f.name}': unsupported array itemType '{item_type}'")
            # represent scalar array as delimited string config value
            scalar = Field(name=name, type="string", optional=f.optional, default=getattr(f, "default", ""), module_property=getattr(f, "module_property", True), label=getattr(f, "label", name), tooltip=getattr(f, "tooltip", ""))
            out.append((name, scalar))
            continue
        out.append((name, f))
    return out


def _validate(resource: SharedResource) -> None:
    def _validate_field(f: Field, path: str) -> None:
        if f.type == "object":
            if not f.fields:
                raise ValueError(f"shared resource {resource.name}: object field '{path}' must declare fields")
            for child in f.fields:
                _validate_field(child, f"{path}.{child.name}")
            return
        if f.type == "array":
            item_type = (f.item_type or "string").lower()
            if f.fields:
                # array-of-objects: children must be scalar
                for child in f.fields:
                    if child.type in {"object", "array"} or child.fields:
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': array-of-objects supports scalar child fields only")
                    if child.type not in JAVA_TYPE and not (child.type == "string" and child.enum):
                        raise ValueError(f"shared resource {resource.name}: field '{path}.{child.name}': unsupported type '{child.type}'")
                return
            if item_type in {"object", "array"}:
                raise ValueError(f"shared resource {resource.name}: field '{path}': array-of-objects must declare fields")
            if item_type not in JAVA_TYPE and item_type != "string":
                raise ValueError(f"shared resource {resource.name}: field '{path}': unsupported array itemType '{item_type}'")
            return
        if f.type not in JAVA_TYPE and not (f.type == "string" and f.enum):
            raise ValueError(
                f"shared resource {resource.name}: field '{path}' has unsupported type '{f.type}' "
                "(supported: " + ", ".join(sorted(JAVA_TYPE)) + ", object, array(scalar))")

    for f in resource.fields:
        _validate_field(f, f.name)


def _model_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    prefix = _cap(lower)
    ns = _ns(d, r)
    proj = ws / f"{pkg}.model"
    # ecore
    def _esc(s):
        return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace('"',"&quot;")
    flat = _flatten_fields(r.fields)
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}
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
        features.append(f'        <details key="sectionName" value="General"/>')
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
    _write(proj / "model" / f"{lower}.sharedresource.ecore", f'''<?xml version="1.0" encoding="UTF-8"?>
<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="{lower}"
    nsURI="{ns}" nsPrefix="{lower}">
  <eClassifiers xsi:type="ecore:EClass" name="{name}">
{chr(10).join(features)}
  </eClassifiers>{child_block}
</ecore:EPackage>
''')
    # genmodel
    gen_features = []
    for fname, f in _flatten_fields(r.fields):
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
    _write(proj / "model" / f"{lower}.sharedresource.genmodel", f'''<?xml version="1.0" encoding="UTF-8"?>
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
''')
    _write(proj / "plugin.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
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
''')
    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Model",
        f"Bundle-SymbolicName: {pkg}.model;singleton:=true",
        f"Bundle-Version: {d.palette.version}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        "Bundle-ClassPath: .",
        f"Export-Package: {pkg}.{lower};version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.impl;version=\"{d.palette.version}\",",
        f" {pkg}.{lower}.util;version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.amf.model.sharedresource.jndi;version=\"[1.0.0,3.0.0)\",",
        " com.tibco.amf.model.sharedresource.jndi.util;version=\"[1.0.0,3.0.0)\",",
        " org.eclipse.emf.common;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.notify.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.common.util;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.impl;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.plugin;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.emf.ecore.xmi;version=\"[2.0.0,3.0.0)\",",
        " org.eclipse.osgi.util",
    ])
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               model/\\nsource.. = src/\\n")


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

    # wizard
    setters = []
    array_object_names = {f.name for f in r.fields if f.type == "array" and f.fields}
    for fname, f in _flatten_fields(r.fields):
        if fname in array_object_names:
            continue  # containment lists have no scalar setter
        setter = "set" + _cap(fname)
        dval = (f.default if getattr(f, "default", "") else "")
        if f.type in ("string", "password"):
            val = f'"{dval}"' if dval else ('"http://localhost:8080"' if fname.lower() in ("baseurl", "url", "host", "endpoint") else '""')
            setters.append(f'        connection.{setter}({val});')
        elif f.type in ("int","integer","short","long"):
            default = dval if dval else DEFAULT_LITERAL.get(f.type, "0")
            if fname.lower() == "timeout" and not dval: default = "30000"
            setters.append(f'        connection.{setter}({default});')
        elif f.type in ("boolean","bool"):
            dv = "true" if str(dval).lower() == "true" else "false"
            setters.append(f'        connection.{setter}({dv});')
        elif f.type in ("float","double"):
            setters.append(f'        connection.{setter}({dval or "0.0"});')
        elif f.type == "decimal":
            setters.append(f'        connection.{setter}(new java.math.BigDecimal("{dval or "0"}"));')
    setters_s = "\n".join(setters) if setters else "        // no scalar defaults"
    _write(wizard_dir / f"{name}Wizard.java", f'''package {wizard_pkg};

import javax.xml.namespace.QName;
import org.eclipse.emf.ecore.EObject;
import {pkg}.{lower}.{name};
import {pkg}.{lower}.{_cap(lower)}Factory;
import com.tibco.bw.sharedresource.common.design.wizard.SharedResourceWizard;

public class {name}Wizard extends SharedResourceWizard {{

    public static final String TYPE_NAMESPACE = "{ns}";
    public static final String FILE_EXTENSION = "{file_ext}";

    @Override protected String getDefaultFilename() {{ return "{name}"; }}
    @Override protected String getFileExtension() {{ return FILE_EXTENSION; }}

    @Override
    protected EObject createConfigurationModelInstance() {{
        {name} connection = {_cap(lower)}Factory.eINSTANCE.create{name}();
{setters_s}
        return connection;
    }}

    @Override protected String getFirstPageTitle() {{ return "{r.display_name}"; }}
    @Override protected String getFirstPageDescription() {{ return "Configure the {r.display_name} shared resource."; }}
    @Override protected String getImagePath() {{ return "icons/obj16/{lower}.png"; }}
    @Override protected String getHostPluginID() {{ return "{pkg}.design"; }}
    @Override protected QName getType() {{ return new QName(TYPE_NAMESPACE, "{name}"); }}
    @Override protected String getSRWizardTitle() {{ return "Create {r.display_name}"; }}
}}
''')

    # --- sections / editor generation (auto-registered) ---
    array_fields = [f for f in r.fields if f.type == "array" and f.fields]
    scalar_fields = [f for f in r.fields if not (f.type == "array" and f.fields)]

    # group scalar fields by section name (preserve order)
    groups = []
    seen_groups = {}
    for f in scalar_fields:
        sec = str(getattr(f, 'section', 'General') or 'General')
        if sec not in seen_groups:
            seen_groups[sec] = []
            groups.append((sec, seen_groups[sec]))
        seen_groups[sec].append(f)

    # priority: higher first, declaration order breaks ties (stable sort)
    for _sec_name, _group_fields in groups:
        _group_fields.sort(key=lambda f: -int(getattr(f, 'priority', 0) or 0))

    scalar_section_classes = []
    for sec_name, fields_in_group in groups:
        fields_in_group = [f for f in fields_in_group if not getattr(f, 'hidden', False)]
        if not fields_in_group:
            continue
        sec_id = _cap(re.sub(r'[^A-Za-z0-9]+', '', sec_name)) or 'General'
        class_name = f"{name}MainSection" if sec_id.lower() == 'general' else f"{name}{sec_id}Section"
        scalar_section_classes.append(class_name)

        field_decls = []
        field_creates = []
        field_binds = []
        extra_methods = ""
        declared_groups = set()
        needs_enable_helper = False
        for f in fields_in_group:
            fname = f.name
            label = _label(f)
            tooltip = str(getattr(f, "tooltip", "") or "").strip()
            feature_accessor = f"get{name}_{_cap(fname)}"
            literal = f"{_cap(lower)}Package.eINSTANCE.{feature_accessor}()"
            modprop = bool(getattr(f, "module_property", True))
            ro_target = None
            create_start = len(field_creates)
            group_prefix = []
            create_parent = 'parent'
            _group = getattr(f, 'group', None)
            if _group:
                _gname = str(_group.get('name') or 'group')
                _gvar = 'group' + _cap(re.sub(r'[^A-Za-z0-9]+', '', _gname))
                if _gvar not in declared_groups:
                    declared_groups.add(_gvar)
                    _glabel = str(_group.get('label') or _gname)
                    _expanded = '' if _group.get('collapsed') else ' | org.eclipse.ui.forms.widgets.Section.EXPANDED'
                    group_prefix.append(f'''        org.eclipse.ui.forms.widgets.Section {_gvar}Section = toolkit.createSection(parent, org.eclipse.ui.forms.widgets.Section.TWISTIE | org.eclipse.ui.forms.widgets.Section.TITLE_BAR{_expanded});
        {_gvar}Section.setText("{_jesc(_glabel)}");
        {_gvar}Section.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.FILL, true, false, 2, 1));
        org.eclipse.swt.widgets.Composite {_gvar}Composite = toolkit.createComposite({_gvar}Section);
        {_gvar}Composite.setLayout(new org.eclipse.swt.layout.GridLayout(2, false));
        {_gvar}Section.setClient({_gvar}Composite);''')
                create_parent = _gvar + 'Composite'
            field_decls.append(f"    private org.eclipse.swt.widgets.Label {fname}Label;")
            if f.type in ("boolean", "bool"):
                field_decls.append(f"    private com.tibco.bw.design.field.SRAttributeBindingField {fname}BindingField;")
                field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Row;")
                field_creates.append(f'        {fname}Row = BWFieldFactory.getInstance().createComposite(parent, 2);')
                field_creates.append(f'        {fname}Row.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));')
                field_creates.append(f'        {fname}BindingField = com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory.createAttributeBindingCheckButton({fname}Row, "{_jesc(label)}", "{_jesc(tooltip)}");')
                field_binds.append(f"        getBindingManager().bind({fname}BindingField, getInput(), {literal});")
                ro_target = fname + "Row"
            elif f.type in ("int", "integer", "short", "long"):
                field_decls.append(f"    private com.tibco.bw.design.field.SRAttributeBindingField {fname}BindingField;")
                field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Row;")
                field_creates.append(f'        {fname}Row = BWFieldFactory.getInstance().createComposite(parent, 2);')
                field_creates.append(f'        {fname}Row.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));')
                field_creates.append(f'        {fname}BindingField = com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory.createAttributeBindingSpinner({fname}Row, "{_jesc(label)}", "{_jesc(tooltip)}", "");')
                field_binds.append(f"        getBindingManager().bind({fname}BindingField, getInput(), {literal});")
                _val = getattr(f, 'validation', None) or {}
                _min, _max = _val.get('min'), _val.get('max')
                if _min is not None or _max is not None:
                    try:
                        _min_i = int(_min) if _min is not None else None
                        _max_i = int(_max) if _max is not None else None
                    except (TypeError, ValueError):
                        _min_i = _max_i = None
                    if _min_i is not None or _max_i is not None:
                        _setters = ""
                        if _min_i is not None:
                            _setters += f"            _spinner.setMinimum({_min_i});\n"
                        if _max_i is not None:
                            _setters += f"            _spinner.setMaximum({_max_i});\n"
                        field_binds.append(f'''        if ({fname}BindingField.getControls().get(0) instanceof org.eclipse.swt.widgets.Spinner) {{
            org.eclipse.swt.widgets.Spinner _spinner = (org.eclipse.swt.widgets.Spinner) {fname}BindingField.getControls().get(0);
{_setters}        }}''')
                ro_target = fname + "Row"
            elif getattr(f, 'resource_type', None):
                rtype = str(getattr(f, 'resource_type'))
                if rtype.startswith('{') and '}' in rtype:
                    ns_r, local_r = rtype[1:].split('}', 1)
                    prefix_r = ns_r.rstrip('/').split('/')[-1].lower() if '/' in ns_r else local_r.lower()
                else:
                    ns_r, local_r, prefix_r = rtype, rtype, rtype.lower()
                qn_name = fname.upper() + '_QNAME'
                field_decls.append(f'    protected static final javax.xml.namespace.QName {qn_name} = new javax.xml.namespace.QName("{_jesc(ns_r)}", "{_jesc(local_r)}", "{_jesc(prefix_r)}");')
                prefix_name = _cap(fname)
                extension = (getattr(f, 'resource_file_extension', '')
                             or local_r[:1].lower() + local_r[1:] + 'Resource')
                field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Row;")
                if getattr(f, 'resource_viewer', 'resource') == 'identity':
                    field_decls.append(f"    private com.tibco.bw.sharedresource.common.design.viewer.IdentityReferenceViewer {fname}Viewer;")
                    field_creates.append(f"""        {fname}Row = BWFieldFactory.getInstance().createComposite(parent, 2);
        {fname}Row.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));
        {fname}Viewer = com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory.createIdentityReferenceViewer(
                toolkit, {fname}Row, "{_jesc(label)}", "{_jesc(tooltip)}", {qn_name}, "{_jesc(extension)}");""")
                    field_binds.append(f"        bindIndentityReference({fname}Viewer, {qn_name});")
                    ro_target = fname + "Row"
                else:
                    field_decls.append(f"    private org.eclipse.ui.forms.widgets.ImageHyperlink {fname}Link;")
                    field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Control;")
                    field_decls.append(f"    private com.tibco.bw.sharedresource.common.design.viewer.BWResourceReferenceViewer {fname}Viewer;")
                    field_creates.append(f"""        {fname}Row = BWFieldFactory.getInstance().createComposite(parent, 2);
        {fname}Row.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));
        {fname}Link = toolkit.createImageHyperlink({fname}Row, org.eclipse.swt.SWT.NONE);
        {fname}Link.setText("{_jesc(label)}");
        {fname}Link.setToolTipText("{_jesc(tooltip)}");
        {fname}Control = BWFieldFactory.getInstance().createComposite({fname}Row, 2);
        {fname}Viewer = com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory.createBWResourceReferenceViewer(
                toolkit, {fname}Control, {fname}Link, "{prefix_name}", {qn_name}, "{_jesc(extension)}");""")
                    field_binds.append(f'        bindBWNamedResourceReference({fname}Viewer, "{prefix_name}");')
                    ro_target = fname + "Row"
            elif getattr(f, 'control', None) == 'keyvalue':
                _d, _c, _b, _m = _keyvalue_fragments(fname, literal, label, tooltip)
                field_decls.append(_d)
                field_creates.append(_c)
                field_binds.append(_b)
                ro_target = fname + "Cell"
                extra_methods += "\n" + _m
            elif getattr(f, 'enum', None) and f.type == 'string':
                enum_vals = list(getattr(f, 'enum', []) or [])
                if modprop:
                    field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Cell;")
                    field_decls.append(f"    private org.eclipse.swt.custom.CCombo {fname}Combo;")
                    field_decls.append(f"    private com.tibco.bw.design.field.SRAttributeBindingField {fname}BindingField;")
                    field_creates.append(f"""        {fname}Label = BWFieldFactory.getInstance().createLabel(parent, "{_jesc(label)}", false);
        {fname}Cell = new org.eclipse.swt.widgets.Composite(parent, org.eclipse.swt.SWT.NONE);
        org.eclipse.swt.layout.GridLayout {fname}CellLayout = new org.eclipse.swt.layout.GridLayout(2, false);
        {fname}CellLayout.marginWidth = 0; {fname}CellLayout.marginHeight = 0; {fname}CellLayout.horizontalSpacing = 0;
        {fname}Cell.setLayout({fname}CellLayout);
        {fname}Cell.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));
        {fname}Combo = new org.eclipse.swt.custom.CCombo({fname}Cell, org.eclipse.swt.SWT.BORDER | org.eclipse.swt.SWT.READ_ONLY);
        {fname}Combo.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));""")
                    for ev in enum_vals:
                        field_creates.append(f'        {fname}Combo.add("{_jesc(str(ev))}");')
                    if tooltip:
                        field_creates.append(f'        {fname}Combo.setToolTipText("{_jesc(tooltip)}");')
                    field_creates.append(f'        {fname}BindingField = BWFieldFactory.getInstance().createSRAttributeBindingField({fname}Cell, {fname}Combo, com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE, {fname}Label);')
                    field_creates.append(f'        {fname}BindingField.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));')
                    field_binds.append(f"        getBindingManager().bind({fname}BindingField, getInput(), {literal});")
                    ro_target = fname + "Cell"
                else:
                    field_decls.append(f"    private org.eclipse.swt.custom.CCombo {fname}Combo;")
                    field_creates.append(f"""        {fname}Label = BWFieldFactory.getInstance().createLabel(parent, "{_jesc(label)}", false);
        {fname}Combo = new org.eclipse.swt.custom.CCombo(parent, org.eclipse.swt.SWT.BORDER | org.eclipse.swt.SWT.READ_ONLY);
        {fname}Combo.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));""")
                    for ev in enum_vals:
                        field_creates.append(f'        {fname}Combo.add("{_jesc(str(ev))}");')
                    if tooltip:
                        field_creates.append(f'        {fname}Combo.setToolTipText("{_jesc(tooltip)}");')
                    field_binds.append(f"        getBindingManager().bind({fname}Combo, getInput(), {literal});")
                    ro_target = fname + "Combo"
            elif f.type == 'file' or getattr(f, 'control', None) == 'file':
                field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Cell;")
                field_decls.append(f"    private org.eclipse.swt.widgets.Text {fname}Text;")
                if modprop:
                    field_decls.append(f"    private com.tibco.bw.design.field.SRAttributeBindingField {fname}BindingField;")
                field_creates.append(f"""        {fname}Label = BWFieldFactory.getInstance().createLabel(parent, "{_jesc(label)}", false);
        {fname}Cell = new org.eclipse.swt.widgets.Composite(parent, org.eclipse.swt.SWT.NONE);
        org.eclipse.swt.layout.GridLayout {fname}CellLayout = new org.eclipse.swt.layout.GridLayout({3 if modprop else 2}, false);
        {fname}CellLayout.marginWidth = 0; {fname}CellLayout.marginHeight = 0; {fname}CellLayout.horizontalSpacing = 4;
        {fname}Cell.setLayout({fname}CellLayout);
        {fname}Cell.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));
        {fname}Text = new org.eclipse.swt.widgets.Text({fname}Cell, org.eclipse.swt.SWT.BORDER);
        {fname}Text.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false));""")
                if modprop:
                    field_creates.append(f'        {fname}BindingField = BWFieldFactory.getInstance().createSRAttributeBindingField({fname}Cell, {fname}Text, com.tibco.bw.design.util.PropertyTypeQnameConstants.STRING_PRIMITIVE, {fname}Label);')
                    field_creates.append(f'        {fname}BindingField.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.LEFT, org.eclipse.swt.SWT.CENTER, false, false));')
                field_creates.append(f"""        org.eclipse.swt.widgets.Button {fname}Browse = toolkit.createButton({fname}Cell, "Browse...", org.eclipse.swt.SWT.PUSH);
        {fname}Browse.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{
            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{
                org.eclipse.swt.widgets.FileDialog dlg = new org.eclipse.swt.widgets.FileDialog(parent.getShell(), org.eclipse.swt.SWT.OPEN);
                String p = dlg.open();
                if (p != null) {{ {fname}Text.setText(p); }}
            }}
        }});""")
                if tooltip:
                    field_creates.append(f'        {fname}Text.setToolTipText("{_jesc(tooltip)}");')
                field_binds.append(f"        getBindingManager().bind({fname}{'BindingField' if modprop else 'Text'}, getInput(), {literal});")
                ro_target = fname + "Cell"
            else:
                field_decls.append(f"    private com.tibco.bw.design.field.SRAttributeBindingField {fname}BindingField;")
                field_decls.append(f"    private org.eclipse.swt.widgets.Composite {fname}Row;")
                helper = 'createAttributeBindingPasswordText' if f.type == 'password' else 'createAttributeBindingText'
                field_creates.append(f'        {fname}Row = BWFieldFactory.getInstance().createComposite(parent, 2);')
                field_creates.append(f'        {fname}Row.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.CENTER, true, false, 2, 1));')
                field_creates.append(f'        {fname}BindingField = com.tibco.bw.sharedresource.common.design.util.BWSRFieldFactory.{helper}({fname}Row, "{_jesc(label)}", "{_jesc(tooltip)}");')
                field_binds.append(f"        getBindingManager().bind({fname}BindingField, getInput(), {literal});")
                ro_target = fname + "Row"
                _val = getattr(f, 'validation', None) or {}
                if _val.get('regex'):
                    _msg = _jesc(str(_val.get('message', 'Invalid value')))
                    _rx = _jesc(str(_val['regex']))
                    field_binds.append(f'''        if ({fname}BindingField.getControls().get(0) instanceof org.eclipse.swt.widgets.Text) {{
            final org.eclipse.swt.widgets.Text {fname}Text = (org.eclipse.swt.widgets.Text) {fname}BindingField.getControls().get(0);
            {fname}Text.addListener(org.eclipse.swt.SWT.Modify, new org.eclipse.swt.widgets.Listener() {{
                @Override public void handleEvent(org.eclipse.swt.widgets.Event e) {{
                    String _v = {fname}Text.getText();
                    boolean _ok = _v.isEmpty() || _v.matches("{_rx}");
                    {fname}Text.setToolTipText(_ok ? "" : "{_msg}");
                }}
            }});
        }}''')
                if getattr(f, 'placeholder', ''):
                    field_creates.append(f'        if ({fname}BindingField.getControls().get(0) instanceof org.eclipse.swt.widgets.Text) {{ ((org.eclipse.swt.widgets.Text){fname}BindingField.getControls().get(0)).setMessage("{_jesc(f.placeholder)}"); }}')
            # read-only controls are disabled after creation (value still binds and saves)
            if getattr(f, 'read_only', False) and ro_target:
                field_binds.append(f"        setEnabledRecursive({ro_target}, false);")
                needs_enable_helper = True
            if group_prefix:
                field_creates[create_start:create_start] = group_prefix
            if create_parent != 'parent':
                for _i in range(create_start + len(group_prefix), len(field_creates)):
                    field_creates[_i] = re.sub(r'\bparent\b', create_parent, field_creates[_i])

        # visibility/enablement rules
        vis_updates = []
        controller_widgets = set()
        for f in fields_in_group:
            vw = getattr(f, 'visible_when', None)
            ew = getattr(f, 'enabled_when', None)
            rw = getattr(f, 'required_when', None)
            mode = 'visible' if vw else 'enabled' if ew else 'required' if rw else None
            vw = vw or ew or rw
            if not vw:
                continue
            ctrl = vw.field
            read_expr = None
            listen_expr = None
            listen_kind = None  # selection | modify
            for ff in fields_in_group:
                if ff.name != ctrl:
                    continue
                if getattr(ff, 'enum', None) and ff.type == 'string':
                    read_expr = ff.name + 'Combo.getText()'
                    listen_expr = ff.name + 'Combo'
                    listen_kind = 'modify'
                elif ff.type in ('boolean', 'bool'):
                    listen_expr = ('((org.eclipse.swt.widgets.Button)'
                                   + ff.name + 'BindingField.getControls().get(0))')
                    read_expr = listen_expr + '.getSelection()'
                    listen_kind = 'selection'
                elif ff.type in ('int', 'integer', 'short', 'long'):
                    listen_expr = ('((org.eclipse.swt.widgets.Spinner)'
                                   + ff.name + 'BindingField.getControls().get(0))')
                    read_expr = listen_expr + '.getText()'
                    listen_kind = 'modify'
                elif getattr(ff, 'control', None) == 'file':
                    read_expr = ff.name + 'Text.getText()'
                    listen_expr = ff.name + 'Text'
                    listen_kind = 'modify'
                elif getattr(ff, 'resource_type', None) or getattr(ff, 'control', None) == 'keyvalue':
                    break  # cannot read this control's value reliably
                else:
                    listen_expr = ('((org.eclipse.swt.widgets.Text)'
                                   + ff.name + 'BindingField.getControls().get(0))')
                    read_expr = listen_expr + '.getText()'
                    listen_kind = 'modify'
                break
            if not read_expr:
                continue
            controller_widgets.add((listen_expr, listen_kind))
            if getattr(f, 'control', None) == 'keyvalue':
                continue
            if getattr(f,'resource_type',None):
                target = f.name + 'Field.getViewer().getControl()'
            elif getattr(f,'enum',None) and f.type=='string':
                target = f.name + 'Combo'
            elif getattr(f,'control',None) == 'file':
                target = f.name + 'Cell'
            else:
                target = f.name + 'Row'
            conds = []
            if listen_kind == 'selection':
                if vw.equals is not None:
                    conds.append(('' if str(vw.equals).lower() == 'true' else '!') + read_expr)
                if vw.not_equals is not None:
                    conds.append(('!' if str(vw.not_equals).lower() == 'true' else '') + read_expr)
            else:
                if vw.equals is not None:
                    conds.append('"' + _jesc(vw.equals) + '".equals(' + read_expr + ')')
                if vw.not_equals is not None:
                    conds.append('!"' + _jesc(vw.not_equals) + '".equals(' + read_expr + ')')
                if vw.in_values:
                    vals = ', '.join('"' + _jesc(v) + '"' for v in vw.in_values)
                    conds.append('java.util.Arrays.asList(' + vals + ').contains(' + read_expr + ')')
            if not conds:
                continue
            cond = ' && '.join(conds)
            # for module-prop fields wrapped in a cell, hide the whole cell composite
            is_helper = (f.type in ('string', 'password', 'int', 'integer', 'short', 'long', 'boolean', 'bool')
                         and not getattr(f, 'resource_type', None)
                         and not getattr(f, 'enum', None) and not getattr(f, 'control', None) == 'file')
            is_modprop_cell = (not is_helper) and (
                (f.type in ('string','password','int','integer','short','long','boolean','bool','file') and getattr(f,'module_property',True) and not getattr(f,'resource_type',None))
                or (getattr(f,'enum',None) and f.type == 'string' and getattr(f,'module_property',True))
                or (f.type == 'file')
            )
            if is_helper:
                ctrl_to_hide = f.name + 'Row'
            elif is_modprop_cell:
                ctrl_to_hide = f.name + 'Cell'
            elif getattr(f,'resource_type',None):
                ctrl_to_hide = f.name + 'Row'
            else:
                ctrl_to_hide = target
            if mode == 'required':
                _req_label = _jesc(_label(f))
                label_expr = (f.name + 'BindingField.getFieldLabel()' if is_helper
                              else f.name + 'Link' if getattr(f, 'resource_type', None)
                              else f.name + 'Label')
                vis_updates.append('        { boolean _v = (' + cond + ');'
                    + ' if (' + label_expr + ' != null) { ' + label_expr + '.setText(_v ? "' + _req_label + ' *" : "' + _req_label + '"); }'
                    + ' }')
            elif mode == 'enabled':
                vis_updates.append('        { boolean _v = (' + cond + ');'
                    + ' if (' + ctrl_to_hide + ' != null) { setEnabledRecursive(' + ctrl_to_hide + ', _v); }'
                    + ' }')
            else:
                vis_updates.append('        { boolean _v = (' + cond + ');'
                    + ' if (' + (f.name + 'BindingField.getFieldLabel()' if is_helper else f.name + 'Label') + ' != null) { ' + (f.name + 'BindingField.getFieldLabel()' if is_helper else f.name + 'Label') + '.setVisible(_v); if (' + (f.name + 'BindingField.getFieldLabel()' if is_helper else f.name + 'Label') + '.getLayoutData() instanceof org.eclipse.swt.layout.GridData) ((org.eclipse.swt.layout.GridData)' + (f.name + 'BindingField.getFieldLabel()' if is_helper else f.name + 'Label') + '.getLayoutData()).exclude = !_v; }'
                    + ' if (' + ctrl_to_hide + ' != null) { ((org.eclipse.swt.widgets.Control)' + ctrl_to_hide + ').setVisible(_v); ((org.eclipse.swt.widgets.Control)' + ctrl_to_hide + ').setEnabled(_v); if (((org.eclipse.swt.widgets.Control)' + ctrl_to_hide + ').getLayoutData() instanceof org.eclipse.swt.layout.GridData) ((org.eclipse.swt.layout.GridData)((org.eclipse.swt.widgets.Control)' + ctrl_to_hide + ').getLayoutData()).exclude = !_v; }'
                    + ' }')

        vis_method = ''
        vis_hook = ''
        vis_listener = ''
        if vis_updates:
            vis_body = '\n'.join(vis_updates)
            # layout refresh omitted (section API differs across BW versions)
            vis_method = ('\n\n    private void updateVisibility() {\n' + vis_body
                          + '\n        refreshLayout();\n    }'
                          + '\n\n    private void refreshLayout() {\n'
                          + '        if (parentComposite == null || parentComposite.isDisposed()) { return; }\n'
                          + '        org.eclipse.swt.widgets.Composite _c = parentComposite;\n'
                          + '        while (_c.getParent() instanceof org.eclipse.swt.widgets.Composite) { _c = (org.eclipse.swt.widgets.Composite) _c.getParent(); }\n'
                          + '        _c.layout(true, true);\n'
                          + '    }')
            vis_hook = '\n        updateVisibility();'
            for cw, kind in sorted(controller_widgets):
                if kind == 'selection':
                    vis_listener += ('\n        if (' + cw + ' != null) { ' + cw
                                     + '.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() { @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) { updateVisibility(); } }); }')
                else:
                    vis_listener += '\n        if (' + cw + ' != null) { ' + cw + '.addModifyListener(new org.eclipse.swt.events.ModifyListener() { @Override public void modifyText(org.eclipse.swt.events.ModifyEvent e) { updateVisibility(); } }); }'
                    vis_listener += '\n        if (' + cw + ' != null) { ' + cw + '.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() { @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) { updateVisibility(); } }); }'

        if any(getattr(f, 'enabled_when', None) for f in fields_in_group):
            needs_enable_helper = True
        if needs_enable_helper:
            extra_methods += ('\n\n    private static void setEnabledRecursive(org.eclipse.swt.widgets.Control _c, boolean _enabled) {\n'
                              '        if (_c == null || _c.isDisposed()) { return; }\n'
                              '        _c.setEnabled(_enabled);\n'
                              '        if (_c instanceof org.eclipse.swt.widgets.Composite) {\n'
                              '            for (org.eclipse.swt.widgets.Control _child : ((org.eclipse.swt.widgets.Composite) _c).getChildren()) { setEnabledRecursive(_child, _enabled); }\n'
                              '        }\n'
                              '    }')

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
                target = f"((org.eclipse.swt.widgets.Spinner){f.name}BindingField.getControls().get(0))"
                setter = "setSelection"
            elif f.type in ('boolean', 'bool'):
                target = f"((org.eclipse.swt.widgets.Button){f.name}BindingField.getControls().get(0))"
                setter = "setSelection"
            else:
                target = f"((org.eclipse.swt.widgets.Text){f.name}BindingField.getControls().get(0))"
                setter = "setText"
            target_literal = f"{_cap(lower)}Package.eINSTANCE.get{name}_{_cap(f.name)}()"
            lines = [
                f"        {ctrl}.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{",
                "            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {",
                f"                String _value = {ctrl}.getText();",
            ]
            for key, value in (vmap.get('values') or {}).items():
                if f.type in ('int', 'integer', 'short', 'long'):
                    model_value = f"Integer.valueOf({value})"
                elif f.type in ('boolean', 'bool'):
                    model_value = f"Boolean.valueOf({value})"
                else:
                    model_value = f'"{_jesc(str(value))}"'
                lines.append(f'                if ("{_jesc(str(key))}".equals(_value)) {{ {target}.{setter}({value}); getInput().eSet({target_literal}, {model_value}); }}')
            lines += ["            }", "        });"]
            field_binds.extend(lines)

        decls_s = "\n".join(field_decls) if field_decls else "    // no scalar fields"
        creates_s = "\n".join(field_creates) if field_creates else "        // no scalar fields"
        binds_s = ("\n".join(field_binds) if field_binds else "        // no bindings") + vis_hook + vis_listener
        section_label = sec_name if sec_name else "General"

        _write(section_dir / f"{class_name}.java", f"""package {section_pkg};

import com.tibco.bw.design.field.BWFieldFactory;
import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection;
import org.eclipse.ui.forms.widgets.FormToolkit;
import org.eclipse.swt.widgets.Composite;

import {pkg}.{lower}.{_cap(lower)}Package;

public class {class_name} extends AbstractBWSharedResourceSection {{

{decls_s}
    private org.eclipse.swt.widgets.Composite parentComposite;

    @Override
    public String getSectionHeaderLabel() {{
        return "{_jesc(section_label)}";
    }}

    @Override
    protected void createChildControl(FormToolkit toolkit, Composite parent) {{
        parentComposite = parent;
{creates_s}
    }}

    @Override
    protected void initBindings() {{
{binds_s}
    }}{vis_method}{extra_methods}
}}
""")

    # table sections for array-of-objects
    table_section_classes = []
    for af in array_fields:
        ts_name = f"{name}{_cap(af.name)}Section"
        table_section_classes.append(ts_name)
        item_class = name + _cap(af.name) + "Entry"
        cols = af.fields
        col_meta = {str(c.get('name')): c for c in (getattr(af, 'columns', None) or []) if isinstance(c, dict)}
        col_consts = []
        col_creates = []
        col_label_cases = []
        col_value_cases = []
        col_set_cases = []
        editor_creates = []
        for i, cf in enumerate(cols):
            meta = col_meta.get(cf.name, {})
            col_label = _jesc(str(meta.get('label') or _label(cf)))
            col_width = int(meta.get('width', 150) or 150)
            editor = str(meta.get('editor', 'text')).lower()
            col_consts.append(f'    private static final String COL_{_literal(cf.name)} = "{col_label}";')
            col_creates.append(f'''        org.eclipse.swt.widgets.TableColumn c{i} = new org.eclipse.swt.widgets.TableColumn(table, org.eclipse.swt.SWT.LEFT);
        c{i}.setText(COL_{_literal(cf.name)});
        c{i}.setWidth({col_width});''')
            getter = ("is" if cf.type in ("boolean", "bool") else "get") + _cap(cf.name)
            setter = "set" + _cap(cf.name)
            if cf.type in ("boolean", "bool"):
                col_label_cases.append(f'''                    if (columnIndex == {i}) return String.valueOf(item.{getter}());''')
            else:
                col_label_cases.append(f'''                    if (columnIndex == {i}) return item.{getter}() == null ? "" : String.valueOf(item.{getter}());''')
            if editor == 'checkbox':
                col_value_cases.append(f'''                    if (columnIndex == {i}) return Boolean.valueOf(item.{getter}());''')
                editor_creates.append(f'        editors[{i}] = new org.eclipse.jface.viewers.CheckboxCellEditor(table);')
            elif cf.type in ("boolean", "bool"):
                col_value_cases.append(f'''                    if (columnIndex == {i}) return Boolean.valueOf(item.{getter}());''')
            else:
                col_value_cases.append(f'''                    if (columnIndex == {i}) return item.{getter}() == null ? "" : String.valueOf(item.{getter}());''')
                editor_creates.append(f'        editors[{i}] = new org.eclipse.jface.viewers.TextCellEditor(table);')
            if cf.type in ("int","integer","short","long"):
                col_set_cases.append(f'''                    if (columnIndex == {i}) {{ try {{ item.{setter}(Integer.parseInt(value)); }} catch (Exception e) {{ item.{setter}(0); }} }}''')
            elif cf.type in ("boolean","bool"):
                col_set_cases.append(f'''                    if (columnIndex == {i}) item.{setter}(Boolean.parseBoolean(value));''')
            else:
                col_set_cases.append(f'''                    if (columnIndex == {i}) item.{setter}(value);''')
        cols_s = "\n".join(col_consts)
        col_create_s = "\n".join(col_creates)
        col_label_s = "\n".join(col_label_cases)
        col_get_s = "\n".join(col_value_cases)
        col_set_s = "\n".join(col_set_cases)
        editor_creates_s = "\n".join(editor_creates)
        ncols = len(cols)
        props_init = ", ".join(f'COL_{_literal(cf.name)}' for cf in cols)
        _write(section_dir / f"{ts_name}.java", f'''package {section_pkg};

import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceSection;
import org.eclipse.ui.forms.widgets.FormToolkit;
import org.eclipse.swt.widgets.Composite;
import org.eclipse.swt.widgets.Table;
import org.eclipse.jface.viewers.*;

import {pkg}.{lower}.{name};
import {pkg}.{lower}.{_cap(lower)}Factory;
import {pkg}.{lower}.{_cap(lower)}Package;
import {pkg}.{lower}.{item_class};

public class {ts_name} extends AbstractBWSharedResourceSection {{

{cols_s}
    private TableViewer viewer;

    @Override
    public String getSectionHeaderLabel() {{
        return "{_jesc(getattr(af, 'label', None) or _cap(af.name))}";
    }}

    @Override
    protected void createChildControl(FormToolkit toolkit, Composite parent) {{
        org.eclipse.swt.widgets.Composite container = toolkit.createComposite(parent);
        container.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.FILL, true, true));
        container.setLayout(new org.eclipse.swt.layout.GridLayout(2, false));

        Table table = toolkit.createTable(container, org.eclipse.swt.SWT.BORDER | org.eclipse.swt.SWT.FULL_SELECTION | org.eclipse.swt.SWT.MULTI);
        table.setHeaderVisible(true);
        table.setLinesVisible(true);
        org.eclipse.swt.layout.GridData gd = new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.FILL, true, true);
        gd.heightHint = 160;
        table.setLayoutData(gd);
{col_create_s}

        viewer = new TableViewer(table);
        viewer.setContentProvider(ArrayContentProvider.getInstance());
        viewer.setLabelProvider(new ITableLabelProvider() {{
            @Override public org.eclipse.swt.graphics.Image getColumnImage(Object element, int columnIndex) {{ return null; }}
            @Override public String getColumnText(Object element, int columnIndex) {{
                if (!(element instanceof {item_class})) return "";
                {item_class} item = ({item_class}) element;
{col_label_s}
                return "";
            }}
            @Override public void addListener(ILabelProviderListener listener) {{}}
            @Override public void dispose() {{}}
            @Override public boolean isLabelProperty(Object element, String property) {{ return true; }}
            @Override public void removeListener(ILabelProviderListener listener) {{}}
        }});

        final String[] props = new String[]{{ {props_init} }};
        viewer.setColumnProperties(props);
        org.eclipse.jface.viewers.CellEditor[] editors = new org.eclipse.jface.viewers.CellEditor[{ncols}];
{editor_creates_s}
        viewer.setCellEditors(editors);
        viewer.setCellModifier(new ICellModifier() {{
            @Override public boolean canModify(Object element, String property) {{ return !isReadOnly(); }}
            @Override public Object getValue(Object element, String property) {{
                if (!(element instanceof {item_class})) return "";
                {item_class} item = ({item_class}) element;
                for (int columnIndex = 0; columnIndex < props.length; columnIndex++) {{
                    if (!props[columnIndex].equals(property)) continue;
{col_get_s}
                }}
                return "";
            }}
            @Override public void modify(Object element, String property, Object value) {{
                Object target = element instanceof org.eclipse.swt.widgets.Item ? ((org.eclipse.swt.widgets.Item) element).getData() : element;
                if (!(target instanceof {item_class})) return;
                {item_class} item = ({item_class}) target;
                String s = value == null ? "" : String.valueOf(value);
                for (int columnIndex = 0; columnIndex < props.length; columnIndex++) {{
                    if (!props[columnIndex].equals(property)) continue;
                    final int idx = columnIndex;
                    final String val = s;
                    org.eclipse.emf.transaction.TransactionalEditingDomain domain = getTransactionalEditingDomain();
                    if (domain != null) {{
                        domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {{
                            @Override protected void doExecute() {{ applyColumn(item, idx, val); }}
                        }});
                    }} else {{
                        applyColumn(item, idx, val);
                    }}
                }}
                viewer.refresh(item, true);
            }}
        }});

        org.eclipse.swt.widgets.Composite buttons = toolkit.createComposite(container);
        buttons.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.TOP, false, false));
        buttons.setLayout(new org.eclipse.swt.layout.GridLayout(1, true));
        org.eclipse.swt.widgets.Button add = toolkit.createButton(buttons, "Add", org.eclipse.swt.SWT.PUSH);
        add.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.TOP, false, false));
        add.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{
            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{ addRow(); }}
        }});
        org.eclipse.swt.widgets.Button remove = toolkit.createButton(buttons, "Remove", org.eclipse.swt.SWT.PUSH);
        remove.setLayoutData(new org.eclipse.swt.layout.GridData(org.eclipse.swt.SWT.FILL, org.eclipse.swt.SWT.TOP, false, false));
        remove.addSelectionListener(new org.eclipse.swt.events.SelectionAdapter() {{
            @Override public void widgetSelected(org.eclipse.swt.events.SelectionEvent e) {{ removeSelected(); }}
        }});
    }}

    private void applyColumn({item_class} item, int columnIndex, String value) {{
{col_set_s}
    }}

    private void addRow() {{
        Object input = getInput();
        if (!(input instanceof {name})) return;
        final {name} model = ({name}) input;
        final {item_class} row = {_cap(lower)}Factory.eINSTANCE.create{item_class}();
        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getTransactionalEditingDomain();
        if (domain != null) {{
            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {{
                @Override protected void doExecute() {{ model.get{_cap(af.name)}().add(row); }}
            }});
        }} else {{
            model.get{_cap(af.name)}().add(row);
        }}
        viewer.refresh();
    }}

    private void removeSelected() {{
        Object input = getInput();
        if (!(input instanceof {name})) return;
        final {name} model = ({name}) input;
        org.eclipse.jface.viewers.IStructuredSelection sel = viewer.getStructuredSelection();
        if (sel == null || sel.isEmpty()) return;
        final java.util.List<?> selected = sel.toList();
        org.eclipse.emf.transaction.TransactionalEditingDomain domain = getTransactionalEditingDomain();
        if (domain != null) {{
            domain.getCommandStack().execute(new org.eclipse.emf.transaction.RecordingCommand(domain) {{
                @Override protected void doExecute() {{ model.get{_cap(af.name)}().removeAll(selected); }}
            }});
        }} else {{
            model.get{_cap(af.name)}().removeAll(selected);
        }}
        viewer.refresh();
    }}

    @Override
    protected void initBindings() {{
        Object input = getInput();
        if (input instanceof {name}) {{
            viewer.setInput((({name}) input).get{_cap(af.name)}());
        }}
    }}
}}
''')

    # page
    section_adds = []
    for sc in scalar_section_classes:
        section_adds.append(f"        addSectionControl(body, new {sc}());")
    for ts in table_section_classes:
        section_adds.append(f"        addSectionControl(body, new {ts}());")
    section_adds_s = "\n".join(section_adds)
    _write(section_dir / f"{name}Page.java", f'''package {section_pkg};

import org.eclipse.swt.widgets.Composite;
import org.eclipse.ui.forms.editor.FormEditor;
import com.tibco.bw.sharedresource.common.design.sr.AbstractBWSharedResourceFormPage;

public class {name}Page extends AbstractBWSharedResourceFormPage {{

    public {name}Page(FormEditor editor) {{
        super(editor, "{lower}.main", "{_jesc(r.display_name)}");
    }}

    @Override
    protected void addSections(Composite body) {{
{section_adds_s}
    }}

    @Override
    public String getSharedResourcePageHeader() {{
        return "{_jesc(r.display_name)}";
    }}
}}
''')

    # editor
    editor_class = f"{editor_pkg}.{name}Editor"
    _write(editor_dir / f"{name}Editor.java", f'''package {editor_pkg};

import org.eclipse.ui.PartInitException;
import com.tibco.bw.sharedresource.common.design.forms.AbstractSREditor;
import {section_pkg}.{name}Page;

public class {name}Editor extends AbstractSREditor {{

    @Override
    protected void addPages() {{
        try {{
            addPage(new {name}Page(this));
        }} catch (PartInitException e) {{
            throw new RuntimeException(e);
        }}
    }}
}}
''')

    _write(proj / "plugin.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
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
      <resourcetype resourceQName="{{{ns}}}{name}"></resourcetype>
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
''')
    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Design",
        f"Bundle-SymbolicName: {pkg}.design;singleton:=true",
        f"Bundle-Version: {d.palette.version}",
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
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               plugin.xml,\\n               icons/\\nsource.. = src/\\n")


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
    # copy icons from existing template if present? generate simple placeholders by reusing generator icons
    # Create minimal png icons by copying from the apiconnection example if available at runtime is not possible.
    # We'll generate via generator._generate_icons-like approach by writing a tiny valid PNG? Easier: copy from example in repo.
    for size in ("16", "48"):
        dest = proj / "icons" / f"obj{size}" / f"{lower}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        # try to reuse example icon if names match-ish else copy any existing
        src_icon = Path(__file__).resolve().parent.parent / "examples" / "sharedresource-apiconnection" / "design" / "icons" / f"obj{size}" / "apiconnection.png"
        if src_icon.exists():
            shutil.copyfile(src_icon, dest)
        else:
            # minimal 1x1 transparent png
            import base64, zlib, struct
            def _png(w,h):
                raw = b"".join(b"\x00" + b"\xff\x00\x00\xff"*w for _ in range(h))
                def chunk(t,d):
                    c=struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff); return c
                return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
            dest.write_bytes(_png(int(size), int(size)))

def _runtime_project(ws: Path, rm: RenderModel, r: SharedResource) -> None:
    d = rm.descriptor
    pkg = _pkg(d.palette.package, r)
    name = r.name
    lower = name.lower()
    ns = _ns(d, r)
    proj = ws / f"{pkg}.runtime"
    runtime_pkg = f"{pkg}.runtime"
    rdir = proj / "src" / runtime_pkg.replace(".", "/")
    iface = f"{name}Resource"
    impl = f"{name}ResourceImpl"
    factory = f"{name}ResourceFactory"

    # interface
    methods = []
    for fname, f in _flatten_fields(r.fields):
        methods.append(f"    {JAVA_TYPE[f.type]} get{_cap(fname)}();")
    _write(rdir / f"{iface}.java", f'''package {runtime_pkg};

public interface {iface} {{
{chr(10).join(methods)}
}}
''')

    # impl
    ctor_assigns = []
    getters = []
    fields_decl = []
    to_string_parts = []
    for fname, f in _flatten_fields(r.fields):
        jt = JAVA_TYPE[f.type]
        fields_decl.append(f"    private final {jt} {fname};")
        if f.type in ("string", "password"):
            dval = (f.default if getattr(f, "default", "") else "")
            ctor_assigns.append(f'        this.{fname} = string(config, "{fname}", "{dval}");')
        elif f.type in ("int","integer","short","long"):
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(f'        this.{fname} = integer(config, "{fname}", {dval});')
        elif f.type in ("boolean","bool"):
            dval = "true" if str(getattr(f, "default", "")).lower() == "true" else "false"
            ctor_assigns.append(f'        this.{fname} = bool(config, "{fname}", {dval});')
        elif f.type in ("float","double"):
            dval = (f.default if getattr(f, "default", "") else "0.0")
            ctor_assigns.append(f'        this.{fname} = decimal(config, "{fname}", {dval});')
        elif f.type == "decimal":
            dval = (f.default if getattr(f, "default", "") else "0")
            ctor_assigns.append(f'        this.{fname} = bd(config, "{fname}", "{dval}");')
        getters.append(f"    @Override public {jt} get{_cap(fname)}() {{ return {fname}; }}")
        if f.type != "password" and fname.lower() not in ("password","apikey","secret","token","authorization"):
            to_string_parts.append(f'{fname}=" + {fname} + "')
    to_string = f'"{name} [' + ', '.join(to_string_parts) + ']"' if to_string_parts else f'"{name}"'

    _write(rdir / f"{impl}.java", f'''package {runtime_pkg};

import java.util.Map;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;

public class {impl} implements {iface} {{

{chr(10).join(fields_decl)}

    public {impl}(SharedResourceContext context) {{
        Map<String, ?> config = context.getSharedResourceConfiguration();
{chr(10).join(ctor_assigns)}
    }}

    private static String string(Map<String, ?> config, String key, String fallback) {{
        Object value = config == null ? null : config.get(key);
        return value == null ? fallback : String.valueOf(value);
    }}
    private static int integer(Map<String, ?> config, String key, int fallback) {{
        try {{ return Integer.parseInt(string(config, key, String.valueOf(fallback))); }}
        catch (NumberFormatException e) {{ return fallback; }}
    }}
    private static boolean bool(Map<String, ?> config, String key, boolean fallback) {{
        Object value = config == null ? null : config.get(key);
        if (value == null) return fallback;
        return Boolean.parseBoolean(String.valueOf(value));
    }}
    private static double decimal(Map<String, ?> config, String key, double fallback) {{
        try {{ return Double.parseDouble(string(config, key, String.valueOf(fallback))); }}
        catch (NumberFormatException e) {{ return fallback; }}
    }}
    private static java.math.BigDecimal bd(Map<String, ?> config, String key) {{
        try {{ return new java.math.BigDecimal(string(config, key, "0")); }}
        catch (NumberFormatException e) {{ return java.math.BigDecimal.ZERO; }}
    }}

{chr(10).join(getters)}

    @Override
    public String toString() {{
        return {to_string};
    }}
}}
''')

    # factory
    _write(rdir / f"{factory}.java", f'''package {runtime_pkg};

import java.util.Dictionary;
import java.util.Hashtable;
import org.osgi.framework.BundleContext;
import org.osgi.framework.FrameworkUtil;
import org.osgi.framework.ServiceRegistration;
import com.tibco.bw.sharedresource.runtime.ResourceDependencyHandler;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceContext;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory;
import com.tibco.bw.sharedresource.runtime.configuration.SharedResourceLifeCycleFault;

public class {factory} implements SharedResourceFactory {{

    static final String RESOURCE_TYPE = "{{{ns}}}{name}";
    private ServiceRegistration<?> registration;

    @Override
    public String getName() {{ return "{name}"; }}

    @Override
    public ResourceDependencyHandler create(SharedResourceContext context) throws SharedResourceLifeCycleFault {{
        {iface} resource = new {impl}(context);
        BundleContext bundleContext = FrameworkUtil.getBundle({factory}.class).getBundleContext();
        Dictionary<String, Object> properties = new Hashtable<String, Object>();
        properties.put("resource.type", RESOURCE_TYPE);
        properties.put("resource.name", context.getSharedResourceName());
        registration = bundleContext.registerService({iface}.class.getName(), resource, properties);
        return context.getDependencyHandler();
    }}

    @Override public void start(SharedResourceContext context) throws SharedResourceLifeCycleFault {{ }}
    @Override public void stop(SharedResourceContext context) throws SharedResourceLifeCycleFault {{ }}
    @Override
    public ResourceDependencyHandler update(SharedResourceContext context) throws SharedResourceLifeCycleFault {{
        return context.getDependencyHandler();
    }}
    @Override
    public void delete(SharedResourceContext context) throws SharedResourceLifeCycleFault {{
        if (registration != null) {{
            registration.unregister();
            registration = null;
        }}
    }}
}}
''')

    _write(proj / "OSGI-INF" / f"{lower}factory.xml", f'''<?xml version="1.0" encoding="UTF-8"?>
<scr:component xmlns:scr="http://www.osgi.org/xmlns/scr/v1.1.0"
      name="bw.sharedresource.{lower}" configuration-policy="optional">
   <implementation class="{runtime_pkg}.{factory}"/>
   <service>
      <provide interface="com.tibco.bw.sharedresource.runtime.configuration.SharedResourceFactory"/>
   </service>
   <property name="resource.type" type="String" value="{{{ns}}}{name}"/>
</scr:component>
''')

    _manifest(proj / "META-INF" / "MANIFEST.MF", [
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        f"Bundle-Name: {r.display_name} Shared Resource Runtime",
        f"Bundle-SymbolicName: {pkg}.runtime",
        f"Bundle-Version: {d.palette.version}",
        f"Bundle-Vendor: {d.palette.provider}",
        "Bundle-RequiredExecutionEnvironment: JavaSE-17",
        f"Service-Component: OSGI-INF/{lower}factory.xml",
        f"Export-Package: {runtime_pkg};version=\"{d.palette.version}\"",
        "Import-Package: com.tibco.bw.sharedresource.runtime;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.configuration;version=\"[6.0.0,7.0.0)\",",
        " com.tibco.bw.sharedresource.runtime.exception;version=\"[6.0.0,7.0.0)\",",
        " org.osgi.framework;version=\"[1.8.0,2.0.0)\",",
        " org.osgi.service.component;version=\"[1.3.0,2.0.0)\"",
    ])
    _write(proj / "build.properties", "bin.includes = META-INF/,\\n               .\\n               OSGI-INF/\\nsource.. = src/\\n")


def generate_shared_resources(descriptor: Descriptor | RenderModel, workspace: Path) -> list[Path]:
    """Generate shared-resource projects into workspace. Returns created project dirs."""
    rm = as_render_model(descriptor)
    created: list[Path] = []
    for r in rm.shared_resources:
        _validate(r)
        _model_project(workspace, rm, r)
        _design_project(workspace, rm, r)
        _runtime_project(workspace, rm, r)
        pkg = _pkg(rm.palette.package, r)
        # features
        for suffix, label, plugins in [
            ("model.feature", f"{r.display_name} Model", [f"{pkg}.model"]),
            ("design.feature", f"{r.display_name} Design", [f"{pkg}.model", f"{pkg}.design"]),
            ("runtime.feature", f"{r.display_name} Runtime", [f"{pkg}.model", f"{pkg}.runtime"]),
        ]:
            proj = workspace / f"{pkg}.{suffix}"
            _feature(proj, f"{pkg}.{suffix}", label, rm.palette.version, rm.palette.provider, plugins)
            created.append(proj)
        for suffix in ("model", "design", "runtime"):
            created.append(workspace / f"{pkg}.{suffix}")
    return created
