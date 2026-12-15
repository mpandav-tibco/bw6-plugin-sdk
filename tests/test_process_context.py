"""``processContext()`` on the generated sync/async activity bases.

The typed logic entry points (``execute(input)`` / ``start(input, job)``)
keep their abstract signatures, so pre-existing user classes compile
unchanged; the raw BW ``ProcessContext<N>`` the engine passes to the
generated base is exposed through a ``ThreadLocal``-backed accessor that
is set before the typed call and cleared in a ``finally`` block.  A
starter/signalin has no process instance (its lifecycle carries an
``EventSourceContext``, not a ``ProcessContext``), so its base must not
gain the accessor.

The compile tests are BW-dependent and skip through ``tests.bwenv`` when
no installation is usable; they run BW's own JDK 17 ``javac`` (the
``javac`` on ``PATH`` may be too old to read BW 6.13 class files).
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from palettekit import unit_test
from palettekit.descriptor import Field, load
from palettekit.logic_codegen import render_sync_logic
from palettekit.logic_codegen_async import render_async_logic, render_starter_logic
from tests.bwenv import bw_home, missing_classes, require_classes

ROOT = Path(__file__).resolve().parent.parent

BW_CLASSES = (
    "com.tibco.bw.runtime.ActivityFault",
    "com.tibco.bw.runtime.ActivityLifecycleFault",
    "com.tibco.bw.runtime.ActivityRetryableFault",
    "com.tibco.bw.runtime.AsyncActivity",
    "com.tibco.bw.runtime.AsyncActivityController",
    "com.tibco.bw.runtime.AsyncActivityCompletionNotifier",
    "com.tibco.bw.runtime.ProcessContext",
    "com.tibco.bw.runtime.SyncActivity",
    "com.tibco.bw.runtime.annotation.Property",
    "org.genxdm.Model",
    "org.genxdm.ProcessingContext",
    "org.genxdm.io.FragmentBuilder",
)

ACCESSOR = "protected final ProcessContext<N> processContext()"
THREADLOCAL = "private final ThreadLocal<ProcessContext<N>> currentProcessContext"


def _field(name: str, type_: str = "string", **kw) -> Field:
    return Field(name=name, type=type_, **kw)


def _sync_sources(stub_body: str | None = None):
    return render_sync_logic(
        package="com.example.pc.runtime", activity="Calc", constants="PCConstants",
        model_type="com.example.pc.model.Calc", runtime_class="CalcSynchronousActivity",
        input_fields=[_field("amount", "decimal")],
        output_fields=[_field("result", "decimal")],
        property_getters=[], stub_body=stub_body)


def _async_sources():
    return render_async_logic(
        package="com.example.pc.runtime", activity="Submit", constants="PCConstants",
        model_type="com.example.pc.model.Submit", runtime_class="SubmitAsynchronousActivity",
        input_fields=[_field("payload")], output_fields=[_field("jobId")],
        property_getters=[])


def _starter_sources():
    return render_starter_logic(
        package="com.example.pc.runtime", activity="Watch", constants="PCConstants",
        model_type="com.example.pc.model.Watch", runtime_class="WatchEventSource",
        output_fields=[_field("eventId")], property_getters=[])


def _between(text: str, start: str, end: str) -> str:
    return text.split(start, 1)[1].split(end, 1)[0]


class SyncProcessContextTest(unittest.TestCase):
    def test_base_exposes_a_threadlocal_accessor(self):
        base = _sync_sources().generated["CalcActivityBase.java"]
        self.assertIn(THREADLOCAL, base)
        self.assertIn(ACCESSOR, base)
        self.assertIn("return currentProcessContext.get();", base)
        # a plain field would leak one job's context into a concurrent job
        self.assertNotIn("private ProcessContext<N> currentProcessContext;", base)
        self.assertNotIn("volatile ProcessContext<N> currentProcessContext", base)
        # documented null outside an execution, and the useful accessors listed
        self.assertIn("or {@code null} outside an execution", base)
        for accessor in ("getJobId()", "getProcessInstanceId()", "getProcessId()",
                         "getActivityExecutionId()", "getProcessName()",
                         "getXMLProcessingContext()", "getProcessResource(",
                         "getJobResource(", "getTrackingInfo()"):
            self.assertIn(accessor, base)

    def test_set_before_the_typed_call_and_cleared_in_finally(self):
        base = _sync_sources().generated["CalcActivityBase.java"]
        set_at = base.index("currentProcessContext.set(processContext);")
        call_at = base.index("final CalcOutput out = execute(in);")
        remove_at = base.index("currentProcessContext.remove();", call_at)
        finally_at = base.rindex("} finally {", 0, remove_at)
        self.assertLess(set_at, call_at)
        self.assertLess(call_at, finally_at)
        self.assertLess(finally_at, remove_at)
        # the abstract typed signature is unchanged: existing logic compiles
        self.assertIn("protected abstract CalcOutput execute(CalcInput input) throws Exception;",
                      base)

    def test_stub_javadoc_mentions_the_accessor(self):
        stub = _sync_sources().stub
        self.assertIn("processContext()", stub)


class AsyncProcessContextTest(unittest.TestCase):
    def test_base_exposes_a_threadlocal_accessor(self):
        base = _async_sources().generated["SubmitActivityBase.java"]
        self.assertIn(THREADLOCAL, base)
        self.assertIn(ACCESSOR, base)
        self.assertIn("return currentProcessContext.get();", base)
        self.assertNotIn("private ProcessContext<N> currentProcessContext;", base)
        self.assertIn("or {@code null} outside an execution", base)
        for accessor in ("getJobId()", "getProcessInstanceId()", "getXMLProcessingContext()"):
            self.assertIn(accessor, base)

    def test_set_around_start_and_cleared_in_finally(self):
        base = _async_sources().generated["SubmitActivityBase.java"]
        execute = _between(base, "public void execute(", "public N postExecute(")
        set_at = execute.index("currentProcessContext.set(processContext);")
        call_at = execute.index("start(in, job);")
        remove_at = execute.index("currentProcessContext.remove();", call_at)
        self.assertLess(set_at, call_at)
        self.assertIn("} finally {", execute[call_at:remove_at])
        self.assertIn("protected abstract void start(SubmitInput input, SubmitJob job)"
                      " throws Exception;", base)

    def test_set_around_post_execute_and_cleared_in_finally(self):
        base = _async_sources().generated["SubmitActivityBase.java"]
        post = _between(base, "public N postExecute(", "public void cancel(")
        self.assertIn("currentProcessContext.set(processContext);", post)
        self.assertIn("} finally {", post)
        self.assertIn("currentProcessContext.remove();", post)
        self.assertLess(post.index("currentProcessContext.set(processContext);"),
                        post.index("currentProcessContext.remove();"))

    def test_set_around_on_cancel_and_cleared_in_finally(self):
        base = _async_sources().generated["SubmitActivityBase.java"]
        cancel = _between(base, "public void cancel(", "protected void onCancel()")
        self.assertIn("currentProcessContext.set(processContext);", cancel)
        self.assertIn("onCancel();", cancel)
        self.assertIn("currentProcessContext.remove();", cancel)

    def test_stub_javadoc_mentions_the_accessor(self):
        self.assertIn("processContext()", _async_sources().stub)


class StarterProcessContextTest(unittest.TestCase):
    def test_starter_base_has_no_process_context(self):
        # An event source creates the process instance per event: its
        # lifecycle carries an EventSourceContext (inherited field), never
        # a ProcessContext, so there is nothing to expose.
        sources = _starter_sources()
        base = sources.generated["WatchActivityBase.java"]
        self.assertIn("extends EventSource<N>", base)
        self.assertNotIn("processContext()", base)
        self.assertNotIn("ProcessContext", base)
        self.assertNotIn("processContext()", sources.stub)


DESCRIPTOR = """palette:
  name: PcDemo
  package: com.example.pcdemo
  namespace: http://ns.example.com/bw/palette/pcdemo
  version: 1.0.0
  provider: Example

activities:
  - name: Calc
    kind: sync
    description: Sync activity.
    input:
      - { name: amount, type: decimal }
    output:
      - { name: result, type: decimal }

  - name: Submit
    kind: async
    description: Async activity.
    input:
      - { name: payload, type: string }
    output:
      - { name: jobId, type: string }

  - name: Watch
    kind: starter
    description: Starter activity.
    output:
      - { name: eventId, type: string }
"""


class UnitTestStubCommentTest(unittest.TestCase):
    def _texts(self, tmp: Path) -> dict[str, str]:
        path = tmp / "palette.yaml"
        path.write_text(DESCRIPTOR, encoding="utf-8")
        descriptor = load(path)
        unit_test.ensure_unit_tests(descriptor)
        return {p.name: p.read_text(encoding="utf-8")
                for p in sorted((tmp / "logic" / "test").glob("*.java"))}

    def test_sync_and_async_stubs_document_the_null_context(self):
        # Engine-free tests call the typed entry directly, so no engine
        # ever sets the ThreadLocal: processContext() is null there.
        with tempfile.TemporaryDirectory() as td:
            texts = self._texts(Path(td))
            for name in ("CalcLogicTest.java", "SubmitLogicTest.java"):
                text = texts[name]
                self.assertIn("processContext() is null", text, name)
                self.assertIn("assertNull(activity.processContext())", text, name)

    def test_starter_stub_has_no_such_call(self):
        with tempfile.TemporaryDirectory() as td:
            texts = self._texts(Path(td))
            self.assertNotIn("activity.processContext()", texts["WatchLogicTest.java"])


def _bw_javac(test: unittest.TestCase) -> tuple[Path, list[str]]:
    """BW's bundled javac plus the compile classpath (skips when unusable)."""
    home = bw_home()
    if home is None:
        test.skipTest("needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    from palettekit import build as buildmod

    javac = buildmod._find_jre_bin(home, "javac")
    if not javac.is_file():
        test.skipTest(f"BW install at {home} has no usable javac ({javac})")
    missing = missing_classes(str(home), BW_CLASSES)
    if missing:
        test.skipTest(f"BW install at {home} lacks {', '.join(missing)}")
    # require_classes also honours a javac on PATH; the classpath itself is
    # BW's own (_classpath), and compilation below uses BW's javac.
    classpath = require_classes(test, BW_CLASSES, home)
    return javac, classpath


def _compile(test: unittest.TestCase, files: dict[str, str]) -> None:
    javac, classpath = _bw_javac(test)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        src = tmp / "src"
        src.mkdir()
        for filename, text in files.items():
            (src / filename).write_text(text, encoding="utf-8")
        out = tmp / "out"
        out.mkdir()
        proc = _javac_run(javac, out, classpath, sorted(src.glob("*.java")))
        test.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


def _javac_run(javac: Path, out: Path, classpath, sources) -> subprocess.CompletedProcess:
    def quote(value) -> str:
        return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = ["-d", quote(out), "-cp", quote(os.pathsep.join(classpath))]
    lines += [quote(source) for source in sources]
    with tempfile.TemporaryDirectory() as td:
        argfile = Path(td) / "javac.args"
        argfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return subprocess.run([str(javac), f"@{argfile}"],
                              capture_output=True, text=True, check=False)


def _with_stubs(sources, model_simple: str, model_pkg: str) -> dict[str, str]:
    files = dict(sources.generated)
    files[sources.stub_name] = sources.stub
    files[f"{model_simple}.java"] = f"package {model_pkg};\npublic class {model_simple} {{ }}\n"
    files["PCConstants.java"] = ("package com.example.pc.runtime;\n"
                                  "public interface PCConstants { }\n")
    return files


@unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
class CompileTest(unittest.TestCase):
    """Pre-existing logic (never calling processContext()) and logic that
    does call it both compile against the regenerated bases."""

    def test_sync_logic_without_the_accessor_still_compiles(self):
        files = _with_stubs(_sync_sources(), "Calc", "com.example.pc.model")
        _compile(self, files)

    def test_sync_logic_calling_process_context_compiles(self):
        body = ("final CalcOutput output = new CalcOutput();\n"
                "        final com.tibco.bw.runtime.ProcessContext<N> ctx = processContext();\n"
                "        output.setResult(ctx == null ? input.getAmount()\n"
                "                : input.getAmount().add(java.math.BigDecimal.ZERO));\n"
                "        return output;")
        files = _with_stubs(_sync_sources(stub_body=body), "Calc", "com.example.pc.model")
        _compile(self, files)

    def test_async_logic_calling_process_context_compiles(self):
        sources = _async_sources()
        stub = sources.stub.replace(
            "job.complete(output);",
            "final String pcJob = processContext() == null ? \"none\""
            " : processContext().getJobId();\n"
            "        job.complete(output);")
        self.assertIn("processContext().getJobId()", stub)
        files = _with_stubs(sources, "Submit", "com.example.pc.model")
        files[sources.stub_name] = stub
        _compile(self, files)

    def test_async_logic_without_the_accessor_still_compiles(self):
        files = _with_stubs(_async_sources(), "Submit", "com.example.pc.model")
        _compile(self, files)


if __name__ == "__main__":
    unittest.main()
