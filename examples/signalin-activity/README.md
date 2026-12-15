# Signal-In Activity

**Motive:** the smallest Signal-In palette. `SignalReceived` is an event
source with no input schema, generated with the same typed `EventSource`
runtime as a process starter (`logic/SignalReceivedEventSource.java`,
created once next to `palette.yaml` and never overwritten).

The design-time registration differs from a starter: in the generated
design `plugin.xml` the activity type is only `type="Signalin"` (no
`isEventSource="true"` / `canCreateInstance="true"`), and the ecore
`dkactivityconfig` detail `activitytype` is `Signal-In` instead of
`Process Starter`. Behaviour inside Studio/the engine is unverified beyond
mirroring that registration.

Set `BW_HOME` to your BusinessWorks 6 installation and run from the
repository root:

```bash
./bin/palettekit validate -d examples/signalin-activity/palette.yaml
./bin/palettekit generate -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity
./bin/palettekit build    -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity \
  --bw-home "$BW_HOME" --no-install
```

Look for `logic/SignalReceivedEventSource.java`, the generated
`SignalReceivedActivityBase` / `SignalReceivedOutput` runtime sources, and
`plugin.xml`: `activityType ... type="Signalin"` with activity type ID
`bw.signaltools.signalreceived`.
