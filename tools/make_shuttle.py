"""Builds the graphics of the shuttles' flight to Nauvis and prototypes/sprites_shuttle.lua.

Usage:
  python tools/make_shuttle.py [--skip-render] [--quick]

1. Renders both planets' parts with Blender (tools/render_shuttle.py), at the same time.
2. Crops each part into graphics/entity/shuttle/<planet>-<part>.png.
3. Paints the exhaust: flame (additive) and smoke trail, FRAMES frames that loop
   without a seam, and the glare it throws on the ground.
"""

import argparse
import os
import subprocess

import numpy as np
from PIL import Image

import make_graphics as mg

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "shuttle")
PX = 64
CENTRE_Y = -1.5      # render_shuttle.py CENTRE: the canvas is 1.5 tile north of the entity
PLANETS = ("wax-o", "magneta")
FRAMES, LINE = 16, 8
# heart, body and edge of the flame
FLAMES = {"wax-o": ((1.0, 0.96, 0.80), (1.0, 0.62, 0.16), (0.85, 0.20, 0.03)),
          "magneta": ((0.97, 0.94, 1.0), (0.68, 0.36, 1.0), (0.20, 0.32, 0.85))}
SMOKES = {"wax-o": ((0.93, 0.88, 0.79), (0.55, 0.49, 0.42)), "magneta": ((0.72, 0.70, 0.80), (0.30, 0.28, 0.36))}


def crop(planet, part):
    img = Image.open(os.path.join(RAW, planet, part + ".png")).convert("RGBA")
    a = np.asarray(img).astype(np.float32)
    if part.endswith("shadow"):  # the shadow catcher leaves a faint veil: drop it, keep darkness only
        alpha = np.where(a[..., 3] < 12, 0, a[..., 3] * 0.9)
        a = np.zeros_like(a)
        a[..., 3] = alpha
        img = Image.fromarray(a.astype(np.uint8), "RGBA")
    x0, y0, x1, y1 = img.getchannel("A").point(lambda v: 255 if v > 3 else 0).getbbox()
    x0, y0 = max(0, x0 - 2), max(0, y0 - 2)
    x1, y1 = min(img.width, x1 + 2), min(img.height, y1 + 2)
    x1 -= (x1 - x0) % 2
    y1 -= (y1 - y0) % 2
    mg.save(img.crop((x0, y0, x1, y1)), f"entity/shuttle/{planet}-{part}.png")
    return {"width": x1 - x0, "height": y1 - y0,
            "shift": [round(((x0 + x1) / 2 - img.width / 2) / PX, 4),
                      round(((y0 + y1) / 2 - img.height / 2) / PX + CENTRE_Y, 4)]}


def noise(rng, h, w, size_y, size_x):
    """Smooth random field that tiles in both directions, 0..1."""
    white = np.fft.fft2(rng.standard_normal((h, w)))
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w)[None, :]
    field = np.real(np.fft.ifft2(white * np.exp(-2 * np.pi ** 2 * ((fy * size_y) ** 2 + (fx * size_x) ** 2))))
    field = (field - field.mean()) / field.std()
    return np.clip(0.5 + 0.22 * field, 0, 1)


def sheet(frame, w, h, name):
    out = np.zeros((h * (FRAMES // LINE), w * LINE, 4), np.float32)
    for k in range(FRAMES):
        y, x = (k // LINE) * h, (k % LINE) * w
        out[y:y + h, x:x + w] = frame(k)
    mg.save(Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA"), f"entity/shuttle/{name}.png")
    # the pivot is the nozzle, at the top middle of the picture
    return {"width": w, "height": h, "frame_count": FRAMES, "line_length": LINE, "shift": [0, round(h / 2 / PX, 4)]}


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def flame(planet, w=160, h=416):
    rng = np.random.default_rng(3)
    big, small = noise(rng, h, w, 26, 10), noise(rng, h, w, 9, 5)
    y = (np.arange(h)[:, None] + 0.5) / h
    x = (np.arange(w)[None, :] + 0.5 - w / 2) / PX
    heart, body, edge = (np.array(v) for v in FLAMES[planet])

    def frame(k):
        # the exhaust runs down: whole turns of the noise per loop, so it never jumps
        turn = lambda field, n: np.roll(field, k * n * h // FRAMES, axis=0)
        n = 0.6 * turn(big, 2) + 0.4 * turn(small, 3)
        sway = (turn(big, 1)[:, w // 2:w // 2 + 1] - 0.5) * 0.5 * y
        width = (0.30 + 0.34 * np.sin(np.pi * np.clip(y * 1.15, 0, 1)) ** 0.8) * (1 - 0.55 * y)
        r = np.abs(x - sway) / width
        heat = (1 - r ** 2) * (1.25 - 1.15 * y) + (n - 0.5) * (0.35 + 1.5 * y)
        # shock diamonds near the nozzle
        heat += 0.16 * np.cos(y * 46) * np.exp(-(r * 2.2) ** 2) * (1 - smooth(0.2, 0.55, y))
        i = smooth(0.02, 0.85, heat) * (1 - smooth(0.80, 1.0, y)) * smooth(0.0, 0.015, y)
        i = i * (1 - smooth(0.85, 1.0, np.abs(x) / (w / 2 / PX)))
        colour = edge + (body - edge) * smooth(0.10, 0.50, i)[..., None] + (heart - body) * smooth(0.55, 0.95, i)[..., None]
        return np.dstack([colour, np.clip(i * 1.1, 0, 1)])
    return sheet(frame, w, h, planet + "-flame")


def trail(planet, w=256, h=576):
    rng = np.random.default_rng(8)
    big, small = noise(rng, h, w, 30, 26), noise(rng, h, w, 11, 10)
    y = (np.arange(h)[:, None] + 0.5) / h
    x = (np.arange(w)[None, :] + 0.5 - w / 2) / PX
    light, dark = (np.array(v) for v in SMOKES[planet])

    def frame(k):
        turn = lambda field, n: np.roll(field, k * n * h // FRAMES, axis=0)
        n = 0.6 * turn(big, 1) + 0.4 * turn(small, 2)
        width = 0.35 + 1.35 * y ** 0.8
        r = np.abs(x) / width
        thick = (1 - r ** 2) * 0.9 + (n - 0.5) * 1.6
        a = smooth(0.05, 0.75, thick) * smooth(0.10, 0.35, y) * (1 - smooth(0.60, 1.0, y)) * 0.62
        a = a * (1 - smooth(0.85, 1.0, np.abs(x) / (w / 2 / PX)))
        shade = np.clip(0.35 + 0.9 * (n - 0.3) - 0.22 * x / width, 0, 1)[..., None]
        return np.dstack([dark + (light - dark) * shade, a])
    return sheet(frame, w, h, planet + "-trail")


def glare(planet, w=512, h=384):
    y = (np.arange(h)[:, None] + 0.5 - h / 2) / (h / 2)
    x = (np.arange(w)[None, :] + 0.5 - w / 2) / (w / 2)
    i = np.clip(1 - np.sqrt(x ** 2 + y ** 2), 0, 1) ** 2.2
    heart, body, _ = (np.array(v) for v in FLAMES[planet])
    img = np.dstack([body + (heart - body) * i[..., None] ** 2, i])
    mg.save(Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA"), f"entity/shuttle/{planet}-glare.png")
    return {"width": w, "height": h, "shift": [0, 0]}


def lua(value, indent=""):
    if isinstance(value, dict):
        inner = indent + "  "
        flat = all(not isinstance(v, dict) for v in value.values())
        if flat:
            return "{" + ", ".join(f"{k} = {lua(v)}" for k, v in value.items()) + "}"
        return "{\n" + "".join(f'{inner}["{k}"] = {lua(v, inner)},\n' for k, v in value.items()) + indent + "}"
    if isinstance(value, (list, tuple)):
        return "{" + ", ".join(lua(v) for v in value) + "}"
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    if not args.skip_render:
        jobs = [subprocess.Popen([mg.BLENDER, "--background", "--factory-startup", "--python",
                                  os.path.join(HERE, "render_shuttle.py"), "--", planet]
                                 + (["--quick"] if args.quick else [])) for planet in PLANETS]
        for job in jobs:
            if job.wait():
                raise SystemExit("Blender failed")
    specs = {}
    for planet in PLANETS:
        parts = ["ship", "ship-shadow", "pad", "pad-shadow", "capsule-down", "parachute"]
        if planet == "magneta":
            parts += ["pad-front", "capsule", "capsule-shadow"]
        specs[planet] = {part: crop(planet, part) for part in parts}
        specs[planet]["flame"] = flame(planet)
        # Magneta's ship stands a little higher on its rail: the flame starts at its nozzle
        specs[planet]["flame"]["shift"][1] = round(specs[planet]["flame"]["shift"][1] - (0.28 if planet == "magneta" else 0), 4)
        specs[planet]["trail"] = trail(planet)
        specs[planet]["glare"] = glare(planet)
    icon = Image.open(os.path.join(HERE, "build", "raw", "icons", "magneta-shuttle-capsule.png")).convert("RGBA")
    mg.save(mg.shrink(mg.fit_square(icon), 64), "icons/magneta-shuttle-capsule.png")
    with open(os.path.join(REPO, "prototypes", "sprites_shuttle.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/make_shuttle.py: sprite sizes (px, high resolution) and shifts (tiles)\n"
                "-- of graphics/entity/shuttle/<planet>-<part>.png.\nreturn " + lua(specs) + "\n")
    print("shuttle graphics written")


if __name__ == "__main__":
    main()
