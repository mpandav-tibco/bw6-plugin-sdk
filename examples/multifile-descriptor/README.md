# Multi-file Descriptor

**Motive:** keep a descriptor readable by splitting it across files.
`palette.yaml` is only the manifest; activities and shared resources are loaded
with `ref:` (resolved relative to the descriptor's directory). One activity
fragment is a plain mapping, the other is wrapped in `activity:`, and one
shared resource comes from `../sr-packs/` to show that refs can cross example
directories.

```
palette.yaml                  manifest (palette + refs)
activities/call-api.yaml      plain activity fragment
activities/poll-events.yaml   wrapped in `activity:`
sharedresources/http-connection.yaml
../sr-packs/sharedresources/oauth2-client.yaml
```

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/multifile-descriptor/palette.yaml
./bin/palettekit plan     -d examples/multifile-descriptor/palette.yaml
```

Expect `VALID: FileSplit 1.0.0 (2 activities, 2 shared resources)` and a plan
listing `CallApi`, `PollEvents`, `HTTPConnection`, `OAuth2Client`.

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/multifile-descriptor/palette.yaml -o /tmp/multifile
./bin/palettekit build    -d examples/multifile-descriptor/palette.yaml -o /tmp/multifile \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/multifile-descriptor/palette.yaml -o /tmp/multifile \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio and create a BW application. The **File Split** drawer contains
`CallApi` and `PollEvents`; the shared-resource category contains
`HTTP Connection` and `OAuth2 Client`.

## 5. What to see and try

Edit `activities/call-api.yaml` (for example add an output field), re-run
`validate` and `generate`, and see the change without touching the manifest.
Rename a fragment and update its `ref:` to see the loader follow the path.
`PollEvents` is a starter, so it has no input tab.

## 6. Look for in the generated workspace

- `...palette.filesplit.design.callapi` and `...design.pollevents` - one bundle
  set per referenced activity
- `...sharedresource.httpconnection.*` and `...sharedresource.oauth2client.*`
- `CallApiSynchronousActivity.java` and `PollEventsEventSource.java`
