"""Java source fragments shared by the sync, async and starter unit tests."""

from __future__ import annotations

from ..java_emitter import java_string
from ..logic_codegen import _Class, setter_name
from .context import _Ctx
from .samples import _needs_bigdecimal, _populate_lines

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
