# Schema Import

**Motive:** reuse an existing XSD/WSDL contract instead of re-declaring the
activity schemas inline. `GetOrder` imports its input, output and fault
fields from `schemas/orders.xsd` (which `xs:include`s `schemas/common.xsd`
for the shared address/segment types); `LookupOrder` imports its fields
from the inline `types` schemas of `schemas/service.wsdl`, selecting the
input by WSDL message and the output by element.

```bash
./bin/palettekit validate -d examples/schema-import/palette.yaml
./bin/palettekit generate -d examples/schema-import/palette.yaml -o /tmp/schema-import
```

The import happens at descriptor load time: the generated activity XSDs,
typed input/output/fault beans and logic stubs are exactly the ones the
equivalent inline fields would produce. Edit the schema files, not the
fields - the descriptor keeps only the `inputSchema`/`outputSchema`/
`faultSchema` references. See "Importing XSD / WSDL" in
[docs/DESCRIPTOR.md](../../docs/DESCRIPTOR.md) for the supported constructs.
