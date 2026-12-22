"""Builds the graphics of Magneta's buildings and the two Duo Relays, and
prototypes/sprites_magneta_buildings.lua.

Usage:
  python tools/make_magneta_buildings.py [--skip-render] [--fast] [--only names...] [--jobs sprites icons beauty]

Renders tools/render_magneta_buildings.py with Blender, then crops every pass
of a building to one common box (so all layers share the same shift) into
graphics/entity/<name>/:
  <name>.png, <name>-shadow.png, <name>-glow.png    static layers (frame 0)
  <name>-animation.png                               colour frames (moving parts), 8 per row
  <name>-glow-animation.png                          glow frames (arcs, molten metal), 8 per row
64 px icons go to graphics/icons/<name>.png, 1024 px beauty shots to
docs/images/building-<name>.png. Sprite keys in the Lua file are the file
names without .png; animation keys also carry frame_count and line_length.
"""

import argparse
import os
import subprocess

import numpy as np
from PIL import Image

import make_graphics as mg

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "magneta_buildings")
LINE = 8
# buildings whose icon is also the picture of the research that unlocks them
TECH_ICONS = {"magneta-big-field-coil"}

NAMES = ["magneta-field-coil", "magneta-big-field-coil", "magneta-induction-furnace", "magneta-magnetic-separator",
         "magneta-coil-winder", "magneta-magnetizer", "magneta-ferrofluid-basin", "wax-o-twin-relay-magneta", "wax-o-twin-relay-wax-o"]


def load(path):
    return Image.open(path).convert("RGBA") if os.path.exists(path) else None


def frames(folder, prefix):
    out = []
    i = 0
    while os.path.exists(os.path.join(folder, "%s-%02d.png" % (prefix, i))):
        out.append(load(os.path.join(folder, "%s-%02d.png" % (prefix, i))))
        i += 1
    return out


def clean_shadow(img):
    a = np.asarray(img).astype(np.float32)
    alpha = np.where(a[..., 3] < 12, 0, a[..., 3]) * 0.9
    out = np.zeros_like(a)
    out[..., 3] = alpha
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def clean_glow(img):
    """Glow drawn additively by Factorio: keep the colour, boost faint halos a little."""
    g = np.asarray(img).astype(np.float32) / 255
    g[..., 3] = np.clip(g[..., 3] * 0.85, 0, 1)
    g[..., :3] = np.clip(g[..., :3] * 1.05, 0, 1)
    g[g[..., 3] < 0.02] = 0
    return Image.fromarray((g * 255 + 0.5).astype(np.uint8), "RGBA")


def union_box(images, size):
    box = None
    for img in images:
        bb = img.getchannel("A").point(lambda a: 255 if a > 3 else 0).getbbox()
        if bb:
            box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - 2), max(0, y0 - 2)
    x1, y1 = min(size[0], x1 + 2), min(size[1], y1 + 2)
    if (x1 - x0) % 2:
        x1 += 1 if x1 < size[0] else -1
    if (y1 - y0) % 2:
        y1 += 1 if y1 < size[1] else -1
    return x0, y0, x1, y1


def sheet(images):
    w, h = images[0].size
    rows = (len(images) + LINE - 1) // LINE
    out = Image.new("RGBA", (w * min(LINE, len(images)), h * rows), (0, 0, 0, 0))
    for i, img in enumerate(images):
        out.paste(img, ((i % LINE) * w, (i // LINE) * h))
    return out


def building(name):
    folder = os.path.join(RAW, name)
    colour, glow = load(os.path.join(folder, "color.png")), load(os.path.join(folder, "glow.png"))
    shadow = clean_shadow(load(os.path.join(folder, "shadow.png")))
    colour_frames, glow_frames = frames(folder, "color"), frames(folder, "glow")
    glow = clean_glow(glow)
    glow_frames = [clean_glow(g) for g in glow_frames]
    everything = [colour, shadow, glow] + colour_frames + glow_frames
    size = colour.size
    x0, y0, x1, y1 = union_box(everything, size)
    crop = lambda img: img.crop((x0, y0, x1, y1))  # noqa: E731
    spec = {"width": x1 - x0, "height": y1 - y0,
            "shift": [round(((x0 + x1) / 2 - size[0] / 2) / mg.PX_PER_TILE, 4),
                      round(((y0 + y1) / 2 - size[1] / 2) / mg.PX_PER_TILE, 4)]}
    specs = {name: dict(spec)}
    mg.save(crop(colour), f"entity/{name}/{name}.png")
    mg.save(crop(shadow), f"entity/{name}/{name}-shadow.png")
    mg.save(crop(glow), f"entity/{name}/{name}-glow.png")
    if colour_frames:
        mg.save(sheet([crop(f) for f in colour_frames]), f"entity/{name}/{name}-animation.png")
        specs[name + "-animation"] = dict(spec, frame_count=len(colour_frames), line_length=LINE)
    if glow_frames:
        mg.save(sheet([crop(f) for f in glow_frames]), f"entity/{name}/{name}-glow-animation.png")
        specs[name + "-glow-animation"] = dict(spec, frame_count=len(glow_frames), line_length=LINE)
    return specs


def lua_value(spec):
    parts = [f'width = {spec["width"]}', f'height = {spec["height"]}',
             f'shift = {{{spec["shift"][0]}, {spec["shift"][1]}}}']
    if "frame_count" in spec:
        parts += [f'frame_count = {spec["frame_count"]}', f'line_length = {spec["line_length"]}']
    return "{" + ", ".join(parts) + "}"


def write_lua(specs):
    path = os.path.join(REPO, "prototypes", "sprites_magneta_buildings.lua")
    old = {}
    if os.path.exists(path):  # keep entries of buildings not rebuilt this time
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line.startswith('["'):
                old[line[2:line.index('"]')]] = line
    lines = ["-- Generated by tools/make_magneta_buildings.py: sprite sizes (px, high resolution) and shifts (tiles).",
             "-- *-animation / *-glow-animation: sheets of frame_count frames, line_length per row, same box as the base.",
             "return {"]
    for key in sorted(set(old) | set(specs)):
        lines.append(f'  ["{key}"] = {lua_value(specs[key])},' if key in specs else "  " + old[key])
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def icons(names):
    for name in names:
        path = os.path.join(RAW, "icons", name + ".png")
        if os.path.exists(path):
            img = mg.fit_square(Image.open(path).convert("RGBA"))
            mg.save(mg.shrink(img, 64), f"icons/{name}.png")
            if name in TECH_ICONS:
                mg.save(mg.shrink(img, 256), f"technology/{name}.png")


def beauty(names):
    out = os.path.join(REPO, "docs", "images")
    os.makedirs(out, exist_ok=True)
    for name in names:
        path = os.path.join(RAW, "beauty", name + ".png")
        if os.path.exists(path):
            img = Image.open(path).convert("RGB")
            img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(
                os.path.join(out, f"building-{name}.png"), optimize=True)


def contact_sheet(names):
    """tools/build/magneta-buildings-contact-sheet.png: each building on dark sand, idle and working."""
    cells = []
    bg = (34, 32, 38, 255)
    for name in names:
        folder = os.path.join(REPO, "graphics", "entity", name)
        base = Image.open(os.path.join(folder, name + ".png")).convert("RGBA")
        shadow = Image.open(os.path.join(folder, name + "-shadow.png")).convert("RGBA")
        glow = Image.open(os.path.join(folder, name + "-glow.png")).convert("RGBA")
        for working in (False, True):
            cell = Image.new("RGBA", base.size, bg)
            cell.alpha_composite(shadow)
            cell.alpha_composite(base)
            if working:
                a = np.asarray(cell).astype(np.float32)
                g = np.asarray(glow).astype(np.float32)
                a[..., :3] = np.clip(a[..., :3] + g[..., :3] * (g[..., 3:] / 255), 0, 255)
                cell = Image.fromarray(a.astype(np.uint8), "RGBA")
            cells.append(cell)
    S = 420
    cols = 4
    rows = (len(cells) + cols - 1) // cols
    out = Image.new("RGB", (S * cols, S * rows), bg[:3])
    for i, cell in enumerate(cells):
        cell.thumbnail((S - 8, S - 8))
        out.paste(cell.convert("RGB"), ((i % cols) * S + (S - cell.width) // 2, (i // cols) * S + (S - cell.height) // 2))
    path = os.path.join(HERE, "build", "magneta-buildings-contact-sheet.png")
    out.save(path)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--jobs", nargs="*", default=["sprites", "icons", "beauty"])
    args = parser.parse_args()
    names = [n for n in NAMES if not args.only or n in args.only]
    if not args.skip_render:
        cmd = [mg.BLENDER, "--background", "--factory-startup", "--python",
               os.path.join(HERE, "render_magneta_buildings.py"), "--", *args.jobs]
        if args.fast:
            cmd.append("--fast")
        if args.only:
            cmd += ["--only", *args.only]
        subprocess.run(cmd, check=True)
    if "sprites" in args.jobs:
        specs = {}
        for name in names:
            if os.path.exists(os.path.join(RAW, name, "color.png")):
                specs.update(building(name))
        write_lua(specs)
        print("contact sheet:", contact_sheet([n for n in names if n in specs]))
    if "icons" in args.jobs:
        icons(names)
    if "beauty" in args.jobs:
        beauty(names)


if __name__ == "__main__":
    main()
