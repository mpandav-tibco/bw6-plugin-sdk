# Studio help integration — findings and design

How PaletteKit generates Studio-visible help for a palette: an Eclipse help
bundle (table of contents + context help) plus the BusinessWorks
context-sensitive help registration that makes the BW Help view show the
topic for the selected activity. This note records what the installed
reference implementations do (read read-only; nothing copied) and the design
PaletteKit implements. Rendering in a running Studio is **not** verified by
the test suite; it needs a manual check in Business Studio.

## What the PDK generates

The PDK wizard/framework jars contain a separate “help doc” artifact
(`HelpDocPluginFactory` / `HelpDocPluginOperation` /
`HelpDocProjectCreationOperation`): an Eclipse project with no natures and
no Java, just documentation files. Its JET templates under
`templates/documentation/` render a self-contained HTML doc set (a suitehelp
style viewer: `index.html`, a TOC crawler page, one page per activity
generated from `multipledoccontent/…htmljet`, shared CSS/JS).

Per activity, the wizard model carries a doc UUID
(`ACTIVITY_UUID` / `pallet_activity_NAME`) and an
`activity_doc_info` / `activity_doc_url` pair; the generated viewer maps a
context key to the activity page (`suitehelp.contexts` in the generated JS,
populated from `activity_doc_info`). The design bundle's `plugin.xml`
registers a `com.tibco.bw.design.BWContextHelp` extension whose `plugin`
element has `id="bw.<palette>.product"` — the same value as the palette
drawer's `productID` — and a `defaultURL` of the form
`file://<palette output location>/doc/index.html`. There is no
`org.eclipse.help.toc` extension in PDK output.

## How BW itself resolves an activity's help topic

BW's own palette design bundles contain no help TOC either (no
`org.eclipse.help.toc` extension in the 6.13 design plugins). What they —
and the process editor — use is Eclipse context help
(`org.eclipse.help.contexts` with a `contexts*.xml` file) for editor and
property-page topics, keyed by hard-coded context ids in BW code.

For activities in the process diagram, the BW Help view (the Zion help
view, a browser view) is driven by the process editor's context-help
command (`BWContextHelpHandler`, “Show Help”):

1. It asks BW's design utility for the activity's **product id**: the
   `productID` attribute of the palette drawer the activity belongs to
   (PaletteKit already emits `productID="bw.<palette>.product"`), falling
   back to `com.tibco.bw.design.contextHelp` when the drawer has none
   (BW's own palettes rely on the fallback plus the hosted BW docs).
2. It asks for the **context id**: the palette ids (`paletteID` of the
   activity type's `<palette>` element) joined with `.`, then `_`, then
   the activity type id — for a PaletteKit palette:
   `bw.<palette>_bw.<palette>.<activity>`.
3. It looks the product id up in the
   `com.tibco.bw.design.BWContextHelp` extension registry
   (`<plugin id="…" name="…" defaultURL="…"/>`, defined in
   `com.tibco.bw.design`; only BW branding registers one today, pointing
   at the hosted BW documentation) and opens
   `defaultURL + "#cshid=" + contextId` with dots replaced by underscores
   in the BW Help view; a local `file:` URL whose file exists is shown
   offline, otherwise the view reports that the URL is not accessible.

So a third-party palette gets per-activity BW Help view topics by
registering its own `BWContextHelp` plugin with the palette's product id
and a base URL; BW appends `#cshid=<palette>_<activity>` (underscores).
The doc set at that base URL must interpret the fragment — the PDK's
generated viewer does this with its contexts map.

## Design implemented here

`palettekit generate` and `build` now produce one palette-level help
bundle, `<package>.palette.<name>.help`, alongside the design/model/
runtime bundles (it is generated at palette level, not per activity):

- **Eclipse help**: `plugin.xml` contributes `org.eclipse.help.toc`
  (`toc.xml`, primary) and `org.eclipse.help.contexts` (`contexts.xml`).
  The TOC lists the palette overview and the fixed guide pages, one topic
  per activity and one per shared resource. The contexts file defines one
  context per activity (`activity.<activity>`) and per shared resource
  (`resource.<resource>`), plus an overview context, each pointing at its
  docgen page. Context ids are thus
  `<help bundle id>.activity.<activity>` etc. when fully qualified.
- **BW Help view**: the same `plugin.xml` registers
  `com.tibco.bw.design.BWContextHelp` with
  `id="bw.<palette>.product"` (matching the palette drawer's
  `productID`). Its `defaultURL` is the installed palette folder's
  standalone guide, `file://<BW_HOME>/bw/palettes/<name>/<version>/doc/index.html`;
  BW_HOME is only known at build time, so generation writes a token and
  `build` substitutes the real path before packaging (a leftover token
  fails workspace verification). The palette distribution's `doc/index.html`
  (written by `build`, not by `palettekit docs`) gets a small script that
  maps `#cshid=bw_<palette>_bw_<palette>_<activity>` to the activity page
  and redirects there; the help bundle's copy of `index.html` gets the
  same script. The standalone `palettekit docs` output is unchanged.
- **Pages**: the HTML pages are exactly the `palettekit docs` rendering
  (`palettekit/docgen.py`: overview, installation, getting started, one
  page per activity and shared resource, error codes, log levels,
  troubleshooting, plus `style.css`), with relative links only.
- **Feature membership**: the help bundle is a `<plugin>` of the
  (first) design feature, so `palettekit install`'s normal p2 install of
  the design features installs it into Studio with the palette; `build`
  jars it into `design/plugins/` like the other design bundles. No new
  descriptor key is needed: the wiring derives from the existing palette
  identity, activity names and `documentation:` text.

Unverified: actual rendering in Business Studio (Eclipse Help TOC display,
F1 context help, and the BW Help view redirect) — the orchestrator checks
that manually. Note Eclipse context help only takes effect where BW or
Eclipse code asks for these context ids; the diagram's “Show Help” path is
the `BWContextHelp` registration above.
