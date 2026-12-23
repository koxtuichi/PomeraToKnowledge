#!/usr/bin/env python3
"""
Generate pixel-art PNG assets for the thought world dashboard.

The sprites are intentionally plain transparent PNG files. They are designed
as placeholders for an Aseprite/Pixelorama/Tiled pipeline, so a hand-drawn
export can replace any file one-for-one without changing the Phaser code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, Tuple, Union

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "thought_world"
SIZE = 128
SCALE = 2


Color = Union[Tuple[int, int, int], Tuple[int, int, int, int]]


def _s(values):
    if isinstance(values, (tuple, list)) and values and isinstance(values[0], (tuple, list)):
        return [(int(x * SCALE), int(y * SCALE)) for x, y in values]
    return tuple(int(v * SCALE) for v in values)


def new_sprite() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def rect(draw: ImageDraw.ImageDraw, box, fill: Color, outline: Optional[Color] = None, width: int = 1) -> None:
    draw.rectangle(_s(box), fill=fill, outline=outline, width=width * SCALE if outline else 1)


def ellipse(draw: ImageDraw.ImageDraw, box, fill: Color, outline: Optional[Color] = None, width: int = 1) -> None:
    draw.ellipse(_s(box), fill=fill, outline=outline, width=width * SCALE if outline else 1)


def poly(draw: ImageDraw.ImageDraw, points, fill: Color, outline: Optional[Color] = None, width: int = 1) -> None:
    scaled = _s(points)
    draw.polygon(scaled, fill=fill)
    if outline:
        draw.line(scaled + [scaled[0]], fill=outline, width=width * SCALE)


def line(draw: ImageDraw.ImageDraw, points, fill: Color, width: int = 1) -> None:
    draw.line(_s(points), fill=fill, width=width * SCALE)


def shade(color: Color, delta: int) -> Color:
    r, g, b = color[:3]
    a = color[3] if len(color) == 4 else 255
    return (
        max(0, min(255, r + delta)),
        max(0, min(255, g + delta)),
        max(0, min(255, b + delta)),
        a,
    )


def shadow(draw: ImageDraw.ImageDraw, cx=32, cy=55, w=48, h=14) -> None:
    ellipse(draw, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), (16, 14, 12, 86))
    ellipse(draw, (cx - w / 3, cy - h / 3, cx + w / 2, cy + h / 3), (8, 8, 7, 46))


def iso(draw: ImageDraw.ImageDraw, cx, cy, w, h, top: Color, left: Color, right: Color, outline=(39, 29, 18)) -> None:
    top_pts = [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]
    poly(draw, top_pts, top, outline, 1)
    poly(draw, [(cx - w / 2, cy), (cx, cy + h / 2), (cx, cy + h / 2 + 6), (cx - w / 2, cy + 6)], left, outline, 1)
    poly(draw, [(cx + w / 2, cy), (cx, cy + h / 2), (cx, cy + h / 2 + 6), (cx + w / 2, cy + 6)], right, outline, 1)


def slab(draw: ImageDraw.ImageDraw, cx=32, cy=51, w=50, h=24, top=(143, 116, 65)) -> None:
    shadow(draw, cx, cy + 9, w, 13)
    iso(draw, cx, cy, w, h, top, shade(top, -46), shade(top, -28))


def roof_lines(draw: ImageDraw.ImageDraw, cx, cy, w=42, color=(225, 165, 83)) -> None:
    for i in range(4):
        offset = -w / 2 + 8 + i * 9
        line(draw, [(cx + offset, cy - 10 + i % 2), (cx + offset + 17, cy - 1 + i % 2)], color, 1)


def timber(draw: ImageDraw.ImageDraw, x, y, h=18, color=(64, 40, 23)) -> None:
    rect(draw, (x, y, x + 2, y + h), color)


def small_window(draw: ImageDraw.ImageDraw, x, y, warm=(245, 211, 139)) -> None:
    rect(draw, (x, y, x + 5, y + 5), warm, (47, 32, 18), 1)
    rect(draw, (x + 2, y, x + 3, y + 5), shade(warm, -35))


def crate(draw: ImageDraw.ImageDraw, x, y, w=9, h=8) -> None:
    rect(draw, (x, y, x + w, y + h), (137, 92, 43), (55, 35, 18), 1)
    line(draw, [(x + 1, y + 1), (x + w - 1, y + h - 1)], (215, 167, 92), 1)
    line(draw, [(x + w - 1, y + 1), (x + 1, y + h - 1)], (74, 47, 24), 1)


def barrel(draw: ImageDraw.ImageDraw, x, y) -> None:
    ellipse(draw, (x, y, x + 8, y + 10), (122, 75, 35), (52, 33, 18), 1)
    line(draw, [(x + 1, y + 3), (x + 7, y + 3)], (212, 164, 90), 1)
    line(draw, [(x + 1, y + 7), (x + 7, y + 7)], (71, 44, 24), 1)


def tree_shape(draw: ImageDraw.ImageDraw, x, y, scale=1.0) -> None:
    trunk_w = max(2, int(3 * scale))
    rect(draw, (x - trunk_w / 2, y - 11 * scale, x + trunk_w / 2, y + 4 * scale), (83, 52, 25))
    ellipse(draw, (x - 10 * scale, y - 26 * scale, x + 8 * scale, y - 10 * scale), (49, 91, 39), (22, 45, 22), 1)
    ellipse(draw, (x - 5 * scale, y - 31 * scale, x + 13 * scale, y - 14 * scale), (65, 111, 47), (22, 45, 22), 1)
    ellipse(draw, (x - 14 * scale, y - 20 * scale, x + 2 * scale, y - 6 * scale), (84, 134, 60))
    rect(draw, (x - 8 * scale, y - 27 * scale, x - 4 * scale, y - 23 * scale), (115, 160, 76))


def palisade(draw: ImageDraw.ImageDraw, cx=32, cy=58, width=46) -> None:
    line(draw, [(cx - width / 2, cy - 2), (cx - 6, cy + 8)], (210, 164, 91), 1)
    line(draw, [(cx + 6, cy + 8), (cx + width / 2, cy - 2)], (210, 164, 91), 1)
    for x, y in [(cx - 22, cy - 5), (cx - 12, cy), (cx + 12, cy), (cx + 22, cy - 5)]:
        poly(draw, [(x - 2, y + 2), (x, y - 2), (x + 2, y + 2), (x + 2, y + 11), (x - 2, y + 11)], (96, 57, 27), (48, 31, 18), 1)


def column(draw: ImageDraw.ImageDraw, x, y, h=18) -> None:
    rect(draw, (x - 3, y - h, x + 3, y), (213, 190, 138), (72, 56, 36), 1)
    rect(draw, (x - 5, y - h - 3, x + 5, y - h), (171, 139, 83), (72, 56, 36), 1)
    rect(draw, (x - 5, y, x + 5, y + 3), (149, 116, 69), (72, 56, 36), 1)
    rect(draw, (x - 1, y - h + 2, x + 1, y - 3), (239, 219, 166))


def awning(draw: ImageDraw.ImageDraw, x, y, w=32, colors=((183, 77, 43), (232, 201, 128))) -> None:
    poly(draw, [(x, y), (x + w, y), (x + w - 6, y + 9), (x + 5, y + 9)], colors[0], (55, 35, 19), 1)
    for i in range(4):
        stripe_x = x + 4 + i * 7
        poly(draw, [(stripe_x, y + 1), (stripe_x + 4, y + 1), (stripe_x + 2, y + 8), (stripe_x - 2, y + 8)], colors[i % 2])


def obelisk(draw: ImageDraw.ImageDraw, cx, cy, h=43, color=(190, 170, 116)) -> None:
    poly(draw, [(cx, cy - h), (cx + 8, cy - h + 14), (cx + 5, cy), (cx - 6, cy)], color, (65, 52, 34), 1)
    poly(draw, [(cx, cy - h), (cx - 8, cy - h + 14), (cx - 6, cy), (cx + 1, cy - 1)], shade(color, 24), (65, 52, 34), 1)
    rect(draw, (cx - 11, cy, cx + 11, cy + 5), shade(color, -48), (65, 52, 34), 1)
    rect(draw, (cx - 7, cy - h + 16, cx - 3, cy - h + 20), (118, 82, 39))


def palm_shape(draw: ImageDraw.ImageDraw, x, y, scale=1.0) -> None:
    rect(draw, (x - 2 * scale, y - 25 * scale, x + 2 * scale, y + 2 * scale), (109, 72, 34), (54, 36, 21), 1)
    for dx, dy in [(-15, -26), (-9, -32), (0, -35), (9, -32), (15, -25), (-5, -24), (6, -24)]:
        poly(draw, [
            (x, y - 26 * scale),
            (x + dx * scale, y + dy * scale),
            (x + (dx * 0.42) * scale, y + (dy + 6) * scale),
        ], (58, 110, 45), (25, 58, 25), 1)
    ellipse(draw, (x - 4 * scale, y - 31 * scale, x + 4 * scale, y - 23 * scale), (128, 82, 37), (54, 36, 21), 1)


def house_block(
    draw: ImageDraw.ImageDraw,
    cx=32,
    cy=49,
    body=(128, 90, 50),
    roof=(177, 87, 44),
    accent=(240, 203, 121),
    height=24,
    w=40,
) -> None:
    slab(draw, cx, cy + 9, w + 8, 21, (145, 117, 74))
    wall_y = cy - height / 2
    poly(draw, [(cx - w / 2, wall_y + 9), (cx, wall_y + 18), (cx, cy + 17), (cx - w / 2, cy + 8)], body, (43, 29, 17), 1)
    poly(draw, [(cx + w / 2, wall_y + 9), (cx, wall_y + 18), (cx, cy + 17), (cx + w / 2, cy + 8)], shade(body, -35), (43, 29, 17), 1)
    poly(draw, [(cx, wall_y - 11), (cx + w / 2 + 7, wall_y + 8), (cx, wall_y + 26), (cx - w / 2 - 7, wall_y + 8)], roof, (40, 28, 18), 1)
    poly(draw, [(cx, wall_y + 26), (cx + w / 2 + 7, wall_y + 8), (cx + w / 2 + 2, wall_y + 19), (cx, wall_y + 32)], shade(roof, -48), (40, 28, 18), 1)
    roof_lines(draw, cx, wall_y + 7, w, shade(roof, 25))
    timber(draw, cx - 12, cy - 1, 17)
    timber(draw, cx + 13, cy, 15)
    rect(draw, (cx - 4, cy + 5, cx + 4, cy + 17), (45, 29, 18), (24, 16, 10), 1)
    small_window(draw, cx - 16, cy - 2, accent)
    small_window(draw, cx + 9, cy, accent)
    rect(draw, (cx + 10, wall_y - 16, cx + 15, wall_y - 5), (57, 38, 22), (30, 19, 11), 1)
    rect(draw, (cx + 12, wall_y - 21, cx + 14, wall_y - 16), (31, 22, 15))


def diary() -> Image.Image:
    img, d = new_sprite()
    house_block(d, 31, 43, (174, 139, 86), (176, 83, 42), (250, 222, 151), height=26, w=42)
    column(d, 20, 52, 14)
    column(d, 42, 52, 14)
    rect(d, (20, 39, 39, 51), (245, 221, 176), (73, 51, 30), 1)
    rect(d, (29, 39, 31, 51), (163, 118, 63))
    line(d, [(23, 43), (28, 43)], (83, 60, 38), 1)
    line(d, [(33, 43), (37, 43)], (83, 60, 38), 1)
    crate(d, 45, 48, 9, 8)
    barrel(d, 13, 49)
    palisade(d, 32, 59)
    tree_shape(d, 9, 55, 0.78)
    tree_shape(d, 57, 58, 0.68)
    return img


def cave() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 53, 54, 23, (99, 91, 74))
    poly(d, [(32, 5), (61, 53), (3, 54)], (82, 77, 67), (35, 29, 23), 1)
    poly(d, [(32, 5), (20, 47), (43, 49)], (121, 115, 96), (35, 29, 23), 1)
    poly(d, [(43, 22), (62, 54), (38, 49)], (55, 50, 43), (35, 29, 23), 1)
    ellipse(d, (19, 40, 45, 63), (18, 17, 15), (42, 34, 26), 1)
    ellipse(d, (24, 47, 39, 60), (39, 33, 27))
    rect(d, (14, 37, 17, 56), (87, 56, 28))
    rect(d, (47, 38, 50, 57), (87, 56, 28))
    line(d, [(14, 38), (50, 39)], (176, 128, 65), 2)
    for x, y in [(11, 55), (52, 56), (7, 49), (58, 48)]:
        ellipse(d, (x - 3, y - 2, x + 3, y + 3), (165, 157, 130), (65, 60, 50), 1)
    poly(d, [(8, 51), (4, 60), (16, 58)], (89, 125, 118), (31, 63, 61), 1)
    poly(d, [(54, 49), (61, 60), (47, 58)], (121, 169, 151), (31, 63, 61), 1)
    return img


def board() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 54, 52, 24, (154, 121, 65))
    rect(d, (16, 24, 48, 44), (120, 67, 31), (43, 30, 18), 1)
    rect(d, (19, 27, 45, 38), (217, 174, 95), (70, 45, 23), 1)
    line(d, [(22, 31), (42, 31)], (87, 61, 36), 1)
    line(d, [(22, 35), (34, 35)], (87, 61, 36), 1)
    rect(d, (19, 44, 24, 61), (77, 45, 24))
    rect(d, (40, 44, 45, 61), (77, 45, 24))
    awning(d, 10, 22, 44)
    crate(d, 8, 49, 9, 8)
    crate(d, 49, 48, 8, 8)
    barrel(d, 14, 54)
    palisade(d, 32, 60, 42)
    return img


def flame() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 56, 48, 20, (96, 75, 47))
    for x, y in [(16, 51), (24, 55), (39, 55), (47, 51), (31, 59)]:
        ellipse(d, (x - 4, y - 2, x + 4, y + 3), (74, 66, 55), (33, 27, 20), 1)
    line(d, [(19, 52), (44, 58)], (71, 43, 24), 3)
    line(d, [(45, 52), (20, 58)], (83, 50, 26), 3)
    poly(d, [(32, 13), (51, 56), (13, 56)], (150, 55, 47))
    poly(d, [(34, 24), (45, 56), (20, 56)], (233, 132, 43))
    poly(d, [(32, 32), (39, 56), (25, 56)], (255, 217, 91))
    poly(d, [(32, 43), (36, 56), (29, 56)], (255, 237, 166))
    ellipse(d, (9, 34, 55, 64), (226, 151, 63, 82))
    rect(d, (9, 44, 12, 58), (91, 55, 27))
    poly(d, [(6, 43), (18, 52), (6, 61)], (142, 68, 42), (56, 35, 20), 1)
    rect(d, (53, 45, 56, 58), (91, 55, 27))
    poly(d, [(58, 43), (46, 52), (58, 61)], (171, 87, 43), (56, 35, 20), 1)
    return img


def mist() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 53, 54, 24, (177, 155, 102))
    rect(d, (18, 30, 46, 50), (159, 132, 82), (65, 48, 29), 1)
    poly(d, [(32, 9), (51, 28), (32, 45), (13, 28)], (178, 75, 43), (50, 31, 18), 1)
    column(d, 22, 52, 20)
    column(d, 32, 54, 22)
    column(d, 42, 52, 20)
    rect(d, (28, 36, 36, 49), (48, 35, 23))
    for box, color in [
        ((6, 22, 58, 26), (210, 184, 126, 175)),
        ((4, 49, 50, 53), (236, 214, 166, 145)),
    ]:
        rect(d, box, color)
    poly(d, [(11, 50), (6, 60), (21, 58)], (74, 80, 75), (35, 40, 35), 1)
    poly(d, [(55, 50), (61, 60), (44, 58)], (88, 97, 90), (35, 40, 35), 1)
    return img


def crystal() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 55, 50, 20, (156, 131, 82))
    obelisk(d, 32, 55, 50, (201, 177, 113))
    obelisk(d, 17, 58, 30, (149, 131, 91))
    obelisk(d, 49, 58, 32, (174, 153, 103))
    ellipse(d, (21, 56, 44, 63), (226, 201, 118, 90))
    return img


def bridge() -> Image.Image:
    img, d = new_sprite()
    shadow(d, 32, 55, 58, 16)
    iso(d, 32, 41, 58, 26, (141, 98, 52), (90, 55, 30), (112, 70, 38), (53, 34, 20))
    for i, offset in enumerate([-19, -10, -1, 8, 17]):
        line(d, [(32 + offset, 28 + i % 2), (50 + offset, 37 + i % 2)], (213, 170, 96), 1)
    line(d, [(8, 36), (32, 25), (58, 37)], (70, 44, 26), 2)
    line(d, [(8, 46), (32, 34), (58, 46)], (70, 44, 26), 2)
    for x in [12, 25, 39, 53]:
        rect(d, (x, 33, x + 3, 47), (228, 190, 115), (58, 36, 21), 1)
    ellipse(d, (6, 51, 20, 57), (59, 93, 99, 130))
    ellipse(d, (44, 51, 59, 57), (59, 93, 99, 130))
    return img


def flower() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 51, 54, 25, (111, 139, 77))
    rect(d, (14, 34, 50, 48), (155, 113, 60), (68, 43, 22), 1)
    rect(d, (15, 42, 49, 49), (91, 141, 82))
    for i in range(7):
        x = 16 + i * 5
        y = 30 + (i % 2) * 3
        stem = (82, 120, 62)
        rect(d, (x + 1, y + 4, x + 2, y + 12), stem)
        ellipse(d, (x - 1, y, x + 5, y + 5), [(225, 199, 104), (210, 99, 109), (239, 221, 150)][i % 3])
    palisade(d, 32, 57, 48)
    barrel(d, 50, 53)
    return img


def person() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 57, 44, 18, (108, 127, 86))
    ellipse(d, (18, 42, 48, 54), (44, 33, 24, 90))
    rect(d, (27, 32, 36, 52), (117, 84, 57), (49, 32, 19), 1)
    rect(d, (24, 26, 40, 40), (73, 109, 134), (36, 52, 63), 1)
    ellipse(d, (26, 14, 39, 27), (237, 195, 139), (76, 49, 28), 1)
    rect(d, (24, 10, 40, 16), (78, 51, 30))
    rect(d, (27, 52, 30, 60), (43, 32, 21))
    rect(d, (36, 52, 39, 60), (43, 32, 21))
    line(d, [(25, 37), (15, 45)], (237, 195, 139), 2)
    line(d, [(40, 37), (48, 43)], (237, 195, 139), 2)
    crate(d, 11, 44, 9, 8)
    barrel(d, 45, 43)
    ellipse(d, (11, 53, 17, 59), (52, 37, 24))
    ellipse(d, (49, 52, 55, 58), (52, 37, 24))
    return img


def flag() -> Image.Image:
    img, d = new_sprite()
    house_block(d, 32, 51, (172, 132, 78), (153, 69, 48), (242, 209, 132), height=20, w=44)
    column(d, 17, 53, 16)
    column(d, 47, 53, 16)
    rect(d, (29, 7, 32, 51), (52, 39, 25), (28, 20, 13), 1)
    poly(d, [(32, 9), (58, 18), (32, 29)], (214, 170, 67), (94, 67, 27), 1)
    poly(d, [(32, 29), (52, 36), (32, 45)], (156, 63, 50), (94, 67, 27), 1)
    rect(d, (17, 49, 48, 54), (233, 196, 106), (73, 50, 25), 1)
    crate(d, 9, 52, 8, 8)
    barrel(d, 50, 53)
    return img


def stone() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 54, 54, 22, (134, 126, 100))
    column(d, 20, 52, 26)
    column(d, 32, 54, 30)
    column(d, 44, 52, 22)
    rect(d, (16, 53, 50, 59), (94, 84, 63), (45, 39, 28), 1)
    rect(d, (21, 22, 43, 28), (168, 147, 92), (63, 51, 32), 1)
    line(d, [(18, 34), (46, 34)], (92, 78, 53), 1)
    return img


def tree() -> Image.Image:
    img, d = new_sprite()
    shadow(d, 32, 58, 34, 10)
    palm_shape(d, 31, 61, 1.05)
    tree_shape(d, 16, 60, 0.72)
    palm_shape(d, 50, 64, 0.72)
    return img


def ore() -> Image.Image:
    img, d = new_sprite()
    shadow(d, 32, 57, 38, 10)
    slab(d, 32, 55, 38, 16, (92, 87, 75))
    for pts, color in [
        ([(27, 26), (17, 54), (35, 51)], (92, 122, 118)),
        ([(41, 31), (51, 56), (31, 52)], (133, 177, 160)),
        ([(34, 18), (46, 52), (24, 52)], (66, 109, 107)),
    ]:
        poly(d, pts, color, (24, 55, 53), 1)
    rect(d, (12, 55, 24, 60), (75, 70, 60))
    rect(d, (43, 54, 54, 60), (75, 70, 60))
    return img


def crates() -> Image.Image:
    img, d = new_sprite()
    shadow(d, 32, 58, 40, 10)
    crate(d, 20, 43, 13, 11)
    crate(d, 33, 39, 14, 12)
    crate(d, 30, 52, 12, 9)
    barrel(d, 15, 51)
    barrel(d, 47, 51)
    return img


def farm() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 53, 55, 24, (151, 111, 55))
    for offset in [-18, -9, 0, 9, 18]:
        line(d, [(32 + offset, 41), (50 + offset, 50)], (219, 181, 91), 1)
    for x, y in [(16, 47), (25, 51), (38, 47), (47, 52)]:
        rect(d, (x, y, x + 7, y + 4), (78, 111, 51))
    palisade(d, 32, 57, 48)
    return img


def tent() -> Image.Image:
    img, d = new_sprite()
    shadow(d, 32, 59, 45, 12)
    poly(d, [(32, 20), (56, 55), (8, 55)], (159, 76, 43), (53, 33, 19), 1)
    poly(d, [(32, 20), (56, 55), (32, 64)], (113, 55, 38), (53, 33, 19), 1)
    poly(d, [(32, 31), (39, 55), (25, 55)], (236, 195, 116), (78, 51, 28), 1)
    line(d, [(32, 20), (32, 64)], (63, 38, 21), 1)
    crate(d, 9, 53, 9, 7)
    barrel(d, 49, 53)
    return img


def watchtower() -> Image.Image:
    img, d = new_sprite()
    slab(d, 32, 56, 42, 20, (145, 132, 102))
    rect(d, (22, 22, 42, 55), (110, 98, 75), (43, 34, 24), 1)
    rect(d, (32, 22, 42, 55), (88, 78, 61))
    rect(d, (19, 14, 45, 22), (57, 40, 24), (32, 23, 15), 1)
    rect(d, (21, 10, 43, 14), (93, 63, 30))
    small_window(d, 25, 34, (229, 190, 116))
    small_window(d, 36, 34, (229, 190, 116))
    rect(d, (27, 51, 36, 61), (54, 39, 27))
    return img


SPRITES = {
    "diary": diary,
    "cave": cave,
    "board": board,
    "flame": flame,
    "mist": mist,
    "crystal": crystal,
    "bridge": bridge,
    "flower": flower,
    "person": person,
    "flag": flag,
    "stone": stone,
    "tree": tree,
    "ore": ore,
    "crates": crates,
    "farm": farm,
    "tent": tent,
    "watchtower": watchtower,
}


def write_manifest(names: list[str]) -> None:
    manifest = {
        "generatedBy": "scripts/generate_thought_world_pixel_assets.py",
        "format": "individual transparent PNG sprites",
        "tileSize": SIZE,
        "replaceableBy": "Aseprite, Pixelorama, LibreSprite, Tiled/LDtk exports",
        "artDirection": "isometric RTS dashboard placeholder assets",
        "sprites": {name: f"assets/thought_world/{name}.png" for name in names},
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, factory in SPRITES.items():
        factory().save(OUT_DIR / f"{name}.png")
    write_manifest(sorted(SPRITES))
    print(f"generated {len(SPRITES)} sprites in {OUT_DIR}")


if __name__ == "__main__":
    main()
