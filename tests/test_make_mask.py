"""Offline tests for scripts/make_mask.py (no API call)."""

import pathlib
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import make_mask  # noqa: E402


def decode_rgb_png(data: bytes) -> tuple[int, int, list[bytes]]:
    """Minimal decoder for the 8-bit RGB, unfiltered PNGs a mask must be."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos, idat, header = 8, b"", None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        assert crc == zlib.crc32(tag + body) & 0xFFFFFFFF, f"bad CRC in {tag!r}"
        if tag == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat += body
        pos += 12 + length
    width, height, depth, color_type, _, _, interlace = header
    assert (depth, color_type, interlace) == (8, 2, 0), "expected 8-bit RGB, non-interlaced"
    raw = zlib.decompress(idat)
    stride = 1 + width * 3
    rows = []
    for y in range(height):
        line = raw[y * stride:(y + 1) * stride]
        assert line[0] == 0, "expected unfiltered rows"
        rows.append(line[1:])
    return width, height, rows


def pixel(rows: list[bytes], x: int, y: int) -> bytes:
    return rows[y][x * 3:x * 3 + 3]


WHITE, BLACK = b"\xff\xff\xff", b"\x00\x00\x00"


class BuildMask(unittest.TestCase):
    def test_mask_has_the_requested_dimensions(self):
        width, height, rows = decode_rgb_png(make_mask.build_mask(40, 20, [(5, 5, 10, 4)]))
        self.assertEqual((width, height, len(rows)), (40, 20, 20))

    def test_rectangle_is_white_and_everything_else_black(self):
        _, _, rows = decode_rgb_png(make_mask.build_mask(40, 20, [(5, 6, 10, 4)]))
        # corners of the rectangle are inside; the pixels just past them are outside
        self.assertEqual(pixel(rows, 5, 6), WHITE)
        self.assertEqual(pixel(rows, 14, 9), WHITE)
        self.assertEqual(pixel(rows, 4, 6), BLACK)
        self.assertEqual(pixel(rows, 15, 9), BLACK)
        self.assertEqual(pixel(rows, 5, 5), BLACK)
        self.assertEqual(pixel(rows, 14, 10), BLACK)
        self.assertEqual(sum(row.count(b"\xff") for row in rows), 10 * 4 * 3)

    def test_rectangle_reaching_past_the_edge_is_clipped(self):
        _, _, rows = decode_rgb_png(make_mask.build_mask(10, 10, [(8, 8, 50, 50)]))
        self.assertEqual(sum(row.count(b"\xff") for row in rows), 2 * 2 * 3)

    def test_several_rectangles_are_all_painted(self):
        _, _, rows = decode_rgb_png(make_mask.build_mask(10, 10, [(0, 0, 1, 1), (9, 9, 1, 1)]))
        self.assertEqual(pixel(rows, 0, 0), WHITE)
        self.assertEqual(pixel(rows, 9, 9), WHITE)
        self.assertEqual(pixel(rows, 5, 5), BLACK)


class CommandLine(unittest.TestCase):
    def test_writes_the_mask_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "mask.png"
            make_mask.main(["--size", "64x32", "--rect", "10,10,20,10", "--out", str(out)])
            width, height, rows = decode_rgb_png(out.read_bytes())
            self.assertEqual((width, height), (64, 32))
            self.assertEqual(pixel(rows, 10, 10), WHITE)

    def test_all_black_mask_is_refused(self):
        # The API rejects a mask without a single editable pixel.
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "mask.png"
            with self.assertRaises(SystemExit) as cm:
                make_mask.main(["--size", "64x32", "--rect", "100,100,5,5", "--out", str(out)])
            self.assertIn("outside", str(cm.exception.code))
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
