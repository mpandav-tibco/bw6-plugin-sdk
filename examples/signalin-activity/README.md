# Signal-In Activity

**Motive:** the smallest Signal-In palette. `SignalReceived` is an event
source with no input schema, generated with the same typed `EventSource`
runtime as a process starter (`logic/SignalReceivedEventSource.java`,
created once next to `palette.yaml` and never overwritten).

The design-time registration differs from a starter: in the generated
design `plugin.xml` the activity type is only `type="Signalin"` (no
`isEventSource="true"` / `canCreateInstance="true"`), and the ecore
`dkactivityconfig` detail `activitytype` is `Signal-In` instead of
`Process Starter`. Because the activity declares no `tab: advanced`
property, no Advanced property section is generated or registered for it
(an empty Advanced tab would otherwise appear in Studio); the General tab
is always generated. The generated demo process (below) runs on the BW 6.13
headless engine: the emitted event reaches the waiting Signal-In and the
process completes. A Studio GUI rerun of the rebuilt palette was not part
of that verification.

## What the example logic does

`logic/SignalReceivedEventSource.java` is filled in (it is not the TODO
stub) so the demo does something observable:

- `onStart` logs a start line and starts a daemon thread
  (`signalreceived-demo`).
- The thread waits about 3 seconds (polling `isStarted()`), then emits one
  `SignalReceivedOutput` with `signalId` `demo-signal-1` and `payload` set
  to the **Signal Name** activity property (`activityConfig.getSignalName()`,
  default `order-received`).
- It repeats the emit every about 10 seconds while started, logging
  `SignalReceived demo: signal emitted (...)` through BW's activity logger
  (stdout if no logger is available) each time.
- `onStop` (and `onDestroy`) interrupt the worker thread so it stops
  promptly instead of sleeping through the delay.

## Run the demo

Set `BW_HOME` to your BusinessWorks 6 installation and run from the
repository root:

```bash
./bin/palettekit validate -d examples/signalin-activity/palette.yaml
./bin/palettekit generate -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity
./bin/palettekit build    -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity \
  --bw-home "$BW_HOME" --no-install
./bin/palettekit install  -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity \
  --bw-home "$BW_HOME"
./bin/palettekit test     -d examples/signalin-activity/palette.yaml -o /tmp/signalin-activity \
  --bw-home "$BW_HOME" --generate-demo
```

The palette must be installed before `--generate-demo`, because the
headless designer (`bwdesign`) has to resolve the `SignalReceived`
activity type. Restart Studio if it was running.

Then import/open the generated demo application (`SignalToolsDemo`, under
`/tmp/signalin-activity/demo-bwapp`) in Studio and run it. The generated
process is wired **Timer -> SignalReceived**: the Timer is the process
starter that gets the process going, the Signal-In activity waits for a
signal, and about 3 seconds after the event source starts its daemon
thread emits the demo signal (`signalId` `demo-signal-1`, `payload`
`order-received` by default). Watch the engine/Studio console for the
`signal emitted` log line; it repeats every about 10 seconds until the
application is stopped. Change **Signal Name** on the SignalReceived
activity to change the payload.

A Signal-In is correlated to an earlier activity of the same process, and
the correlation element alone is not runnable: without its correlation
set the BW 6.13 engine faults at the Signal-In with
`Parameter 'uri' cannot be null`, and without a property alias an emitted
event never matches the waiting instance. The headless designer does not
write that wiring (Studio does), so PaletteKit's `bwdesign` configure step
adds it to the generated `.bwp` for every Signal-In in the demo: Single
AppNode activation (`scalable="false"`), the Conversation correlation
(constant key `"true"`), a process-level `correlationSets` declaration of
the Conversation set, a WSDL definition in `tibex:Types` registering the
`Key` property, and a `propertyAlias` extracting `"true"` from the
`SignalReceivedOutput` element. That is also why the plain `emit(output)`
in the logic below is enough — no correlation-key argument is needed; the
alias supplies the constant key for every emitted event. This shape was
verified on the BW 6.13 headless engine (the shipped Timer -> SignalReceived
demo runs past the Signal-In without faulting; a temporary variant with a
Log activity after the Signal-In logged its completion line when the first
demo signal arrived).

Look for `logic/SignalReceivedEventSource.java`, the generated
`SignalReceivedActivityBase` / `SignalReceivedOutput` runtime sources, and
`plugin.xml`: `activityType ... type="Signalin"` with activity type ID
`bw.signaltools.signalreceived`, and no Advanced `propertySection`
(this palette declares no advanced properties).
