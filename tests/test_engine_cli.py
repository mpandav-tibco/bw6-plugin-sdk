import unittest

from palettekit.engine import _build_parser


class EngineCliTest(unittest.TestCase):
    def test_parser_accepts_cli_engine_args(self):
        p = _build_parser()
        args = p.parse_args([
            "--tibco-home", "/tmp/tibco",
            "--bw-home", "bw/6.13",
            "--workspace", "/tmp/ws",
            "--source", "studio",
            "--port", "18090",
            "--timeout", "7",
            "--osgi-command", "la",
            "--suite-xml", "/tmp/suite.xml",
            "--report-out", "/tmp/report.xml",
            "--keep",
        ])
        self.assertEqual(args.source, "studio")
        self.assertEqual(args.port, 18090)
        self.assertEqual(args.suite_xml, "/tmp/suite.xml")
        self.assertEqual(args.report_out, "/tmp/report.xml")
        self.assertTrue(args.keep)
        self.assertEqual(args.osgi_command, ["la"])


if __name__ == "__main__":
    unittest.main()
