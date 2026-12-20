"""Install/uninstall helpers for BW6 palettes (p2 + filesystem)."""

from __future__ import annotations

import contextlib
import gzip
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import fsutil, output
from .bwinstall import studio_profile_name
from .descriptor import Descriptor


def _read_latest_profile_text(bw_home: Path) -> str:
    registry = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                / "org.eclipse.equinox.p2.engine" / "profileRegistry")
    profiles = sorted(registry.glob("*.profile/*.profile.gz"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    # Studio can exit mid-write and leave a truncated snapshot behind; fall
    # back to the newest snapshot that still decompresses instead of failing
    # every later install/uninstall with an EOFError.
    for profile in profiles:
        try:
            return gzip.open(profile, "rt", errors="ignore").read()
        except (OSError, EOFError):
            continue
    return ""


def _installed_iu_ids(bw_home: Path) -> set[str]:
    text = _read_latest_profile_text(bw_home)
    if not text:
        return set()
    ids = set(re.findall(r"<unit id='([^']+)'", text))
    ids |= set(re.findall(r"<iuProperties id='([^']+)'", text))
    ids |= set(re.findall(r'<(?:unit|iuProperties) id="([^"]+)"', text))
    return ids


def _installed_iu_versioned(bw_home: Path) -> set[str]:
    """Return installed IUs as 'id/version' strings when version is known."""
    text = _read_latest_profile_text(bw_home)
    if not text:
        return set()
    pairs = set(re.findall(r"<unit id='([^']+)' version='([^']+)'", text))
    pairs |= set(re.findall(r'<unit id="([^"]+)" version="([^"]+)"', text))
    return {f"{i}/{v}" for i, v in pairs}


def _install_report_path(descriptor: Descriptor, bw_home: Path) -> Path:
    return bw_home / "bw" / "palettes" / descriptor.palette.name.lower() / "install-report.json"


def _write_install_report(descriptor: Descriptor, bw_home: Path, palette_dst: Path, report: dict) -> None:
    payload = json.dumps(report, indent=2) + "\n"
    # Stable location (survives palette dir rollback)
    stable = _install_report_path(descriptor, bw_home)
    try:
        stable.parent.mkdir(parents=True, exist_ok=True)
        stable.write_text(payload)
    except OSError as exc:
        output.err(f"[palettekit] warning: could not write install report {stable}: {exc}")
    # Also copy into palette dst when present
    try:
        if palette_dst.exists():
            (palette_dst / "install-report.json").write_text(payload)
    except OSError as exc:
        report_path = palette_dst / "install-report.json"
        output.err(f"[palettekit] warning: could not write install report {report_path}: {exc}")


def _p2_content_path(
    descriptor: Descriptor, bw_home: Path | None, palette_dir: Path | None,
) -> Path | None:
    if palette_dir is not None:
        return palette_dir / "p2repos" / "content.xml"
    if bw_home is not None:
        return (bw_home / "bw" / "palettes" / descriptor.palette.name.lower()
                / descriptor.palette.version / "p2repos" / "content.xml")
    return None


def _p2_units_from_content(content: Path | None) -> list[tuple[str, str]]:
    if content is None or not content.is_file():
        return []
    text = content.read_text(errors="ignore")
    return re.findall(
        r"<unit id='([^']*design[^']*feature\.group)' version='([^']+)'", text)


def _unversioned_p2_ius(units: list[tuple[str, str]], bw_home: Path | None) -> str:
    installed = _installed_iu_ids(bw_home) if bw_home is not None else set()
    matched = [(uid, ver) for uid, ver in units if not installed or uid in installed]
    if not matched:
        return ""
    return ",".join(uid for uid, _ver in matched)


def _fallback_p2_ius(descriptor: Descriptor) -> str:
    package = descriptor.palette.package
    name = descriptor.palette.name.lower()
    ius = [f"{package}.palette.{name}.design.feature.feature.group"]
    ius += [f"{package}.sharedresource.{r.name.lower()}.design.feature.feature.group"
            for r in descriptor.shared_resources]
    return ",".join(ius)


def _p2_ius(descriptor: Descriptor, bw_home: Path | None = None, versioned: bool = True, palette_dir: Path | None = None) -> str:
    # Prefer the exact versions published in the palette repo: p2 cannot always
    # resolve an unversioned feature group when several builds are around.
    units = _p2_units_from_content(_p2_content_path(descriptor, bw_home, palette_dir))
    if not units:
        return _fallback_p2_ius(descriptor)
    if not versioned:
        return _unversioned_p2_ius(units, bw_home)
    return ",".join(f"{uid}/{ver}" for uid, ver in units)


def _p2_uninstall(descriptor: Descriptor, bw_home: Path, strict: bool = False) -> None:
    from .build import _bw_paths, _p2_launcher, _run_p2
    paths = _bw_paths(bw_home)
    launcher = _p2_launcher(paths)
    cmd = [
        str(paths["java"]),
        "-jar",
        str(launcher),
        "-application",
        "org.eclipse.equinox.p2.director",
        "-destination",
        str(paths["studio"]),
        "-uninstallIU",
        _p2_ius(descriptor, bw_home, versioned=False),
        "-profile",
        studio_profile_name(bw_home),
        "-profileProperties",
        "org.eclipse.update.install.features=true",
        "-bundlepool",
        str(paths["touchpoint"]),
        "-shared",
        str(paths["bundlepool"]),
        "-tag",
        f"{descriptor.palette.display_name} Features Uninstallation",
    ]
    prefix = f"{descriptor.palette.package}."
    installed = _installed_iu_ids(bw_home)
    targets = sorted(iu for iu in installed if iu.startswith(prefix))
    if not targets:
        output.info("no previous palette version installed")
        return
    cmd[cmd.index("-uninstallIU") + 1] = ",".join(targets)
    output.info("removing previous palette version from Studio")
    try:
        _run_p2(cmd, "uninstall")
    except subprocess.CalledProcessError:
        if strict:
            raise


def _remove_palette_folder_if_empty(folder: Path) -> None:
    """Drop ``bw/palettes/<name>/`` once its last version is gone.

    The folder still holds the install report that ``repair`` reads; that report
    describes the install that was just removed, so it goes with it. Another
    installed version keeps both the report and the folder.
    """
    if not folder.is_dir():
        return
    if any(child.name != "install-report.json" for child in folder.iterdir()):
        return
    with contextlib.suppress(OSError):
        fsutil.rmtree(folder)


def uninstall(descriptor: Descriptor, bw_home: Path, out: Path, studio: bool = True, purge: bool = False) -> None:
    from .build import _bw_paths
    paths = _bw_paths(bw_home)
    version = descriptor.palette.version
    palette_name = descriptor.palette.name.lower()
    package = descriptor.palette.package
    palette_dst = bw_home / "bw" / "palettes" / palette_name / version
    link = paths["bw"] / "ext" / "palettes" / f"{package}.{palette_name}.link"

    if studio:
        _p2_uninstall(descriptor, bw_home, strict=False)

    if link.exists():
        link.unlink()
        output.info(f"removed {link}")
    if purge and palette_dst.exists():
        fsutil.rmtree(palette_dst)
        output.info(f"removed {palette_dst}")
        _remove_palette_folder_if_empty(palette_dst.parent)


def _refresh_studio_launch(bw_home: Path) -> None:
    """Regenerate Studio's runtime target/launch files from the palette inventory."""
    from .build import _bw_paths
    paths = _bw_paths(bw_home)
    ant = bw_home / "tools" / "lib" / "antpackage.jar"
    build_xml = paths["bw"] / "scripts" / "build.xml"
    if not ant.exists() or not build_xml.exists():
        return
    output.info("refreshing Studio runtime target from palette inventory")
    subprocess.run(
        [
            str(paths["java"]),
            "-cp",
            str(ant),
            "org.apache.tools.ant.Main",
            "-f",
            str(build_xml),
            "setup-bwthor-launch",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )



def _discard_backups(backup_palette, backup_link) -> None:
    """Remove the ``.bak`` copies made before an install replaced the palette and link."""
    if backup_palette and backup_palette.exists():
        with contextlib.suppress(OSError):
            fsutil.rmtree(backup_palette)
    if backup_link and backup_link.exists():
        backup_link.unlink(missing_ok=True)


def _palette_link_content(descriptor: Descriptor, palette_dst: Path) -> str:
    return (
        f"name={descriptor.palette.display_name}\n"
        "type=bw6\n"
        "layout=bw6ext\n"
        f"location={Path(palette_dst).resolve().as_uri()}/\n"
    )


def _p2_install_command(
    paths: dict[str, Path],
    launcher: Path | None,
    dest: Path,
    repo: Path,
    ius: str,
    profile: str,
    tag: str,
) -> list[str]:
    repo_uris = f"{Path(repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}"
    return [
        str(paths["java"]),
        "-jar",
        str(launcher),
        "-application",
        "org.eclipse.equinox.p2.director",
        "-destination",
        str(dest),
        "-metadataRepository",
        repo_uris,
        "-artifactRepository",
        repo_uris,
        "-installIU",
        ius,
        "-profile",
        profile,
        "-profileProperties",
        "org.eclipse.update.install.features=true",
        "-bundlepool",
        str(paths["touchpoint"]),
        "-shared",
        str(paths["bundlepool"]),
        "-tag",
        tag,
    ]


def _install_preflight(
    descriptor: Descriptor,
    bw_home: Path,
    palette_src: Path,
    paths: dict[str, Path],
    studio: bool,
) -> tuple[Path | None, Path | None, str]:
    """Validate the Studio p2 inputs before anything is mutated."""
    if not studio:
        return None, None, ""
    from .build import _p2_launcher, _require_path
    _require_path(paths["java"], "bundled JRE java")
    launcher = _p2_launcher(paths)
    dest = paths["studio"]
    _require_path(dest, "Business Studio installation")
    repo = palette_src / "p2repos"
    if not repo.is_dir():
        raise SystemExit(f"[palettekit] missing p2 repository: {repo}")
    ius = _p2_ius(descriptor, bw_home, versioned=True, palette_dir=palette_src)
    if not ius:
        raise SystemExit("[palettekit] no installable feature IUs were resolved for this descriptor")
    return launcher, dest, ius


def _make_palette_backup(palette_dst: Path) -> Path | None:
    if not palette_dst.exists():
        return None
    backup_palette = palette_dst.with_name(palette_dst.name + ".bak")
    if backup_palette.exists():
        fsutil.rmtree(backup_palette)
    fsutil.replace_path(palette_dst, backup_palette)
    return backup_palette


def _replace_palette_dst(
    tmp_dst: Path, palette_dst: Path, backup_palette: Path | None,
) -> None:
    try:
        fsutil.replace_path(tmp_dst, palette_dst)
    except Exception:
        # Boundary: on replacement failure, restore the palette backup (when present) and re-raise.
        if backup_palette and backup_palette.exists() and not palette_dst.exists():
            fsutil.replace_path(backup_palette, palette_dst)
        raise
    finally:
        if tmp_dst.exists():
            fsutil.rmtree(tmp_dst)


def _copy_palette(palette_src: Path, palette_dst: Path) -> Path | None:
    palette_dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = palette_dst.with_name(palette_dst.name + ".tmp")
    if tmp_dst.exists():
        fsutil.rmtree(tmp_dst)
    shutil.copytree(palette_src, tmp_dst)
    backup_palette = _make_palette_backup(palette_dst)
    _replace_palette_dst(tmp_dst, palette_dst, backup_palette)
    output.info(f"palette copied to {palette_dst}")
    return backup_palette


def _backup_existing_link(link: Path) -> Path | None:
    if not link.exists():
        return None
    backup_link = link.with_suffix(".link.bak")
    backup_link.write_text(link.read_text())
    return backup_link


def _write_install_link(
    descriptor: Descriptor, paths: dict[str, Path], palette_dst: Path,
) -> tuple[Path, Path | None]:
    ext_dir = paths["bw"] / "ext" / "palettes"
    ext_dir.mkdir(parents=True, exist_ok=True)
    link = ext_dir / f"{descriptor.palette.package}.{descriptor.palette.name.lower()}.link"
    backup_link = _backup_existing_link(link)
    link_tmp = link.with_suffix(".link.tmp")
    link_tmp.write_text(_palette_link_content(descriptor, palette_dst))
    fsutil.replace_path(link_tmp, link)
    output.info(f"link file {link}")
    return link, backup_link


def _restore_link_file(link: Path, backup_link: Path | None) -> None:
    try:
        if backup_link and backup_link.exists():
            fsutil.replace_path(backup_link, link)
        elif link.exists():
            link.unlink()
    except OSError:
        # Best-effort rollback: the primary install failure is already reported.
        pass


def _restore_palette_file(palette_dst: Path, backup_palette: Path | None) -> None:
    try:
        if palette_dst.exists():
            fsutil.rmtree(palette_dst)
        if backup_palette and backup_palette.exists():
            fsutil.replace_path(backup_palette, palette_dst)
    except OSError:
        # Best-effort rollback: the primary install failure is already reported.
        pass


def _rollback_filesystem(
    link: Path,
    backup_link: Path | None,
    palette_dst: Path,
    backup_palette: Path | None,
) -> None:
    _restore_link_file(link, backup_link)
    _restore_palette_file(palette_dst, backup_palette)


def _initial_install_report(
    descriptor: Descriptor,
    bw_home: Path,
    palette_dst: Path,
    link: Path,
    studio: bool,
) -> dict[str, Any]:
    return {
        "palette": descriptor.palette.name,
        "version": descriptor.palette.version,
        "bw_home": str(bw_home),
        "palette_dst": str(palette_dst),
        "link": str(link),
        "studio": bool(studio),
        "status": "pending",
    }


@dataclass
class _PreviousP2State:
    pre_ius: list[str]
    pre_versioned: set[str]
    pre_palette_ius: list[str]
    pre_palette_ius_versioned: list[str]
    previous_ius: str
    previous_repo: Path | None


def _collect_previous_p2_state(
    descriptor: Descriptor,
    bw_home: Path,
    backup_palette: Path | None,
    report: dict[str, Any],
) -> _PreviousP2State:
    pre_ius = sorted(_installed_iu_ids(bw_home))
    pre_versioned = _installed_iu_versioned(bw_home)
    prefix = f"{descriptor.palette.package}."
    pre_palette_ius = [u for u in pre_ius if u.startswith(prefix)]
    pre_palette_ius_versioned = sorted([u for u in pre_versioned if u.startswith(prefix)])
    previous_ius = _p2_ius(descriptor, bw_home, versioned=False)
    previous_repo = (
        (backup_palette / "p2repos")
        if backup_palette and (backup_palette / "p2repos").is_dir()
        else None
    )
    report["previous_ius"] = previous_ius
    report["previous_repo"] = str(previous_repo) if previous_repo else None
    report["pre_ius_count"] = len(pre_ius)
    report["pre_palette_ius"] = pre_palette_ius
    report["pre_palette_ius_versioned"] = pre_palette_ius_versioned
    return _PreviousP2State(
        pre_ius=pre_ius,
        pre_versioned=pre_versioned,
        pre_palette_ius=pre_palette_ius,
        pre_palette_ius_versioned=pre_palette_ius_versioned,
        previous_ius=previous_ius,
        previous_repo=previous_repo,
    )


def _report_already_installed_if_present(
    descriptor: Descriptor,
    bw_home: Path,
    palette_dst: Path,
    backup_palette: Path | None,
    backup_link: Path | None,
    report: dict[str, Any],
    state: _PreviousP2State,
    ius: str,
) -> bool:
    # Idempotent: if target versioned IUs are already installed, skip p2 reinstall.
    target_ius = set(filter(None, (ius or "").split(",")))
    installed_target = {u for u in state.pre_versioned if u in target_ius}
    if not target_ius or installed_target != target_ius:
        return False
    output.info("target palette IUs already installed; skipping p2 install")
    report["status"] = "already_installed"
    report["post_ius_count"] = len(state.pre_ius)
    report["installed_ius_detected"] = state.pre_palette_ius
    report["post_palette_ius"] = state.pre_palette_ius
    report["post_palette_ius_versioned"] = state.pre_palette_ius_versioned
    _write_install_report(descriptor, bw_home, palette_dst, report)
    _discard_backups(backup_palette, backup_link)
    return True


def _run_p2_install(
    descriptor: Descriptor,
    bw_home: Path,
    paths: dict[str, Path],
    launcher: Path | None,
    dest: Path,
    repo: Path,
    ius: str,
    palette_dst: Path,
    report: dict[str, Any],
) -> None:
    from .build import _run_p2
    cmd = _p2_install_command(
        paths,
        launcher,
        dest,
        repo,
        ius,
        profile=studio_profile_name(bw_home),
        tag=f"{descriptor.palette.display_name} Features Installation",
    )
    output.info("installing design features into Studio via p2")
    report["installed_ius"] = ius
    _run_p2(cmd, "install")
    _refresh_studio_launch(bw_home)
    post_ius = sorted(_installed_iu_ids(bw_home))
    report["status"] = "installed"
    report["post_ius_count"] = len(post_ius)
    report["installed_ius_detected"] = [
        u for u in post_ius
        if u.startswith(f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.")
    ]
    report["post_palette_ius"] = report["installed_ius_detected"]
    _write_install_report(descriptor, bw_home, palette_dst, report)


def _attempt_p2_restore(
    descriptor: Descriptor,
    bw_home: Path,
    paths: dict[str, Path],
    launcher: Path | None,
    dest: Path,
    previous_repo: Path | None,
    previous_ius: str,
    report: dict[str, Any],
) -> None:
    """Best-effort: try to restore previous Studio p2 state if we had one."""
    if not previous_repo or not previous_ius:
        return
    from .build import _run_p2
    try:
        restore_cmd = _p2_install_command(
            paths,
            launcher,
            dest,
            previous_repo,
            previous_ius,
            profile=studio_profile_name(bw_home),
            tag=f"{descriptor.palette.display_name} Features Restore",
        )
        output.info("attempting to restore previous Studio features")
        _run_p2(restore_cmd, "restore")
        report["restore"] = "attempted_success"
    except Exception as rex:  # noqa: BLE001 - best-effort Studio restore in install rollback: report it, then re-raise the original failure
        report["restore"] = f"failed: {type(rex).__name__}: {rex}"
        output.info(f"WARNING: could not restore previous Studio features ({type(rex).__name__}: {rex}); "
              "Studio may need manual repair")
        output.info(f"repair hint: reinstall previous palette version or run p2 director with previous IUs: {previous_ius}")


def install(descriptor: Descriptor, bw_home: Path, out: Path, studio: bool = True,
            *, palette_src: Path | None = None) -> None:
    from .build import _bw_paths
    paths = _bw_paths(bw_home)
    version = descriptor.palette.version
    if palette_src is None:
        palette_src = out / "dist" / "palette" / version
    if not palette_src.exists():
        raise SystemExit("build output not found; run 'palettekit build' first")

    launcher, dest, ius = _install_preflight(descriptor, bw_home, palette_src, paths, studio)

    palette_dst = bw_home / "bw" / "palettes" / descriptor.palette.name.lower() / version
    backup_palette = _copy_palette(palette_src, palette_dst)
    link, backup_link = _write_install_link(descriptor, paths, palette_dst)
    report = _initial_install_report(descriptor, bw_home, palette_dst, link, studio)

    if not studio:
        _discard_backups(backup_palette, backup_link)
        report["status"] = "installed_no_studio"
        _write_install_report(descriptor, bw_home, palette_dst, report)
        output.info("skipped Studio p2 installation (--no-studio)")
        return

    # Use the installed copy for p2.
    repo = palette_dst / "p2repos"
    if dest is None:  # unreachable: the not-studio path returned above, so studio set dest
        raise SystemExit("[palettekit] Studio installation path is missing")

    # A feature group is not a singleton: p2 refuses to install a second
    # version next to an existing one, so remove the old version first.
    previous_repo: Path | None = None
    previous_ius = ""
    try:
        state = _collect_previous_p2_state(descriptor, bw_home, backup_palette, report)
        previous_repo = state.previous_repo
        previous_ius = state.previous_ius
        if _report_already_installed_if_present(
                descriptor, bw_home, palette_dst, backup_palette, backup_link, report, state, ius):
            return
        _p2_uninstall(descriptor, bw_home)
        _run_p2_install(descriptor, bw_home, paths, launcher, dest, repo, ius, palette_dst, report)
    except Exception as ex:
        report["status"] = "failed"
        report["error"] = str(ex)
        output.info("install failed; rolling back palette files/link")
        _rollback_filesystem(link, backup_link, palette_dst, backup_palette)
        _attempt_p2_restore(
            descriptor, bw_home, paths, launcher, dest, previous_repo, previous_ius, report)
        _write_install_report(descriptor, bw_home, palette_dst, report)
        raise

    _discard_backups(backup_palette, backup_link)
    output.info("restart Business Studio to see the palette")
    output.info("to run/debug an application with this palette, delete any existing "
          "Studio BWApplication run configuration (Run > Run Configurations) before the next "
          "run: it keeps the bundle list from when it was created and would miss the new "
          "runtime bundles ('Missing Constraint: Require-Capability com.tibco.bw.palette')")


def _check_descriptor_matches_manifest(descriptor: Descriptor, manifest: dict) -> None:
    checks = (
        ("name", descriptor.palette.name.lower(),
         str(manifest.get("name") or "").lower()),
        ("version", descriptor.palette.version, str(manifest.get("version") or "")),
        ("package", descriptor.palette.package, str(manifest.get("package") or "")),
    )
    mismatched = [label for label, expected, actual in checks if expected != actual]
    if mismatched:
        raise SystemExit(
            "[palettekit] package does not match the descriptor for "
            f"{descriptor.palette.name} {descriptor.palette.version} "
            f"(mismatched field(s): {', '.join(mismatched)}); "
            "pass the matching palette.yaml or none at all")


def install_package(
    descriptor: Descriptor | None, bw_home: Path, package_zip: Path,
    studio: bool = True,
) -> None:
    """Install a ``palettekit package`` zip through the normal install flow.

    The zip is verified (``MANIFEST.json``/``SHA256SUMS``, zip-slip safe)
    and extracted to a temporary directory, then :func:`install` runs on
    the extracted palette. A ``descriptor`` may be supplied (for example
    from ``-d``); it must match the package manifest. Without one, the
    palette identity is rebuilt from the manifest.
    """
    from .packaging import (
        descriptor_from_manifest,
        extract_package,
        load_package_manifest,
    )

    with tempfile.TemporaryDirectory(prefix="palettekit-package-") as td:
        top = extract_package(Path(package_zip), Path(td))
        manifest = load_package_manifest(top)
        if descriptor is None:
            effective = descriptor_from_manifest(manifest)
        else:
            _check_descriptor_matches_manifest(descriptor, manifest)
            effective = descriptor
        # Package metadata is not palette payload: the normal install flow
        # copies the whole source tree, so drop it from the temp extraction
        # and the installed palette matches a plain build install exactly.
        shutil.rmtree(top / "install", ignore_errors=True)
        (top / "MANIFEST.json").unlink(missing_ok=True)
        (top / "SHA256SUMS").unlink(missing_ok=True)
        install(effective, bw_home, Path(td), studio=studio, palette_src=top)


def _load_install_report(report_path: Path) -> dict[str, Any]:
    if not report_path.exists():
        return {}
    try:
        return json.loads(report_path.read_text())
    except (OSError, ValueError) as exc:  # ValueError covers JSONDecodeError and undecodable text
        return {"warning": f"could not parse install-report.json: {type(exc).__name__}: {exc}"}


def _find_repair_repo(palette_dst: Path, palette_src: Path) -> Path | None:
    if (palette_dst / "p2repos").is_dir():
        return palette_dst / "p2repos"
    if (palette_src / "p2repos").is_dir():
        return palette_src / "p2repos"
    return None


def _repair_expected_ius(
    descriptor: Descriptor,
    bw_home: Path,
    palette_dst: Path,
    palette_src: Path,
    repo: Path | None,
    report: dict[str, Any],
) -> str:
    if not repo or not repo.is_dir():
        return report.get("installed_ius", "")
    palette_dir = palette_dst if (palette_dst / "p2repos").is_dir() else palette_src
    try:
        return _p2_ius(descriptor, bw_home, versioned=True, palette_dir=palette_dir)
    except OSError:
        return report.get("installed_ius", "")  # fall back to the IUs recorded at install time


def _installed_palette_ius(
    bw_home: Path, prefix: str, studio: bool,
) -> tuple[list[str], list[str]]:
    if not studio:
        return [], []
    installed = sorted([u for u in _installed_iu_ids(bw_home) if u.startswith(prefix)])
    installed_versioned = sorted(
        [u for u in _installed_iu_versioned(bw_home) if u.startswith(prefix)])
    return installed, installed_versioned


def _repair_p2_ok(
    studio: bool, expected_ius: str, installed_versioned: list[str],
) -> bool:
    if not studio:
        return True
    expected_set = set(filter(None, (expected_ius or "").split(",")))
    # expected IUs are the feature groups we install; installed may include bundles/jars too.
    return bool(expected_set) and expected_set.issubset(set(installed_versioned))


def _copy_source_palette(palette_src: Path, palette_dst: Path) -> None:
    if palette_dst.exists():
        fsutil.rmtree(palette_dst)
    shutil.copytree(palette_src, palette_dst)


def _repair_filesystem(
    descriptor: Descriptor,
    palette_src: Path,
    palette_dst: Path,
    ext_dir: Path,
    link: Path,
    files_ok: bool,
    link_ok: bool,
    result: dict[str, Any],
) -> tuple[bool, bool]:
    """Repair filesystem/link if missing and source exists."""
    if files_ok and link_ok:
        return files_ok, link_ok
    if not palette_src.exists():
        return files_ok, link_ok
    output.info("repairing palette files/link")
    palette_dst.parent.mkdir(parents=True, exist_ok=True)
    if not files_ok:
        _copy_source_palette(palette_src, palette_dst)
        result["actions"].append("restored_palette_files")
    ext_dir.mkdir(parents=True, exist_ok=True)
    link.write_text(_palette_link_content(descriptor, palette_dst))
    result["actions"].append("restored_link")
    files_ok = palette_dst.exists()
    link_ok = link.exists()
    result["files_ok"] = files_ok
    result["link_ok"] = link_ok
    return files_ok, link_ok


def _reinstall_repair_p2(
    descriptor: Descriptor,
    bw_home: Path,
    paths: dict[str, Path],
    repo: Path,
    expected_ius: str,
    prefix: str,
    result: dict[str, Any],
) -> None:
    from .build import _p2_launcher, _require_path, _run_p2
    output.info("repairing Studio p2 installation")
    launcher = _p2_launcher(paths)
    dest = paths["studio"]
    _require_path(paths["java"], "bundled JRE java")
    _require_path(dest, "Business Studio installation")
    # uninstall existing palette IUs first (idempotent/safe)
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        _p2_uninstall(descriptor, bw_home)
    cmd = _p2_install_command(
        paths,
        launcher,
        dest,
        repo,
        expected_ius,
        profile=studio_profile_name(bw_home),
        tag=f"{descriptor.palette.display_name} Features Repair",
    )
    _run_p2(cmd, "repair-install")
    _refresh_studio_launch(bw_home)
    installed = sorted([u for u in _installed_iu_ids(bw_home) if u.startswith(prefix)])
    installed_versioned = sorted(
        [u for u in _installed_iu_versioned(bw_home) if u.startswith(prefix)])
    result["actions"].append("reinstalled_p2_ius")
    result["installed_palette_ius"] = installed
    result["installed_palette_ius_versioned"] = installed_versioned
    result["p2_ok"] = _repair_p2_ok(True, expected_ius, installed_versioned)


def _repair_p2(
    descriptor: Descriptor,
    bw_home: Path,
    paths: dict[str, Path],
    studio: bool,
    p2_ok: bool,
    expected_ius: str,
    repo: Path | None,
    prefix: str,
    result: dict[str, Any],
) -> None:
    """Repair p2, or record that manual repair is needed."""
    if not studio or p2_ok:
        return
    if not expected_ius or not repo or not repo.is_dir():
        result["status"] = "manual_repair_required"
        result["actions"].append("missing_repo_or_ius_for_p2_repair")
        result["hint"] = "Run 'palettekit build' then 'palettekit install' (or restore previous IUs from install-report.json)."
        return
    _reinstall_repair_p2(descriptor, bw_home, paths, repo, expected_ius, prefix, result)


def _finalize_repair_status(
    result: dict[str, Any], files_ok: bool, link_ok: bool,
) -> None:
    if not files_ok or not link_ok:
        result["status"] = "manual_repair_required"
        if "missing_source_dist" not in result["actions"]:
            result["actions"].append("missing_source_dist")
        result["hint"] = result.get("hint") or "Run 'palettekit build' to recreate dist, then 'palettekit repair' or 'palettekit install'."

    if result["status"] == "ok" and (
            not result["files_ok"] or not result["link_ok"] or not result["p2_ok"]):
        result["status"] = "manual_repair_required"


def repair(descriptor: Descriptor, bw_home: Path, out: Path, studio: bool = True) -> dict:
    """Inspect and repair a palette installation using install-report/state."""
    from .build import _bw_paths
    paths = _bw_paths(bw_home)
    version = descriptor.palette.version
    palette_name = descriptor.palette.name.lower()
    palette_dst = bw_home / "bw" / "palettes" / palette_name / version
    ext_dir = paths["bw"] / "ext" / "palettes"
    link = ext_dir / f"{descriptor.palette.package}.{palette_name}.link"
    report_path = _install_report_path(descriptor, bw_home)
    report = _load_install_report(report_path)

    palette_src = out / "dist" / "palette" / version
    repo = _find_repair_repo(palette_dst, palette_src)
    expected_ius = _repair_expected_ius(descriptor, bw_home, palette_dst, palette_src, repo, report)

    prefix = f"{descriptor.palette.package}."
    installed, installed_versioned = _installed_palette_ius(bw_home, prefix, studio)
    files_ok = palette_dst.exists()
    link_ok = link.exists()
    p2_ok = _repair_p2_ok(studio, expected_ius, installed_versioned)

    result: dict[str, Any] = {
        "status": "ok",
        "bw_home": str(bw_home),
        "palette_dst": str(palette_dst),
        "link": str(link),
        "files_ok": files_ok,
        "link_ok": link_ok,
        "p2_ok": p2_ok,
        "installed_palette_ius": installed,
        "installed_palette_ius_versioned": installed_versioned,
        "expected_ius": expected_ius,
        "report_path": str(report_path),
        "actions": [],
    }

    files_ok, link_ok = _repair_filesystem(
        descriptor, palette_src, palette_dst, ext_dir, link, files_ok, link_ok, result)
    _repair_p2(descriptor, bw_home, paths, studio, p2_ok, expected_ius, repo, prefix, result)
    _finalize_repair_status(result, files_ok, link_ok)

    # Persist report
    result["timestamp"] = datetime.now(timezone.utc).replace(tzinfo=None).isoformat() + "Z"
    report_out = dict(report)
    report_out["last_repair"] = result
    _write_install_report(descriptor, bw_home, palette_dst, report_out)
    output.info(f"repair status: {result['status']}")
    return result
