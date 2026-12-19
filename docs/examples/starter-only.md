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

## Try it

Build and install it with the [shared run commands](index.md#run-any-example).
Then restart Studio, create a process, and use **Watch Events** from the
**Event Watcher** drawer. Implement the event source in
`logic/WatchEventsEventSource.java`; the generated base owns the BW lifecycle.

[Full walkthrough on GitHub](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/starter-only) · [Writing a starter](../ACTIVITY-LOGIC.md#a-starter-activity-event-source) · Next: [Demo Tools](demo-tools.md)
