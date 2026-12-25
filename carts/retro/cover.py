#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Write carts/retro/cover.png: a game cartridge that says RETRO, drawn here.

    python3 carts/retro/cover.py

The cover is the cart's picture in a console's list (moy-spec SPEC.md 3.6):
128x128, indexed. The cartridge is nobody's: a dark case with a ridged grip,
a label with four stripes and a sun, and a row of gold contacts. No console,
no logo and no game is in it. Standard library only; the same picture on
every run.
"""

import os
import struct
import zlib

SIZE = 128
LETTERS = {"R": ["####.", "#...#", "####.", "#..#.", "#...#"],
           "E": ["#####", "#....", "####.", "#....", "#####"],
           "T": ["#####", "..#..", "..#..", "..#..", "..#.."],
           "O": [".###.", "#...#", "#...#", "#...#", ".###."]}
GROUND, DOT = (27, 26, 54), (38, 37, 74)
EDGE, CASE, LIGHT, DARK = (12, 11, 26), (84, 88, 120), (128, 133, 170), (58, 60, 88)
LABEL, INK = (250, 238, 210), (40, 30, 62)
STRIPES = ((232, 72, 72), (244, 150, 58), (248, 208, 84), (72, 176, 160))
GOLD, GOLD_DARK = (240, 196, 84), (176, 128, 44)


def picture():
    px = [[DOT if x % 8 == y % 8 == 3 else GROUND for x in range(SIZE)] for y in range(SIZE)]

    def box(x0, y0, x1, y1, c):
        for y in range(y0, y1):
            for x in range(x0, x1):
                px[y][x] = c

    box(20, 12, 108, 108, EDGE)             # the case, its corners cut
    box(22, 14, 106, 106, CASE)
    for x in (20, 21, 106, 107):
        for y in (12, 13):
            px[y][x] = GROUND
    box(22, 14, 106, 16, LIGHT)
    box(22, 14, 24, 106, LIGHT)
    box(104, 16, 106, 106, DARK)
    for y in range(20, 32, 4):              # the grip
        box(34, y, 94, y + 2, DARK)
    box(34, 106, 94, 118, EDGE)             # the contacts
    for x in range(37, 91, 6):
        box(x, 106, x + 4, 116, GOLD)
        box(x + 3, 106, x + 4, 116, GOLD_DARK)
    box(28, 36, 100, 98, EDGE)              # the label
    box(29, 37, 99, 97, LABEL)
    for i, c in enumerate(STRIPES):
        box(29, 77 + 4 * i, 99, 81 + 4 * i, c)
    for y in range(58, 77):                 # the sun on the stripes
        for x in range(45, 83):
            if (2 * x - 127) ** 2 + (2 * y - 153) ** 2 <= 36 ** 2 and (y < 70 or y % 3):
                px[y][x] = STRIPES[0] if y > 67 else STRIPES[1]
    x0 = 64 - (4 * 13 + 10) // 2            # five letters of 10 pixels, 3 apart
    for i, ch in enumerate("RETRO"):
        for gy, row in enumerate(LETTERS[ch]):
            for gx, bit in enumerate(row):
                if bit == "#":
                    x = x0 + i * 13 + gx * 2
                    box(x, 41 + gy * 3, x + 2, 44 + gy * 3, INK)
    return px


def png(rows):
    palette = sorted({c for row in rows for c in row})
    raw = b"".join(b"\0" + bytes(palette.index(c) for c in row) for row in rows)

    def chunk(tag, body):
        return (struct.pack(">I", len(body)) + tag + body
                + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"".join(bytes(c) for c in palette))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cover.png"), "wb") as f:
        f.write(png(picture()))
