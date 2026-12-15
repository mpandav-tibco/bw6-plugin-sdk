"""Generated per-activity unit tests and the ``palettekit test --unit`` runner.

For every activity with a built-in runtime variant this module renders a
JUnit 5 test once under ``logic/test/<Activity>LogicTest.java`` next to the
descriptor (user-owned, like the ``logic/`` activity stubs: created once,
never overwritten).  The test lives in the activity's runtime package of the
*final* palette (multi-activity palettes suffix the package per activity),
so it can call the ``protected`` typed logic entry point and use the typed
``<Activity>Input`` / ``<Activity>Output`` beans directly.

No BW engine is started: the sync test calls ``execute(input)``, the async
test calls ``start(input, job)`` with a ``java.lang.reflect.Proxy``
``AsyncActivityController``, and the starter/signalin test exercises the
typed output bean (getters, plus ``writeFields`` against a real genxdm
``FragmentBuilder`` when the TxDM bridge is present, otherwise a recording
``FragmentBuilder`` proxy).  Everything the BW engine alone provides - XML
node decoding/encoding through a ``ProcessContext``, ``postExecute``,
``emit``/``newEvent``, shared-resource injection - is *not* exercised here;
use ``palettekit test`` / the headless engine for that.

``run_unit_tests`` builds the workspace (render + EMF codegen + compile,
reusing ``palettekit.build``), compiles ``logic/test/*.java`` against the
BW classpath plus the JUnit 5 jars shipped with BW, and runs them through
the JUnit Platform Launcher with a tiny generated runner - no Maven/Gradle.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import build as buildmod
from .descriptor import Activity, Descriptor, Field, load
from .errors import BuildError, PaletteKitError
from .generator import warn_orphan_logic
from .java_emitter import java_string
from .logic_codegen import _build_class, _Class, getter_name, setter_name
from .verify import verify_workspace

# ---------------------------------------------------------------------------
# naming / context
# ---------------------------------------------------------------------------

_VARIANTS = ("sync", "async", "starter", "signalin")


@dataclass(frozen=True)
class _Ctx:
    descriptor: Descriptor
    activity: Activity
    variant: str
    typed: bool
    runtime_package: str
    model_type: str
    factory_type: str
    runtime_class: str

    @property
    def name(self) -> str:
        return self.activity.name

    @property
    def model_simple(self) -> str:
        return self.activity.name

    @property
    def factory_simple(self) -> str:
        return self.factory_type.rsplit(".", 1)[-1]


def _is_multi(descriptor: Descriptor) -> bool:
    return len(descriptor.activities) > 1


def _runtime_package(descriptor: Descriptor, activity: Activity) -> str:
    base = f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.runtime"
    return f"{base}.{activity.name.lower()}" if _is_multi(descriptor) else base


def _model_package(descriptor: Descriptor, activity: Activity) -> str:
    base = f"{descriptor.palette.package}.palette.{descriptor.palette.name.lower()}.model"
    if _is_multi(descriptor):
        base = f"{base}.{activity.name.lower()}"
    return f"{base}.{descriptor.palette.name.lower()}"


def _runtime_class(activity: Activity, variant: str) -> str:
    return {
        "sync": f"{activity.name}SynchronousActivity",
        "async": f"{activity.name}AsynchronousActivity",
        "starter": f"{activity.name}EventSource",
        "signalin": f"{activity.name}EventSource",
    }[variant]


def _variant(activity: Activity) -> str | None:
    variant = activity.runtime_template or activity.kind
    return variant if variant in _VARIANTS else None


def _logic_dir(descriptor: Descriptor) -> Path | None:
    if descriptor.source is None:
        return None
    return Path(descriptor.source).resolve().parent / "logic"


def _is_typed(logic_dir: Path | None, activity: Activity, runtime_class: str) -> bool:
    """Whether the user-owned class extends the generated typed base.

    A missing file will be created as a typed stub by the next build; an
    existing raw-API class (``extends AsyncActivity`` etc.) keeps its shape,
    and the generated test must match it to compile at all.
    """
    if logic_dir is None:
        return True
    path = logic_dir / f"{runtime_class}.java"
    if not path.is_file():
        return True
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    return re.search(rf"extends\s+{re.escape(activity.name)}ActivityBase\b", text) is not None


def _context(descriptor: Descriptor, activity: Activity, logic_dir: Path | None) -> _Ctx:
    variant = _variant(activity)
    if variant is None:
        raise ValueError(
            f"activity {activity.name}: runtimeTemplate "
            f"{activity.runtime_template!r} is not a built-in variant; "
            "no typed unit test is generated for a custom template")
    runtime_class = _runtime_class(activity, variant)
    model_pkg = _model_package(descriptor, activity)
    return _Ctx(
        descriptor=descriptor, activity=activity, variant=variant,
        typed=_is_typed(logic_dir, activity, runtime_class),
        runtime_package=_runtime_package(descriptor, activity),
        model_type=f"{model_pkg}.{activity.name}",
        factory_type=f"{model_pkg}.{descriptor.palette.name}Factory",
        runtime_class=runtime_class,
    )


def test_file_name(activity: Activity) -> str:
    return f"{activity.name}LogicTest.java"


def logic_test_dir(descriptor: Descriptor) -> Path | None:
    logic = _logic_dir(descriptor)
    return logic / "test" if logic is not None else None


# ---------------------------------------------------------------------------
# sample values / bean population
# ---------------------------------------------------------------------------

def _reserved(ctx: _Ctx) -> set[str]:
    names = {f"{ctx.name}Xml", f"{ctx.name}Input", f"{ctx.name}Output",
             f"{ctx.name}ActivityBase"}
    if ctx.variant == "async":
        names.add(f"{ctx.name}Job")
    if ctx.activity.fault and ctx.variant in ("sync", "async"):
        names |= {f"{ctx.name}Fault", f"{ctx.name}FaultException"}
    return names


def _bean(ctx: _Ctx, bean_name: str, fields: list[Field]) -> _Class:
    return _build_class(bean_name, fields, _reserved(ctx))


def _needs_bigdecimal(cls: _Class) -> bool:
    for node in cls.nodes:
        if node.kind in ("scalar", "list-scalar") and node.java_type == "BigDecimal":
            return True
        if node.nested is not None and _needs_bigdecimal(node.nested):
            return True
    return False


_DATE_SAMPLES = {
    "date": "2024-01-15",
    "datetime": "2024-01-15T10:30:00",
    "time": "10:30:00",
}


def _sample_expr(field: Field, java_type: str, type_name: str) -> str:
    """Java expression for one sample value of ``java_type``."""
    if field.enum and type_name == "string":
        return java_string(field.enum[0])
    if java_type == "String":
        sample = _DATE_SAMPLES.get(type_name, f"sample-{field.name}")
        return java_string(sample)
    return {
        "Integer": "1", "Long": "1L", "Short": "(short) 1", "Boolean": "true",
        "Double": "1.5", "Float": "1.5f", "BigDecimal": 'new BigDecimal("1.50")',
    }[java_type]


def _assert_expr(field: Field, java_type: str, type_name: str) -> str:
    """Sample expression as an ``Object`` for ``assertEquals(Object, Object)``."""
    sample = _sample_expr(field, java_type, type_name)
    wrapper = {
        "Integer": "Integer", "Long": "Long", "Short": "Short",
        "Boolean": "Boolean", "Double": "Double", "Float": "Float",
    }.get(java_type)
    return f"{wrapper}.valueOf({sample})" if wrapper else sample


def _populate_lines(var: str, cls: _Class, outer: str) -> list[str]:
    lines: list[str] = []
    for index, node in enumerate(cls.nodes):
        field = node.field
        if node.kind == "scalar":
            lines.append(f"{var}.{setter_name(field.name)}({_sample_expr(field, node.java_type, field.type)});")
        elif node.kind == "object":
            assert node.nested is not None  # _build_class sets it for objects
            child = f"{var}_{index}"
            qualified = f"{outer}.{node.java_type}"
            lines.append(f"final {qualified} {child} = new {qualified}();")
            lines += _populate_lines(child, node.nested, qualified)
            lines.append(f"{var}.{setter_name(field.name)}({child});")
        elif node.kind == "list-scalar":
            sample = _sample_expr(field, node.java_type, field.item_type)
            lines.append(f"{var}.{getter_name(field.name)}().add({sample});")
        else:  # list-object
            assert node.nested is not None  # _build_class sets it for lists of objects
            child = f"{var}_{index}"
            qualified = f"{outer}.{node.java_type}"
            lines.append(f"final {qualified} {child} = new {qualified}();")
            lines += _populate_lines(child, node.nested, qualified)
            lines.append(f"{var}.{getter_name(field.name)}().add({child});")
    return lines


def _getter_assertions(var: str, cls: _Class) -> list[str]:
    lines: list[str] = []
    for node in cls.nodes:
        field = node.field
        getter = getter_name(field.name)
        if node.kind == "scalar":
            expected = _assert_expr(field, node.java_type, field.type)
            lines.append(f"assertEquals({expected}, {var}.{getter}());")
        elif node.kind == "object":
            lines.append(f"assertNotNull({var}.{getter}());")
        else:
            lines.append(f"assertEquals(1, {var}.{getter}().size());")
    return lines


def _output_hints(var: str, cls: _Class) -> list[str]:
    lines = []
    for node in cls.nodes:
        getter = getter_name(node.field.name)
        if node.kind in ("scalar", "object"):
            lines.append(f"// assertNotNull({var}.{getter}());")
        else:
            lines.append(f"// assertFalse({var}.{getter}().isEmpty());")
    return lines


# ---------------------------------------------------------------------------
# Java fragments shared by the kinds
# ---------------------------------------------------------------------------

_BANNER = [
    "/*",
    " * Unit test for the {name} activity - YOURS to edit.",
    " *",
    " * PaletteKit created this file once under logic/test/ and never overwrites",
    " * it. Run it engine-free with: palettekit test --unit -d palette.yaml",
    " * It calls the typed logic entry point directly (no BW engine, no XML",
    " * node), so BW plumbing (ProcessContext decoding, postExecute, emit) is",
    " * not exercised here - see docs/ACTIVITY-LOGIC.md, Testing your logic.",
    " */",
]


def _header(ctx: _Ctx, imports: list[str]) -> list[str]:
    lines = [f"package {ctx.runtime_package};", ""]
    lines += [f"import {i};" for i in sorted(set(imports))]
    lines += ["", "// @formatter:off"]
    return lines


def _config_method(ctx: _Ctx) -> list[str]:
    lines = [
        f"    private {ctx.model_simple} createActivityConfig() {{",
        f"        final {ctx.model_simple} config = {ctx.factory_simple}.eINSTANCE.create{ctx.name}();",
    ]
    for prop in ctx.activity.properties:
        if prop.default != "":
            setter = setter_name(prop.name)
            lines.append(f"        config.{setter}({java_string(prop.default)});  // descriptor default")
    lines += ["        return config;", "    }", ""]
    return lines


def _sample_input_method(ctx: _Ctx, in_cls: _Class) -> list[str]:
    lines = [
        f"    private {ctx.name}Input sampleInput() {{",
        f"        final {ctx.name}Input input = new {ctx.name}Input();",
    ]
    lines += [f"        {line}" for line in _populate_lines("input", in_cls, f"{ctx.name}Input")]
    lines += ["        return input;", "    }", ""]
    return lines


def _default_value_helper() -> list[str]:
    return [
        "    private static Object defaultValue(final Class<?> type) {",
        "        if (!type.isPrimitive()) {",
        "            return null;",
        "        }",
        "        if (type == boolean.class) {",
        '            return Boolean.FALSE;',
        "        }",
        "        if (type == char.class) {",
        "            return Character.valueOf('\\0');",
        "        }",
        "        if (type == byte.class) {",
        "            return Byte.valueOf((byte) 0);",
        "        }",
        "        if (type == short.class) {",
        "            return Short.valueOf((short) 0);",
        "        }",
        "        if (type == int.class) {",
        "            return Integer.valueOf(0);",
        "        }",
        "        if (type == long.class) {",
        "            return Long.valueOf(0L);",
        "        }",
        "        if (type == float.class) {",
        "            return Float.valueOf(0f);",
        "        }",
        "        return Double.valueOf(0d);",
        "    }",
        "",
    ]


def _capturing_controller() -> list[str]:
    return [
        "    /** Records setDone/setPending/setReady on a Proxy AsyncActivityController. */",
        "    private static final class CapturingController implements InvocationHandler {",
        "",
        "        private boolean setDoneCalled;",
        "        private boolean setPendingCalled;",
        "        private boolean setReadyCalled;",
        "",
        "        AsyncActivityController proxy() {",
        "            return (AsyncActivityController) Proxy.newProxyInstance(",
        "                    getClass().getClassLoader(),",
        "                    new Class<?>[] {AsyncActivityController.class}, this);",
        "        }",
        "",
        "        @Override",
        "        public Object invoke(final Object proxy, final Method method, final Object[] args) {",
        '            if ("setDone".equals(method.getName())) {',
        "                setDoneCalled = true;",
        "                return null;",
        "            }",
        '            if ("setPending".equals(method.getName())) {',
        "                setPendingCalled = true;",
        "                return Proxy.newProxyInstance(getClass().getClassLoader(),",
        "                        new Class<?>[] {AsyncActivityCompletionNotifier.class}, this);",
        "            }",
        '            if ("setReady".equals(method.getName())) {',
        "                setReadyCalled = true;",
        "                return null;",
        "            }",
        '            if ("toString".equals(method.getName())) {',
        '                return "CapturingController";',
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


def _imports_for(ctx: _Ctx, *beans: _Class) -> list[str]:
    imports = [
        "static org.junit.jupiter.api.Assertions.*",
        ctx.model_type,
        ctx.factory_type,
        "org.junit.jupiter.api.Test",
    ]
    if any(_needs_bigdecimal(bean) for bean in beans):
        imports.append("java.math.BigDecimal")
    return imports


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


def render_unit_test(descriptor: Descriptor, activity: Activity,
                     *, logic_dir: Path | None = None) -> str:
    """Render the unit test for one activity (typed shape by default)."""
    effective_logic = logic_dir if logic_dir is not None else _logic_dir(descriptor)
    ctx = _context(descriptor, activity, effective_logic)
    if ctx.variant == "sync":
        lines = _render_sync(ctx)
    elif ctx.variant == "async":
        lines = _render_async(ctx)
    else:
        lines = _render_starter(ctx)
    return "\n".join(lines)


def ensure_unit_tests(descriptor: Descriptor) -> list[Path]:
    """Create missing ``logic/test/<Activity>LogicTest.java`` files once.

    Existing files are never overwritten.  Returns the per-activity test
    paths (created and pre-existing) for built-in variants.
    """
    test_dir = logic_test_dir(descriptor)
    if test_dir is None:
        return []
    paths: list[Path] = []
    for activity in descriptor.activities:
        if _variant(activity) is None:
            continue
        path = test_dir / test_file_name(activity)
        paths.append(path)
        if path.is_file():
            continue
        text = render_unit_test(descriptor, activity)
        test_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"[palettekit] created {path} - this file is yours; it is never overwritten")
    return paths


def find_unit_tests(descriptor: Descriptor) -> list[Path]:
    test_dir = logic_test_dir(descriptor)
    if test_dir is None or not test_dir.is_dir():
        return []
    return sorted(test_dir.rglob("*.java"))


# ---------------------------------------------------------------------------
# JUnit jars shipped with BW
# ---------------------------------------------------------------------------

_JUNIT_SLOTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("junit-jupiter-api", ("junit-jupiter-api_*.jar",)),
    ("junit-jupiter-engine", ("junit-jupiter-engine_*.jar",)),
    ("junit-platform-commons", ("junit-platform-commons_*.jar",)),
    ("junit-platform-engine", ("junit-platform-engine_*.jar",)),
    ("junit-platform-launcher", ("junit-platform-launcher_*.jar",)),
    ("opentest4j", ("org.opentest4j_*.jar", "opentest4j*.jar")),
)
_APIGUARDIAN_PATTERNS = ("org.apiguardian.api_*.jar", "org.apiguardian_*.jar", "apiguardian*.jar")


def _newest_jar(patterns: tuple[str, ...], roots: list[Path]) -> Path | None:
    for root in roots:
        found: list[Path] = []
        for pattern in patterns:
            found.extend(root.glob(pattern))
        if found:
            return sorted(found, key=lambda p: (buildmod._jar_identity(p)[1], str(p)), reverse=True)[0]
    return None


def _jar_for_slot(label: str, patterns: tuple[str, ...], roots: list[Path],
                  bw_home: Path) -> Path | None:
    jar = _newest_jar(patterns, roots) or _newest_jar(patterns, [bw_home])
    if jar is not None or label == "opentest4j":
        return jar
    # last resort: a recursive search (only reached in odd layouts)
    candidates = [p for pat in patterns for p in bw_home.rglob(pat)]
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: (buildmod._jar_identity(p)[1], str(p)), reverse=True)[0]


def _junit_roots(bw_home: Path) -> list[Path]:
    touchpoint = (bw_home / "eclipse-platform" / "bundlepool" / "1.0"
                  / "org.eclipse.equinox.p2.touchpoint.eclipse" / "plugins")
    return [touchpoint, bw_home / "p2repos" / "plugins"]


def find_junit_jars(bw_home: Path) -> list[Path]:
    """Locate the JUnit 5 jars shipped with a BW installation.

    Raises ``PaletteKitError`` with an actionable message when a required
    jar is missing, instead of letting javac/java fail obscurely later.
    """
    bw_home = Path(bw_home)
    roots = _junit_roots(bw_home)
    jars: list[Path] = []
    missing: list[str] = []
    for label, patterns in _JUNIT_SLOTS:
        jar = _jar_for_slot(label, patterns, roots, bw_home)
        if jar is None:
            missing.append(f"{label} ({'|'.join(patterns)})")
        else:
            jars.append(jar)
    extra = _newest_jar(_APIGUARDIAN_PATTERNS, roots)
    if extra is not None:
        jars.append(extra)
    if missing:
        raise PaletteKitError(
            "JUnit 5 jars not found under " + str(bw_home)
            + ": missing " + ", ".join(missing) + ". Pass --bw-home (or set BW_HOME) "
            "pointing at a BusinessWorks installation that ships JUnit 5 "
            "(junit-jupiter-*/junit-platform-* under "
            "eclipse-platform/bundlepool/1.0/org.eclipse.equinox.p2.touchpoint.eclipse/plugins).")
    return jars


# ---------------------------------------------------------------------------
# workspace build (reuse) and runner
# ---------------------------------------------------------------------------

_RUNNER_JAVA = """import java.io.PrintWriter;

import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;

/** Tiny JUnit Platform Launcher runner generated by palettekit test --unit. */
public final class PaletteKitUnitTestRunner {

    private PaletteKitUnitTestRunner() {
    }

    public static void main(final String[] args) {
        final LauncherDiscoveryRequestBuilder builder = LauncherDiscoveryRequestBuilder.request();
        for (final String className : args) {
            builder.selectors(DiscoverySelectors.selectClass(className));
        }
        final LauncherDiscoveryRequest request = builder.build();
        final Launcher launcher = LauncherFactory.create();
        final SummaryGeneratingListener listener = new SummaryGeneratingListener();
        launcher.execute(request, listener);
        final PrintWriter out = new PrintWriter(System.out, true);
        listener.getSummary().printTo(out);
        listener.getSummary().printFailuresTo(out, 20);
        final long succeeded = listener.getSummary().getTestsSucceededCount();
        final long failed = listener.getSummary().getTotalFailureCount();
        final long aborted = listener.getSummary().getTestsAbortedCount();
        final long total = listener.getSummary().getTestsFoundCount();
        System.out.println("[palettekit] unit tests: " + succeeded + " passed, " + failed
                + " failed, " + aborted + " aborted/skipped, " + total + " found");
        System.exit(failed == 0 && succeeded > 0 ? 0 : 1);
    }
}
"""


def _workspace_fingerprint(descriptor: Descriptor) -> str:
    digest = hashlib.sha256()
    source = Path(descriptor.source) if descriptor.source else None
    if source is not None and source.is_file():
        digest.update(source.read_bytes())
        logic = source.resolve().parent / "logic"
        if logic.is_dir():
            for path in sorted(logic.rglob("*.java")):
                rel = path.relative_to(logic)
                if rel.parts and rel.parts[0] == "test":
                    continue
                digest.update(str(rel).encode())
                digest.update(path.read_bytes())
    package_dir = Path(__file__).resolve().parent
    for path in sorted(package_dir.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _workspace_ready(workspace: Path, marker: Path, fingerprint: str) -> bool:
    if not workspace.is_dir() or not marker.is_file():
        return False
    if marker.read_text(encoding="utf-8").strip() != fingerprint:
        return False
    return any(next((p for p in project.rglob("*.class")), None) is not None
               for project in sorted(workspace.iterdir())
               if project.is_dir() and ".runtime" in project.name)


def _build_workspace(descriptor: Descriptor, bw_home: Path, out: Path) -> Path:
    workspace = out / "workspace"
    work = out / ".work" / "unit-tests"
    work.mkdir(parents=True, exist_ok=True)
    if len(descriptor.activities) > 1:
        from .sdk_generator import generate as generate_sdk
        generate_sdk(descriptor, workspace, work / "staging")
    else:
        from .generator import render as render_single
        render_single(descriptor, workspace)
    if descriptor.shared_resources:
        from .sharedresource_generator import generate_shared_resources
        generate_shared_resources(descriptor, workspace)
    warn_orphan_logic(descriptor)
    qualifier = __import__("datetime").datetime.now().strftime("%Y%m%d%H%M")
    buildmod.finalize_versions(workspace, qualifier)
    verify_workspace(workspace)
    buildmod.run_emf_codegen(workspace, bw_home, work)
    logic_dir = Path(descriptor.source).resolve().parent / "logic" if descriptor.source else None
    jobs = min(4, os.cpu_count() or 2)
    buildmod.compile_projects(workspace, bw_home, work, jobs=jobs, logic_dir=logic_dir)
    return workspace


def _quote(value: object) -> str:
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _run_with_argfile(exe: Path, argfile: Path, lines: list[str],
                      *, capture: bool) -> subprocess.CompletedProcess:
    argfile.parent.mkdir(parents=True, exist_ok=True)
    argfile.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return subprocess.run([str(exe), f"@{argfile}"],
                          capture_output=capture, text=capture, check=False)


def _test_class_names(test_files: list[Path]) -> list[str]:
    names: list[str] = []
    for path in test_files:
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        if "@Test" not in text and "@ParameterizedTest" not in text:
            continue
        package = re.search(r"^\s*package\s+([\w.]+)\s*;", text, re.MULTILINE)
        klass = (re.search(r"public\s+(?:final\s+)?class\s+(\w+)", text)
                 or re.search(r"class\s+(\w+)", text))
        if package and klass:
            names.append(f"{package.group(1)}.{klass.group(1)}")
    return names


def _prepare_unit_dir(out: Path) -> tuple[Path, Path, Path]:
    unit_dir = out / "unit-tests"
    classes = unit_dir / "classes"
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir(parents=True)
    runner_src = unit_dir / "src" / "PaletteKitUnitTestRunner.java"
    runner_src.parent.mkdir(parents=True, exist_ok=True)
    runner_src.write_text(_RUNNER_JAVA, encoding="utf-8", newline="\n")
    return unit_dir, classes, runner_src


def _test_classpath(bw_home: Path, workspace: Path, junit_jars: list[Path]) -> list[str]:
    projects = [str(p) for p in sorted(workspace.iterdir()) if p.is_dir()]
    return projects + buildmod._classpath(bw_home) + [str(j) for j in junit_jars]


def _compile_tests(*, javac: Path, unit_dir: Path, classes: Path, runner_src: Path,
                   test_files: list[Path], classpath: list[str]) -> bool:
    javac_lines = ["-encoding", "UTF-8", "-nowarn", "-proc:none",
                   "-cp", _quote(os.pathsep.join(classpath)), "-d", _quote(classes)]
    javac_lines += [_quote(p) for p in [*test_files, runner_src]]
    proc = _run_with_argfile(javac, unit_dir / "javac.args", javac_lines, capture=True)
    if proc.returncode == 0:
        return True
    print(proc.stdout or "", end="")
    print(proc.stderr or "", end="")
    print("[palettekit] ERROR: compiling the unit tests failed (errors above)")
    return False


def _run_junit(*, java: Path, unit_dir: Path, classes: Path, classpath: list[str],
               class_names: list[str]) -> int:
    run_classpath = [str(classes)] + classpath
    java_lines = ["-cp", _quote(os.pathsep.join(run_classpath)),
                  "PaletteKitUnitTestRunner"] + [_quote(name) for name in class_names]
    proc = _run_with_argfile(java, unit_dir / "java.args", java_lines, capture=True)
    if proc.stdout:
        sys.stdout.write(proc.stdout)
    if proc.stderr:
        sys.stderr.write(proc.stderr)
    return 0 if proc.returncode == 0 else 1


def _compile_and_run(*, bw_home: Path, workspace: Path, out: Path,
                     test_files: list[Path], class_names: list[str],
                     junit_jars: list[Path]) -> int:
    paths = buildmod._bw_paths(bw_home)
    unit_dir, classes, runner_src = _prepare_unit_dir(out)
    classpath = _test_classpath(bw_home, workspace, junit_jars)
    if not _compile_tests(javac=paths["javac"], unit_dir=unit_dir, classes=classes,
                          runner_src=runner_src, test_files=test_files, classpath=classpath):
        return 1
    return _run_junit(java=paths["java"], unit_dir=unit_dir, classes=classes,
                      classpath=classpath, class_names=class_names)


def _find_tests_or_report(model: Descriptor,
                          descriptor_path: Path) -> tuple[list[Path], list[str]] | None:
    """Create/validate the generated tests; print guidance and return None."""
    ensure_unit_tests(model)
    test_files = find_unit_tests(model)
    if not test_files:
        print(f"[palettekit] ERROR: no unit tests found under {logic_test_dir(model)} for "
              f"{descriptor_path.name}. Activities with a custom runtimeTemplate have no "
              "generated test; add a <Activity>LogicTest.java there or remove the "
              "custom template to get the generated one.")
        return None
    class_names = _test_class_names(test_files)
    if not class_names:
        print(f"[palettekit] ERROR: no @Test methods found under {logic_test_dir(model)}; "
              "the generated <Activity>LogicTest.java files declare them - "
              "delete a broken file and re-run to regenerate it.")
        return None
    return test_files, class_names


def _resolve_bw_home(bw_home: Path | None) -> Path | None:
    """Validate the BW home; print actionable guidance and return None."""
    if bw_home is None:
        print("[palettekit] ERROR: palettekit test --unit needs a BusinessWorks "
              "installation: pass --bw-home <BW_HOME> (or set BW_HOME) - the JUnit 5 "
              "jars and the BW runtime classpath come from there.")
        return None
    resolved = Path(bw_home).expanduser().resolve()
    bw_paths = buildmod._bw_paths(resolved)
    usable = (bw_paths["bw"].is_dir() and bw_paths["javac"].is_file()
              and bw_paths["java"].is_file())
    if not usable:
        print(f"[palettekit] ERROR: no usable BusinessWorks installation at {resolved} "
              f"(expected {bw_paths['bw']} and the bundled JDK under tibcojre64). "
              "Pass --bw-home pointing at a BW 6 installation (or set BW_HOME).")
        return None
    return resolved


def _junit_jars_or_report(bw_home: Path) -> list[Path] | None:
    try:
        return find_junit_jars(bw_home)
    except PaletteKitError as exc:
        print(f"[palettekit] ERROR: {exc}")
        return None


def _ensure_workspace_or_report(model: Descriptor, bw_home: Path, out: Path) -> Path | None:
    workspace = out / "workspace"
    marker = out / "unit-tests" / "workspace.fingerprint"
    fingerprint = _workspace_fingerprint(model)
    try:
        if _workspace_ready(workspace, marker, fingerprint):
            print(f"[palettekit] reusing built workspace at {workspace}")
        else:
            print(f"[palettekit] building runtime workspace at {workspace}")
            _build_workspace(model, bw_home, out)
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(fingerprint + "\n", encoding="utf-8")
    except SystemExit as exc:
        print(f"[palettekit] ERROR: building the runtime workspace failed: {exc.code}")
        return None
    except (PaletteKitError, BuildError, OSError) as exc:
        print(f"[palettekit] ERROR: building the runtime workspace failed: {exc}")
        return None
    return workspace


def run_unit_tests(*, descriptor: Path, bw_home: Path | None, out: Path) -> int:
    """Implementation of ``palettekit test --unit``. Returns a process exit code."""
    descriptor = Path(descriptor).expanduser().resolve()
    out = Path(out).expanduser()
    try:
        model = load(descriptor)
    except Exception as exc:  # noqa: BLE001 - CLI boundary: any load failure is one line
        print(f"[palettekit] ERROR: could not load descriptor {descriptor}: {exc}")
        return 1
    found = _find_tests_or_report(model, descriptor)
    resolved_bw = _resolve_bw_home(bw_home) if found is not None else None
    junit_jars = _junit_jars_or_report(resolved_bw) if resolved_bw is not None else None
    workspace = (_ensure_workspace_or_report(model, resolved_bw, out)
                 if resolved_bw is not None and junit_jars is not None else None)
    if found is None or resolved_bw is None or junit_jars is None or workspace is None:
        return 1
    test_files, class_names = found
    return _compile_and_run(bw_home=resolved_bw, workspace=workspace, out=out,
                            test_files=test_files, class_names=class_names,
                            junit_jars=junit_jars)
