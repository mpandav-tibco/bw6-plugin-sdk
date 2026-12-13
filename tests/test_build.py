import gzip
import os
import tempfile
import unittest
from pathlib import Path

from palettekit.bwinstall import bw_dir, studio_dir
from palettekit.build import _classpath, _codegen_cache_key, _installed_iu_ids


class BuildHelpersTest(unittest.TestCase):
    def test_bw_and_studio_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "bw" / "6.12").mkdir(parents=True)
            (home / "bw" / "6.11").mkdir(parents=True)
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            self.assertEqual(bw_dir(home).name, "6.12")
            self.assertEqual(studio_dir(home).name, "eclipse")

    def test_installed_ius_are_read_from_the_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            profile = (home / "eclipse-platform" / "bundlepool" / "1.0"
                       / "org.eclipse.equinox.p2.engine" / "profileRegistry"
                       / "TIBCOBusinessStudio-4.0.profile")
            profile.mkdir(parents=True)
            with gzip.open(profile / "1.profile.gz", "wt") as f:
                f.write("<profile><unit id='com.acme.a' version='1.0.0'/>"
                        "<iuProperties id='com.acme.b' version='1.0.0'/></profile>")
            self.assertEqual(_installed_iu_ids(home), {"com.acme.a", "com.acme.b"})

    def test_classpath_is_cached(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "tibco"
            (home / "bw" / "6.12" / "p2repos" / "plugins").mkdir(parents=True)
            (home / "studio" / "4.0" / "eclipse").mkdir(parents=True)
            cache = Path(tmp) / "cache"
            old = os.environ.get("PALETTEKIT_CACHE_DIR")
            os.environ["PALETTEKIT_CACHE_DIR"] = str(cache)
            try:
                first = _classpath(home)
                second = _classpath(home)
            finally:
                if old is None:
                    os.environ.pop("PALETTEKIT_CACHE_DIR", None)
                else:
                    os.environ["PALETTEKIT_CACHE_DIR"] = old
            self.assertEqual(first, second)
            self.assertTrue(any(cache.glob("classpath-*.json")))

    def test_codegen_cache_key_tracks_model_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            model = project / "model"
            model.mkdir()
            (model / "a.ecore").write_text("<ecore/>")
            first = _codegen_cache_key(project)
            self.assertEqual(first, _codegen_cache_key(project))
            (model / "a.ecore").write_text("<ecore><changed/></ecore>")
            self.assertNotEqual(first, _codegen_cache_key(project))


if __name__ == "__main__":
    unittest.main()
