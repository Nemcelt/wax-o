"""Builds Wax-O's graphics/ folder.

Usage:
  python tools/make_graphics.py [--skip-render] [--only render-jobs]

1. Renders the 3D models with Blender 5.2 (tools/render.py) into tools/build/raw/.
2. Crops the building and rush renders into Factorio sprites (color, shadow,
   glow) and writes their sizes and shifts to prototypes/sprites.lua.
3. Makes the icons (64 px, the item group 128 px) and the planet pictures.
   Technology pictures (256 px) from tools/build/raw/tech/.
4. Paints the ground textures: one seamless 2560x1792 picture per tile,
   periodic over the whole picture as Factorio's material textures are.
5. Makes the ozokerite ore sheet from Factorio's iron ore (gradient-mapped).

Needs Pillow and numpy.
"""

import argparse
import json
import os
import subprocess

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw")
OUT = os.path.join(REPO, "graphics")
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
FACTORIO_DATA = r"C:\Program Files (x86)\Steam\steamapps\common\Factorio\data"
PX_PER_TILE = 64

BUILDINGS = ["wax-o-melter", "wax-o-pouring-line",
             # milestone 2: the oil and vegetable wax chain
             "wax-o-huller", "wax-o-screw-press", "wax-o-oil-refinery", "wax-o-electrolyser",
             "wax-o-hydrogenator", "wax-o-winterisation-tank"]
RUSHES = [f"wax-o-rushes-{i}" for i in range(1, 5)]
PLANTS = ["wax-o-soy-plant", "wax-o-rapeseed-plant", "wax-o-sunflower-plant"]


def save(img, rel):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, optimize=True)


# ---------------------------------------------------------------- sprites

def crop_passes(name):
    """Crops the passes of one render to their common visible box; returns
    the images and the Factorio sprite spec (size in px, shift in tiles)."""
    folder = os.path.join(RAW, name)
    passes = {}
    for key in ("color", "shadow", "glow"):
        path = os.path.join(folder, key + ".png")
        if os.path.exists(path):
            passes[key] = Image.open(path).convert("RGBA")
    # the shadow catcher leaves a faint veil over the whole ground: drop it
    shadow = np.asarray(passes["shadow"]).copy()
    shadow[..., 3] = np.where(shadow[..., 3] < 12, 0, shadow[..., 3])
    passes["shadow"] = Image.fromarray(shadow, "RGBA")
    size = passes["color"].size
    box = None
    for img in passes.values():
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
    out = {key: img.crop((x0, y0, x1, y1)) for key, img in passes.items()}
    # shadows are drawn by Factorio in its own colour: black, alpha = darkness
    shadow = np.asarray(out["shadow"]).astype(np.float32)
    alpha = shadow[..., 3] * 0.9
    black = np.zeros_like(shadow)
    black[..., 3] = alpha
    out["shadow"] = Image.fromarray(black.astype(np.uint8), "RGBA")
    # glow: candlelight colours, white only at the heart of a flame
    if "glow" in out:
        g = np.asarray(out["glow"]).astype(np.float32) / 255
        lum = g[..., :3].max(-1)
        warm = np.stack([np.ones_like(lum), 0.42 + 0.4 * lum ** 8, 0.10 + 0.45 * lum ** 12], -1)
        g[..., :3] = warm * (0.5 + 0.4 * lum[..., None])
        g[..., 3] *= 0.7
        out["glow"] = Image.fromarray((g * 255 + 0.5).astype(np.uint8), "RGBA")
    spec = {
        "width": x1 - x0,
        "height": y1 - y0,
        "shift": [round(((x0 + x1) / 2 - size[0] / 2) / PX_PER_TILE, 4),
                  round(((y0 + y1) / 2 - size[1] / 2) / PX_PER_TILE, 4)],
    }
    return out, spec


def make_sprites():
    specs = {}
    for name in BUILDINGS:
        images, specs[name] = crop_passes(name)
        save(images["color"], f"entity/{name}/{name}.png")
        save(images["shadow"], f"entity/{name}/{name}-shadow.png")
        save(images.get("glow") or Image.new("RGBA", images["color"].size), f"entity/{name}/{name}-glow.png")
    for name in RUSHES:
        images, specs[name] = crop_passes(name)
        save(images["color"], f"entity/wax-o-rushes/{name}.png")
        save(images["shadow"], f"entity/wax-o-rushes/{name}-shadow.png")
    for plant in PLANTS:
        for i in range(1, 5):
            name = f"{plant}-{i}"
            images, specs[name] = crop_passes(name)
            save(images["color"], f"entity/{plant}/{name}.png")
            save(images["shadow"], f"entity/{plant}/{name}-shadow.png")
    lines = ["-- Generated by tools/make_graphics.py: sprite sizes (px, high resolution) and shifts (tiles).",
             "return {"]
    for name, spec in sorted(specs.items()):
        lines.append(f'  ["{name}"] = {{width = {spec["width"]}, height = {spec["height"]}, '
                     f'shift = {{{spec["shift"][0]}, {spec["shift"][1]}}}}},')
    lines.append("}")
    with open(os.path.join(REPO, "prototypes", "sprites.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------- icons

def fit_square(img, margin=0.04):
    bb = img.getchannel("A").point(lambda a: 255 if a > 4 else 0).getbbox()
    crop = img.crop(bb)
    side = int(max(crop.size) * (1 + 2 * margin))
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(crop, ((side - crop.size[0]) // 2, (side - crop.size[1]) // 2))
    return square


def shrink(img, size):
    small = img.resize((size, size), Image.LANCZOS)
    return small.filter(ImageFilter.UnsharpMask(radius=1.0, percent=50, threshold=2))


def make_icons():
    folder = os.path.join(RAW, "icons")
    for file in os.listdir(folder):
        name = file[:-4]
        img = fit_square(Image.open(os.path.join(folder, file)).convert("RGBA"))
        save(shrink(img, 128 if name == "wax-o" else 64), f"icons/{name}.png")
    tech = os.path.join(RAW, "tech")
    for file in os.listdir(tech) if os.path.isdir(tech) else []:
        img = fit_square(Image.open(os.path.join(tech, file)).convert("RGBA"), 0.06)
        save(shrink(img, 256), f"technology/{file}")
    planet = Image.open(os.path.join(RAW, "planet.png")).convert("RGBA")
    save(planet.resize((512, 512), Image.LANCZOS), "planets/starmap-wax-o.png")
    save(shrink(fit_square(planet, 0.0), 64), "planets/wax-o.png")


# ---------------------------------------------------------------- ground

H, W = 1792, 2560  # 40 x 28 tiles at 64 px


def periodic_noise(rng, scale, beta=2.0, aniso=(1.0, 1.0)):
    """Seamless fractal noise: white noise filtered in the frequency domain.
    `scale` is the feature size in pixels; it wraps around the whole picture."""
    fy = np.fft.fftfreq(H)[:, None] * aniso[1]
    fx = np.fft.fftfreq(W)[None, :] * aniso[0]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1
    spectrum = 1 / f ** beta * np.exp(-(f * scale) ** 2 * 0) * (f > 1 / (scale * 4))
    spectrum[0, 0] = 0
    noise = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((H, W))) * spectrum))
    noise -= noise.mean()
    return noise / (noise.std() + 1e-9)


def warp(field, dx, dy):
    """Samples `field` at displaced positions (wrapping): marbling."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sx = (xx + dx) % W
    sy = (yy + dy) % H
    x0, y0 = sx.astype(int), sy.astype(int)
    x1, y1 = (x0 + 1) % W, (y0 + 1) % H
    tx, ty = sx - x0, sy - y0
    return (field[y0, x0] * (1 - tx) * (1 - ty) + field[y0, x1] * tx * (1 - ty)
            + field[y1, x0] * (1 - tx) * ty + field[y1, x1] * tx * ty)


def ramp(t, stops):
    pos = np.array([p for p, _ in stops], dtype=np.float32)
    cols = np.array([col for _, col in stops], dtype=np.float32) / 255.0
    return np.stack([np.interp(t, pos, cols[:, i]) for i in range(3)], axis=-1)


def shade(rgb, height, strength, sheen=0.0):
    """Light from the top left on a height field; a soft waxy highlight."""
    gy, gx = np.gradient(height)
    light = -(gx * 0.7 + gy * 0.7) * strength
    out = rgb * (1 + light[..., None])
    if sheen:
        spec = np.clip(light, 0, None) ** 2 * sheen
        out = out + spec[..., None]
    return np.clip(out, 0, 1)


def to_image(rgb):
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def make_ground():
    rng = np.random.default_rng(7)
    # marbled wax: large soft swirls of pastel wax set on top of each other,
    # a few pale veins, a satin surface. No fine grain and no ripples: those
    # read as carpet in game.
    base = periodic_noise(rng, 900, 2.6)
    dx = periodic_noise(rng, 450, 2.4) * 150
    dy = periodic_noise(rng, 450, 2.4) * 150
    swirl = warp(base, dx, dy)
    t = (swirl - swirl.min()) / (swirl.max() - swirl.min())
    colours = ramp(t, [(0.0, (214, 204, 222)), (0.2, (232, 214, 198)), (0.38, (230, 198, 192)),
                       (0.52, (238, 226, 208)), (0.66, (214, 220, 198)), (0.82, (236, 214, 180)),
                       (1.0, (226, 206, 212))])
    vein_field = warp(periodic_noise(rng, 700, 2.4), dy * 0.8, dx * 0.8)
    veins = np.exp(-np.abs(vein_field) * 18)
    colours = colours * (1 - veins[..., None] * 0.35) + np.array([0.97, 0.95, 0.92]) * veins[..., None] * 0.35
    relief = periodic_noise(rng, 800, 2.8) + swirl * 0.25
    rgb = shade(colours, relief * 1.5, 0.22, sheen=0.12)
    rgb += (rng.random(rgb.shape[:2]) - 0.5)[..., None] / 255  # dithering against banding
    save(to_image(rgb), "terrain/wax-o-marbled-wax.png")

    # poured wax: smooth ivory, a few wide, faint rings where the pour spread
    flow = periodic_noise(rng, 1000, 2.8)
    fdx = periodic_noise(rng, 600, 2.6) * 80
    rings = np.sin(warp(flow, fdx, fdx * 0.6) * 5)
    t = (flow - flow.min()) / (flow.max() - flow.min())
    colours = ramp(t, [(0.0, (230, 214, 190)), (0.5, (240, 228, 206)), (1.0, (234, 220, 200))])
    # faint pale blooms, as set soy wax frosts
    bloom = np.clip(periodic_noise(rng, 140, 2.2) - 0.6, 0, None)
    colours = colours + bloom[..., None] * 0.05
    rgb = shade(colours, rings * 0.6 + flow * 0.8, 0.25, sheen=0.18)
    rgb += (rng.random(rgb.shape[:2]) - 0.5)[..., None] / 255
    save(to_image(rgb), "terrain/wax-o-poured-wax.png")

    # waxy rock: brown-grey stone with amber ozokerite veins
    rock = periodic_noise(rng, 160, 2.2) + periodic_noise(rng, 30, 1.8) * 0.2
    t = (rock - rock.min()) / (rock.max() - rock.min())
    colours = ramp(t, [(0.0, (92, 72, 60)), (0.5, (128, 104, 86)), (1.0, (156, 132, 110))])
    veins_field = warp(periodic_noise(rng, 400, 2.0), periodic_noise(rng, 200, 2.0) * 80, 0)
    veins = np.clip(1 - np.abs(veins_field) * 6, 0, 1) ** 2
    amber = np.array([200, 128, 48], dtype=np.float32) / 255
    colours = colours * (1 - veins[..., None] * 0.85) + amber * veins[..., None] * 0.85
    rgb = shade(colours, rock * 1.2 - veins * 0.5, 0.8, sheen=0.1)
    save(to_image(rgb), "terrain/wax-o-waxy-rock.png")

    # fertile soil: dark crumbly loam, straw bits, faint wax veins
    clods = periodic_noise(rng, 14, 1.6) * 0.7 + periodic_noise(rng, 70, 2.0) * 0.5
    t = (clods - clods.min()) / (clods.max() - clods.min())
    colours = ramp(t, [(0.0, (44, 32, 22)), (0.45, (74, 56, 38)), (0.7, (96, 74, 50)), (1.0, (120, 94, 64))])
    big = periodic_noise(rng, 500, 2.2)
    colours = colours * (1 + 0.12 * big[..., None])
    # straw: short pale strokes from a thresholded, stretched noise
    straw_field = periodic_noise(rng, 6, 1.2, aniso=(0.35, 1.0))
    straw = np.clip((straw_field - 2.6) * 2.5, 0, 1)
    straw_col = np.array([196, 166, 96], dtype=np.float32) / 255
    colours = colours * (1 - straw[..., None]) + straw_col * straw[..., None]
    veins_field = warp(periodic_noise(rng, 500, 2.0), periodic_noise(rng, 250, 2.0) * 90, 0)
    veins = np.clip(1 - np.abs(veins_field) * 9, 0, 1) ** 3 * 0.35
    wax_col = np.array([226, 200, 170], dtype=np.float32) / 255
    colours = colours * (1 - veins[..., None]) + wax_col * veins[..., None]
    rgb = shade(colours, clods * 0.8, 1.1, sheen=0.05)
    save(to_image(rgb), "terrain/wax-o-fertile-soil.png")


# ---------------------------------------------------------------- ore

def make_ore():
    """Ozokerite on the ground: Factorio's iron ore sheet mapped to dark
    brown wax with amber highlights (to be replaced by a rendered sheet)."""
    sheet = Image.open(os.path.join(FACTORIO_DATA, "base", "graphics", "entity", "iron-ore", "iron-ore.png")).convert("RGBA")
    a = np.asarray(sheet).astype(np.float32) / 255
    lum = a[..., 0] * 0.3 + a[..., 1] * 0.59 + a[..., 2] * 0.11
    mask = a[..., 3] > 0.3
    lo, hi = np.percentile(lum[mask], [2, 98])
    t = np.clip((lum - lo) / (hi - lo), 0, 1)
    rgb = ramp(t, [(0.0, (34, 18, 8)), (0.35, (92, 50, 16)), (0.7, (176, 104, 34)), (1.0, (240, 178, 86))])
    out = np.concatenate([rgb, a[..., 3:]], axis=-1)
    save(Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA"), "entity/wax-o-ozokerite/wax-o-ozokerite.png")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--only", nargs="*",
                        help="render jobs: buildings rushes machines plants icons icons2 tech planet")
    args = parser.parse_args()
    if not args.skip_render:
        subprocess.run([BLENDER, "--background", "--factory-startup", "--python", os.path.join(HERE, "render.py"),
                        "--", *(args.only or [])], check=True)
    make_sprites()
    make_icons()
    make_ground()
    make_ore()
    print("graphics written to", OUT)


if __name__ == "__main__":
    main()
