"""Engine launch flags: test mode is opt-in, and the Log activity reaches the console."""

import argparse
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palettekit import engine_launch as el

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


if __name__ == "__main__":
    unittest.main()
