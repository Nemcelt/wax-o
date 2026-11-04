"""Builds the pictures of Waxo and Magneta seen from space.

Usage:
  python tools/make_planets.py [--render] [--only icons pair] [--samples N]

--render first runs Blender 5.2 on tools/render_planets.py (the jobs given by
--only, both by default) into tools/build/raw/planets/. Then:

1. Each render gets its atmosphere (a soft rim, bright on the day side,
   warm on Waxo, violet with green poles on Magneta), a bloom on the candle
   lights and the aurora, and the glow outside the disc becomes transparency.
2. Writes, for each planet (wax-o, magneta):
     graphics/planets/starmap-<planet>.png   512 px, the star map
     graphics/planets/choice-<planet>.png    256 px, the start choice window
     graphics/planets/<planet>.png            64 px, the icon
3. The beauty shot of both planets around their sun: docs/images/planet-pair.png
   (1600 x 900).
4. A contact sheet: tools/build/planets-sheet.png (old pictures, kept once in
   tools/build/planets-old/, next to the new ones, at every size).

Needs Pillow and numpy.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_graphics import BLENDER, REPO, save  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "planets")
BUILD = os.path.join(HERE, "build")
OLD = os.path.join(BUILD, "planets-old")
PLANETS = {"wax-o": "waxo", "magneta": "magneta"}
CROP = 1.27  # half side of the square pictures, in planet radii (room for the aurora)

# atmosphere colours: (terminator, day) and Magneta's polar glow
AIR = {
    "waxo": {"night": (1.0, 0.40, 0.16), "day": (1.0, 0.80, 0.56), "pole": None, "strength": 0.85, "floor": 0.05},
    "magneta": {"night": (0.40, 0.22, 0.95), "day": (0.62, 0.50, 1.0), "pole": (0.20, 1.0, 0.50),
                "strength": 0.75, "floor": 0.14},
}


# ---------------------------------------------------------------- post

def load(name):
    img = Image.open(os.path.join(RAW, name + ".png"))
    a = np.asarray(img).astype(np.float32)
    a = a / (65535.0 if a.max() > 255 else 255.0)
    with open(os.path.join(RAW, name + ".json")) as f:
        meta = json.load(f)
    return a[..., :3], meta


def box(a, radius, axis):
    """Box blur of a float array along one axis (edges clamped)."""
    if radius < 1:
        return a
    pad = [(0, 0)] * a.ndim
    pad[axis] = (radius + 1, radius)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * radius + 1, 2 * radius + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * radius + 1)).astype(np.float32)


def blur(a, sigma):
    """Gaussian blur (three box blurs) of a float picture, any channels."""
    radius = max(int(round(np.sqrt(12 * sigma * sigma / 3 + 1) / 2)), 1)
    for _ in range(3):
        a = box(box(a, radius, 0), radius, 1)
    return a


def smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def finish(name, look):
    """Adds the atmosphere and the bloom, returns a straight-alpha RGBA
    float picture and the disc (centre, radius) in its pixels."""
    rgb, meta = load(name)
    size = rgb.shape[0]
    cx, cy = meta["center"]
    radius = meta["radius"]
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) + 0.5
    dx, dz = x - cx, cy - y              # image right = world x, image up = world z
    r = np.sqrt(dx * dx + dz * dz) + 1e-6
    nx, nz = dx / r, dz / r
    lx, _, lz = meta["light"]
    day = smoothstep(-0.35, 0.5, nx * lx + nz * lz)
    t = (r - radius) / radius
    outside = np.where(t > 0, np.exp(-np.maximum(t, 0) / 0.026) + 0.22 * np.exp(-np.maximum(t, 0) / 0.09), 0)
    inside = np.where(t <= 0, 0.55 * np.exp(np.minimum(t, 0) / 0.03), 0)
    shape = outside + inside
    k = shape * (look["floor"] + (1 - look["floor"]) * day ** 1.3) * look["strength"]
    colour = (np.array(look["night"])[None, None] * (1 - day[..., None]) + np.array(look["day"])[None, None] * day[..., None])
    if look["pole"]:
        px, _, pz = meta["pole"]
        norm = np.hypot(px, pz) or 1.0
        polar = smoothstep(0.6, 0.93, np.abs(nx * px / norm + nz * pz / norm))
        colour = colour * (1 - polar[..., None]) + np.array(look["pole"])[None, None] * polar[..., None]
        k = np.maximum(k, polar * shape * 0.55)
    rgb = rgb + k[..., None] * colour
    # bloom: candle lights, wax lakes, aurora
    bright = np.clip(rgb - 0.55, 0, None)
    rgb = rgb + 0.45 * blur(bright, size * 0.006) + 0.3 * blur(bright, size * 0.025)
    # opaque disc, glow outside it turned into transparency (seen on black)
    disc = np.clip(radius - r + 0.5, 0, 1)
    glow = np.clip(rgb.max(axis=-1), 0, 1)
    alpha = np.maximum(disc, glow)
    out = np.clip(rgb / np.maximum(alpha, 1e-4)[..., None], 0, 1)
    return np.concatenate([out, alpha[..., None]], axis=-1), (cx, cy, radius)


def to_image(rgba):
    return Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


def square(img, disc, factor=CROP):
    cx, cy, radius = disc
    half = radius * factor
    return img.crop((int(round(cx - half)), int(round(cy - half)), int(round(cx + half)), int(round(cy + half))))


def sized(img, px):
    small = img.resize((px, px), Image.LANCZOS)
    if px <= 64:
        small = small.filter(ImageFilter.UnsharpMask(radius=0.8, percent=60, threshold=1))
    elif px <= 256:
        small = small.filter(ImageFilter.UnsharpMask(radius=1.0, percent=35, threshold=2))
    return small


def keep_old():
    if os.path.isdir(OLD):
        return
    os.makedirs(OLD)
    for planet in PLANETS:
        for name in (f"{planet}.png", f"starmap-{planet}.png"):
            src = os.path.join(REPO, "graphics", "planets", name)
            if os.path.exists(src):
                shutil.copy(src, os.path.join(OLD, name))


def make_planets():
    pictures = {}
    for planet, raw in PLANETS.items():
        rgba, disc = finish(raw, AIR[raw])
        img = square(to_image(rgba), disc)
        save(sized(img, 512), f"planets/starmap-{planet}.png")
        save(sized(img, 256), f"planets/choice-{planet}.png")
        save(sized(img, 64), f"planets/{planet}.png")
        pictures[planet] = img
    return pictures


# ---------------------------------------------------------------- beauty shot

def sky(width, height, rng):
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    u, v = x / width, y / height
    base = np.array((0.016, 0.018, 0.045))[None, None] * (1 - 0.4 * v[..., None])
    # two faint nebulae: amber behind Waxo, violet behind Magneta
    def cloud(seed, scale):
        r = np.random.default_rng(seed).random((height // scale + 2, width // scale + 2)).astype(np.float32)
        img = np.asarray(Image.fromarray(r, "F").resize((width, height), Image.BICUBIC))
        return blur(img, scale * 0.6)
    fog = cloud(3, 90) * 0.6 + cloud(4, 40) * 0.4
    fog = smoothstep(0.45, 0.8, fog)
    left = smoothstep(0.75, 0.0, u)
    right = smoothstep(0.25, 1.0, u)
    rgb = base + fog[..., None] * (left[..., None] * np.array((0.16, 0.07, 0.02))[None, None]
                                   + right[..., None] * np.array((0.07, 0.03, 0.16))[None, None])
    # stars
    stars = np.zeros((height, width, 3), np.float32)
    n = 1800
    xs, ys = rng.integers(0, width, n), rng.integers(0, height, n)
    mags = rng.power(0.25, n)
    tints = np.array([(1.0, 0.9, 0.8), (0.85, 0.9, 1.0), (1.0, 1.0, 1.0), (1.0, 0.8, 0.6)])[rng.integers(0, 4, n)]
    for px, py, m, c in zip(xs, ys, mags, tints):
        stars[py, px] += c * (0.25 + 1.6 * m)
    rgb = rgb + stars + 0.8 * blur(stars, 1.6)
    # the sun between the twins, far behind
    sx, sy = width * 0.5, height * 0.3
    d = np.hypot(x - sx, y - sy)
    sun = (np.exp(-d / 6) * 3.0 + np.exp(-d / 40) * 0.5 + np.exp(-d / 220) * 0.12)[..., None] * np.array((1.0, 0.86, 0.66))
    rays = np.exp(-np.abs(y - sy) / 1.2) * np.exp(-np.abs(x - sx) / 70) + np.exp(-np.abs(x - sx) / 1.2) * np.exp(-np.abs(y - sy) / 45)
    rgb = rgb + sun + 0.5 * rays[..., None] * np.array((1.0, 0.9, 0.75))
    return np.clip(rgb, 0, 1)


def make_pair():
    width, height = 1600, 900
    rng = np.random.default_rng(11)
    canvas = to_image(np.concatenate([sky(width, height, rng), np.ones((height, width, 1), np.float32)], axis=-1))
    for raw, centre, radius in (("waxo-pair", (440, 520), 310), ("magneta-pair", (1170, 480), 280)):
        rgba, disc = finish(raw, AIR[raw.split("-")[0]])
        img = square(to_image(rgba), disc)
        side = int(round(2 * radius * CROP))
        img = img.resize((side, side), Image.LANCZOS)
        canvas.alpha_composite(img, (centre[0] - side // 2, centre[1] - side // 2))
    path = os.path.join(REPO, "docs", "images", "planet-pair.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    canvas.convert("RGB").save(path, optimize=True)
    return canvas


# ---------------------------------------------------------------- contact sheet

def contact_sheet(pair):
    bg = (11, 13, 24, 255)
    sheet = Image.new("RGBA", (1100, 1640), bg)
    draw = ImageDraw.Draw(sheet)
    y = 10
    for planet in PLANETS:
        for label, folder in (("old", OLD), ("new", os.path.join(REPO, "graphics", "planets"))):
            x = 10
            draw.text((x, y), f"{planet} {label}", fill=(220, 220, 220, 255))
            row_y = y + 16
            names = [f"starmap-{planet}.png", f"choice-{planet}.png", f"{planet}.png"]
            for name in names:
                path = os.path.join(folder, name)
                if not os.path.exists(path):
                    continue
                img = Image.open(path).convert("RGBA")
                shown = img.resize((256, 256), Image.LANCZOS) if img.width > 256 else img
                sheet.alpha_composite(shown, (x, row_y))
                x += shown.width + 16
                if img.width == 64:
                    big = img.resize((192, 192), Image.NEAREST)
                    sheet.alpha_composite(big, (x, row_y))
                    x += 208
                    for scale in (32, 24):  # the star map and the GUI draw it smaller too
                        small = img.resize((scale, scale), Image.LANCZOS)
                        sheet.alpha_composite(small, (x, row_y))
                        x += scale + 16
            y = row_y + 270
    sheet.alpha_composite(pair.resize((800, 450), Image.LANCZOS), (10, y + 10))
    out = os.path.join(BUILD, "planets-sheet.png")
    sheet.convert("RGB").save(out)
    print("contact sheet:", out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--only", nargs="*", help="render jobs: icons pair")
    parser.add_argument("--samples", type=int)
    args = parser.parse_args()
    keep_old()
    if args.render:
        extra = ["--samples", str(args.samples)] if args.samples else []
        subprocess.run([BLENDER, "--background", "--factory-startup", "--python",
                        os.path.join(HERE, "render_planets.py"), "--", *(args.only or []), *extra], check=True)
    make_planets()
    pair = make_pair() if os.path.exists(os.path.join(RAW, "waxo-pair.png")) else Image.new("RGBA", (1600, 900))
    contact_sheet(pair)


if __name__ == "__main__":
    main()
