# SR Template Packs (Reusable Shared-Resource Fragments)

This folder contains **building blocks, not a palette**. Each file under
[`sharedresources/`](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/sr-packs/sharedresources)
is one shared-resource definition — a name, a display name and a list of
fields — written in exactly the shape a `palette.yaml` uses for
`sharedResources:`. There is deliberately no `palette.yaml` and no `logic/`
here: a fragment on its own declares no palette, no activities and no
bundles, so there is nothing to build or install by itself. You *reference* a
pack from a real descriptor with `ref:`, and that palette then gets the
shared resource. The runnable example that assembles a palette partly from
these fragments is
[Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/).

A **shared resource** is a reusable configuration object in a BW project
(host, credentials, timeouts) created once and bound to activities by name.
A **palette** is the installable plugin (its activities and shared
resources) shown in Studio. A **descriptor fragment** is just a piece of the
descriptor — here, one shared-resource entry — kept in its own file so
several palettes can reuse it without copy-paste drift.

## Use case

Team after team needs the same "HTTP connection" or "OAuth2 client"
settings. Instead of pasting the field list into every descriptor (and
watching the copies diverge), the platform team keeps the canonical fragment
once — `http-connection.yaml`, `oauth2-client.yaml` — and each connector
descriptor pulls in the ones it needs:

```yaml
sharedResources:
  - ref: ./sharedresources/http-connection.yaml
  - ref: ../sr-packs/sharedresources/oauth2-client.yaml
```

When the HTTP fragment gains a proxy field, every palette that refs it gains
the field on its next build. No Java is written for any of this: a pack is
pure descriptor.

## What you will learn

- The fragment shape: `name`, `displayName`, `fields` with types, labels,
  defaults, `optional`, `enum` —
  [shared resources](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
  and
  [shared-resource field keys](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#shared-resource-field-keys).
- Loading entries from another file with `ref:`, relative to the descriptor
  that contains it (including from a sibling example directory) —
  [concepts](https://mpandav-tibco.github.io/bw6-plugin-sdk/concepts/).
- Verifying a fragment by validating a tiny throwaway descriptor that refs
  it (that is how the repository tests these packs).
- Binding activities to a referenced resource by exact name —
  [activities](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#activities).

## Before you start

- Python 3.10 or newer. Validation, planning, generation and building the
  assembled example need a BW 6.12/6.13 installation plus Business Studio
  for `build`/install only; `validate`/`plan`/`generate` work without BW.
- `BW_HOME` pointing at your BW installation (the folder containing `bw/`
  and `studio/`; on the verification machine `C:/tibco/bw6/6.13`) — needed
  only for the build step below.
- About 20 minutes.

```powershell
# Windows PowerShell
$env:BW_HOME = "C:\tibco\bw6\6.13"
```

```bash
# Git Bash (Windows) and macOS/Linux
export BW_HOME="C:/tibco/bw6/6.13"   # your TIBCO installation
```

Commands run from the repository root. If you installed the `palettekit`
command, use `palettekit ...`; from a checkout, `python -m palettekit.cli
...` is the same code (the form used to verify this guide). Note the
`../sr-packs/` relative reference: it only resolves when the example folders
keep their `examples/<name>/` layout, so copy or clone the whole `examples/`
tree — not a single folder — if you move things.

## The files in this example

```text
sr-packs/
  sharedresources/
    http-connection.yaml    HTTPConnection: host, port, base path, TLS, timeout (fragment)
    basic-auth.yaml         BasicAuthConnection: endpoint, username, password, timeout (fragment)
    oauth2-client.yaml      OAuth2Client: token URL, client id/secret, scope, grant type (fragment)
    jdbc-connection.yaml    JDBCConnection: JDBC URL, credentials, driver, pool size (fragment)
    jms-connection.yaml     JMSConnection: provider URL, connection factory, credentials (fragment)
    kafka-connection.yaml   KafkaConnection: bootstrap servers, security protocol enum (fragment)
    smtp-connection.yaml    SMTPConnection: host, port, credentials, STARTTLS (fragment)
    ssl-truststore.yaml     SSLTruststore: truststore path/password/type (fragment)
  README.md                 this guide (you read it)
```

Every `.yaml` above is a fragment **you edit** — change a field or a default
and every palette referencing it changes on its next build. There is no
`logic/` and nothing here is generated. Scope note: these are *custom-palette*
shared-resource templates for plugin developers. They are **not** drop-in
replacements for TIBCO's built-in product shared resources (JDBC, JMS, HTTP
Connector, SSL, …), which have product-specific runtime and UI behaviour; a
pack named `jdbc-connection.yaml` gives you a settings editor and getters,
not a JDBC connection pool.

## Step 1 - Understand the descriptor

A pack is one shared-resource entry, nothing more. Here is the smallest one,
[`basic-auth.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sr-packs/sharedresources/basic-auth.yaml),
in full:

```yaml
name: BasicAuthConnection
displayName: Basic Auth Connection
fields:
  - { name: endpoint, type: string, label: Endpoint, default: "https://api.example.com" }
  - { name: username, type: string, label: Username }
  - { name: password, type: password, label: Password }
  - { name: timeoutMs, type: int, label: Timeout (ms), default: "30000" }
```

- `name` — the type name. Activities bind to it with
  `resource: BasicAuthConnection`; the match is by exact name.
- `displayName` — the title of the Studio editor for instances of this type.
- `fields` — one entry per editor control: `type: password` masks the input,
  `type: int` renders a spinner, `default` seeds new instances, and fields
  without `optional: true` are required in the model.

[`oauth2-client.yaml`](https://github.com/mpandav-tibco/bw6-plugin-sdk/blob/main/examples/sr-packs/sharedresources/oauth2-client.yaml)
adds an `enum` (a read-only combo in the editor):

```yaml
  - { name: grantType, type: string, label: Grant Type, default: "client_credentials", enum: [client_credentials, password, refresh_token] }
```

In Studio, a user creates an instance of the referenced type in a BW project
and edits its values through the generated editor; at runtime the activity
that bound to it receives an object with one getter per field
(`getEndpoint()`, `getGrantType()`, …). The pack file itself never appears
in Studio — only the palette that referenced it does.

## Step 2 - Validate and plan

There is no palette to validate in this folder, so verify packs two ways.

**Way 1 — the assembled example.** The
[Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
palette refs `examples/sr-packs/sharedresources/oauth2-client.yaml` plus its
own local HTTP fragment. Validating it validates that pack end to end:

```bash
python -m palettekit.cli validate -d examples/multifile-descriptor/palette.yaml
python -m palettekit.cli plan -d examples/multifile-descriptor/palette.yaml
```

Real output (captured in a temporary copy that kept the
`examples/multifile-descriptor/` + `examples/sr-packs/` sibling layout):

```console
[palettekit] VALID: FileSplit 1.0.0 (2 activities, 2 shared resources)
```

```console
Shared resources (2):
  HTTPConnection     HTTP Connection (5 fields)
  OAuth2Client       OAuth2 Client (5 fields)
```

**Way 2 — probe a single pack.** For packs the assembled example does not
use, write a throwaway descriptor that refs just that pack (this is what the
repository test `tests/test_sr_packs.py` does). In a scratch folder:

```yaml
schemaVersion: 1
palette: {name: PackTest, package: com.acme.pack}
sharedResources:
  - ref: <absolute-or-relative-path-to-pack>.yaml
activities:
  - name: A
    output:
      - {name: ok, type: string}
```

```bash
python -m palettekit.cli validate -d <scratch>/palette.yaml
```

Real output, identical for all eight packs:

```console
[palettekit] VALID: PackTest 1.0.0 (1 activities, 1 shared resources)
```

## Step 3 - Generate

Generation happens on the palette that *references* the packs — here,
Multi-file Descriptor:

```bash
python -m palettekit.cli generate -d examples/multifile-descriptor/palette.yaml -o build
```

Real output, trimmed:

```console
[palettekit] generated 2 shared resource(s) (12 projects)
[palettekit] projects rendered at <workdir>/build/workspace
```

Under `build/workspace/` you will find a `...sharedresource.oauth2client.*`
bundle set (model/design/runtime + features) generated from the pack, with
one EMF attribute per field. The pack file is never copied or compiled — it
is read at descriptor-load time, like any other part of the descriptor.

## Step 4 - Write the activity logic

There is no activity logic in a pack, and that is the point: a pack
describes *configuration*, not behaviour. Logic lives in the referencing
palette's `logic/`, where an activity bound with
`resource: OAuth2Client` receives the injected resource object and reads it
through generated getters (for example `resource.getTokenUrl()`,
`resource.getClientSecret()` — password values arrive already decrypted).
Multi-file Descriptor's `CallApi`/`PollEvents` activities are TODO stubs; the
[GraphQL Connector](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/graphql-connector/)
shows the same pattern with real logic. If your pack grows beyond plain
fields — nested objects, tables, conditional rules — those are descriptor
keys on the fields, covered in the
[descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#shared-resource-field-keys);
still no Java needs writing for the pack itself.

## Step 5 - Build

```bash
python -m palettekit.cli build -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME" --no-install
```

Real output, trimmed (jar/feature lines omitted):

```console
[palettekit] javac com.acme.bw.filesplit.sharedresource.oauth2client.runtime (3 files)
[palettekit] publishing p2 repository
  Generation completed with success [4 seconds].
[palettekit] demo archive <workdir>/build/dist/FileSplit-1.0.0.zip
[palettekit] palette verification passed
[palettekit] palette assembled at <workdir>/build/dist/palette/1.0.0
```

`--no-install` assembles `build/dist/` without touching your BW
installation. The build is the check that a pack's fields produced a
compilable model, editor and runtime — if a pack referenced an unknown key,
loading would already have failed at `validate`.

## Step 6 - Install

> The install step was **not run by the author of this guide** (Studio was in
> use on the verification machine). It installs the *referencing* palette
> (Multi-file Descriptor), documented from
> [running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/).

```bash
python -m palettekit.cli install -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME"
```

**Close Business Studio first**, run the command, then restart Studio. You
cannot install this folder alone — `install` needs a descriptor with a
palette. After restart, verify in a BW project that **OAuth2 Client** (and
**HTTP Connection**) appear among the shared-resource types you can create;
creating one opens the editor built from the pack's fields.

## Step 7 - Use it in BusinessWorks Studio

> The Studio clicks below were **not verified by the author of this guide**;
> wording follows the documented standard flow.

1. Install and restart Studio as in Step 6.
2. In a BW project, create an **OAuth2 Client** shared resource: the editor
   shows Token URL, Client ID, Client Secret, Scope and a Grant Type combo
   (`client_credentials` preselected) — those controls come straight from
   `oauth2-client.yaml`.
3. Create an **HTTP Connection** the same way and compare: fields and
   defaults differ per pack, with no code difference.
4. Open the **File Split** palette drawer, drag `CallApi` into a process,
   and in its General tab pick the HTTP Connection instance you created;
   `PollEvents` (a starter) binds the OAuth2 Client the same way.
5. Run via **Run As > BW Application** on the `.application` project. The
   activities are stubs, so expect faults/empty output from the logic
   itself — what you are verifying is that the editors, pickers and bindings
   built from the packs work, not message behaviour.

Known gotcha: after installing a new palette, a run can report
`Missing Constraint: Require-Capability com.tibco.bw.palette`. Delete the
old BWApplication run configuration (**Run > Run Configurations**) and run
again.

## Step 8 - Generate and run a demo application (optional)

Not applicable to the packs themselves (they are fragments). You can
generate a demo for the referencing Multi-file Descriptor palette with
`palettekit test --generate-demo` once it is installed — see
[running and testing](https://mpandav-tibco.github.io/bw6-plugin-sdk/running-and-testing/#generate-the-demo-application-with-bwdesign).
It was **not run by the author of this guide**:

```bash
python -m palettekit.cli test -d examples/multifile-descriptor/palette.yaml -o build --bw-home "$BW_HOME" --generate-demo
```

## Try it yourself

1. **Add a field to a pack.** Add `- { name: proxyPort, type: int, label:
   Proxy Port, default: "0", optional: true }` to `http-connection.yaml`,
   then re-run Step 2 validate + Step 5 build on Multi-file Descriptor.
   `plan` now reports 6 fields for the pack it refs, and the generated
   resource interface gains `getProxyPort()`.
2. **Reference a different pack.** In a scratch descriptor (Step 2, Way 2),
   swap the ref to `kafka-connection.yaml` and an activity with
   `resource: KafkaConnection`. Validate: the enum field passes. Break the
   name casing (`resource: kafkaconnection`) and validate again to see the
   binding error — names must match exactly.
3. **Change a default.** Change `http-connection.yaml`'s port default to
   `"8080"`, rebuild, and confirm new instances in Studio start at 8080
   while existing instances keep their saved value.
4. **Two packs, one palette.** Ref both `basic-auth.yaml` and
   `ssl-truststore.yaml` in the scratch descriptor, generate, and look for
   two `...sharedresource.*` bundle sets in `build/workspace/`.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `validate` on this folder fails / "no palette" | There is no `palette.yaml` here by design — packs are fragments | Validate a descriptor that refs the pack (Step 2) |
| Ref not found / file does not exist | The `ref:` path is resolved relative to the descriptor file, not the current directory, and `../sr-packs/` only works in the `examples/` layout | Keep the sibling layout; copy the whole `examples/` tree, or fix the relative path |
| Unknown shared resource / binding error on an activity | The activity's `resource:` name differs from the pack's `name:` (names match exactly, case included) | Use the pack's `name:` value verbatim, e.g. `OAuth2Client` |
| Duplicate shared-resource name | The same pack refed twice, or two packs declaring the same `name:` — note Multi-file Descriptor has its *own* local `http-connection.yaml` (`HTTPConnection`, port 8080) distinct from this folder's HTTP pack (port 443) | Ref each type once; choose the intended file for `HTTPConnection` |
| New field does not show in Studio | You edited the pack but did not rebuild/reinstall the referencing palette, or Studio was not restarted | Re-run `build` + `install`, close and restart Studio |
| Expected a working JDBC/JMS connection | Packs are settings templates for custom palettes, not TIBCO's built-in product resources | Use BW's built-in JDBC/JMS/HTTP shared resources for product runtimes; use a pack when building your own palette |

## Next steps

- [Multi-file Descriptor](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multifile-descriptor/)
  — the palette that assembles two packs (one local, one from here) with
  `ref:`.
- [Multi Shared Resource Demo](https://mpandav-tibco.github.io/bw6-plugin-sdk/examples/multi-sr-demo/)
  — two shared resources declared inline in one descriptor, for contrast.
- [Descriptor reference](https://mpandav-tibco.github.io/bw6-plugin-sdk/DESCRIPTOR/#sharedresources)
  for every field key a pack can use.
