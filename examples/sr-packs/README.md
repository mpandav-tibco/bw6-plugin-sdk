# SR Template Packs (custom BW6 shared resources)

Ready-to-use shared resource descriptor snippets for PaletteKit.

## Scope (important)
These are **custom plugin SR templates** generated using the BW6 SR framework pattern. They are meant for plugin developers to quickly define custom shared resources.

They are **not** drop-in replacements for TIBCO’s built-in product shared resources (e.g. the exact built-in JDBC/JMS/HTTP Connector/SSL Identity SR implementations shipped by BW6), which include product-specific runtime/UI behavior.

## Use with multi-file descriptors

```yaml
sharedResources:
  - ref: ./sharedresources/http-connection.yaml
```

## Packs
- `http-connection.yaml`
- `basic-auth.yaml`
- `oauth2-client.yaml`
- `jdbc-connection.yaml`
- `jms-connection.yaml`
- `ssl-truststore.yaml`
- `kafka-connection.yaml`
- `smtp-connection.yaml`
