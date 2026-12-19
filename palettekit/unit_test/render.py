"""Per-kind renderers that turn an activity context into Java test source."""

from __future__ import annotations

from ..java_emitter import java_string
from .context import _Ctx
from .fragments import (
    _BANNER,
    _capturing_controller,
    _config_method,
    _default_value_helper,
    _header,
    _imports_for,
    _sample_input_method,
)
from .samples import _bean, _getter_assertions, _output_hints, _populate_lines


def _render_sync(ctx: _Ctx) -> list[str]:
    in_cls = _bean(ctx, f"{ctx.name}Input", ctx.activity.input)
    out_cls = _bean(ctx, f"{ctx.name}Output", ctx.activity.output)
    imports = _imports_for(ctx, in_cls, out_cls)
    imports.append("org.junit.jupiter.api.Assumptions")
    if ctx.typed:
        imports.append("org.junit.jupiter.api.BeforeEach")
    lines = _header(ctx, imports)
    lines += [line.format(name=ctx.name) for line in _BANNER]
    lines += [
        '@SuppressWarnings("rawtypes")',
        f"public class {ctx.name}LogicTest {{",
        "",
        f"    private {ctx.runtime_class} activity;",
        "",
    ]
    if ctx.typed:
        lines += [
            "    @BeforeEach",
            "    void setUp() {",
            f"        activity = new {ctx.runtime_class}();",
            "        activity.activityConfig = createActivityConfig();",
            "    }",
            "",
            "    @Test",
            "    void executeReturnsNonNullOutput() throws Exception {",
            "        // Engine-free: processContext() is null here - only the engine-driven",
            "        // generated base sets it (around the typed call), and this test bypasses it.",
            "        assertNull(activity.processContext());",
            f"        final {ctx.name}Output output = activity.execute(sampleInput());",
            "        assertNotNull(output);",
            "        // TODO: assert the output fields your logic mapping produces, e.g.:",
        ]
        lines += [f"        {hint}" for hint in _output_hints("output", out_cls)]
        lines += [
            "    }",
            "",
            "    @Test",
            "    void logicExceptionPropagates() {",
            "        boolean thrown = false;",
            "        try {",
            "            activity.execute(sampleInput());",
            "        } catch (final Exception expected) {",
            "            thrown = true;",
            "        }",
            "        // Aborts (skipped) until your logic actually throws for the sample",
            "        // input; then this proves the exception reaches the caller instead",
            "        // of being swallowed. The generated base turns it into a fault.",
            "        Assumptions.assumeTrue(thrown,",
            '                "activity logic did not throw for the sample input");',
            "    }",
            "",
        ]
    else:
        lines += [
            "    // This activity class extends SyncActivity directly (raw BW API), so",
            "    // there is no typed execute(<Activity>Input) to call engine-free: the",
            "    // raw entry point needs a BW XML node and a ProcessContext. Migrate to",
            "    // the generated <Activity>ActivityBase to get the typed test.",
            "",
            "    @Test",
            "    void inputBeanAcceptsSampleValues() {",
            f"        final {ctx.name}Input input = sampleInput();",
        ]
        lines += [f"        {line}" for line in _getter_assertions("input", in_cls)]
        lines += [
            "    }",
            "",
            "    @Test",
            "    void rawExecuteNeedsEngineNode() {",
            '        Assumptions.abort("raw SyncActivity.execute(node, processContext) '
            'needs the BW engine; only the typed bean is exercised here");',
            "    }",
            "",
        ]
    lines += _sample_input_method(ctx, in_cls)
    lines += _config_method(ctx)
    lines += ["}", ""]
    return lines


def _render_async(ctx: _Ctx) -> list[str]:
    in_cls = _bean(ctx, f"{ctx.name}Input", ctx.activity.input)
    out_cls = _bean(ctx, f"{ctx.name}Output", ctx.activity.output)
    imports = _imports_for(ctx, in_cls, out_cls)
    imports += [
        "com.tibco.bw.runtime.AsyncActivityCompletionNotifier",
        "com.tibco.bw.runtime.AsyncActivityController",
        "java.lang.reflect.InvocationHandler",
        "java.lang.reflect.Method",
        "java.lang.reflect.Proxy",
        "org.junit.jupiter.api.BeforeEach",
    ]
    if not ctx.typed:
        imports.append("org.junit.jupiter.api.Assumptions")
    lines = _header(ctx, imports)
    lines += [line.format(name=ctx.name) for line in _BANNER]
    lines += [
        '@SuppressWarnings("rawtypes")',
        f"public class {ctx.name}LogicTest {{",
        "",
        f"    private {ctx.runtime_class} activity;",
        "",
        "    @BeforeEach",
        "    void setUp() {",
        f"        activity = new {ctx.runtime_class}();",
        "        activity.activityConfig = createActivityConfig();",
        "    }",
        "",
    ]
    if ctx.typed:
        lines += [
            "    @Test",
            "    void startCompletesOrParksTheJob() throws Exception {",
            "        final CapturingController controller = new CapturingController();",
            f'        final {ctx.name}Job job = new {ctx.name}Job(activity, "unit-test-job", controller.proxy());',
            "        // Engine-free: processContext() is null here - only the engine-driven",
            "        // generated base sets it (around the typed call), and this test bypasses it.",
            "        assertNull(activity.processContext());",
            "        activity.start(sampleInput(), job);",
            "        assertTrue(job.isDone() || job.isPending()",
            "                || controller.setDoneCalled || controller.setReadyCalled,",
            '                "start(...) neither completed nor parked the job");',
            "        // The typed output is stored by the generated base and encoded in",
            "        // postExecute (which needs a ProcessContext from the engine), so",
            "        // field-level assertions on it belong in an engine test or here as:",
        ]
        lines += [f"        {hint}" for hint in _output_hints("output", out_cls)]
        lines += ["    }", ""]
    else:
        lines += [
            "    // This activity class extends AsyncActivity directly (raw BW API), so",
            "    // there is no typed start(input, job) to call: the raw",
            "    // execute(node, processContext, controller) entry point is exercised",
            "    // below and aborts cleanly when it needs a real XML node.",
            "",
            "    @Test",
            "    void inputBeanAcceptsSampleValues() {",
            f"        final {ctx.name}Input input = sampleInput();",
        ]
        lines += [f"        {line}" for line in _getter_assertions("input", in_cls)]
        lines += [
            "    }",
            "",
            "    @Test",
            "    void rawExecuteSignalsTheController() throws Exception {",
            "        final CapturingController controller = new CapturingController();",
            "        try {",
            "            activity.execute(null, null, controller.proxy());",
            "        } catch (final Exception e) {",
            '            Assumptions.abort("raw AsyncActivity.execute(...) needs a BW XML '
            'node/process context without the engine: " + e);',
            "            return;",
            "        }",
            "        assertTrue(controller.setDoneCalled || controller.setPendingCalled",
            "                || controller.setReadyCalled,",
            '                "raw execute(...) did not signal the controller");',
            "    }",
            "",
        ]
    lines += _sample_input_method(ctx, in_cls)
    lines += _config_method(ctx)
    lines += _default_value_helper()
    lines += _capturing_controller()
    lines += ["}", ""]
    return lines


def _recording_builder() -> list[str]:
    return [
        "    /**",
        "     * Creates a FragmentBuilder without a BW engine: the TxDM bridge",
        "     * ProcessingContext when it is present on the BW classpath, else a",
        "     * recording FragmentBuilder proxy (writeFields only calls",
        "     * startElement/text/endElement, so the proxy captures the structure).",
        "     */",
        "    private boolean realBuilderUsed;",
        "",
        "    private FragmentBuilder<?> newFragmentBuilder(final RecordingBuilder recording) {",
        "        try {",
        "            final Class<?> pcClass = Class.forName(",
        '                    "com.tibco.genxdm.bridge.txdm.TxdmProcessingContext");',
        "            final Object pc = pcClass.getDeclaredConstructor().newInstance();",
        "            realBuilderUsed = true;",
        '            return (FragmentBuilder<?>) pcClass.getMethod("newFragmentBuilder").invoke(pc);',
        "        } catch (final Throwable t) {",
        "            realBuilderUsed = false;",
        "            return recording.proxy();",
        "        }",
        "    }",
        "",
        "    private static final class RecordingBuilder implements InvocationHandler {",
        "",
        "        private final java.util.List<String> elementNames = new java.util.ArrayList<String>();",
        "",
        "        FragmentBuilder<?> proxy() {",
        "            return (FragmentBuilder<?>) Proxy.newProxyInstance(",
        "                    getClass().getClassLoader(),",
        "                    new Class<?>[] {FragmentBuilder.class}, this);",
        "        }",
        "",
        "        @Override",
        "        public Object invoke(final Object proxy, final Method method, final Object[] args) {",
        '            if ("startElement".equals(method.getName()) && args != null',
        "                    && args.length > 1 && args[1] instanceof String) {",
        "                elementNames.add((String) args[1]);",
        "            }",
        '            if ("toString".equals(method.getName())) {',
        '                return "RecordingBuilder";',
        "            }",
        '            if ("hashCode".equals(method.getName())) {',
        "                return Integer.valueOf(System.identityHashCode(this));",
        "            }",
        '            if ("equals".equals(method.getName())) {',
        "                return Boolean.valueOf(proxy == args[0]);",
        "            }",
        "            return defaultValue(method.getReturnType());",
        "        }",
        "    }",
        "",
    ]


def _render_starter(ctx: _Ctx) -> list[str]:
    out_cls = _bean(ctx, f"{ctx.name}Output", ctx.activity.output)
    imports = _imports_for(ctx, out_cls)
    imports += [
        "java.lang.reflect.InvocationHandler",
        "java.lang.reflect.Method",
        "java.lang.reflect.Proxy",
        "org.genxdm.io.FragmentBuilder",
    ]
    lines = _header(ctx, imports)
    lines += [line.format(name=ctx.name) for line in _BANNER]
    lines += [
        '@SuppressWarnings("rawtypes")',
        f"public class {ctx.name}LogicTest {{",
        "",
        "    @Test",
        "    void outputBeanAcceptsSampleValues() {",
        f"        final {ctx.name}Output output = sampleOutput();",
    ]
    assertions = _getter_assertions("output", out_cls)
    if assertions:
        lines += [f"        {line}" for line in assertions]
    else:
        lines += ["        assertNotNull(output);"]
    lines += [
        "    }",
        "",
        "    @Test",
        "    void outputBeanWritesFieldsWithoutEngine() throws Exception {",
        f"        final {ctx.name}Output output = sampleOutput();",
        "        final RecordingBuilder recording = new RecordingBuilder();",
        "        final FragmentBuilder<?> builder = newFragmentBuilder(recording);",
        '        builder.startDocument(null, "xml");',
        f'        builder.startElement("", "{ctx.name}Output", "ns0");',
        "        output.writeFields(builder);",
        "        builder.endElement();",
        "        builder.endDocument();",
        "        if (realBuilderUsed) {",
        "            assertNotNull(builder.getNode());",
        "        } else {",
    ]
    if out_cls.nodes:
        first_field = out_cls.nodes[0].field.name
        lines.append(f"            assertTrue(recording.elementNames.contains({java_string(first_field)}),")
        lines.append(f'                    "writeFields wrote no <{first_field}> element");')
    else:
        lines.append(f'            assertTrue(recording.elementNames.contains("{ctx.name}Output"));')
    lines += [
        "        }",
        "    }",
        "",
        "    @Test",
        "    void eventSourceInstantiatesWithConfig() {",
        f"        final {ctx.runtime_class} eventSource = new {ctx.runtime_class}();",
        "        eventSource.activityConfig = createActivityConfig();",
        "        assertNotNull(eventSource.activityConfig);",
        "        assertFalse(eventSource.isStarted());",
        "        // onStart()/emit(...) are not called: producing an event needs the",
        "        // engine's eventSourceContext (newEvent), exercised by palettekit engine.",
        "    }",
        "",
        f"    private {ctx.name}Output sampleOutput() {{",
        f"        final {ctx.name}Output output = new {ctx.name}Output();",
    ]
    lines += [f"        {line}" for line in _populate_lines("output", out_cls, f"{ctx.name}Output")]
    lines += ["        return output;", "    }", ""]
    lines += _config_method(ctx)
    lines += _default_value_helper()
    lines += _recording_builder()
    lines += ["}", ""]
    return lines
