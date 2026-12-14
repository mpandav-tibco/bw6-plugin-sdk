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
