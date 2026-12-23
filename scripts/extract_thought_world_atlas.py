#!/usr/bin/env python3
"""Extract the AI-painted thought-world sprite atlas into Phaser-ready PNGs."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SPRITES = [
    ["diary", "board", "cave", "crates"],
    ["crystal", "farm", "flag", "flame"],
    ["flower", "mist", "ore", "person"],
    ["stone", "tent", "tree", "watchtower"],
    ["bridge", None, None, None],
]

AGGRESSIVE_SPILL_KEYS = {"board", "bridge", "person"}


def is_chroma_key(r: int, g: int, b: int) -> bool:
    return r > 210 and b > 190 and g < 120 and (min(r, b) - g) > 110


def is_soft_key_fringe(r: int, g: int, b: int) -> bool:
    return r > 185 and b > 170 and g < 100 and (min(r, b) - g) > 70


def is_background_candidate(r: int, g: int, b: int) -> bool:
    if is_chroma_key(r, g, b) or is_soft_key_fringe(r, g, b):
        return True
    soft_magenta = r > 170 and b > 140 and g < 190 and (min(r, b) - g) > 22
    pale_grid = r > 225 and g > 210 and b > 225
    return soft_magenta or pale_grid


def remove_chroma_key(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if is_chroma_key(r, g, b) or is_soft_key_fringe(r, g, b):
                pixels[x, y] = (r, g, b, 0)

    stack = []
    for x in range(width):
        stack.append((x, 0))
        stack.append((x, height - 1))
    for y in range(height):
        stack.append((0, y))
        stack.append((width - 1, y))

    seen: set[tuple[int, int]] = set()
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= width or y >= height or (x, y) in seen:
            continue
        seen.add((x, y))
        r, g, b, a = pixels[x, y]
        if a == 0 or is_background_candidate(r, g, b):
            pixels[x, y] = (r, g, b, 0)
            stack.extend(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))

    return rgba


def remove_stray_components(image: Image.Image) -> Image.Image:
    width, height = image.size
    pixels = image.load()
    seen: set[tuple[int, int]] = set()
    components: list[tuple[int, tuple[int, int, int, int], list[tuple[int, int]]]] = []

    for start_y in range(height):
        for start_x in range(width):
            if (start_x, start_y) in seen:
                continue
            seen.add((start_x, start_y))
            if pixels[start_x, start_y][3] == 0:
                continue

            stack = [(start_x, start_y)]
            points: list[tuple[int, int]] = []
            min_x = max_x = start_x
            min_y = max_y = start_y
            while stack:
                x, y = stack.pop()
                points.append((x, y))
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if nx < 0 or ny < 0 or nx >= width or ny >= height or (nx, ny) in seen:
                        continue
                    seen.add((nx, ny))
                    if pixels[nx, ny][3] > 0:
                        stack.append((nx, ny))
            components.append((len(points), (min_x, min_y, max_x, max_y), points))

    if not components:
        return image

    largest = max(components, key=lambda item: item[0])
    _, largest_bbox, _ = largest
    lx0, ly0, lx1, ly1 = largest_bbox

    for count, bbox, points in components:
        if bbox == largest_bbox:
            continue
        x0, y0, x1, y1 = bbox
        horizontal_gap = max(lx0 - x1, x0 - lx1, 0)
        vertical_gap = max(ly0 - y1, y0 - ly1, 0)
        close_to_main = horizontal_gap <= 46 and vertical_gap <= 46
        if count < 36 or not close_to_main:
            for x, y in points:
                r, g, b, _ = pixels[x, y]
                pixels[x, y] = (r, g, b, 0)

    return image


def clean_key_spill(image: Image.Image, name: str) -> Image.Image:
    pixels = image.load()
    aggressive = name in AGGRESSIVE_SPILL_KEYS
    for y in range(image.height):
        for x in range(image.width):
            r, g, b, a = pixels[x, y]
            magenta_like = r > 105 and b > 105 and g < 95 and (min(r, b) - g) > 28
            if magenta_like and (a < 22 or aggressive):
                pixels[x, y] = (r, g, b, 0)
    return image


def trim_to_content(image: Image.Image) -> Image.Image:
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if not bbox:
        return image
    left, top, right, bottom = bbox
    pad = 8
    return image.crop((
        max(0, left - pad),
        max(0, top - pad),
        min(image.width, right + pad),
        min(image.height, bottom + pad),
    ))


def fit_to_sprite(image: Image.Image, size: int = 128) -> Image.Image:
    content = trim_to_content(image)
    target = size - 10
    scale = min(target / content.width, target / content.height, 1.0)
    new_size = (max(1, round(content.width * scale)), max(1, round(content.height * scale)))
    resample = Image.Resampling.LANCZOS
    content = content.resize(new_size, resample)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    x = (size - content.width) // 2
    baseline = size - 6
    y = max(0, baseline - content.height)
    canvas.alpha_composite(content, (x, y))
    return canvas


def make_checker(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], tile: int = 8) -> None:
    left, top, right, bottom = box
    for y in range(top, bottom, tile):
        for x in range(left, right, tile):
            fill = (226, 226, 226) if ((x // tile + y // tile) % 2 == 0) else (202, 202, 202)
            draw.rectangle((x, y, min(x + tile, right), min(y + tile, bottom)), fill=fill)


def write_preview(sprites: dict[str, Image.Image], output_path: Path) -> None:
    cell = 170
    label_h = 24
    sheet = Image.new("RGBA", (cell * 4, (cell + label_h) * 5), (244, 238, 224, 255))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for row_index, row in enumerate(SPRITES):
        for col_index, name in enumerate(row):
            if not name:
                continue
            x = col_index * cell
            y = row_index * (cell + label_h)
            make_checker(draw, (x + 18, y + 8, x + 152, y + 142))
            sheet.alpha_composite(sprites[name], (x + 21, y + 11))
            draw.rectangle((x + 18, y + 8, x + 152, y + 142), outline=(80, 70, 55), width=1)
            draw.text((x + 18, y + 148), name, fill=(32, 24, 18), font=font)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(output_path)


def extract(atlas_path: Path, out_dir: Path, preview_path: Path | None) -> None:
    atlas = Image.open(atlas_path).convert("RGB")
    cell_w = atlas.width / 4
    cell_h = atlas.height / 5
    out_dir.mkdir(parents=True, exist_ok=True)

    extracted: dict[str, Image.Image] = {}
    for row_index, row in enumerate(SPRITES):
        for col_index, name in enumerate(row):
            if not name:
                continue
            margin = 4
            left = round(col_index * cell_w) + margin
            top = round(row_index * cell_h) + margin
            right = round((col_index + 1) * cell_w) - margin
            bottom = round((row_index + 1) * cell_h) - margin
            cell = atlas.crop((left, top, right, bottom))
            clean = clean_key_spill(remove_stray_components(remove_chroma_key(cell)), name)
            sprite = fit_to_sprite(clean)
            sprite.save(out_dir / f"{name}.png")
            extracted[name] = sprite

    if preview_path:
        write_preview(extracted, preview_path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("atlas", type=Path)
    parser.add_argument("--out-dir", type=Path, default=Path("assets/thought_world"))
    parser.add_argument("--preview", type=Path)
    args = parser.parse_args()
    extract(args.atlas, args.out_dir, args.preview)


if __name__ == "__main__":
    main()
