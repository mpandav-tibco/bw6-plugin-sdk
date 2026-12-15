"""Emitter-backed runtime activity sources.

This replaces the ``@@PLACEHOLDER@@`` Java templates under
``templates/variants``: each runtime class is assembled as a small emitter
AST (``JavaFile``/``Class``/``Method``/``Field``/statements) instead of being
text-substituted.  Static method bodies that are pure business logic stay as
``Raw`` fragments, which is exactly what the emitter's escape hatch is for;
everything structural (package, imports, type header, members, dynamic names)
goes through the typed nodes.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass

from .java_emitter import (
    Assign,
    Call,
    CallStmt,
    Catch,
    Class,
    Comment,
    Field,
    JavaFile,
    Lit,
    Method,
    Param,
    Raw,
    Ref,
    Return,
    Try,
)
from .render_model import RenderModel, as_render_model


@dataclass(frozen=True)
class RuntimeSource:
    """One generated Java file: its name and the text/emitter file that renders it.

    ``user_owned`` sources are written once to ``logic/`` next to the
    descriptor and never overwritten; the generator then compiles the user's
    copy instead of regenerating it.
    """

    filename: str
    java_file: JavaFile | None = None
    text: str | None = None
    user_owned: bool = False

    def render(self) -> str:
        if self.text is not None:
            return self.text
        assert self.java_file is not None
        return self.java_file.render()


def _raw(code: str) -> Raw:
    """A static Java fragment, dedented so the statement list re-indents it."""
    return Raw(textwrap.dedent(code).strip("\n"))


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _pkg(rm: RenderModel) -> str:
    return f"{rm.palette.package}.palette.{rm.palette.name.lower()}.runtime"


def _model_type(rm: RenderModel) -> str:
    palette = rm.palette.name.lower()
    return f"{rm.palette.package}.palette.{palette}.model.{palette}.{rm.activity.name}"


def _constants(rm: RenderModel) -> str:
    return f"{rm.palette.name.upper()}Constants"


def _runtime_class_name(rm: RenderModel) -> str:
    name = rm.activity.name
    return {
        "sync": f"{name}SynchronousActivity",
        "async": f"{name}AsynchronousActivity",
        "starter": f"{name}EventSource",
    }.get(rm.activity.kind, f"{name}SynchronousActivity")


def _runtime_property_getter(rm: RenderModel) -> str:
    props = rm.activity.general_properties
    if not props:
        return Lit(None).render()
    return Call(Ref("activityConfig"), f"get{_cap(props[0].name)}", []).render()


def _activity_config(rm: RenderModel) -> Field:
    return Field(_model_type(rm), "activityConfig", modifiers=("public",),
                 annotations=("Property",))


def _shared_resource(rm: RenderModel) -> tuple[str, str, str] | None:
    """``(runtime class, model attribute, field name)`` of the shared resource the activity uses.

    BW injects the resource object into a field annotated ``@Property(name = <attribute>)``,
    where the attribute is the activity property that holds the resource reference.
    """
    ctx = _resource_ctx(rm)
    if not ctx["RESOURCE_CLASS"]:
        return None
    attribute = ctx["RESOURCE_PROPERTY_GETTER"][len("get"):]
    return (f"{ctx['RESOURCE_PACKAGE']}.{ctx['RESOURCE_CLASS']}", attribute,
            attribute[:1].lower() + attribute[1:])


def _shared_resource_imports(rm: RenderModel) -> tuple[str, ...]:
    bound = _shared_resource(rm)
    return (bound[0],) if bound else ()


def _shared_resource_field(rm: RenderModel) -> tuple[Field, ...]:
    bound = _shared_resource(rm)
    if bound is None:
        return ()
    return (Field(bound[0].rsplit(".", 1)[-1], bound[2], modifiers=("public",),
                  annotations=(f'Property(name = "{bound[1]}")',)),)


def _lifecycle_members(rm: RenderModel) -> tuple[Method, ...]:
    return (
        Method("void", "init", body=(Raw("super.init();"),), modifiers=("public",),
               annotations=("Override",), throws=("ActivityLifecycleFault",)),
        Method("void", "destroy", body=(Raw("super.destroy();"),), modifiers=("public",),
               annotations=("Override",)),
    )


# ---------------------------------------------------------------------------
# generic SDK activities
# ---------------------------------------------------------------------------
#
# A default ``sync`` activity is a typed base class (generated) plus a
# user-owned subclass (see logic_codegen).  ``async`` and ``starter`` stay
# single-class skeletons, but they too are user-owned once created.


def _property_getters(rm: RenderModel) -> list[str]:
    props = [*rm.activity.general_properties, *rm.activity.advanced_properties]
    getters = [f"activityConfig.get{_cap(p.name)}()  - {p.label or p.name}" for p in props]
    if rm.activity.schema == "dynamic":
        getters.append(
            "activityConfig.getInputElementQName()  - Input Editor selection "
            "(javax.xml.namespace.QName; may be null = descriptor default)")
        getters.append(
            "activityConfig.getOutputElementQName()  - Output Editor selection "
            "(javax.xml.namespace.QName; may be null = descriptor default)")
    return getters


def _sync_sources(rm: RenderModel, stub_body: str | None = None) -> tuple[RuntimeSource, ...]:
    from .logic_codegen import render_sync_logic

    logic = render_sync_logic(
        package=_pkg(rm), activity=rm.activity.name, constants=_constants(rm),
        model_type=_model_type(rm), runtime_class=_runtime_class_name(rm),
        input_fields=rm.activity.input, output_fields=rm.activity.output,
        property_getters=_property_getters(rm), stub_body=stub_body,
        shared_resource=_shared_resource(rm),
        fault_fields=list(rm.activity.fault or []),
    )
    sources = [RuntimeSource(name, text=text) for name, text in sorted(logic.generated.items())]
    sources.append(RuntimeSource(logic.stub_name, text=logic.stub, user_owned=True))
    return tuple(sources)


def _async_activity(rm: RenderModel) -> JavaFile:
    imports = (
        "java.io.Serializable",
        "com.tibco.bw.runtime.ActivityFault",
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.ActivityRetryableFault",
        "com.tibco.bw.runtime.AsyncActivity",
        "com.tibco.bw.runtime.AsyncActivityController",
        "com.tibco.bw.runtime.ProcessContext",
        "com.tibco.bw.runtime.annotation.Property",
        *_shared_resource_imports(rm),
        _model_type(rm),
    )
    execute = Method(
        "void", "execute",
        params=(Param("N", "input", final=True),
                Param("ProcessContext<N>", "processContext", final=True),
                Param("AsyncActivityController", "controller", final=True)),
        throws=("ActivityFault", "ActivityRetryableFault"),
        modifiers=("public",), annotations=("Override",),
        body=(Try(
            body=(
                Comment("TODO: start the asynchronous work. Call controller.setDone(state)"),
                Comment("when it is finished; postExecute() receives that state."),
                CallStmt(Call(Ref("controller"), "setDone", [Lit(None)])),
            ),
            catches=(Catch("Exception e", (_raw('''
                throw new ActivityFault(activityContext,
                        e.getMessage() == null ? e.getClass().getName() : e.getMessage(), e);
            '''),)),),
        ),),
    )
    post_execute = Method(
        "N", "postExecute",
        params=(Param("Serializable", "jobId", final=True),
                Param("ProcessContext<N>", "processContext", final=True)),
        throws=("ActivityFault",), modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: return the result stored for jobId"), Return(Lit(None))),
    )
    cancel = Method(
        "void", "cancel", params=(Param("ProcessContext<N>", "processContext", final=True),),
        modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: cancel outstanding work"),),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="AsyncActivity<N>", implements=(_constants(rm),),
        doc=(f"{rm.activity.name} asynchronous activity scaffold.\n\n"
             "Implement the asynchronous work in execute(), store the result for the job\n"
             "and return it from postExecute()."),
        members=(_activity_config(rm), *_shared_resource_field(rm), *_lifecycle_members(rm),
                 execute, post_execute, cancel),
    )
    return JavaFile(package=_pkg(rm), imports=imports, types=(activity,), auto_imports=False)


def _event_source(rm: RenderModel) -> JavaFile:
    imports = (
        "com.tibco.bw.runtime.ActivityLifecycleFault",
        "com.tibco.bw.runtime.EventSource",
        "com.tibco.bw.runtime.annotation.Property",
        *_shared_resource_imports(rm),
        _model_type(rm),
    )
    init = Method(
        "void", "init", params=(Param("EventSource.EventSourceKind", "kind", final=True),),
        throws=("ActivityLifecycleFault",), modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: read configuration and prepare the trigger"),),
    )
    start = Method(
        "void", "start", throws=("ActivityLifecycleFault",),
        modifiers=("public",), annotations=("Override",),
        body=(Assign(Ref("started"), Lit(True)),
              Comment("TODO: emit an event, for example:"),
              Comment("eventSourceContext.newEvent(output);")),
    )
    stop = Method(
        "void", "stop", modifiers=("public",), annotations=("Override",),
        body=(Assign(Ref("started"), Lit(False)),),
    )
    destroy = Method(
        "void", "destroy", modifiers=("public",), annotations=("Override",),
        body=(Comment("TODO: release resources"),),
    )
    is_started = Method(
        "boolean", "isStarted", modifiers=("public",), annotations=("Override",),
        body=(Return(Ref("started")),),
    )
    activity = Class(
        f"{_runtime_class_name(rm)}<N>", modifiers=("public",),
        extends="EventSource<N>", implements=(_constants(rm),),
        doc=(f"{rm.activity.name} event source (process starter).\n\n"
             "Implement the external trigger in start() and emit events with\n"
             "eventSourceContext.newEvent(...)."),
        members=(
            _activity_config(rm),
            *_shared_resource_field(rm),
            Field("boolean", "started", modifiers=("private", "volatile")),
            init, start, stop, destroy, is_started,
        ),
    )
    return JavaFile(package=_pkg(rm), imports=imports, types=(activity,), auto_imports=False)


def _resource_ctx(rm: RenderModel) -> dict[str, str]:
    from .generator_sections import resource_runtime_ctx
    return resource_runtime_ctx(rm)


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------

_BUILDERS = {
    "async": _async_activity,
    "starter": _event_source,
}

# Variants whose runtime class is a skeleton the author fills in.
_USER_OWNED = {"async", "starter"}


def build_runtime_sources(rm: RenderModel) -> tuple[RuntimeSource, ...] | None:
    """Emitter sources for a built-in runtime variant, or ``None`` if unknown.

    ``None`` keeps the legacy template path working for user-supplied
    ``runtimeTemplate`` directories.
    """
    rm = as_render_model(rm)
    variant = rm.activity.runtime_template or rm.activity.kind
    if variant == "sync":
        return _sync_sources(rm)
    builder = _BUILDERS.get(variant)
    if builder is None:
        return None
    return (RuntimeSource(f"{_runtime_class_name(rm)}.java", builder(rm),
                          user_owned=variant in _USER_OWNED),)
