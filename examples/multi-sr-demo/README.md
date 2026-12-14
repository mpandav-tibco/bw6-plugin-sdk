# Multi Shared Resource Demo

**Motive:** two shared resources in one palette. `ClientConnection` is bound to
a synchronous sender and `ListenerConnection` to a starter receiver, showing
that each resource gets its own model/design/runtime feature set and can carry
a different field shape (plain fields vs. a conditional SSL client reference).

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/multi-sr-demo/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/multi-sr-demo/palette.yaml -o /tmp/multi-sr-demo
./bin/palettekit build    -d examples/multi-sr-demo/palette.yaml -o /tmp/multi-sr-demo \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/multi-sr-demo/palette.yaml -o /tmp/multi-sr-demo \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

Restart Studio and create a BW application. In **Shared Resources** you should
find **Client Connection** and **Listener Connection**; in the **Messaging
Demo** drawer you should find **SendMessage** and **ReceiveMessage**.

## 5. What to see and try

Create one instance of each shared resource. On `Listener Connection` toggle
**Use SSL** - the SSL Client field appears only when it is on. Drop
`SendMessage` (sync) and `ReceiveMessage` (starter) into a process and bind
each to its resource. The starter has no input tab; it starts the process.

## 6. Look for in the generated workspace

- six projects per shared resource:
  `...sharedresource.clientconnection.{model,design,runtime}` and the same for
  `listenerconnection`, plus their feature projects
- `...palette.messagingdemo.{design,runtime}.sendmessage` and
  `...receivemessage` as separate activity bundle sets
- `ReceiveMessageEventSource.java` in the runtime project of the starter
