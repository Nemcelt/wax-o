"""Builds the wax logistics graphics (module "logistics").

Usage:
  python tools/make_logistics.py [--render] [--tiers soy,...]

--render first runs tools/render_logistics.py in Blender (long: belts are
16 frames x 12 rows per tier). Then:
- belts: one Factorio belt sheet per tier (2048 x 2560: 16 frames x 20 rows).
  Rows 1-12 are the renders; rows 13-20 (belt ends) are the matching straight
  row cut by the outline of Factorio's own belt ends, frame by frame.
- undergrounds: one structure sheet per tier (768 x 768: N E S W columns;
  rows out, in, out side-loading, in side-loading).
- splitters, inserter, poles, crate, lantern: cropped renders with shifts.
- pipes, pipes-to-ground and walls: Factorio's sprites gradient-mapped to
  copper and carnauba / pastel wax bricks (placeholders for rendered ones).
- icons and technology pictures.
Writes graphics/entity/wax-o-logistics/ and prototypes/sprites_logistics.lua.
"""

import argparse
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_graphics import fit_square, shrink, ramp  # noqa: E402

REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "logistics")
OUT = os.path.join(REPO, "graphics", "entity", "wax-o-logistics")
ICONS = os.path.join(REPO, "graphics", "icons")
TECH = os.path.join(REPO, "graphics", "technology")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
FACTORIO = r"C:\Program Files (x86)\Steam\steamapps\common\Factorio\data\base\graphics"
TIERS = ["ceresin", "soy", "beeswax", "carnauba", "paraffin"]
PX = 64

# belt end rows -> straight row they are cut from
END_ROWS = {13: 4, 14: 4, 15: 2, 16: 2, 17: 3, 18: 3, 19: 1, 20: 1}
# Factorio's pipe/wall sprites that keep their own look (fluid, overlays)
KEEP = ("fluid", "visualization", "disabled-visualization", "steam", "diode")

SPECS = {}


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


def opened(path):
    """A render; the shadow catcher's faint veil over the whole frame is dropped."""
    img = Image.open(path).convert("RGBA")
    if os.sep + "icons" + os.sep in path or "/icons/" in path:
        return img
    a = np.asarray(img).copy()
    a[..., 3] = np.where(a[..., 3] < 12, 0, a[..., 3])
    return Image.fromarray(a, "RGBA")


def crop_spec(name, images, canvas_px, margin=2):
    """Crops images (same canvas) to their common box; records size and shift."""
    box = None
    for img in images:
        bb = img.getchannel("A").point(lambda a: 255 if a > 6 else 0).getbbox()
        if bb:
            box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
    x1, y1 = min(canvas_px, x1 + margin), min(canvas_px, y1 + margin)
    SPECS[name] = {"width": x1 - x0, "height": y1 - y0,
                   "shift": (round(((x0 + x1) / 2 - canvas_px / 2) / PX, 4), round(((y0 + y1) / 2 - canvas_px / 2) / PX, 4))}
    return [img.crop((x0, y0, x1, y1)) for img in images]


def frames_side_by_side(frames):
    w, h = frames[0].size
    sheet = Image.new("RGBA", (w * len(frames), h))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * w, 0))
    return sheet


# ---------------------------------------------------------------- belts

def make_belts(tiers):
    vanilla = opened(os.path.join(FACTORIO, "entity", "transport-belt", "transport-belt.png"))
    for tier in tiers:
        folder = os.path.join(RAW, "belts", tier)
        if not os.path.isdir(folder):
            continue
        sheet = Image.new("RGBA", (16 * 128, 20 * 128))
        for row in range(1, 13):
            for f in range(16):
                sheet.alpha_composite(opened(os.path.join(folder, f"row{row:02d}", f"f{f:02d}.png")), (f * 128, (row - 1) * 128))
        for row, straight in END_ROWS.items():
            for f in range(16):
                mask = vanilla.crop((f * 128, (row - 1) * 128, (f + 1) * 128, row * 128)).getchannel("A")
                mask = mask.filter(ImageFilter.MaxFilter(5))
                src = opened(os.path.join(folder, f"row{straight:02d}", f"f{f:02d}.png"))
                a = np.asarray(src).copy()
                a[..., 3] = (a[..., 3].astype(np.float32) * (np.asarray(mask).astype(np.float32) / 255)).astype(np.uint8)
                sheet.alpha_composite(Image.fromarray(a, "RGBA"), (f * 128, (row - 1) * 128))
        save(sheet, os.path.join(OUT, "belts", f"wax-o-{tier}-belt.png"))


# ---------------------------------------------------------------- undergrounds and splitters

def make_undergrounds(tiers):
    opposite = {"N": "S", "S": "N", "E": "W", "W": "E"}
    for tier in tiers:
        folder = os.path.join(RAW, "undergrounds", tier)
        if not os.path.isdir(folder):
            continue
        sheet = Image.new("RGBA", (768, 768))
        # Factorio picks the column of both rows by the side the tunnel is on
        # (an output belt going north uses the S column), as in vanilla's sheet
        # where both rows match: the mouth always faces away from the tunnel.
        for col, d in enumerate("NESW"):
            img = opened(os.path.join(folder, f"mouth-{opposite[d]}.png"))
            for row in range(4):
                sheet.alpha_composite(img, (col * 192, row * 192))
        save(sheet, os.path.join(OUT, "undergrounds", f"wax-o-{tier}-belt-underground.png"))


def make_splitters(tiers):
    for tier in tiers:
        folder = os.path.join(RAW, "splitters", tier)
        if not os.path.isdir(folder):
            continue
        for d in "NESW":
            name = f"wax-o-{tier}-belt-splitter-{d}"
            img, = crop_spec(name, [opened(os.path.join(folder, f"{d}.png"))], 192)
            save(img, os.path.join(OUT, "splitters", name + ".png"))


# ---------------------------------------------------------------- inserter, poles, crate, lantern

def silhouette(img, alpha=0.55):
    a = np.asarray(img).copy()
    a[..., :3] = 0
    a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


def make_parts():
    folder = os.path.join(RAW, "inserter")
    if os.path.isdir(folder):
        plats = crop_spec("wax-o-wax-inserter-platform", [opened(os.path.join(folder, f"platform-{d}.png")) for d in "NESW"], 128)
        save(frames_side_by_side(plats), os.path.join(OUT, "inserter", "platform.png"))
        for part, canvas in (("hand-base", int(2.2 * PX)), ("hand-open", int(2.6 * PX)), ("hand-closed", int(2.6 * PX))):
            img, = crop_spec(f"wax-o-wax-inserter-{part}", [opened(os.path.join(folder, part + ".png"))], canvas)
            save(img, os.path.join(OUT, "inserter", part + ".png"))
            save(silhouette(img), os.path.join(OUT, "inserter", part + "-shadow.png"))
    for pole in ("candelabra-pole", "great-candelabra"):
        folder = os.path.join(RAW, "poles", pole)
        if os.path.isdir(folder):
            images = [opened(os.path.join(folder, f"dir{i}.png")) for i in range(4)]
            shadows = [opened(os.path.join(folder, f"dir{i}-shadow.png")) for i in range(4)]
            frames = crop_spec(f"wax-o-{pole}", images + shadows, 7 * PX)
            save(frames_side_by_side(frames[:4]), os.path.join(OUT, "poles", f"wax-o-{pole}.png"))
            save(frames_side_by_side([silhouette(f, 0.9) for f in frames[4:]]), os.path.join(OUT, "poles", f"wax-o-{pole}-shadow.png"))
    path = os.path.join(RAW, "crate", "crate.png")
    if os.path.exists(path):
        img, = crop_spec("wax-o-sealed-crate", [opened(path)], 2 * PX)
        save(img, os.path.join(OUT, "crate", "wax-o-sealed-crate.png"))
    folder = os.path.join(RAW, "lantern")
    if os.path.isdir(folder):
        off, on = crop_spec("wax-o-candle-lantern", [opened(os.path.join(folder, "off.png")), opened(os.path.join(folder, "on.png"))], 2 * PX)
        save(off, os.path.join(OUT, "lantern", "off.png"))
        # the lit layer: only what the flame adds, drawn as light
        a, b = np.asarray(off).astype(np.float32), np.asarray(on).astype(np.float32)
        glow = np.clip(b[..., :3] - a[..., :3], 0, 255)
        lum = glow.max(-1)
        light = np.zeros_like(b)
        light[..., 0], light[..., 1], light[..., 2] = 255, 190, 110
        light[..., 3] = np.clip(lum * 2.5, 0, 255)
        save(on, os.path.join(OUT, "lantern", "on.png"))
        save(Image.fromarray(light.astype(np.uint8), "RGBA"), os.path.join(OUT, "lantern", "light.png"))


# ---------------------------------------------------------------- recoloured Factorio sprites

def gradient(img, stops):
    a = np.asarray(img.convert("RGBA")).astype(np.float32) / 255
    lum = a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11
    mask = a[..., 3] > 0.3
    if not mask.any():
        return img.convert("RGBA")
    lo, hi = np.percentile(lum[mask], [2, 98])
    t = np.clip((lum - lo) / max(hi - lo, 1e-4), 0, 1)
    out = np.concatenate([ramp(t, stops), a[..., 3:]], axis=-1)
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")


COPPER_WAX = [(0.0, (36, 22, 12)), (0.35, (120, 66, 36)), (0.6, (196, 116, 70)), (0.8, (170, 190, 118)), (1.0, (232, 238, 200))]
WAX_BRICK = [(0.0, (70, 50, 52)), (0.3, (150, 112, 108)), (0.6, (214, 176, 164)), (0.85, (236, 214, 196)), (1.0, (250, 240, 228))]


def recolour_folder(name, stops):
    src = os.path.join(FACTORIO, "entity", name)
    for file in os.listdir(src):
        if not file.endswith(".png") or file.startswith(KEEP) or any(k in file for k in KEEP):
            continue
        save(gradient(Image.open(os.path.join(src, file)), stops), os.path.join(OUT, name, file))


def make_recoloured():
    for folder in ("pipe", "pipe-to-ground", "pipe-covers"):
        recolour_folder(folder, COPPER_WAX)
    recolour_folder("wall", WAX_BRICK)


# ---------------------------------------------------------------- icons

def make_icons():
    folder = os.path.join(RAW, "icons")
    if os.path.isdir(folder):
        for file in os.listdir(folder):
            img = fit_square(opened(os.path.join(folder, file)))
            save(shrink(img, 64), os.path.join(ICONS, file))
            if file == "wax-o-soy-belt.png":
                save(shrink(img, 256), os.path.join(TECH, "wax-o-wax-logistics.png"))
            for i, tier in enumerate(TIERS):
                if file == f"wax-o-{tier}-belt.png" and i:
                    save(shrink(img, 256), os.path.join(TECH, f"wax-o-wax-logistics-{i + 1}.png"))
    base_icons = os.path.join(FACTORIO, "icons")
    save(gradient(Image.open(os.path.join(base_icons, "inserter.png")).crop((0, 0, 64, 64)), COPPER_WAX), os.path.join(ICONS, "wax-o-wax-inserter.png"))
    save(gradient(Image.open(os.path.join(base_icons, "wall.png")).crop((0, 0, 64, 64)), WAX_BRICK), os.path.join(ICONS, "wax-o-wax-brick-wall.png"))
    crate = os.path.join(RAW, "crate", "crate.png")
    if os.path.exists(crate):
        save(shrink(fit_square(opened(crate)), 64), os.path.join(ICONS, "wax-o-sealed-crate.png"))


def write_specs():
    path = os.path.join(REPO, "prototypes", "sprites_logistics.lua")
    old = {}
    if os.path.exists(path):  # keep entries of parts not rebuilt this time
        import re
        for line in open(path, encoding="utf-8"):
            m = re.search(r'\["(.+?)"\] = \{width = (\d+), height = (\d+), shift = \{(.+?), (.+?)\}', line)
            if m:
                old[m[1]] = {"width": int(m[2]), "height": int(m[3]), "shift": (float(m[4]), float(m[5]))}
    old.update(SPECS)
    lines = ["-- Generated by tools/make_logistics.py: sprite sizes (px, high resolution) and shifts (tiles).", "return {"]
    for name, spec in sorted(old.items()):
        lines.append(f'  ["{name}"] = {{width = {spec["width"]}, height = {spec["height"]}, '
                     f'shift = {{{spec["shift"][0]}, {spec["shift"][1]}}}}},')
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--tiers", default=",".join(TIERS))
    args = parser.parse_args()
    tiers = args.tiers.split(",")
    if args.render:
        subprocess.run([BLENDER, "--background", "--factory-startup", "--python", os.path.join(HERE, "render_logistics.py"),
                        "--", "--tiers", ",".join(tiers)], check=True)
    make_belts(tiers)
    make_undergrounds(tiers)
    make_splitters(tiers)
    make_parts()
    make_recoloured()
    make_icons()
    write_specs()
    print("logistics graphics written to", OUT)


if __name__ == "__main__":
    main()
