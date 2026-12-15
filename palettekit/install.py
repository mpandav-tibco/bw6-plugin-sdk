"""Install/uninstall helpers for BW6 palettes (p2 + filesystem)."""

from __future__ import annotations

import contextlib
import gzip
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .bwinstall import studio_profile_name
from .descriptor import Descriptor


def _read_latest_profile_text(bw_home: Path) -> str:
    registry = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                / "org.eclipse.equinox.p2.engine" / "profileRegistry")
    profiles = sorted(registry.glob("*.profile/*.profile.gz"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    if not profiles:
        return ""
    try:
        return gzip.open(profiles[0], "rt", errors="ignore").read()
    except OSError:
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
        print(f"[palettekit] warning: could not write install report {stable}: {exc}",
              file=sys.stderr)
    # Also copy into palette dst when present
    try:
        if palette_dst.exists():
            (palette_dst / "install-report.json").write_text(payload)
    except OSError as exc:
        report_path = palette_dst / "install-report.json"
        print(f"[palettekit] warning: could not write install report {report_path}: {exc}",
              file=sys.stderr)


def _p2_ius(descriptor: Descriptor, bw_home: Path | None = None, versioned: bool = True, palette_dir: Path | None = None) -> str:
    # Prefer the exact versions published in the palette repo: p2 cannot always
    # resolve an unversioned feature group when several builds are around.
    content = None
    if palette_dir is not None:
        content = palette_dir / "p2repos" / "content.xml"
    elif bw_home is not None:
        content = (bw_home / "bw" / "palettes" / descriptor.palette.name.lower()
                   / descriptor.palette.version / "p2repos" / "content.xml")
    if content is not None and content.is_file():
        text = content.read_text(errors="ignore")
        units = re.findall(r"<unit id='([^']*(?:design|model)[^']*feature\.group)' version='([^']+)'", text)
        if units:
            if not versioned:
                installed = _installed_iu_ids(bw_home) if bw_home is not None else set()
                units = [(uid, ver) for uid, ver in units if not installed or uid in installed]
                if not units:
                    return ""
                return ",".join(uid for uid, _ver in units)
            return ",".join(f"{uid}/{ver}" for uid, ver in units)

    package = descriptor.palette.package
    name = descriptor.palette.name.lower()
    multi = len(descriptor.activities) > 1
    ius = []
    for activity in descriptor.activities:
        suffix = f".{activity.name.lower()}" if multi else ""
        ius.append(f"{package}.palette.{name}.design.feature{suffix}.feature.group")
        ius.append(f"{package}.palette.{name}.model.feature{suffix}.feature.group")
    return ",".join(ius)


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
        print("[palettekit] no previous palette version installed")
        return
    cmd[cmd.index("-uninstallIU") + 1] = ",".join(targets)
    print("[palettekit] removing previous palette version from Studio")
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
    shutil.rmtree(folder, ignore_errors=True)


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
        print(f"[palettekit] removed {link}")
    if purge and palette_dst.exists():
        shutil.rmtree(palette_dst)
        print(f"[palettekit] removed {palette_dst}")
        _remove_palette_folder_if_empty(palette_dst.parent)


def _refresh_studio_launch(bw_home: Path) -> None:
    """Regenerate Studio's runtime target/launch files from the palette inventory."""
    from .build import _bw_paths
    paths = _bw_paths(bw_home)
    ant = bw_home / "tools" / "lib" / "antpackage.jar"
    build_xml = paths["bw"] / "scripts" / "build.xml"
    if not ant.exists() or not build_xml.exists():
        return
    print("[palettekit] refreshing Studio runtime target from palette inventory")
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
        shutil.rmtree(backup_palette, ignore_errors=True)
    if backup_link and backup_link.exists():
        backup_link.unlink(missing_ok=True)

def install(descriptor: Descriptor, bw_home: Path, out: Path, studio: bool = True) -> None:
    from .build import _bw_paths, _p2_launcher, _require_path, _run_p2
    paths = _bw_paths(bw_home)
    version = descriptor.palette.version
    palette_name = descriptor.palette.name.lower()
    dist = out / "dist"
    palette_src = dist / "palette" / version
    if not palette_src.exists():
        raise SystemExit("build output not found; run 'palettekit build' first")

    # Preflight before mutating anything.
    if studio:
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
    else:
        launcher = None
        dest = None
        repo = None
        ius = ""

    palette_dst = bw_home / "bw" / "palettes" / palette_name / version
    palette_dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dst = palette_dst.with_name(palette_dst.name + ".tmp")
    if tmp_dst.exists():
        shutil.rmtree(tmp_dst)
    shutil.copytree(palette_src, tmp_dst)

    backup_palette = None
    if palette_dst.exists():
        backup_palette = palette_dst.with_name(palette_dst.name + ".bak")
        if backup_palette.exists():
            shutil.rmtree(backup_palette)
        palette_dst.replace(backup_palette)
    try:
        tmp_dst.replace(palette_dst)
    except Exception:
        if backup_palette and backup_palette.exists() and not palette_dst.exists():
            backup_palette.replace(palette_dst)
        raise
    finally:
        if tmp_dst.exists():
            shutil.rmtree(tmp_dst)
    print(f"[palettekit] palette copied to {palette_dst}")

    ext_dir = paths["bw"] / "ext" / "palettes"
    ext_dir.mkdir(parents=True, exist_ok=True)
    package = descriptor.palette.package
    link = ext_dir / f"{package}.{palette_name}.link"
    backup_link = None
    if link.exists():
        backup_link = link.with_suffix(".link.bak")
        backup_link.write_text(link.read_text())
    link_tmp = link.with_suffix(".link.tmp")
    link_tmp.write_text(
        f"name={descriptor.palette.display_name}\n"
        "type=bw6\n"
        "layout=bw6ext\n"
        f"location={Path(palette_dst).resolve().as_uri()}/\n"
    )
    link_tmp.replace(link)
    print(f"[palettekit] link file {link}")

    def _rollback_filesystem() -> None:
        try:
            if backup_link and backup_link.exists():
                backup_link.replace(link)
            elif link.exists():
                link.unlink()
        except OSError:
            # Best-effort rollback: the primary install failure is already reported.
            pass
        try:
            if palette_dst.exists():
                shutil.rmtree(palette_dst)
            if backup_palette and backup_palette.exists():
                backup_palette.replace(palette_dst)
        except OSError:
            # Best-effort rollback: the primary install failure is already reported.
            pass

    report = {
        "palette": descriptor.palette.name,
        "version": descriptor.palette.version,
        "bw_home": str(bw_home),
        "palette_dst": str(palette_dst),
        "link": str(link),
        "studio": bool(studio),
        "status": "pending",
    }

    if not studio:
        _discard_backups(backup_palette, backup_link)
        report["status"] = "installed_no_studio"
        _write_install_report(descriptor, bw_home, palette_dst, report)
        print("[palettekit] skipped Studio p2 installation (--no-studio)")
        return

    # Use the installed copy for p2.
    repo = palette_dst / "p2repos"
    if dest is None:  # unreachable: the not-studio path returned above, so studio set dest
        raise SystemExit("[palettekit] Studio installation path is missing")

    # A feature group is not a singleton: p2 refuses to install a second
    # version next to an existing one, so remove the old version first.
    try:
        pre_ius = sorted(_installed_iu_ids(bw_home))
        pre_versioned = _installed_iu_versioned(bw_home)
        prefix = f"{descriptor.palette.package}."
        pre_palette_ius = [u for u in pre_ius if u.startswith(prefix)]
        pre_palette_ius_versioned = sorted([u for u in pre_versioned if u.startswith(prefix)])
        previous_ius = _p2_ius(descriptor, bw_home, versioned=False)
        previous_repo = (backup_palette / "p2repos") if backup_palette and (backup_palette / "p2repos").is_dir() else None
        report["previous_ius"] = previous_ius
        report["previous_repo"] = str(previous_repo) if previous_repo else None
        report["pre_ius_count"] = len(pre_ius)
        report["pre_palette_ius"] = pre_palette_ius
        report["pre_palette_ius_versioned"] = pre_palette_ius_versioned
        # idempotent: if target versioned IUs are already installed, skip p2 reinstall
        target_ius = set(filter(None, (ius or "").split(",")))
        installed_target = {u for u in pre_versioned if u in target_ius}
        if target_ius and installed_target == target_ius:
            print("[palettekit] target palette IUs already installed; skipping p2 install")
            report["status"] = "already_installed"
            report["post_ius_count"] = len(pre_ius)
            report["installed_ius_detected"] = pre_palette_ius
            report["post_palette_ius"] = pre_palette_ius
            report["post_palette_ius_versioned"] = pre_palette_ius_versioned
            _write_install_report(descriptor, bw_home, palette_dst, report)
            _discard_backups(backup_palette, backup_link)
            return
        _p2_uninstall(descriptor, bw_home)
        cmd = [
            str(paths["java"]),
            "-jar",
            str(launcher),
            "-application",
            "org.eclipse.equinox.p2.director",
            "-destination",
            str(dest),
            "-metadataRepository",
            f"{Path(repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
            "-artifactRepository",
            f"{Path(repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
            "-installIU",
            ius,
            "-profile",
            studio_profile_name(bw_home),
            "-profileProperties",
            "org.eclipse.update.install.features=true",
            "-bundlepool",
            str(paths["touchpoint"]),
            "-shared",
            str(paths["bundlepool"]),
            "-tag",
            f"{descriptor.palette.display_name} Features Installation",
        ]
        print("[palettekit] installing design features into Studio via p2")
        report["installed_ius"] = ius
        _run_p2(cmd, "install")
        _refresh_studio_launch(bw_home)
        post_ius = sorted(_installed_iu_ids(bw_home))
        report["status"] = "installed"
        report["post_ius_count"] = len(post_ius)
        report["installed_ius_detected"] = [u for u in post_ius if u.startswith(f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.")]
        report["post_palette_ius"] = report["installed_ius_detected"]
        _write_install_report(descriptor, bw_home, palette_dst, report)
    except Exception as ex:
        report["status"] = "failed"
        report["error"] = str(ex)
        print("[palettekit] install failed; rolling back palette files/link")
        _rollback_filesystem()
        # Best-effort: try to restore previous Studio p2 state if we had one.
        if previous_repo and previous_ius:
            if previous_repo is None:  # unreachable: checked by the enclosing if
                raise SystemExit("[palettekit] previous palette repository is missing") from None
            try:
                restore_cmd = [
                    str(paths["java"]), "-jar", str(launcher),
                    "-application", "org.eclipse.equinox.p2.director",
                    "-destination", str(dest),
                    "-metadataRepository", f"{Path(previous_repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
                    "-artifactRepository", f"{Path(previous_repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
                    "-installIU", previous_ius,
                    "-profile", studio_profile_name(bw_home),
                    "-profileProperties", "org.eclipse.update.install.features=true",
                    "-bundlepool", str(paths["touchpoint"]),
                    "-shared", str(paths["bundlepool"]),
                    "-tag", f"{descriptor.palette.display_name} Features Restore",
                ]
                print("[palettekit] attempting to restore previous Studio features")
                _run_p2(restore_cmd, "restore")
                report["restore"] = "attempted_success"
            except Exception as rex:  # noqa: BLE001 - best-effort Studio restore in install rollback: report it, then re-raise the original failure
                report["restore"] = f"failed: {type(rex).__name__}: {rex}"
                print(f"[palettekit] WARNING: could not restore previous Studio features ({type(rex).__name__}: {rex}); "
                      "Studio may need manual repair")
                print(f"[palettekit] repair hint: reinstall previous palette version or run p2 director with previous IUs: {previous_ius}")
        _write_install_report(descriptor, bw_home, palette_dst, report)
        raise

    _discard_backups(backup_palette, backup_link)
    print("[palettekit] restart Business Studio to see the palette")


def repair(descriptor: Descriptor, bw_home: Path, out: Path, studio: bool = True) -> dict:
    """Inspect and repair a palette installation using install-report/state."""
    from .build import _bw_paths, _p2_launcher, _require_path, _run_p2
    paths = _bw_paths(bw_home)
    version = descriptor.palette.version
    palette_name = descriptor.palette.name.lower()
    palette_dst = bw_home / "bw" / "palettes" / palette_name / version
    ext_dir = paths["bw"] / "ext" / "palettes"
    link = ext_dir / f"{descriptor.palette.package}.{palette_name}.link"
    report_path = _install_report_path(descriptor, bw_home)
    report = {}
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text())
        except (OSError, ValueError) as exc:  # ValueError covers JSONDecodeError and undecodable text
            report = {"warning": f"could not parse install-report.json: {type(exc).__name__}: {exc}"}

    dist = out / "dist"
    palette_src = dist / "palette" / version
    repo = (palette_dst / "p2repos") if (palette_dst / "p2repos").is_dir() else (palette_src / "p2repos" if (palette_src / "p2repos").is_dir() else None)

    expected_ius = ""
    if repo and repo.is_dir():
        try:
            expected_ius = _p2_ius(descriptor, bw_home, versioned=True, palette_dir=palette_dst if (palette_dst / "p2repos").is_dir() else palette_src)
        except OSError:
            expected_ius = report.get("installed_ius", "")  # fall back to the IUs recorded at install time
    else:
        expected_ius = report.get("installed_ius", "")

    prefix = f"{descriptor.palette.package}."
    installed = sorted([u for u in _installed_iu_ids(bw_home) if u.startswith(prefix)]) if studio else []
    installed_versioned = sorted([u for u in _installed_iu_versioned(bw_home) if u.startswith(prefix)]) if studio else []
    files_ok = palette_dst.exists()
    link_ok = link.exists()
    expected_set = set(filter(None, (expected_ius or "").split(",")))
    installed_vset = set(installed_versioned)
    # expected IUs are the feature groups we install; installed may include bundles/jars too.
    p2_ok = (not studio) or (bool(expected_set) and expected_set.issubset(installed_vset))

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

    # Repair filesystem/link if missing and source exists
    if (not files_ok or not link_ok) and palette_src.exists():
        print("[palettekit] repairing palette files/link")
        palette_dst.parent.mkdir(parents=True, exist_ok=True)
        if not files_ok:
            if palette_dst.exists():
                shutil.rmtree(palette_dst)
            shutil.copytree(palette_src, palette_dst)
            result["actions"].append("restored_palette_files")
        ext_dir.mkdir(parents=True, exist_ok=True)
        link.write_text(
            f"name={descriptor.palette.display_name}\n"
            "type=bw6\n"
            "layout=bw6ext\n"
            f"location={Path(palette_dst).resolve().as_uri()}/\n"
        )
        result["actions"].append("restored_link")
        files_ok = palette_dst.exists()
        link_ok = link.exists()
        result["files_ok"] = files_ok
        result["link_ok"] = link_ok

    # Repair p2
    if studio and not p2_ok:
        if expected_ius and repo and repo.is_dir():
            print("[palettekit] repairing Studio p2 installation")
            launcher = _p2_launcher(paths)
            dest = paths["studio"]
            _require_path(paths["java"], "bundled JRE java")
            _require_path(dest, "Business Studio installation")
            # uninstall existing palette IUs first (idempotent/safe)
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                _p2_uninstall(descriptor, bw_home)
            cmd = [
                str(paths["java"]), "-jar", str(launcher),
                "-application", "org.eclipse.equinox.p2.director",
                "-destination", str(dest),
                "-metadataRepository", f"{Path(repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
                "-artifactRepository", f"{Path(repo).resolve().as_uri()},{Path(dest).resolve().as_uri()}",
                "-installIU", expected_ius,
                "-profile", studio_profile_name(bw_home),
                "-profileProperties", "org.eclipse.update.install.features=true",
                "-bundlepool", str(paths["touchpoint"]),
                "-shared", str(paths["bundlepool"]),
                "-tag", f"{descriptor.palette.display_name} Features Repair",
            ]
            _run_p2(cmd, "repair-install")
            _refresh_studio_launch(bw_home)
            installed = sorted([u for u in _installed_iu_ids(bw_home) if u.startswith(prefix)])
            installed_versioned = sorted([u for u in _installed_iu_versioned(bw_home) if u.startswith(prefix)])
            result["actions"].append("reinstalled_p2_ius")
            result["installed_palette_ius"] = installed
            result["installed_palette_ius_versioned"] = installed_versioned
            expected_set = set(filter(None, (expected_ius or "").split(",")))
            result["p2_ok"] = bool(expected_set) and expected_set.issubset(set(installed_versioned))
        else:
            result["status"] = "manual_repair_required"
            result["actions"].append("missing_repo_or_ius_for_p2_repair")
            result["hint"] = "Run 'palettekit build' then 'palettekit install' (or restore previous IUs from install-report.json)."

    if not files_ok or not link_ok:
        result["status"] = "manual_repair_required"
        if "missing_source_dist" not in result["actions"]:
            result["actions"].append("missing_source_dist")
        result["hint"] = result.get("hint") or "Run 'palettekit build' to recreate dist, then 'palettekit repair' or 'palettekit install'."

    if result["status"] == "ok" and (not result["files_ok"] or not result["link_ok"] or not result["p2_ok"]):
        result["status"] = "manual_repair_required"

    # Persist report
    result["timestamp"] = __import__("datetime").datetime.utcnow().isoformat() + "Z"
    report_out = dict(report)
    report_out["last_repair"] = result
    _write_install_report(descriptor, bw_home, palette_dst, report_out)
    print(f"[palettekit] repair status: {result['status']}")
    return result
