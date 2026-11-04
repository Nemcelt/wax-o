"""Builds the graphics of Magneta's enemies (filing crawlers, colossus, nest).

Usage:
  python tools/make_magneta_enemies.py [--skip-render] [--quick] [--only crawler colossus statics icons]

1. Renders with Blender 5.2 (tools/render_magneta_enemies.py) into tools/build/raw/.
2. Crops the nest and its remains (color, shadow, violet glow).
3. Packs each creature animation into sheets: one row per direction (north
   first, clockwise), one column per frame, every frame cropped to the box
   shared by the whole animation. Sheets taller than MAX_SHEET px are split
   into several files (`files`, `lines_per_file`).
4. Writes prototypes/sprites_magneta_enemies.lua.
"""

import argparse
import glob
import os
import re
import subprocess

import numpy as np
from PIL import Image

import make_graphics as mg

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw")
PX = 64
MAX_SHEET = 4096
STATICS = {"magneta-filing-nest": -0.6, "magneta-filing-nest-remains": 0.0}  # canvas centre (render_magneta_enemies.py)
CREATURES = {"magneta-filing-crawler": -0.2, "magneta-filing-colossus": -0.45}
ICONS = ["magneta-filing-crawler", "magneta-filing-colossus", "magneta-filing-nest"]


def shadow_alpha(img):
    """Factorio draws shadows in its own colour: black, alpha = darkness."""
    a = np.asarray(img).astype(np.float32)
    out = np.zeros_like(a)
    out[..., 3] = np.where(a[..., 3] < 12, 0, a[..., 3] * 0.9)
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def even_box(box, size, pad):
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(size[0], x1 + pad), min(size[1], y1 + pad)
    if (x1 - x0) % 2:
        x1 = x1 + 1 if x1 < size[0] else x1 - 1
    if (y1 - y0) % 2:
        y1 = y1 + 1 if y1 < size[1] else y1 - 1
    return x0, y0, x1, y1


def union(images):
    box = None
    for img in images:
        bb = img.getchannel("A").point(lambda a: 255 if a > 3 else 0).getbbox()
        if bb:
            box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    return box


def crop_static(name, centre_y):
    """Color, shadow and glow of a static render, cropped to their common box.
    The glow keeps its violet (make_graphics.crop_passes turns glows into candlelight)."""
    folder = os.path.join(RAW, name)
    passes = {}
    for key in ("color", "shadow", "glow"):
        path = os.path.join(folder, key + ".png")
        if os.path.exists(path):
            passes[key] = Image.open(path).convert("RGBA")
    passes["shadow"] = shadow_alpha(passes["shadow"])
    size = passes["color"].size
    x0, y0, x1, y1 = even_box(union(passes.values()), size, 2)
    out = {key: img.crop((x0, y0, x1, y1)) for key, img in passes.items()}
    if "glow" in out:
        g = np.asarray(out["glow"]).astype(np.float32)
        g[..., 3] *= 0.8
        out["glow"] = Image.fromarray(g.astype(np.uint8), "RGBA")
    spec = {"width": x1 - x0, "height": y1 - y0,
            "shift": [round(((x0 + x1) / 2 - size[0] / 2) / PX, 4),
                      round(((y0 + y1) / 2 - size[1] / 2) / PX + centre_y, 4)]}
    return out, spec


def pack(folder, is_shadow, centre_y):
    """Sheets of one creature animation pass; returns (sheets, spec)."""
    found = {}
    for path in glob.glob(os.path.join(folder, "d*_f*.png")):
        m = re.match(r"d(\d+)_f(\d+)\.png", os.path.basename(path))
        img = Image.open(path).convert("RGBA")
        found[(int(m[1]), int(m[2]))] = shadow_alpha(img) if is_shadow else img
    directions = max(d for d, _ in found) + 1
    frames = max(f for _, f in found) + 1
    size = next(iter(found.values())).size
    x0, y0, x1, y1 = even_box(union(found.values()), size, 1)
    w, h = x1 - x0, y1 - y0
    per_file = max(1, min(directions, MAX_SHEET // h))
    sheets = []
    for start in range(0, directions, per_file):
        rows = min(per_file, directions - start)
        sheet = Image.new("RGBA", (w * frames, h * rows), (0, 0, 0, 0))
        for (d, f), img in found.items():
            if start <= d < start + rows:
                sheet.alpha_composite(img.crop((x0, y0, x1, y1)), (f * w, (d - start) * h))
        sheets.append(sheet)
    spec = {
        "width": w, "height": h, "frame_count": frames, "line_length": frames, "direction_count": directions,
        "files": len(sheets), "lines_per_file": per_file,
        "shift": [round(((x0 + x1) / 2 - size[0] / 2) / PX, 4),
                  round(((y0 + y1) / 2 - size[1] / 2) / PX + centre_y, 4)],
    }
    return sheets, spec


def lua_value(value, indent=""):
    if isinstance(value, dict):
        inner = indent + "  "

        def key_of(key):
            return key if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) else f'["{key}"]'
        parts = [f"{inner}{key_of(key)} = {lua_value(val, inner)}," for key, val in value.items()]
        return "{\n" + "\n".join(parts) + "\n" + indent + "}"
    if isinstance(value, (list, tuple)):
        return "{" + ", ".join(lua_value(v, indent) for v in value) + "}"
    if isinstance(value, str):
        return '"' + value + '"'
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    if not args.skip_render:
        extra = ["--quick"] if args.quick else []
        subprocess.run([mg.BLENDER, "--background", "--factory-startup", "--python",
                        os.path.join(HERE, "render_magneta_enemies.py"), "--", *(args.only or []), *extra], check=True)

    specs = {}
    for name, centre_y in STATICS.items():
        if not os.path.exists(os.path.join(RAW, name, "color.png")):
            continue
        images, specs[name] = crop_static(name, centre_y)
        mg.save(images["color"], f"entity/magneta-filing-nest/{name}.png")
        mg.save(images["shadow"], f"entity/magneta-filing-nest/{name}-shadow.png")
        if "glow" in images:
            mg.save(images["glow"], f"entity/magneta-filing-nest/{name}-glow.png")
            specs[name]["glow"] = True

    for name, centre_y in CREATURES.items():
        specs[name] = {}
        for animation in ("run", "attack", "die"):
            specs[name][animation] = {}
            for pass_name in ("color", "shadow"):
                folder = os.path.join(RAW, name, animation, pass_name)
                if not os.path.isdir(folder):
                    continue
                sheets, spec = pack(folder, pass_name == "shadow", centre_y)
                suffix = "-shadow" if pass_name == "shadow" else ""
                for i, sheet in enumerate(sheets, start=1):
                    mg.save(sheet, f"entity/{name}/{animation}{suffix}-{i}.png")
                specs[name][animation][pass_name] = spec
        if not any(specs[name].values()):
            del specs[name]

    for icon_name in ICONS:
        file = os.path.join(RAW, "icons", icon_name + ".png")
        if os.path.exists(file):
            mg.save(mg.shrink(mg.fit_square(Image.open(file).convert("RGBA")), 64), f"icons/{icon_name}.png")

    lines = ["-- Generated by tools/make_magneta_enemies.py: sprite sizes (px, high resolution) and shifts (tiles).",
             "-- Creatures: {animation = {color = sheet, shadow = sheet}}, directions north first, clockwise;",
             "-- each sheet is <animation>[-shadow]-<1..files>.png with lines_per_file directions per file.",
             "return " + lua_value(specs)]
    with open(os.path.join(REPO, "prototypes", "sprites_magneta_enemies.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("magneta enemies graphics written")


if __name__ == "__main__":
    main()
