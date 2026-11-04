"""Composes an in-game style preview from the mod's own graphics, by day and
by night, without starting Factorio: tools/build/preview.png.

Ground texture, ore, rushes and the two machines are placed at their real
size and sprite shift (64 px per tile); at night the ground is darkened, the
machines' lights are added and their glow sprites drawn additively, roughly
as Factorio does.
"""

import os
import re

import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = 64
W, H = 16, 9


def path(*parts):
    return os.path.join(REPO, *parts)


def sprite_specs():
    spec = {}
    with open(path("prototypes", "sprites.lua"), encoding="utf-8") as f:
        for line in f:
            m = re.search(r'\["(.+?)"\] = \{width = (\d+), height = (\d+), shift = \{(.+?), (.+?)\}', line)
            if m:
                spec[m[1]] = (int(m[2]), int(m[3]), float(m[4]), float(m[5]))
    return spec


def scene(night, spec):
    ground = Image.open(path("graphics", "terrain", "wax-o-marbled-wax.png")).crop((0, 0, W * T, H * T)).convert("RGBA")
    ore = Image.open(path("graphics", "entity", "wax-o-ozokerite", "wax-o-ozokerite.png")).convert("RGBA")
    for i, (x, y) in enumerate([(1, 6), (2, 6), (1, 7), (2, 7), (3, 7), (2, 8), (3, 6)]):
        ground.alpha_composite(ore.crop(((i % 8) * 128, 128, (i % 8 + 1) * 128, 256)), (int(x * T - 32), int(y * T - 32)))
    layers, lights = [], []

    def place(name, folder, cx, cy, light=None):
        w, h, sx, sy = spec[name]
        px, py = int(cx * T + sx * T - w / 2), int(cy * T + sy * T - h / 2)
        shadow = np.asarray(Image.open(path("graphics", "entity", folder, name + "-shadow.png")).convert("RGBA")).copy()
        shadow[..., 3] = (shadow[..., 3] * 0.55).astype(np.uint8)
        ground.alpha_composite(Image.fromarray(shadow), (px, py))
        glow_file = path("graphics", "entity", folder, name + "-glow.png")
        glow = Image.open(glow_file).convert("RGBA") if os.path.exists(glow_file) else None
        layers.append((Image.open(path("graphics", "entity", folder, name + ".png")).convert("RGBA"), (px, py), glow))
        if light:
            lights.append((cx + light[0], cy + light[1]))

    for i, (x, y) in enumerate([(12.3, 2.2), (13.1, 2.8), (12.6, 3.6), (14.2, 2.4), (13.8, 6.8), (14.6, 7.4)]):
        place(f"wax-o-rushes-{i % 4 + 1}", "wax-o-rushes", x, y)
    place("wax-o-melter", "wax-o-melter", 5.5, 4.5, (-0.9, -1.6))
    place("wax-o-pouring-line", "wax-o-pouring-line", 8.5, 4.5, (0, -0.6))
    for img, pos, _ in layers:
        ground.alpha_composite(img, pos)
    if not night:
        return ground.convert("RGB")
    a = np.asarray(ground).astype(np.float32) / 255
    yy, xx = np.mgrid[0:H * T, 0:W * T]
    light = np.zeros((H * T, W * T))
    for cx, cy in lights:
        d = np.hypot(xx - cx * T, yy - cy * T) / T
        light += np.clip(1 - d / 4.5, 0, 1) ** 2 * 0.9
    rgb = a[..., :3] * np.array([0.16, 0.16, 0.26]) + a[..., :3] * light[..., None] * np.array([1.0, 0.62, 0.28])
    for _, (x0, y0), glow in layers:
        if glow is None:
            continue
        g = np.asarray(glow).astype(np.float32) / 255
        h, w = g.shape[:2]
        rgb[y0:y0 + h, x0:x0 + w] += g[..., :3] * g[..., 3:4] * 1.2
    return Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")


def main():
    spec = sprite_specs()
    day, night = scene(False, spec), scene(True, spec)
    out = Image.new("RGB", (W * T, H * T * 2 + 8), (20, 16, 24))
    out.paste(day, (0, 0))
    out.paste(night, (0, H * T + 8))
    target = os.path.join(REPO, "tools", "build", "preview.png")
    out.save(target)
    print("preview written to", target)


if __name__ == "__main__":
    main()
