# Install validation (on-prem/gated)

Maintainer QA for the install/upgrade/repair path. The operator-facing
procedure is in [install-repair-runbook.md](install-repair-runbook.md); this page
is the failure-injection checklist that needs a real BW6 + Studio install (not
CI).

## Failure-injection validation

Run on a real BW6 + Studio install (not CI):

1. **Happy path:** build + install + verify palette visible in Studio.
2. **Idempotent rerun:** run install again; expect `already_installed` / no duplicate IU errors.
3. **Upgrade:** install version N, then N+1; confirm only new IUs present.
4. **File/link damage:** delete link or palette dir; run `repair`; confirm restored.
5. **p2 missing:** uninstall IUs manually (or simulate) while files remain; run `repair`; confirm p2 reinstalled.
6. **Interrupted install simulation:** force p2 failure after uninstall (test hook/env) and confirm restore attempt + report + repair path.
7. **Uninstall:** run uninstall; confirm IUs/link/files removed as requested.

Capture artifacts:

- `bw/palettes/<palette>/install-report.json`
- p2 director stdout/stderr
- Studio profile IU list before/after
- screenshots/log of palette visibility (Studio)

## Packaging

`palettekit package -d palette.yaml -o <out>` turns a finished build into
one deterministic zip at `<out>/dist/package/<Name>-<version>.zip`;
`palettekit install --package <zip> --bw-home <TIBCO_HOME> [--no-studio]`
verifies and installs it. Maintainer QA (on a real BW + Studio install
where the Studio step applies):

1. **Package:** `palettekit build --no-install`, then `palettekit package`;
   list the zip and confirm the palette payload (`lib/bwextension.ini`,
   `runtime/`, `design/`, `p2repos/`, `doc/` when present), `install/`,
   `MANIFEST.json` and `SHA256SUMS` under one `<Name>-<version>/` folder.
2. **Determinism:** package twice from the same build output and confirm
   the two zips are byte-identical (sorted entries, fixed 1980-01-01 zip
   timestamps).
3. **Integrity:** unzip, run `sha256sum -c SHA256SUMS` inside the top
   folder, and confirm `MANIFEST.json` hashes/sizes match. Tamper with one
   payload byte (or `MANIFEST.json`/`SHA256SUMS`) in a copy and confirm
   `palettekit install --package` refuses it with an integrity error
   before installing anything; a zip-slip entry (`../`, absolute or
   drive-prefixed paths) is likewise refused.
4. **Install:** `palettekit install --package <zip> --no-studio` into a
   scratch BW home: palette files and the `.link` file land exactly where
   a plain `palettekit install --no-studio` puts them and the install
   report says `installed_no_studio`. Without `--no-studio`, also confirm
   the design/model feature IUs reach the Studio profile and the palette
   is visible after a Studio restart, including an upgrade from the
   previous version.
5. **No docs:** `palettekit package --no-docs` omits `doc/` and nothing
   else changes.

The Universal Installer artefacts in the zip (`install/silent-*.properties`,
`install/bom/`, `install/release_build.xml`) are generated templates: they
are structure-validated only (XML/key checks in the test suite). TIBCO's
Universal Installer and packaging tools cannot be run in this
environment, so an end-to-end Universal Installer build from them is not
verified here; that step still needs an on-prem run with the real tools.
