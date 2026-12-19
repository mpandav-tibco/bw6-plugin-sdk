"""Create and verify single-file palette distribution packages.

``palettekit package`` turns a finished build (``dist/palette/<version>/``)
into one deterministic zip that beta testers can hand over as a single file.
Besides the palette payload exactly as ``palettekit install`` copies it, the
zip carries a small ``install/`` folder (manual steps, Universal Installer
style silent-install properties, BOM descriptors and an Ant release file)
plus ``MANIFEST.json``/``SHA256SUMS`` integrity data.

The generated Universal Installer files are generic equivalents of the
structure used by the TIBCO PDK packaging templates; they are not produced
by, or validated with, TIBCO's own packaging tools (see
``docs/support-matrix.md``).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from . import __version__, output
from .descriptor import Activity, Descriptor, Palette

_FIXED_DATE = (1980, 1, 1, 0, 0, 0)
_DRIVE_PREFIX = re.compile(r"^[A-Za-z]:")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_BW_VERSION_KEYS = (
    "bw_versions_targeted", "bwVersionsTargeted", "bw_versions", "bwVersions",
    "targetBwVersions", "bwVersion", "bw_version",
)


@dataclass
class _Entry:
    arcname: str
    source: Path | None = None
    data: bytes | None = None

    @property
    def is_dir(self) -> bool:
        return self.arcname.endswith("/")


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _sha256_data(data: bytes) -> tuple[str, int]:
    return hashlib.sha256(data).hexdigest(), len(data)


def _palette_dir(descriptor: Descriptor, out: Path) -> Path:
    palette_dir = out / "dist" / "palette" / descriptor.palette.version
    if not palette_dir.is_dir():
        raise SystemExit("build output not found; run 'palettekit build' first")
    return palette_dir


def _relative_files(palette_dir: Path, include_docs: bool) -> list[str]:
    rels = []
    for path in palette_dir.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(palette_dir).as_posix()
        if not include_docs and rel.split("/", 1)[0] == "doc":
            continue
        rels.append(rel)
    return sorted(rels)


def _relative_dirs(palette_dir: Path, include_docs: bool) -> list[str]:
    rels = []
    for path in palette_dir.rglob("*"):
        if not path.is_dir():
            continue
        rel = path.relative_to(palette_dir).as_posix()
        if not include_docs and rel.split("/", 1)[0] == "doc":
            continue
        rels.append(rel)
    return sorted(rels)


def _build_manifest_data(out: Path, palette_dir: Path) -> dict:
    candidates = []
    for path in (out / "dist" / "build-manifest.json",
                 palette_dir.parents[1] / "build-manifest.json"):
        if path.is_file() and path not in candidates:
            candidates.append(path)
    for path in candidates:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return {}


def _bw_versions_targeted(out: Path, palette_dir: Path) -> list[str]:
    data = _build_manifest_data(out, palette_dir)
    for key in _BW_VERSION_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        if isinstance(value, list):
            versions = [str(item).strip() for item in value if str(item).strip()]
            if versions:
                return versions
    return []


def _ini_value(palette_dir: Path, key: str) -> str:
    ini = palette_dir / "lib" / "bwextension.ini"
    if not ini.is_file():
        return ""
    for line in ini.read_text(errors="replace").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            return value.strip()
    return ""


def _palette_ius(descriptor: Descriptor, palette_dir: Path, versioned: bool) -> str:
    from .install import _p2_ius

    return _p2_ius(descriptor, None, versioned=versioned, palette_dir=palette_dir)


def _attr(value: object) -> str:
    return escape(str(value), {'"': "&quot;"})


def _silent_properties(installation_root: str) -> str:
    lines = [
        "# Universal Installer silent-install properties (generated template).",
        "# Edit the roots for your environment before use.",
        "acceptLicense=true",
        f"installationRoot={installation_root}",
        "environmentName=bw6",
        f"configDirectoryRoot={installation_root}",
        "useInstallProfile=true",
        "selectedProfiles=Typical",
        "",
    ]
    return "\n".join(lines)


def _aliases_xml() -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<aliases>\n"
        '  <alias name="bldsrcdir" value="env.bldsrcdir"/>\n'
        '  <alias name="ALL" value="win_x86_64,linux26gl23_x86_64,macosx_x86_64"/>\n'
        "</aliases>\n"
    )


def _runtime_bom_xml(name_lower: str) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<components>",
        f'  <component name="{_attr(name_lower)}_runtime" type="common">',
        '    <include file="aliases.xml"/>',
        '    <file src="${bldsrcdir}/lib/bwextension.ini"'
        ' dest="lib/bwextension.ini" perm="755" plat="${ALL}"/>',
        '    <dir src="${bldsrcdir}/runtime" dest="" plat="${ALL}"/>',
        '    <dir src="${bldsrcdir}/doc" dest="" plat="${ALL}"/>',
        '    <dir src="${bldsrcdir}/hotfix" dest="" plat="${ALL}"/>',
        "  </component>",
        "</components>",
        "",
    ]
    return "\n".join(lines)


def _comps_xml(name_lower: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<includes>\n"
        f'  <include file="{_attr(name_lower)}_runtime.xml"/>\n'
        "</includes>\n"
    )


def _feature_variables(descriptor: Descriptor, palette_dir: Path,
                       prefix: str, minimum_bw_version: str) -> list[tuple[str, str]]:
    palette = descriptor.palette
    name_lower = palette.name.lower()
    base = "${tibco.home.esc}/bw/palettes/" + name_lower + "/" + palette.version
    return [
        (f"{prefix}.minimum.bw.version", minimum_bw_version),
        (f"{prefix}.extension.palettes.home", base),
        (f"{prefix}.extension.palettes.runtime.home", base + "/runtime"),
        (f"{prefix}.extension.palettes.design.home", base + "/design"),
        (f"{prefix}.palette.full.name", palette.display_name),
        (f"{prefix}.palette.short.name", name_lower),
        (f"{prefix}.palette.package.name", palette.package),
        (f"{prefix}.palette.ius", _palette_ius(descriptor, palette_dir, False)),
        (f"{prefix}.palette.install.tag", f"{palette.display_name} Features Installation"),
        (f"{prefix}.palette.uninstall.tag",
         f"{palette.display_name} Features Uninstallation"),
    ]


def _link_properties(prefix: str) -> list[str]:
    pairs = (
        ("ext.palette.full.name", f"{prefix}.palette.full.name"),
        ("ext.palette.short.name", f"{prefix}.palette.short.name"),
        ("ext.palette.package.name", f"{prefix}.palette.package.name"),
        ("ext.palette.location", f"{prefix}.extension.palettes.home"),
    )
    return [
        f'      <postInstallActionProperty name="{name}" value="$L{{{variable}}}"/>'
        for name, variable in pairs
    ]


def _runtime_feature_xml(descriptor: Descriptor, prefix: str) -> str:
    palette = descriptor.palette
    lines = [
        f'  <installerFeature name="runtime" version="{_attr(palette.version)}"'
        f' parentNode="runtime-node" profileUID="runtime-profile">',
        "    <assemblyList>",
        f'      <assembly uid="product_{_attr(prefix)}_runtime"'
        f' overrideTargetDirectory="$L{{{prefix}.extension.palettes.home}}"'
        f' version="{_attr(palette.version)}"/>',
        "    </assemblyList>",
        '    <dependency description="BusinessWorks Runtime" type="feature"'
        ' uid="Runtime_BW" version="6.0.0"/>',
        '    <wizardAction sequence="post-selection"'
        ' class="com.tibco.installer.wizard.action.TIBCOCheckForInstallLoc">',
        '      <property productAcronym="BW"/>',
        f'      <property minimumVersion="$L{{{prefix}.minimum.bw.version}}"/>',
        '      <property vpdUID="BW_runtime"/>',
        '      <property showProgress="true"/>',
        "    </wizardAction>",
        '    <postInstallAction logLevel="debug" sequence="pre-install-ref"'
        ' taskFile="${tibco.BW.home}/scripts/build.xml"'
        f' description="{_attr(palette.display_name)} runtime - delete palette link"'
        ' target="delete-ext-palette-link">',
        *_link_properties(prefix),
        "    </postInstallAction>",
        '    <postInstallAction logLevel="debug" sequence="post-assembly-ref"'
        ' taskFile="${tibco.BW.home}/scripts/build.xml"'
        f' description="{_attr(palette.display_name)} runtime - create palette link"'
        ' target="create-ext-palette-link">',
        *_link_properties(prefix),
        "    </postInstallAction>",
        "  </installerFeature>",
        "",
    ]
    return "\n".join(lines)


def _design_feature_xml(descriptor: Descriptor, prefix: str) -> str:
    palette = descriptor.palette
    lower = palette.name.lower()
    version = _attr(palette.version)
    features = [f"{palette.package}.palette.{lower}.design.feature"]
    features += [f"{palette.package}.sharedresource.{r.name.lower()}.design.feature"
                 for r in descriptor.shared_resources]
    lines = [
        f'  <installerFeature name="design" version="{version}"'
        ' parentNode="design-node" profileUID="typical">',
        "    <assemblyList>",
    ]
    for feature in features:
        uid = "assembly_" + feature.replace(".", "_")
        lines.append(
            f'      <assembly uid="{_attr(uid)}"'
            f' overrideTargetDirectory="$L{{{prefix}.extension.palettes.design.home}}"'
            f' version="{version}"/>')
    lines += [
        "    </assemblyList>",
        '    <dependency description="BusinessWorks Design" type="feature"'
        ' uid="Design_BW" version="6.0.0"/>',
        '    <wizardAction sequence="post-selection"'
        ' class="com.tibco.installer.wizard.action.TIBCOCheckForInstallLoc">',
        '      <property productAcronym="BW"/>',
        f'      <property minimumVersion="$L{{{prefix}.minimum.bw.version}}"/>',
        '      <property vpdUID="BW_design"/>',
        '      <property showProgress="true"/>',
        "    </wizardAction>",
        '    <wizardAction sequence="post-selection"'
        ' class="com.tibco.installer.wizard.action.TIBCOCreateP2AssemblyList">',
        '      <property variableToSet="tibco.p2.assemblies"/>',
        "    </wizardAction>",
        '    <postInstallAction logLevel="debug" sequence="post-assembly-ref"'
        ' taskFile="${tibco.BW.home}/scripts/build.xml"'
        f' description="{_attr(palette.display_name)} design features"'
        ' target="install-ext-palette-design">',
        f'      <postInstallActionProperty name="ext.palette.short.name"'
        f' value="$L{{{prefix}.palette.short.name}}"/>',
        f'      <postInstallActionProperty name="ext.palette.package.name"'
        f' value="$L{{{prefix}.palette.package.name}}"/>',
        f'      <postInstallActionProperty name="ext.palette.location"'
        f' value="$L{{{prefix}.extension.palettes.home}}"/>',
        f'      <postInstallActionProperty name="ext.palette.install.ius"'
        f' value="$L{{{prefix}.palette.ius}}"/>',
        f'      <postInstallActionProperty name="ext.palette.install.tag"'
        f' value="$L{{{prefix}.palette.install.tag}}"/>',
        "    </postInstallAction>",
        '    <postInstallAction logLevel="debug" sequence="post-assembly-ref"'
        ' taskFile="${tibco.BW.home}/scripts/build.xml"'
        ' description="Refresh Studio runtime target" target="setup-bwthor-launch">',
        '      <postInstallActionProperty name="bw.home" value="${tibco.BW.home}"/>',
        '      <postInstallActionProperty name="bw.home.esc" value="${tibco.BW.home.esc}"/>',
        "    </postInstallAction>",
        "  </installerFeature>",
        "",
    ]
    return "\n".join(lines)


def _feature_config_xml(descriptor: Descriptor, palette_dir: Path,
                        bw_versions: list[str]) -> str:
    palette = descriptor.palette
    prefix = f"bwplugin{palette.name.lower()}"
    minimum_bw = bw_versions[0] if bw_versions else "6.0.0"
    variables = _feature_variables(descriptor, palette_dir, prefix, minimum_bw)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<TIBCOInstallerFeatures>",
        f'  <productDef name="{_attr(palette.display_name)}"'
        f' version="{_attr(palette.version)}" id="{_attr(prefix)}"'
        ' releaseType="base"'
        ' supportedPlatforms="win/x86_64,linux/x86_64,macosx/x86_64"'
        f' compatDisplayName="{_attr(palette.display_name)}"'
        f' compatType="{_attr(prefix)}"/>',
        '  <packagingProperties createp2installer="true"/>',
        "  <customVariables>",
    ]
    lines += [
        f'    <localVariable name="{_attr(name)}" value="{_attr(value)}"/>'
        for name, value in variables
    ]
    lines += [
        "  </customVariables>",
        '  <installProfile name="Runtime" uid="runtime-profile" description=""/>',
        '  <installProfile name="Typical" uid="typical"'
        ' description="Installs all components of the product" defaultSelected="true"/>',
        f'  <installerFeatureNode name="{_attr(palette.display_name)} Design"'
        ' nodeID="design-node" parentNode="root"/>',
        f'  <installerFeatureNode name="{_attr(palette.display_name)} Runtime"'
        ' nodeID="runtime-node" parentNode="root"/>',
        _runtime_feature_xml(descriptor, prefix),
        _design_feature_xml(descriptor, prefix),
        "</TIBCOInstallerFeatures>",
        "",
    ]
    return "\n".join(lines)


def _release_build_xml(descriptor: Descriptor, palette_dir: Path) -> str:
    version = _ini_value(palette_dir, "product.version") or descriptor.palette.version
    build = _ini_value(palette_dir, "product.build") or "V1"
    date = _ini_value(palette_dir, "product.build.date")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<project name="palettekit-release" default="main" basedir=".">',
        f'  <property name="_RELEASE_VERSION_" value="{_attr(version)}"/>',
        f'  <property name="_BUILD_TAG_" value="{_attr(build)}"/>',
        f'  <property name="_BUILD_DATE_" value="{_attr(date)}"/>',
        '  <target name="substitute">',
        '    <replaceregexp file="../lib/bwextension.ini"'
        ' match="_RELEASE_VERSION_" replace="${_RELEASE_VERSION_}"/>',
        '    <replaceregexp file="../lib/bwextension.ini"'
        ' match="_BUILD_TAG_" replace="${_BUILD_TAG_}"/>',
        '    <replaceregexp file="../lib/bwextension.ini"'
        ' match="_BUILD_DATE_" replace="${_BUILD_DATE_}"/>',
        "  </target>",
        '  <target name="main" depends="substitute">',
        "    <echo>Release tokens substituted in lib/bwextension.ini</echo>",
        "  </target>",
        "</project>",
        "",
    ]
    return "\n".join(lines)


def _install_md_intro(palette, version: str) -> list[str]:
    """Opening install instructions and the PaletteKit install commands."""
    return [
        f"# Installing {palette.display_name} {version}",
        "",
        "This package was created by `palettekit package`. Its payload is the",
        "palette distribution exactly as `palettekit install` copies it",
        "(`lib/bwextension.ini`, `runtime/`, `design/`, `p2repos/` and `doc/`",
        "when present), plus this `install/` folder and integrity data",
        "(`MANIFEST.json`, `SHA256SUMS`).",
        "",
        "## Option 1: install with PaletteKit (recommended)",
        "",
        "```bash",
        "palettekit install --package "
        f"{palette.name}-{version}.zip --bw-home <TIBCO_HOME>",
        "palettekit install --package "
        f"{palette.name}-{version}.zip --bw-home <TIBCO_HOME> --no-studio",
        "```",
        "",
        "The `--package` form verifies `MANIFEST.json`/`SHA256SUMS`, refuses a",
        "tampered or corrupted zip, extracts it to a temporary directory and",
        "then runs the normal install flow. No descriptor file is needed:",
        "the manifest carries the palette identity. `--no-studio` skips the",
        "Studio p2 steps described below.",
        "",
    ]


def _install_md_manual_copy(palette, palette_home: str) -> list[str]:
    """Manual install: verification, payload copy and palette link file."""
    lower = palette.name.lower()
    return [
        "## Option 2: install manually",
        "",
        "Verify the download first (from inside the extracted top folder):",
        "",
        "```bash",
        "sha256sum -c SHA256SUMS",
        "```",
        "",
        "1. Copy every payload entry of this folder except `install/`,",
        "   `MANIFEST.json` and `SHA256SUMS` to:",
        "",
        f"   `{palette_home}/`",
        "",
        "   (the contents of the top folder, so `lib/`, `runtime/`,",
        "   `design/`, `p2repos/` and `doc/` when present land directly",
        "   under that directory).",
        "",
        "2. Create the palette link file:",
        "",
        f"   `<TIBCO_HOME>/bw/<BW_VERSION>/ext/palettes/"
        f"{palette.package}.{lower}.link`",
        "",
        "   with this content (`<BW_VERSION>` is the installed BW version",
        "   directory, e.g. the one containing `system/`):",
        "",
        "   ```",
        f"   name={palette.display_name}",
        "   type=bw6",
        "   layout=bw6ext",
        f"   location=file:{palette_home}/",
        "   ```",
        "",
    ]


def _install_md_manual_studio(palette, palette_home: str, ius: str) -> list[str]:
    """Manual install: Studio p2 design-feature installation steps."""
    return [
        "3. Studio only (skip with `--no-studio`): install the design",
        "   features into Business Studio with the p2 director. If an older",
        "   version of this palette is already installed, uninstall its",
        "   feature groups first (`-uninstallIU` with the same IU ids);",
        "   `palettekit install` does that automatically.",
        "",
        "   ```bash",
        "   <TIBCO_HOME>/tibcojre64/17/bin/java \\",
        "     -jar <TIBCO_HOME>/tools/p2director/eclipse/plugins/"
        "org.eclipse.equinox.launcher_<version>.jar \\",
        "     -application org.eclipse.equinox.p2.director \\",
        "     -destination <STUDIO_HOME> \\",
        f"     -metadataRepository file:{palette_home}/p2repos/,file:<STUDIO_HOME>/ \\",
        f"     -artifactRepository file:{palette_home}/p2repos/,file:<STUDIO_HOME>/ \\",
        f"     -installIU {ius} \\",
        "     -profile <STUDIO_PROFILE> \\",
        '     -profileProperties org.eclipse.update.install.features=true \\',
        "     -bundlepool <TIBCO_HOME>/eclipse-platform/bundlepool/1.0/"
        "org.eclipse.equinox.p2.touchpoint.eclipse \\",
        "     -shared <TIBCO_HOME>/eclipse-platform/bundlepool/1.0 \\",
        f'     -tag "{palette.display_name} Features Installation"',
        "   ```",
        "",
        "   Placeholders: `<TIBCO_HOME>` is the BW installation root (the",
        "   directory containing `bw/`, `studio/`, `tools/` and",
        "   `tibcojre64/`); `<STUDIO_HOME>` is the Studio eclipse directory,",
        "   e.g. `<TIBCO_HOME>/studio/<studio-version>/eclipse`;",
        "   `<STUDIO_PROFILE>` is the Studio p2 profile name, e.g.",
        "   `TIBCOBusinessStudio-<major.minor>` under",
        "   `eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.engine/profileRegistry/`;",
        "   the launcher is the newest `org.eclipse.equinox.launcher_*.jar`",
        "   in the p2director plugins folder. The IU ids above are the",
        "   versioned design feature groups published in",
        "   `p2repos/content.xml`.",
        "",
    ]


def _install_md_manual_refresh() -> list[str]:
    """Manual install: target refresh, restart, uninstall and Universal Installer notes."""
    return [
        "4. Refresh Studio's runtime target (what `palettekit install`",
        "   runs automatically when the tooling is present):",
        "",
        "   ```bash",
        "   <TIBCO_HOME>/tibcojre64/17/bin/java \\",
        "     -cp <TIBCO_HOME>/tools/lib/antpackage.jar \\",
        "     org.apache.tools.ant.Main \\",
        "     -f <TIBCO_HOME>/bw/<BW_VERSION>/scripts/build.xml \\",
        "     setup-bwthor-launch",
        "   ```",
        "",
        "5. Restart Business Studio and check the palette drawer.",
        "",
        "To uninstall, use `palettekit uninstall` or remove the link file",
        "and the palette folder above and uninstall the same IUs with the",
        "p2 director (`-uninstallIU`).",
        "",
        "## Universal Installer files",
        "",
        "`install/silent-install.win.properties` and",
        "`install/silent-install.unix.properties` are generated templates",
        "for TIBCO Universal Installer style silent installs, and",
        "`install/bom/` holds the matching component descriptors. Adapt",
        "the installation roots to your environment before use.",
        "",
    ]


def _install_md(descriptor: Descriptor, palette_dir: Path) -> str:
    palette = descriptor.palette
    lower = palette.name.lower()
    version = palette.version
    ius = _palette_ius(descriptor, palette_dir, True) or _palette_ius(
        descriptor, palette_dir, False)
    palette_home = f"<TIBCO_HOME>/bw/palettes/{lower}/{version}"
    lines = [
        *_install_md_intro(palette, version),
        *_install_md_manual_copy(palette, palette_home),
        *_install_md_manual_studio(palette, palette_home, ius),
        *_install_md_manual_refresh(),
    ]
    return "\n".join(lines)


def _generated_files(descriptor: Descriptor, palette_dir: Path,
                     bw_versions: list[str]) -> dict[str, bytes]:
    palette = descriptor.palette
    lower = palette.name.lower()
    texts = {
        "install/INSTALL.md": _install_md(descriptor, palette_dir),
        "install/silent-install.win.properties": _silent_properties(
            "C:/Program Files/tibco/bw"),
        "install/silent-install.unix.properties": _silent_properties("/opt/tibco/bw"),
        "install/release_build.xml": _release_build_xml(descriptor, palette_dir),
        "install/bom/comps.xml": _comps_xml(lower),
        f"install/bom/{lower}_runtime.xml": _runtime_bom_xml(lower),
        "install/bom/aliases.xml": _aliases_xml(),
        "install/bom/feature-config.xml": _feature_config_xml(
            descriptor, palette_dir, bw_versions),
    }
    return {rel: text.encode("utf-8") for rel, text in texts.items()}


def _manifest_bytes(
    descriptor: Descriptor,
    out: Path,
    palette_dir: Path,
    records: list[tuple[str, str, int]],
    bw_versions: list[str],
) -> bytes:
    palette = descriptor.palette
    files = [
        {"path": path, "sha256": digest, "size": size}
        for path, digest, size in records
    ]
    manifest: dict[str, object] = {
        "name": palette.name,
        "display_name": palette.display_name,
        "displayName": palette.display_name,
        "package": palette.package,
        "namespace": palette.namespace,
        "version": palette.version,
        "provider": palette.provider,
        "bw_versions_targeted": bw_versions,
        "bwVersionsTargeted": bw_versions,
        "generator_version": __version__,
        "generatorVersion": __version__,
        "activities": [activity.name for activity in descriptor.activities],
        "files": files,
    }
    qualifier = _build_manifest_data(out, palette_dir).get("qualifier")
    if isinstance(qualifier, str) and qualifier:
        manifest["qualifier"] = qualifier
    return (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _zip_info(entry: _Entry) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(entry.arcname, date_time=_FIXED_DATE)
    info.create_system = 3
    info.compress_type = zipfile.ZIP_DEFLATED
    if entry.is_dir:
        info.external_attr = (0o40755 << 16) | 0x10
    else:
        info.external_attr = 0o100644 << 16
    info.extra = b""
    return info


def _write_zip(zip_path: Path, entries: list[_Entry]) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for entry in entries:
            info = _zip_info(entry)
            if entry.is_dir:
                archive.writestr(info, b"")
            elif entry.data is not None:
                archive.writestr(info, entry.data)
            elif entry.source is not None:
                with entry.source.open("rb") as src, \
                        archive.open(info, mode="w") as dst:
                    shutil.copyfileobj(src, dst)
            else:  # pragma: no cover - entries are always dir, data or source
                archive.writestr(info, b"")


def _check_payload_collisions(payload_rels: list[str], generated: dict[str, bytes]) -> None:
    reserved = {"MANIFEST.json", "SHA256SUMS"}
    for rel in payload_rels:
        if rel in generated or rel in reserved or rel.split("/", 1)[0] == "install":
            raise SystemExit(
                f"[palettekit] build output entry collides with package metadata: {rel}")


def _file_records(
    palette_dir: Path, payload_rels: list[str], generated: dict[str, bytes],
) -> list[tuple[str, str, int]]:
    records = []
    for rel in payload_rels:
        digest, size = _sha256_file(palette_dir / rel)
        records.append((rel, digest, size))
    for rel, data in generated.items():
        digest, size = _sha256_data(data)
        records.append((rel, digest, size))
    return sorted(records, key=lambda record: record[0])


def _sums_data(records: list[tuple[str, str, int]], manifest_data: bytes) -> bytes:
    digest, size = _sha256_data(manifest_data)
    sums_records = sorted(records + [("MANIFEST.json", digest, size)],
                          key=lambda record: record[0])
    return "".join(
        f"{entry_digest}  {rel}\n" for rel, entry_digest, _size in sums_records
    ).encode("utf-8")


def _package_entries(
    top: str, palette_dir: Path, payload_rels: list[str],
    generated: dict[str, bytes], include_docs: bool,
    manifest_data: bytes, sums_data: bytes,
) -> list[_Entry]:
    entries: list[_Entry] = [_Entry(f"{top}/")]
    entries += [_Entry(f"{top}/{rel}/")
                for rel in _relative_dirs(palette_dir, include_docs)]
    entries.append(_Entry(f"{top}/install/"))
    entries.append(_Entry(f"{top}/install/bom/"))
    entries += [_Entry(f"{top}/{rel}", source=palette_dir / rel) for rel in payload_rels]
    entries += [_Entry(f"{top}/{rel}", data=data) for rel, data in generated.items()]
    entries.append(_Entry(f"{top}/MANIFEST.json", data=manifest_data))
    entries.append(_Entry(f"{top}/SHA256SUMS", data=sums_data))
    entries.sort(key=lambda entry: entry.arcname)
    if len({entry.arcname for entry in entries}) != len(entries):
        raise SystemExit("[palettekit] duplicate entries while building the package")
    return entries


def create_package(
    descriptor: Descriptor, out: Path, include_docs: bool = True,
) -> Path:
    """Package a finished build into ``<out>/dist/package/<Name>-<version>.zip``."""
    palette_dir = _palette_dir(descriptor, out)
    palette = descriptor.palette
    top = f"{palette.name}-{palette.version}"
    payload_rels = _relative_files(palette_dir, include_docs)
    bw_versions = _bw_versions_targeted(out, palette_dir)
    generated = _generated_files(descriptor, palette_dir, bw_versions)
    _check_payload_collisions(payload_rels, generated)
    records = _file_records(palette_dir, payload_rels, generated)
    manifest_data = _manifest_bytes(descriptor, out, palette_dir, records, bw_versions)
    entries = _package_entries(
        top, palette_dir, payload_rels, generated, include_docs,
        manifest_data, _sums_data(records, manifest_data))
    zip_path = out / "dist" / "package" / f"{top}.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    _write_zip(zip_path, entries)
    output.info(f"package written to {zip_path} "
          f"({palette.name.lower()} {palette.version})")
    return zip_path


def _manifest_from_bytes(data: bytes) -> dict:
    try:
        manifest = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise SystemExit(
            f"[palettekit] package MANIFEST.json is not valid JSON: {exc}") from exc
    if not isinstance(manifest, dict):
        raise SystemExit("[palettekit] package MANIFEST.json must be a JSON object")
    return manifest


def load_package_manifest(top: Path) -> dict:
    """Read ``MANIFEST.json`` from an extracted package folder."""
    path = Path(top) / "MANIFEST.json"
    if not path.is_file():
        raise SystemExit(f"[palettekit] package MANIFEST.json is missing: {path}")
    return _manifest_from_bytes(path.read_bytes())


def _manifest_activity_names(manifest: dict) -> list[str]:
    names = []
    raw = manifest.get("activities")
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str) and item:
                names.append(item)
            elif isinstance(item, dict) and isinstance(item.get("name"), str):
                names.append(item["name"])
    return names


def descriptor_from_manifest(manifest: dict) -> Descriptor:
    """Rebuild the palette identity an install needs from ``MANIFEST.json``."""
    missing = [key for key in ("name", "package", "version")
               if not manifest.get(key)]
    if missing:
        raise SystemExit(
            "[palettekit] package MANIFEST.json is missing required field(s): "
            + ", ".join(missing))
    name = str(manifest["name"])
    display = str(manifest.get("display_name") or manifest.get("displayName") or name)
    namespace = str(manifest.get("namespace")
                    or f"http://ns.example.com/bw/palette/{name.lower()}")
    palette = Palette(
        name=name,
        display_name=display,
        package=str(manifest["package"]),
        namespace=namespace,
        version=str(manifest["version"]),
        provider=str(manifest.get("provider") or ""),
    )
    activities = [Activity(name=activity)
                  for activity in _manifest_activity_names(manifest)]
    return Descriptor(palette=palette, activities=activities)


def _entry_is_unsafe(info: zipfile.ZipInfo) -> tuple[bool, list[str]]:
    name = info.filename
    parts = [part for part in name.split("/") if part not in ("", ".")]
    mode = (info.external_attr >> 16) & 0xFFFF
    unsafe = bool(
        not name
        or name.startswith(("/", "\\"))
        or "\\" in name
        or _DRIVE_PREFIX.match(name) is not None
        or ".." in parts
        or (mode and stat.S_ISLNK(mode))
    )
    return unsafe, parts


def _validate_entry_names(infos: list[zipfile.ZipInfo]) -> str:
    tops: set[str] = set()
    for info in infos:
        unsafe, parts = _entry_is_unsafe(info)
        if unsafe:
            raise SystemExit(
                f"[palettekit] unsafe zip entry path in package: {info.filename!r}")
        if parts:
            tops.add(parts[0])
    if len(tops) != 1:
        raise SystemExit(
            "[palettekit] package must contain exactly one top-level folder")
    return next(iter(tops))


def _zip_file_map(
    infos: list[zipfile.ZipInfo], top: str,
) -> dict[str, zipfile.ZipInfo]:
    result = {}
    prefix = top + "/"
    for info in infos:
        rel = info.filename[len(prefix):] if info.filename.startswith(prefix) else ""
        if rel and not info.filename.endswith("/"):
            result[rel] = info
    return result


def _parse_sums(data: bytes) -> dict[str, str]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(
            "[palettekit] package integrity check failed: "
            f"SHA256SUMS is not UTF-8 text: {exc}") from exc
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not _SHA256_RE.match(parts[0]):
            raise SystemExit(
                "[palettekit] package integrity check failed: "
                f"malformed SHA256SUMS line: {line!r}")
        path = parts[1].strip().lstrip("*")
        if path in result:
            raise SystemExit(
                "[palettekit] package integrity check failed: "
                f"duplicate SHA256SUMS entry for {path}")
        result[path] = parts[0]
    return result


def _manifest_file_map(manifest: dict) -> dict[str, tuple[str, int]]:
    raw = manifest.get("files")
    if not isinstance(raw, list):
        raise SystemExit(
            "[palettekit] package integrity check failed: "
            "MANIFEST.json has no file list")
    result = {}
    for entry in raw:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str) \
                or not isinstance(entry.get("sha256"), str):
            raise SystemExit(
                "[palettekit] package integrity check failed: "
                "MANIFEST.json file list entry is malformed")
        path = entry["path"]
        digest = entry["sha256"]
        size = entry.get("size")
        if not _SHA256_RE.match(digest) or not isinstance(size, int):
            raise SystemExit(
                "[palettekit] package integrity check failed: "
                f"MANIFEST.json entry for {path} has a bad sha256/size")
        if path in result:
            raise SystemExit(
                "[palettekit] package integrity check failed: "
                f"duplicate MANIFEST.json entry for {path}")
        result[path] = (digest, size)
    return result


def _diff_summary(expected: set[str], actual: set[str]) -> str:
    parts = []
    missing = sorted(expected - actual)
    extra = sorted(actual - expected)
    if missing:
        parts.append("missing: " + ", ".join(missing[:5]))
    if extra:
        parts.append("unexpected: " + ", ".join(extra[:5]))
    return "; ".join(parts)


def _verify_contents(
    archive: zipfile.ZipFile,
    file_map: dict[str, zipfile.ZipInfo],
    manifest_files: dict[str, tuple[str, int]],
    sums: dict[str, str],
) -> None:
    expected_manifest = set(file_map) - {"MANIFEST.json", "SHA256SUMS"}
    if set(manifest_files) != expected_manifest:
        raise SystemExit(
            "[palettekit] package integrity check failed: "
            "MANIFEST.json file list does not match the zip contents ("
            + _diff_summary(expected_manifest, set(manifest_files)) + ")")
    expected_sums = set(file_map) - {"SHA256SUMS"}
    if set(sums) != expected_sums:
        raise SystemExit(
            "[palettekit] package integrity check failed: "
            "SHA256SUMS does not match the zip contents ("
            + _diff_summary(expected_sums, set(sums)) + ")")
    for rel in sorted(file_map):
        if rel == "SHA256SUMS":
            continue
        digest = hashlib.sha256()
        size = 0
        with archive.open(file_map[rel], mode="r") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
                size += len(chunk)
        actual = digest.hexdigest()
        if actual != sums[rel]:
            raise SystemExit(
                f"[palettekit] package integrity check failed: sha256 mismatch "
                f"for {rel} (package may have been tampered with or corrupted)")
        expected = manifest_files.get(rel)
        if expected is not None and (actual != expected[0] or size != expected[1]):
            raise SystemExit(
                f"[palettekit] package integrity check failed: sha256/size "
                f"mismatch for {rel} against MANIFEST.json "
                "(package may have been tampered with or corrupted)")


def _is_within(base: Path, target: Path) -> bool:
    resolved_base = base.resolve()
    resolved_target = target.resolve()
    return resolved_target == resolved_base or resolved_base in resolved_target.parents


def _extract_entries(
    archive: zipfile.ZipFile,
    infos: list[zipfile.ZipInfo],
    destination: Path,
) -> None:
    for info in infos:
        target = destination / info.filename
        if not _is_within(destination, target):
            raise SystemExit(
                f"[palettekit] unsafe zip entry path in package: {info.filename!r}")
        if info.filename.endswith("/"):
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info, mode="r") as src, target.open("wb") as dst:
            shutil.copyfileobj(src, dst)


def extract_package(zip_path: Path, destination: Path) -> Path:
    """Verify a package zip and extract it under ``destination``.

    Returns the extracted top folder. Raises ``SystemExit`` with a clear
    message when the zip is missing, unsafe (zip-slip/absolute paths), or
    fails the ``MANIFEST.json``/``SHA256SUMS`` integrity checks; nothing is
    extracted in those cases.
    """
    zip_path = Path(zip_path)
    destination = Path(destination)
    if not zip_path.is_file():
        raise SystemExit(f"[palettekit] package not found: {zip_path}")
    try:
        with zipfile.ZipFile(zip_path) as archive:
            infos = archive.infolist()
            top = _validate_entry_names(infos)
            file_map = _zip_file_map(infos, top)
            if "MANIFEST.json" not in file_map:
                raise SystemExit(
                    "[palettekit] package is missing MANIFEST.json; "
                    "refusing to install an unverifiable package")
            if "SHA256SUMS" not in file_map:
                raise SystemExit(
                    "[palettekit] package is missing SHA256SUMS; "
                    "refusing to install an unverifiable package")
            manifest = _manifest_from_bytes(archive.read(file_map["MANIFEST.json"]))
            sums = _parse_sums(archive.read(file_map["SHA256SUMS"]))
            _verify_contents(archive, file_map, _manifest_file_map(manifest), sums)
            _extract_entries(archive, infos, destination)
    except zipfile.BadZipFile as exc:
        raise SystemExit(
            f"[palettekit] package integrity check failed: not a readable "
            f"zip file ({zip_path}): {exc}") from exc
    return destination / top
