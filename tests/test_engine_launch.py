"""Engine launch flags: test mode is opt-in, and the Log activity reaches the console."""

import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from palettekit import engine_launch as el
from palettekit.errors import EngineConfigurationError

LOGBACK = """<configuration>
  <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender"/>
  <appender name="APPLICATION-FILE" class="ch.qos.logback.classic.sift.SiftingAppender"/>
  <logger name="com.tibco.bw.palette.generalactivities.Log">
    <level value="DEBUG"/>
\t<appender-ref ref="APPLICATION-FILE"/>
  </logger>
  <logger name="com.tibco.bw.palette">
    <level value="ERROR"/>
  </logger>
  <root level="ERROR"><appender-ref ref="STDOUT"/></root>
</configuration>
"""


def make_home(root: Path, logback: str | None = LOGBACK) -> Path:
    cfg = root / "bw" / "6.13" / "config" / "design" / "logback"
    cfg.mkdir(parents=True)
    if logback is not None:
        (cfg / "logback.xml").write_text(logback, encoding="utf-8")
    return root


def launch_args(home: Path, **extra) -> argparse.Namespace:
    values = dict(tibco_home=str(home), bw_home="bw/6.13", port=8091, engine_cmd=None,
                  skip_init_main=False, skip_init_non_test=False, independent_startup=False,
                  custom_args_file=None, suite_xml=None, test_mode=False)
    values.update(extra)
    return argparse.Namespace(**values)


class LaunchFlagsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = make_home(self.root / "tibco")
        self.config = self.root / "cfg"
        self.config.mkdir()
        patches = [mock.patch.object(el, "discover_java", lambda *a: Path("java")),
                   mock.patch.object(el, "discover_launcher", lambda *a: Path("launcher.jar")),
                   mock.patch.object(el, "detect_os", lambda: "win")]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, **extra):
        return el.build_launch_config(launch_args(self.home, **extra), self.config)[0]

    def test_template_does_not_enable_test_mode(self):
        self.assertFalse(any("engine.test.mode" in a for a in el.default_template("win")))

    def test_plain_run_leaves_process_starters_working(self):
        argv = self.argv()
        self.assertFalse(any("engine.test.mode" in a for a in argv))
        self.assertFalse(any("mavenTesting" in a for a in argv))

    def test_suite_run_turns_on_test_mode_and_the_bwut_service(self):
        argv = self.argv(suite_xml="suite.xml")
        self.assertIn("-Dengine.test.mode=true", argv)
        self.assertIn("-Dbw.mavenTesting.enabled=true", argv)

    def test_explicit_test_mode_flag(self):
        argv = self.argv(test_mode=True)
        self.assertIn("-Dengine.test.mode=true", argv)
        self.assertIn("-Dbw.mavenTesting.enabled=true", argv)

    def test_flags_go_before_the_launcher_classpath(self):
        argv = self.argv(test_mode=True)
        self.assertLess(argv.index("-Dengine.test.mode=true"), argv.index("-classpath"))

    def test_logback_override_is_used_and_custom_args_still_win(self):
        custom = self.root / "args.txt"
        custom.write_text("-Dlogback.configurationFile=/mine.xml\n")
        argv = self.argv(custom_args_file=str(custom))
        ours = [i for i, a in enumerate(argv) if a.startswith("-Dlogback.configurationFile=")]
        self.assertGreaterEqual(len(ours), 2)
        self.assertEqual(argv[ours[-1]], "-Dlogback.configurationFile=/mine.xml")
        self.assertTrue(argv[ours[-2]].endswith("/cfg/logback.xml"))

    def test_missing_bw_logback_keeps_the_default(self):
        home = make_home(self.root / "other", logback=None)
        argv = el.build_launch_config(launch_args(home), self.config)[0]
        self.assertEqual(sum(a.startswith("-Dlogback.configurationFile=") for a in argv), 1)


class ConsoleLogbackTest(unittest.TestCase):
    def test_log_activity_goes_to_the_console_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = make_home(root / "tibco")
            cfg = root / "cfg"
            cfg.mkdir()
            out = el.write_console_logback(cfg, home, "bw/6.13")
            text = out.read_text(encoding="utf-8")
            self.assertIn('<logger name="com.tibco.bw.palette.generalactivities.Log" additivity="false">', text)
            log_block = text[text.index("generalactivities.Log"):text.index("</logger>")]
            self.assertIn('ref="STDOUT"', log_block)
            self.assertNotIn("APPLICATION-FILE", log_block)
            self.assertIn('<appender name="APPLICATION-FILE"', text)    # the appender itself stays defined

    def test_unexpected_file_shape_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = make_home(root / "tibco", logback="<configuration/>")
            cfg = root / "cfg"
            cfg.mkdir()
            self.assertIsNone(el.write_console_logback(cfg, home, "bw/6.13"))
            self.assertFalse((cfg / "logback.xml").exists())


class _FakeStdout:
    def __init__(self, lines):
        self._lines = list(lines)

    def readline(self):
        return self._lines.pop(0) if self._lines else ""


class _FakeProc:
    def __init__(self, lines, poll_result=0):
        self.stdout = _FakeStdout(lines)
        self._poll_result = poll_result

    def poll(self):
        return self._poll_result


class DefaultTemplateTest(unittest.TestCase):
    def pair_after(self, argv, flag):
        return argv[argv.index(flag) + 1]

    def test_windows_os_and_ws(self):
        argv = el.default_template("win")
        self.assertEqual(self.pair_after(argv, "-os"), "win")
        self.assertEqual(self.pair_after(argv, "-ws"), "win32")

    def test_mac_os_is_macosx_and_ws_is_cocoa(self):
        argv = el.default_template("mac")
        self.assertEqual(self.pair_after(argv, "-os"), "macosx")
        self.assertEqual(self.pair_after(argv, "-ws"), "cocoa")

    def test_other_os_passes_through_with_gtk(self):
        for os_name in ("unix", "linux", ""):
            with self.subTest(os_name=os_name):
                argv = el.default_template(os_name)
                self.assertEqual(self.pair_after(argv, "-os"), os_name)
                self.assertEqual(self.pair_after(argv, "-ws"), "gtk")

    def test_arch_follows_platform_machine(self):
        for machine, expected in (("arm64", "aarch64"), ("aarch64", "aarch64"),
                                  ("ARM64", "aarch64"), ("x86_64", "x86_64"),
                                  ("amd64", "x86_64")):
            with self.subTest(machine=machine):
                with mock.patch.object(el.platform, "machine", return_value=machine):
                    argv = el.default_template("win")
                self.assertEqual(self.pair_after(argv, "-arch"), expected)

    def test_tail_and_launcher_invocation(self):
        argv = el.default_template("win")
        self.assertEqual(argv[-3:], ["-consoleLog", "-console", "-clean"])
        self.assertEqual(self.pair_after(argv, "-classpath"), "%%LAUNCHER_JAR%%")
        self.assertIn("org.eclipse.equinox.launcher.Main", argv)
        self.assertIn("-Dbw.appnode=BWEclipseAppNode", argv)
        self.assertIn("-Xmx2048m", argv)

    def test_each_call_returns_a_fresh_list(self):
        first = el.default_template("win")
        first.append("mutated")
        self.assertNotIn("mutated", el.default_template("win"))


class BuildLaunchConfigExtraTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.home = make_home(self.root / "tibco")
        self.config = self.root / "cfg"
        self.config.mkdir()
        patches = [mock.patch.object(el, "discover_java", lambda *a: Path("java")),
                   mock.patch.object(el, "discover_launcher", lambda *a: Path("launcher.jar")),
                   mock.patch.object(el, "detect_os", lambda: "win")]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)

    def argv_and_info(self, **extra):
        return el.build_launch_config(launch_args(self.home, **extra), self.config)

    def test_engine_cmd_override_skips_tibco_discovery(self):
        def boom(*_args):
            raise AssertionError("discovery must not run for an engine-cmd override")

        with mock.patch.object(el, "discover_java", boom), \
                mock.patch.object(el, "discover_launcher", boom):
            argv, info = el.build_launch_config(
                launch_args(self.home, engine_cmd="java -jar engine.jar --flag"), self.config)
        self.assertEqual(argv, ["java", "-jar", "engine.jar", "--flag"])
        self.assertEqual(info, {"java": "java", "launcher": "(engine-cmd override)", "os": "win",
                                "tibco_home": str(self.home), "bw_home": "bw/6.13",
                                "config_dir": str(self.config)})

    def test_engine_cmd_override_quotes_are_respected(self):
        argv, _info = el.build_launch_config(
            launch_args(self.home, engine_cmd="python -m mock_engine --name 'a b'"), self.config)
        self.assertEqual(argv, ["python", "-m", "mock_engine", "--name", "a b"])

    def test_engine_cmd_whitespace_only_gives_empty_argv_and_java(self):
        argv, info = el.build_launch_config(launch_args(self.home, engine_cmd="   "), self.config)
        self.assertEqual(argv, [])
        self.assertEqual(info["java"], "")

    def test_engine_cmd_override_with_no_tibco_home_reports_empty_string(self):
        _argv, info = el.build_launch_config(
            launch_args(self.home, engine_cmd="engine", tibco_home=None), self.config)
        self.assertEqual(info["tibco_home"], "")

    def test_missing_java_raises_configuration_error(self):
        with mock.patch.object(el, "discover_java", return_value=None), \
                self.assertRaises(EngineConfigurationError) as ctx:
            self.argv_and_info()
        self.assertEqual(str(ctx.exception), "could not locate tibcojre/java under TIBCO_HOME")

    def test_missing_launcher_raises_configuration_error(self):
        with mock.patch.object(el, "discover_launcher", return_value=None), \
                self.assertRaises(EngineConfigurationError) as ctx:
            self.argv_and_info()
        self.assertEqual(str(ctx.exception),
                         "could not locate org.eclipse.equinox.launcher_*.jar under TIBCO_HOME")

    def test_skip_init_and_independent_flags_go_before_classpath(self):
        argv, _info = self.argv_and_info(skip_init_main=True, skip_init_non_test=True,
                                         independent_startup=True)
        flags = ["-Dbw.unittest.skipinit.mainprocessactivities=true",
                 "-Dbw.unittest.skipinit.allnontestprocessactivities=true",
                 "-Dbw.independent.component.startup=true"]
        classpath = argv.index("-classpath")
        for flag in flags:
            self.assertLess(argv.index(flag), classpath)
        self.assertEqual([argv.index(f) for f in flags], sorted(argv.index(f) for f in flags))

    def test_each_skip_flag_on_its_own(self):
        cases = (("skip_init_main", "-Dbw.unittest.skipinit.mainprocessactivities=true"),
                 ("skip_init_non_test", "-Dbw.unittest.skipinit.allnontestprocessactivities=true"),
                 ("independent_startup", "-Dbw.independent.component.startup=true"))
        for field, flag in cases:
            with self.subTest(field=field):
                argv, _info = self.argv_and_info(**{field: True})
                self.assertIn(flag, argv)
                self.assertLess(argv.index(flag), argv.index("-classpath"))

    def test_custom_args_file_comments_and_blank_lines_are_dropped(self):
        custom = self.root / "args.txt"
        custom.write_text("# a comment\n\n  -Dfoo=bar  \n   # indented comment\n-Dsecond=2\n",
                          encoding="utf-8")
        argv, _info = self.argv_and_info(custom_args_file=str(custom))
        self.assertIn("-Dfoo=bar", argv)
        self.assertIn("-Dsecond=2", argv)
        self.assertFalse(any("#" in arg for arg in argv))
        self.assertLess(argv.index("-Dfoo=bar"), argv.index("-classpath"))

    def test_missing_custom_args_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.argv_and_info(custom_args_file=str(self.root / "missing-args.txt"))

    def test_placeholders_are_substituted_and_info_is_reported(self):
        argv, info = self.argv_and_info()
        self.assertEqual(argv[0], "java")
        self.assertEqual(argv[argv.index("-classpath") + 1], "launcher.jar")
        self.assertIn("-Dorg.osgi.service.http.port=8091", argv)
        self.assertIn(f"-DTIBCO_HOME={self.home.resolve()}", argv)
        self.assertFalse(any("%%" in arg for arg in argv))
        self.assertEqual(info, {"java": "java", "launcher": "launcher.jar", "os": "win",
                                "tibco_home": str(self.home.resolve()), "bw_home": "bw/6.13",
                                "config_dir": str(self.config)})

    def test_missing_test_mode_attributes_default_to_plain_run(self):
        args = argparse.Namespace(tibco_home=str(self.home), bw_home="bw/6.13", port=8091,
                                  engine_cmd=None, skip_init_main=False, skip_init_non_test=False,
                                  independent_startup=False, custom_args_file=None)
        argv, _info = el.build_launch_config(args, self.config)
        self.assertFalse(any("engine.test.mode" in arg for arg in argv))


class ConsoleLogbackExtraTest(unittest.TestCase):
    def test_missing_source_file_returns_none_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "cfg"
            cfg.mkdir()
            self.assertIsNone(el.write_console_logback(cfg, root / "tibco", "bw/6.13"))
            self.assertFalse((cfg / "logback.xml").exists())

    def test_leading_slash_bw_home_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = make_home(root / "tibco")
            cfg = root / "cfg"
            cfg.mkdir()
            out = el.write_console_logback(cfg, home, "/bw/6.13")
            self.assertEqual(out, cfg / "logback.xml")
            self.assertTrue(out.exists())

    def test_empty_bw_home_uses_tibco_home_directly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "tibco"
            source_dir = home / "config/design/logback"
            source_dir.mkdir(parents=True)
            (source_dir / "logback.xml").write_text(LOGBACK, encoding="utf-8")
            cfg = root / "cfg"
            cfg.mkdir()
            out = el.write_console_logback(cfg, home, "")
            self.assertEqual(out, cfg / "logback.xml")
            self.assertIn('additivity="false"', out.read_text(encoding="utf-8"))

    def test_only_the_first_matching_logger_is_patched(self):
        block = ('<logger name="com.tibco.bw.palette.generalactivities.Log">'
                 '<appender-ref ref="APPLICATION-FILE"/></logger>')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = make_home(root / "tibco", logback=f"<configuration>{block}{block}</configuration>")
            cfg = root / "cfg"
            cfg.mkdir()
            out = el.write_console_logback(cfg, home, "bw/6.13")
            text = out.read_text(encoding="utf-8")
            self.assertEqual(text.count('additivity="false"'), 1)
            self.assertEqual(text.count('<appender-ref ref="STDOUT"/>'), 1)


class LaunchWaitForReadyAppTest(unittest.TestCase):
    ready = "x TIBCO-THOR-FRWK-300006 Started BW Application [MyApp.application:1.0]\n"
    other = "x TIBCO-THOR-FRWK-300006 Started BW Application [Other.application:1.0]\n"
    impaired = "x TIBCO-THOR-FRWK-300019 Application [MyApp.application] is impaired\n"

    def wait(self, proc, app_names=("MyApp.application",), timeout_minutes=1.0):
        out = io.StringIO()
        with redirect_stdout(out):
            result = el.wait_for_ready_app(proc, timeout_minutes, list(app_names))
        return result, out.getvalue()

    def test_ready_for_matching_app(self):
        result, out = self.wait(_FakeProc(["booting\n", self.ready]))
        self.assertEqual(result, (True, False, self.ready.strip(), ""))
        self.assertEqual(out, "booting\n" + self.ready)

    def test_ready_for_any_app_when_no_names_given(self):
        result, _out = self.wait(_FakeProc([self.other]), app_names=())
        self.assertEqual(result, (True, False, self.other.strip(), ""))

    def test_other_app_ready_is_ignored_until_matching_app_starts(self):
        result, _out = self.wait(_FakeProc([self.other, self.ready]))
        self.assertEqual(result, (True, False, self.ready.strip(), ""))

    def test_impaired_before_ready_is_reported(self):
        result, _out = self.wait(_FakeProc([self.impaired, self.ready]))
        self.assertEqual(result, (True, True, self.ready.strip(), self.impaired.strip()))

    def test_impaired_then_eof_reports_impaired_not_ready(self):
        result, _out = self.wait(_FakeProc([self.impaired]))
        self.assertEqual(result, (False, True, "", self.impaired.strip()))

    def test_process_exit_without_output_returns_not_ready(self):
        result, _out = self.wait(_FakeProc([], poll_result=7))
        self.assertEqual(result, (False, False, "", ""))

    def test_ready_token_without_ready_text_is_ignored(self):
        result, _out = self.wait(_FakeProc(["TIBCO-THOR-FRWK-300006 starting\n"]))
        self.assertEqual(result, (False, False, "", ""))

    def test_impaired_token_without_impaired_word_is_ignored(self):
        result, _out = self.wait(_FakeProc(["TIBCO-THOR-FRWK-300019 broken\n"]))
        self.assertEqual(result, (False, False, "", ""))

    def test_deadline_passes_while_process_stays_silent(self):
        result, _out = self.wait(_FakeProc([], poll_result=None), timeout_minutes=-1)
        self.assertEqual(result, (False, False, "", ""))

    def test_empty_reads_sleep_until_output_arrives(self):
        sleeps = []
        with mock.patch.object(el.time, "sleep", sleeps.append):
            result, _out = self.wait(_FakeProc(["", self.ready], poll_result=None))
        self.assertEqual(result, (True, False, self.ready.strip(), ""))
        self.assertEqual(sleeps, [0.1])

    def test_missing_stdout_is_an_assertion_error(self):
        proc = _FakeProc([])
        proc.stdout = None
        with self.assertRaises(AssertionError):
            el.wait_for_ready_app(proc, 1.0, ["MyApp.application"])


if __name__ == "__main__":
    unittest.main()
