"""Generated per-activity unit tests (``logic/test/<Activity>LogicTest.java``) and
``palettekit test --unit``.

The generation tests are pure text (no BW needed); the compile/run tests are
BW-dependent and skip through ``tests.bwenv`` when no installation is usable.
"""

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from palettekit import unit_test
from palettekit.cli import build_parser
from palettekit.cli import main as cli_main
from palettekit.descriptor import load
from palettekit.generator import render
from tests.bwenv import bw_home

ROOT = Path(__file__).resolve().parent.parent

ALL_KINDS = """palette:
  name: UnitDemo
  package: com.example.unitdemo
  namespace: http://ns.example.com/bw/palette/unitdemo
  version: 1.0.0
  provider: Example

activities:
  - name: Calc
    kind: sync
    description: Sync activity.
    properties:
      - { name: factor, label: Factor, default: "2" }
      - { name: mode, label: Mode }
    input:
      - { name: amount, type: decimal }
      - { name: count, type: int }
      - { name: note, type: string, optional: true }
      - name: owner
        type: object
        fields:
          - { name: id, type: long }
      - name: tags
        type: array
        itemName: tag
        itemType: string
      - name: rows
        type: array
        itemName: row
        fields:
          - { name: key, type: string }
    output:
      - { name: result, type: decimal }

  - name: Submit
    kind: async
    description: Async activity.
    properties:
      - { name: timeout, label: Timeout, type: int, default: "30" }
    input:
      - { name: payload, type: string }
    output:
      - { name: jobId, type: string }

  - name: Watch
    kind: starter
    description: Starter activity.
    properties:
      - { name: topic, label: Topic, default: "demo" }
    output:
      - { name: eventId, type: string }
      - { name: amount, type: double }
      - name: detail
        type: object
        fields:
          - { name: code, type: string }

  - name: Ping
    kind: signalin
    description: Signal-In activity.
    output:
      - { name: signalId, type: string }
"""

EVERY_TYPE = """palette:
  name: EveryType
  package: com.example.everytype
  namespace: http://ns.example.com/bw/palette/everytype
  version: 1.0.0
  provider: Example

activities:
  - name: AllSync
    kind: sync
    description: Every scalar field type.
    properties:
      - { name: label, label: Label, default: "demo" }
    input:
      - { name: text, type: string }
      - { name: secret, type: password }
      - { name: count, type: int }
      - { name: big, type: long }
      - { name: small, type: short }
      - { name: flag, type: boolean }
      - { name: price, type: decimal }
      - { name: ratio, type: double }
      - { name: score, type: float }
      - { name: day, type: date }
      - { name: moment, type: datetime }
      - { name: clock, type: time }
      - { name: link, type: anyuri }
      - { name: attachment, type: file }
      - { name: colour, type: string, enum: [RED, GREEN] }
      - { name: class, type: string }
      - name: nested
        type: object
        fields:
          - { name: innerCount, type: integer }
          - { name: innerFlag, type: bool, optional: true }
      - { name: tags, type: array, itemName: tag, itemType: int }
      - name: items
        type: array
        itemName: item
        fields:
          - { name: sku, type: string }
          - { name: qty, type: long }
    output:
      - { name: ok, type: boolean }
      - { name: message, type: string }

  - name: AllAsync
    kind: async
    description: Async with every scalar type.
    input:
      - { name: text, type: string }
      - { name: count, type: int }
      - { name: price, type: decimal }
    output:
      - { name: jobId, type: string }

  - name: AllStarter
    kind: starter
    description: Starter bean with every scalar type.
    output:
      - { name: text, type: string }
      - { name: count, type: long }
      - { name: when, type: datetime }
      - { name: price, type: decimal }
      - name: entries
        type: array
        itemName: entry
        fields:
          - { name: name, type: string }
"""


def _load(tmp: Path, text: str = ALL_KINDS):
    path = tmp / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return load(path), path


def _texts(tmp: Path, text: str = ALL_KINDS) -> dict[str, str]:
    descriptor, _ = _load(tmp, text)
    unit_test.ensure_unit_tests(descriptor)
    return {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted((tmp / "logic" / "test").glob("*.java"))
    }


class GenerationContentTest(unittest.TestCase):
    def test_sync_test_calls_typed_execute_with_sample_input(self):
        with tempfile.TemporaryDirectory() as td:
            texts = _texts(Path(td))
            sync = texts["CalcLogicTest.java"]
            self.assertIn("package com.example.unitdemo.palette.unitdemo.runtime.calc;", sync)
            self.assertIn("public class CalcLogicTest", sync)
            self.assertIn("org.junit.jupiter.api.Test", sync)
            self.assertIn("new CalcSynchronousActivity()", sync)
            self.assertIn("activity.execute(sampleInput())", sync)
            self.assertIn("assertNotNull(output)", sync)
            # descriptor defaults go through the generated model Factory
            self.assertIn("UnitDemoFactory.eINSTANCE.createCalc()", sync)
            self.assertIn('config.setFactor("2")', sync)
            # sample values for the field shapes
            self.assertIn('new BigDecimal("1.50")', sync)
            self.assertIn("setCount(1)", sync)
            self.assertIn("new CalcInput.Owner()", sync)
            self.assertIn("getTags().add(", sync)
            self.assertIn("getRows().add(", sync)
            # the exception-propagation test is present and self-skipping
            self.assertIn("logicExceptionPropagates", sync)
            self.assertIn("Assumptions.assumeTrue(thrown", sync)

    def test_async_test_starts_job_over_a_proxy_controller(self):
        with tempfile.TemporaryDirectory() as td:
            texts = _texts(Path(td))
            async_ = texts["SubmitLogicTest.java"]
            self.assertIn("new SubmitJob(", async_)
            self.assertIn("AsyncActivityController", async_)
            self.assertIn("java.lang.reflect.Proxy", async_)
            self.assertIn("setDone", async_)
            self.assertIn("activity.start(sampleInput(), job)", async_)
            self.assertIn("job.isDone()", async_)
            self.assertIn("job.isPending()", async_)

    def test_starter_and_signalin_tests_exercise_the_output_bean(self):
        with tempfile.TemporaryDirectory() as td:
            texts = _texts(Path(td))
            for name in ("WatchLogicTest.java", "PingLogicTest.java"):
                text = texts[name]
                self.assertIn("writeFields", text)
                self.assertIn("FragmentBuilder", text)
                self.assertIn("assertNotNull", text)
                # the engine-only emit/newEvent path is not invoked engine-free
                self.assertNotIn(".emit(", text)
            self.assertIn('config.setTopic("demo")', texts["WatchLogicTest.java"])
            self.assertIn("getEventId()", texts["WatchLogicTest.java"])

    def test_every_field_type_gets_a_sample_value(self):
        with tempfile.TemporaryDirectory() as td:
            texts = _texts(Path(td), EVERY_TYPE)
            sync = texts["AllSyncLogicTest.java"]
            for snippet in (
                'setText("sample-text")', 'setSecret("sample-secret")', "setCount(1)",
                "setBig(1L)", "setSmall((short) 1)", "setFlag(true)",
                'new BigDecimal("1.50")', "setRatio(1.5)", "setScore(1.5f)",
                'setDay("2024-01-15")', 'setMoment("2024-01-15T10:30:00")',
                'setClock("10:30:00")', 'setLink("sample-link")',
                'setAttachment("sample-attachment")', 'setColour("RED")',
                'setClass("sample-class")', "new AllSyncInput.Nested()",
                "getTags().add(1)", "getItems().add(",
            ):
                self.assertIn(snippet, sync)
            starter = texts["AllStarterLogicTest.java"]
            self.assertIn("getEntries().add(", starter)
            self.assertIn("writeFields", starter)


class OnceOnlyTest(unittest.TestCase):
    def test_stubs_are_created_once_and_never_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            descriptor, _ = _load(tmp)
            created = unit_test.ensure_unit_tests(descriptor)
            self.assertEqual(len(created), 4)
            mine = tmp / "logic" / "test" / "CalcLogicTest.java"
            text = mine.read_text(encoding="utf-8").replace(
                "public class CalcLogicTest", "public class CalcLogicTest { /* MINE */")
            mine.write_text(text, encoding="utf-8")

            again = unit_test.ensure_unit_tests(descriptor)
            self.assertEqual(mine.read_text(encoding="utf-8"), text)
            self.assertEqual(len(again), 4)

    def test_multi_activity_package_is_the_final_runtime_package(self):
        with tempfile.TemporaryDirectory() as td:
            texts = _texts(Path(td))
            self.assertIn(
                "package com.example.unitdemo.palette.unitdemo.runtime.calc;",
                texts["CalcLogicTest.java"])
            # single-activity palettes keep the unsuffixed package (covered by
            # the BW flow test on examples/property-rules below)
            self.assertIn(
                "com.example.unitdemo.palette.unitdemo.model.calc.unitdemo.UnitDemoFactory",
                texts["CalcLogicTest.java"])

    def test_test_files_are_not_copied_into_the_runtime_workspace(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            descriptor, _ = _load(tmp)
            unit_test.ensure_unit_tests(descriptor)
            render(descriptor, tmp / "ws")
            self.assertFalse(list((tmp / "ws").rglob("*LogicTest.java")))
            self.assertTrue((tmp / "logic" / "test" / "CalcLogicTest.java").is_file())

    def test_raw_async_logic_gets_a_raw_compatible_test(self):
        # examples/async-activity predates the typed base: its user class
        # extends AsyncActivity directly, so a typed start(...) call would
        # not even compile. The generated test must match the real class.
        descriptor = load(ROOT / "examples" / "async-activity" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            import shutil as _shutil
            work = Path(td)
            _shutil.copytree(ROOT / "examples" / "async-activity" / "logic", work / "logic")
            text = unit_test.render_unit_test(descriptor, descriptor.activity, logic_dir=work / "logic")
            self.assertIn("activity.execute(null, null,", text)
            self.assertNotIn("activity.start(sampleInput(), job)", text)


class MissingAndErrorsTest(unittest.TestCase):
    def test_missing_bw_home_is_an_actionable_error_not_a_traceback(self):
        with tempfile.TemporaryDirectory() as td:
            _, path = _load(Path(td))
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = unit_test.run_unit_tests(
                    descriptor=path, bw_home=None, out=Path(td) / "build")
            self.assertEqual(rc, 1)
            self.assertIn("--bw-home", out.getvalue() + err.getvalue())
            self.assertNotIn("Traceback", out.getvalue() + err.getvalue())

    def test_no_generated_tests_is_a_clear_message(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            (tmp / "custom").mkdir()
            text = ALL_KINDS.replace(
                "  - name: Calc\n    kind: sync\n",
                f"  - name: Calc\n    kind: sync\n    runtimeTemplate: {tmp / 'custom'}\n")
            # only the custom-template activity remains testless if we drop the rest
            text = text.split("  - name: Submit")[0]
            _, path = _load(tmp, text)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                rc = unit_test.run_unit_tests(
                    descriptor=path, bw_home=Path(td) / "no-bw", out=tmp / "build")
            self.assertEqual(rc, 1)
            self.assertIn("no unit tests", (out.getvalue() + err.getvalue()).lower())

    def test_cli_parser_has_the_unit_flag(self):
        args = build_parser().parse_args(["test", "--unit", "-d", "palette.yaml"])
        self.assertTrue(args.unit)
        args = build_parser().parse_args(["test", "-d", "palette.yaml"])
        self.assertFalse(args.unit)


@unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
class BwFlowTest(unittest.TestCase):
    def test_junit_jars_are_found_under_bw_home(self):
        jars = unit_test.find_junit_jars(bw_home())
        names = {p.name.split("_")[0] for p in jars}
        for expected in ("junit-jupiter-api", "junit-jupiter-engine",
                         "junit-platform-launcher", "junit-platform-engine",
                         "junit-platform-commons"):
            self.assertTrue(any(n.startswith(expected) for n in names), names)

    def test_every_field_type_descriptor_passes_test_unit_flow(self):
        with tempfile.TemporaryDirectory() as td:
            _, path = _load(Path(td), EVERY_TYPE)
            rc = unit_test.run_unit_tests(
                descriptor=path, bw_home=bw_home(), out=Path(td) / "build")
            self.assertEqual(rc, 0)
            self.assertTrue((Path(td) / "logic" / "test" / "AllSyncLogicTest.java").is_file())

    def test_whole_cli_flow_on_a_small_example(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td) / "property-rules"
            shutil.copytree(ROOT / "examples" / "property-rules", work)
            out_text, err_text = io.StringIO(), io.StringIO()
            with redirect_stdout(out_text), redirect_stderr(err_text):
                rc = cli_main(["test", "--unit", "-d", str(work / "palette.yaml"),
                               "--bw-home", str(bw_home()), "-o", str(Path(td) / "build")])
            output = out_text.getvalue() + err_text.getvalue()
            self.assertEqual(rc, 0, output)
            self.assertIn("passed", output)
            self.assertTrue((work / "logic" / "test" / "FetchDataLogicTest.java").is_file())
            self.assertNotIn("Traceback", output)

            # second run reuses the built workspace and still passes
            out_text2, err_text2 = io.StringIO(), io.StringIO()
            with redirect_stdout(out_text2), redirect_stderr(err_text2):
                rc2 = cli_main(["test", "--unit", "-d", str(work / "palette.yaml"),
                                "--bw-home", str(bw_home()), "-o", str(Path(td) / "build")])
            output2 = out_text2.getvalue() + err_text2.getvalue()
            self.assertEqual(rc2, 0, output2)
            self.assertIn("reusing built workspace", output2)


if __name__ == "__main__":
    unittest.main()
