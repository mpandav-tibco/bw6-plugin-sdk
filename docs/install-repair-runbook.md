# BW6 Palette Install / Upgrade / Repair Runbook

This runbook covers PaletteKit's BW6/Studio installation behavior and the operator steps for recovery when p2 state is partially changed.

## Why repair exists
PaletteKit copies palette files/link atomically where possible, but Studio installation uses Eclipse p2 (`p2 director`). p2 profile changes are **external/stateful** and not fully transactional. PaletteKit now provides:
- preflight checks
- staged filesystem copy + link swap
- filesystem rollback on failure
- best-effort p2 restore using previous repo/IUs
- stable install report (`bw/palettes/<palette>/install-report.json`)
- `palettekit repair` for state reconciliation

## Normal install / upgrade
```bash
python3 -m palettekit.cli build -d palette.yaml -o build --bw-home <BW_HOME>
python3 -m palettekit.cli install -d palette.yaml -o build --bw-home <BW_HOME>
```

Idempotent behavior:
- If target palette files/link are present and the target versioned p2 IUs are already installed, install reports `already_installed` and skips p2 reinstall.

## Inspect / repair
```bash
python3 -m palettekit.cli repair -d palette.yaml -o build --bw-home <BW_HOME>
python3 -m palettekit.cli repair -d palette.yaml -o build --bw-home <BW_HOME> --json
```

Repair checks:
- palette files exist (`bw/palettes/<palette>/<version>`)
- palette link exists (`bw/<bw-version>/ext/palettes/<package>.<palette>.link`)
- expected design/model feature IUs are installed in Studio p2 profile

Repair actions:
- restores missing files/link from `build/dist/palette/<version>` when available
- reinstalls missing p2 IUs from the palette p2 repo when available
- writes updated report with `last_repair`

## Manual recovery (when repair cannot complete)
If repair reports `manual_repair_required`:

1. Read the stable report:
   - `<BW_HOME>/bw/palettes/<palette>/install-report.json`
2. Rebuild dist if missing:
   - `python3 -m palettekit.cli build -d palette.yaml -o build --bw-home <BW_HOME>`
3. Re-run install:
   - `python3 -m palettekit.cli install -d palette.yaml -o build --bw-home <BW_HOME>`
4. If p2 is inconsistent and previous version must be restored:
   - use `previous_repo` and `previous_ius` from install-report.json
   - run p2 director with the same BW Studio profile/bundlepool arguments used by PaletteKit
5. Restart Business Studio after repair/install.

## Failure-injection validation (on-prem/gated)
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

## Exit/operational notes
- `palettekit repair` returns non-zero when manual repair is required.
- Use `--json` for automation.
- Always keep the built `dist/palette/<version>/p2repos` for repair/rollback.
