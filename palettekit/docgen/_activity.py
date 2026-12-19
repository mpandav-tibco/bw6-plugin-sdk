"""Activity page builder."""

from __future__ import annotations

from typing import Any

from ._common import _attr, _esc, _extends_note
from ._fields import _schema_section
from ._markdown import _paragraphs
from ._properties import _custom_tabs, _property_tabs_sections, _resource_target_html

KIND_TEXT = {
    "sync": (
        "Synchronous: the activity runs in the process flow and the process "
        "waits for it to finish. It receives the mapped input, produces the "
        "output (or a fault) and then the flow continues."
    ),
    "async": (
        "Asynchronous: the activity submits its work as a separate job and "
        "signals completion when the work is done, so long-running work does "
        "not block the thread that started it. The process continues with "
        "the output (or a fault) once the job signals done."
    ),
    "starter": (
        "Starter: this is an event source. It starts a new process instance "
        "for each event it emits, so it has no input from a preceding "
        "activity; its output is the event payload that starts the process."
    ),
    "signalin": (
        "Signal-in: the activity runs inside a process instance and waits "
        "for a signal to arrive before the flow continues past it."
    ),
}


def _kind_text(kind: str) -> str:
    if kind in KIND_TEXT:
        return KIND_TEXT[kind]
    return (f"This activity uses the '{kind}' kind. Its behaviour follows "
            f"that kind's runtime contract in the descriptor.")


def _prop_ref_paragraph(prop: Any, resource_pages: dict[str, str]) -> str:
    target_name = _attr(prop, "resource", None) or _attr(prop, "resource_type", None)
    target = _resource_target_html(target_name, resource_pages)
    return (f"<p>Property <code>{_esc(_attr(prop, 'name', ''))}</code> "
            f"references {target}.</p>")


def _binding_html(activity: Any, resource_pages: dict[str, str]) -> str:
    parts = ["<h2>Shared-resource binding</h2>"]
    resource = _attr(activity, "resource", None)
    if resource:
        target = _resource_target_html(resource, resource_pages)
        parts.append(f"<p>This activity binds the shared resource {target}. "
                     "Create and configure that resource in the BW application "
                     "before running a process that uses this activity.</p>")
    prop_refs = [p for p in (_attr(activity, "properties", []) or [])
                 if _attr(p, "resource", None) or _attr(p, "resource_type", None)]
    parts += [_prop_ref_paragraph(p, resource_pages) for p in prop_refs]
    if not resource and not prop_refs:
        parts.append("<p>This activity does not bind a shared resource in the descriptor.</p>")
    return "\n".join(parts)


def _description_section(activity: Any) -> list[str]:
    description = str(_attr(activity, "description", "") or "")
    documentation = str(_attr(activity, "documentation", "") or "")
    parts = ["<h2>Description</h2>",
             _paragraphs(description) if description.strip()
             else "<p>No description is provided.</p>"]
    if documentation.strip():
        parts += ["<h2>Longer description</h2>", _paragraphs(documentation)]
    return parts


def _kind_section(activity: Any) -> list[str]:
    kind = str(_attr(activity, "kind", "sync") or "sync")
    return ["<h2>Kind</h2>",
            f"<p><strong>{_esc(kind)}</strong> — {_esc(_kind_text(kind))}</p>"]


def _schema_mode_note(activity: Any) -> str:
    schema_mode = str(_attr(activity, "schema", "") or "")
    if schema_mode == "dynamic":
        return ("<p>Schema mode <strong>dynamic</strong>: the input and output "
                "elements are selected at design time in the Input/Output "
                "Editor; the runtime activity honours the selected element.</p>")
    if schema_mode == "inline":
        return ("<p>Schema mode <strong>inline</strong>: the input, output and "
                "fault fields below are the activity schema.</p>")
    return ""


def _input_empty_text(activity: Any) -> str:
    if str(_attr(activity, "kind", "") or "") == "starter":
        return ("Starter activities have no input: the activity emits its "
                "output as the event payload.")
    return "No input fields are declared for this activity."


def _custom_tabs_note(activity: Any) -> str:
    custom_tabs = _custom_tabs(activity)
    if not custom_tabs:
        return ""
    labels = ", ".join(str(_attr(t, "label", "") or _attr(t, "name", "")) for t in custom_tabs)
    return (f"<p>Custom tabs ({_esc(labels)}) are hand-written sections "
            "under <code>logic/design/</code>; their properties are model "
            "attributes bound by those section classes.</p>")


def _activity_body(descriptor: Any, activity: Any, resource_pages: dict[str, str]) -> str:
    name = str(_attr(activity, "name", "Activity"))
    props = list(_attr(activity, "properties", []) or [])
    parts = [f"<h1>{_esc(name)}</h1>"]
    parts += _description_section(activity)
    parts += _kind_section(activity)
    note = _schema_mode_note(activity)
    if note:
        parts.append(note)
    parts.append("<p>Properties are shown on the General and Advanced tabs of the "
                 "activity editor. A property whose label carries a requiredWhen "
                 "rule shows an asterisk in Studio while the rule matches.</p>")
    parts.append(_custom_tabs_note(activity))
    parts.append(_extends_note(activity, "activity"))
    parts += _property_tabs_sections(activity, props, resource_pages)
    parts.append(_schema_section("Input", list(_attr(activity, "input", []) or []),
                                 _input_empty_text(activity)))
    parts.append(_schema_section("Output", list(_attr(activity, "output", []) or []),
                                 "No output fields are declared for this activity."))
    parts.append(_schema_section("Fault", list(_attr(activity, "fault", []) or []),
                                 "No fault fields are declared for this activity."))
    parts.append(_binding_html(activity, resource_pages))
    return "\n".join(p for p in parts if p)
