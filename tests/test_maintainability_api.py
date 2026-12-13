import unittest


class MaintainabilityApiTest(unittest.TestCase):
    def test_build_exports_stable(self):
        from palettekit import build
        self.assertTrue(callable(build.build))
        self.assertTrue(callable(build.install))
        self.assertTrue(callable(build.uninstall))
        self.assertTrue(callable(build.compile_projects))
        self.assertTrue(callable(build.publish_p2))

    def test_install_module_exports(self):
        from palettekit import install as inst
        self.assertTrue(callable(inst.install))
        self.assertTrue(callable(inst.uninstall))
        self.assertTrue(callable(inst._p2_ius))


if __name__ == "__main__":
    unittest.main()
