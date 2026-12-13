# API Connection shared resource

A fully custom BW6 shared-resource palette generated around an EMF model:

- `model/` - `ApiConnection` EClass (`baseUrl`, `apiKey`, `timeout`), JNDI
  resource parser for `apiconnectionResource` files
- `design/` - shared-resource extension, creator wizard, property type,
  navigator entry
- `runtime/` - `SharedResourceFactory` SCR component that registers the
  configured connection as an OSGi service

## Build and install

```bash
python3 examples/sharedresource-apiconnection/build.py \
  --bw-home /Users/milindpandav/tibco_home/bw6/6.12
```

Use `--no-install` to only assemble the bundles and p2 repository.

After a Studio restart, create **Shared Resource → API Connection** in a BW
project. Activities can bind the resource through a `PropertyField` and inject
it with `@Property`.
