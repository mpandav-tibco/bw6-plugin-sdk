#!/usr/bin/env python3
"""Provision the cached Studio copy and run the PaletteKit Studio UI tests.

This is the kit-specific orchestration around ``palettekit.studio_ui``. It
copies the validation kit apps into a fresh temp workspace, installs the
PaletteKit palettes under test into the cached Studio copy, builds the SWTBot
test bundle and launches Studio once for the whole JUnit class.

The real TIBCO installation is never modified. The tests need an interactive
Windows desktop and are opt-in (``PALETTEKIT_STUDIO_UI=1`` for unittest).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from palettekit import manifest as manifestmod  # noqa: E402
from palettekit import studio_ui  # noqa: E402

KIT_APPS: list[tuple[str, list[str]]] = [
    ("01-ui-showcase", ["UIShowcaseDemo", "UIShowcaseDemo.application"]),
    ("04-inheritance", ["InheritToolsDemo", "InheritToolsDemo.application"]),
]
PALETTES: list[tuple[str, str]] = [
    ("_src/ui-showcase/palette.yaml", "_src/ui-showcase/build"),
    ("_src/inheritance/palette.yaml", "_src/inheritance/build"),
]
TEST_BUNDLE_SOURCE = REPO_ROOT / "tools" / "qa-studio-ui-windows" / "swtbot"
DEFAULT_TEST_CLASS = "com.palettekit.swtbot.studio.tests.PaletteKitStudioTest"


def _default_output() -> Path:
    return REPO_ROOT / "tools" / "qa-studio-ui-windows" / "results"


def _resolve_bw_home(explicit: str | None) -> Path | None:
    value = explicit or os.environ.get("BW_HOME")
    return Path(value).expanduser() if value else None


def _kit_dir(value: str | None) -> Path | None:
    value = value or os.environ.get("PALETTEKIT_KIT_DIR")
    return Path(value).expanduser() if value else None


def _prepare_kit_projects(run_dir: Path, kit_dir: Path) -> tuple[Path, Path]:
    workspace = run_dir / "workspace"
    projects_dir = run_dir / "kit-projects"
    workspace.mkdir(parents=True, exist_ok=True)
    projects_dir.mkdir(parents=True, exist_ok=True)
    for app, projects in KIT_APPS:
        studio_ui.prepare_workspace(run_dir, kit_dir / app, projects)
    return workspace, projects_dir


def _install_palettes(copy_root: Path, kit_dir: Path, log=print) -> None:
    for descriptor_rel, out_rel in PALETTES:
        descriptor = kit_dir / descriptor_rel
        out = kit_dir / out_rel
        if not descriptor.is_file():
            raise RuntimeError(f"kit palette descriptor not found: {descriptor}")
        if not (out / "dist" / "palette").is_dir():
            raise RuntimeError(
                f"built palette not found under {out}; build it with "
                f"`palettekit build -d {descriptor} -o {out} --bw-home <bw-home> --no-install`")
        studio_ui.install_palette_in_copy(copy_root, descriptor, out, repo_root=REPO_ROOT, log=log)


def _test_plugin_name() -> str:
    manifest = TEST_BUNDLE_SOURCE / "META-INF" / "MANIFEST.MF"
    headers = manifestmod.headers(manifest)
    value = manifestmod.get(headers, "Bundle-SymbolicName") or ""
    return value.split(";")[0].strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bw-home",
                        help="real BW6 installation (default: BW_HOME; an explicit "
                             "--bw-home always wins)")
    parser.add_argument("--kit-dir", help="validation kit directory (default: PALETTEKIT_KIT_DIR)")
    parser.add_argument("--output", default=str(_default_output()),
                        help="run output directory (JUnit XML, logs, screenshots)")
    parser.add_argument("--run-dir", help="fresh workspace base directory (default: new temp dir)")
    parser.add_argument("--test-class", default=DEFAULT_TEST_CLASS)
    parser.add_argument("--timeout", type=int, default=1200,
                        help="seconds to wait for the Studio session")
    parser.add_argument("--provision-only", action="store_true",
                        help="copy, install SWTBot and palettes, build the test bundle; do not launch Studio")
    parser.add_argument("--skip-palettes", action="store_true",
                        help="reuse the palettes already installed in the copy")
    args = parser.parse_args(argv)

    bw_home = _resolve_bw_home(args.bw_home)
    if bw_home is None:
        print("[studio-ui] ERROR: pass --bw-home or set BW_HOME", file=sys.stderr)
        return 2
    bw_home = bw_home.resolve()
    if not bw_home.is_dir():
        print(f"[studio-ui] ERROR: BW home does not exist: {bw_home}", file=sys.stderr)
        return 2
    env_home = os.environ.get("BW_HOME")
    if args.bw_home and env_home:
        resolved_env = Path(env_home).expanduser().resolve()
        if resolved_env != bw_home:
            print(f"[studio-ui] NOTE: --bw-home {bw_home} overrides "
                  f"BW_HOME={resolved_env}")
    version = studio_ui.bw_version(bw_home)
    print(f"[studio-ui] provisioning from BW home {bw_home} (BW {version})")
    kit_dir = _kit_dir(args.kit_dir)
    if kit_dir is None:
        print("[studio-ui] set --kit-dir or PALETTEKIT_KIT_DIR to the validation kit directory")
        return 2
    output_dir = Path(args.output).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"[studio-ui] run info: {studio_ui.write_run_info(output_dir, bw_home)}")

    try:
        studio_ui.ensure_no_studio_running()
    except RuntimeError as exc:
        print(f"[studio-ui] ERROR: {exc}", file=sys.stderr)
        return 2

    try:
        provisioned = studio_ui.provision_studio_copy(bw_home)
        copy_root = provisioned.copy_root
        studio_ui.install_swtbot(copy_root)
        if not args.skip_palettes:
            _install_palettes(copy_root, kit_dir)
        jar = studio_ui.build_test_bundle(copy_root, TEST_BUNDLE_SOURCE)
        print(f"[studio-ui] test bundle ready: {jar}")
    except Exception as exc:  # noqa: BLE001 - command boundary: report provisioning failure cleanly
        print(f"[studio-ui] ERROR: provisioning failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.provision_only:
        print("[studio-ui] provisioning complete (no Studio launched)")
        return 0

    run_dir = Path(args.run_dir).expanduser().resolve() if args.run_dir else studio_ui.make_run_dir()
    workspace, projects_dir = _prepare_kit_projects(run_dir, kit_dir)
    print(f"[studio-ui] fresh workspace: {workspace}")
    print(f"[studio-ui] kit project copies: {projects_dir}")
    plugin_name = _test_plugin_name()
    result = studio_ui.launch_studio_test(
        copy_root, workspace, output_dir, plugin_name, args.test_class,
        extra_env={
            "PALETTEKIT_UI_KIT_PROJECTS": str(projects_dir),
            "PALETTEKIT_UI_WORKSPACE": str(workspace),
            "PALETTEKIT_UI_OUTPUT": str(output_dir),
            "PALETTEKIT_UI_KIT_DIR": str(kit_dir),
        },
        timeout=args.timeout,
    )
    summary = studio_ui.parse_junit(result.junit_xml)
    if summary is None:
        print(f"[studio-ui] no JUnit XML produced; see {result.stdout_log} and {result.stderr_log}",
              file=sys.stderr)
        return 1
    print(studio_ui.format_summary(summary))
    print(f"[studio-ui] JUnit XML: {result.junit_xml}")
    print(f"[studio-ui] logs: {result.stdout_log}, {result.stderr_log}")

    leftover = studio_ui.running_studio_processes()
    if leftover:
        listed = ", ".join(f"{name} (PID {pid})" for name, pid in leftover)
        print(f"[studio-ui] WARNING: Studio/BW processes still running: {listed}", file=sys.stderr)
        return 1
    if result.timed_out or result.returncode != 0:
        return 1
    if summary.tests == 0 or summary.failures or summary.errors:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
