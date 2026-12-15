"""Tests for generated HTML documentation (palettekit.docgen)."""

import hashlib
import io
import os
import re
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

from palettekit import build as buildmod
from palettekit import cli, docgen
from palettekit import descriptor as descmod
from palettekit.descriptor_schema import semantic_errors, unknown_keys

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden" / "docs-sdk-palette.txt"

MINIMAL = """\
palette:
  name: Demo
  displayName: Demo Palette
  package: com.example.demo
  namespace: http://ns.example.com/demo
  version: 1.0.0
  provider: Example
activities:
  - name: Send
    kind: sync
    description: Sends a thing.
    input:
      - {name: alpha, type: string}
    output:
      - {name: beta, type: string}
    fault:
      - {name: reason, type: string}
"""


def _load_text(text, root):
    path = root / "palette.yaml"
    path.write_text(text, encoding="utf-8")
    return descmod.load(path)


def _render(descriptor, root, name="doc"):
    out = root / name
    files = docgen.generate_docs(descriptor, out)
    return out, files


class _BalanceChecker(HTMLParser):
    VOID = {"meta", "link", "br", "hr", "img", "input", "col", "base", "area", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "href" and value:
                self.hrefs.append(value)
        if tag not in self.VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack:
            self.errors.append(f"closing </{tag}> with empty stack")
            return
        expected = self.stack.pop()
        if expected != tag:
            self.errors.append(f"expected </{expected}> got </{tag}>")


def _parse_html(path):
    checker = _BalanceChecker()
    checker.feed(path.read_text(encoding="utf-8"))
    checker.close()
    return checker


def _manifest(out):
    lines = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(out).as_posix()}")
    return "\n".join(lines) + "\n"


class RenderExamplesTest(unittest.TestCase):
    EXAMPLES = ("sdk-palette", "graphql-connector", "ui-showcase")

    def test_examples_render_links_and_balance(self):
        for example in self.EXAMPLES:
            with self.subTest(example=example), tempfile.TemporaryDirectory() as tmp:
                descriptor = descmod.load(ROOT / "examples" / example / "palette.yaml")
                out, files = _render(descriptor, Path(tmp))
                names = {p.name for p in files}
                for fixed in ("index.html", "installation.html", "getting-started.html",
                              "error-codes.html", "log-levels.html", "troubleshooting.html",
                              "style.css"):
                    self.assertIn(fixed, names, f"{example}: {fixed}")
                for activity in descriptor.activities:
                    self.assertIn(f"activity-{activity.name.lower()}.html", names)
                for resource in descriptor.shared_resources:
                    self.assertIn(f"resource-{resource.name.lower()}.html", names)
                for path in sorted(out.glob("*.html")):
                    checker = _parse_html(path)
                    self.assertEqual(checker.errors, [], f"{path.name}: {checker.errors}")
                    self.assertEqual(checker.stack, [], f"{path.name} unclosed: {checker.stack}")
                    for href in checker.hrefs:
                        if href.startswith(("http://", "https://", "mailto:", "#")):
                            continue
                        target = href.split("#", 1)[0]
                        if target:
                            self.assertTrue((out / target).is_file(),
                                            f"{path.name} links missing {href}")

    def test_sdk_palette_activity_pages_cover_kinds_and_tabs(self):
        descriptor = descmod.load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out, _files = _render(descriptor, Path(tmp))
            starter = (out / "activity-receiveevent.html").read_text(encoding="utf-8")
            self.assertIn("Starter", starter)
            self.assertIn("General", starter)
            self.assertIn("Advanced", starter)
            sync_page = (out / "activity-transformorder.html").read_text(encoding="utf-8")
            self.assertIn("Synchronous", sync_page)
            self.assertIn("orderId", sync_page)
            async_page = (out / "activity-sendrequest.html").read_text(encoding="utf-8")
            self.assertIn("Asynchronous", async_page)
            resource_page = (out / "resource-apiconnection.html").read_text(encoding="utf-8")
            self.assertIn("baseUrl", resource_page)

    def test_installation_error_and_log_pages_name_real_artifacts(self):
        descriptor = descmod.load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out, _files = _render(descriptor, Path(tmp))
            installation = (out / "installation.html").read_text(encoding="utf-8")
            self.assertIn("palettekit install", installation)
            self.assertIn("palettekit uninstall", installation)
            self.assertIn("install-report.json", installation)
            self.assertIn("bw/palettes", installation)
            errors = (out / "error-codes.html").read_text(encoding="utf-8")
            self.assertIn("PARAMETER_NOT_SPECIFIED", errors)
            self.assertIn("BW-ACMECONNECT-100001", errors)
            self.assertIn("The {0} is empty.", errors)
            logs = (out / "log-levels.html").read_text(encoding="utf-8")
            self.assertIn("ACMECONNECTPluginLogger", logs)
            troubleshooting = (out / "troubleshooting.html").read_text(encoding="utf-8")
            self.assertIn("palettekit doctor", troubleshooting)
            self.assertIn("palettekit repair", troubleshooting)

    def test_error_code_matches_generated_template(self):
        template_root = ROOT / "palettekit" / "templates"
        message_code = next(template_root.rglob("MessageCode.java")).read_text(encoding="utf-8")
        match = re.search(r'"(BW-[^"]+)"', message_code)
        self.assertIsNotNone(match)
        descriptor = descmod.load(ROOT / "examples" / "demo-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out, _files = _render(descriptor, Path(tmp))
            errors = (out / "error-codes.html").read_text(encoding="utf-8")
            expected = match.group(1).replace("@@PALETTE_UPPER@@",
                                              descriptor.palette.name.upper())
            self.assertIn(expected, errors)

    def test_deterministic_two_runs_identical(self):
        descriptor = descmod.load(ROOT / "examples" / "graphql-connector" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out1, _ = _render(descriptor, root, "one")
            out2, _ = _render(descriptor, root, "two")
            self.assertEqual(_manifest(out1), _manifest(out2))

    def test_golden_manifest_sdk_palette(self):
        descriptor = descmod.load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            out, _files = _render(descriptor, Path(tmp))
            actual = _manifest(out)
        if os.environ.get("UPDATE_GOLDEN") == "1":
            GOLDEN.parent.mkdir(parents=True, exist_ok=True)
            GOLDEN.write_text(actual, encoding="utf-8", newline="\n")
            self.skipTest("golden updated")
        self.assertTrue(GOLDEN.is_file(), "run UPDATE_GOLDEN=1 to create the docs golden")
        self.assertEqual(actual, GOLDEN.read_text(encoding="utf-8"))


class EscapingAndKindsTest(unittest.TestCase):
    def test_descriptor_script_text_is_escaped(self):
        text = MINIMAL.replace(
            "    description: Sends a thing.\n",
            "    description: 'Sends <script>alert(1)</script> thing.'\n")
        text = text.replace(
            "      - {name: alpha, type: string}\n",
            "      - {name: alpha, type: string, label: '<b>Alpha</b>'}\n")
        # labels come from field names for schema fields, so also poison provider text
        text = text.replace("  provider: Example\n",
                            "  provider: 'Example <script>alert(2)</script>'\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = _load_text(text, root)
            out, _files = _render(descriptor, root)
            combined = "\n".join(p.read_text(encoding="utf-8") for p in sorted(out.glob("*.html")))
            self.assertNotIn("<script>alert", combined)
            self.assertIn("&lt;script&gt;", combined)

    def test_signalin_kind_explanation_when_present(self):
        palette = SimpleNamespace(
            name="Sig", display_name="Sig Palette", package="com.example.sig",
            namespace="http://ns.example.com/sig", version="1.0.0", provider="Example")
        activity = SimpleNamespace(
            name="WaitSignal", description="Waits.", kind="signalin", schema="inline",
            resource=None, properties=[], input=[], output=[], fault=[])
        descriptor = SimpleNamespace(palette=palette, activities=[activity],
                                     shared_resources=[])
        pages = docgen.render_docs(descriptor)
        page = pages["activity-waitsignal.html"]
        self.assertIn("Signal-in", page)
        self.assertIn("waits for a signal", page)

    def test_unknown_kind_still_renders(self):
        palette = SimpleNamespace(
            name="Sig", display_name="Sig", package="com.example.sig",
            namespace="http://ns.example.com/sig", version="1.0.0", provider="P")
        activity = SimpleNamespace(
            name="Odd", description="", kind="mystery", schema="inline",
            resource=None, properties=[], input=[], output=[], fault=[])
        descriptor = SimpleNamespace(palette=palette, activities=[activity],
                                     shared_resources=[])
        pages = docgen.render_docs(descriptor)
        self.assertIn("mystery", pages["activity-odd.html"])


class DocumentationKeysTest(unittest.TestCase):
    def _load_with(self, root, extra_top="", extra_palette="", extra_activity=""):
        text = MINIMAL
        if extra_palette:
            text = text.replace("  provider: Example\n",
                                "  provider: Example\n" + extra_palette)
        if extra_activity:
            text = text.replace("    description: Sends a thing.\n",
                                "    description: Sends a thing.\n" + extra_activity)
        if extra_top:
            text = text + extra_top
        return _load_text(text, root), text

    def test_valid_palette_and_activity_documentation_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor, text = self._load_with(
                root,
                extra_palette=("  documentation:\n"
                               "    overview: 'All about <b>Demo</b>.'\n"
                               "    links:\n"
                               "      - {label: 'Example Site', url: 'https://example.com/docs'}\n"),
                extra_activity="    documentation: 'Longer activity notes.'\n")
            self.assertIn("All about", descriptor.palette.documentation.overview)
            self.assertEqual(descriptor.activities[0].documentation, "Longer activity notes.")
            self.assertEqual(unknown_keys(_raw(text)), [])
            out, _files = _render(descriptor, root)
            index = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("https://example.com/docs", index)
            self.assertIn("Example Site", index)
            self.assertNotIn("<b>Demo</b>", index)
            activity = (out / "activity-send.html").read_text(encoding="utf-8")
            self.assertIn("Longer activity notes.", activity)

    def test_top_level_documentation_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor, _text = self._load_with(
                root, extra_top=("\ndocumentation:\n  overview: Top overview.\n"
                                 "  links: [{label: Site, url: 'http://example.com'}]\n"))
            self.assertEqual(descriptor.palette.documentation.overview, "Top overview.")

    def test_invalid_documentation_rejected(self):
        cases = [
            ("palette not mapping", dict(extra_palette="  documentation: nope\n")),
            ("overview not string", dict(extra_palette="  documentation: {overview: [1]}\n")),
            ("links not list", dict(extra_palette="  documentation: {links: nope}\n")),
            ("link not mapping", dict(extra_palette="  documentation: {links: [nope]}\n")),
            ("link missing url", dict(extra_palette="  documentation: {links: [{label: X}]}\n")),
            ("link missing label", dict(
                extra_palette="  documentation: {links: [{url: 'https://example.com'}]}\n")),
            ("ftp url", dict(extra_palette=(
                "  documentation: {links: [{label: X, url: 'ftp://example.com/f'}]}\n"))),
            ("javascript url", dict(extra_palette=(
                "  documentation: {links: [{label: X, url: 'javascript:alert(1)'}]}\n"))),
            ("relative url", dict(extra_palette=(
                "  documentation: {links: [{label: X, url: '/docs'}]}\n"))),
            ("url without host", dict(extra_palette=(
                "  documentation: {links: [{label: X, url: 'https:///path'}]}\n"))),
            ("activity not string", dict(extra_activity="    documentation: [1, 2]\n")),
            ("top not mapping", dict(extra_top="\ndocumentation: nope\n")),
        ]
        for label, kwargs in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp, \
                    self.assertRaises(ValueError, msg=label):
                self._load_with(Path(tmp), **kwargs)

    def test_documentation_schema_rejects_bad_url(self):
        bad = {"palette": {"name": "X", "package": "a.b",
                           "documentation": {"links": [{"label": "X", "url": "ftp://x/y"}]}},
               "activities": [{"name": "A"}]}
        errors = semantic_errors(bad)
        self.assertTrue(any("documentation" in e or "url" in e for e in errors), errors)


def _raw(text):
    import yaml
    return yaml.safe_load(text)


class CliDocsTest(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_docs_success_prints_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            desc = root / "palette.yaml"
            desc.write_text(MINIMAL, encoding="utf-8")
            outdir = root / "guide"
            rc, out, err = self.run_cli(["docs", "-d", str(desc), "-o", str(outdir)])
            self.assertEqual(rc, 0, out + err)
            self.assertTrue((outdir / "index.html").is_file())
            written = [p for p in outdir.rglob("*") if p.is_file()]
            self.assertIn(str(len(written)), out)
            self.assertIn("wrote", out)

    def test_docs_missing_descriptor_nonzero_with_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.yaml"
            rc, out, err = self.run_cli(["docs", "-d", str(missing), "-o", str(Path(tmp) / "g")])
            self.assertNotEqual(rc, 0)
            self.assertIn("missing.yaml", out + err)

    def test_docs_parser_defaults(self):
        args = cli.build_parser().parse_args(["docs"])
        self.assertEqual(args.command, "docs")
        self.assertEqual(args.descriptor, "palette.yaml")
        self.assertEqual(Path(args.out), Path("build") / "doc")

    def test_build_parser_no_docs_flag(self):
        args = cli.build_parser().parse_args(["build", "--no-docs"])
        self.assertTrue(args.no_docs)
        args = cli.build_parser().parse_args(["build"])
        self.assertFalse(args.no_docs)

    def test_build_command_passes_docs_flag(self):
        descriptor = SimpleNamespace(palette=SimpleNamespace(name="Demo", version="1.0.0"))
        for extra, expected in (([], True), (["--no-docs"], False)):
            with self.subTest(extra=extra):
                from unittest import mock
                with mock.patch.object(cli, "load", return_value=descriptor), \
                        mock.patch.object(cli.buildmod, "build") as build:
                    rc, _out, _err = self.run_cli(
                        ["build", "-d", "x.yaml", "--bw-home", "/bw", "--no-install", *extra])
                self.assertEqual(rc, 0)
                self.assertEqual(build.call_args.kwargs["include_docs"], expected)


class BuildPlacementTest(unittest.TestCase):
    def _descriptor(self, root):
        return _load_text(MINIMAL, root)

    def test_write_palette_docs_places_guide_in_palette_doc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            descriptor = self._descriptor(root)
            palette_dir = root / "dist" / "palette" / "1.0.0"
            files = buildmod.write_palette_docs(descriptor, palette_dir)
            self.assertTrue((palette_dir / "doc" / "index.html").is_file())
            self.assertTrue((palette_dir / "doc" / "style.css").is_file())
            self.assertEqual(len(files), len(list((palette_dir / "doc").iterdir())))

    def test_assemble_includes_or_skips_docs(self):
        for include_docs, expected in ((True, True), (False, False)):
            with self.subTest(include_docs=include_docs), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                descriptor = self._descriptor(root)
                dist = root / "dist"
                for part in ("design", "runtime", "p2repos"):
                    (dist / part).mkdir(parents=True)
                workspace = root / "workspace"
                workspace.mkdir()
                palette = buildmod.assemble(dist, workspace, "1.0.0", descriptor,
                                            include_docs=include_docs)
                self.assertEqual((palette / "doc").is_dir(), expected)
                archive = dist / "Demo-1.0.0.zip"
                with zipfile.ZipFile(archive) as zf:
                    names = zf.namelist()
                self.assertEqual(any(n.endswith("doc/index.html") for n in names), expected)


if __name__ == "__main__":
    unittest.main()
