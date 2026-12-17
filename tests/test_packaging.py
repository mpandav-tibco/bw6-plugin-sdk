"""Tests for ``palettekit package`` and ``palettekit install --package``.

The layout/manifest/determinism/tamper tests use a minimal fake ``dist``
tree and need no BW installation. One BW-dependent test builds
``examples/property-rules`` for real, packages it, and installs the package
(with ``--no-studio``) into a fake BW home.
"""

import hashlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from xml.etree import ElementTree as ET

from palettekit import __version__, cli
from palettekit import install as installmod
from palettekit.descriptor import load
from palettekit.packaging import create_package, extract_package
from tests.bwenv import bw_home

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "property-rules" / "palette.yaml"

BWEXTENSION = (
    "product.name=Property Rules\n"
    "product.version=1.0.0\n"
    "product.build=V1\n"
    "product.vendor=ACME Corp\n"
    "product.build.date=2026-01-01\n"
    "product.layout=bw\n"
)

DESIGN_IU = ("com.acme.bw.propertyrules.palette.propertyrules"
             ".design.feature.feature.group")
MODEL_IU = ("com.acme.bw.propertyrules.palette.propertyrules"
            ".model.feature.feature.group")
CONTENT_XML = (
    "<repository>"
    f"<unit id='{DESIGN_IU}' version='1.0.0.20260101'></unit>"
    f"<unit id='{MODEL_IU}' version='1.0.0.20260101'></unit>"
    "</repository>"
)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = cli.main(argv)
    return rc, out.getvalue(), err.getvalue()


def fake_bw_home(root: Path) -> Path:
    home = root / "tibco"
    (home / "bw" / "6.12" / "system").mkdir(parents=True)
    (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
    bindir = home / "tibcojre64" / "17" / "bin"
    bindir.mkdir(parents=True)
    (bindir / "java").write_text("")
    (bindir / "javac").write_text("")
    plugins = home / "tools" / "p2director" / "eclipse" / "plugins"
    plugins.mkdir(parents=True)
    (plugins / "org.eclipse.equinox.launcher_1.2.3.jar").write_text("")
    registry = (home / "eclipse-platform" / "bundlepool" / "1.0"
                / "org.eclipse.equinox.p2.engine" / "profileRegistry")
    (registry / "TIBCOBusinessStudio-4.0.profile").mkdir(parents=True)
    touch = (home / "eclipse-platform" / "bundlepool" / "1.0"
             / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
    touch.mkdir(parents=True)
    return home


def make_fake_out(root: Path, *, docs: bool = True) -> Path:
    """A minimal finished-build tree: ``<out>/dist/palette/1.0.0/...``."""
    descriptor = load(EXAMPLE)
    out = root / "build"
    palette = out / "dist" / "palette" / descriptor.palette.version
    (palette / "lib").mkdir(parents=True)
    (palette / "lib" / "bwextension.ini").write_text(BWEXTENSION)
    (palette / "runtime" / "plugins").mkdir(parents=True)
    (palette / "runtime" / "plugins" / "runtime.jar").write_bytes(b"runtime-jar")
    (palette / "runtime" / "features").mkdir()
    (palette / "design" / "plugins").mkdir(parents=True)
    (palette / "design" / "plugins" / "design.jar").write_bytes(b"design-jar")
    (palette / "p2repos" / "features").mkdir(parents=True)
    (palette / "p2repos" / "features" / "feature.jar").write_bytes(b"feature-jar")
    (palette / "p2repos" / "content.xml").write_text(CONTENT_XML)
    (palette / "palette.yaml").write_text(EXAMPLE.read_text())
    (palette / "README.md").write_text("# Property Rules\n")
    (palette / "hotfix" / "runtime" / "plugins").mkdir(parents=True)
    if docs:
        (palette / "doc").mkdir()
        (palette / "doc" / "index.html").write_text("<html>docs</html>\n")
    (out / "dist" / "build-manifest.json").write_text(json.dumps({
        "name": descriptor.palette.name,
        "version": descriptor.palette.version,
        "bwVersion": "6.12",
    }) + "\n")
    return out


def zip_entries(zip_path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(zip_path) as archive:
        return {name: archive.read(name) for name in archive.namelist()
                if not name.endswith("/")}


def parse_sums(text: str) -> dict[str, str]:
    result = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        digest, path = line.split(None, 1)
        result[path.strip()] = digest.strip()
    return result


def parse_properties(text: str) -> dict[str, str]:
    result = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        result[key.strip()] = value.strip()
    return result


def rewrite_zip(source: Path, target: Path, changes: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(target, "w") as dst:
        for name in src.namelist():
            data = changes.get(name, src.read(name) if not name.endswith("/") else b"")
            dst.writestr(name, data)
    return target


class PackageLayoutTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(EXAMPLE)

    def package(self, root: Path, **kwargs) -> tuple[Path, Path]:
        out = make_fake_out(root)
        zip_path = create_package(self.descriptor, out, **kwargs)
        return out, zip_path

    def test_missing_build_output_gives_install_hint(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "build"
            out.mkdir()
            with self.assertRaises(SystemExit) as ctx:
                create_package(self.descriptor, out)
        self.assertEqual(str(ctx.exception),
                         "build output not found; run 'palettekit build' first")

    def test_layout_manifest_and_sums(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _, zip_path = self.package(root)
            self.assertEqual(
                zip_path,
                root / "build" / "dist" / "package" / "PropertyRules-1.0.0.zip")
            self.assertTrue(zip_path.is_file())

            top = "PropertyRules-1.0.0"
            with zipfile.ZipFile(zip_path) as archive:
                names = archive.namelist()
                infos = {info.filename: info for info in archive.infolist()}
            self.assertEqual(names, sorted(names))
            self.assertTrue(all(name.startswith(top + "/") for name in names))

            entries = zip_entries(zip_path)
            expected = {
                f"{top}/lib/bwextension.ini",
                f"{top}/runtime/plugins/runtime.jar",
                f"{top}/design/plugins/design.jar",
                f"{top}/p2repos/content.xml",
                f"{top}/p2repos/features/feature.jar",
                f"{top}/doc/index.html",
                f"{top}/hotfix/runtime/plugins/",
                f"{top}/install/INSTALL.md",
                f"{top}/install/silent-install.win.properties",
                f"{top}/install/silent-install.unix.properties",
                f"{top}/install/release_build.xml",
                f"{top}/install/bom/comps.xml",
                f"{top}/install/bom/propertyrules_runtime.xml",
                f"{top}/install/bom/aliases.xml",
                f"{top}/install/bom/feature-config.xml",
                f"{top}/MANIFEST.json",
                f"{top}/SHA256SUMS",
            }
            self.assertTrue(expected.issubset(set(names)), sorted(expected - set(names)))

            for info in infos.values():
                self.assertEqual(info.date_time, (1980, 1, 1, 0, 0, 0))
                mode = (info.external_attr >> 16) & 0o777
                if info.filename.endswith("/"):
                    self.assertEqual(mode, 0o755, info.filename)
                else:
                    self.assertEqual(mode, 0o644, info.filename)

            manifest = json.loads(entries[f"{top}/MANIFEST.json"])
            self.assertEqual(manifest["name"], "PropertyRules")
            self.assertEqual(manifest["display_name"], "Property Rules")
            self.assertEqual(manifest["package"], "com.acme.bw.propertyrules")
            self.assertEqual(manifest["version"], "1.0.0")
            self.assertEqual(manifest["provider"], "ACME Corp")
            self.assertEqual(manifest["generator_version"], __version__)
            self.assertEqual(manifest["bw_versions_targeted"], ["6.12"])

            files = manifest["files"]
            rel_paths = [entry["path"] for entry in files]
            self.assertEqual(rel_paths, sorted(rel_paths))
            self.assertNotIn("MANIFEST.json", rel_paths)
            self.assertNotIn("SHA256SUMS", rel_paths)
            for entry in files:
                data = entries[f"{top}/{entry['path']}"]
                self.assertEqual(entry["size"], len(data), entry["path"])
                self.assertEqual(entry["sha256"],
                                 hashlib.sha256(data).hexdigest(), entry["path"])
            manifest_paths = {entry["path"] for entry in files}

            sums = parse_sums(entries[f"{top}/SHA256SUMS"].decode())
            self.assertEqual(set(sums), manifest_paths | {"MANIFEST.json"})
            for rel, digest in sums.items():
                self.assertEqual(digest,
                                 hashlib.sha256(entries[f"{top}/{rel}"]).hexdigest(), rel)

    def test_generated_install_files(self):
        with tempfile.TemporaryDirectory() as td:
            _, zip_path = self.package(Path(td))
            entries = zip_entries(zip_path)
            prefix = "PropertyRules-1.0.0/install"

            install_md = entries[f"{prefix}/INSTALL.md"].decode()
            self.assertIn("palettekit install", install_md)
            self.assertIn("--package", install_md)
            self.assertIn("bw/palettes/propertyrules/1.0.0", install_md)
            self.assertIn("com.acme.bw.propertyrules.propertyrules.link", install_md)
            self.assertIn("org.eclipse.equinox.p2.director", install_md)
            self.assertIn("<TIBCO_HOME>", install_md)
            self.assertIn("<STUDIO_HOME>", install_md)
            self.assertIn(f"{DESIGN_IU}/", install_md)

            win = parse_properties(
                entries[f"{prefix}/silent-install.win.properties"].decode())
            unix = parse_properties(
                entries[f"{prefix}/silent-install.unix.properties"].decode())
            for props in (win, unix):
                self.assertEqual(props["acceptLicense"], "true")
                self.assertEqual(props["environmentName"], "bw6")
                self.assertEqual(props["selectedProfiles"], "Typical")
                self.assertEqual(props["installationRoot"], props["configDirectoryRoot"])
            self.assertTrue(win["installationRoot"].startswith("C:"), win)
            self.assertTrue(unix["installationRoot"].startswith("/"), unix)

            release = entries[f"{prefix}/release_build.xml"].decode()
            ET.fromstring(release)
            for token in ("_RELEASE_VERSION_", "_BUILD_TAG_", "_BUILD_DATE_"):
                self.assertIn(token, release)
            self.assertIn("../lib/bwextension.ini", release)

            comps = ET.fromstring(entries[f"{prefix}/bom/comps.xml"])
            included = [el.get("file") for el in comps.iter("include")]
            self.assertEqual(included, ["propertyrules_runtime.xml"])

            aliases = ET.fromstring(entries[f"{prefix}/bom/aliases.xml"])
            alias_names = {el.get("name") for el in aliases.iter("alias")}
            self.assertEqual(alias_names, {"bldsrcdir", "ALL"})

            runtime = ET.fromstring(
                entries[f"{prefix}/bom/propertyrules_runtime.xml"])
            component = runtime.find("component")
            self.assertIsNotNone(component)
            self.assertEqual(component.get("name"), "propertyrules_runtime")
            file_el = component.find("file")
            self.assertIsNotNone(file_el)
            self.assertEqual(file_el.get("dest"), "lib/bwextension.ini")

            feature = ET.fromstring(entries[f"{prefix}/bom/feature-config.xml"])
            self.assertEqual(feature.tag, "TIBCOInstallerFeatures")
            product = feature.find("productDef")
            self.assertIsNotNone(product)
            self.assertEqual(product.get("version"), "1.0.0")
            joined = (install_md + release + win["installationRoot"]
                      + unix["installationRoot"])
            self.assertNotIn("@tibco.com", joined.lower())
            self.assertNotIn("svn.tibco", joined.lower())
            self.assertNotIn("java.sun.com", joined.lower())

    def test_deterministic_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _, first = self.package(root / "one")
            _, second = self.package(root / "two")
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_no_docs_excludes_doc_tree(self):
        with tempfile.TemporaryDirectory() as td:
            _, zip_path = self.package(Path(td), include_docs=False)
            names = [n for n in zip_entries(zip_path)
                     if "/doc/" in n or n.endswith("/doc/index.html")]
            self.assertEqual(names, [])

    def test_missing_doc_tree_is_not_required(self):
        with tempfile.TemporaryDirectory() as td:
            out = make_fake_out(Path(td), docs=False)
            zip_path = create_package(self.descriptor, out)
            self.assertTrue(zip_path.is_file())
            self.assertFalse(any("/doc/" in name for name in zip_entries(zip_path)))

    def test_cli_package_and_no_docs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_fake_out(root)
            rc, _out, _err = run_cli([
                "package", "-d", str(EXAMPLE), "-o", str(out), "--no-docs"])
            self.assertEqual(rc, 0)
            zip_path = out / "dist" / "package" / "PropertyRules-1.0.0.zip"
            self.assertTrue(zip_path.is_file())
            self.assertFalse(any("/doc/" in n for n in zip_entries(zip_path)))

    def test_cli_package_missing_build_output(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(SystemExit) as ctx:
                run_cli(["package", "-d", str(EXAMPLE), "-o", str(Path(td) / "build")])
            self.assertIn("build output not found; run 'palettekit build' first",
                          str(ctx.exception))


class PackageVerificationTest(unittest.TestCase):
    def setUp(self):
        self.descriptor = load(EXAMPLE)

    def make_package(self, root: Path) -> Path:
        out = make_fake_out(root)
        return create_package(self.descriptor, out)

    def test_valid_package_extracts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            extracted = extract_package(zip_path, root / "extracted")
            self.assertEqual(extracted, root / "extracted" / "PropertyRules-1.0.0")
            self.assertTrue((extracted / "lib" / "bwextension.ini").is_file())
            self.assertTrue((extracted / "install" / "INSTALL.md").is_file())

    def test_tampered_payload_is_rejected_before_extract(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            tampered = rewrite_zip(zip_path, root / "tampered.zip", {
                "PropertyRules-1.0.0/runtime/plugins/runtime.jar": b"evil-jar",
            })
            dest = root / "extracted"
            with self.assertRaises(SystemExit) as ctx:
                extract_package(tampered, dest)
            message = str(ctx.exception).lower()
            self.assertTrue("sha256" in message or "integrity" in message, message)
            self.assertFalse((dest / "PropertyRules-1.0.0").exists())

    def test_tampered_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            entries = zip_entries(zip_path)
            manifest = json.loads(entries["PropertyRules-1.0.0/MANIFEST.json"])
            manifest["display_name"] = "Forged Name"
            forged = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
            tampered = rewrite_zip(zip_path, root / "tampered.zip", {
                "PropertyRules-1.0.0/MANIFEST.json": forged,
            })
            with self.assertRaises(SystemExit):
                extract_package(tampered, root / "extracted")

    def test_tampered_sums_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            entries = zip_entries(zip_path)
            sums = entries["PropertyRules-1.0.0/SHA256SUMS"].decode()
            forged = sums.replace("lib/bwextension.ini", "lib/bwextension.ini", 1)
            lines = forged.splitlines()
            lines[0] = "0" * 64 + "  " + lines[0].split(None, 1)[1]
            tampered = rewrite_zip(zip_path, root / "tampered.zip", {
                "PropertyRules-1.0.0/SHA256SUMS": ("\n".join(lines) + "\n").encode(),
            })
            with self.assertRaises(SystemExit):
                extract_package(tampered, root / "extracted")

    def test_missing_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = root / "bad.zip"
            with zipfile.ZipFile(bad, "w") as archive:
                archive.writestr("PropertyRules-1.0.0/lib/bwextension.ini", BWEXTENSION)
            with self.assertRaises(SystemExit) as ctx:
                extract_package(bad, root / "extracted")
            self.assertIn("MANIFEST", str(ctx.exception))

    def test_zip_slip_and_absolute_paths_are_rejected(self):
        bad_names = [
            "../evil.txt",
            "PropertyRules-1.0.0/../../evil.txt",
            "/absolute/evil.txt",
            "C:/windows/evil.txt",
            "PropertyRules-1.0.0/..\\evil.txt",
        ]
        for bad_name in bad_names:
            with self.subTest(bad_name=bad_name), \
                    tempfile.TemporaryDirectory() as td:
                root = Path(td)
                bad = root / "bad.zip"
                with zipfile.ZipFile(bad, "w") as archive:
                    archive.writestr(bad_name, "evil")
                    archive.writestr("PropertyRules-1.0.0/MANIFEST.json", "{}")
                dest = root / "extracted"
                with self.assertRaises(SystemExit) as ctx:
                    extract_package(bad, dest)
                self.assertIn("unsafe", str(ctx.exception).lower())
                self.assertFalse((root / "evil.txt").exists())
                self.assertFalse((dest.parent / "evil.txt").exists())

    def test_install_package_no_studio_with_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            home = fake_bw_home(root / "fake")
            with redirect_stdout(io.StringIO()):
                installmod.install_package(
                    self.descriptor, home, zip_path, studio=False)
            dst = (home / "bw" / "palettes" / "propertyrules" / "1.0.0")
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), BWEXTENSION)
            self.assertTrue((dst / "p2repos" / "content.xml").is_file())
            link = (home / "bw" / "6.12" / "ext" / "palettes"
                    / "com.acme.bw.propertyrules.propertyrules.link")
            self.assertTrue(link.is_file())
            self.assertIn("name=Property Rules", link.read_text())
            report = json.loads(
                (home / "bw" / "palettes" / "propertyrules"
                 / "install-report.json").read_text())
            self.assertEqual(report["status"], "installed_no_studio")
            # Package metadata must not leak into the installed palette.
            self.assertFalse((dst / "install").exists())
            self.assertFalse((dst / "MANIFEST.json").exists())
            self.assertFalse((dst / "SHA256SUMS").exists())

    def test_install_package_without_descriptor_uses_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            home = fake_bw_home(root / "fake")
            with redirect_stdout(io.StringIO()):
                installmod.install_package(None, home, zip_path, studio=False)
            dst = (home / "bw" / "palettes" / "propertyrules" / "1.0.0")
            self.assertTrue((dst / "lib" / "bwextension.ini").is_file())

    def test_install_package_refuses_mismatched_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            home = fake_bw_home(root / "fake")
            other = load(ROOT / "examples" / "demo-tools" / "palette.yaml")
            with redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                installmod.install_package(
                    other, home, zip_path, studio=False)
            self.assertIn("does not match", str(ctx.exception))
            self.assertFalse(
                (home / "bw" / "palettes" / "propertyrules").exists())

    def test_cli_install_from_package_no_studio(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            zip_path = self.make_package(root)
            home = fake_bw_home(root / "fake")
            rc, _out, err = run_cli([
                "install", "--package", str(zip_path),
                "--bw-home", str(home), "--no-studio",
                "-d", str(root / "does-not-exist.yaml"),
            ])
            self.assertEqual(rc, 0, err)
            dst = (home / "bw" / "palettes" / "propertyrules" / "1.0.0")
            self.assertTrue((dst / "lib" / "bwextension.ini").is_file())

    def test_cli_install_without_package_is_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out = make_fake_out(root)
            home = fake_bw_home(root / "fake")
            rc, _out, err = run_cli([
                "install", "-d", str(EXAMPLE), "-o", str(out),
                "--bw-home", str(home), "--no-studio",
            ])
            self.assertEqual(rc, 0, err)
            dst = (home / "bw" / "palettes" / "propertyrules" / "1.0.0")
            self.assertEqual((dst / "lib" / "bwextension.ini").read_text(), BWEXTENSION)


BW_HOME = bw_home()


@unittest.skipUnless(BW_HOME, "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
class PackageRealBuildTest(unittest.TestCase):
    """Build examples/property-rules, package it, install the package."""

    def test_build_package_and_install_no_studio(self):
        from palettekit import build as buildmod

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "property-rules"
            shutil.copytree(ROOT / "examples" / "property-rules", source)
            descriptor = load(source / "palette.yaml")
            out = root / "build"
            buildmod.build(descriptor, BW_HOME, out, jobs=2)

            zip_path = create_package(descriptor, out, include_docs=False)
            self.assertTrue(zip_path.is_file())
            self.assertGreater(zip_path.stat().st_size, 0)
            entries = zip_entries(zip_path)
            self.assertIn(
                "PropertyRules-1.0.0/lib/bwextension.ini", entries)
            self.assertIn(
                "PropertyRules-1.0.0/p2repos/content.xml", entries)
            self.assertTrue(any(
                name.startswith("PropertyRules-1.0.0/runtime/plugins/")
                and name.endswith(".jar") for name in entries))

            home = fake_bw_home(root / "fake")
            with redirect_stdout(io.StringIO()):
                installmod.install_package(
                    descriptor, home, zip_path, studio=False)
            dst = (home / "bw" / "palettes" / "propertyrules" / "1.0.0")
            self.assertTrue((dst / "lib" / "bwextension.ini").is_file())
            self.assertTrue((dst / "p2repos" / "content.xml").is_file())
            link = (home / "bw" / "6.12" / "ext" / "palettes"
                    / "com.acme.bw.propertyrules.propertyrules.link")
            self.assertTrue(link.is_file())


class DesignFeatureXmlTest(unittest.TestCase):
    def test_lists_one_model_and_every_design_feature(self):
        from palettekit.packaging import _design_feature_xml

        descriptor = load(ROOT / "examples" / "multi-tools" / "palette.yaml")
        text = _design_feature_xml(descriptor, "prefix")
        self.assertIn(
            'uid="assembly_com_acme_bw_multitools_palette_multitools_model_feature"',
            text)
        for activity in descriptor.activities:
            self.assertIn(
                "uid=\"assembly_com_acme_bw_multitools_palette_multitools"
                f"_design_feature_{activity.name.lower()}\"", text)
        self.assertEqual(text.count("<assembly uid="), 3)


if __name__ == "__main__":
    unittest.main()
