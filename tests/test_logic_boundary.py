"""The logic boundary: typed generated code plus a user-owned activity class."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from palettekit.descriptor import Field, load
from palettekit.generator import render
from palettekit.logic_codegen import render_sync_logic, getter_name, member_name
from palettekit.render_model import build_render_model
from palettekit.runtime_templates import build_runtime_sources
from palettekit.scaffold import init as scaffold_init
from palettekit.sdk_generator import generate as generate_sdk

ROOT = Path(__file__).resolve().parent.parent

DESCRIPTOR = """palette:
  name: Logic
  displayName: Logic
  package: com.example.logic
  namespace: http://ns.example.com/bw/palette/logic
  version: 1.0.0
  provider: Example

activities:
  - name: Calc
    kind: sync
    schema: inline
    description: Calculates.
    property: { name: factor, label: Factor, default: "2" }
    input:
      - { name: amount, type: decimal }
      - { name: note, type: string, optional: true }
      - { name: default, type: string, optional: true }
      - name: owner
        type: object
        fields:
          - { name: id, type: int }
      - name: tags
        type: array
        itemName: tag
        itemType: string
      - name: rows
        type: array
        itemName: row
        fields:
          - { name: key, type: string }
          - { name: flag, type: boolean, optional: true }
    output:
      - { name: result, type: decimal }
      - { name: class, type: string, optional: true }
"""


TRICKY = """palette:
  name: Tricky
  displayName: Tricky
  package: com.example.tricky
  namespace: http://ns.example.com/bw/palette/tricky
  version: 1.0.0
  provider: Example

activities:
  - name: Wild
    kind: sync
    schema: inline
    description: Names that collide with Java keywords, types and each other.
    input:
      - { name: class, type: string }
      - { name: int, type: int }
      - { name: new, type: boolean, optional: true }
      - { name: String, type: string, optional: true }
      - { name: Integer, type: int, optional: true }
      - { name: List, type: string, optional: true }
      - { name: Model, type: string, optional: true }
      - { name: input, type: string, optional: true }
      - { name: WildXml, type: string, optional: true }
      - name: Wild
        type: object
        fields:
          - { name: Wild, type: string }
          - name: deep
            type: object
            fields:
              - name: list
                type: array
                itemName: String
                fields:
                  - { name: x, type: long }
                  - { name: y, type: double, optional: true }
                  - name: nums
                    type: array
                    itemType: decimal
      - name: result
        type: array
        itemName: result
        fields:
          - { name: result, type: short }
      - { name: d, type: date }
      - { name: when, type: datetime, optional: true }
      - { name: f, type: float }
    output:
      - { name: Object, type: string }
      - name: out
        type: object
        fields:
          - { name: out, type: string, optional: true }
      - name: rows
        type: array
        itemName: Rows
        fields:
          - { name: a, type: int }
      - { name: tags, type: array, itemType: boolean }
"""


def _write(tmp: Path, text: str = DESCRIPTOR) -> Path:
    path = tmp / "palette.yaml"
    path.write_text(text)
    return path


def _runtime_file(workspace: Path, name: str) -> Path:
    return next(workspace.rglob(name))


class StubPersistenceTest(unittest.TestCase):
    def test_stub_is_created_once_beside_the_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            d = load(_write(tmp))
            render(d, tmp / "build" / "ws")
            stub = tmp / "logic" / "CalcSynchronousActivity.java"
            self.assertTrue(stub.is_file())
            text = stub.read_text()
            self.assertIn("class CalcSynchronousActivity<N> extends CalcActivityBase<N>", text)
            self.assertIn("protected CalcOutput execute(final CalcInput input)", text)
            self.assertIn("@Property", text)
            self.assertIn("activityConfig.getFactor()", text)
            self.assertIn("input.getAmount() -> BigDecimal  (required)", text)
            self.assertIn("output.setResult(<BigDecimal>)  (required)", text)

    def test_regenerate_never_overwrites_the_users_code(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            d = load(_write(tmp))
            render(d, tmp / "build" / "ws")
            stub = tmp / "logic" / "CalcSynchronousActivity.java"
            mine = stub.read_text().replace("return output;", "output.setResult(input.getAmount()); // MINE\n        return output;")
            stub.write_text(mine)

            render(d, tmp / "build" / "ws")          # wipes the build dir, not logic/
            self.assertEqual(stub.read_text(), mine)
            built = _runtime_file(tmp / "build" / "ws", "CalcSynchronousActivity.java").read_text()
            self.assertIn("// MINE", built)

    def test_package_line_is_normalised_in_the_build_copy(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            d = load(_write(tmp))
            render(d, tmp / "build" / "ws")
            stub = tmp / "logic" / "CalcSynchronousActivity.java"
            stub.write_text(stub.read_text().replace(
                "package com.example.logic.palette.logic.runtime;", "package wrong.pkg;"))
            render(d, tmp / "build" / "ws")
            built = _runtime_file(tmp / "build" / "ws", "CalcSynchronousActivity.java")
            self.assertIn("package com.example.logic.palette.logic.runtime;", built.read_text())
            self.assertIn("wrong.pkg", stub.read_text())   # the author's file is untouched

    def test_generated_files_are_always_rewritten(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            d = load(_write(tmp))
            render(d, tmp / "build" / "ws")
            for name in ("CalcInput.java", "CalcOutput.java", "CalcActivityBase.java", "CalcXml.java"):
                self.assertIn("DO NOT EDIT", _runtime_file(tmp / "build" / "ws", name).read_text())
            self.assertFalse((tmp / "logic" / "CalcInput.java").exists())
            self.assertFalse((tmp / "logic" / "CalcActivityBase.java").exists())

    def test_new_descriptor_without_a_path_renders_the_stub_into_the_build_only(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            d = load(_write(tmp))
            d.source = None
            render(d, tmp / "build" / "ws")
            self.assertFalse((tmp / "logic").exists())
            self.assertTrue(_runtime_file(tmp / "build" / "ws", "CalcSynchronousActivity.java"))

    def test_multi_activity_palette_uses_one_logic_dir(self):
        d = load(ROOT / "examples" / "multi-tools" / "palette.yaml")
        with tempfile.TemporaryDirectory() as td:
            generate_sdk(d, Path(td) / "ws", Path(td) / "staging")
            for name in ("AlphaSynchronousActivity.java", "BetaSynchronousActivity.java"):
                text = _runtime_file(Path(td) / "ws", name).read_text()
                # the SDK renames the package per activity; the user's file follows
                self.assertRegex(text, r"package [\w.]+\.runtime\.(alpha|beta);")
                self.assertTrue((ROOT / "examples" / "multi-tools" / "logic" / name).is_file())


class PojoShapeTest(unittest.TestCase):
    def _sources(self):
        with tempfile.TemporaryDirectory() as td:
            d = load(_write(Path(td)))
            rm = build_render_model(d)
            return {s.filename: s.render() for s in build_runtime_sources(rm)}

    def test_input_pojo_shapes(self):
        text = self._sources()["CalcInput.java"]
        self.assertIn("private BigDecimal f_amount;", text)
        self.assertIn("private String f_note;", text)                    # optional -> nullable
        self.assertIn("private String f_default;", text)                 # prefixed: legal for any name
        self.assertIn("public String getDefault()", text)
        self.assertIn("private Owner f_owner;", text)
        self.assertIn("public static final class Owner", text)
        self.assertIn("private final List<String> f_tags = new ArrayList<String>();", text)
        self.assertIn("private final List<Row> f_rows = new ArrayList<Row>();", text)
        self.assertIn("public Boolean getFlag()", text)
        self.assertIn("static <N> CalcInput read(final Model<N> model, final N element)", text)
        self.assertNotIn("writeFields", text)

    def test_output_pojo_enforces_required_fields(self):
        text = self._sources()["CalcOutput.java"]
        self.assertIn("void writeFields(final FragmentBuilder<?> b)", text)
        self.assertIn("Required output field 'result' is not set", text)
        self.assertNotIn("Required output field 'class'", text)            # optional
        self.assertIn("public String getClass_()", text)                  # not Object.getClass()
        self.assertNotIn("public String getClass()", text)
        self.assertNotIn("static <N> CalcOutput read", text)

    def test_base_class_owns_the_plumbing(self):
        text = self._sources()["CalcActivityBase.java"]
        self.assertIn("public abstract class CalcActivityBase<N> extends SyncActivity<N> implements LOGICConstants", text)
        self.assertIn("protected abstract CalcOutput execute(CalcInput input) throws Exception;", text)
        self.assertIn('b.startElement(ns, "CalcOutput", "ns0");', text)
        self.assertIn("new ActivityFault(activityContext", text)

    def test_only_the_stub_is_user_owned(self):
        with tempfile.TemporaryDirectory() as td:
            rm = build_render_model(load(_write(Path(td))))
            owned = [s.filename for s in build_runtime_sources(rm) if s.user_owned]
            self.assertEqual(owned, ["CalcSynchronousActivity.java"])

    def test_every_example_stub_extends_its_generated_base(self):
        paths = [p for p in sorted((ROOT / "examples").glob("*/logic/*SynchronousActivity.java"))
                 if not p.name.endswith("AsynchronousActivity.java")]
        self.assertTrue(paths)
        for path in paths:
            text = path.read_text()
            self.assertRegex(text, r"extends \w+ActivityBase<N>", str(path))

    def test_helpers(self):
        self.assertEqual(getter_name("class"), "getClass_")
        self.assertEqual(getter_name("amount"), "getAmount")
        self.assertEqual(member_name("default"), "f_default")
        self.assertEqual(member_name("Integer"), "f_Integer")

    def test_fields_with_the_same_accessor_are_rejected(self):
        a, b = Field("total", "decimal"), Field("Total", "decimal")
        with self.assertRaisesRegex(ValueError, "getTotal"):
            render_sync_logic(package="p", activity="Dup", constants="XConstants",
                              model_type="p.model.Dup", runtime_class="DupSynchronousActivity",
                              input_fields=[a, b], output_fields=[], property_getters=[])

    def test_no_fields_still_generates(self):
        out = render_sync_logic(package="p", activity="Noop", constants="XConstants",
                                model_type="p.model.Noop", runtime_class="NoopSynchronousActivity",
                                input_fields=[], output_fields=[], property_getters=[])
        self.assertIn("(no input fields)", out.stub)
        self.assertIn("class NoopInput", out.generated["NoopInput.java"])


def _genxdm_classpath() -> list[str]:
    """genxdm jars/folders of a BW install (BW_HOME), or [] when unavailable."""
    home = os.environ.get("BW_HOME")
    if not home or not shutil.which("javac"):
        return []
    entries = []
    for shared in Path(home).glob("bw/*/system/shared"):
        entries += [str(p) for p in shared.iterdir() if "org.genxdm" in p.name]
    return entries


class CollidingNamesTest(unittest.TestCase):
    def _pojos(self, tmp: Path) -> dict[str, str]:
        d = load(_write(tmp, TRICKY))
        rm = build_render_model(d)
        return {s.filename: s.render() for s in build_runtime_sources(rm)
                if not s.user_owned and not s.filename.endswith("ActivityBase.java")}

    def test_members_are_prefixed_so_names_cannot_obscure_types(self):
        with tempfile.TemporaryDirectory() as td:
            text = self._pojos(Path(td))["WildInput.java"]
            # a field called "Wild" must not be a bare member next to class Wild
            self.assertIn("private Wild f_Wild;", text)
            self.assertIn("Wild.read(model, c)", text)
            self.assertIn("Integer.valueOf(t.trim())", text)
            self.assertNotIn("private Integer Integer;", text)
            # a nested class may not take the name of the helper class
            self.assertNotIn("class WildXml", text)

    @unittest.skipUnless(_genxdm_classpath(), "needs javac and a BW install (BW_HOME)")
    def test_generated_pojos_compile_against_genxdm(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            src = tmp / "src"
            src.mkdir()
            for name, text in self._pojos(tmp).items():
                (src / name).write_text(text, encoding="utf-8")
            out = tmp / "out"
            out.mkdir()
            cp = os.pathsep.join(_genxdm_classpath())
            proc = subprocess.run(
                ["javac", "-d", str(out), "-cp", cp, *map(str, sorted(src.glob("*.java")))],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class UserOwnedSkeletonTest(unittest.TestCase):
    def test_async_and_starter_skeletons_are_user_owned(self):
        d = load(ROOT / "examples" / "sdk-palette" / "palette.yaml")
        kinds = {}
        for activity in d.activities:
            rm = build_render_model(d, activity=activity)
            sources = build_runtime_sources(rm)
            kinds[activity.kind] = [s.user_owned for s in sources]
        self.assertTrue(all(kinds["async"]))
        self.assertTrue(all(kinds["starter"]))

    def test_graphql_variants_stay_fully_generated(self):
        d = load(ROOT / "examples" / "graphql-connector" / "palette.yaml")
        for activity in d.activities:
            rm = build_render_model(d, activity=activity)
            self.assertFalse(any(s.user_owned for s in build_runtime_sources(rm)))


class ScaffoldTest(unittest.TestCase):
    def test_init_writes_a_working_logic_file(self):
        with tempfile.TemporaryDirectory() as td:
            descriptor = scaffold_init(Path(td) / "hello", "HelloPal", "com.example.hellopal")
            logic = descriptor.parent / "logic" / "HelloSynchronousActivity.java"
            text = logic.read_text()
            self.assertIn("output.setMessage(", text)
            self.assertNotIn("TODO", text)
            readme = (descriptor.parent / "README.md").read_text()
            self.assertIn("logic/HelloSynchronousActivity.java", readme)
            self.assertNotIn("build/workspace/` ", readme.split("Never edit")[0])

            # building it again must not touch the file
            before = logic.read_text()
            render(load(descriptor), descriptor.parent / "build" / "ws")
            self.assertEqual(logic.read_text(), before)


if __name__ == "__main__":
    unittest.main()
