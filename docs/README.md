# PaletteKit documentation

Two audiences, two homes:

- **Using PaletteKit to build a palette** - read the published site:
  **<https://mpandav-tibco.github.io/bw6-plugin-sdk/>** (concepts, tutorial,
  descriptor guide and key reference, examples, CLI, MCP, FAQ, platforms and limits).
- **Working on PaletteKit itself** - read the engineering notes in this folder.

The site is built from the user-facing files below with MkDocs (`mkdocs.yml`;
preview with `mkdocs serve`, CI runs `mkdocs build --strict`). The engineering
notes are deliberately **not** published; they stay in the repository.

## Engineering notes (repository only)

| Document | What it covers |
|---|---|
| [SDK design](SDK.md) | product and architecture, activity matrix, roadmap |
| [Architecture](ARCHITECTURE.md) | how the generate/build/install pipeline is put together |
| [Headless engine](ENGINE.md) | engine architecture, assembly sources, acceptance status, risks and operations |
| [SDK validation](SDK-VALIDATION.md) | what the GraphQL connector proved about the SDK |
| [Lessons](LESSONS.md) | BW6 integration gotchas and how the generators handle them |
| [BW6 native integration](bw6-native-integration.md) | connector design notes for BW-native resources and SSL |
| [BW shared-resource references plan](BW-SR-REFERENCES-PLAN.md) | hand-off plan for reusing BW resources (SSL Client done; Identity storage verified, engine binding open; OAuth/Proxy/HTTP Client not started) |
| [Install and repair runbook](install-repair-runbook.md) | operator install/repair procedure plus maintainer failure-injection QA |
| [Studio help integration](HELP-INTEGRATION.md) | how Studio's help bundle is generated, and its unverified rendering |
| [Demo script](DEMO.md) | presenting PaletteKit |
| [Cookbook](COOKBOOK.md) | validated recipes for descriptor features (also a test fixture) |

Related code-level docs: the
[JUnit 5 extension](../extensions/junit5) and the
[examples](../examples) (each has its own README).

## User-facing pages (published)

These live in this folder as the source of the site. Edit them here; link to
the published page when pointing a user at them.

| Source file | Published page |
|---|---|
| `index.md`, `concepts.md`, `tutorial.md` | Home, Concepts, Tutorial |
| `examples/*.md` | Examples (overview plus one page per example) |
| [`DESCRIPTOR.md`](DESCRIPTOR.md), [`DESCRIPTOR-REFERENCE.md`](DESCRIPTOR-REFERENCE.md) | Descriptor guide, Descriptor key reference |
| [`UI.md`](UI.md), [`ACTIVITY-LOGIC.md`](ACTIVITY-LOGIC.md) | Designer UI, Writing activity logic |
| `running-and-testing.md`, [`CLI.md`](CLI.md), [`MCP.md`](MCP.md) | Running and testing, CLI reference, MCP server |
| `faq.md`, [`support-matrix.md`](support-matrix.md) | Troubleshooting, Platforms and limits |

[`CLI.md`](CLI.md) is generated (`palettekit reference`) and pinned by
`tests/test_cliref.py`; regenerate it rather than editing it by hand.
[`palette.schema.json`](palette.schema.json) is the generated descriptor JSON Schema.

Contribution workflow and conventions are in [`../AGENTS.md`](../AGENTS.md).
