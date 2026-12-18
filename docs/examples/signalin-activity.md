# Signal-In Activity

An event-source activity that does **not** start a process. A running process
reaches the Signal-In, pauses, and waits until a matching signal arrives; then
the same process instance continues with the signal's data.

**What it shows:** `kind: signalin`, correlation, the waiting lifecycle and the
design registration that differs from a starter.

The full walkthrough is in the repository:
[examples/signalin-activity](https://github.com/mpandav-tibco/bw6-plugin-sdk/tree/main/examples/signalin-activity).

[Back to examples](index.md)

![SignalReceived in real Studio.](../assets/example-signalin-activity.png)

*SignalReceived in real Studio.*
