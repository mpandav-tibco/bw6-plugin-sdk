# Starter Only

**Motive:** the smallest starter palette. `WatchEvents` is an event source:
it has no input schema, starts a process instance per event and is generated
with an `EventSource` runtime class instead of a sync/async activity.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/starter-only/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/starter-only/palette.yaml -o /tmp/starter-only
./bin/palettekit build    -d examples/starter-only/palette.yaml -o /tmp/starter-only \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/starter-only/palette.yaml -o /tmp/starter-only \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio, create a BW application and a process. In the **Event Watcher**
drawer, `WatchEvents` is a starter - drop it as the first activity of the
process.

## 5. What to see and try

Because it is a starter, it has no Input tab, only General/Advanced properties
(`Event Name`, and `Correlation Key` in Advanced) and an Output tab with
`eventId`, `payload`, `receivedAt` plus a fault. Map the output to a Log
activity and run/debug the process to watch instances being created by events.
Compare the process editor shape with a sync activity from another example.

## 6. Look for in the generated workspace

- `logic/WatchEventsEventSource.java` (`extends EventSource`), created once next to `palette.yaml` and never overwritten
- `...design/WatchEventsGeneralSection.java` (plus the advanced section)
- `...design/plugin.xml`: `activityType ... isEventSource="true" type="Starter"`
  and activity type ID `bw.eventwatcher.watchevents`
- no `...Activity.java` sync/async implementation and no Input Editor section
