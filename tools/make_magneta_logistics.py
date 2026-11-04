"""Builds the graphics of Magneta's basic logistics (module "magneta_logistics").

Usage:
  python tools/make_magneta_logistics.py [--render] [--fast] [--preview]

--render first runs tools/render_magneta_logistics.py in Blender (a few minutes).
Then crops the raw renders of tools/build/raw/magneta_logistics/ into
graphics/entity/magneta-logistics/:
  poles/<name>.png, poles/<name>-shadow.png      4 variants side by side (one crop for both)
  lamp/off.png, lamp/shadow.png, lamp/light.png  light = what the aurora adds when lit
  crates/<name>.png, crates/<name>-shadow.png
  inserter/platform.png (N E S W), hand-base|hand-open|hand-closed(-shadow).png,
    cropped around the canvas centre (Factorio draws them centred, unshifted)
  wall/: Factorio's stone wall gradient-mapped to basalt (placeholder for rendered walls)
64 px icons go to graphics/icons/, the technology picture to graphics/technology/.
Writes prototypes/sprites_magneta_logistics.lua: sizes, shifts and, for the
poles, the wire points measured by the render script.
--preview writes tools/build/magneta-logistics-preview.png (poles with their wire points).
"""

import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_graphics import fit_square, shrink, ramp  # noqa: E402

REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "magneta_logistics")
OUT = os.path.join(REPO, "graphics", "entity", "magneta-logistics")
ICONS = os.path.join(REPO, "graphics", "icons")
TECH = os.path.join(REPO, "graphics", "technology")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
FACTORIO = r"C:\Program Files (x86)\Steam\steamapps\common\Factorio\data\base\graphics"
PX = 64
POLES = {"magneta-coil-pylon": 8, "magneta-great-pylon": 9}
CRATES = ("magneta-shielded-crate", "magneta-shielded-chest")
TECH_ICON = ("magneta-electromagnetic-inserter", "magneta-logistics")
KEEP = ("diode",)  # Factorio's wall sprites that keep their own look

SPECS = {}


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


def opened(path):
    """A render; the shadow catcher's faint veil over the whole frame is dropped."""
    img = Image.open(path).convert("RGBA")
    a = np.asarray(img).copy()
    a[..., 3] = np.where(a[..., 3] < 12, 0, a[..., 3])
    return Image.fromarray(a, "RGBA")


def shadow_of(path):
    """Shadow-catcher pass -> a black shadow layer."""
    a = np.asarray(opened(path)).astype(np.float32)
    out = np.zeros_like(a)
    out[..., 3] = a[..., 3] * 0.9
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def crop_spec(name, images, canvas_px, margin=2):
    """Crops images (same canvas) to their common box, even-sized; records size and shift."""
    box = None
    for img in images:
        bb = img.getchannel("A").point(lambda a: 255 if a > 6 else 0).getbbox()
        if bb:
            box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - margin), max(0, y0 - margin)
    x1, y1 = min(canvas_px, x1 + margin), min(canvas_px, y1 + margin)
    if (x1 - x0) % 2:
        x1 += 1 if x1 < canvas_px else -1
    if (y1 - y0) % 2:
        y1 += 1 if y1 < canvas_px else -1
    SPECS[name] = {"width": x1 - x0, "height": y1 - y0,
                   "shift": (round(((x0 + x1) / 2 - canvas_px / 2) / PX, 4), round(((y0 + y1) / 2 - canvas_px / 2) / PX, 4))}
    return [img.crop((x0, y0, x1, y1)) for img in images]


def centred(name, img, margin=2):
    """Crop symmetric around the canvas centre (no shift)."""
    w, h = img.size
    bb = img.getchannel("A").point(lambda a: 255 if a > 6 else 0).getbbox()
    hx = max(w / 2 - bb[0], bb[2] - w / 2) + margin
    hy = max(h / 2 - bb[1], bb[3] - h / 2) + margin
    hx, hy = int(min(w / 2, hx)), int(min(h / 2, hy))
    SPECS[name] = {"width": 2 * hx, "height": 2 * hy, "shift": (0.0, 0.0)}
    return img.crop((w // 2 - hx, h // 2 - hy, w // 2 + hx, h // 2 + hy))


def side_by_side(frames):
    w, h = frames[0].size
    sheet = Image.new("RGBA", (w * len(frames), h))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * w, 0))
    return sheet


def silhouette(img, alpha=0.55):
    a = np.asarray(img).copy()
    a[..., :3] = 0
    a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
    return Image.fromarray(a, "RGBA")


# ---------------------------------------------------------------- rendered parts

def make_poles():
    for name, canvas in POLES.items():
        folder = os.path.join(RAW, "poles", name)
        if not os.path.isdir(folder):
            continue
        images = [opened(os.path.join(folder, f"dir{i}.png")) for i in range(4)]
        shadows = [shadow_of(os.path.join(folder, f"dir{i}-shadow.png")) for i in range(4)]
        frames = crop_spec(name, images + shadows, canvas * PX)
        save(side_by_side(frames[:4]), os.path.join(OUT, "poles", name + ".png"))
        save(side_by_side(frames[4:]), os.path.join(OUT, "poles", name + "-shadow.png"))
        with open(os.path.join(RAW, "poles", name + ".json"), encoding="utf-8") as f:
            SPECS[name]["wires"] = json.load(f)


def make_lamp():
    folder = os.path.join(RAW, "lamp")
    if not os.path.isdir(folder):
        return
    off, on = opened(os.path.join(folder, "off.png")), opened(os.path.join(folder, "on.png"))
    shadow = shadow_of(os.path.join(folder, "shadow.png"))
    off, on, shadow = crop_spec("magneta-aurora-lamp", [off, on, shadow], 3 * PX)
    save(off, os.path.join(OUT, "lamp", "off.png"))
    save(shadow, os.path.join(OUT, "lamp", "shadow.png"))
    # the lit layer: only what the aurora adds, in its own colours, drawn as light
    a, b = np.asarray(off).astype(np.float32), np.asarray(on).astype(np.float32)
    glow = np.clip(b[..., :3] - a[..., :3] * 0.6, 0, 255)
    lum = glow.max(-1)
    light = np.zeros_like(b)
    light[..., :3] = np.clip(glow / np.maximum(lum[..., None], 1) * 255, 0, 255)
    light[..., 3] = np.clip(lum * 1.6, 0, 255) * (b[..., 3] / 255)
    save(Image.fromarray(light.astype(np.uint8), "RGBA"), os.path.join(OUT, "lamp", "light.png"))


def make_crates():
    for name in CRATES:
        path = os.path.join(RAW, "crates", name + ".png")
        if not os.path.exists(path):
            continue
        img, shadow = crop_spec(name, [opened(path), shadow_of(os.path.join(RAW, "crates", name + "-shadow.png"))], 3 * PX)
        save(img, os.path.join(OUT, "crates", name + ".png"))
        save(shadow, os.path.join(OUT, "crates", name + "-shadow.png"))


def make_inserter():
    folder = os.path.join(RAW, "inserter")
    if not os.path.isdir(folder):
        return
    key = "magneta-electromagnetic-inserter"
    plats = crop_spec(key + "-platform", [opened(os.path.join(folder, f"platform-{d}.png")) for d in "NESW"], 2 * PX)
    save(side_by_side(plats), os.path.join(OUT, "inserter", "platform.png"))
    for part in ("hand-base", "hand-open", "hand-closed"):
        img = centred(f"{key}-{part}", opened(os.path.join(folder, part + ".png")))
        save(img, os.path.join(OUT, "inserter", part + ".png"))
        save(silhouette(img), os.path.join(OUT, "inserter", part + "-shadow.png"))


# ---------------------------------------------------------------- recoloured Factorio wall

BASALT = [(0.0, (10, 10, 13)), (0.35, (34, 33, 39)), (0.62, (64, 61, 72)), (0.85, (104, 98, 116)), (1.0, (160, 150, 182))]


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


def make_wall():
    src = os.path.join(FACTORIO, "entity", "wall")
    for file in os.listdir(src):
        if not file.endswith(".png") or any(k in file for k in KEEP):
            continue
        img = Image.open(os.path.join(src, file))
        out = img.convert("RGBA") if "shadow" in file else gradient(img, BASALT)
        save(out, os.path.join(OUT, "wall", file))


# ---------------------------------------------------------------- icons

def make_icons():
    folder = os.path.join(RAW, "icons")
    if not os.path.isdir(folder):
        return
    for file in os.listdir(folder):
        img = fit_square(Image.open(os.path.join(folder, file)).convert("RGBA"))
        save(shrink(img, 64), os.path.join(ICONS, file))
        if file == TECH_ICON[0] + ".png":
            save(shrink(img, 256), os.path.join(TECH, TECH_ICON[1] + ".png"))


def lua(value):
    if isinstance(value, dict):
        return "{" + ", ".join(f"{k} = {lua(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "{" + ", ".join(lua(v) for v in value) + "}"
    return repr(value)


def write_specs():
    path = os.path.join(REPO, "prototypes", "sprites_magneta_logistics.lua")
    lines = ["-- Generated by tools/make_magneta_logistics.py: sprite sizes (px, high resolution), shifts (tiles)",
             "-- and, for the poles, the wire points of the 4 variants (tiles from the entity centre).", "return {"]
    for name, spec in sorted(SPECS.items()):
        lines.append(f'  ["{name}"] = {lua(spec)},')
    lines.append("}")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def preview():
    """Poles with their wire points (copper orange, red, green; shadows as rings)."""
    tiles = []
    for name in POLES:
        spec = SPECS.get(name)
        if not spec:
            continue
        colour = Image.open(os.path.join(OUT, "poles", name + ".png"))
        shadow = Image.open(os.path.join(OUT, "poles", name + "-shadow.png"))
        w, h = spec["width"], spec["height"]
        for i, points in enumerate(spec["wires"]):
            tile = Image.new("RGBA", (w, h), (40, 38, 46, 255))
            tile.alpha_composite(shadow.crop((i * w, 0, (i + 1) * w, h)))
            tile.alpha_composite(colour.crop((i * w, 0, (i + 1) * w, h)))
            d = ImageDraw.Draw(tile)
            for kind, ring in (("wire", False), ("shadow", True)):
                for wire, col in (("copper", (255, 150, 60)), ("red", (255, 40, 40)), ("green", (40, 255, 80))):
                    x, y = points[kind][wire]
                    px = w / 2 + (x - spec["shift"][0]) * PX
                    py = h / 2 + (y - spec["shift"][1]) * PX
                    if ring:
                        d.ellipse((px - 4, py - 4, px + 4, py + 4), outline=col, width=2)
                    else:
                        d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=col)
            tiles.append(tile)
    if not tiles:
        return
    sheet = Image.new("RGBA", (sum(t.width for t in tiles), max(t.height for t in tiles)), (40, 38, 46, 255))
    x = 0
    for t in tiles:
        sheet.alpha_composite(t, (x, 0))
        x += t.width
    save(sheet, os.path.join(HERE, "build", "magneta-logistics-preview.png"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    if args.render:
        cmd = [BLENDER, "--background", "--factory-startup", "--python", os.path.join(HERE, "render_magneta_logistics.py"), "--"]
        if args.fast:
            cmd.append("--fast")
        subprocess.run(cmd, check=True)
    make_poles()
    make_lamp()
    make_crates()
    make_inserter()
    make_wall()
    make_icons()
    write_specs()
    if args.preview:
        preview()
    print("magneta logistics graphics written to", OUT)


if __name__ == "__main__":
    main()
