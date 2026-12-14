# SR Template Packs

**Motive:** reusable shared-resource fragments. There is deliberately no
`palette.yaml` here: each file under `sharedresources/` is a standalone SR
mapping that a descriptor pulls in with `ref:`. The example that actually
assembles a palette from these fragments is
[`multifile-descriptor`](../multifile-descriptor/README.md).

## Scope

These are **custom plugin SR templates** generated with the BW6 SR framework
pattern - useful starting points for plugin developers. They are **not**
drop-in replacements for TIBCO's built-in product shared resources (JDBC, JMS,
HTTP Connector, SSL Identity, ...), which have product-specific runtime and UI
behavior.

## Available packs

`http-connection.yaml`, `basic-auth.yaml`, `oauth2-client.yaml`,
`jdbc-connection.yaml`, `jms-connection.yaml`, `ssl-truststore.yaml`,
`kafka-connection.yaml`, `smtp-connection.yaml`.

## 1. Validate

Reference a pack from any descriptor and validate it:

```yaml
sharedResources:
  - ref: ./sharedresources/http-connection.yaml
```

```bash
./bin/palettekit validate -d examples/multifile-descriptor/palette.yaml
```

(That example references `oauth2-client.yaml` from this directory.)

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/multifile-descriptor/palette.yaml -o /tmp/sr-packs
./bin/palettekit build    -d examples/multifile-descriptor/palette.yaml -o /tmp/sr-packs \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install and open in Studio

```bash
./bin/palettekit install -d examples/multifile-descriptor/palette.yaml -o /tmp/sr-packs \
  --bw-home "$BW_HOME"
```

Restart Studio and create the shared resource from the palette's shared-resource
category.

## 4. What to see and try

Edit a pack (add a field, change a default or section), re-run generate, and
compare the generated `.ecore` model and SR section Java. The descriptor is the
only source of truth - nothing in the pack is hand-written Java.

## 5. Look for in the generated workspace

The shared resource bundle set named after the pack's `name`
(`sharedresource.<name>.{model,design,runtime}` plus features), and one EMF
attribute per field (including nested object fields flattened as
`parentChild`).
