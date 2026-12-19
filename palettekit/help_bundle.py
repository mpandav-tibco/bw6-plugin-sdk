"""Generate the palette-level Studio help bundle.

One `<package>.palette.<name>.help` Eclipse bundle per palette holding
the docgen HTML pages plus the registrations that surface them in
Studio: an `org.eclipse.help.toc` and Eclipse contexts for the Eclipse
Help system, and a `com.tibco.bw.design.BWContextHelp` plugin (id =
the palette drawer's `productID`) so BW's process-editor help command
opens `defaultURL + "#cshid=<context id>"` in the BW Help view. See
docs/HELP-INTEGRATION.md for how the mechanism was found.

The BWContextHelp `defaultURL` base is the installed palette folder
(`<BW_HOME>/bw/palettes/<name>/<version>`), which is only known at
build time: generation writes PALETTE_DOC_URL_TOKEN in its place and
`build` substitutes the real file URL before packaging (see
`finalize_help_urls`); a leftover token fails workspace verification.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import output
from .descriptor import Descriptor
from .docgen import activity_page_name, render_docs, resource_page_name
from .render_model import RenderModel

PALETTE_DOC_URL_TOKEN = "@@BW_PALETTE_DOC_URL@@"

_FIXED_TOPIC_PAGES = (
    ("installation.html", "Installation"),
    ("getting-started.html", "Getting started"),
)
_TAIL_TOPIC_PAGES = (
    ("error-codes.html", "Error codes"),
    ("log-levels.html", "Log levels"),
    ("troubleshooting.html", "Troubleshooting"),
)
_BINARY_SUFFIXES = {".png", ".gif", ".jpg", ".jpeg", ".jar", ".class", ".zip", ".ico"}


def _full(descriptor: Descriptor | RenderModel) -> Descriptor:
    if isinstance(descriptor, RenderModel):
        return descriptor.descriptor
    return descriptor


def help_bundle_id(descriptor: Descriptor | RenderModel) -> str:
    palette = _full(descriptor).palette
    return f"{palette.package}.palette.{palette.name.lower()}.help"


def bw_product_id(descriptor: Descriptor | RenderModel) -> str:
    """The BWContextHelp plugin id; matches the palette drawer's productID."""
    return f"bw.{_full(descriptor).palette.name.lower()}.product"


def bw_context_id(descriptor: Descriptor | RenderModel, activity) -> str:
    """Context id BW computes for an activity (palette id + activity type id)."""
    lower = _full(descriptor).palette.name.lower()
    return f"bw.{lower}_bw.{lower}.{activity.name.lower()}"


def cshid_map(descriptor: Descriptor | RenderModel) -> dict[str, str]:
    """BW Help view fragment (`#cshid=...`, dots as underscores) -> page."""
    full = _full(descriptor)
    return {
        bw_context_id(full, a).replace(".", "_"): activity_page_name(a)
        for a in full.activities
    }


def cshid_script(descriptor: Descriptor | RenderModel) -> str:
    """Small redirect script mapping a `#cshid=` fragment to its page."""
    mapping = json.dumps(cshid_map(descriptor), sort_keys=True)
    return (
        "<script>\n"
        "(function () {\n"
        f"  var pages = {mapping};\n"
        "  var match = window.location.hash.match(/^#cshid=(.+)$/);\n"
        "  if (match && pages[match[1]]) { window.location.replace(pages[match[1]]); }\n"
        "}());\n"
        "</script>"
    )


def inject_cshid_redirect(html_text: str, descriptor: Descriptor | RenderModel) -> str:
    """Insert the cshid redirect script just before `</body>` (idempotent)."""
    script = cshid_script(descriptor)
    if "#cshid=" in html_text or "</body>" not in html_text:
        return html_text
    return html_text.replace("</body>", script + "\n</body>", 1)


def palette_doc_url(bw_home: Path, descriptor: Descriptor | RenderModel) -> str:
    """file URL of the installed palette folder holding doc/index.html."""
    palette = _full(descriptor).palette
    folder = Path(bw_home) / "bw" / "palettes" / palette.name.lower() / palette.version
    return "file://" + str(folder).replace("\\", "/")


def finalize_help_urls(workspace: Path, bw_home: Path,
                       descriptor: Descriptor | RenderModel) -> None:
    """Replace the palette-doc URL token in generated text files."""
    url = palette_doc_url(bw_home, _full(descriptor)).replace("&", "&amp;").replace('"', "&quot;")
    for path in sorted(workspace.rglob("*")):
        if not path.is_file() or path.suffix.lower() in _BINARY_SUFFIXES:
            continue
        text = path.read_text(errors="surrogateescape")
        if PALETTE_DOC_URL_TOKEN in text:
            path.write_text(text.replace(PALETTE_DOC_URL_TOKEN, url),
                            errors="surrogateescape", newline="\n")


def _xml_attr(value: object) -> str:
    return (str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def _xml_text(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _one_line(value: object) -> str:
    return " ".join(str(value).split())


def _qualified_version(version: str) -> str:
    parts = str(version).split(".")
    if len(parts) >= 4:
        return version
    return ".".join(parts + ["0"] * (3 - len(parts)) + ["qualifier"])


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _display_name(descriptor: Descriptor) -> str:
    palette = descriptor.palette
    return str(getattr(palette, "display_name", "") or palette.name)


def _manifest(bundle_id: str, version: str) -> str:
    return "\n".join([
        "Manifest-Version: 1.0",
        "Bundle-ManifestVersion: 2",
        "Bundle-Name: %pluginName",
        f"Bundle-SymbolicName: {bundle_id};singleton:=true",
        f"Bundle-Version: {version}",
        "Bundle-Localization: plugin",
        "Bundle-Vendor: %providerName",
        "Bundle-RequiredExecutionEnvironment: JavaSE-1.8",
        "Bundle-ActivationPolicy: lazy",
        "",
    ])


def _project_file(bundle_id: str) -> str:
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<projectDescription>
\t<name>{bundle_id}</name>
\t<comment></comment>
\t<projects>
\t</projects>
\t<buildSpec>
\t\t<buildCommand>
\t\t\t<name>org.eclipse.pde.ManifestBuilder</name>
\t\t\t<arguments>
\t\t\t</arguments>
\t\t</buildCommand>
\t\t<buildCommand>
\t\t\t<name>org.eclipse.pde.SchemaBuilder</name>
\t\t\t<arguments>
\t\t\t</arguments>
\t\t</buildCommand>
\t</buildSpec>
\t<natures>
\t\t<nature>org.eclipse.pde.PluginNature</nature>
\t</natures>
</projectDescription>
'''


def _classpath_file() -> str:
    return '''<?xml version="1.0" encoding="UTF-8"?>
<classpath>
\t<classpathentry kind="con" path="org.eclipse.jdt.launching.JRE_CONTAINER/org.eclipse.jdt.internal.debug.ui.launcher.StandardVMType/JavaSE-1.8">
\t\t<attributes>
\t\t\t<attribute name="module" value="true"/>
\t\t</attributes>
\t</classpathentry>
\t<classpathentry kind="con" path="org.eclipse.pde.core.requiredPlugins"/>
\t<classpathentry kind="output" path="bin"/>
</classpath>
'''


def _plugin_xml(descriptor: Descriptor) -> str:
    name = _xml_attr(_display_name(descriptor) + " Plugin")
    product = _xml_attr(bw_product_id(descriptor))
    default_url = _xml_attr(PALETTE_DOC_URL_TOKEN + "/doc/index.html")
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<?eclipse version="3.0"?>

<plugin>

   <extension
         point="org.eclipse.help.toc">
      <toc
            file="toc.xml"
            primary="true">
      </toc>
   </extension>

   <extension
         point="org.eclipse.help.contexts">
      <contexts
            file="contexts.xml">
      </contexts>
   </extension>

   <extension
         point="com.tibco.bw.design.BWContextHelp">
      <plugin
            defaultURL="{default_url}"
            id="{product}"
            name="{name}">
      </plugin>
   </extension>

</plugin>
'''


def _topic(label: str, href: str) -> str:
    return f'   <topic label="{_xml_attr(label)}" href="{_xml_attr(href)}"/>'


def _toc_xml(descriptor: Descriptor) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<?eclipse version="3.4"?>',
        f'<toc label="{_xml_attr(_display_name(descriptor) + " Help")}">',
        _topic(_display_name(descriptor) + " user guide", "index.html"),
    ]
    lines += [_topic(label, href) for href, label in _FIXED_TOPIC_PAGES]
    lines += [_topic(a.name, activity_page_name(a)) for a in descriptor.activities]
    lines += [_topic(str(getattr(r, "display_name", "") or r.name), resource_page_name(r))
              for r in descriptor.shared_resources]
    lines += [_topic(label, href) for href, label in _TAIL_TOPIC_PAGES]
    lines.append("</toc>")
    return "\n".join(lines) + "\n"


def _activity_context(activity) -> str:
    text = _one_line(getattr(activity, "description", "") or getattr(activity, "documentation", "")
                     or activity.name)
    return "\n".join([
        f'   <context id="activity.{_xml_attr(activity.name.lower())}"'
        f' title="{_xml_attr(activity.name)}">',
        f'      <description>{_xml_text(text)}</description>',
        f'      <topic href="{_xml_attr(activity_page_name(activity))}"'
        f' label="{_xml_attr(activity.name)}"/>',
        "   </context>",
    ])


def _resource_context(resource) -> str:
    label = str(getattr(resource, "display_name", "") or resource.name)
    return "\n".join([
        f'   <context id="resource.{_xml_attr(resource.name.lower())}"'
        f' title="{_xml_attr(label)}">',
        f'      <description>{_xml_text(label + " shared resource.")}</description>',
        f'      <topic href="{_xml_attr(resource_page_name(resource))}"'
        f' label="{_xml_attr(label)}"/>',
        "   </context>",
    ])


def _contexts_xml(descriptor: Descriptor) -> str:
    title = _xml_attr(_display_name(descriptor) + " user guide")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<?NLS TYPE="org.eclipse.help.contexts"?>',
        "<contexts>",
        f'   <context id="overview" title="{title}">',
        f'      <description>{_xml_text(_display_name(descriptor))} palette help.</description>',
        f'      <topic href="index.html" label="{title}"/>',
        "   </context>",
    ]
    lines += [_activity_context(a) for a in descriptor.activities]
    lines += [_resource_context(r) for r in descriptor.shared_resources]
    lines.append("</contexts>")
    return "\n".join(lines) + "\n"


def _build_properties() -> str:
    return "\n".join([
        "bin.includes = plugin.xml,\\",
        "               META-INF/,\\",
        "               toc.xml,\\",
        "               contexts.xml,\\",
        "               *.html,\\",
        "               style.css,\\",
        "               plugin.properties",
        "jre.compilation.profile = JavaSE-1.8",
        "",
    ])


def _plugin_properties(descriptor: Descriptor) -> str:
    palette = descriptor.palette

    def clean(value: object) -> str:
        return str(value).replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")

    return (f"pluginName = {clean(_display_name(descriptor))} Help\n"
            f"providerName = {clean(palette.provider)}\n")


def _design_features(workspace: Path) -> list[Path]:
    return sorted(
        p for p in workspace.iterdir()
        if p.is_dir() and ".design.feature" in p.name and ".sharedresource." not in p.name)


def _add_to_design_feature(workspace: Path, bundle_id: str, version: str) -> None:
    """Add the help bundle as a plugin of the first palette design feature.

    A workspace without a palette design feature (only from a mocked or
    custom render) gets a warning instead of a failure; `verify` reports
    a help bundle that no feature includes.
    """
    features = _design_features(workspace)
    if not features:
        output.info(f"WARNING: no palette design feature found; help bundle "
              f"{bundle_id} is not included in any feature")
        return
    feature_xml = features[0] / "feature.xml"
    text = feature_xml.read_text(encoding="utf-8")
    if f'id="{bundle_id}"' in text:
        return
    entry = (
        "   <plugin\n"
        f'         id="{_xml_attr(bundle_id)}"\n'
        '         download-size="0"\n'
        '         install-size="0"\n'
        f'         version="{_xml_attr(version)}"\n'
        '         unpack="false"/>\n'
    )
    if "</feature>" not in text:
        output.info(f"WARNING: design feature {feature_xml} has no </feature> "
              f"element; help bundle {bundle_id} was not added to it")
        return
    feature_xml.write_text(text.replace("</feature>", entry + "</feature>", 1),
                           encoding="utf-8", newline="\n")


def generate_help_bundle(descriptor: Descriptor | RenderModel, workspace: Path) -> Path:
    """Generate the help bundle project into workspace; return its directory."""
    full = _full(descriptor)
    bundle_id = help_bundle_id(full)
    version = _qualified_version(full.palette.version)
    project = Path(workspace) / bundle_id
    if project.exists():
        shutil.rmtree(project)
    project.mkdir(parents=True)

    _write(project / "META-INF" / "MANIFEST.MF", _manifest(bundle_id, version))
    _write(project / ".project", _project_file(bundle_id))
    _write(project / ".classpath", _classpath_file())
    _write(project / "plugin.xml", _plugin_xml(full))
    _write(project / "plugin.properties", _plugin_properties(full))
    _write(project / "toc.xml", _toc_xml(full))
    _write(project / "contexts.xml", _contexts_xml(full))
    _write(project / "build.properties", _build_properties())
    for name, content in sorted(render_docs(full).items()):
        if name == "index.html":
            content = inject_cshid_redirect(content, full)
        _write(project / name, content)
    _add_to_design_feature(workspace, bundle_id, version)
    return project
