import os
import tempfile
import unittest
from pathlib import Path

from palettekit import build as buildmod
from palettekit.descriptor import load

DESCRIPTOR = """
palette:
  name: CompileTest
  package: com.acme.bw.compiletest
  namespace: http://ns.acme.com/bw/palette/compiletest
  version: 1.0.0
  provider: ACME
sharedResources:
  - name: Client
    displayName: Client
    fields:
      - { name: endpoint, type: string, label: Endpoint, section: "Connection",
          placeholder: "https://host", validation: { regex: "^https?://", message: "Must start with http" } }
      - { name: port, type: int, label: Port, default: "8080", section: "Connection",
          validation: { min: 1, max: 65535 } }
      - { name: region, type: string, label: Region, section: "Connection", readOnly: true }
      - { name: useTls, type: boolean, label: Use TLS, default: "false", section: "Connection" }
      - { name: tlsPath, type: string, label: TLS Path, section: "Connection",
          enabledWhen: { field: useTls, equals: true } }
      - { name: mode, type: string, label: Mode, default: "NONE", section: "Connection" }
      - { name: token, type: string, label: Token, section: "Connection", priority: 10,
          requiredWhen: { field: mode, equals: "TOKEN" } }
      - { name: auditPath, type: string, label: Audit Path, section: "Connection",
          group: { name: audit, label: Audit, collapsed: true } }
      - name: headers
        type: array
        itemName: header
        section: "Connection"
        columns:
          - { name: headerName, label: Header, width: 200 }
          - { name: headerValue, label: Value, editor: checkbox }
        fields:
          - { name: headerName, type: string }
          - { name: headerValue, type: boolean }
activities:
  - name: Hello
    kind: sync
    schema: inline
    input:
      - { name: name, type: string }
    output:
      - { name: greeting, type: string }
    fault:
      - { name: errorCode, type: string, optional: true }
"""


def _bw_home() -> Path | None:
    env = os.environ.get("BW_HOME")
    if env:
        return Path(env)
    root = Path.home() / "tibco_home" / "bw6"
    if root.is_dir():
        versions = sorted(p for p in root.iterdir() if p.is_dir())
        if versions:
            return versions[-1]
    return None


BW_HOME = _bw_home()


@unittest.skipUnless(BW_HOME, "BW6 installation not available")
class GeneratedJavaCompileTest(unittest.TestCase):
    """Compiles the Java generated for a descriptor that uses every UI key."""

    def test_all_ui_keys_compile(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            desc = root / "palette.yaml"
            desc.write_text(DESCRIPTOR, encoding="utf-8")
            descriptor = load(desc)
            buildmod.build(descriptor, BW_HOME, root / "build", jobs=2)


if __name__ == "__main__":
    unittest.main()
