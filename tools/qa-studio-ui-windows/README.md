# QA: Studio UI tests (Windows)

Opt-in SWTBot suite that drives a copy of TIBCO Business Studio against the
kit palettes. For manual QA, not CI. Needs an interactive Windows desktop.

See `docs/studio-ui-testing.md` for setup and options. Run:

    PALETTEKIT_STUDIO_UI=1 python tools/qa-studio-ui-windows/run.py --bw-home <BW_HOME>

The macOS sweep harness lives in `tools/qa-studio-ui-macos/`.
