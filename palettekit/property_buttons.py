"""``button`` property controls and their user-owned click handlers.

A button property is not a model attribute: the generated section renders a
plain SWT button (its label is the button text, its tooltip the hover text)
and clicking it calls a handler class the palette author owns. PaletteKit
creates the handler stub once under ``logic/design/`` (never overwritten),
copies it into the design bundle, and the generated section invokes it
inside a recording command on the section's editing domain so model edits
made by the handler are transactional.

The handler naming/stub shape is table-driven (:data:`_SPECS`) so a later
design-time action with a different trigger (for example a test-connection
button on a shared resource) can reuse the same once-created, never-
overwritten stub mechanics by adding a spec row.
"""

from __future__ import annotations

from dataclasses import dataclass

from .custom_tabs import design_package
from .descriptor import Property
from .java_emitter import java_string
from .render_model import RenderModel, as_render_model


@dataclass(frozen=True)
class _ButtonHandlerSpec:
    """One button-like control whose click goes to a user handler class."""

    control: str = "button"
    suffix: str = "ButtonHandler"


_SPECS = (_ButtonHandlerSpec(),)
_SPEC_BY_CONTROL = {spec.control: spec for spec in _SPECS}


def _cap(name: str) -> str:
    return name[:1].upper() + name[1:]


def _control_of(prop) -> str:
    return str(getattr(prop, "control", None) or "").strip().lower()


def button_properties(activity) -> list[Property]:
    """Properties rendered as buttons (controls listed in :data:`_SPECS`)."""
    return [p for p in activity.properties if _control_of(p) in _SPEC_BY_CONTROL]


def handler_class_name(activity_name: str, prop_name: str,
                       control: str = "button") -> str:
    """``<Activity><PropertyCap>ButtonHandler`` for a button property."""
    spec = _SPEC_BY_CONTROL.get(str(control or "button").strip().lower())
    suffix = spec.suffix if spec else _ButtonHandlerSpec().suffix
    return f"{activity_name}{_cap(prop_name)}{suffix}"


def _model_type(rm: RenderModel) -> str:
    palette = rm.palette.name.lower()
    return f"{rm.palette.package}.palette.{palette}.model.{palette}.{rm.activity.name}"


def _example_setter_line(rm: RenderModel, prop) -> str | None:
    """Commented example setting another scalar model property, if one exists."""
    for other in rm.activity.properties:
        if other.name == prop.name or _control_of(other) in (
                *_SPEC_BY_CONTROL, "table"):
            continue
        value = java_string(other.default or "example")
        return f"        //     model.set{_cap(other.name)}({value});"
    return None


def _comment_text(value: str) -> str:
    """One-line text safe to embed inside a Java block comment."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return text.replace("*/", "* /")


def _javadoc_lines(rm: RenderModel, prop) -> list[str]:
    activity = rm.activity.name
    label = _comment_text(prop.label)
    return [
        "/**",
        f" * Click handler for the '{label}' button of the {activity} activity.",
        " *",
        " * <p>PaletteKit creates this file once under {@code logic/design/} and",
        " * never overwrites it; edit it freely. The generated section creates a",
        " * new instance on every click and calls {@link #onClick} on the UI",
        " * thread with the button's shell and the activity model object",
        " * ({@code getInput()}). Keep the class name, package and signature.</p>",
        " *",
        " * <p>Model edits made here run inside a recording command on the",
        " * section's transactional editing domain (when one is available), so",
        " * plain setters are transactional and undoable and the editor marks",
        " * the process dirty. Do not retain the shell or model beyond the",
        " * call, and do not call this handler from a background thread.</p>",
        " */",
    ]


def _method_lines(rm: RenderModel, prop) -> list[str]:
    lines = [
        "    /**",
        "     * Runs when the button is clicked.",
        "     *",
        "     * @param shell shell of the clicked button (parent for dialogs)",
        f"     * @param model the {rm.activity.name} activity model object",
        "     *              ({@code getInput()} cast by the section); read or modify",
        "     *              its other properties here - edits are transactional",
        "     */",
        "    public void onClick(org.eclipse.swt.widgets.Shell shell, "
        f"{rm.activity.name} model) {{",
        "        // TODO: react to the button click here, e.g. open a dialog on",
        "        // `shell` or read/write other properties on `model`.",
    ]
    example = _example_setter_line(rm, prop)
    if example is not None:
        lines.append("        // Example - set another property:")
        lines.append(example)
    lines += ["    }", ""]
    return lines


def render_button_handler_stub(rm: RenderModel, prop) -> str:
    """Compiling user-owned handler stub for one ``button`` property."""
    rm = as_render_model(rm)
    cls = handler_class_name(rm.activity.name, prop.name, _control_of(prop))
    lines = [
        f"package {design_package(rm)};",
        "",
        f"import {_model_type(rm)};",
        "",
        *_javadoc_lines(rm, prop),
        f"public class {cls} {{",
        "",
        *_method_lines(rm, prop),
        "}",
        "",
    ]
    return "\n".join(lines)
