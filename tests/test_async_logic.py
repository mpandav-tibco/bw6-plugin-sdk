"""Typed logic for ``async`` and ``starter`` activities.

Mirrors ``tests/test_logic_boundary.py`` (the sync contract) for the other two
kinds: generated bean/base/job sources are regenerated text, exactly one
user-owned stub per activity, and an existing raw-API user class keeps
compiling because the base class is additive.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import load
from palettekit.generator import render
from palettekit.logic_codegen_async import render_async_logic, render_starter_logic
from palettekit.render_model import build_render_model
from palettekit.runtime_templates import build_runtime_sources
from tests.bwenv import bw_home, javac_run, require_classes

ROOT = Path(__file__).resolve().parent.parent

BW_CLASSES = (
    "com.tibco.bw.runtime.ActivityFault",
    "com.tibco.bw.runtime.ActivityLifecycleFault",
    "com.tibco.bw.runtime.ActivityRetryableFault",
    "com.tibco.bw.runtime.AsyncActivity",
    "com.tibco.bw.runtime.AsyncActivityController",
    "com.tibco.bw.runtime.AsyncActivityCompletionNotifier",
    "com.tibco.bw.runtime.EventSource",
    "com.tibco.bw.runtime.ProcessContext",
    "org.genxdm.Model",
    "org.genxdm.ProcessingContext",
    "org.genxdm.io.FragmentBuilder",
)


def _example(name: str, activity: str):
    descriptor = load(ROOT / "examples" / name / "palette.yaml")
    act = next(a for a in descriptor.activities if a.name == activity)
    return build_render_model(descriptor, activity=act)


def _sources(name: str, activity: str):
    rm = _example(name, activity)
    return {s.filename: s for s in build_runtime_sources(rm)}


class AsyncLogicTest(unittest.TestCase):
    def test_async_files_and_ownership(self):
        files = _sources("async-activity", "SubmitJob")
        self.assertEqual(
            set(files),
            {"SubmitJobXml.java", "SubmitJobInput.java", "SubmitJobOutput.java",
             "SubmitJobFault.java", "SubmitJobFaultException.java",
             "SubmitJobActivityBase.java", "SubmitJobJob.java",
             "SubmitJobAsynchronousActivity.java"})
        owned = [name for name, s in files.items() if s.user_owned]
        self.assertEqual(owned, ["SubmitJobAsynchronousActivity.java"])

    def test_async_base_owns_the_plumbing(self):
        base = _sources("async-activity", "SubmitJob")["SubmitJobActivityBase.java"].render()
        self.assertIn(
            "public abstract class SubmitJobActivityBase<N> extends AsyncActivity<N>"
            " implements ASYNCTOOLSConstants", base)
        self.assertIn("public void execute(final N input, final ProcessContext<N> processContext,",
                      base)
        self.assertIn("final AsyncActivityController controller)", base)
        self.assertIn("in = SubmitJobInput.read(model, input);", base)
        self.assertIn("final SubmitJobJob job = new SubmitJobJob(this, jobId, controller);", base)
        self.assertIn("start(in, job);", base)
        self.assertIn("job.fail(e);", base)
        self.assertIn("public N postExecute(final Serializable jobId,"
                      " final ProcessContext<N> processContext)", base)
        self.assertIn("outcomes.remove(String.valueOf(jobId))", base)
        self.assertIn('b.startElement(ns, "SubmitJobOutput", "ns0");', base)
        self.assertIn("out.writeFields(b);", base)
        self.assertIn("public void cancel(final ProcessContext<N> processContext)", base)
        self.assertIn("onCancel();", base)
        self.assertIn("outcomes.clear();", base)
        self.assertIn("protected abstract void start(SubmitJobInput input, SubmitJobJob job)"
                      " throws Exception;", base)
        # typed fault path, as in the sync base
        self.assertIn("if (outcome.failure instanceof SubmitJobFaultException)", base)
        self.assertIn('new QName(ns, "SubmitJobFault")', base)

    def test_cancel_does_not_drop_other_jobs_outcomes(self):
        # one activity instance serves every process instance: cancel must not
        # clear the shared outcomes map (destroy may)
        base = _sources("async-activity", "SubmitJob")["SubmitJobActivityBase.java"].render()
        cancel_body = base.split("public void cancel(", 1)[1].split("protected void onCancel", 1)[0]
        self.assertNotIn("outcomes.clear()", cancel_body)
        self.assertIn("onCancel();", cancel_body)
        self.assertIn("cancelledJobs.add(jobId);", cancel_body)
        destroy_body = base.split("public void destroy() {", 1)[1].split("public void execute(", 1)[0]
        self.assertIn("outcomes.clear();", destroy_body)
        # late completions for a cancelled job are dropped, not stored
        store_body = base.split("void storeOutcome(", 1)[1].split("private ActivityFault", 1)[0] \
            if "private ActivityFault" in base else base.split("void storeOutcome(", 1)[1]
        self.assertIn("cancelledJobs.remove(jobId)", store_body)
        self.assertIn("jobIdByContext.put(processContext, jobId);", base)
        self.assertIn("jobIdByContext.remove(processContext);", base)

    def test_job_handle(self):
        job = _sources("async-activity", "SubmitJob")["SubmitJobJob.java"].render()
        self.assertIn("public final class SubmitJobJob", job)
        self.assertIn("public void complete(final SubmitJobOutput output)", job)
        self.assertIn("public void fail(final Exception exception)", job)
        self.assertIn("public void fail(final String code, final String message)", job)
        self.assertIn("owner.storeOutcome(jobId, output, null, null);", job)
        self.assertIn("controller.setDone(jobId);", job)
        # completing after execute() returned goes through the BW notifier
        self.assertIn("public void setPending(final long timeoutMs)", job)
        self.assertIn("notifier = controller.setPending(timeoutMs);", job)
        self.assertIn("pending.setReady(jobId);", job)
        self.assertIn("done.compareAndSet(false, true)", job)

    def test_async_stub(self):
        stub = _sources("async-activity", "SubmitJob")["SubmitJobAsynchronousActivity.java"].render()
        self.assertIn(
            "class SubmitJobAsynchronousActivity<N> extends SubmitJobActivityBase<N>", stub)
        self.assertIn("@Property", stub)
        self.assertIn("public SubmitJob activityConfig;", stub)
        self.assertIn("protected void start(final SubmitJobInput input, final SubmitJobJob job)"
                      " throws Exception", stub)
        self.assertIn("job.complete(output);", stub)
        self.assertIn("input.getJobPayload() -> String  (required)", stub)
        self.assertIn("output.setJobId(<String>)  (required)", stub)

    def test_async_without_fault_fields_gets_no_fault_classes(self):
        files = _sources("sdk-palette", "SendRequest")
        self.assertNotIn("SendRequestFault.java", files)
        base = files["SendRequestActivityBase.java"].render()
        self.assertNotIn("SendRequestFaultException", base)
        self.assertNotIn("javax.xml.namespace.QName", base)

    def test_async_with_no_fields_still_generates(self):
        # the dynamic-schema async shape (InvokeAsync): no inline fields at all
        out = render_async_logic(package="p", activity="Noop", constants="XConstants",
                                 model_type="p.model.Noop",
                                 runtime_class="NoopAsynchronousActivity",
                                 input_fields=[], output_fields=[], property_getters=[])
        self.assertIn("(no input fields)", out.stub)
        self.assertIn("class NoopInput", out.generated["NoopInput.java"])
        self.assertIn("job.complete(output);", out.stub)


class StarterLogicTest(unittest.TestCase):
    def test_starter_files_and_ownership(self):
        files = _sources("starter-only", "WatchEvents")
        self.assertEqual(
            set(files),
            {"WatchEventsXml.java", "WatchEventsOutput.java",
             "WatchEventsActivityBase.java", "WatchEventsEventSource.java"})
        owned = [name for name, s in files.items() if s.user_owned]
        self.assertEqual(owned, ["WatchEventsEventSource.java"])
        # a starter has no input and no fault channel in this shape
        self.assertNotIn("WatchEventsInput.java", files)
        self.assertNotIn("WatchEventsFault.java", files)

    def test_starter_base_owns_the_lifecycle(self):
        base = _sources("starter-only", "WatchEvents")["WatchEventsActivityBase.java"].render()
        self.assertIn(
            "public abstract class WatchEventsActivityBase<N> extends EventSource<N>"
            " implements EVENTWATCHERConstants", base)
        self.assertIn("public final void init(final EventSource.EventSourceKind kind)", base)
        self.assertIn("public final void start() throws ActivityLifecycleFault", base)
        self.assertIn("public final void stop()", base)
        self.assertIn("public final void destroy()", base)
        self.assertIn("public boolean isStarted()", base)
        self.assertIn("return started;", base)
        self.assertIn("protected abstract void onStart() throws ActivityLifecycleFault;", base)
        self.assertIn("protected void onInit(", base)
        self.assertIn("protected void onStop()", base)
        self.assertIn("protected void onDestroy()", base)
        self.assertIn("protected final void emit(final WatchEventsOutput output)", base)
        self.assertIn('b.startElement(ns, "WatchEventsOutput", "ns0");', base)
        self.assertIn("eventSourceContext.newEvent(model.getFirstChildElement(b.getNode()));",
                      base)

    def test_starter_stub(self):
        stub = _sources("starter-only", "WatchEvents")["WatchEventsEventSource.java"].render()
        self.assertIn("class WatchEventsEventSource<N> extends WatchEventsActivityBase<N>", stub)
        self.assertIn("public WatchEvents activityConfig;", stub)
        self.assertIn("protected void onStart() throws ActivityLifecycleFault", stub)
        self.assertIn("output.setPayload(<String>)  (required)", stub)
        self.assertIn("emit(output);", stub)

    def test_starter_with_no_fields_still_generates(self):
        out = render_starter_logic(package="p", activity="Noop", constants="XConstants",
                                   model_type="p.model.Noop",
                                   runtime_class="NoopEventSource",
                                   output_fields=[], property_getters=[])
        self.assertIn("(no output fields)", out.stub)
        self.assertIn("class NoopOutput", out.generated["NoopOutput.java"])


class ExistingRawLogicTest(unittest.TestCase):
    def test_existing_async_stub_is_kept_and_the_base_is_additive(self):
        """A pre-existing raw-API async class must survive and still compile
        next to the new generated base (it simply does not extend it)."""
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            copy = tmp / "palette.yaml"
            copy.write_text((ROOT / "examples" / "async-activity" / "palette.yaml").read_text(),
                            encoding="utf-8")
            shutil.copytree(ROOT / "examples" / "async-activity" / "logic", tmp / "logic")
            mine = (tmp / "logic" / "SubmitJobAsynchronousActivity.java").read_text()
            render(load(copy), tmp / "ws")
            # the user's file is untouched, raw BW API and all
            self.assertEqual((tmp / "logic" / "SubmitJobAsynchronousActivity.java").read_text(), mine)
            self.assertIn("extends AsyncActivity<N>", mine)
            built = next((tmp / "ws").rglob("SubmitJobAsynchronousActivity.java")).read_text()
            self.assertIn("extends AsyncActivity<N>", built)
            base = next((tmp / "ws").rglob("SubmitJobActivityBase.java"))
            self.assertTrue(base.is_file())
            self.assertIn("DO NOT EDIT", base.read_text())


class CompileTest(unittest.TestCase):
    """The generated async/starter sources (stub included) compile against BW."""

    def _compile_example(self, name: str, activity: str, model_pkg: str, model_cls: str,
                         constants: str, runtime_pkg: str):
        classpath = require_classes(self, BW_CLASSES)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            files = _sources(name, activity)
            src = tmp / "src"
            src.mkdir()
            for filename, source in files.items():
                (src / filename).write_text(source.render(), encoding="utf-8")
            (src / f"{model_cls}.java").write_text(
                f"package {model_pkg};\npublic class {model_cls} {{ }}\n", encoding="utf-8")
            (src / f"{constants}.java").write_text(
                f"package {runtime_pkg};\npublic interface {constants} {{ }}\n", encoding="utf-8")
            out = tmp / "out"
            out.mkdir()
            proc = javac_run(out, classpath, sorted(src.glob("*.java")))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_async_sources_compile(self):
        self._compile_example(
            "async-activity", "SubmitJob",
            "com.acme.bw.asynctools.palette.asynctools.model.asynctools", "SubmitJob",
            "ASYNCTOOLSConstants", "com.acme.bw.asynctools.palette.asynctools.runtime")

    @unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
    def test_starter_sources_compile(self):
        self._compile_example(
            "starter-only", "WatchEvents",
            "com.acme.bw.eventwatcher.palette.eventwatcher.model.eventwatcher", "WatchEvents",
            "EVENTWATCHERConstants",
            "com.acme.bw.eventwatcher.palette.eventwatcher.runtime")


if __name__ == "__main__":
    unittest.main()
