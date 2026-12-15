"""Typed activity logic for ``async``, ``starter`` and ``signalin`` activities.

The contract mirrors the ``sync`` one (see :mod:`palettekit.logic_codegen`):

* ``<Activity>Input`` / ``<Activity>Output`` (async) and ``<Activity>Output``
  (starter) are the same generated beans the sync path produces, reusing its
  reader/writer builders.
* ``<Activity>ActivityBase<N>`` is the generated, regenerated-every-build class
  holding the BW plumbing.  For ``async`` it extends ``AsyncActivity<N>``,
  decodes the input, hands the user a ``<Activity>Job`` completion handle and
  encodes the stored outcome in ``postExecute``.  For ``starter`` it extends
  ``EventSource<N>``, owns the lifecycle (``init``/``start``/``stop``/
  ``destroy``/``isStarted``) and encodes every emitted bean through
  ``emit(<Activity>Output)``.
* ``<Activity>AsynchronousActivity<N>`` / ``<Activity>EventSource<N>`` is the
  user-owned class PaletteKit creates once under ``logic/`` and never
  overwrites.

The generated base class is additive: an existing user-owned class that extends
``AsyncActivity``/``EventSource`` directly keeps compiling next to it.
"""

from __future__ import annotations

from .descriptor import Field
from .logic_codegen import (
    _BANNER,
    LogicSources,
    _accessor_hints,
    _build_class,
    _Class,
    _header,
    _render_class,
)


def _xml_text(package: str, xml_class: str) -> str:
    """The per-activity XML helper (same shape as the sync path's)."""
    return "\n".join(
        _header(package, ["org.genxdm.Model", "org.genxdm.io.FragmentBuilder"]) + _BANNER + [
            f"final class {xml_class} {{",
            f"    private {xml_class}() {{ }}",
            "",
            "    /** Text of the first child element called {@code name}, or null when absent. */",
            "    static <N> String text(final Model<N> model, final N parent, final String name) {",
            "        if (parent == null) {",
            "            return null;",
            "        }",
            "        final N child = model.getFirstChildElementByName(parent, null, name);",
            "        return child == null ? null : model.getStringValue(child);",
            "    }",
            "",
            "    static void element(final FragmentBuilder<?> b, final String name, final String value) {",
            '        b.startElement("", name, "");',
            '        b.text(value == null ? "" : value);',
            "        b.endElement();",
            "    }",
            "}",
            "",
        ])


def _pojo(package: str, cls: _Class, xml_class: str, *, read: bool, write: bool) -> str:
    imports = ["java.util.ArrayList", "java.util.List", "java.math.BigDecimal"]
    if read:
        imports.append("org.genxdm.Model")
    if write:
        imports.append("org.genxdm.io.FragmentBuilder")
    body = _render_class(cls, read=read, write=write, outer=True, x=xml_class)
    return "\n".join(_header(package, imports) + _BANNER + body) + "\n"


def _fault_exception(package: str, activity: str, fault_name: str, fault_exc: str) -> str:
    lines = _header(package, []) + _BANNER + [
        "/**",
        f" * Throw this from {{@code start}} (or pass it to {{@code job.fail}}) to raise a {activity}",
        " * fault whose data the process can read from the fault variable.",
        " */",
        f"public class {fault_exc} extends Exception {{",
        "    private static final long serialVersionUID = 1L;",
        "",
        "    private final String code;",
        f"    private final transient {fault_name} data;",
        "",
        f"    public {fault_exc}(final String code, final String message, final {fault_name} data) {{",
        "        this(code, message, data, null);",
        "    }",
        "",
        f"    public {fault_exc}(final String code, final String message, final {fault_name} data,",
        "            final Throwable cause) {",
        "        super(message, cause);",
        "        this.code = code;",
        "        this.data = data;",
        "    }",
        "",
        "    /** Short fault code shown by the engine (for example an error identifier). */",
        "    public String getCode() {",
        "        return code;",
        "    }",
        "",
        "    /** The fault data the process sees, or null. */",
        f"    public {fault_name} getData() {{",
        "        return data;",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def _resource_field(shared_resource: tuple[str, str, str] | None) -> list[str]:
    if not shared_resource:
        return []
    return [
        "    /** The shared resource picked in this activity's resource property; injected by BW. */",
        f'    @Property(name = "{shared_resource[1]}")',
        f"    public {shared_resource[0].rsplit('.', 1)[-1]} {shared_resource[2]};",
        "",
    ]


def _fault_to_activity(
    activity: str, fault_name: str, fault_exc: str, *, indent: str,
) -> list[str]:
    """``toActivityFault`` body lines, as in the sync base's typed-fault path."""
    pad = indent
    return [
        f"{pad}/** Encodes the fault data of a thrown {fault_exc} so the process can read it. */",
        f"{pad}private ActivityFault toActivityFault(final {fault_exc} e,",
        f"{pad}        final ProcessContext<N> processContext) {{",
        f"{pad}    final ProcessingContext<N> pc = processContext.getXMLProcessingContext();",
        f"{pad}    final Model<N> model = pc.getModel();",
        f"{pad}    final FragmentBuilder<N> b = pc.newFragmentBuilder();",
        f"{pad}    final String ns = activityContext.getActivityOutputType() == null ? \"\"",
        f"{pad}            : activityContext.getActivityOutputType().getTargetNamespace();",
        f"{pad}    b.startDocument(null, \"xml\");",
        f"{pad}    b.startElement(ns, \"{fault_name}\", \"ns0\");",
        f"{pad}    if (e.getData() != null) {{",
        f"{pad}        e.getData().writeFields(b);",
        f"{pad}    }}",
        f"{pad}    b.endElement();",
        f"{pad}    b.endDocument();",
        f"{pad}    return new ActivityFault(activityContext, e.getCode(), e.getMessage(),",
        f"{pad}            model.getFirstChildElement(b.getNode()), new QName(ns, \"{fault_name}\"), e.getCause());",
        f"{pad}}}",
    ]


def render_async_logic(*, package: str, activity: str, constants: str, model_type: str,
                       runtime_class: str, input_fields: list[Field],
                       output_fields: list[Field], property_getters: list[str],
                       shared_resource: tuple[str, str, str] | None = None,
                       fault_fields: list[Field] | None = None) -> LogicSources:
    """Render the typed logic files for an ``async`` activity.

    ``shared_resource`` / ``fault_fields`` mean the same as in
    ``render_sync_logic``: the stub declares the injected resource field, and a
    declared fault gets a typed ``<Activity>Fault`` bean the process can read
    when ``postExecute`` raises it.
    """
    in_name, out_name = f"{activity}Input", f"{activity}Output"
    base_name = f"{activity}ActivityBase"
    job_name = f"{activity}Job"
    xml_class = f"{activity}Xml"
    fault_name, fault_exc = f"{activity}Fault", f"{activity}FaultException"
    reserved = {xml_class, in_name, out_name, base_name, job_name}
    if fault_fields:
        reserved |= {fault_name, fault_exc}
    in_cls = _build_class(in_name, input_fields, reserved)
    out_cls = _build_class(out_name, output_fields, reserved)
    fault_cls = _build_class(fault_name, fault_fields, reserved) if fault_fields else None

    out_ns_guard = (
        "final String ns = activityContext.getActivityOutputType() == null ? \"\"\n"
        "                    : activityContext.getActivityOutputType().getTargetNamespace();")
    base_imports = [
        "java.io.Serializable", "java.util.Collections", "java.util.IdentityHashMap",
        "java.util.Map", "java.util.Set", "java.util.UUID",
        "java.util.concurrent.ConcurrentHashMap",
        "org.genxdm.Model", "org.genxdm.ProcessingContext", "org.genxdm.io.FragmentBuilder",
        "com.tibco.bw.runtime.ActivityFault", "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ActivityRetryableFault", "com.tibco.bw.runtime.AsyncActivity",
        "com.tibco.bw.runtime.AsyncActivityController", "com.tibco.bw.runtime.ProcessContext",
        *(["javax.xml.namespace.QName"] if fault_cls else []),
    ]
    base = _header(package, base_imports) + _BANNER + [
        "/**",
        f" * BW plumbing for the {activity} activity: decodes the input into {in_name},",
        f" * calls {{@link #start({in_name}, {job_name})}} and encodes the outcome the job",
        " * completes with in {@code postExecute}.",
        " */",
        f"public abstract class {base_name}<N> extends AsyncActivity<N> implements {constants} {{",
        "",
        "    /** Process context of the job executing on this thread; set by the generated base. */",
        "    private final ThreadLocal<ProcessContext<N>> currentProcessContext =",
        "            new ThreadLocal<ProcessContext<N>>();",
        "",
        "    /**",
        "     * The {@code ProcessContext} of the job currently executing on this thread;",
        "     * or {@code null} outside an execution (for example in engine-free unit tests,",
        "     * which call the typed {@code start(...)} directly).",
        "     *",
        "     * <p>One activity instance serves concurrent jobs, so the context is held in a",
        "     * {@code ThreadLocal}: the generated {@code execute(...)} sets it before calling",
        "     * the typed {@code start(...)}, and {@code postExecute(...)}/{@code cancel(...)} set",
        "     * it for their own work; each clears it in a {@code finally} block. Call it inside",
        "     * {@code start(...)} (or an {@code onCancel()} override), on that thread: a",
        "     * {@code ThreadLocal} does not propagate to other threads, so after",
        "     * {@code job.setPending(...)} returns {@code processContext()} is {@code null} on",
        "     * the thread that later completes the job. Do not retain the returned context",
        "     * after the call returns.",
        "     *",
        "     * <p>Useful accessors include {@code getJobId()}, {@code getProcessInstanceId()},",
        "     * {@code getProcessId()}, {@code getActivityExecutionId()}, {@code getProcessName()},",
        "     * {@code getApplicationName()}, {@code getApplicationVersion()}, {@code getGroupType()},",
        "     * the group/loop/process/job resource accessors ({@code getProcessResource(String)},",
        "     * {@code getJobResource(String)}, {@code getProcessSerializableResource(String)}, ...),",
        "     * {@code getEventContext(String)}, {@code getXMLProcessingContext()},",
        "     * {@code getXMLTypedContext()} and {@code getTrackingInfo()}.",
        "     */",
        "    protected final ProcessContext<N> processContext() {",
        "        return currentProcessContext.get();",
        "    }",
        "",
        "    /** Finished jobs waiting for postExecute, by job id. */",
        "    private final Map<String, Outcome> outcomes = new ConcurrentHashMap<String, Outcome>();",
        "",
        "    /** Job id by process context (by identity), registered in execute, removed in postExecute/cancel. */",
        "    private final Map<ProcessContext<N>, String> jobIdByContext =",
        "            Collections.synchronizedMap(new IdentityHashMap<ProcessContext<N>, String>());",
        "",
        "    /** Jobs whose process was cancelled; their late completions are dropped, not stored. */",
        "    private final Set<String> cancelledJobs =",
        "            Collections.newSetFromMap(new ConcurrentHashMap<String, Boolean>());",
        "",
        "    private static final class Outcome {",
        f"        private final {out_name} output;",
        "        private final Throwable failure;",
        "        private final String code;",
        "",
        f"        Outcome(final {out_name} output, final Throwable failure, final String code) {{",
        "            this.output = output;",
        "            this.failure = failure;",
        "            this.code = code;",
        "        }",
        "    }",
        "",
        "    @Override",
        "    public void init() throws ActivityLifecycleFault {",
        "        super.init();",
        "    }",
        "",
        "    @Override",
        "    public void destroy() {",
        "        outcomes.clear();",
        "        jobIdByContext.clear();",
        "        cancelledJobs.clear();",
        "        super.destroy();",
        "    }",
        "",
        "    @Override",
        "    public void execute(final N input, final ProcessContext<N> processContext,",
        "            final AsyncActivityController controller)",
        "            throws ActivityFault, ActivityRetryableFault {",
        f"        final {in_name} in;",
        "        try {",
        "            final ProcessingContext<N> pc = processContext.getXMLProcessingContext();",
        "            final Model<N> model = pc.getModel();",
        f"            in = {in_name}.read(model, input);",
        "        } catch (Exception e) {",
        "            throw new ActivityFault(activityContext,",
        "                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);",
        "        }",
        "        final String jobId = UUID.randomUUID().toString();",
        f"        final {job_name} job = new {job_name}(this, jobId, controller);",
        "        if (processContext != null) {",
        "            jobIdByContext.put(processContext, jobId);",
        "        }",
        "        currentProcessContext.set(processContext);",
        "        try {",
        "            start(in, job);",
        "        } catch (Exception e) {",
        "            job.fail(e);",
        "            return;",
        "        } finally {",
        "            currentProcessContext.remove();",
        "        }",
        "        if (!job.isDone() && !job.isPending()) {",
        f"            job.fail(new IllegalStateException(\"start(...) returned without completing the {activity} job;\"",
        "                    + \" call job.complete(...)/job.fail(...) or job.setPending(timeoutMs) first\"));",
        "        }",
        "    }",
        "",
        "    @Override",
        "    public N postExecute(final Serializable jobId, final ProcessContext<N> processContext)",
        "            throws ActivityFault {",
        "        currentProcessContext.set(processContext);",
        "        try {",
        "            return postExecuteInternal(jobId, processContext);",
        "        } finally {",
        "            currentProcessContext.remove();",
        "        }",
        "    }",
        "",
        "    /** Body of {@link #postExecute}; runs with the process context in the ThreadLocal. */",
        "    private N postExecuteInternal(final Serializable jobId,",
        "            final ProcessContext<N> processContext) throws ActivityFault {",
        "        if (processContext != null) {",
        "            jobIdByContext.remove(processContext);",
        "        }",
        "        cancelledJobs.remove(String.valueOf(jobId));",
        "        final Outcome outcome = outcomes.remove(String.valueOf(jobId));",
        "        if (outcome == null) {",
        '            throw new ActivityFault(activityContext, "No result for job " + jobId',
        '                    + " (cancelled, already completed, or never started)");',
        "        }",
        "        if (outcome.failure != null) {",
        *([
            f"            if (outcome.failure instanceof {fault_exc}) {{",
            f"                throw toActivityFault(({fault_exc}) outcome.failure, processContext);",
            "            }",
        ] if fault_cls else []),
        "            if (outcome.code != null) {",
        "                throw new ActivityFault(activityContext, outcome.code,",
        "                        outcome.failure.getMessage(), outcome.failure);",
        "            }",
        "            throw new ActivityFault(activityContext,",
        "                    outcome.failure.getMessage() == null ? outcome.failure.getClass().getName()",
        "                            : outcome.failure.getMessage(), outcome.failure);",
        "        }",
        f"        final {out_name} out = outcome.output;",
        "        try {",
        "            final ProcessingContext<N> pc = processContext.getXMLProcessingContext();",
        "            final Model<N> model = pc.getModel();",
        "            if (out == null) {",
        '                throw new ActivityFault(activityContext, "Activity logic returned no output");',
        "            }",
        "            final FragmentBuilder<N> b = pc.newFragmentBuilder();",
        f"            {out_ns_guard}",
        "            b.startDocument(null, \"xml\");",
        f"            b.startElement(ns, \"{activity}Output\", \"ns0\");",
        "            out.writeFields(b);",
        "            b.endElement();",
        "            b.endDocument();",
        "            return model.getFirstChildElement(b.getNode());",
        "        } catch (ActivityFault e) {",
        "            throw e;",
        "        } catch (Exception e) {",
        "            throw new ActivityFault(activityContext,",
        "                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);",
        "        }",
        "    }",
        "",
        "    @Override",
        "    public void cancel(final ProcessContext<N> processContext) {",
        "        currentProcessContext.set(processContext);",
        "        try {",
        "            // Shared instance: cancelling one job must not drop other jobs' outcomes.",
        "            if (processContext != null) {",
        "                final String jobId = jobIdByContext.remove(processContext);",
        "                if (jobId != null) {",
        "                    cancelledJobs.add(jobId);",
        "                }",
        "            }",
        "            onCancel();",
        "        } finally {",
        "            currentProcessContext.remove();",
        "        }",
        "    }",
        "",
        "    /** Cancel outstanding work; override to stop calls/threads started from {@code start}. */",
        "    protected void onCancel() {",
        "    }",
        "",
        "    /**",
        "     * Called by the job handle when it completes or fails. A result arriving after",
        "     * its job's process was cancelled is dropped instead of stored. Best effort:",
        "     * the job is identified through the ProcessContext registered in execute, so a",
        "     * result stored before the cancel was registered stays until postExecute/destroy.",
        "     */",
        f"    void storeOutcome(final String jobId, final {out_name} output, final Throwable failure,",
        "            final String code) {",
        "        if (cancelledJobs.remove(jobId)) {",
        "            return;",
        "        }",
        "        outcomes.put(jobId, new Outcome(output, failure, code));",
        "    }",
        *(
            [""] + _fault_to_activity(activity, fault_name, fault_exc, indent="    ")
            if fault_cls else []
        ),
        "",
        "    /**",
        "     * Start the asynchronous work for one job.",
        "     *",
        "     * Complete the job exactly once: synchronously with",
        "     * {@code job.complete(output)} or {@code job.fail(...)} before returning, or",
        "     * call {@code job.setPending(timeoutMs)} before returning and complete/fail",
        "     * from whichever thread finishes the work. Throwing fails the job the same way.",
        "     */",
        f"    protected abstract void start({in_name} input, {job_name} job) throws Exception;",
        "}",
        "",
    ]

    job_imports = [
        "com.tibco.bw.runtime.AsyncActivityCompletionNotifier",
        "com.tibco.bw.runtime.AsyncActivityController",
        "java.util.concurrent.atomic.AtomicBoolean",
    ]
    job = _header(package, job_imports) + _BANNER + [
        "/**",
        f" * Completion handle of one {activity} job: complete it exactly once, from any thread.",
        " *",
        " * {@code complete} and {@code fail} store the outcome and signal the engine;",
        " * later calls are ignored. Call {@link #setPending(long)} before {@code start}",
        " * returns when the work continues after {@code execute} has returned, so the",
        " * engine is signalled through BW's completion notifier instead of the controller.",
        " */",
        f"public final class {job_name} {{",
        "",
        f"    private final {base_name} owner;",
        "    private final String jobId;",
        "    private final AsyncActivityController controller;",
        "    private final AtomicBoolean done = new AtomicBoolean(false);",
        "    private volatile AsyncActivityCompletionNotifier notifier;",
        "",
        f"    {job_name}(final {base_name} owner, final String jobId,",
        "            final AsyncActivityController controller) {",
        "        this.owner = owner;",
        "        this.jobId = jobId;",
        "        this.controller = controller;",
        "    }",
        "",
        "    /** The id BW passes to {@code postExecute} when the job has finished. */",
        "    public String getJobId() {",
        "        return jobId;",
        "    }",
        "",
        "    /** Whether {@code complete} or {@code fail} has already been called. */",
        "    public boolean isDone() {",
        "        return done.get();",
        "    }",
        "",
        "    boolean isPending() {",
        "        return notifier != null;",
        "    }",
        "",
        "    /**",
        "     * Park this job with the engine while the work continues elsewhere. Must be",
        "     * called before {@code start} returns; {@code timeoutMs} bounds the wait.",
        "     */",
        "    public void setPending(final long timeoutMs) {",
        "        notifier = controller.setPending(timeoutMs);",
        "    }",
        "",
        "    /** Finish successfully with this output; {@code postExecute} encodes and returns it. */",
        f"    public void complete(final {out_name} output) {{",
        "        if (done.compareAndSet(false, true)) {",
        "            owner.storeOutcome(jobId, output, null, null);",
        "            signal();",
        "        }",
        "    }",
        "",
        "    /** Finish with a failure; {@code postExecute} raises it as an activity fault. */",
        "    public void fail(final Exception exception) {",
        "        if (done.compareAndSet(false, true)) {",
        "            owner.storeOutcome(jobId, null,",
        "                    exception == null ? new IllegalStateException(\"Activity logic failed\") : exception,",
        "                    null);",
        "            signal();",
        "        }",
        "    }",
        "",
        "    /** Finish with a failure carrying an engine fault code and message. */",
        "    public void fail(final String code, final String message) {",
        "        if (done.compareAndSet(false, true)) {",
        "            owner.storeOutcome(jobId, null, new Exception(message), code);",
        "            signal();",
        "        }",
        "    }",
        "",
        "    private void signal() {",
        "        final AsyncActivityCompletionNotifier pending = notifier;",
        "        if (pending != null) {",
        "            pending.setReady(jobId);",
        "        } else {",
        "            controller.setDone(jobId);",
        "        }",
        "    }",
        "}",
        "",
    ]

    getters = "\n".join(f" *   {g}" for g in property_getters) or " *   (this activity declares no properties)"
    in_hints = "\n".join(f"        //   input.{h}" for h in _accessor_hints(in_cls, setters=False)) \
        or "        //   (no input fields)"
    out_hints = "\n".join(f"        //   output.{h}" for h in _accessor_hints(out_cls, setters=True)) \
        or "        //   (no output fields)"
    fault_hint = (
        f"        // To fail with fault data, build a {fault_name} and throw a\n"
        f"        // {fault_exc}(code, message, fault), or pass it to job.fail(...).\n"
        if fault_cls else "")
    resource_imports = [f"import {shared_resource[0]};"] if shared_resource else []
    stub = "\n".join(
        [f"package {package};", "",
         f"import {model_type};",
         *resource_imports,
         "import com.tibco.bw.runtime.annotation.Property;", "",
         "/**",
         f" * Logic of the {activity} activity - YOURS to edit.",
         " *",
         " * PaletteKit created this file once and never overwrites it (the package line",
         " * is kept in sync by the build; leave it as is).",
         f" * Input and output types ({in_name}, {out_name}), the {job_name} completion",
         f" * handle and all BW plumbing live in the generated {base_name}.",
         " * Inside start(...), the current job's ProcessContext is available via processContext().",
         " *",
         " * Activity properties available through activityConfig:",
         getters,
         " */",
         f"public class {runtime_class}<N> extends {base_name}<N> {{",
         "",
         "    @Property",
         f"    public {model_type.rsplit('.', 1)[-1]} activityConfig;",
         "",
         *_resource_field(shared_resource),
         "    @Override",
         f"    protected void start(final {in_name} input, final {job_name} job) throws Exception {{",
         f"        final {out_name} output = new {out_name}();",
         "        // TODO: implement the activity logic, then complete the job once.",
         "        //",
         "        // Input (read these):",
         f"{in_hints}",
         "        //",
         "        // Output (fill these before completing; required fields must be set or",
         "        // the activity faults):",
         f"{out_hints}",
         "        //",
         "        // Complete exactly once, for example job.complete(output) below. For",
         "        // work that finishes after start() returns, call",
         "        // job.setPending(timeoutMs) first and complete/fail from that thread.",
         "        // Throwing from start(), or job.fail(...), raises an activity fault.",
         f"{fault_hint}"
         f"        job.complete(output);",
         "    }",
         "}",
         ""])
    return LogicSources(
        package=package,
        generated={
            f"{xml_class}.java": _xml_text(package, xml_class),
            f"{in_name}.java": _pojo(package, in_cls, xml_class, read=True, write=False),
            f"{out_name}.java": _pojo(package, out_cls, xml_class, read=False, write=True),
            f"{base_name}.java": "\n".join(base),
            f"{job_name}.java": "\n".join(job),
            **({f"{fault_name}.java": _pojo(package, fault_cls, xml_class, read=False, write=True),
                f"{fault_exc}.java": _fault_exception(package, activity, fault_name, fault_exc),
                } if fault_cls else {}),
        },
        stub_name=f"{runtime_class}.java",
        stub=stub,
    )


def render_starter_logic(*, package: str, activity: str, constants: str, model_type: str,
                         runtime_class: str, output_fields: list[Field],
                         property_getters: list[str],
                         shared_resource: tuple[str, str, str] | None = None) -> LogicSources:
    """Render the typed logic files for a ``starter``/``signalin`` (event source) activity.

    A starter (and a Signal-In) has no input: the process instance is created per event.  The
    typed output bean is the event payload; the generated base encodes it and
    raises it with ``eventSourceContext.newEvent``.  Declared ``fault:`` fields
    have no event channel in this shape (a starter fault is not an activity
    fault), so no fault bean is generated here.
    """
    out_name = f"{activity}Output"
    base_name = f"{activity}ActivityBase"
    xml_class = f"{activity}Xml"
    reserved = {xml_class, out_name, base_name}
    out_cls = _build_class(out_name, output_fields, reserved)

    out_ns_guard = (
        "final String ns = eventSourceContext.getEventSourceOutputType() == null ? \"\"\n"
        "                    : eventSourceContext.getEventSourceOutputType().getTargetNamespace();")
    base_imports = [
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.EventSource",
        "org.genxdm.Model", "org.genxdm.ProcessingContext", "org.genxdm.io.FragmentBuilder",
    ]
    base = _header(package, base_imports) + _BANNER + [
        "/**",
        f" * BW plumbing for the {activity} event source: owns the BW lifecycle and",
        f" * encodes every {{@code {out_name}}} passed to {{@code emit}} as a new event.",
        " */",
        f"public abstract class {base_name}<N> extends EventSource<N> implements {constants} {{",
        "",
        "    private volatile boolean started;",
        "",
        "    @Override",
        "    public final void init(final EventSource.EventSourceKind kind) throws ActivityLifecycleFault {",
        "        onInit(kind);",
        "    }",
        "",
        "    /** Prepare the trigger; override to read configuration before {@link #start()}. */",
        "    protected void onInit(final EventSource.EventSourceKind kind) throws ActivityLifecycleFault {",
        "    }",
        "",
        "    @Override",
        "    public final void start() throws ActivityLifecycleFault {",
        "        started = true;",
        "        onStart();",
        "    }",
        "",
        "    /** Start producing events; override and call {@link #emit} for every event. */",
        "    protected abstract void onStart() throws ActivityLifecycleFault;",
        "",
        "    @Override",
        "    public final void stop() {",
        "        started = false;",
        "        onStop();",
        "    }",
        "",
        "    /** Stop producing events; override to release whatever {@code onStart} opened. */",
        "    protected void onStop() {",
        "    }",
        "",
        "    @Override",
        "    public final void destroy() {",
        "        started = false;",
        "        onDestroy();",
        "    }",
        "",
        "    /** Release resources at shutdown; override when {@code onStart} opened some. */",
        "    protected void onDestroy() {",
        "    }",
        "",
        "    @Override",
        "    public boolean isStarted() {",
        "        return started;",
        "    }",
        "",
        "    /** Encode one event and start a process instance with it. Callable from any thread. */",
        f"    protected final void emit(final {out_name} output) {{",
        "        if (output == null) {",
        '            throw new IllegalStateException("Activity logic produced no event output");',
        "        }",
        "        try {",
        "            final ProcessingContext<N> pc = eventSourceContext.getXMLProcessingContext();",
        "            final Model<N> model = pc.getModel();",
        "            final FragmentBuilder<N> b = pc.newFragmentBuilder();",
        f"            {out_ns_guard}",
        "            b.startDocument(null, \"xml\");",
        f"            b.startElement(ns, \"{activity}Output\", \"ns0\");",
        "            output.writeFields(b);",
        "            b.endElement();",
        "            b.endDocument();",
        "            eventSourceContext.newEvent(model.getFirstChildElement(b.getNode()));",
        "        } catch (IllegalStateException e) {",
        "            throw e;",
        "        } catch (Exception e) {",
        "            throw new IllegalStateException(",
        "                    e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);",
        "        }",
        "    }",
        "}",
        "",
    ]

    getters = "\n".join(f" *   {g}" for g in property_getters) or " *   (this activity declares no properties)"
    out_hints = "\n".join(f"        //   output.{h}" for h in _accessor_hints(out_cls, setters=True)) \
        or "        //   (no output fields)"
    resource_imports = [f"import {shared_resource[0]};"] if shared_resource else []
    stub = "\n".join(
        [f"package {package};", "",
         f"import {model_type};",
         *resource_imports,
         "import com.tibco.bw.runtime.ActivityLifecycleFault;",
         "import com.tibco.bw.runtime.annotation.Property;", "",
         "/**",
         f" * Logic of the {activity} event source - YOURS to edit.",
         " *",
         " * PaletteKit created this file once and never overwrites it (the package line",
         " * is kept in sync by the build; leave it as is).",
         f" * The event type ({out_name}) and all BW plumbing live in the generated",
         f" * {base_name}; call emit(...) for every event. You may also override onInit,",
         " * onStop and onDestroy (no-op hooks in the base class) when the trigger needs",
         " * setup or teardown, and poll isStarted() while producing events.",
         " *",
         " * Activity properties available through activityConfig:",
         getters,
         " */",
         f"public class {runtime_class}<N> extends {base_name}<N> {{",
         "",
         "    @Property",
         f"    public {model_type.rsplit('.', 1)[-1]} activityConfig;",
         "",
         *_resource_field(shared_resource),
         "    @Override",
         "    protected void onStart() throws ActivityLifecycleFault {",
         f"        final {out_name} output = new {out_name}();",
         "        // TODO: implement the trigger; call emit(output) for every event.",
         "        //",
         "        // Output (fill these before emitting; required fields must be set or",
         "        // emit(...) raises IllegalStateException):",
         f"{out_hints}",
         "        //",
         "        // emit(output);   // start one process instance with this event",
         "    }",
         "}",
         ""])
    return LogicSources(
        package=package,
        generated={
            f"{xml_class}.java": _xml_text(package, xml_class),
            f"{out_name}.java": _pojo(package, out_cls, xml_class, read=False, write=True),
            f"{base_name}.java": "\n".join(base),
        },
        stub_name=f"{runtime_class}.java",
        stub=stub,
    )
