# AGENTS.md - repository memory

Conventions every contributor (human or agent) must follow in this repo.

## Workflow: pull requests only

1. Never commit directly to `main` and never push directly to it.
2. Create a branch from the latest `main`:
   `git checkout -b <type>/<short-topic>` (e.g. `feat/table-columns`, `fix/ci-lint`).
3. Commit on the branch with a clear message.
4. Push the branch and open a pull request:
   `git push -u origin <branch>` then `gh pr create`.
5. Review the diff (and the CI result) before merging.
6. Merge the PR into `main` (squash or merge commit), then delete the branch
   and update the local checkout.
7. **Never merge a PR yourself** (agent or contributor). The repository owner
   reviews and approves first, then merges. Opening the PR is the end of the
   contributing agent's job.

## Before opening a PR

- `python3 -m unittest discover -s tests` passes.
- BW-dependent tests take `BW_HOME` when it names a real installation (else the
  newest under `~/tibco_home/bw6`) and skip with a reason when BW or `javac` is
  missing. Run the suite once with `BW_HOME` set and once unset: a test must
  never fail because of the environment (use `tests/bwenv.py` for isolation).
- `npm test` passes when frontend files changed.
- `ruff check palettekit tests` is clean.
- `mypy palettekit` is clean.
- If your change alters generated output, run
  `UPDATE_GOLDEN=1 python3 -m unittest tests.test_snapshots` and review the
  golden diff (see "Golden tests" in `docs/ARCHITECTURE.md`).
- Generated output changed by a codegen fix is rebuilt and compiled
  (`./bin/palettekit build ... --no-install`).

## Project conventions

- The YAML descriptor is the source of truth; the designer UI is a view over it.
- The JSON Schema in `palettekit/descriptor_schema.py` is the single vocabulary;
  do not hard-code key lists in the UI.
- SDK changes must be generic. Connector-specific behavior belongs in the
  connector (see `docs/SDK-VALIDATION.md`).
- `docs/support-matrix.md` is the authoritative limitations list;
  `docs/SDK.md` holds the roadmap.
