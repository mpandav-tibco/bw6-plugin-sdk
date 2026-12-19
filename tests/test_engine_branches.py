"""Characterization tests for engine/build branches uncovered before refactoring.

These tests pin the current behaviour (return codes, printed text, generated
files, argv passed to fakes) of ``engine.main``, ``generate_config``,
``_extend_base_config``, ``run_test_command`` and ``compile_projects`` so the
complexity refactor can change structure without changing behaviour. No real
BW, Studio, javac or network is used: external calls are replaced by fakes.
"""

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import build as buildmod
from palettekit import engine as engine_module
from palettekit import engine_test as engine_test_module
from palettekit.engine_config import _extend_base_config, generate_config


def make_bundle(path: Path, symbolic: str, version: str = "1.0.0") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "META-INF/MANIFEST.MF",
            f"Manifest-Version: 1.0\nBundle-SymbolicName: {symbolic}\nBundle-Version: {version}\n",
        )


def make_project(path: Path, symbolic: str, headers: str = "") -> Path:
    (path / "META-INF").mkdir(parents=True, exist_ok=True)
    (path / "META-INF" / "MANIFEST.MF").write_text(
        "Manifest-Version: 1.0\n"
        f"Bundle-SymbolicName: {symbolic}\n"
        "Bundle-Version: 1.0.0.qualifier\n"
        f"{headers}"
    )
    return path


class _FakeProc:
    def __init__(self) -> None:
        self.pid = 4242
        self.wait = mock.Mock(return_value=0)


class EngineMainBranchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.tibco = self.root / "tibco"
        self.ws = self.root / "ws"
        self.ws.mkdir()
        self.config_dir = self.root / "config"

    def _run(
        self,
        extra: list[str],
        *,
        tibco_arg: str | None = None,
        detected_tibco: str | None = None,
        detected_bw: str = "bw/6.12",
        studio_sources: dict | None = None,
        wait_result: tuple = (True, False, "ready line", ""),
        wait_side_effect: object = None,
        test_result: tuple = (0, ""),
        launch_side_effect: Exception | None = None,
        staged: list[Path] | None = None,
        auto_config_dir: Path | None = None,
    ) -> tuple[int, str, str, dict, _FakeProc]:
        proc = _FakeProc()
        stack = contextlib.ExitStack()
        mocks: dict = {
            "auto_detect_tibco_home": stack.enter_context(mock.patch.object(
                engine_module, "auto_detect_tibco_home",
                return_value=str(self.tibco) if detected_tibco is None else detected_tibco)),
            "auto_detect_bw_home": stack.enter_context(mock.patch.object(
                engine_module, "auto_detect_bw_home", return_value=detected_bw)),
            "find_studio_sources": stack.enter_context(mock.patch.object(
                engine_module, "find_studio_sources", return_value=studio_sources or {})),
            "stage_app_projects": stack.enter_context(mock.patch.object(
                engine_module, "stage_app_projects",
                return_value=list(staged) if staged is not None
                else mock.Mock(side_effect=lambda projects, _t: list(projects)))),
            "generate_config": stack.enter_context(mock.patch.object(
                engine_module, "generate_config")),
            "extend": stack.enter_context(mock.patch.object(
                engine_module, "_extend_base_config")),
            "build_launch_config": stack.enter_context(mock.patch.object(
                engine_module, "build_launch_config",
                return_value=(["java", "-jar", "launcher.jar"],
                              {"java": "java-bin", "launcher": "launcher.jar"}),
                side_effect=launch_side_effect)),
            "spawn": stack.enter_context(mock.patch.object(
                engine_module, "_spawn_engine", return_value=proc)),
            "wait": stack.enter_context(mock.patch.object(
                engine_module, "wait_for_ready_app",
                return_value=wait_result, side_effect=wait_side_effect)),
            "run_osgi": stack.enter_context(mock.patch.object(
                engine_module, "run_osgi_command")),
            "run_tests": stack.enter_context(mock.patch.object(
                engine_module, "run_tests_via_rest", return_value=test_result)),
            "stop": stack.enter_context(mock.patch.object(engine_module, "_stop_process")),
            "states": stack.enter_context(mock.patch.object(
                engine_module, "_print_application_states")),
            "tail": stack.enter_context(mock.patch.object(
                engine_module, "_print_failure_tail")),
        }
        # staged default: return the session projects unchanged
        if staged is None:
            mocks["stage_app_projects"] = mock.Mock(side_effect=lambda projects, _t: list(projects))
            stack.enter_context(mock.patch.object(
                engine_module, "stage_app_projects", mocks["stage_app_projects"]))
        argv = ["engine", "--tibco-home", str(self.tibco) if tibco_arg is None else tibco_arg]
        if auto_config_dir is None:
            argv += ["--config-dir", str(self.config_dir)]
        else:
            stack.enter_context(mock.patch.object(
                engine_module.tempfile, "mkdtemp", return_value=str(auto_config_dir)))
        argv += extra
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                rc = engine_module.main(argv)
        finally:
            stack.close()
        return rc, out.getvalue(), err.getvalue(), mocks, proc

    def test_missing_tibco_home_returns_2(self) -> None:
        rc, _out, err, mocks, _proc = self._run([], tibco_arg="", detected_tibco="")
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: could not determine TIBCO_HOME; pass --tibco-home", err)
        mocks["spawn"].assert_not_called()

    def test_missing_bw_home_returns_2(self) -> None:
        rc, _out, err, mocks, _proc = self._run([], detected_bw="")
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: could not auto-detect BW home; pass --bw-home", err)
        mocks["spawn"].assert_not_called()

    def test_studio_source_requires_workspace(self) -> None:
        rc, _out, err, _m, _p = self._run(["--source", "studio"])
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: --source studio requires --workspace", err)

    def test_studio_source_without_config_returns_2(self) -> None:
        rc, _out, err, _m, _p = self._run(
            ["--source", "studio", "--workspace", str(self.ws)],
            studio_sources={"config": None, "launch": None})
        self.assertEqual(rc, 2)
        self.assertIn("no Studio launch config found under", err)

    def test_studio_source_uses_extend_base_config(self) -> None:
        config = self.ws / "studio-config.ini"
        rc, _out, err, mocks, _p = self._run(
            ["--source", "studio", "--workspace", str(self.ws)], studio_sources={"config": config})
        self.assertEqual(rc, 0)
        self.assertIn(f"using studio config: {config}", err)
        mocks["extend"].assert_called_once()
        self.assertEqual(mocks["extend"].call_args.args[0], config)
        mocks["generate_config"].assert_not_called()

    def test_auto_source_with_studio_config_uses_studio(self) -> None:
        config = self.ws / "studio-config.ini"
        rc, _out, _err, mocks, _p = self._run(
            ["--source", "auto", "--workspace", str(self.ws)], studio_sources={"config": config})
        self.assertEqual(rc, 0)
        mocks["extend"].assert_called_once()
        mocks["generate_config"].assert_not_called()

    def test_auto_source_without_config_generates_config(self) -> None:
        rc, _out, _err, mocks, _p = self._run(
            ["--source", "auto", "--workspace", str(self.ws)], studio_sources={})
        self.assertEqual(rc, 0)
        mocks["generate_config"].assert_called_once()
        mocks["extend"].assert_not_called()

    def test_dry_run_writes_engine_json_and_prints_without_spawning(self) -> None:
        app = make_project(self.ws / "RelAppXYZ", "RelAppXYZ")
        rc, out, _err, mocks, _p = self._run(
            ["--dry-run", "--workspace", str(self.ws), "--app", "RelAppXYZ", "--port", "18090"])
        self.assertEqual(rc, 0)
        mocks["spawn"].assert_not_called()
        desc = json.loads(out)
        saved = json.loads((self.config_dir / "engine.json").read_text(encoding="utf-8"))
        self.assertEqual(desc, saved)
        self.assertEqual(desc["version"], 1)
        self.assertEqual(desc["source"], "workspace")
        self.assertEqual(desc["source_info"], {})
        self.assertEqual(desc["tibco_home"], str(self.tibco.resolve()))
        self.assertEqual(desc["bw_home"], "bw/6.12")
        self.assertEqual(desc["port"], 18090)
        self.assertEqual(desc["config_dir"], str(self.config_dir.resolve()))
        self.assertEqual(desc["launch_argv"], ["java", "-jar", "launcher.jar"])
        self.assertEqual(desc["apps"], [str(app.resolve())])
        self.assertTrue(desc["created_at"])

    def test_workspace_scan_discovers_marked_projects_only(self) -> None:
        mod = self.ws / "ModOne"
        (mod / "META-INF").mkdir(parents=True)
        (mod / "META-INF" / "MANIFEST.MF").write_text("Manifest-Version: 1.0\n")
        other = self.ws / "ModTwo"
        other.mkdir()
        (other / ".project").write_text("<project/>\n")
        (self.ws / "Plain").mkdir()
        (self.ws / "afile.txt").write_text("x")
        rc, out, _err, _m, _p = self._run(["--dry-run", "--workspace", str(self.ws)])
        self.assertEqual(rc, 0)
        apps = json.loads(out)["apps"]
        self.assertEqual(apps, [str(mod.resolve()), str(other.resolve())])

    def test_stage_failure_fallback_and_missing_app_are_filtered(self) -> None:
        rc, out, _err, mocks, _p = self._run(
            ["--dry-run", "--app", str(self.root / "missing-app")])
        self.assertEqual(rc, 0)
        mocks["stage_app_projects"].assert_not_called()
        gen = mocks["generate_config"]
        self.assertEqual(gen.call_args.args[3], [])
        self.assertEqual(gen.call_args.kwargs["session_projects"], [])
        self.assertIn(str((self.root / "missing-app").resolve()), json.loads(out)["apps"])

    def test_staged_projects_are_preferred_for_generate_config(self) -> None:
        app = make_project(self.root / "MyApp", "MyApp")
        staged_path = self.root / "staged" / "MyApp"
        rc, _out, _err, mocks, _p = self._run(
            ["--app", str(app), "--dry-run"], staged=[staged_path])
        self.assertEqual(rc, 0)
        gen = mocks["generate_config"]
        self.assertEqual(gen.call_args.args[3], [str(staged_path)])
        self.assertEqual(gen.call_args.kwargs["session_projects"], [staged_path])

    def test_launch_config_failure_returns_2(self) -> None:
        rc, _out, err, mocks, _p = self._run([], launch_side_effect=ValueError("bad launch"))
        self.assertEqual(rc, 2)
        self.assertIn("ERROR: ValueError: bad launch", err)
        mocks["generate_config"].assert_called_once()
        mocks["spawn"].assert_not_called()
        self.assertFalse((self.config_dir / "engine.json").exists())

    def test_not_ready_returns_1_and_reports(self) -> None:
        rc, _out, err, mocks, proc = self._run(
            [], wait_result=(False, False, "last ready-ish line", ""))
        self.assertEqual(rc, 1)
        self.assertIn("engine did not become ready", err)
        self.assertIn("last ready line: last ready-ish line", err)
        mocks["states"].assert_called_once_with(8090)
        mocks["tail"].assert_called_once_with(self.config_dir.resolve())
        mocks["stop"].assert_called_once_with(proc)

    def test_not_ready_without_ready_line_omits_it(self) -> None:
        rc, _out, err, _m, _p = self._run([], wait_result=(False, False, "", ""))
        self.assertEqual(rc, 1)
        self.assertNotIn("last ready line:", err)

    def test_impaired_is_logged_and_ready_still_reported(self) -> None:
        rc, _out, err, _m, _p = self._run(
            [], wait_result=(True, True, "ready line", "bad-app impaired"))
        self.assertEqual(rc, 0)
        self.assertIn("IMPAIRED: bad-app impaired", err)
        self.assertIn("engine ready: ready line", err)
        self.assertLess(err.index("IMPAIRED"), err.index("engine ready"))

    def test_osgi_commands_run_in_order(self) -> None:
        rc, _out, err, mocks, _p = self._run(
            ["--osgi-command", "la", "--osgi-command", "ss com.acme"])
        self.assertEqual(rc, 0)
        self.assertEqual([c.args[1] for c in mocks["run_osgi"].call_args_list], ["la", "ss com.acme"])
        self.assertIn("[palettekit] osgi: la", err)

    def test_suite_report_written_to_report_out(self) -> None:
        report_out = self.root / "report.xml"
        rc, out, err, mocks, _p = self._run(
            ["--suite-xml", "suite.xml", "--report-out", str(report_out)],
            test_result=(0, "<report/>"))
        self.assertEqual(rc, 0)
        self.assertEqual(report_out.read_text(encoding="utf-8"), "<report/>")
        self.assertIn(f"report written: {report_out}", err)
        self.assertEqual(out, "")
        mocks["run_tests"].assert_called_once()

    def test_suite_report_to_stdout_without_trailing_newline_gets_one(self) -> None:
        rc, out, _err, _m, _p = self._run(["--suite-xml", "suite.xml"], test_result=(0, "abc"))
        self.assertEqual(rc, 0)
        self.assertEqual(out, "abc\n")

    def test_suite_report_to_stdout_with_newline_is_unchanged(self) -> None:
        rc, out, _err, _m, _p = self._run(["--suite-xml", "suite.xml"], test_result=(0, "abc\n"))
        self.assertEqual(rc, 0)
        self.assertEqual(out, "abc\n")

    def test_empty_suite_report_writes_nothing(self) -> None:
        rc, out, _err, _m, _p = self._run(["--suite-xml", "suite.xml"], test_result=(0, ""))
        self.assertEqual(rc, 0)
        self.assertEqual(out, "")

    def test_failing_suite_returns_2_and_shows_tail(self) -> None:
        rc, _out, _err, mocks, _p = self._run(
            ["--suite-xml", "suite.xml"], test_result=(3, "rep"))
        self.assertEqual(rc, 2)
        mocks["tail"].assert_called_once_with(self.config_dir.resolve())

    def test_keep_waits_leaves_process_and_auto_config(self) -> None:
        auto_dir = self.root / "auto-config"
        rc, _out, err, mocks, proc = self._run(["--keep"], auto_config_dir=auto_dir)
        self.assertEqual(rc, 0)
        proc.wait.assert_called_once_with()
        mocks["stop"].assert_not_called()
        self.assertTrue(auto_dir.is_dir())
        self.assertIn("engine left running (pid 4242", err)

    def test_keyboard_interrupt_returns_130_stops_and_cleans(self) -> None:
        auto_dir = self.root / "auto-config"
        rc, _out, err, mocks, proc = self._run(
            [], auto_config_dir=auto_dir, wait_side_effect=KeyboardInterrupt())
        self.assertEqual(rc, 130)
        self.assertIn("stopping engine", err)
        mocks["stop"].assert_called_once_with(proc)
        self.assertFalse(auto_dir.exists())

    def test_auto_config_removed_after_normal_exit(self) -> None:
        auto_dir = self.root / "auto-config"
        rc, _out, _err, _m, _p = self._run([], auto_config_dir=auto_dir)
        self.assertEqual(rc, 0)
        self.assertFalse(auto_dir.exists())

    def test_keep_config_preserves_auto_config(self) -> None:
        auto_dir = self.root / "auto-config"
        rc, _out, _err, _m, _p = self._run(["--keep-config"], auto_config_dir=auto_dir)
        self.assertEqual(rc, 0)
        self.assertTrue(auto_dir.is_dir())

    def test_engine_argv_without_engine_prefix_is_accepted(self) -> None:
        with mock.patch.object(engine_module, "auto_detect_bw_home", return_value="bw/6.12"), \
                mock.patch.object(engine_module, "build_launch_config",
                                  return_value=(["java"], {"java": "j", "launcher": "l"})), \
                mock.patch.object(engine_module, "generate_config"), \
                mock.patch.object(engine_module, "_spawn_engine", return_value=_FakeProc()), \
                mock.patch.object(engine_module, "wait_for_ready_app",
                                  return_value=(True, False, "ok", "")), \
                mock.patch.object(engine_module, "_stop_process"), \
                redirect_stderr(io.StringIO()):
            rc = engine_module.main(
                ["--tibco-home", str(self.tibco), "--config-dir", str(self.config_dir), "--dry-run"])
        self.assertEqual(rc, 0)


class GenerateConfigBranchTest(unittest.TestCase):
    def _bw_home(self, root: Path, *, platform: bool = True, framework: str = "common") -> Path:
        tibco = root / "tibco"
        bw = tibco / "bw" / "6.12"
        if platform:
            make_bundle(bw / "system" / "shared" / "com.acme.runtime_1.0.0.jar", "com.acme.runtime")
        if framework == "common":
            (bw / "system" / "lib" / "common").mkdir(parents=True, exist_ok=True)
            (bw / "system" / "lib" / "common" / "org.eclipse.osgi_3.18.600.jar").write_text("")
        elif framework == "misc":
            (bw / "misc").mkdir(parents=True, exist_ok=True)
            (bw / "misc" / "org.eclipse.osgi_9.0.jar").write_text("")
        return tibco

    def test_boot_lib_jars_java_project_and_dev_classpath(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tibco = self._bw_home(root)
            mod = make_project(
                root / "Mod", "ModSymbolic",
                "Bundle-ClassPath: .,bin/classes,lib/foo.jar\n")
            (mod / ".project").write_text(
                "<projectDescription><natures>"
                "<nature>org.eclipse.jdt.core.javanature</nature>"
                "</natures></projectDescription>")
            (mod / "bin").mkdir()
            lib = mod / "lib"
            lib.mkdir()
            for name in ("com.acme.lib_1.0.jar", "com.tibco.bw.palette.shared_1.0.jar",
                         "com.tibco.xml.cxf.common_1.0.jar", "tempbwthing_1.0.jar"):
                (lib / name).write_text("")
            mod2 = make_project(root / "Mod2", "Mod2Sym")
            boot = root / "com.palettekit.engine.bootstrap_1.0.0.jar"
            boot.write_text("")
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=boot):
                _ini, _dev, info = generate_config(
                    config_dir, tibco, "bw/6.12", [str(mod2), str(mod)],
                    session_projects=[mod, mod])
            ini = (config_dir / "config.ini").read_text()
            self.assertIn("com.acme.lib_1.0.jar", ini)
            self.assertNotIn("palette.shared", ini)
            self.assertNotIn("cxf.common", ini)
            self.assertNotIn("tempbwthing", ini)
            self.assertIn("com.palettekit.engine.bootstrap_1.0.0.jar@4:start", ini)
            normalized = ini.replace("\\\\", "/").replace("\\", "/")
            self.assertIn(f"reference:file:{mod.resolve().as_posix()}@start", normalized)
            self.assertIn(f"reference:file:{mod2.resolve().as_posix()}@start", normalized)
            self.assertEqual(info["module_count"], 2)
            self.assertEqual(info["bundle_count"], ini.count("reference:"))
            self.assertEqual(info["dev_projects"], ["Mod"])
            self.assertTrue(any("system/shared" in p.replace("\\", "/")
                                for p in info["target_platform_dirs"]))
            dev = (config_dir / "dev.properties").read_text()
            self.assertIn("ModSymbolic=bin,target/classes,bin/classes,lib/foo.jar", dev)
            self.assertNotIn("Mod2Sym", dev)

    def test_empty_builder_first_reference_has_no_leading_comma(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tibco = self._bw_home(root, platform=False, framework="misc")
            mod = make_project(root / "Solo", "Solo")
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                generate_config(config_dir, tibco, "bw/6.12", [], session_projects=[mod])
            ini = (config_dir / "config.ini").read_text()
            self.assertTrue(ini.splitlines()[2].startswith("osgi.bundles=reference:file:"))
            self.assertNotIn("osgi.bundles=,", ini)

    def test_framework_fallback_string_when_no_osgi_jar_anywhere(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tibco = self._bw_home(root, platform=False, framework="none")
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                generate_config(config_dir, tibco, "bw/6.12", [])
            ini = (config_dir / "config.ini").read_text()
            self.assertIn("osgi.framework=file:", ini)
            self.assertIn("org.eclipse.osgi_3.18.600.v20231110-1900.jar", ini)

    def test_unreadable_palette_link_warns_and_still_generates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tibco = self._bw_home(root)
            links = tibco / "bw" / "6.12" / "ext" / "palettes"
            (links / "bad.link").mkdir(parents=True)  # a directory: read_text fails
            config_dir = root / "config"
            err = io.StringIO()
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None), redirect_stderr(err):
                generate_config(config_dir, tibco, "bw/6.12", [])
            self.assertIn("WARN: could not read palette link", err.getvalue())
            self.assertTrue((config_dir / "config.ini").is_file())


class ExtendBaseConfigBranchTest(unittest.TestCase):
    def _base(self, root: Path, entries: list[str]) -> Path:
        cfg = root / "base"
        cfg.mkdir(parents=True, exist_ok=True)
        path = cfg / "config.ini"
        path.write_text(
            "# studio config\n"
            "osgi.bundles=" + ",".join(entries) + "\n"
            "osgi.bundles.defaultStartLevel=5\n")
        return path

    @staticmethod
    def _ref(path: Path) -> str:
        return "reference:file:" + path.as_posix() + "@start"

    def test_drops_app_workspace_name_match_and_stale_bw_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            ws.mkdir()
            app = make_project(root / "apps" / "MyApp", "MyApp")
            stale = make_project(root / "stale" / "StaleApp", "StaleApp",
                                 "TIBCO-BW-Application: META-INF/TIBCO.xml\n")
            platform_jar = root / "system" / "com.acme.platform_1.0.0.jar"
            base = self._base(root, [
                self._ref(app),
                self._ref(ws / "OtherApp"),
                self._ref(root / "elsewhere" / "MyApp_1.0.0.jar"),
                self._ref(stale),
                self._ref(platform_jar),
            ])
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                result = _extend_base_config(
                    base, config_dir, [app], root / "tibco", "bw/6.12", workspace=ws)
            ini = (config_dir / "config.ini").read_text()
            # the old entry for the app is dropped, then the app is re-added once
            self.assertEqual(ini.count(self._ref(app.resolve())), 1)
            self.assertNotIn("OtherApp", ini)
            self.assertNotIn("MyApp_1.0.0.jar", ini)
            self.assertNotIn("StaleApp", ini)
            self.assertIn("com.acme.platform_1.0.0.jar", ini)
            self.assertEqual(result[2], {"palette_added": 0, "bundles": 2, "removed": 4})
            dev = (config_dir / "dev.properties").read_text()
            self.assertIn(f"MyApp={app.resolve().as_posix()}", dev)

    def test_unresolvable_entry_is_kept_not_dropped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            ws.mkdir()
            app = make_project(root / "apps" / "MyApp", "MyApp")
            flaky = root / "elsewhere" / "flake_1.0.jar"
            base = self._base(root, [self._ref(flaky)])
            original_resolve = Path.resolve

            def flaky_resolve(path_self, *args, **kwargs):
                if Path(path_self).as_posix() == flaky.as_posix():
                    raise OSError("cannot resolve")
                return original_resolve(path_self, *args, **kwargs)

            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None), \
                    mock.patch.object(Path, "resolve", flaky_resolve):
                _ini, _dev, info = _extend_base_config(
                    base, config_dir, [app], root / "tibco", "bw/6.12", workspace=ws)
            ini = (config_dir / "config.ini").read_text()
            self.assertIn("flake_1.0.jar", ini)
            self.assertEqual(info["removed"], 0)

    def test_app_already_kept_under_other_name_is_not_added_twice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = make_project(root / "apps" / "MyApp", "MyApp")
            kept_dir = make_project(root / "elsewhere" / "SomethingElse", "MyApp")
            base = self._base(root, [self._ref(kept_dir)])
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                _extend_base_config(base, config_dir, [app], root / "tibco", "bw/6.12")
            ini = (config_dir / "config.ini").read_text()
            self.assertIn("SomethingElse", ini)
            self.assertNotIn(self._ref(app.resolve()), ini)

    def test_palette_links_skip_bad_locations_and_hidden_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            ws.mkdir()
            app = make_project(root / "apps" / "MyApp", "MyApp")
            bad_loc = root / "badloc"
            bad_loc.mkdir()
            palette_root = root / "palettes" / "p1" / "1.0"
            make_bundle(palette_root / "runtime" / "plugins" / "com.acme.pal_1.0.jar", "com.acme.pal")
            (palette_root / "runtime" / "plugins" / ".hidden").write_text("")
            tibco = root / "tibco"
            links = tibco / "bw" / "6.12" / "ext" / "palettes"
            links.mkdir(parents=True)
            (links / "a.link").write_text(
                "line-without-equals\n" f"location={bad_loc.as_uri()}/\n")
            (links / "b.link").write_text(f"location={palette_root.resolve().as_uri()}/\n")
            base = self._base(root, [self._ref(root / "system" / "com.acme.platform_1.0.jar")])
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=None):
                _ini, _dev, info = _extend_base_config(
                    base, config_dir, [app], tibco, "bw/6.12", workspace=ws)
            ini = (config_dir / "config.ini").read_text()
            self.assertEqual(info["palette_added"], 1)
            self.assertEqual(ini.count("com.acme.pal_1.0.jar"), 1)
            self.assertNotIn(".hidden", ini)

    def test_bootstrap_already_present_is_not_added_twice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            boot_name = "com.palettekit.engine.bootstrap_1.0.0.jar"
            base = self._base(root, [self._ref(root / "plugins" / boot_name)])
            config_dir = root / "config"
            with mock.patch("palettekit.engine_config.ensure_emf_bootstrap_bundle",
                            return_value=root / "plugins" / boot_name):
                _extend_base_config(base, config_dir, [], root / "tibco", "bw/6.12")
            ini = (config_dir / "config.ini").read_text()
            self.assertEqual(ini.count(boot_name), 1)


class RunTestCommandBranchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.out = self.root / "build"

    def _descriptor(self, root: Path, *, demo: bool = False) -> Path:
        demo_line = "demo:\n  appDir: bwapp\n" if demo else ""
        path = root / "palette.yaml"
        path.write_text(
            "palette:\n"
            "  name: DemoTools\n"
            "  package: com.acme.bw.demotools\n"
            "  version: 1.0.0\n"
            f"{demo_line}"
            "activities:\n"
            "  - name: PriceOrder\n"
            "    input:\n"
            "      - { name: orderId, type: string }\n",
            encoding="utf-8")
        return path

    def _demo_projects(self, demo: Path) -> None:
        make_project(demo / "PriceOrderDemo", "PriceOrderDemo",
                     "TIBCO-BW-ApplicationModule: META-INF/module.bwm\n")
        make_project(demo / "PriceOrderDemo.application", "PriceOrderDemo.application",
                     "TIBCO-BW-Application: META-INF/TIBCO.xml\n")

    def _run(self, descriptor: Path, *, bw_home: Path | None,
             bw_dir_value: Path | None = None, bw_dir_side_effect: object = None,
             **kwargs) -> tuple[int, str, mock.Mock, mock.Mock]:
        stdout = io.StringIO()
        with mock.patch("palettekit.bwinstall.bw_dir", return_value=bw_dir_value,
                        side_effect=bw_dir_side_effect) as bw_dir_mock, \
                mock.patch("palettekit.engine.main", return_value=7) as engine_main, \
                redirect_stdout(stdout):
            rc = engine_test_module.run_test_command(
                descriptor=descriptor, out=self.out, bw_home=bw_home, **kwargs)
        return rc, stdout.getvalue(), engine_main, bw_dir_mock

    def test_demo_dir_without_projects_returns_2(self) -> None:
        descriptor = self._descriptor(self.root)
        empty = self.root / "empty-demo"
        empty.mkdir()
        rc, out, engine_main, _bw = self._run(
            descriptor, bw_home=None, demo_dir=empty)
        self.assertEqual(rc, 2)
        self.assertIn("could not find a BW module + application", out)
        engine_main.assert_not_called()

    def test_missing_explicit_suite_returns_2_before_module_prints(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        rc, out, engine_main, _bw = self._run(
            descriptor, bw_home=None, suite_xml=self.root / "missing.xml")
        self.assertEqual(rc, 2)
        self.assertIn("suite XML not found:", out)
        self.assertNotIn("demo module:", out)
        engine_main.assert_not_called()

    def test_no_bwt_suite_is_none_and_instructions_printed(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        rc, out, engine_main, _bw = self._run(descriptor, bw_home=None)
        self.assertEqual(rc, 0)
        self.assertIn("demo module:", out)
        self.assertNotIn("[palettekit] test suite:", out)
        self.assertIn("(no .bwt tests found)", out)
        engine_main.assert_not_called()

    def test_dry_run_with_bw_home_prints_instructions_without_engine(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        rc, out, engine_main, bw_dir_mock = self._run(
            descriptor, bw_home=self.root / "tibco", dry_run=True)
        self.assertEqual(rc, 0)
        self.assertIn("headless engine is not available", out)
        engine_main.assert_not_called()
        bw_dir_mock.assert_not_called()

    def test_bw_dir_system_exit_prints_instructions_and_returns_0(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        rc, out, engine_main, _bw = self._run(
            descriptor, bw_home=self.root / "tibco",
            bw_dir_side_effect=SystemExit("no BW here"))
        self.assertEqual(rc, 0)
        self.assertIn("[palettekit] no BW here", out)
        self.assertIn("headless engine is not available", out)
        engine_main.assert_not_called()

    def test_engine_argv_with_workspace_suite_and_report(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        suite = self.root / "suite.xml"
        suite.write_text("<suite/>")
        workspace = self.root / "studio-ws"
        report_out = self.root / "report.xml"
        bw_home = self.root / "tibco"
        rc, _out, engine_main, _bw = self._run(
            descriptor, bw_home=bw_home,
            bw_dir_value=bw_home.resolve() / "bw" / "6.12",
            workspace=workspace, suite_xml=suite, report_out=report_out,
            port=18090, timeout=42)
        self.assertEqual(rc, 7)
        argv = engine_main.call_args.args[0]
        self.assertEqual(argv[:3], ["engine", "--tibco-home", str(bw_home.resolve())])
        self.assertEqual(argv[argv.index("--bw-home") + 1], str(Path("bw/6.12")))
        self.assertEqual(argv[argv.index("--port") + 1], "18090")
        self.assertEqual(argv[argv.index("--timeout") + 1], "42")
        self.assertEqual(argv[argv.index("--workspace") + 1], str(workspace))
        self.assertEqual(argv[argv.index("--source") + 1], "studio")
        self.assertEqual(argv[argv.index("--suite-xml") + 1], str(suite))
        self.assertEqual(argv[argv.index("--report-out") + 1], str(report_out))
        apps = [argv[i + 1] for i, a in enumerate(argv) if a == "--app"]
        self.assertEqual(len(apps), 2)

    def test_engine_argv_minimal_and_bw_outside_home_uses_absolute(self) -> None:
        descriptor = self._descriptor(self.root, demo=True)
        self._demo_projects(self.root / "bwapp")
        outside = Path("/elsewhere/bw")
        rc, _out, engine_main, _bw = self._run(
            descriptor, bw_home=self.root / "tibco", bw_dir_value=outside)
        self.assertEqual(rc, 7)
        argv = engine_main.call_args.args[0]
        self.assertEqual(argv[argv.index("--bw-home") + 1], str(outside))
        self.assertNotIn("--workspace", argv)
        self.assertNotIn("--suite-xml", argv)
        self.assertNotIn("--report-out", argv)

    def test_generate_demo_success_uses_generated_dir(self) -> None:
        descriptor = self._descriptor(self.root)
        generated = self.root / "generated"
        self._demo_projects(generated)
        stdout = io.StringIO()
        with mock.patch.object(engine_test_module, "_generate_demo",
                               return_value=(0, generated)) as gen, \
                redirect_stdout(stdout):
            rc = engine_test_module.run_test_command(
                descriptor=descriptor, out=self.out, bw_home=None, generate_demo=True)
        self.assertEqual(rc, 0)
        self.assertEqual(gen.call_args.kwargs["demo_dir"], None)
        self.assertIn("demo module:", stdout.getvalue())
        self.assertIn("generated", stdout.getvalue())

    def test_generate_demo_failure_rc_propagates(self) -> None:
        descriptor = self._descriptor(self.root)
        with mock.patch.object(engine_test_module, "_generate_demo", return_value=(2, None)):
            rc = engine_test_module.run_test_command(
                descriptor=descriptor, out=self.out, bw_home=None, generate_demo=True)
        self.assertEqual(rc, 2)

    def test_generate_demo_dry_run_returns_early(self) -> None:
        descriptor = self._descriptor(self.root)
        stdout = io.StringIO()
        with mock.patch.object(engine_test_module, "_generate_demo",
                               return_value=(0, self.root / "generated")), \
                redirect_stdout(stdout):
            rc = engine_test_module.run_test_command(
                descriptor=descriptor, out=self.out, bw_home=None,
                generate_demo=True, dry_run=True)
        self.assertEqual(rc, 0)
        self.assertNotIn("demo module:", stdout.getvalue())


class CompileProjectsBranchTest(unittest.TestCase):
    def test_narrowed_loop_exhaustion_falls_back_to_full_classpath(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            workspace = root / "ws"
            work = root / "work"
            work.mkdir()
            entries = []
            for i in range(11):
                jar = root / "jars" / f"pkg{i}.lib_1.0.0.jar"
                jar.parent.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(jar, "w") as zf:
                    zf.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
                    zf.writestr(f"pkg{i}/C{i}.class", b"x")
                entries.append(str(jar))
            project = workspace / "p.model.one"
            (project / "src").mkdir(parents=True)
            (project / "src" / "X.java").write_text("import pkg0.C0;\nclass X {}\n")
            calls: list[list[str]] = []

            def behaviour(javac: object, _work: object, _project: object,
                          _sources: list[str], classpath: list[str]) -> subprocess.CompletedProcess:
                calls.append(list(classpath))
                if all(entry in classpath for entry in entries):
                    return subprocess.CompletedProcess([], 0, "", "")
                attempt = len(calls) - 1
                return subprocess.CompletedProcess(
                    [], 1, "",
                    f"X.java:1: error: cannot access C\n"
                    f"  class file for pkg{attempt + 1}.C{attempt + 1} not found\n")

            with mock.patch.dict(os.environ, {"PALETTEKIT_CACHE_DIR": str(cache),
                                              "PALETTEKIT_FULL_CLASSPATH": "0"}), \
                    mock.patch.object(buildmod, "_bw_paths", lambda home: {"javac": Path("javac")}), \
                    mock.patch.object(buildmod, "_classpath", lambda home: list(entries)), \
                    mock.patch.object(buildmod, "_classpath_stamp", lambda home: ("t",)), \
                    mock.patch.object(buildmod, "_run_javac", behaviour):
                buildmod.compile_projects(workspace, Path("bw"), work)
            # 9 narrowed attempts (retries exhausted) + 1 full-classpath attempt
            self.assertEqual(len(calls), 10)
            self.assertEqual(calls[-1], entries)
            learned = json.loads(next(cache.glob("learned-classpath-*.json")).read_text())
            self.assertIn("pkg9.C9", learned["model"])
            self.assertNotIn("pkg10.C10", learned.get("model", []))


if __name__ == "__main__":
    unittest.main()
