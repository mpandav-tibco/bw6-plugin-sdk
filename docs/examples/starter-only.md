# Starter Only

The smallest palette: one activity that **starts** BusinessWorks processes.
`WatchEvents` has no input; when your Java code says an event happened, BW
starts a process instance and hands it the event data as output.

![The WatchEvents starter property page in real Studio.](../assets/example-starter-only.png)

*The WatchEvents starter property page in real Studio.*

## What it shows

- `kind: starter` - an event-source activity with no Input tab
- the `palette:` identity block and an activity `property` on the Advanced tab
- output fields, plus a fault list it declares for completeness but cannot send
- the event-source lifecycle: `onStart`, `emit(...)`, `isStarted()`

## Run it

From the repository root:

```bash
cd examples/starter-only
palettekit validate -d palette.yaml
palettekit generate -d palette.yaml -o build
palettekit build -d palette.yaml -o build --bw-home "$BW_HOME"
palettekit install -d palette.yaml -o build --bw-home "$BW_HOME"
```

Restart Studio, create a process, and use **Watch Events** from the **Event
Watcher** drawer. Implement the event source in
`logic/WatchEventsEventSource.java`; the generated base owns the BW lifecycle.

## Key descriptor

```yaml
activities:
  - name: WatchEvents
    kind: starter
    schema: inline
    properties:
      - { name: eventName, label: Event Name, default: "orders" }
      - { name: correlationKey, label: Correlation Key, tab: advanced }
    output:
      - { name: eventId, type: string }
      - { name: payload, type: string }
      - { name: receivedAt, type: datetime }
```

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/starter-only) · [Writing a starter](../ACTIVITY-LOGIC.md#a-starter-activity-event-source) · Next: [Demo Tools](demo-tools.md)
