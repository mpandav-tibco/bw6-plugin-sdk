import tempfile
import unittest
from pathlib import Path

from palettekit.manifest import (
    entries,
    fold,
    get,
    headers,
    merge,
    read_text,
    symbolic_name,
    version,
    write,
)


class ManifestTest(unittest.TestCase):
    def test_unfold_entries_and_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "MANIFEST.MF"
            manifest.write_text(
                "Manifest-Version: 1.0\n"
                "Bundle-SymbolicName: com.acme.tools;singleton:=true\n"
                "Bundle-Version: 1.2.3\n"
                "Import-Package: a.b;version=\"[1,2)\",c.d,\n"
                " e.f\n"
            )
            hs = headers(manifest)
            self.assertEqual(symbolic_name(manifest), "com.acme.tools")
            self.assertEqual(version(manifest), "1.2.3")
            value = get(hs, "Import-Package")
            self.assertEqual(entries(value), ["a.b;version=\"[1,2)\"", "c.d", "e.f"])

    def test_merge_and_fold(self):
        hs = [["Import-Package", "a.b,c.d"]]
        merge(hs, "Import-Package", "e.f")
        merge(hs, "Import-Package", "a.b")
        self.assertEqual(get(hs, "Import-Package"), "a.b,c.d,e.f")
        merge(hs, "Require-Bundle", "com.acme.model")
        self.assertEqual(get(hs, "Require-Bundle"), "com.acme.model")

        long_value = ",".join(f"package.{i}" for i in range(30))
        folded = fold("Import-Package", long_value)
        for line in folded.splitlines():
            self.assertLessEqual(len(line.encode()), 72)
        self.assertTrue(folded.splitlines()[1].startswith(" "))

    def test_write_and_read_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "META-INF" / "MANIFEST.MF"
            write(manifest, [["Manifest-Version", "1.0"], ["Bundle-SymbolicName", "com.acme.x"]])
            self.assertEqual(symbolic_name(manifest), "com.acme.x")
            self.assertIn("Manifest-Version: 1.0", read_text(manifest))


if __name__ == "__main__":
    unittest.main()
