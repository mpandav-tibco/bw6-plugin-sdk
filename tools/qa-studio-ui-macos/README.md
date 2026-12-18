# QA: Studio UI sweep harness (macOS)

SWTBot tests that drive a real TIBCO Business Studio 6.12 session on **macOS** to
validate every example palette (property controls, rules, tabs, shared-resource
editors, schema pickers, starter/async/signal-in pages). This is for **manual QA
validation**, not CI, and it is separate from the opt-in Windows-capable suite in
`tests/studio_ui/`.

- Requires `BW_HOME` (a BW 6.12 install with Studio), the example palettes
  installed, and an interactive desktop. `build.sh` deploys the test bundle into
  Studio's plugins directory, so use a scratch install.
- `run.sh <TestClass> <WorkspaceTemplate> [ConfigFile]` runs one case;
  `run-all.sh` runs the queue. Results and gaps: `QUEUE.md`, `COVERAGE.md`,
  `FINDINGS.md`. `AGENT-BRIEF.md` is the working brief used by the agents that ran it.
- Last full sweep: all queued cases passed on macOS, BW 6.12.
