"""Runtime activity sources for the built-in variants.

This replaces the ``@@PLACEHOLDER@@`` Java templates under
``templates/variants``: every built-in kind (``sync``, ``async``, ``starter``, ``signalin``)
renders typed generated text sources plus one user-owned activity class (see
``logic_codegen`` / ``logic_codegen_async``).  ``RuntimeSource.java_file`` is
kept for compatibility with emitter-built sources.
"""

from __future__ import annotations

from dataclasses import dataclass

from .java_emitter import JavaFile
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
        "signalin": f"{name}EventSource",
    }.get(rm.activity.kind, f"{name}SynchronousActivity")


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


# ---------------------------------------------------------------------------
# generic SDK activities
# ---------------------------------------------------------------------------
#
# A default activity of any kind is a typed base class (generated) plus a
# user-owned subclass: ``sync`` in logic_codegen, ``async``/``starter``/``signalin`` in
# logic_codegen_async.  The base class is additive, so an existing user-owned
# class written against the raw BW runtime API keeps compiling.


def _is_button(prop) -> bool:
    return str(getattr(prop, "control", None) or "").strip().lower() == "button"


def _property_getters(rm: RenderModel) -> list[str]:
    props = [*rm.activity.general_properties, *rm.activity.advanced_properties]
    for tab in getattr(rm.activity, "custom_tabs", []) or []:
        props.extend(rm.activity.custom_properties(tab.name))
    # Buttons are not model attributes, so there is no getter to list.
    props = [p for p in props if not _is_button(p)]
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


def _async_sources(rm: RenderModel) -> tuple[RuntimeSource, ...]:
    from .logic_codegen_async import render_async_logic

    logic = render_async_logic(
        package=_pkg(rm), activity=rm.activity.name, constants=_constants(rm),
        model_type=_model_type(rm), runtime_class=_runtime_class_name(rm),
        input_fields=rm.activity.input, output_fields=rm.activity.output,
        property_getters=_property_getters(rm),
        shared_resource=_shared_resource(rm),
        fault_fields=list(rm.activity.fault or []),
    )
    sources = [RuntimeSource(name, text=text) for name, text in sorted(logic.generated.items())]
    sources.append(RuntimeSource(logic.stub_name, text=logic.stub, user_owned=True))
    return tuple(sources)


def _starter_sources(rm: RenderModel) -> tuple[RuntimeSource, ...]:
    from .logic_codegen_async import render_starter_logic

    logic = render_starter_logic(
        package=_pkg(rm), activity=rm.activity.name, constants=_constants(rm),
        model_type=_model_type(rm), runtime_class=_runtime_class_name(rm),
        output_fields=rm.activity.output,
        property_getters=_property_getters(rm),
        shared_resource=_shared_resource(rm),
    )
    sources = [RuntimeSource(name, text=text) for name, text in sorted(logic.generated.items())]
    sources.append(RuntimeSource(logic.stub_name, text=logic.stub, user_owned=True))
    return tuple(sources)


def _resource_ctx(rm: RenderModel) -> dict[str, str]:
    from .generator_sections import resource_runtime_ctx
    return resource_runtime_ctx(rm)


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------

_BUILDERS = {
    "async": _async_sources,
    "starter": _starter_sources,
    "signalin": _starter_sources,
}


def build_runtime_sources(rm: RenderModel) -> tuple[RuntimeSource, ...] | None:
    """Runtime sources for a built-in variant, or ``None`` if unknown.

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
    return builder(rm)
