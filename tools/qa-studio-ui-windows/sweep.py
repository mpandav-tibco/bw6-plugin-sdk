#!/usr/bin/env python3
"""Sweep every example palette through the real Windows Business Studio.

This is the Windows counterpart of ``tools/qa-studio-ui-macos/run-all.sh``.
For each example (in ``QUEUE.md`` order) it:

1. builds the palette from the repository descriptor into a private scratch
   directory under ``%TEMP%``;
2. installs it into the isolated cached Studio copy (never the real BW
   installation);
3. generates the demo BW workspace with ``bwdesign`` (running in the copy);
4. runs the SWTBot test classes against fresh copies of that workspace, one
   Studio session at a time;
5. uninstalls the palette from the copy again so display-name collisions
   (for example the two "API Connection" / "HTTP Connection" resources)
   cannot leak into another example.

The real BW install is only read when the Studio copy is provisioned.  No
Studio process may be running when the sweep starts.  Results (JUnit XML,
Studio logs, summary JSON/text) go to ``--output``; build and workspace
scratch files go to ``--scratch`` (default: a fresh directory in ``%TEMP%``).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from palettekit import descriptor as descriptor_mod  # noqa: E402
from palettekit import studio_ui  # noqa: E402
from palettekit.engine_test import _generate_demo  # noqa: E402

TOOLS_DIR = REPO_ROOT / "tools" / "qa-studio-ui-windows"
BUNDLE_SOURCE = TOOLS_DIR / "sweep"
CONFIGS_DIR = TOOLS_DIR / "configs"
FIXTURES_DIR = TOOLS_DIR / "fixtures"
PLUGIN_NAME = "com.acme.bw.uishowcase.uitest"
PACKAGE = "com.acme.bw.uishowcase.uitest"


def _fqcn(simple: str) -> str:
    return f"{PACKAGE}.{simple}"


@dataclass(frozen=True)
class QueueCase:
    """One row of ``QUEUE.md``: example palette plus its Studio test(s)."""

    key: str
    example: str
    descriptor: Path
    tests: tuple[tuple[str, Path | None], ...]


def _case(key: str, example: str, descriptor: str,
          tests: list[tuple[str, str | None]]) -> QueueCase:
    resolved = []
    for simple, config in tests:
        config_path = CONFIGS_DIR / config if config else None
        resolved.append((_fqcn(simple), config_path))
    return QueueCase(key=key, example=example,
                     descriptor=REPO_ROOT / descriptor, tests=tuple(resolved))


QUEUE: tuple[QueueCase, ...] = (
    _case("property-rules", "property-rules", "examples/property-rules/palette.yaml",
          [("PropertyRulesUiTest", None),
           ("ExampleUiTest", "property-rules.txt")]),
    _case("custom-tab", "custom-tab", "examples/custom-tab/palette.yaml",
          [("CustomTabUiTest", None),
           ("ExampleUiTest", "custom-tab.txt")]),
    _case("demo-tools", "demo-tools", "examples/demo-tools/palette.yaml",
          [("DemoToolsUiTest", None),
           ("ExampleUiTest", "demo-tools.txt")]),
    _case("inheritance", "inheritance", "examples/inheritance/palette.yaml",
          [("InheritanceUiTest", None),
           ("ExampleUiTest", "inheritance.txt")]),
    _case("multi-sr-demo", "multi-sr-demo", "examples/multi-sr-demo/palette.yaml",
          [("MultiSrDemoUiTest", None),
           ("ExampleUiTest", "multi-sr-demo.txt")]),
    _case("graphql-connector", "graphql-connector", "examples/graphql-connector/palette.yaml",
          [("GraphQLConnectorUiTest", None),
           ("ExampleUiTest", "graphql-connector.txt")]),
    _case("sdk-palette", "sdk-palette", "examples/sdk-palette/palette.yaml",
          [("SdkPaletteUiTest", None),
           ("ExampleUiTest", "sdk-palette.txt")]),
    _case("multi-tools", "multi-tools", "examples/multi-tools/palette.yaml",
          [("MultiToolsUiTest", None),
           ("ExampleUiTest", "multi-tools.txt")]),
    _case("multifile-descriptor", "multifile-descriptor",
          "examples/multifile-descriptor/palette.yaml",
          [("MultiFileDescriptorUiTest", None),
           ("ExampleUiTest", "multifile-descriptor.txt")]),
    _case("schema-import", "schema-import", "examples/schema-import/palette.yaml",
          [("SchemaImportUiTest", None)]),
    _case("dynamic-schema", "dynamic-schema", "examples/dynamic-schema/palette.yaml",
          [("DynamicSchemaUiTest", None),
           ("ExampleUiTest", "dynamic-schema.txt")]),
    _case("starter-only", "starter-only", "examples/starter-only/palette.yaml",
          [("StarterOnlyUiTest", None),
           ("ExampleUiTest", "starter-only.txt")]),
    _case("async-activity", "async-activity", "examples/async-activity/palette.yaml",
          [("AsyncActivityUiTest", None),
           ("ExampleUiTest", "async-activity.txt")]),
    _case("signalin-activity", "signalin-activity", "examples/signalin-activity/palette.yaml",
          [("SignalinActivityUiTest", None),
           ("ExampleUiTest", "signalin-activity.txt")]),
    _case("sr-packs", "sr-packs-all", "tools/qa-studio-ui-windows/fixtures/sr-packs-all/palette.yaml",
          [("SrPacksUiTest", None)]),
    _case("ui-showcase-sr", "ui-showcase", "examples/ui-showcase/palette.yaml",
          [("ShowcaseClientUiTest", None)]),
    _case("ui-showcase-activity", "ui-showcase", "examples/ui-showcase/palette.yaml",
          [("RunShowcaseUiTest", None)]),
)


@dataclass
class RowResult:
    case: str
    example: str
    test_class: str
    passed: bool = False
    status: str = "not-run"
    tests: int = 0
    failures: int = 0
    errors: int = 0
    time: float = 0.0
    returncode: int | None = None
    timed_out: bool = False
    message: str = ""
    notes: list[str] = field(default_factory=list)
    output_dir: str = ""
    junit_xml: str = ""
    stdout_log: str = ""
    stderr_log: str = ""


class SetupFailure(Exception):
    """Raised when an example cannot be built, installed or prepared."""


def _log(message: str) -> None:
    print(message, flush=True)


def _run_cli(command: list[str], log, timeout: int | None = None) -> int:
    log("$ " + " ".join(command))
    proc = subprocess.run(command, cwd=str(REPO_ROOT), check=False,
                          capture_output=True, text=True,
                          timeout=timeout)
    output = (proc.stdout or "") + (proc.stderr or "")
    for line in output.splitlines():
        log("  " + line)
    return proc.returncode


def _uninstall_palette(copy_root: Path, descriptor: Path, out_dir: Path, log) -> bool:
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(REPO_ROOT / "bin" / "palettekit"), "uninstall",
        "-d", str(descriptor), "-o", str(out_dir), "--bw-home", str(copy_root),
        "--purge",
    ]
    rc = _run_cli(command, log)
    if rc != 0:
        log(f"[sweep] warning: uninstall returned {rc} for {descriptor}")
    return rc == 0


def _build_palette(copy_root: Path, descriptor: Path, out_dir: Path, log) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(REPO_ROOT / "bin" / "palettekit"), "build",
        "-d", str(descriptor), "-o", str(out_dir),
        "--bw-home", str(copy_root), "--no-install",
    ]
    rc = _run_cli(command, log)
    if rc != 0:
        raise SetupFailure(f"palettekit build failed with exit {rc}")
    if not (out_dir / "dist" / "palette").is_dir():
        raise SetupFailure(f"build did not produce a palette distribution under {out_dir}")


def _install_palette(copy_root: Path, descriptor: Path, out_dir: Path, log) -> None:
    try:
        studio_ui.install_palette_in_copy(copy_root, descriptor, out_dir,
                                          repo_root=REPO_ROOT, log=log)
    except RuntimeError as exc:
        raise SetupFailure(str(exc)) from exc


def _generate_workspace(copy_root: Path, descriptor: Path, out_dir: Path,
                        bwdesign_timeout: int, log) -> Path:
    model = descriptor_mod.load(descriptor)
    log(f"[sweep] generating demo workspace for {descriptor.parent.name} "
        f"with bwdesign from {copy_root}")
    try:
        rc, demo_dir = _generate_demo(
            model=model, out=out_dir, bw_home=copy_root, demo_dir=None,
            demo_export=False, bwdesign_timeout=bwdesign_timeout,
            dry_run=False, force=True,
        )
    except Exception as exc:
        raise SetupFailure(f"demo generation raised {type(exc).__name__}: {exc}") from exc
    if rc != 0 or demo_dir is None:
        raise SetupFailure(f"bwdesign demo generation failed (exit {rc})")
    workspace = out_dir / "bwdesign-workspace"
    if not workspace.is_dir():
        raise SetupFailure(f"demo workspace not created: {workspace}")
    return workspace


def _prepare_test_workspace(template: Path, destination: Path,
                            config: Path | None) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(template, destination)
    lock = destination / ".metadata" / ".lock"
    if lock.exists():
        lock.unlink()
    if config is not None:
        if not config.is_file():
            raise SetupFailure(f"activities config not found: {config}")
        target = destination / ".ui-test" / "activities.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config, target)


def _stop_our_leftovers(before: list[tuple[str, str]], log) -> list[tuple[str, str]]:
    """Stop processes that appeared after our empty-machine check, by PID."""
    before_pids = {pid for _name, pid in before}
    new = [(name, pid) for name, pid in studio_ui.running_studio_processes()
           if pid not in before_pids]
    if not new:
        return []
    for name, pid in new:
        log(f"[sweep] stopping leftover process from this run: {name} (PID {pid})")
        try:
            studio_ui._stop_process_tree(int(pid))
        except (OSError, ValueError) as exc:
            log(f"[sweep] could not stop PID {pid}: {exc}")
    time.sleep(2)
    remaining = [(name, pid) for name, pid in studio_ui.running_studio_processes()
                 if pid not in before_pids]
    if remaining:
        log("[sweep] WARNING: leftover Studio/BW processes remain: "
            + ", ".join(f"{name} (PID {pid})" for name, pid in remaining))
    return remaining


def _run_test_class(copy_root: Path, workspace_template: Path, workspace: Path,
                    out_dir: Path, case: QueueCase, test_class: str,
                    config: Path | None, timeout: int, capture: bool, log) -> RowResult:
    row = RowResult(case=case.key, example=case.example, test_class=test_class)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    row.output_dir = str(out_dir)
    try:
        _prepare_test_workspace(workspace_template, workspace, config)
    except SetupFailure as exc:
        row.status = "error"
        row.message = str(exc)
        return row
    if config is not None:
        row.notes.append(f"config={config.name}")

    pre = studio_ui.running_studio_processes()
    if pre:
        listed = ", ".join(f"{name} (PID {pid})" for name, pid in pre)
        row.status = "error"
        row.message = f"Studio/BW already running before launch: {listed}"
        return row

    extra_env = {
        "UITEST_SHOTS_DIR": str(out_dir / "shots"),
        "UITEST_CAPTURE": "true" if capture else "false",
    }
    log(f"[sweep] running {case.key}: {test_class} (timeout {timeout}s)")
    try:
        result = studio_ui.launch_studio_test(
            copy_root, workspace, out_dir, PLUGIN_NAME, test_class,
            extra_env=extra_env, timeout=timeout, log=log,
        )
    except Exception as exc:  # noqa: BLE001 - keep sweeping other cases
        row.status = "error"
        row.message = f"launch failed: {type(exc).__name__}: {exc}"
        return row

    row.returncode = result.returncode
    row.timed_out = result.timed_out
    row.junit_xml = str(result.junit_xml)
    row.stdout_log = str(result.stdout_log)
    row.stderr_log = str(result.stderr_log)
    summary = studio_ui.parse_junit(result.junit_xml)
    if summary is not None:
        row.tests = summary.tests
        row.failures = summary.failures
        row.errors = summary.errors
        row.time = summary.time
        for test_case in summary.cases:
            if test_case.status != "passed":
                first = test_case.message.splitlines()[0] if test_case.message else test_case.status
                row.message = f"{test_case.name}: {first[:500]}"
                break
        log(studio_ui.format_summary(summary))
    else:
        row.message = "no JUnit XML produced"
        log("[sweep] " + row.message + f"; see {result.stdout_log} and {result.stderr_log}")

    remaining = _stop_our_leftovers(pre, log)
    if remaining:
        row.notes.append("leftover processes stopped: "
                         + ", ".join(f"{name}({pid})" for name, pid in remaining))
        if not row.message:
            row.message = "Studio/BW process left running after the test"
    if result.timed_out:
        row.notes.append("timed out")
        if not row.message:
            row.message = f"timed out after {timeout}s"
    if result.returncode != 0:
        row.notes.append(f"exit={result.returncode}")

    row.passed = (
        summary is not None
        and summary.tests > 0
        and summary.failures == 0
        and summary.errors == 0
        and not result.timed_out
        and result.returncode == 0
        and not remaining
    )
    row.status = "pass" if row.passed else ("failed" if summary is not None else "error")
    return row


def _write_reports(output_dir: Path, rows: list[RowResult], scratch: Path,
                   bw_home: Path, copy_root: Path | None) -> None:
    payload = {
        "bw_home": str(bw_home),
        "copy_root": str(copy_root) if copy_root else "",
        "scratch": str(scratch),
        "date": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "results": [asdict(row) for row in rows],
    }
    (output_dir / "results.json").write_text(json.dumps(payload, indent=2) + "\n",
                                             encoding="utf-8")
    lines = []
    for row in rows:
        label = "PASS" if row.passed else "FAIL"
        notes = "; ".join(row.notes)
        message = f" - {row.message}" if row.message else ""
        lines.append(f"{label}\t{row.case}\t{row.test_class}\t"
                     f"{row.time:.1f}s{message}"
                     + (f" [{notes}]" if notes else ""))
    (output_dir / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _group_selected(selected: list[QueueCase]) -> list[tuple[Path, list[QueueCase]]]:
    groups: list[tuple[Path, list[QueueCase]]] = []
    index: dict[Path, list[QueueCase]] = {}
    for case in selected:
        if case.descriptor not in index:
            bucket: list[QueueCase] = []
            index[case.descriptor] = bucket
            groups.append((case.descriptor, bucket))
        index[case.descriptor].append(case)
    return groups


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bw-home", help="real BW installation (default: BW_HOME)")
    parser.add_argument("--output",
                        help="run output directory (JUnit XML, logs, summary); "
                             "default: a fresh directory under %%TEMP%%")
    parser.add_argument("--scratch", help="build/workspace scratch directory "
                                          "(default: fresh dir under %%TEMP%%)")
    parser.add_argument("--only", action="append", default=[],
                        help="run only this case/example (repeatable)")
    parser.add_argument("--timeout", type=int, default=900,
                        help="seconds per Studio test session (default 900)")
    parser.add_argument("--bwdesign-timeout", type=int, default=900,
                        help="seconds per bwdesign generation session (default 900)")
    parser.add_argument("--capture", action="store_true",
                        help="set UITEST_CAPTURE=true to save docs screenshots")
    parser.add_argument("--provision-only", action="store_true",
                        help="provision the copy and build the test bundle, then exit")
    parser.add_argument("--clean-scratch", action="store_true",
                        help="delete the scratch directory on a successful sweep")
    args = parser.parse_args(argv)

    bw_value = args.bw_home or os.environ.get("BW_HOME")
    if not bw_value:
        _log("[sweep] ERROR: pass --bw-home or set BW_HOME")
        return 2
    bw_home = Path(bw_value).expanduser().resolve()
    if not bw_home.is_dir():
        _log(f"[sweep] ERROR: BW home does not exist: {bw_home}")
        return 2

    selected = list(QUEUE)
    if args.only:
        wanted = {value.strip().lower() for value in args.only}
        selected = [case for case in QUEUE
                    if case.key.lower() in wanted or case.example.lower() in wanted]
        if not selected:
            _log("[sweep] ERROR: --only did not match any case/example: "
                 + ", ".join(sorted(wanted)))
            return 2

    if args.output:
        output_dir = Path(args.output).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
    else:
        output_dir = Path(tempfile.mkdtemp(prefix="palettekit-studio-sweep-results-"))
    if args.scratch:
        scratch = Path(args.scratch).expanduser().resolve()
        scratch.mkdir(parents=True, exist_ok=True)
    else:
        scratch = Path(tempfile.mkdtemp(prefix="palettekit-studio-sweep-"))
    tmp_dir = scratch / "tmp"
    log_dir = scratch / "logs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    # Keep every child (palettekit, bwdesign, Studio/JVM) away from shared
    # temp paths so concurrent runs or stale files cannot collide.
    os.environ["TEMP"] = str(tmp_dir)
    os.environ["TMP"] = str(tmp_dir)
    os.environ["PALETTEKIT_LOG_DIR"] = str(log_dir)

    _log(f"[sweep] BW home: {bw_home}")
    _log(f"[sweep] output: {output_dir}")
    _log(f"[sweep] scratch: {scratch}")
    try:
        studio_ui.ensure_no_studio_running()
    except RuntimeError as exc:
        _log(f"[sweep] ERROR: {exc}")
        return 2

    try:
        provisioned = studio_ui.provision_studio_copy(bw_home, log=_log)
        copy_root = provisioned.copy_root
        # Ensure wrappers/configs from older cached copies are rebound too.
        studio_ui.rewrite_copy_paths(copy_root, bw_home)
        _log(f"[sweep] Studio copy: {copy_root}")
        studio_ui.install_swtbot(copy_root, log=_log)
        jar = studio_ui.build_test_bundle(copy_root, BUNDLE_SOURCE, log=_log)
        _log(f"[sweep] test bundle ready: {jar}")
    except Exception as exc:  # noqa: BLE001 - provisioning is a hard stop
        _log(f"[sweep] ERROR: provisioning failed: {type(exc).__name__}: {exc}")
        return 1

    if args.provision_only:
        _log("[sweep] provisioning complete (no Studio launched)")
        return 0

    rows: list[RowResult] = []
    groups = _group_selected(selected)
    # Clean known example palettes out of the copy first: the cached copy may
    # carry installs from an earlier run or from the source installation.
    _log("[sweep] removing example palettes from the Studio copy before starting")
    cleanup_dir = scratch / "cleanup"
    for descriptor in sorted({case.descriptor for case in QUEUE}):
        _uninstall_palette(copy_root, descriptor, cleanup_dir / descriptor.parent.name, _log)

    for descriptor, cases in groups:
        example = cases[0].example
        build_out = scratch / "build" / example
        group_rows: list[RowResult] = []
        installed = False
        try:
            _log(f"\n[sweep] ===== example: {example} ({descriptor}) =====")
            _build_palette(copy_root, descriptor, build_out, _log)
            _install_palette(copy_root, descriptor, build_out, _log)
            installed = True
            workspace_template = _generate_workspace(
                copy_root, descriptor, build_out, args.bwdesign_timeout, _log)
            for case in cases:
                for test_class, config in case.tests:
                    simple = test_class.rsplit(".", 1)[-1]
                    workspace = scratch / "workspaces" / case.key / simple / "ws"
                    out_dir = output_dir / case.key / simple
                    row = _run_test_class(
                        copy_root, workspace_template, workspace, out_dir, case,
                        test_class, config, args.timeout, args.capture, _log)
                    rows.append(row)
                    group_rows.append(row)
                    _log(f"[sweep] {row.status.upper()} {case.key} {simple}"
                         + (f": {row.message}" if row.message else ""))
        except SetupFailure as exc:
            _log(f"[sweep] ERROR setting up {example}: {exc}")
            for case in cases:
                for test_class, _config in case.tests:
                    simple = test_class.rsplit(".", 1)[-1]
                    row = RowResult(case=case.key, example=example,
                                    test_class=test_class, status="error",
                                    message=f"setup failed: {exc}")
                    rows.append(row)
                    group_rows.append(row)
        finally:
            if installed:
                _log(f"[sweep] uninstalling {example} from the Studio copy")
                _uninstall_palette(copy_root, descriptor,
                                   scratch / "uninstall" / example, _log)

    _write_reports(output_dir, rows, scratch, bw_home, copy_root)
    _log("\n[sweep] ===== summary =====")
    for row in rows:
        label = "PASS" if row.passed else "FAIL"
        _log(f"[sweep] {label} {row.case} {row.test_class.rsplit('.', 1)[-1]}"
             + (f" ({row.message})" if row.message else ""))
    passed = sum(1 for row in rows if row.passed)
    _log(f"[sweep] {passed}/{len(rows)} test runs passed; "
         f"results: {output_dir / 'results.json'}")
    all_passed = passed == len(rows) and len(rows) > 0
    if args.clean_scratch and all_passed:
        shutil.rmtree(scratch, ignore_errors=True)
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
