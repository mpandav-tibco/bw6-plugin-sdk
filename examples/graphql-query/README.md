# GraphQL Query

**Motive:** the smallest end-to-end runnable activity: one sync `Query`
activity with a `graphql-query` runtime template, a General property
(endpoint), input/output/fault schemas, a mock server and a bundled demo
application.

Set `BW_HOME` to your BusinessWorks 6 installation and run everything from the
repository root.

## 1. Validate

```bash
./bin/palettekit validate -d examples/graphql-query/palette.yaml
```

## 2. Generate and build

```bash
./bin/palettekit generate -d examples/graphql-query/palette.yaml -o /tmp/graphql-query
./bin/palettekit build    -d examples/graphql-query/palette.yaml -o /tmp/graphql-query \
  --bw-home "$BW_HOME" --no-install
```

## 3. Install

```bash
./bin/palettekit install -d examples/graphql-query/palette.yaml -o /tmp/graphql-query \
  --bw-home "$BW_HOME"
```

## 4. Open in Studio

1. Start the mock endpoint: `python3 examples/graphql-query/mock_server.py 8080`
2. Restart Studio and import `GraphQLDemo` and `GraphQLDemo.application` from
   the demo zip (`/tmp/graphql-query/dist/.../demo/bw-app/`). Import only these two,
   not `demo/studio-projects/`.
3. Open `GraphQLDemo/Processes/graphqldemo/MainProcess.bwp`.

## 5. What to see and try

The **GraphQL** drawer contains **Query**. The Timer feeds it
`query { orders { id customer total } }`. Run `MainProcess` with the mock
server up: the output variable contains `<status>200</status>` and the mock
JSON response. The Endpoint property defaults to
`http://127.0.0.1:8080/graphql`; the optional `endpoint` input field overrides it
per invocation. Stop the server and run again to see the fault path.

## 6. Look for in the generated workspace

- `...design.query/QueryGeneralSection.java` and the input/output editor sections
- `...design/schema/QuerySchema.xsd` with `QueryInput`, `QueryOutput` and `QueryFault`
- `...runtime/QuerySynchronousActivity.java` rendered from the
  `graphql-query` runtime template
- `...runtime/OSGI-INF/query.xml` SCR component wiring
