# QA: Studio UI tests (Windows)

PaletteKit can drive the real TIBCO Business Studio workbench with
[SWTBot](https://eclipse.org/swtbot/) to verify that generated activity and
shared-resource editors look and behave as described by the palette. These
tests are **opt-in** and need an interactive Windows desktop.

The kit-specific tests live under `tools/qa-studio-ui-windows/`:

| Path | Purpose |
|---|---|
| `tools/qa-studio-ui-windows/run.py` | Orchestrates provisioning, the workspace, the Studio session and the JUnit summary |
| `tools/qa-studio-ui-windows/swtbot/` | OSGi test bundle (`META-INF/MANIFEST.MF` + Java sources) |
| `palettekit/studio_ui.py` | Generic copy/provision/SWTBot/JUnit helpers used by the runner |
| `tools/qa-studio-ui-windows/results/` | Default run output (ignored by git) |

## Isolation: the cached Studio copy

The real BusinessWorks installation is **never modified**. The first run copies
the install to a cache directory:

- `~/.palettekit/studio-ui/<bw-version>/studio-copy` by default, for example
  `~/.palettekit/studio-ui/6.12/studio-copy` and
  `~/.palettekit/studio-ui/6.13/studio-copy`
- `PALETTEKIT_STUDIO_UI_HOME` overrides the cache root

`<bw-version>` is the BW major.minor version detected from the installation
(`_installInfo/BW_<version>_prodInfo.xml`, falling back to a version-shaped
directory name such as `6.12`). Each copy has its own
`studio-ui-cache.json` marker that records the source home and a fingerprint of
the install, so a copy made from 6.13 is never reused for 6.12 (or the other way
round), and a copy is re-created when its source install changes. The shared
`build/` and `logs/` directories stay unkeyed. An old un-keyed
`~/.palettekit/studio-ui/studio-copy` is ignored.

Provisioning then, only inside the copy:

1. Rewrites absolute paths in the copied launcher `.ini`, `configuration/config.ini`
   and the copied p2 profile registry so they point at the copy.
2. Cleans copied configuration caches/logs and restores `bundles.info` from the
   source install.
3. Installs SWTBot 4.2.1 (`org.eclipse.swtbot.eclipse.feature.group` and
   `org.eclipse.swtbot.eclipse.junit.headless`) through the copied Studio
   launcher's p2 director.
4. Installs the kit palettes with `palettekit install --bw-home <copy>`.
5. Compiles the Java test bundle with the copied JDK and registers its jar in
   the copy's `plugins/` and `bundles.info`.

The copy is reused on later runs while the source installation fingerprint
(`studio-ui-cache.json`) still matches; use `--skip-palettes` to skip the p2
palette install when the copy already has the palettes you need.

Each run creates a **fresh temporary workspace** and copies the kit app projects
into it. The Java tests import those copies through the Eclipse workspace API
(no import wizard and no writes to the original kit directory). One Studio
session runs the whole test class; the SWTBot headless application writes
`junit.xml` and the JUnit result is the pass/fail signal.

## Running

Requirements:

- Windows with an interactive desktop session (SWT/SWTBot cannot drive Studio
  from a non-interactive service session).
- BW 6.12 or 6.13 installed (default `BW_HOME` is read from the environment;
  an explicit `--bw-home` always wins and is printed at the start of the run).
  The validation kit targets BW 6.12 HF05; the suite has been run against both
  6.12 and 6.13 Studio installations.
- The validation kit directory, given with `--kit-dir` or
  `PALETTEKIT_KIT_DIR` (required), including built palettes under
  `_src/ui-showcase/build` and `_src/inheritance/build`.
- No `TIBCOBusinessStudio`, `bwappnode`, `bwadmin` or `bwdesign` process running
  when the runner starts.

Run the full suite:

```powershell
python tools/qa-studio-ui-windows/run.py --bw-home C:/tibco/bw6/6.12
```

Useful options:

| Option | Meaning |
|---|---|
| `--kit-dir <dir>` | Validation kit directory (`PALETTEKIT_KIT_DIR`) |
| `--output <dir>` | Output directory (default `tools/qa-studio-ui-windows/results`) |
| `--run-dir <dir>` | Base directory for the fresh workspace/copies (default new temp dir) |
| `--timeout <seconds>` | Studio session timeout (default 1200) |
| `--skip-palettes` | Reuse palettes already installed in the cached copy |
| `--provision-only` | Copy, install SWTBot/palettes and build the test bundle; do not launch Studio |
| `--test-class <fqcn>` | Alternate JUnit class in the test bundle |

Output files written by a run:

- `junit.xml` - tests, failures, errors and per-test timings
- `run-info.json` - `bw_home`, `bw_version`, `studio_title`, `swtbot_version` and `date`
- `studio.out.log`, `studio.err.log` - Studio/SWTBot logs
- `screenshots/` - screenshots captured when a test fails

### Opt-in unittest hook

`tests/test_studio_ui.py` exercises the Python helpers without launching
Studio. It also contains an opt-in test that runs `tools/qa-studio-ui-windows/run.py` as a
single unittest case:

```powershell
$env:PALETTEKIT_STUDIO_UI = "1"
$env:BW_HOME = "C:/tibco/bw6/6.12"
python -m unittest tests.test_studio_ui
```

With `PALETTEKIT_STUDIO_UI` unset (the default, and what the normal repository
gates use), that test is skipped with a reason and no Studio process starts.

## What the tests assert

The suite is driven by kit apps from the validation kit:

- **`01-ui-showcase`**: opens `UIShowcaseDemo/Processes/uishowcasedemo/MainProcess.bwp`,
  selects `RunShowcase` via the GEF edit-part model and checks the generated
  General properties (labels and controls for Showcase Client, Config File,
  Working Directory, Run At, Headers, Target Activity and Test Connection). It
  also opens the `ShowcaseClient` shared-resource editor, edits text, spinner
  and checkbox values, saves, closes and reopens to assert the values persist,
  then presses the generated Test Connection button and asserts the result
  label text (for example `OK: Endpoint configuration is valid: localhost:8443
  (no network call was made).`).
- **`04-inheritance`**: opens `InheritToolsDemo/Processes/inherittoolsdemo/MainProcess.bwp`,
  selects `FetchOrder` and `SubmitOrder`, and asserts that General contains API
  Connection, Endpoint and Retries while Advanced contains **only** the Timeout
  spinner with the merged defaults (`60` and `30`). The API Connection picker
  is checked to list the module properties defined by the process.

Selectors are label- and model-based, not pixel-based: the Java helpers locate
controls by visible label text, tab names, button text/tooltips and the GEF
edit-part model for the selected activity. No coordinates are hard-coded.

## Known behaviours

- **p2 shutdown message**: Studio can log an error such as
  `org.eclipse.equinox.p2.core ... bundle org.eclipse.equinox.p2.repository is
  not started` while shutting down after the JUnit run. It is non-fatal and
  ignored; `junit.xml` and the process exit code are the pass/fail signal.
- **Process cleanup**: the runner refuses to start when Studio/BW is already
  running. On timeout it stops only the process tree it started (by PID, never
  by image name); after a normal run it also checks that no Studio/BW process
  was left behind.
- **Interactive desktop**: tests need a logged-in, visible Windows desktop.
  Running under a service session or a headless CI agent fails at SWT startup
  or shell discovery rather than in the generated editor assertions.
- **Welcome page**: on a fresh workspace the Design perspective starts
  minimized behind the Welcome page, so every view and editor widget is
  unrendered. The test harness closes the intro before touching the workbench;
  without that step SWTBot only sees the Welcome tab.
- **Failure screenshots**: `screenshots/` is captured with AWT `Robot`, which
  needs an unlocked desktop. On a locked session the PNG shows the lock screen
  (the JUnit failure and logs are still accurate).

## macOS sweep harness

A separate macOS harness that sweeps every example palette lives in
`tools/qa-studio-ui-macos/` (see its README).

## Windows sweep harness

`tools/qa-studio-ui-windows/sweep.py` sweeps every example in the Studio UI
validation queue through real Studio on Windows, one Studio session at a time,
and writes JUnit XML, Studio logs and a results summary. See `SWEEP.md` for the
case list, options and the latest sweep results.

