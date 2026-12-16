#!/usr/bin/env python3
"""Build and install the API Connection shared resource into BW6/Studio.

Usage (from the PaletteKit repo root):
    python3 examples/sharedresource-apiconnection/build.py [--bw-home <BW_HOME>] [--no-install]
"""

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
sys.path.insert(0, str(REPO))

from palettekit.build import _bw_paths, _classpath, _run_p2  # noqa: E402

BASE = "com.acme.bw.sharedresource.apiconnection"
VERSION = "1.0.0"
MODEL = f"{BASE}.model"
DESIGN = f"{BASE}.design"
RUNTIME = f"{BASE}.runtime"
DESIGN_FEATURE = f"{DESIGN}.feature"
MODEL_FEATURE = f"{MODEL}.feature"


def jar(bundle: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        manifest = bundle / "META-INF" / "MANIFEST.MF"
        z.write(manifest, "META-INF/MANIFEST.MF")
        for path in sorted(bundle.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(bundle)
            if rel.parts[0] == "src" or rel.parts[:2] == ("META-INF", "MANIFEST.MF"):
                continue
            if rel.parts[0] == "bin":
                # Eclipse bundle layout: compiled classes live at the jar root.
                rel = Path(*rel.parts[1:])
            z.write(path, str(rel))


def feature(directory: Path, fid: str, label: str, plugins: list[tuple[str, str]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    entries = "\n".join(
        f'   <plugin id="{pid}" version="{ver}" download-size="0" install-size="0" unpack="false"/>'
        for pid, ver in plugins
    )
    (directory / "feature.xml").write_text(
        f'''<?xml version="1.0" encoding="UTF-8"?>
<feature id="{fid}" label="{label}" version="{VERSION}" provider-name="ACME Corp">
{entries}
</feature>
'''
    )


def compile_sources(javac: Path, classpath: str, dest: Path, sources: list[Path], dist: Path) -> None:
    """Run javac through an argument file.

    The full BW classpath is thousands of jars; on Windows it does not fit in a
    process command line (WinError 206), so pass the options in a file instead.
    """
    dist.mkdir(parents=True, exist_ok=True)
    argfile = dist / "javac.args"
    # Forward slashes: javac's argfile parser treats backslashes as escapes.
    tokens = ["-nowarn", "-cp", classpath.replace("\\", "/"), "-d", str(dest).replace("\\", "/"),
              *[str(s).replace("\\", "/") for s in sources]]
    argfile.write_text("\n".join(f'"{t}"' for t in tokens), encoding="utf-8")
    subprocess.run([str(javac), f"@{argfile}"], check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bw-home", default=os.environ.get("BW_HOME"),
                        help="BW6 installation (default: the BW_HOME environment variable)")
    parser.add_argument("--no-install", action="store_true")
    args = parser.parse_args()
    if not args.bw_home:
        parser.error("--bw-home is required (or set the BW_HOME environment variable)")
    bw_home = Path(args.bw_home)
    paths = _bw_paths(bw_home)
    javac = paths["javac"]
    classpath = os.pathsep.join(_classpath(bw_home))
    dist = ROOT / "build" / "dist"
    if dist.exists():
        shutil.rmtree(dist)

    model_bin, design_bin, runtime_bin = ROOT / "model" / "bin", ROOT / "design" / "bin", ROOT / "runtime" / "bin"
    for d in (model_bin, design_bin, runtime_bin):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    compile_sources(javac, classpath, model_bin,
                    sorted((ROOT / "model" / "src").rglob("*.java")), dist)
    compile_sources(javac, f"{classpath}{os.pathsep}{model_bin}", design_bin,
                    sorted((ROOT / "design" / "src").rglob("*.java")), dist)
    # The shared-resource runtime jar lives under system/shared on 6.13 and
    # under system/hotfix/shared on some earlier installs; try both.
    sr_candidates = [next((paths["bw"] / sub).glob("com.tibco.bw.sharedresource.runtime_*.jar"), None)
                     for sub in ("system/hotfix/shared", "system/shared")]
    sr_runtime = next((c for c in sr_candidates if c is not None), None)
    if sr_runtime is None:
        raise SystemExit("com.tibco.bw.sharedresource.runtime jar not found under BW_HOME")
    runtime_cp = f"{sr_runtime}{os.pathsep}{classpath}{os.pathsep}{model_bin}"
    compile_sources(javac, runtime_cp, runtime_bin,
                    sorted((ROOT / "runtime" / "src").rglob("*.java")), dist)

    design_plugins = dist / "design" / "plugins"
    runtime_plugins = dist / "runtime" / "plugins"
    jar(ROOT / "model", design_plugins / f"{MODEL}_{VERSION}.jar")
    jar(ROOT / "model", runtime_plugins / f"{MODEL}_{VERSION}.jar")
    jar(ROOT / "design", design_plugins / f"{DESIGN}_{VERSION}.jar")
    jar(ROOT / "runtime", runtime_plugins / f"{RUNTIME}_{VERSION}.jar")

    feature(dist / "design" / "features" / DESIGN_FEATURE, DESIGN_FEATURE, "API Connection Design",
            [(MODEL, VERSION), (DESIGN, VERSION)])
    feature(dist / "design" / "features" / MODEL_FEATURE, MODEL_FEATURE, "API Connection Model",
            [(MODEL, VERSION)])
    feature(dist / "runtime" / "features" / f"{RUNTIME}.feature", f"{RUNTIME}.feature",
            "API Connection Runtime", [(MODEL, VERSION), (RUNTIME, VERSION)])

    # publish p2
    launcher = next((paths["p2dir"] / "plugins").glob("org.eclipse.equinox.launcher_*.jar"))
    repo = (dist / "p2repos").resolve()
    repo.mkdir(parents=True, exist_ok=True)
    _run_p2([str(paths["java"]), "-jar", str(launcher),
             "-application", "org.eclipse.equinox.p2.publisher.FeaturesAndBundlesPublisher",
             "-source", str((dist / "design").resolve()),
             "-metadataRepository", f"file:{repo}", "-artifactRepository", f"file:{repo}",
             "-publishArtifacts", "-append"], "publish")

    # --no-install means assemble only: do not copy into BW_HOME, write the
    # .link file, or p2-install into Studio.
    palette = bw_home / "bw" / "palettes" / "apiconnection" / VERSION
    if not args.no_install:
        if palette.exists():
            shutil.rmtree(palette)
        (palette / "runtime" / "plugins").mkdir(parents=True)
        (palette / "runtime" / "features").mkdir(parents=True)
        (palette / "lib").mkdir(parents=True)
        for src in runtime_plugins.glob("*.jar"):
            shutil.copy2(src, palette / "runtime" / "plugins" / src.name)
        for src in (dist / "runtime" / "features").iterdir():
            shutil.copytree(src, palette / "runtime" / "features" / src.name)
        (palette / "lib" / "bwextension.ini").write_text(
            "product.name=API Connection\nproduct.version=1.0.0\nproduct.build=V1\n"
            "product.vendor=ACME Corp\nproduct.layout=bw\n"
        )
        ext = paths["bw"] / "ext" / "palettes"
        ext.mkdir(parents=True, exist_ok=True)
        (ext / f"{BASE}.link").write_text(
            f"name=API Connection\ntype=bw6\nlayout=bw6ext\nlocation=file:{palette}/\n"
        )
        dest = paths["studio"]
        cmd = [str(paths["java"]), "-jar", str(launcher),
               "-application", "org.eclipse.equinox.p2.director",
               "-destination", str(dest),
               "-metadataRepository", f"file:{repo},file:{dest}",
               "-artifactRepository", f"file:{repo},file:{dest}",
               "-installIU", f"{MODEL_FEATURE}.feature.group/{VERSION},{DESIGN_FEATURE}.feature.group/{VERSION}",
               "-profile", "TIBCOBusinessStudio-4.0",
               "-profileProperties", "org.eclipse.update.install.features=true",
               "-bundlepool", str(paths["touchpoint"]),
               "-shared", str(paths["bundlepool"]),
               "-tag", "API Connection Features Installation"]
        _run_p2(cmd, "install")

    if args.no_install:
        print(f"[api-connection] assembled only (--no-install): bundles and p2 repo under {dist}")
    else:
        print(f"[api-connection] palette at {palette}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
