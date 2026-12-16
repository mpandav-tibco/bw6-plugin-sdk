"""Descriptor-driven palette, activity and shared-resource icons."""

import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from palettekit.descriptor import load
from palettekit.descriptor_schema import descriptor_schema, unknown_keys
from palettekit.generator import TEMPLATE_ROOT, render
from palettekit.icons import MAX_ICON_BYTES, png_size, write_icon_variants
from palettekit.sharedresource_generator import generate_shared_resources
from tests.bwenv import bw_home

ROOT = Path(__file__).resolve().parent.parent
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def _png_bytes(width: int, height: int, pixel: tuple[int, int, int, int] = (255, 0, 0, 255),
               *, color_type: int = 6, interlace: int = 0,
               rows: list[bytes] | None = None, extra: list[tuple[bytes, bytes]] = ()) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, interlace)
    if rows is None:
        row = b"\x00" + bytes(pixel) * width
        rows = [row] * height
    out = PNG_SIGNATURE + _chunk(b"IHDR", ihdr)
    for kind, data in extra:
        out += _chunk(kind, data)
    out += _chunk(b"IDAT", zlib.compress(b"".join(rows)))
    return out + _chunk(b"IEND", b"")


def _write_png(root: Path, rel: str, width: int, height: int,
               pixel: tuple[int, int, int, int] = (255, 0, 0, 255)) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_png_bytes(width, height, pixel))
    return path


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _filter_row(row: bytes, prev: bytes, bpp: int, filter_type: int) -> bytes:
    out = bytearray()
    for i, value in enumerate(row):
        left = row[i - bpp] if i >= bpp else 0
        up = prev[i] if prev else 0
        up_left = prev[i - bpp] if prev and i >= bpp else 0
        predictor = {0: 0, 1: left, 2: up, 3: (left + up) // 2,
                     4: _paeth(left, up, up_left)}[filter_type]
        out.append((value - predictor) & 0xFF)
    return bytes([filter_type]) + bytes(out)


def _filtered_png(width: int, height: int, pixels: list[tuple[int, ...]]) -> bytes:
    rows = [b"".join(bytes(p) for p in pixels[y * width:(y + 1) * width]) for y in range(height)]
    filtered = []
    prev = b""
    for y, row in enumerate(rows):
        filtered.append(_filter_row(row, prev, 4, y))
        prev = row
    return _png_bytes(width, height, rows=filtered)


def _descriptor_text(palette_icon=None, activity_icon=None, resource_icon=None) -> str:
    palette_line = f"  icon: {palette_icon}\n" if palette_icon is not None else ""
    activity_line = f"    icon: {activity_icon}\n" if activity_icon is not None else ""
    resource_line = f"    icon: {resource_icon}\n" if resource_icon is not None else ""
    return (
        "palette:\n"
        "  name: IconTools\n"
        "  package: com.acme.bw.icontools\n"
        "  displayName: Icon Tools\n"
        f"{palette_line}"
        "activities:\n"
        "  - name: DoThing\n"
        f"{activity_line}"
        "    properties:\n"
        "      - { name: endpoint, label: Endpoint }\n"
        "    input:\n"
        "      - { name: req, type: string }\n"
        "    output:\n"
        "      - { name: resp, type: string }\n"
        "sharedResources:\n"
        "  - name: IconClient\n"
        "    displayName: Icon Client\n"
        f"{resource_line}"
        "    fields:\n"
        "      - { name: endpoint, type: string }\n"
    )


def _write_descriptor(root: Path, **icons) -> Path:
    path = root / "palette.yaml"
    path.write_text(_descriptor_text(**icons), encoding="utf-8")
    return path


class IconDescriptorParsingTest(unittest.TestCase):
    def test_no_icons_default_to_none(self):
        with tempfile.TemporaryDirectory() as td:
            descriptor = load(_write_descriptor(Path(td)))
        self.assertIsNone(descriptor.palette.icon)
        self.assertIsNone(descriptor.activity.icon)
        self.assertIsNone(descriptor.shared_resources[0].icon)

    def test_valid_icons_resolve_relative_to_descriptor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_png(root, "icons/palette.png", 32, 32)
            _write_png(root, "icons/activity.png", 48, 48, (0, 255, 0, 255))
            _write_png(root, "icons/resource.png", 48, 48, (0, 0, 255, 255))
            descriptor = load(_write_descriptor(
                root, palette_icon="icons/palette.png",
                activity_icon="icons/activity.png", resource_icon="icons/resource.png"))
        self.assertEqual(descriptor.palette.icon, (root / "icons/palette.png").resolve())
        self.assertEqual(descriptor.activity.icon, (root / "icons/activity.png").resolve())
        self.assertEqual(descriptor.shared_resources[0].icon,
                         (root / "icons/resource.png").resolve())

    def test_absolute_icon_path_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            icon = _write_png(root, "icons/palette.png", 32, 32)
            descriptor = load(_write_descriptor(root, palette_icon=str(icon)))
        self.assertEqual(descriptor.palette.icon, icon.resolve())

    def test_schema_defines_icon_keys(self):
        schema = descriptor_schema()
        for defn in ("palette", "activity", "sharedResource"):
            icon = schema["$defs"][defn]["properties"]["icon"]
            self.assertEqual(
                {k: v for k, v in icon.items() if k != "description"}, {"type": "string"}, defn)
            self.assertTrue(icon.get("description", "").strip(), defn)
        data = {"palette": {"name": "X", "package": "a.b", "icon": "icons/p.png"},
                "activities": [{"name": "A", "icon": "icons/a.png"}],
                "sharedResources": [{"name": "R", "icon": "icons/r.png"}]}
        self.assertEqual(unknown_keys(data), [])

    def test_missing_palette_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/nope.png"))
        self.assertIn("palette.icon", str(caught.exception))
        self.assertIn("not found", str(caught.exception))

    def test_missing_activity_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, activity_icon="icons/nope.png"))
        self.assertIn("DoThing", str(caught.exception))
        self.assertIn("not found", str(caught.exception))

    def test_missing_shared_resource_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, resource_icon="icons/nope.png"))
        self.assertIn("IconClient", str(caught.exception))
        self.assertIn("not found", str(caught.exception))

    def test_non_string_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError) as caught:
            load(_write_descriptor(Path(td), palette_icon="123"))
        self.assertIn("palette.icon", str(caught.exception))
        self.assertIn("string", str(caught.exception))

    def test_empty_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError) as caught:
            load(_write_descriptor(Path(td), palette_icon="''"))
        self.assertIn("palette.icon", str(caught.exception))

    def test_svg_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons").mkdir()
            (root / "icons" / "palette.svg").write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg'/>")
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.svg"))
        self.assertIn("SVG", str(caught.exception))

    def test_non_png_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons").mkdir()
            (root / "icons" / "palette.png").write_bytes(b"GIF89a not a png")
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.png"))
        self.assertIn("not a PNG", str(caught.exception))

    def test_empty_icon_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons").mkdir()
            (root / "icons" / "palette.png").write_bytes(b"")
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.png"))
        self.assertIn("empty", str(caught.exception))

    def test_oversized_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons").mkdir()
            data = _png_bytes(1, 1) + b"\x00" * MAX_ICON_BYTES
            (root / "icons" / "palette.png").write_bytes(data)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.png"))
        self.assertIn("1 MiB", str(caught.exception))

    def test_truncated_png_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons").mkdir()
            (root / "icons" / "palette.png").write_bytes(PNG_SIGNATURE)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.png"))
        self.assertIn("truncated", str(caught.exception))

    def test_icon_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "icons" / "palette.png").mkdir(parents=True)
            with self.assertRaises(ValueError) as caught:
                load(_write_descriptor(root, palette_icon="icons/palette.png"))
        self.assertIn("file", str(caught.exception))


class IconGenerationTest(unittest.TestCase):
    def _project(self, root: Path) -> Path:
        _write_png(root, "icons/palette.png", 32, 32, (0, 112, 168, 255))
        _write_png(root, "icons/activity.png", 48, 48, (0, 180, 0, 255))
        _write_png(root, "icons/resource.png", 48, 48, (0, 0, 220, 255))
        return _write_descriptor(root, palette_icon="icons/palette.png",
                                 activity_icon="icons/activity.png",
                                 resource_icon="icons/resource.png")

    def test_icons_land_in_bundles_with_right_dimensions(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            descriptor = load(self._project(root))
            workspace = root / "ws"
            render(descriptor, workspace)
            generate_shared_resources(descriptor, workspace)
            design = workspace / "com.acme.bw.icontools.palette.icontools.design"
            model = workspace / "com.acme.bw.icontools.palette.icontools.model"
            sr_design = workspace / "com.acme.bw.icontools.sharedresource.iconclient.design"
            palette_src = (root / "icons/palette.png").read_bytes()
            activity_src = (root / "icons/activity.png").read_bytes()
            self.assertEqual(png_size(design / "icons/obj16/icontools_16x16.png"), (16, 16))
            self.assertEqual(png_size(design / "icons/obj32/icontools_32x32.png"), (32, 32))
            self.assertEqual((design / "icons/obj32/icontools_32x32.png").read_bytes(), palette_src)
            for size in (16, 32, 48):
                path = model / f"icons/obj{size}/icontools_dothing_{size}x{size}.png"
                self.assertEqual(png_size(path), (size, size), path)
            self.assertEqual(
                (model / "icons/obj48/icontools_dothing_48x48.png").read_bytes(), activity_src)
            self.assertEqual(png_size(sr_design / "icons/obj16/iconclient.png"), (16, 16))
            self.assertEqual(png_size(sr_design / "icons/obj48/iconclient.png"), (48, 48))
            self.assertEqual((sr_design / "icons/obj48/iconclient.png").read_bytes(),
                             (root / "icons/resource.png").read_bytes())
            design_plugin = (design / "plugin.xml").read_text(encoding="utf-8")
            self.assertIn('largeIcon="icons/obj32/icontools_32x32.png"', design_plugin)
            self.assertIn('smallIcon="icons/obj16/icontools_16x16.png"', design_plugin)
            model_plugin = (model / "plugin.xml").read_text(encoding="utf-8")
            self.assertIn('diagramIcon="icons/obj48/icontools_dothing_48x48.png"', model_plugin)

    def test_multi_activity_icons_land_in_suffixed_bundles(self):
        from palettekit.descriptor import Activity, Descriptor, Palette
        from palettekit.sdk_generator import generate as sdk_generate

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            palette_icon = _write_png(root, "icons/palette.png", 32, 32)
            alpha_icon = _write_png(root, "icons/alpha.png", 48, 48, (0, 255, 0, 255))
            beta_icon = _write_png(root, "icons/beta.png", 32, 32, (0, 0, 255, 255))
            palette = Palette(name="IconTools", display_name="Icon Tools",
                              package="com.acme.bw.icontools",
                              namespace="http://ns.acme.com/bw/palette/icontools",
                              version="1.0.0", provider="ACME", icon=palette_icon)
            descriptor = Descriptor(palette=palette, activities=[
                Activity(name="Alpha", icon=alpha_icon),
                Activity(name="Beta", icon=beta_icon)])
            out = root / "ws"
            sdk_generate(descriptor, out, root / "staging")
            for act, icon, exact in (("alpha", alpha_icon, 48), ("beta", beta_icon, 32)):
                design = out / f"com.acme.bw.icontools.palette.icontools.design.{act}"
                self.assertEqual(
                    (design / "icons/obj32/icontools_32x32.png").read_bytes(),
                    palette_icon.read_bytes(), act)
                model = out / f"com.acme.bw.icontools.palette.icontools.model.{act}"
                exact_path = model / f"icons/obj{exact}/icontools_{act}_{exact}x{exact}.png"
                self.assertEqual(exact_path.read_bytes(), icon.read_bytes(), act)
                for size in (16, 32, 48):
                    path = model / f"icons/obj{size}/icontools_{act}_{size}x{size}.png"
                    self.assertEqual(png_size(path), (size, size), path)

    def test_no_icon_generation_keeps_template_icons_without_pillow(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            descriptor = load(_write_descriptor(root))
            workspace = root / "ws"
            with mock.patch.dict(sys.modules, {"PIL": None}):
                render(descriptor, workspace)
            generated = (workspace / "com.acme.bw.icontools.palette.icontools.design"
                         / "icons/obj32/icontools_32x32.png")
            template = (TEMPLATE_ROOT / "design" / "plugins"
                        / "@@BASE_PACKAGE@@.palette.@@PALETTE_LOWER@@.design"
                        / "icons/obj32/@@PALETTE_LOWER@@_32x32.png")
            self.assertEqual(generated.read_bytes(), template.read_bytes())


class IconScalingTest(unittest.TestCase):
    def test_exact_size_icon_copies_without_pillow(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = _write_png(root, "src.png", 32, 32)
            dest = root / "out/32.png"
            with mock.patch.dict(sys.modules, {"PIL": None}):
                write_icon_variants(source, [(32, dest)], label="palette.icon")
            self.assertEqual(dest.read_bytes(), source.read_bytes())

    def test_icon_resizes_without_pillow(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = _write_png(root, "src.png", 32, 32, (10, 20, 30, 255))
            dest16, dest48 = root / "out16.png", root / "out48.png"
            with mock.patch.dict(sys.modules, {"PIL": None}):
                write_icon_variants(source, [(16, dest16), (48, dest48)], label="palette.icon")
            self.assertEqual(png_size(dest16), (16, 16))
            self.assertEqual(png_size(dest48), (48, 48))

    def test_unsupported_png_without_pillow_fails_clearly(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "src.png"
            source.write_bytes(_png_bytes(32, 32, interlace=1))
            with mock.patch.dict(sys.modules, {"PIL": None}), \
                    self.assertRaises(ValueError) as caught:
                write_icon_variants(source, [(16, root / "out.png")], label="palette.icon")
            self.assertIn("Pillow", str(caught.exception))

    def test_filtered_png_decodes(self):
        from palettekit.icons import _decode_png_rgba

        pixels = [tuple((x * 40 + y * 17 + c * 9) % 256 for c in range(4))
                  for y in range(5) for x in range(3)]
        width, height, decoded = _decode_png_rgba(_filtered_png(3, 5, pixels))
        self.assertEqual((width, height), (3, 5))
        self.assertEqual(decoded, b"".join(bytes(p) for p in pixels))

    def test_palette_png_decodes_to_rgba(self):
        from palettekit.icons import _decode_png_rgba

        plte = bytes([255, 0, 0, 0, 255, 0])
        data = _png_bytes(2, 1, color_type=3, rows=[b"\x00\x00\x01"], extra=[(b"PLTE", plte)])
        width, height, decoded = _decode_png_rgba(data)
        self.assertEqual((width, height), (2, 1))
        self.assertEqual(decoded, bytes([255, 0, 0, 255, 0, 255, 0, 255]))


class UiShowcaseIconTest(unittest.TestCase):
    def test_ui_showcase_declares_icons(self):
        descriptor = load(ROOT / "examples/ui-showcase/palette.yaml")
        self.assertIsNotNone(descriptor.palette.icon)
        self.assertTrue(descriptor.palette.icon.is_file())
        self.assertEqual(png_size(descriptor.palette.icon), (32, 32))
        self.assertIsNotNone(descriptor.activity.icon)
        self.assertTrue(descriptor.activity.icon.is_file())
        self.assertEqual(png_size(descriptor.activity.icon), (32, 32))

    def test_designer_form_exposes_icon_fields(self):
        form = (ROOT / "palettekit/ui/static/form.js").read_text(encoding="utf-8")
        self.assertEqual(form.count("textInput(obj, 'icon'"), 3)


@unittest.skipUnless(bw_home(), "needs a BW install (BW_HOME or ~/tibco_home/bw6)")
class IconBuildTest(unittest.TestCase):
    def test_ui_showcase_example_builds_without_install(self):
        from palettekit.build import _find_jre_bin
        from palettekit.cli import main as cli_main

        home = bw_home()
        self.assertTrue(_find_jre_bin(home, "javac").is_file(), "BW javac not found")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work = root / "ui-showcase"
            shutil.copytree(ROOT / "examples/ui-showcase", work)
            out = root / "build"
            code = cli_main(["build", "-d", str(work / "palette.yaml"),
                             "--bw-home", str(home), "--no-install", "-o", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue((out / "dist/build-manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
