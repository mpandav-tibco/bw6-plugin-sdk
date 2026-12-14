# API Connection Shared Resource

**Motive:** a fully custom BW6 shared-resource palette built around a hand-written
EMF model - the low-level counterpart to the descriptor-driven SR examples.
This example is driven by `build.py`, not by `palette.yaml`, so `validate` and
`generate` do not apply here.

- `model/` - `ApiConnection` EClass (`baseUrl`, `apiKey`, `timeout`) and the
  JNDI resource parser for `apiconnectionResource` files
- `design/` - shared-resource extension, creator wizard, property type and
  navigator entry
- `runtime/` - `SharedResourceFactory` SCR component that registers the
  configured connection as an OSGi service

## 1. Build and install

```bash
python3 examples/sharedresource-apiconnection/build.py --bw-home "$BW_HOME"
```

Use `--no-install` to only assemble the bundles and p2 repository. The script
compiles the three plugins, publishes the p2 repo and installs it into Studio.

## 2. Open in Studio

Restart Business Studio. In a BW project choose **Shared Resources -> New** and
create an **API Connection**; the wizard asks for base URL, API key and timeout.

## 3. What to see and try

Create two API Connection resources with different base URLs, then bind one to
an activity through a `PropertyField` (`@Property` injects the configured
resource at runtime). Change the timeout and see it saved in the
`apiconnectionResource` file.

## 4. Look for in the generated output

- `build/dist/design/plugins/com.acme.bw.sharedresource.apiconnection.*.jar`
- `build/dist/runtime/plugins/...` with the factory SCR descriptor
  (`OSGI-INF/apiconnectionfactory.xml`)
- `model/model/apiconnection.sharedresource.ecore` and `.genmodel`
