"""Builds the departure module's graphics (shuttle, capsule, hornet nest,
hornet and moth animations, icons, technology picture).

Usage:
  python tools/make_departure.py [--skip-render] [--quick] [--only statics creatures icons]

1. Renders with Blender 5.2 (tools/render_departure.py) into tools/build/raw/.
2. Crops the static renders like tools/make_graphics.py does.
3. Packs each creature animation into a sheet: one row per direction
   (8, north first, clockwise), one column per frame, every frame cropped to
   the box shared by the whole animation.
4. Writes prototypes/sprites_departure.lua.
"""

import argparse
import glob
import os
import re
import subprocess

import numpy as np
from PIL import Image, ImageFilter

import make_graphics as mg

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw")
PX = 64
STATICS = ["wax-o-shuttle-silo", "wax-o-shuttle-capsule", "wax-o-hornet-nest"]
CREATURES = ["wax-o-hornet", "wax-o-moth"]
# render_departure.py points the creature camera 0.5 tile north of the entity
CREATURE_CENTRE_Y = -0.5
# flying heights in tiles (render_departure.py)
STATIC_CENTRE_Y = {"wax-o-shuttle-silo": -1.5, "wax-o-hornet-nest": -1.5}
FLIGHT_HEIGHT = {"wax-o-hornet": 0.85, "wax-o-moth": 1.0}


def shadow_alpha(img):
    a = np.asarray(img).astype(np.float32)
    alpha = np.where(a[..., 3] < 12, 0, a[..., 3] * 0.9)
    out = np.zeros_like(a)
    out[..., 3] = alpha
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def pack(folder, is_shadow):
    """Sheet of one creature animation pass; returns (sheet, spec)."""
    found = {}
    for path in glob.glob(os.path.join(folder, "d*_f*.png")):
        m = re.match(r"d(\d+)_f(\d+)\.png", os.path.basename(path))
        img = Image.open(path).convert("RGBA")
        found[(int(m[1]), int(m[2]))] = shadow_alpha(img) if is_shadow else img
    directions = max(d for d, _ in found) + 1
    frames = max(f for _, f in found) + 1
    size = next(iter(found.values())).size
    box = None
    for img in found.values():
        bb = img.getchannel("A").point(lambda a: 255 if a > 3 else 0).getbbox()
        if bb:
            box = bb if box is None else (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    x0, y0, x1, y1 = box
    x0, y0 = max(0, x0 - 1), max(0, y0 - 1)
    x1, y1 = min(size[0], x1 + 1), min(size[1], y1 + 1)
    if (x1 - x0) % 2:
        x1 = x1 + 1 if x1 < size[0] else x1 - 1
    if (y1 - y0) % 2:
        y1 = y1 + 1 if y1 < size[1] else y1 - 1
    w, h = x1 - x0, y1 - y0
    sheet = Image.new("RGBA", (w * frames, h * directions), (0, 0, 0, 0))
    for (d, f), img in found.items():
        sheet.alpha_composite(img.crop((x0, y0, x1, y1)), (f * w, d * h))
    spec = {
        "width": w, "height": h, "frame_count": frames, "line_length": frames, "direction_count": directions,
        "shift": [round(((x0 + x1) / 2 - size[0] / 2) / PX, 4),
                  round(((y0 + y1) / 2 - size[1] / 2) / PX + CREATURE_CENTRE_Y, 4)],
    }
    return sheet, spec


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
                        os.path.join(HERE, "render_departure.py"), "--", *(args.only or []), *extra], check=True)

    specs = {}
    for name in STATICS:
        images, specs[name] = mg.crop_passes(name)
        # canvases centred north of the entity (render_departure.py job_statics)
        specs[name]["shift"][1] = round(specs[name]["shift"][1] + STATIC_CENTRE_Y.get(name, 0), 4)
        mg.save(images["color"], f"entity/{name}/{name}.png")
        mg.save(images["shadow"], f"entity/{name}/{name}-shadow.png")
        mg.save(images.get("glow") or Image.new("RGBA", images["color"].size), f"entity/{name}/{name}-glow.png")

    for name in CREATURES:
        specs[name] = {}
        for animation in ("fly", "attack", "die"):
            specs[name][animation] = {}
            folder = os.path.join(RAW, name, animation, "color")
            if not os.path.isdir(folder):
                continue
            sheet, spec = pack(folder, False)
            mg.save(sheet, f"entity/{name}/{animation}.png")
            specs[name][animation]["color"] = spec
            if animation == "die":
                continue  # the falling body lands on its own shadow
            # flying: the shadow is the silhouette, softened, cast on the
            # ground below and to the right (sun from the top left)
            alpha = sheet.getchannel("A").filter(ImageFilter.GaussianBlur(2))
            shadow = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
            shadow.putalpha(alpha.point(lambda a: int(a * 0.5)))
            mg.save(shadow, f"entity/{name}/{animation}-shadow.png")
            h = FLIGHT_HEIGHT[name]
            shadow_spec = dict(spec)
            shadow_spec["shift"] = [round(spec["shift"][0] + 0.9 * h, 4), round(spec["shift"][1] + 1.3 * h, 4)]
            specs[name][animation]["shadow"] = shadow_spec

    for file in glob.glob(os.path.join(RAW, "icons", "*.png")):
        icon_name = os.path.basename(file)[:-4]
        if icon_name in STATICS + CREATURES + ["wax-o-shuttle-hull", "wax-o-shuttle-fuel", "wax-o-shuttle-guidance"]:
            mg.save(mg.shrink(mg.fit_square(Image.open(file).convert("RGBA")), 64), f"icons/{icon_name}.png")
    tech = os.path.join(RAW, "technology", "wax-o-shuttle.png")
    if os.path.exists(tech):
        mg.save(mg.shrink(mg.fit_square(Image.open(tech).convert("RGBA")), 256), "technology/wax-o-shuttle.png")

    lines = ["-- Generated by tools/make_departure.py: sprite sizes (px, high resolution) and shifts (tiles).",
             "-- Creatures: {animation = {color = sheet, shadow = sheet}}, 8 directions (north first, clockwise).",
             "return " + lua_value(specs)]
    with open(os.path.join(REPO, "prototypes", "sprites_departure.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("departure graphics written")


if __name__ == "__main__":
    main()
