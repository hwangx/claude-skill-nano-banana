#!/usr/bin/env python3
"""Make a binary mask PNG for `generate.py --mask`: white rectangles (the area
to edit) on black (the area to keep).

    make_mask.py --size 1024x1024 --rect 300,250,420,500 --out mask.png

--size must equal the base image's pixel dimensions (check them with
`sips -g pixelWidth -g pixelHeight base.png` on macOS, or `file base.png`).
--rect is X,Y,WIDTH,HEIGHT in pixels from the top-left corner; repeat it for
several areas. Standard library only.
"""

from __future__ import annotations

import argparse
import pathlib
import struct
import sys
import zlib


def build_mask(width: int, height: int, rects: list[tuple[int, int, int, int]]) -> bytes:
    """Return an 8-bit RGB PNG: white inside the rectangles, black elsewhere."""
    black_row = bytes(width * 3)
    rows = []
    for y in range(height):
        row = bytearray(black_row)
        for rx, ry, rw, rh in rects:
            if ry <= y < ry + rh:
                x0, x1 = max(rx, 0), min(rx + rw, width)
                if x0 < x1:
                    row[x0 * 3:x1 * 3] = b"\xff" * ((x1 - x0) * 3)
        rows.append(b"\x00" + bytes(row))  # filter type 0 (none)

    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)  # 8-bit RGB, non-interlaced
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + chunk(b"IEND", b"")
    )


def parse_ints(text: str, count: int, sep: str, what: str) -> tuple[int, ...]:
    parts = text.lower().split(sep)
    if len(parts) != count or not all(p.strip().isdigit() for p in parts):
        sys.exit(f"ERROR: {what} must be {count} whole numbers separated by '{sep}', got {text!r}.")
    return tuple(int(p) for p in parts)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Make a binary mask PNG (white = edit, black = keep).")
    p.add_argument("--size", required=True, help="WIDTHxHEIGHT of the base image, e.g. 1024x1024.")
    p.add_argument("--rect", action="append", required=True, metavar="X,Y,W,H",
                   help="Area to edit, in pixels from the top-left corner. Repeatable.")
    p.add_argument("--out", required=True, help="Path of the mask PNG to write.")
    args = p.parse_args(argv)

    width, height = parse_ints(args.size, 2, "x", "--size")
    rects = [parse_ints(r, 4, ",", "--rect") for r in args.rect]
    if width < 1 or height < 1:
        sys.exit("ERROR: --size must be at least 1x1.")

    inside = any(
        min(rx + rw, width) > max(rx, 0) and min(ry + rh, height) > max(ry, 0)
        for rx, ry, rw, rh in rects
    )
    if not inside:
        sys.exit(f"ERROR: every --rect lies outside the {width}x{height} image; the mask would be all black.")

    out = pathlib.Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build_mask(width, height, rects))
    print(out.resolve())


if __name__ == "__main__":
    main()
