# MCP server

`palettekit mcp` runs a [Model Context Protocol](https://modelcontextprotocol.io)
server over stdio so AI clients (Claude Desktop, VS Code, any MCP-compatible
client) can build, test and manage a PaletteKit plugin interactively: read and
write the descriptor, validate it, preview the Studio UI, plan, generate,
build, install, run the demo test suite and edit project files.

It is implemented with the Python standard library only and reuses the same
descriptor parser, schema, planner and designer helpers as the CLI and UI.

## Running

```bash
# serve ./palette.yaml (tool root: the current directory)
palettekit mcp

# serve a specific descriptor (tool root: its parent directory)
palettekit mcp -d path/to/palette.yaml

# override the sandbox root used by the path tools
palettekit mcp -d path/to/palette.yaml --root path/to/project
```

From a source checkout use `./bin/palettekit mcp ...`.

The transport is MCP's stdio framing: newline-delimited JSON-RPC 2.0 messages
on stdin/stdout. Only protocol messages are written to stdout; command output
is captured inside tool results.

## Client configuration

### Claude Desktop

Add an entry to `claude_desktop_config.json` (Settings > Developer > Edit
Config):

```json
{
  "mcpServers": {
    "palettekit": {
      "command": "palettekit",
      "args": ["mcp", "-d", "/absolute/path/to/palette.yaml"]
    }
  }
}
```

Use an absolute descriptor path (the client does not control the working
directory) and restart Claude Desktop.

### VS Code

Create `.vscode/mcp.json` in the workspace (or run **MCP: Add Server**):

```json
{
  "servers": {
    "palettekit": {
      "type": "stdio",
      "command": "palettekit",
      "args": ["mcp", "-d", "${workspaceFolder}/palette.yaml"]
    }
  }
}
```

### Any MCP client

Spawn the process and speak JSON-RPC over its stdin/stdout:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"demo","version":"1.0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"validate","arguments":{}}}
```

### Try it from the terminal

The transport is plain newline-delimited JSON, so you can drive the server by
hand. This session initializes, completes the handshake and lists the tools
(the `tools/list` reply is piped through `jq` to keep it readable):

```console
$ printf '%s\n' \
    '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"demo","version":"1.0"}}}' \
    '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
    '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
    | palettekit mcp -d examples/ui-showcase/palette.yaml \
    | jq -c 'if .id == 2 then .result.tools |= map(.name) else . end'
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"palettekit","version":"0.1.0"}}}
{"jsonrpc":"2.0","id":2,"result":{"tools":["descriptor_read","descriptor_write","validate","plan","preview","schema","generate","build","install","test","files_list","file_read","file_write"]}}
```

## Tools

All tools take an optional `path` for the descriptor: it defaults to the
descriptor given with `-d` and, when supplied, must resolve inside the tool root
(absolute or relative to it). `bwHome` falls back to the `BW_HOME` environment
variable.

| Tool | Arguments | What it does |
|---|---|---|
| `descriptor_read` | `path?` | Raw YAML, JSON document view and the parsed model |
| `descriptor_write` | `yaml`, `path?` | Validate with the real parser + JSON Schema, then write atomically (`.yaml`/`.yml` targets) |
| `validate` | `path?` or `yaml` | Validate a file or inline YAML; returns the palette summary |
| `plan` | `path?` | Generation plan (`format_plan`) |
| `preview` | `path?` | Studio UI structure: sections, controls, activity tabs |
| `schema` | - | Descriptor JSON Schema (`palettekit/descriptor_schema.py`) |
| `generate` | `path?`, `out`, `bwHome?` | Render the Eclipse projects |
| `build` | `path?`, `out`, `bwHome?` | Generate, compile, jar and publish p2 (does not install) |
| `install` | `path?`, `out`, `bwHome?` | Install into BW6 and Business Studio |
| `test` | `path?`, `out?`, `bwHome?`, `workspace?`, `port?`, `timeout?`, `suiteXml?`, `reportOut?`, `dryRun?` | Run the demo `.bwt` suite through the headless engine |
| `files_list` | `dir?` | List files under the tool root |
| `file_read` | `path` | Read a text file from the tool root |
| `file_write` | `path`, `content` | Write a text file inside the tool root |

### Examples

Validate and inspect the descriptor:

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"validate","arguments":{}}}
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"descriptor_read","arguments":{}}}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"preview","arguments":{}}}
```

Write a descriptor (rejected if invalid):

```json
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"descriptor_write","arguments":{"yaml":"palette:\n  name: MyTools\n  package: com.example.bw.mytools\nactivities:\n  - name: Hello\n"}}}
```

Generate and install:

```json
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"generate","arguments":{"out":"build"}}}
{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"build","arguments":{"out":"build","bwHome":"/path/to/bw6/6.12"}}}
{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"install","arguments":{"out":"build","bwHome":"/path/to/bw6/6.12"}}}
```

`generate`, `build`, `install` and `test` run synchronously: the call returns
when the step finishes, with `ok`, `exitCode`, the command line and its
captured output. Builds can take minutes - configure the client's tool timeout
accordingly. The server kills a command after `PALETTEKIT_MCP_TIMEOUT` seconds
(default 3600); for `test` it waits at least the engine `timeout` plus two
minutes.

## Protocol behavior

- `initialize` returns the requested `protocolVersion` when it is one the
  server supports (`2024-11-05`, `2025-03-26`, `2025-06-18`), otherwise the
  latest supported version, plus `capabilities: {"tools": {}}` and
  `serverInfo: {"name": "palettekit", "version": ...}`.
- Notifications (`notifications/initialized`, `notifications/cancelled`) get no response.
- `ping` returns `{}`; `tools/list` returns every tool with a JSON Schema.
- `tools/call` returns `{"content": [{"type": "text", "text": ...}], "isError"?: true}`.
  `isError` is set when the operation failed; the text still contains the
  parser error, exit code or output.
- JSON-RPC errors: `-32700` parse error, `-32600` invalid request, `-32601`
  unknown method, `-32602` unknown tool or malformed params, `-32603`
  internal error.

## Security notes

- The server is stdio-only and runs with your user permissions. Anyone who can
  drive the client can run the build/install/test tools, which invoke the local
  BW toolchain and can modify your BW6/Business Studio installation.
- Every client-supplied path (`path`, `dir`, `out`, `workspace`, `suiteXml`,
  `reportOut`) is confined to the tool root (the descriptor's parent by
  default); the descriptor passed with `-d` itself is always allowed. Configure
  `--root` so it covers everything the tools need.
- `files_list`, `file_read` and `file_write` use the same path-traversal checks
  as the designer UI; `file_write` also respects the UI's text-extension
  allowlist.
- `descriptor_write` never writes a descriptor that fails the real parser or
  the JSON Schema.
- CLI steps run as subprocesses with stdin disconnected from the protocol pipe;
  their output is captured into the tool result, never mixed into the
  JSON-RPC stream.
- Tool output can contain descriptor contents (including credentials or
  tokens stored in `palette.yaml`) and build logs. Treat it like the files
  themselves and only connect clients to projects you trust.

## Tests

`tests/test_mcp.py` unit-tests the dispatcher and spawns the server
subprocess for a full initialize / tools/list / tools/call session. It never
runs a BW build:

```bash
python3 -m unittest tests.test_mcp -v
```
