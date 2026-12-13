# GraphQL Query activity

A working BW6 activity that executes a GraphQL operation over HTTP.

## Try it

1. Start the mock endpoint:

   ```bash
   python3 examples/graphql-query/mock_server.py 8080
   ```

2. Install the palette and restart Business Studio:

   ```bash
   ./bin/palettekit install -d examples/graphql-query/palette.yaml \
     -o examples/graphql-query/build --bw-home <BW_HOME>
   ```

3. Import `GraphQLDemo` and `GraphQLDemo.application` from the demo zip
   (`demo/bw-app/`).

4. Run `MainProcess`. The Timer triggers `Query` with:

   ```graphql
   query { orders { id customer total } }
   ```

5. Expected output (`Query` output variable):

   ```xml
   <ns0:QueryOutput>
     <status>200</status>
     <response>{"data":{"orders":[...]}}</response>
   </ns0:QueryOutput>
   ```

The endpoint is the activity's General property (`http://127.0.0.1:8080/graphql`
by default) and can be overridden by the optional input field `endpoint`.
