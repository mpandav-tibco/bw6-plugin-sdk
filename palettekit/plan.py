"""Human-readable generation plan for an SDK descriptor."""

from __future__ import annotations

from .descriptor import Activity, Descriptor

KIND_LABEL = {
    "starter": "Starter / event source",
    "signalin": "Signal-In / event source",
    "sync": "Synchronous activity",
    "async": "Asynchronous activity",
}


def _custom_tabs(a: Activity) -> list:
    return list(getattr(a, "custom_tabs", None) or [])


def _custom_tab_artifacts(a: Activity) -> list[str]:
    return [f'custom tab "{tab.label}" section (hand-written)' for tab in _custom_tabs(a)]


def _button_artifacts(a: Activity) -> list[str]:
    from .property_buttons import button_properties

    return [f'button "{p.label}" handler (hand-written)' for p in button_properties(a)]


def _test_connection_extra(r) -> str:
    """Plan suffix for a shared resource's test-connection hook, if any."""
    test_connection = getattr(r, "test_connection", None)
    if test_connection is None:
        return ""
    return (f', test connection "{test_connection.label}" '
            f"({r.name}ConnectionTester, hand-written)")


def _activity_line(a: Activity) -> str:
    bits = [
        f"{a.name:<18}",
        f"{a.kind:<8}",
        f"schema={a.schema:<8}",
    ]
    if a.resource:
        bits.append(f"resource={a.resource:<16}")
    bits.append(f"in={len(a.input):<2} out={len(a.output):<2} fault={len(a.fault)}")
    if getattr(a, "extends", None):
        bits.append(f"extends={a.extends}")
    if a.advanced_properties:
        bits.append(f"advanced={len(a.advanced_properties)}")
    custom_tabs = _custom_tabs(a)
    if custom_tabs:
        bits.append("customTabs=" + ",".join(tab.name for tab in custom_tabs))
    return "  " + " ".join(bits)


def format_plan(d: Descriptor) -> str:
    p = d.palette
    lines = [
        f"{p.display_name} {p.version}",
        f"  package   {p.package}",
        f"  namespace {p.namespace}",
        f"  provider  {p.provider}",
        "",
        f"Activities ({len(d.activities)}):",
    ]
    for a in d.activities:
        lines.append(_activity_line(a))
    lines.append("")
    lines.append(f"Shared resources ({len(d.shared_resources)}):")
    for r in d.shared_resources:
        suffix = f" extends {r.extends}" if getattr(r, "extends", None) else ""
        lines.append(f"  {r.name:<18} {r.display_name} ({len(r.fields)} fields){suffix}")
    if not d.shared_resources:
        lines.append("  -")
    lines.append("")
    lines.append("Generated bundles:")
    if len(d.activities) == 1:
        lines.append("  design / model / runtime plugins + features (6 Eclipse projects)")
    else:
        total = 2 * len(d.activities) + 4
        lines.append(
            "  design plugin + feature per activity, one model and one runtime "
            f"plugin + feature ({total} Eclipse projects)")
    lines.append("")
    lines.append("Per activity:")
    for a in d.activities:
        artifacts = ["signature", "palette entry", "SCR component"]
        if a.is_event_source:
            artifacts.append("EventSource")
        else:
            artifacts.append("SyncActivity" if a.kind == "sync" else "AsyncActivity")
        if a.schema == "dynamic":
            artifacts.extend(["input editor", "output editor", "QName model features"])
        artifacts.extend(_custom_tab_artifacts(a))
        artifacts.extend(_button_artifacts(a))
        lines.append(f"  {a.name}: " + ", ".join(artifacts))
    if d.shared_resources:
        lines.append("")
        lines.append("Shared resources:")
        for r in d.shared_resources:
            lines.append(f"  - {r.name}: {r.display_name} ({len(r.fields)} fields) "
                         f"[model/design/runtime + features{_test_connection_extra(r)}]")
    return "\n".join(lines)
