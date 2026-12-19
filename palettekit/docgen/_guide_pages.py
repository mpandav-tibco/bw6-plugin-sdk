"""Fixed guide pages: installation, getting started, errors, logging, troubleshooting."""

from __future__ import annotations

from typing import Any

from ._common import (
    _activities,
    _attr,
    _display_name,
    _esc,
    _palette,
    _resources,
    _text,
    activity_page_name,
    resource_page_name,
)
from ._markdown import _link, _row, _table


def _installation_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    name = str(_attr(palette, "name", ""))
    lower = name.lower()
    version = str(_attr(palette, "version", "") or "")
    package = str(_attr(palette, "package", "") or "")
    display = _display_name(descriptor)
    bw_home = _esc("<BW_HOME>")
    palette_dst = f"{bw_home}/bw/palettes/{_esc(lower)}/{_esc(version)}/"
    link_path = f"{bw_home}/bw/&lt;bw-version&gt;/ext/palettes/{_esc(package)}.{_esc(lower)}.link"
    parts = [
        "<h1>Installation</h1>",
        "<h2>Before you install</h2>",
        "<p>You need BusinessWorks 6 (BW6) with Business Studio installed, and "
        "PaletteKit available on the <code>PATH</code>.</p>",
        "<h2>Install with PaletteKit</h2>",
        "<ol>",
        "<li>Build the palette. This also writes this guide into "
        "<code>dist/palette/" + _esc(version) + "/doc/</code> (skip it with "
        "<code>--no-docs</code>) and, unless <code>--no-install</code> is given, "
        "installs it:</li>",
        "</ol>",
        f"<pre><code>palettekit build -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<ol>",
        "<li>If you built with <code>--no-install</code>, install explicitly:</li>",
        "</ol>",
        f"<pre><code>palettekit install -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p>Installing copies the palette to "
        f"<code>{palette_dst}</code>, writes the palette link file "
        f"<code>{link_path}</code> (with <code>type=bw6</code> and "
        "<code>layout=bw6ext</code>), installs the design features "
        "into Studio with the p2 director, refreshes Studio's runtime target "
        "and writes <code>install-report.json</code> next to the palette. "
        "Installing a new version first removes the previous version's "
        "features from Studio.</p>",
        f"<p>Restart Business Studio after installing. The palette appears as "
        f"the <strong>{_esc(display)}</strong> drawer in the palette view.</p>",
        "<h2>Install manually from the distribution</h2>",
        "<ol>",
        f"<li>Copy the palette folder (the <code>{_esc(version)}/</code> folder "
        f"inside <code>palette/</code> in the distribution zip) to "
        f"<code>{palette_dst}</code>.</li>",
        f"<li>Create the link file <code>{link_path}</code> containing:</li>",
        "</ol>",
        f"<pre><code>name={_esc(display)}\ntype=bw6\nlayout=bw6ext\nlocation=file:{palette_dst}</code></pre>",
        "<ol>",
        "<li>Install the design features published in the palette's "
        "<code>p2repos/</code> folder into Business Studio with the p2 "
        "director (the feature-group ids are listed in "
        "<code>p2repos/content.xml</code>), or simply run "
        "<code>palettekit install</code> as above.</li>",
        "<li>Restart Business Studio.</li>",
        "</ol>",
        "<h2>Verify the installation</h2>",
        f"<pre><code>palettekit doctor --bw-home {bw_home}\n"
        f"palettekit repair -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p><code>doctor</code> checks the BW installation; <code>repair</code> "
        "restores missing palette files, the link file or Studio features. "
        "See the troubleshooting page.</p>",
        "<h2>Uninstall</h2>",
        f"<pre><code>palettekit uninstall -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p>Uninstalling removes the Studio features and the link file. Add "
        "<code>--purge</code> to also delete the palette files under "
        f"<code>{bw_home}/bw/palettes/{_esc(lower)}/</code>. To uninstall "
        "manually, remove the features with the p2 director, delete the link "
        f"file <code>{link_path}</code>, delete the palette folder if you "
        "installing nothing else from it, and restart Business Studio.</p>",
        "<h2>Upgrade</h2>",
        "<p>Build the new version and install it. The installer removes the "
        "previous version's Studio features first, so only the new version "
        "remains installed; the link file is repointed at the new folder.</p>",
    ]
    return "\n".join(parts)


def _getting_started_body(descriptor: Any) -> str:
    display = _display_name(descriptor)
    parts = [
        "<h1>Getting started</h1>",
        "<p>A typical flow: create a BW application, add an activity from this "
        "palette to a process, configure it, bind a shared resource if the "
        "activity needs one, then run or debug the process.</p>",
        "<h2>1. Create the BW application</h2>",
        "<ol>",
        "<li>In Business Studio, create a new BW application (a module plus "
        "its <code>.application</code> project).</li>",
        "<li>Create a process in the module.</li>",
        f"<li>Open the <strong>{_esc(display)}</strong> palette drawer. If it is "
        "missing, see the installation and troubleshooting pages.</li>",
        "</ol>",
        "<h2>2. Add and configure an activity</h2>",
        "<ol>",
        "<li>Drag the activity onto the process canvas (a starter activity "
        "starts the process; the others run inside it).</li>",
        "<li>Open the activity and set its General and Advanced properties. "
        "See the activity page for every property, its default and any "
        "conditional rules.</li>",
        "<li>Map the activity input from the preceding flow (starter "
        "activities have no input), then run or debug the process.</li>",
        "</ol>",
    ]
    resources = _resources(descriptor)
    if resources:
        parts.append("<h2>3. Create a shared resource</h2>")
        parts.append("<p>If an activity binds a shared resource, create that "
                     "resource in the BW application before running:</p><ol>")
        for resource in resources:
            rname = str(_attr(resource, "name", ""))
            rdisplay = str(_attr(resource, "display_name", "") or rname)
            parts.append(f"<li>Create a <strong>{_esc(rdisplay)}</strong> shared "
                         f"resource and set its fields (see "
                         f"{_link(resource_page_name(resource), 'the resource guide')}), "
                         "then select it in the activity's resource property.</li>")
        parts.append("</ol>")
    parts.append("<h2>Activities in this palette</h2>")
    rows = []
    for activity in _activities(descriptor):
        rows.append(_row([
            f"<code>{_esc(_attr(activity, 'name', ''))}</code>",
            _text(_attr(activity, "kind", "sync")),
            _text(_attr(activity, "description", "")),
            _link(activity_page_name(activity), "Open guide"),
        ]))
    parts.append(_table(["Activity", "Kind", "Description", "Guide"], rows,
                        caption="Activities"))
    parts.append("<p>To export the application for deployment, use Studio's "
                 "export (EAR) on the <code>.application</code> project.</p>")
    return "\n".join(parts)


def _error_codes_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    upper = str(_attr(palette, "name", "")).upper()
    rows = [_row([
        f"<code>BW-{_esc(upper)}-100001</code>",
        "<code>PARAMETER_NOT_SPECIFIED</code>",
        "<p>The {0} is empty.</p>",
        "<p>Design-time validation: a general property has no value and is not "
        "bound to a module property. Set the property on the activity "
        "(General tab) or bind it to a module property.</p>",
    ])]
    parts = [
        "<h1>Error codes</h1>",
        "<p>Codes the generated palette itself can raise. Custom activity "
        "logic (in <code>logic/</code>) may throw its own faults, which are "
        "not listed here.</p>",
        _table(["Code", "Constant", "Message", "Meaning"], rows,
               caption="Generated message codes"),
        "<h2>Message bundle keys</h2>",
        "<p>The generated model bundle ships a <code>messages.properties</code> "
        "with these keys:</p>",
    ]
    message_rows = [
        _row(["<code>PALETTE_PARAMETER_VALUE_INVALID</code>", "<p>The {0} is empty.</p>"]),
        _row(["<code>JAVATOJSON_JAVACLASSRESOURCE</code>", _text("Label")]),
        _row(["<code>JAVATOJSON_JAVACLASSRESOURCE_TOOLTIP</code>", _text("Tooltip")]),
    ]
    parts.append(_table(["Key", "Text"], message_rows, caption="messages.properties keys"))
    fault_links = ", ".join(_link(activity_page_name(a), str(_attr(a, "name", "")))
                            for a in _activities(descriptor))
    parts.append("<h2>Runtime activity faults</h2>")
    parts.append("<p>When activity logic throws, the fault delivered to the "
                 "process carries the exception message and the activity's "
                 "fault fields (see the activity pages: " + fault_links + "). "
                 "There is no additional palette-wide runtime code list.</p>")
    return "\n".join(parts)


def _log_levels_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    upper = str(_attr(palette, "name", "")).upper()
    logger_name = f"{upper}PluginLogger"
    levels = [
        ("Trace", "trace", "Finest-grained diagnostic detail."),
        ("Debug", "debug", "Development diagnostics, including payloads when the activity enables them."),
        ("Info", "info", "Normal operational messages."),
        ("Warn", "warn", "Recoverable problems that still let the activity finish."),
        ("Error", "error", "Failures that stop the activity or process step."),
    ]
    rows = [_row([_text(level), f"<code>{_esc(method)}(...)</code>", _text(meaning)])
            for level, method, meaning in levels]
    parts = [
        "<h1>Log levels</h1>",
        f"<p>The generated runtime logs through <code>{_esc(logger_name)}</code>, "
        "a thin wrapper around the BW activity logger. Each method first "
        "checks whether its level is enabled (for example "
        "<code>isDebugEnabled()</code>), so callers do not pay for messages "
        "that are filtered out. The palette does not set its own level: the "
        "BW runtime logging configuration for the application decides.</p>",
        _table(["Level", "Generated method", "Used for"], rows,
               caption="Levels offered by the generated logger"),
        "<h2>Raise the level</h2>",
        "<ol>",
        "<li>Open the BW application's logging configuration in Business "
        "Studio (or the engine configuration when running headlessly).</li>",
        "<li>Raise the level for this palette's activity logger to "
        "<strong>Debug</strong> or <strong>Trace</strong> while reproducing "
        "the problem.</li>",
        "<li>Redeploy or restart the application so the new level takes "
        "effect, then run the process again.</li>",
        "<li>Lower the level again when you are done; trace and debug can be "
        "voluminous.</li>",
        "</ol>",
        "<p>Activity logic in <code>logic/</code> can log through the same "
        "activity logger it receives from BW (for example it can check "
        "whether debug is enabled before building a payload message).</p>",
    ]
    return "\n".join(parts)


def _troubleshooting_body(descriptor: Any) -> str:
    palette = _palette(descriptor)
    lower = str(_attr(palette, "name", "")).lower()
    display = _display_name(descriptor)
    bw_home = _esc("<BW_HOME>")
    rows = [
        _row([
            f"<p>The <strong>{_esc(display)}</strong> palette does not appear in Studio</p>",
            f"<p>Restart Business Studio after installing. Then run "
            f"<code>palettekit doctor --bw-home {bw_home}</code> and "
            f"<code>palettekit repair -d palette.yaml --bw-home {bw_home}</code>. "
            f"Check that <code>{bw_home}/bw/palettes/{_esc(lower)}/</code> exists "
            f"and the link file under <code>{bw_home}/bw/&lt;bw-version&gt;/ext/palettes/</code> "
            f"points at it.</p>",
        ]),
        _row([
            "<p>Validation says a parameter is empty "
            f"(<code>BW-{_esc(str(_attr(palette, 'name', '')).upper())}-100001</code>)</p>",
            "<p>Set the named property on the activity's General tab, or bind "
            "it to a module property. See the error codes page.</p>",
        ]),
        _row([
            "<p>A shared resource cannot be resolved at runtime</p>",
            "<p>Create and configure the shared resource in the BW "
            f"application first, then select it on the activity. See "
            f"{_link('getting-started.html', 'Getting started')} and the "
            "per-resource pages.</p>",
        ]),
        _row([
            "<p>Installation failed or Studio shows a stale palette version</p>",
            f"<p>Read <code>{bw_home}/bw/palettes/{_esc(lower)}/install-report.json</code>, "
            f"then run <code>palettekit repair -d palette.yaml --bw-home {bw_home} --json</code>. "
            "If repair cannot finish, rebuild and reinstall "
            "(<code>palettekit build</code> then <code>palettekit install</code>) "
            "and restart Studio.</p>",
        ]),
        _row([
            "<p>Generated docs look out of date</p>",
            "<p>Regenerate them with <code>palettekit docs -d palette.yaml</code> "
            "or rebuild the palette without <code>--no-docs</code>.</p>",
        ]),
    ]
    return "\n".join([
        "<h1>Troubleshooting</h1>",
        "<p>Start with the two PaletteKit checks:</p>",
        f"<pre><code>palettekit doctor --bw-home {bw_home}\n"
        f"palettekit repair -d palette.yaml --bw-home {bw_home}</code></pre>",
        "<p><code>doctor</code> checks the BW installation (JRE, javac, p2 "
        "director). <code>repair</code> checks this palette's files, link "
        "file and Studio features, restores what it can from the build "
        "output and reports <code>manual_repair_required</code> when it "
        "cannot. Use <code>--json</code> on either command for automation.</p>",
        _table(["Problem", "What to try"], rows, caption="Common problems"),
    ])
