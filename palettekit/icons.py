"""Descriptor icon files: validation and PNG variant derivation.

A descriptor ``icon`` names one PNG next to ``palette.yaml``. Generation
derives the fixed sizes each Eclipse bundle references (palette 16/32,
activity 16/32/48, shared resource 16/48) from that single file.

Pillow is optional in this repository. When it is installed it is used for
scaling; otherwise a small stdlib decoder handles the common case (8-bit,
non-interlaced PNGs) so a palette can still be generated without Pillow.
Icons in encodings the built-in decoder cannot handle (interlaced or
16-bit PNGs) fail with a message telling the author to install Pillow or
supply an already correctly sized PNG. A slot whose size already matches
the source is always copied byte-for-byte, with or without Pillow.
"""

from __future__ import annotations

import shutil
import struct
import zlib
from collections.abc import Iterable
from pathlib import Path
from typing import Any

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_ICON_BYTES = 1024 * 1024  # 1 MiB
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}  # PNG colour type -> samples per pixel


class _UnsupportedPng(Exception):
    """A PNG encoding the built-in (stdlib) scaler cannot handle."""


def _header_dimensions(data: bytes, label: str, shown: str) -> tuple[int, int]:
    if len(data) >= len(PNG_SIGNATURE) and data[:len(PNG_SIGNATURE)] != PNG_SIGNATURE:
        raise ValueError(f"{label}: icon is not a PNG file (bad PNG signature): {shown!r}")
    if len(data) < 24:
        raise ValueError(f"{label}: icon is a truncated PNG (incomplete PNG header): {shown!r}")
    if data[12:16] != b"IHDR":
        raise ValueError(f"{label}: icon is not a PNG file (missing IHDR chunk): {shown!r}")
    width, height = struct.unpack(">II", data[16:24])
    if not width or not height:
        raise ValueError(f"{label}: PNG icon has invalid dimensions {width}x{height}: {shown!r}")
    return width, height


def validate_icon_path(value: object, base_dir: Path, label: str) -> Path:
    """Resolve and validate a descriptor ``icon`` value (relative to *base_dir*)."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string path to a PNG file: {value!r}")
    text = value.strip()
    if Path(text).suffix.lower() == ".svg":
        raise ValueError(
            f"{label}: SVG icons are not supported ({value!r}); supply a PNG file instead "
            "(a 32x32 PNG with a transparent background is recommended)")
    resolved = (base_dir / text).resolve()
    if not resolved.exists():
        raise ValueError(f"{label}: icon file not found: {value!r} (resolved to {resolved})")
    if not resolved.is_file():
        raise ValueError(f"{label}: icon path is not a file: {value!r} ({resolved})")
    size = resolved.stat().st_size
    if size == 0:
        raise ValueError(f"{label}: icon file is empty: {value!r} ({resolved})")
    if size > MAX_ICON_BYTES:
        raise ValueError(
            f"{label}: icon file is too large ({size} bytes); maximum is 1 MiB "
            f"({MAX_ICON_BYTES} bytes): {value!r}")
    with resolved.open("rb") as handle:
        header = handle.read(24)
    _header_dimensions(header, label, value)
    return resolved


def png_size(path: Path) -> tuple[int, int]:
    """The ``(width, height)`` declared in a PNG file's IHDR chunk."""
    with Path(path).open("rb") as handle:
        header = handle.read(24)
    return _header_dimensions(header, "icon", str(path))


def _fit_size(width: int, height: int, target: int) -> tuple[int, int]:
    """Largest size keeping the aspect ratio that fits a ``target`` square."""
    scale = target / max(width, height)
    fitted_w = min(target, max(1, round(width * scale)))
    fitted_h = min(target, max(1, round(height * scale)))
    return fitted_w, fitted_h


def _load_pillow() -> Any | None:
    try:
        from PIL import Image
    except ImportError:
        return None
    return Image


def _resize_with_pillow(image_mod: Any, source: Path, dest: Path, size: int, label: str) -> None:
    try:
        with image_mod.open(source) as image:
            rgba = image.convert("RGBA")
            fitted = _fit_size(rgba.width, rgba.height, size)
            resampling = getattr(image_mod, "Resampling", image_mod).LANCZOS
            resized = rgba.resize(fitted, resampling)
            canvas = image_mod.new("RGBA", (size, size), (0, 0, 0, 0))
            canvas.paste(resized, ((size - fitted[0]) // 2, (size - fitted[1]) // 2))
            canvas.save(dest, format="PNG")
    except (OSError, ValueError) as exc:
        raise ValueError(f"{label}: could not read PNG icon {source}: {exc}") from exc


def _write_scaled(source: Path, dest: Path, size: int, label: str) -> None:
    image_mod = _load_pillow()
    if image_mod is not None:
        _resize_with_pillow(image_mod, source, dest, size, label)
        return
    try:
        width, height, pixels = _decode_png_rgba(source.read_bytes())
    except (OSError, _UnsupportedPng) as exc:
        raise ValueError(
            f"{label}: cannot derive a {size}x{size} variant from {source} without Pillow "
            f"({exc}); install Pillow (pip install pillow) or supply an icon that is "
            f"already {size}x{size}") from exc
    dest.write_bytes(_encode_png_rgba(_resize_rgba(pixels, width, height, size), size, size))


def write_icon_variants(source: Path, targets: Iterable[tuple[int, Path]], *,
                        label: str = "icon") -> None:
    """Write *source* PNG at each ``(size, dest)`` in *targets*.

    A target whose size already matches the source PNG is a byte-for-byte
    copy; every other target is scaled (aspect preserved, centred on a
    transparent square).
    """
    source_dims = png_size(source)
    for size, dest in targets:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source_dims == (size, size):
            shutil.copyfile(source, dest)
        else:
            _write_scaled(source, dest, size, label)


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def _encode_png_rgba(pixels: bytes, width: int, height: int) -> bytes:
    stride = width * 4
    raw = b"".join(b"\x00" + pixels[y * stride:(y + 1) * stride] for y in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (PNG_SIGNATURE + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", zlib.compress(raw)) + _png_chunk(b"IEND", b""))


def _resize_rgba(pixels: bytes, width: int, height: int, target: int) -> bytes:
    fit_w, fit_h = _fit_size(width, height, target)
    origin_x, origin_y = (target - fit_w) // 2, (target - fit_h) // 2
    canvas = bytearray(target * target * 4)
    for y in range(fit_h):
        src_row = (y * height // fit_h) * width * 4
        dst_row = ((origin_y + y) * target + origin_x) * 4
        for x in range(fit_w):
            src = src_row + (x * width // fit_w) * 4
            dst = dst_row + x * 4
            canvas[dst:dst + 4] = pixels[src:src + 4]
    return bytes(canvas)


def _paeth(left: int, up: int, up_left: int) -> int:
    estimate = left + up - up_left
    dist_left, dist_up, dist_up_left = (abs(estimate - left), abs(estimate - up),
                                        abs(estimate - up_left))
    if dist_left <= dist_up and dist_left <= dist_up_left:
        return left
    return up if dist_up <= dist_up_left else up_left


def _reconstruct_row(row: bytes, prev: bytes, bpp: int, filter_type: int) -> bytes:
    if filter_type == 0:
        return bytes(row)
    out = bytearray(len(row))
    for i, value in enumerate(row):
        left = out[i - bpp] if i >= bpp else 0
        if filter_type == 1:
            predictor = left
        elif filter_type == 2:
            predictor = prev[i]
        elif filter_type == 3:
            predictor = (left + prev[i]) // 2
        elif filter_type == 4:
            predictor = _paeth(left, prev[i], prev[i - bpp] if i >= bpp else 0)
        else:
            raise _UnsupportedPng(f"unknown PNG filter type {filter_type}")
        out[i] = (value + predictor) & 0xFF
    return bytes(out)


def _unfilter(raw: bytes, width: int, height: int, bpp: int) -> bytes:
    stride = width * bpp
    prev = bytes(stride)
    out = bytearray()
    pos = 0
    for _ in range(height):
        row = _reconstruct_row(raw[pos + 1:pos + 1 + stride], prev, bpp, raw[pos])
        out.extend(row)
        prev = row
        pos += 1 + stride
    return bytes(out)


def _expand_pixels(raw: bytes, step: int, make: Any) -> bytes:
    out = bytearray()
    for offset in range(0, len(raw), step):
        out.extend(make(raw[offset:offset + step]))
    return bytes(out)


def _convert_to_rgba(raw: bytes, color_type: int, palette: bytes, transparency: bytes) -> bytes:
    if color_type == 6:
        return raw
    if color_type == 2:
        return _expand_pixels(raw, 3, lambda px: px + b"\xff")
    if color_type == 0:
        return _expand_pixels(raw, 1, lambda px: bytes((px[0], px[0], px[0], 255)))
    if color_type == 4:
        return _expand_pixels(raw, 2, lambda px: bytes((px[0], px[0], px[0], px[1])))
    if color_type == 3:
        return _expand_pixels(raw, 1, lambda px: _palette_pixel(px[0], palette, transparency))
    raise _UnsupportedPng(f"unsupported PNG colour type {color_type}")


def _palette_pixel(index: int, palette: bytes, transparency: bytes) -> bytes:
    base = index * 3
    if base + 2 >= len(palette):
        raise _UnsupportedPng(f"palette index {index} has no PLTE entry")
    alpha = transparency[index] if index < len(transparency) else 255
    return palette[base:base + 3] + bytes([alpha])


def _png_chunks(data: bytes) -> Iterable[tuple[bytes, bytes]]:
    if data[:len(PNG_SIGNATURE)] != PNG_SIGNATURE:
        raise _UnsupportedPng("bad PNG signature")
    offset = len(PNG_SIGNATURE)
    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        kind = data[offset + 4:offset + 8]
        end = offset + 8 + length
        if end + 4 > len(data):
            raise _UnsupportedPng("truncated PNG chunk")
        yield kind, data[offset + 8:end]
        offset = end + 4


def _decode_png_rgba(data: bytes) -> tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced PNG to ``(width, height, RGBA bytes)``."""
    width = height = color_type = 0
    palette = transparency = b""
    compressed = bytearray()
    for kind, payload in _png_chunks(data):
        if kind == b"IHDR":
            width, height, color_type = _ihdr_fields(payload)
        elif kind == b"PLTE":
            palette = payload
        elif kind == b"tRNS":
            transparency = payload
        elif kind == b"IDAT":
            compressed.extend(payload)
    return _finish_decode(width, height, color_type, bytes(compressed), palette, transparency)


def _ihdr_fields(payload: bytes) -> tuple[int, int, int]:
    if len(payload) < 13:
        raise _UnsupportedPng("truncated PNG IHDR chunk")
    width, height = struct.unpack(">II", payload[:8])
    bit_depth, color_type, compression, filter_method, interlace = payload[8:13]
    if compression or filter_method:
        raise _UnsupportedPng("unsupported PNG compression/filter method")
    if interlace:
        raise _UnsupportedPng("interlaced PNGs are not supported by the built-in scaler")
    if bit_depth != 8:
        raise _UnsupportedPng(f"{bit_depth}-bit PNGs are not supported by the built-in scaler")
    if color_type not in _CHANNELS:
        raise _UnsupportedPng(f"unsupported PNG colour type {color_type}")
    if not width or not height:
        raise _UnsupportedPng("PNG has zero dimensions")
    return width, height, color_type


def _finish_decode(width: int, height: int, color_type: int, compressed: bytes,
                   palette: bytes, transparency: bytes) -> tuple[int, int, bytes]:
    if not width:
        raise _UnsupportedPng("missing PNG IHDR chunk")
    channels = _CHANNELS[color_type]
    if color_type == 3 and not palette:
        raise _UnsupportedPng("palette PNG has no PLTE chunk")
    expected = height * (1 + width * channels)
    try:
        raw = zlib.decompressobj().decompress(compressed, expected + 1)
    except zlib.error as exc:
        raise _UnsupportedPng(f"corrupt PNG image data ({exc})") from exc
    if len(raw) != expected:
        raise _UnsupportedPng("PNG image data has the wrong length (truncated or corrupt)")
    return width, height, _convert_to_rgba(_unfilter(raw, width, height, channels),
                                            color_type, palette, transparency)
