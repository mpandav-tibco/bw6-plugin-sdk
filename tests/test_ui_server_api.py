"""Tests for palettekit.ui.server: HTTP endpoints (urllib, port 0) and the
pure helper functions behind them.

The round-trip YAML merge helpers normally need ruamel.yaml's CommentedMap /
CommentedSeq containers.  Where ruamel is unavailable the merge tests inject
small duck-typed doubles with the same ``ca`` (comment attribution) shape, so
the merge logic itself is exercised without any network or installed extras.
"""

import io
import json
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import quote

import yaml

from palettekit.ui import server
from tests.bwenv import clean_env

STARTER_MODEL = server.STARTER


def reset_job():
    server._JOB.update(running=False, log="", ok=None, action=None)


class DescriptorTextTreeFileTest(unittest.TestCase):
    def test_read_descriptor_text_and_size_cap(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text("palette: {}\n", encoding="utf-8")
            self.assertEqual(server.read_descriptor_text(path), "palette: {}\n")
            path.write_text("x" * (server.MAX_DESCRIPTOR_BYTES + 1), encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                server.read_descriptor_text(path)
            self.assertIn("too large", str(ctx.exception))

    def test_project_tree_skips_dirs_sorts_and_limits(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "b.txt").write_text("bb")
            (root / "a").mkdir()
            (root / "a" / "c.md").write_text("c")
            for skipped in (".git", "__pycache__", "node_modules", "target", ".mvn", ".idea"):
                directory = root / skipped
                directory.mkdir()
                (directory / "hidden.txt").write_text("x")
            files = server.project_tree(root)
            self.assertEqual([f["path"] for f in files],
                             [str(Path("a") / "c.md"), "b.txt"])
            self.assertEqual(files[1]["size"], 2)
            limited = server.project_tree(root, limit=1)
            self.assertEqual(len(limited), 1)

    def test_read_project_file_ok_missing_traversal_binary_large(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "notes.md").write_text("# hi\n", encoding="utf-8")
            (root / "data.bin").write_bytes(b"\x00\x01")
            (root / "MANIFEST.MF").write_text("Manifest-Version: 1.0\n")
            (root / "Makefile").write_text("all:\n\techo hi\n")
            (root / "big.java").write_text("x" * (512 * 1024 + 1))
            ok = server.read_project_file(root, "notes.md")
            self.assertTrue(ok["ok"])
            self.assertEqual(ok["content"], "# hi\n")
            self.assertTrue(server.read_project_file(root, "MANIFEST.MF")["ok"])
            self.assertTrue(server.read_project_file(root, "Makefile")["ok"])
            for rel, error in (("missing.md", "file not found"),
                               ("../outside.md", "file not found"),
                               ("data.bin", "binary file"),
                               ("big.java", "file too large")):
                result = server.read_project_file(root, rel)
                self.assertFalse(result["ok"], rel)
                self.assertEqual(result["error"], error, rel)

    def test_write_project_file_ok_and_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            written = server.write_project_file(root, "docs/deep/design.md", "hello")
            self.assertTrue(written["ok"])
            self.assertEqual((root / "docs" / "deep" / "design.md").read_text(), "hello")
            leading = server.write_project_file(root, "/top.md", "top")
            self.assertTrue(leading["ok"], leading)
            self.assertTrue((root / "top.md").is_file())
            for rel in ("", "   ", "../escape.md", "sub/../../escape.md"):
                result = server.write_project_file(root, rel, "x")
                self.assertFalse(result["ok"], rel)
                self.assertEqual(result["error"], "invalid path", rel)
            self.assertFalse((root.parent / "escape.md").exists())
            binary = server.write_project_file(root, "blob.bin", "x")
            self.assertFalse(binary["ok"])
            self.assertIn("unsupported file type: .bin", binary["error"])
            noext = server.write_project_file(root, "README", "x")
            self.assertEqual(noext["error"], "unsupported file type: (none)")


class PureHelperTest(unittest.TestCase):
    def test_dump_model_keeps_insertion_order(self):
        text = server.dump_model({"zeta": 1, "alpha": 2})
        self.assertLess(text.index("zeta"), text.index("alpha"))

    def test_validate_text_variants(self):
        ok, error = server.validate_text(server.dump_model(STARTER_MODEL))
        self.assertTrue(ok, error)
        ok, error = server.validate_text("palette: [")
        self.assertFalse(ok)
        self.assertIn("YAML error", error)
        for text in ("", "- just\n- a\n- list\n", "42\n"):
            ok, error = server.validate_text(text)
            self.assertFalse(ok, text)
            self.assertEqual(error, "descriptor must be a YAML mapping", text)
        ok, error = server.validate_text("palette: {}\n")
        self.assertFalse(ok)
        self.assertIn("ValueError", error)

    def test_control_for_every_branch(self):
        control = server._control_for
        self.assertEqual(control({"resourceType": "x", "type": "boolean"}), "resource reference")
        self.assertEqual(control({"control": "KeyValue"}), "key/value table")
        self.assertEqual(control({"enum": ["a"]}), "combo")
        self.assertEqual(control({"type": "boolean"}), "checkbox")
        self.assertEqual(control({"type": "bool"}), "checkbox")
        for numeric in ("int", "integer", "short", "long"):
            self.assertEqual(control({"type": numeric}), "spinner", numeric)
        self.assertEqual(control({"type": "password"}), "password")
        self.assertEqual(control({"type": "file"}), "file + browse")
        self.assertEqual(control({"control": "file"}), "file + browse")
        self.assertEqual(control({"type": "array"}), "table")
        self.assertEqual(control({}), "text")
        self.assertEqual(control({"type": "string"}), "text")

    def test_preview_structure_edge_cases(self):
        empty = server.preview_structure({})
        self.assertEqual(empty, {"palette": "Palette", "sharedResources": [], "activities": []})
        model = {
            "palette": {"name": "OnlyName"},
            "sharedResources": [
                "not-a-dict",
                {"name": "Client", "fields": [
                    {"name": "url", "type": "string", "section": "Conn", "default": 3},
                    {"name": "secret", "hidden": True},
                    "not-a-field",
                    {"name": "timeout", "type": "int"},
                ]},
            ],
            "activities": [
                42,
                {"name": "Query", "input": [{"name": "q"}, "junk", {"type": "int"}],
                 "properties": [{"name": "mode"}, "junk"]},
            ],
        }
        preview = server.preview_structure(model)
        self.assertEqual(preview["palette"], "OnlyName")
        self.assertEqual(len(preview["sharedResources"]), 1)
        sections = preview["sharedResources"][0]["sections"]
        self.assertEqual([s["name"] for s in sections], ["Conn", "General"])
        url_field = sections[0]["fields"][0]
        self.assertEqual(url_field["default"], "3")
        self.assertTrue(url_field["moduleProperty"])
        act = preview["activities"][0]
        self.assertEqual([f["name"] for f in act["input"]], ["q", ""])
        self.assertEqual(act["kind"], "sync")
        self.assertEqual(act["properties"][0]["tab"], "general")

    def test_plan_text_valid_and_invalid(self):
        self.assertIn("My Tools", server.plan_text(STARTER_MODEL))
        with self.assertRaises(ValueError):
            server.plan_text({})

    def test_detected_bw_home_env_precedence(self):
        with clean_env(BW_HOME="/bw-env", TIBCO_HOME="/tibco-env"):
            self.assertEqual(server.detected_bw_home(), "/bw-env")
        with clean_env(TIBCO_HOME="/tibco-env"):
            self.assertEqual(server.detected_bw_home(), "/tibco-env")

    def test_detected_bw_home_from_tibco_layout(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "tibco_home" / "bw6"
            (root / "6.11").mkdir(parents=True)
            (root / "6.12").mkdir()
            (root / "not-a-version").mkdir()
            with clean_env(), mock.patch.object(Path, "home", return_value=Path(td)):
                self.assertEqual(server.detected_bw_home(), str(root / "not-a-version"))

    def test_detected_bw_home_empty_when_absent(self):
        with tempfile.TemporaryDirectory() as td, \
                clean_env(), mock.patch.object(Path, "home", return_value=Path(td)):
            self.assertEqual(server.detected_bw_home(), "")

    def test_sdk_root_env_wins(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "sdk"
            (root / "examples").mkdir(parents=True)
            with clean_env(PALETTEKIT_SDK_ROOT=str(root)):
                self.assertEqual(server.sdk_root(), root)

    def test_sdk_root_finds_checkout(self):
        with clean_env():
            found = server.sdk_root()
            self.assertIsNotNone(found)
            self.assertTrue((found / "examples").is_dir())

    def test_reference_markdown_from_docs_and_offline_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            docs = Path(td) / "docs"
            docs.mkdir(parents=True)
            (docs / "DESCRIPTOR.md").write_text("# Custom Reference\n")
            with mock.patch.object(server, "sdk_root", return_value=Path(td)):
                self.assertEqual(server.reference_markdown(), "# Custom Reference\n")
        with mock.patch.object(server, "sdk_root", return_value=None):
            offline = server.reference_markdown()
            self.assertIn("offline summary", offline)
            self.assertIn("sharedResources", offline)

    def test_template_catalog_skips_broken_examples(self):
        valid = server.dump_model(STARTER_MODEL)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            good = root / "examples" / "good"
            broken = root / "examples" / "broken"
            good.mkdir(parents=True)
            broken.mkdir(parents=True)
            (good / "palette.yaml").write_text(valid, encoding="utf-8")
            (broken / "palette.yaml").write_text("palette: {}\n", encoding="utf-8")
            err = io.StringIO()
            with mock.patch.object(server, "sdk_root", return_value=root), \
                    redirect_stderr(err):
                catalog = server.template_catalog()
            names = [item["name"] for item in catalog]
            self.assertEqual(names[0], "starter")
            self.assertIn("good", names)
            self.assertNotIn("broken", names)
            self.assertIn("skipping broken example", err.getvalue())
        with mock.patch.object(server, "sdk_root", return_value=None):
            self.assertEqual([t["name"] for t in server.template_catalog()], ["starter"])

    def test_split_comment_and_leading_text(self):
        self.assertEqual(server._split_comment(None), (None, None))
        self.assertEqual(server._split_comment(""), (None, None))
        self.assertEqual(server._split_comment("# one\nrest\n"), ("# one\n", "rest\n"))
        self.assertEqual(server._split_comment("# only"), ("# only\n", None))
        self.assertEqual(server._split_comment("value\nnext"), (None, "value\nnext"))
        token = SimpleNamespace(value="\n# c\n")
        self.assertEqual(server._leading_text([token], True), "# c\n")
        self.assertEqual(server._leading_text([token], False), "\n# c\n")
        plain = SimpleNamespace(value="text")
        self.assertEqual(server._leading_text([plain], False), "\ntext")

    def test_token_like_copies(self):
        original = SimpleNamespace(value="old")
        copied = server._token_like(original, "new")
        self.assertEqual(copied.value, "new")
        self.assertEqual(original.value, "old")

    def test_item_name(self):
        self.assertEqual(server._item_name({"name": "a"}), "a")
        self.assertIsNone(server._item_name({"name": ["unhashable"]}))
        self.assertIsNone(server._item_name({"other": 1}))
        self.assertIsNone(server._item_name("not a dict"))

    def test_match_sequence_by_name_then_position(self):
        base = [{"name": "a"}, {"name": "b"}, {"name": "c"}]
        self.assertEqual(server._match_sequence(base, [{"name": "c"}, {"name": "a"}]), [2, 0])
        self.assertEqual(server._match_sequence(base, [{"name": "a"}, {"name": "new"}]), [0, 1])
        self.assertEqual(
            server._match_sequence(base, [{"name": "a"}, {"name": "b"}, {"name": "c"},
                                          {"name": "d"}]),
            [0, 1, 2, None])

    def test_merge_value_scalars_without_ruamel(self):
        self.assertEqual(server._merge_value(5, 5), 5)
        self.assertEqual(server._merge_value(5, 6), 6)
        self.assertEqual(server._merge_value("old", "new"), "new")
        merged_bool = server._merge_value(True, 1)
        self.assertEqual(merged_bool, 1)
        self.assertIs(type(merged_bool), int)
        self.assertEqual(server._merge_value({"a": 1}, "scalar"), "scalar")


class DescriptorStateTest(unittest.TestCase):
    def test_missing_file_yields_starter(self):
        with tempfile.TemporaryDirectory() as td:
            state = server.descriptor_state(Path(td) / "palette.yaml")
            self.assertTrue(state["ok"], state)
            self.assertEqual(state["model"]["palette"]["name"], "MyTools")

    def test_existing_valid_and_invalid_yaml(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(server.dump_model(STARTER_MODEL), encoding="utf-8")
            state = server.descriptor_state(path, remember=False)
            self.assertTrue(state["ok"])
            self.assertEqual(state["model"]["palette"]["name"], "MyTools")
            path.write_text("palette: [\n", encoding="utf-8")
            state = server.descriptor_state(path, remember=False)
            self.assertFalse(state["ok"])
            self.assertIn("YAML error", state["error"])
            self.assertEqual(state["model"], {})

    def test_oversized_descriptor_state(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text("x" * (server.MAX_DESCRIPTOR_BYTES + 1), encoding="utf-8")
            state = server.descriptor_state(path)
            self.assertFalse(state["ok"])
            self.assertIn("too large", state["error"])
            self.assertEqual(state["yaml"], "")


class RememberDocumentTest(unittest.TestCase):
    def test_remember_returns_same_entry_for_same_text(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
                first = server._remember_document(path, "a: 1\n")
                second = server._remember_document(path, "a: 1\n")
                self.assertIs(first, second)
                self.assertIsNone(first["doc"])  # no ruamel: plain-YAML fallback
                changed = server._remember_document(path, "a: 2\n")
                self.assertIsNot(first, changed)

    def test_ruamel_yaml_is_none_when_unavailable(self):
        with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
            self.assertIsNone(server._ruamel_yaml())

    def test_document_for_missing_and_existing(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
                entry = server._document_for(path)
                self.assertIn("MyTools", entry["source"])
                path.write_text("a: 1\n", encoding="utf-8")
                # a different path so the starter cache entry is not reused
                other = Path(td) / "other.yaml"
                other.write_text("b: 2\n", encoding="utf-8")
                self.assertEqual(server._document_for(other)["source"], "b: 2\n")

    def test_render_model_unchanged_and_changed_without_ruamel(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            original = server.dump_model(STARTER_MODEL)
            path.write_text(original, encoding="utf-8")
            with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
                server._remember_document(path, original)
                model = json.loads(json.dumps(STARTER_MODEL))
                self.assertEqual(server._render_model(path, model), original)
                model["palette"]["version"] = "9.9.9"
                rendered = server._render_model(path, model)
                self.assertIn("9.9.9", rendered)

    def test_render_model_with_unparseable_source_falls_back(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text("palette: [\n", encoding="utf-8")
            with mock.patch.dict(sys.modules, {"ruamel.yaml": None}):
                server._remember_document(path, "palette: [\n")
                rendered = server._render_model(path, STARTER_MODEL)
                self.assertIn("MyTools", rendered)


class _Token:
    def __init__(self, value):
        self.value = value
        self.start_mark = SimpleNamespace(column=0)


class _CA:
    def __init__(self):
        self.comment = None
        self.items = {}


class _CommentedMap(dict):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ca = _CA()


class _CommentedSeq(list):
    def __init__(self, *args):
        super().__init__(*args)
        self.ca = _CA()


def _plain(value):
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class _FakeYAML:
    def __init__(self, typ=None):
        self.typ = typ
        self.indent_kwargs = None

    def indent(self, **kwargs):
        self.indent_kwargs = kwargs

    def load(self, text):
        return _to_rt_fake(yaml.safe_load(text))

    def dump(self, document, stream):
        stream.write(yaml.safe_dump(_plain(document), sort_keys=False))


def _to_rt_fake(value):
    if isinstance(value, dict):
        out = _CommentedMap()
        for key, item in value.items():
            out[key] = _to_rt_fake(item)
        return out
    if isinstance(value, list):
        out = _CommentedSeq()
        for item in value:
            out.append(_to_rt_fake(item))
        return out
    return value


def fake_ruamel_modules():
    ruamel = types.ModuleType("ruamel")
    yaml_mod = types.ModuleType("ruamel.yaml")
    yaml_mod.YAML = _FakeYAML
    comments = types.ModuleType("ruamel.yaml.comments")
    comments.CommentedMap = _CommentedMap
    comments.CommentedSeq = _CommentedSeq
    ruamel.yaml = yaml_mod
    yaml_mod.comments = comments
    return {"ruamel": ruamel, "ruamel.yaml": yaml_mod, "ruamel.yaml.comments": comments}


class FakeRuamelMergeTest(unittest.TestCase):
    def test_to_rt_converts_only_containers(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            converted = server._to_rt({"a": [1, {"b": 2}], "c": "x"})
            self.assertIsInstance(converted, _CommentedMap)
            self.assertIsInstance(converted["a"], _CommentedSeq)
            self.assertIsInstance(converted["a"][1], _CommentedMap)
            self.assertEqual(converted["c"], "x")
            self.assertEqual(server._to_rt(7), 7)

    def test_ruamel_yaml_instance_from_fake_module(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            instance = server._ruamel_yaml()
            self.assertIsInstance(instance, _FakeYAML)
            self.assertEqual(instance.typ, "rt")
            self.assertEqual(instance.indent_kwargs,
                             {"mapping": 2, "sequence": 4, "offset": 2})

    def test_merge_value_with_fake_containers(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            base = server._to_rt({"a": 1, "gone": 2})
            merged = server._merge_value(base, {"a": 10, "new": [1, 2]})
            self.assertEqual(merged["a"], 10)
            self.assertNotIn("gone", merged)
            self.assertIsInstance(merged["new"], _CommentedSeq)
            # mismatched container kinds are replaced wholesale
            self.assertIsInstance(server._merge_value("scalar", {"x": 1}), _CommentedMap)
            self.assertIsInstance(server._merge_value(0, [1]), _CommentedSeq)

    def test_merge_mapping_preserves_comments(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            base = _CommentedMap({"a": 1, "b": 2})
            base.ca.comment = [None, [_Token("\n# top comment\n")]]
            base.ca.items["a"] = [None, None, _Token("# inline a\n# before b\n"), None]
            merged = server._merge_mapping(base, {"a": 10, "b": 20})
            self.assertEqual(dict(merged), {"a": 10, "b": 20})
            leading = merged.ca.comment[1][0].value
            self.assertIn("# top comment", leading)
            post = merged.ca.items["a"][2].value
            self.assertIn("# inline a", post)
            self.assertIn("# before b", post)

    def test_merge_mapping_drops_removed_key_comment_entry(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            base = _CommentedMap({"a": 1, "b": 2})
            base.ca.items["b"] = [None, None, _Token("# bee\n"), None]
            merged = server._merge_mapping(base, {"a": 5})
            self.assertEqual(dict(merged), {"a": 5})
            self.assertNotIn("b", merged.ca.items)

    def test_merge_sequence_matches_by_name(self):
        with mock.patch.dict(sys.modules, fake_ruamel_modules()):
            base = _CommentedSeq([
                _CommentedMap({"name": "a", "v": 1}),
                _CommentedMap({"name": "b", "v": 2}),
            ])
            merged = server._merge_sequence(base, [{"name": "b", "v": 20},
                                                   {"name": "a", "v": 10}])
            self.assertEqual([dict(item) for item in merged],
                             [{"name": "b", "v": 20}, {"name": "a", "v": 10}])

    def test_capture_and_restore_seq_scalar_comments(self):
        seq = _CommentedSeq(["one", "two"])
        seq.ca.comment = [None, [_Token("\n# lead\n")]]
        seq.ca.items[0] = [_Token("# first\n# then second\n"), None, None, None]
        leading, trailing, entries = server._capture_seq_comments(seq)
        self.assertIn(0, leading)
        self.assertIn(1, leading)
        self.assertIsNone(trailing)
        server._restore_seq_comments(seq, leading, trailing, {0: 0, 1: 1}, entries)
        self.assertIn("# lead", seq.ca.comment[1][0].value)
        self.assertIn("# then second", seq.ca.items[0][0].value)

    def test_render_model_with_fake_ruamel_keeps_structure(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "palette.yaml"
            path.write_text(server.dump_model(STARTER_MODEL), encoding="utf-8")
            with mock.patch.dict(sys.modules, fake_ruamel_modules()):
                entry = server._remember_document(path, path.read_text(encoding="utf-8"))
                self.assertIsNotNone(entry["doc"])
                model = json.loads(json.dumps(STARTER_MODEL))
                model["palette"]["version"] = "3.2.1"
                rendered = server._render_model(path, model)
                self.assertIn("3.2.1", rendered)
                self.assertIn("Hello", rendered)


class JobTest(unittest.TestCase):
    def setUp(self):
        reset_job()
        self.addCleanup(reset_job)

    def test_unknown_action_and_missing_bw_home_and_busy(self):
        with tempfile.TemporaryDirectory() as td:
            desc = Path(td) / "palette.yaml"
            unknown = server.start_job("explode", desc, "build", None)
            self.assertFalse(unknown["ok"])
            self.assertIn("unknown action", unknown["error"])
            no_bw = server.start_job("build", desc, "build", None)
            self.assertFalse(no_bw["ok"])
            self.assertIn("BW home is required", no_bw["error"])
            server._JOB["running"] = True
            busy = server.start_job("generate", desc, "build", None)
            self.assertFalse(busy["ok"])
            self.assertIn("already running", busy["error"])

    def wait_until_done(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            state = server.job_state()
            if not state["running"]:
                return state
            time.sleep(0.01)
        self.fail("job did not finish")

    def test_successful_job_captures_log(self):
        fake = SimpleNamespace(stdout=iter(["line one\n", "line two\n"]),
                               wait=lambda: 0)
        with tempfile.TemporaryDirectory() as td:
            desc = Path(td) / "palette.yaml"
            with mock.patch.object(server, "spawn_cli", return_value=fake) as spawn:
                started = server.start_job("generate", desc, "outdir", "/bw")
                self.assertTrue(started["ok"])
                state = self.wait_until_done()
            spawn.assert_called_once()
            argv = spawn.call_args.args[0]
            self.assertEqual(argv[:2], ["generate", "-d"])
            self.assertIn("--bw-home", argv)
            self.assertTrue(state["ok"])
            self.assertIn("line one", state["log"])
            self.assertIn("[exit 0]", state["log"])

    def test_failed_job_records_exit_and_exception(self):
        fake = SimpleNamespace(stdout=iter(["oops\n"]), wait=lambda: 7)
        with tempfile.TemporaryDirectory() as td:
            desc = Path(td) / "palette.yaml"
            with mock.patch.object(server, "spawn_cli", return_value=fake):
                server.start_job("test", desc, "build", None)
                state = self.wait_until_done()
            self.assertFalse(state["ok"])
            self.assertIn("[exit 7]", state["log"])
        with mock.patch.object(server, "spawn_cli",
                               side_effect=RuntimeError("spawn failed")):
            with tempfile.TemporaryDirectory() as td:
                server.start_job("generate", Path(td) / "p.yaml", "build", None)
                state = self.wait_until_done()
            self.assertFalse(state["ok"])
            self.assertIn("RuntimeError: spawn failed", state["log"])


class HttpApiTest(unittest.TestCase):
    def setUp(self):
        reset_job()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(reset_job)
        self.desc = Path(self.tmp.name) / "palette.yaml"
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(self.desc))
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop_server)

    def _stop_server(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def request(self, method, path, body=None, headers=None, raw=None):
        data = raw
        hdrs = dict(headers or {})
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                payload = res.read()
                return res.status, payload, res.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), exc.headers.get("Content-Type", "") if exc.headers else ""

    def json_request(self, method, path, body=None, headers=None, raw=None):
        status, payload, _ctype = self.request(method, path, body=body, headers=headers, raw=raw)
        return status, json.loads(payload or b"{}")

    def wait_job_done(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            _status, job = self.json_request("GET", "/api/job")
            if not job["running"]:
                return job
            time.sleep(0.01)
        self.fail("job did not finish")

    def test_state_starter_then_saved_descriptor(self):
        status, state = self.json_request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertTrue(state["ok"], state)
        self.assertEqual(state["model"]["palette"]["name"], "MyTools")
        self.desc.write_text(server.dump_model(STARTER_MODEL), encoding="utf-8")
        _status, state = self.json_request("GET", "/api/state")
        self.assertTrue(state["ok"])
        self.assertEqual(state["model"]["palette"]["displayName"], "My Tools")

    def test_config_schema_job(self):
        with clean_env(BW_HOME="/fake/bw-home"):
            status, config = self.json_request("GET", "/api/config")
        self.assertEqual(status, 200)
        self.assertEqual(config, {"ok": True, "bwHome": "/fake/bw-home"})
        status, schema = self.json_request("GET", "/api/schema")
        self.assertEqual(status, 200)
        self.assertTrue(schema["ok"])
        self.assertIn("$defs", schema["schema"])
        status, job = self.json_request("GET", "/api/job")
        self.assertEqual(status, 200)
        self.assertEqual(job, {"running": False, "log": "", "ok": None, "action": None})

    def test_files_listing_and_file_reads(self):
        self.desc.write_text(server.dump_model(STARTER_MODEL), encoding="utf-8")
        (self.desc.parent / "notes.md").write_text("# notes\n", encoding="utf-8")
        (self.desc.parent / "blob.bin").write_bytes(b"\x00")
        status, listing = self.json_request("GET", "/api/files")
        self.assertEqual(status, 200)
        self.assertTrue(listing["ok"])
        self.assertEqual(listing["root"], str(self.desc.parent))
        paths = [entry["path"] for entry in listing["files"]]
        self.assertIn("palette.yaml", paths)
        self.assertIn("notes.md", paths)
        status, got = self.json_request("GET", "/api/file?path=" + quote("notes.md"))
        self.assertTrue(got["ok"], got)
        self.assertEqual(got["content"], "# notes\n")
        for rel, error in (("missing.md", "file not found"),
                           ("data.bin", "file not found"),
                           ("blob.bin", "binary file")):
            _status, got = self.json_request("GET", "/api/file?path=" + quote(rel))
            self.assertFalse(got["ok"], rel)
            self.assertEqual(got["error"], error, rel)

    def test_templates_and_reference(self):
        status, out = self.json_request("GET", "/api/templates")
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"])
        self.assertTrue(any(t["name"] == "starter" for t in out["templates"]))
        status, ref = self.json_request("GET", "/api/reference")
        self.assertEqual(status, 200)
        self.assertTrue(ref["ok"])
        self.assertIn("sharedResources", ref["markdown"])

    def test_static_files_and_404s(self):
        status, payload, ctype = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("PaletteKit Designer", payload.decode("utf-8"))
        status, _payload, _ctype = self.request("GET", "/index.html")
        self.assertEqual(status, 200)
        status, payload, _ctype = self.request("GET", "/vendor/codemirror.min.js")
        self.assertEqual(status, 200)
        self.assertGreater(len(payload), 0)
        for path in ("/missing.js", "/.hidden", "/nope/deep.txt"):
            status, payload, _ctype = self.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertEqual(payload, b"not found", path)

    def test_static_traversal_is_404(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            for path in ("/../server.py", "/vendor/../../server.py", "/../descriptor.py"):
                conn.request("GET", path)
                res = conn.getresponse()
                res.read()
                self.assertEqual(res.status, 404, path)
        finally:
            conn.close()

    def test_validate_parse_render_endpoints(self):
        good_yaml = server.dump_model(STARTER_MODEL)
        status, out = self.json_request("POST", "/api/validate", {"yaml": good_yaml})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        status, out = self.json_request("POST", "/api/validate", {"yaml": "palette: {}\n"})
        self.assertFalse(out["ok"])
        status, out = self.json_request("POST", "/api/validate", {})
        self.assertFalse(out["ok"])
        status, out = self.json_request("POST", "/api/parse", {"yaml": good_yaml})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["model"]["palette"]["name"], "MyTools")
        status, out = self.json_request("POST", "/api/parse", {"yaml": "palette: [\n"})
        self.assertFalse(out["ok"])
        self.assertIn("YAML error", out["error"])

        status, out = self.json_request("POST", "/api/render", {"model": STARTER_MODEL})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["preview"]["palette"], "My Tools")
        status, out = self.json_request("POST", "/api/render", {"model": [1, 2]})
        self.assertEqual(status, 400)
        self.assertIn("model must be an object", out["error"])
        status, out = self.json_request("POST", "/api/render", {"model": {}})
        self.assertEqual(status, 200)
        self.assertFalse(out["ok"])
        self.assertEqual(out["preview"]["palette"], "Palette")

    def test_plan_endpoint_good_bad_model_and_invalid_model(self):
        status, out = self.json_request("POST", "/api/plan", {"model": STARTER_MODEL})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        self.assertIn("My Tools", out["plan"])
        status, out = self.json_request("POST", "/api/plan", {"model": "nope"})
        self.assertEqual(status, 400)
        status, out = self.json_request("POST", "/api/plan", {"model": {}})
        self.assertEqual(status, 200)
        self.assertFalse(out["ok"])
        self.assertIn("error", out)

    def test_save_good_bad_and_recreates_parent(self):
        status, out = self.json_request("POST", "/api/save",
                                        {"yaml": server.dump_model(STARTER_MODEL)})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        self.assertIn("MyTools", self.desc.read_text(encoding="utf-8"))
        status, out = self.json_request("POST", "/api/save", {"yaml": "palette: {}\n"})
        self.assertEqual(status, 422)
        self.assertFalse(out["ok"])
        self.assertIn("MyTools", self.desc.read_text(encoding="utf-8"))  # unchanged
        shutil.rmtree(self.desc.parent)
        self.assertFalse(self.desc.parent.exists())
        status, out = self.json_request("POST", "/api/save",
                                        {"yaml": server.dump_model(STARTER_MODEL)})
        self.assertEqual(status, 200, out)
        self.assertTrue(self.desc.is_file())

    def test_project_file_write_endpoint(self):
        status, out = self.json_request("POST", "/api/file",
                                        {"path": "docs/design.md", "content": "hello"})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        self.assertEqual((self.desc.parent / "docs" / "design.md").read_text(), "hello")
        for body in ({"path": "../escape.md", "content": "x"},
                     {"path": "blob.bin", "content": "x"},
                     {"path": "", "content": "x"}):
            status, out = self.json_request("POST", "/api/file", body)
            self.assertEqual(status, 422, body)
            self.assertFalse(out["ok"], body)
        self.assertFalse((self.desc.parent.parent / "escape.md").exists())

    def test_run_unknown_no_bw_and_generate_job(self):
        status, out = self.json_request("POST", "/api/run", {"action": "explode"})
        self.assertEqual(status, 200)
        self.assertFalse(out["ok"])
        self.assertIn("unknown action", out["error"])
        status, out = self.json_request("POST", "/api/run", {"action": "build"})
        self.assertFalse(out["ok"])
        self.assertIn("BW home is required", out["error"])

        fake = SimpleNamespace(stdout=iter(["generated ok\n"]), wait=lambda: 0)
        with mock.patch.object(server, "spawn_cli", return_value=fake) as spawn:
            status, out = self.json_request("POST", "/api/run",
                                            {"action": "generate", "out": "build"})
            self.assertTrue(out["ok"], out)
            job = self.wait_job_done()
        self.assertTrue(job["ok"], job)
        self.assertIn("generated ok", job["log"])
        self.assertEqual(job["action"], "generate")
        spawn.assert_called_once()

    def test_invalid_json_and_unknown_endpoint(self):
        status, out = self.json_request("POST", "/api/validate", raw=b"{not json",
                                        headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(out["error"], "invalid JSON body")
        status, out = self.json_request("POST", "/api/nope", {"x": 1})
        self.assertEqual(status, 404)
        self.assertEqual(out["error"], "unknown endpoint")

    def test_cross_origin_post_rejected_same_origin_allowed(self):
        body = {"yaml": server.dump_model(STARTER_MODEL)}
        status, out = self.json_request("POST", "/api/validate", body,
                                        headers={"Origin": "https://evil.example"})
        self.assertEqual(status, 403)
        self.assertFalse(out["ok"])
        status, out = self.json_request("POST", "/api/validate", body,
                                        headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)
        self.assertTrue(out["ok"], out)
        status, out = self.json_request(
            "POST", "/api/validate", body,
            headers={"Origin": f"https://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)

    def test_cross_origin_post_with_body_gets_403_and_body_is_drained(self):
        # Regression test: the server must drain the request body before
        # sending the 403, otherwise closing the connection with the
        # body unread can abort the client (ConnectionAbortedError on
        # Windows) and discard the response. No retries: a single
        # attempt per fresh connection, 50 times with a ~100 KB body.
        body = json.dumps({"yaml": "x" * (100 * 1024)}).encode("utf-8")
        expected = {"ok": False, "error": "cross-origin request rejected"}
        for _ in range(50):
            conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
            try:
                conn.request("POST", "/api/validate", body=body,
                             headers={"Content-Type": "application/json",
                                      "Origin": "https://evil.example"})
                res = conn.getresponse()
                payload = res.read()
                self.assertEqual(res.status, 403)
                self.assertEqual(json.loads(payload), expected)
            finally:
                conn.close()


class _FakeHTTPD:
    instances = []

    def __init__(self, address, handler):
        self.address = address
        self.handler = handler
        self.server_address = (address[0], 4567)
        self.closed = False
        _FakeHTTPD.instances.append(self)

    def serve_forever(self):
        raise KeyboardInterrupt

    def server_close(self):
        self.closed = True


class ServeFunctionTest(unittest.TestCase):
    def setUp(self):
        _FakeHTTPD.instances = []

    def test_serve_prints_url_opens_browser_and_stops_cleanly(self):
        opened = []
        timers = []

        class FakeTimer:
            def __init__(self, delay, fn):
                timers.append((delay, fn))

            def start(self):
                timers[-1][1]()

        out = io.StringIO()
        with mock.patch.object(server, "ThreadingHTTPServer", _FakeHTTPD), \
                mock.patch.object(server.webbrowser, "open", lambda url: opened.append(url)), \
                mock.patch.object(server.threading, "Timer", FakeTimer), \
                redirect_stdout(out):
            server.serve("/some/palette.yaml", host="127.0.0.1", port=8765,
                         open_browser=True)
        httpd = _FakeHTTPD.instances[0]
        self.assertTrue(httpd.closed)
        self.assertEqual(httpd.address, ("127.0.0.1", 8765))
        self.assertEqual(opened, ["http://127.0.0.1:4567/"])
        self.assertIn("designer: http://127.0.0.1:4567/", out.getvalue())
        self.assertIn("designer stopped", out.getvalue())

    def test_serve_without_browser_skips_timer(self):
        timers = []
        out = io.StringIO()
        with mock.patch.object(server, "ThreadingHTTPServer", _FakeHTTPD), \
                mock.patch.object(server.threading, "Timer",
                                  lambda delay, fn: timers.append(delay)), \
                redirect_stdout(out):
            server.serve("palette.yaml", open_browser=False)
        self.assertEqual(timers, [])
        self.assertTrue(_FakeHTTPD.instances[0].closed)


if __name__ == "__main__":
    unittest.main()
