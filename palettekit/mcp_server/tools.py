"""MCP tool definitions: argument schemas and the advertised tool list."""

from __future__ import annotations

_PATH_ARG = {
    "type": "string",
    "description": "Descriptor path, absolute or relative to the palette project directory. "
                   "Defaults to the descriptor the server was started with (palette.yaml). "
                   "Must resolve inside the project directory.",
}
_OUT_ARG = {"type": "string", "description": "Output directory for generated/build artifacts."}
_BW_ARG = {
    "type": "string",
    "description": "BW6 installation directory. Falls back to the BW_HOME environment "
                   "variable. Intentionally not sandboxed: the installation lives outside "
                   "the palette project.",
}


def _tool(name: str, description: str, properties: dict | None = None,
          required: tuple[str, ...] = ()) -> dict:
    schema: dict = {"type": "object", "properties": properties or {},
                    "additionalProperties": False}
    if required:
        schema["required"] = list(required)
    return {"name": name, "description": description, "inputSchema": schema}


TOOLS = [
    _tool(
        "descriptor_read",
        "Read the current descriptor: the raw YAML, the JSON document view and the parsed "
        "PaletteKit model (palette, activities, shared resources).",
        {"path": _PATH_ARG},
    ),
    _tool(
        "descriptor_write",
        "Validate a descriptor YAML document with the real parser and the descriptor JSON "
        "Schema, then write it atomically. Invalid documents are never written.",
        {"yaml": {"type": "string", "description": "Full descriptor YAML document."},
         "path": _PATH_ARG},
        ("yaml",),
    ),
    _tool(
        "validate",
        "Validate a descriptor from disk or inline YAML. Returns ok plus the palette summary "
        "on success and the parser/schema errors on failure.",
        {"path": _PATH_ARG,
         "yaml": {"type": "string", "description": "Inline descriptor YAML instead of a file."}},
    ),
    _tool(
        "plan",
        "Show the generation plan for a descriptor: activities, schema modes, shared "
        "resources and the Eclipse bundles that would be generated.",
        {"path": _PATH_ARG},
    ),
    _tool(
        "preview",
        "Preview the Studio UI the descriptor would generate: shared-resource sections, "
        "field controls and activity input/output/fault/property tabs.",
        {"path": _PATH_ARG},
    ),
    _tool(
        "schema",
        "Return the descriptor JSON Schema - the canonical palette.yaml vocabulary used by "
        "validation, the designer and the generators.",
    ),
    _tool(
        "generate",
        "Render the Eclipse design/model/runtime projects (and shared resources) for a "
        "descriptor without compiling them.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "build",
        "Generate, compile, jar and publish the palette p2 repository. Does not install into "
        "Studio - call 'install' afterwards. Needs a BW6 installation.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "install",
        "Install the built palette into BW6 and Business Studio (p2 profile update). Needs a "
        "BW6 installation.",
        {"path": _PATH_ARG, "out": _OUT_ARG, "bwHome": _BW_ARG},
        ("out",),
    ),
    _tool(
        "test",
        "Run the descriptor's demo BW application test suite through the headless engine, or "
        "prepare the suite and print instructions when no BW home is available.",
        {
            "path": _PATH_ARG,
            "out": {"type": "string", "description": "Directory for the prepared suite XML "
                                                     "(default: build)."},
            "bwHome": _BW_ARG,
            "workspace": {"type": "string",
                          "description": "Studio workspace with a runtime target (optional)."},
            "port": {"type": "integer", "minimum": 1, "maximum": 65535,
                     "description": "Engine HTTP port (default 8090)."},
            "timeout": {"type": "integer", "minimum": 1,
                        "description": "Seconds to wait for the application (default 300)."},
            "suiteXml": {"type": "string",
                         "description": "Use this test-suite XML instead of generating one."},
            "reportOut": {"type": "string",
                          "description": "Write the engine test report to this file."},
            "dryRun": {"type": "boolean",
                       "description": "Prepare the suite and print the command without "
                                      "starting the engine."},
        },
    ),
    _tool(
        "files_list",
        "List files in the palette project directory. Sandboxed to the tool root (the "
        "descriptor's parent by default).",
        {"dir": {"type": "string",
                 "description": "Subdirectory relative to the project root. Defaults to the root."}},
    ),
    _tool(
        "file_read",
        "Read a text file from the palette project directory. Sandboxed to the tool root.",
        {"path": {"type": "string", "description": "File path relative to the project root."}},
        ("path",),
    ),
    _tool(
        "file_write",
        "Write a text file inside the palette project directory (same extension allowlist as "
        "the designer UI). Sandboxed to the tool root.",
        {"path": {"type": "string", "description": "File path relative to the project root."},
         "content": {"type": "string", "description": "File content."}},
        ("path", "content"),
    ),
]
