"""Builds Magneta's item icons and technology pictures.

Usage:
  python tools/make_magneta_icons.py [--skip-render] [--only names...]

Renders tools/render_magneta_icons.py with Blender (raw 512 px renders in
tools/build/raw/magneta/), then crops them into graphics/icons/<name>.png
(64 px) and graphics/technology/<name>.png (256 px) with
tools/make_graphics.py's helpers, and writes a contact sheet to
tools/build/magneta-icons-sheet.png.
"""

import argparse
import os
import subprocess

from PIL import Image

import make_graphics as mg

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "magneta")

ICONS = ["magneta-ferrite-powder", "magneta-mica-tape", "magneta-insulated-wire", "magneta-coil",
         "magneta-ferrite-magnet", "magneta-rare-earth-oxide", "magneta-neodymium-magnet", "magneta-electromagnet",
         "magneta-electric-motor", "magneta-capacitor", "magneta-thermostat", "magneta-compass",
         "magneta-compass-pack", "wax-o-paraffin-paper", "wax-o-wax-cartridge", "wax-o-wax-grease"]
TECHS = [  # magneta-first-spark: rendered by tools/make_magneta_world.py
         "magneta-induction", "magneta-winding", "magneta-magnetism",
         "magneta-compass-science", "magneta-separation", "magneta-ferrofluid", "magneta-motors",
         "magneta-rare-earths", "planet-discovery-magneta", "magneta-field-mastery", "wax-o-twin-first-contact",
         "wax-o-twin-exchange", "wax-o-twin-departure", "wax-o-twin-relay-link", "wax-o-twin-choice"]


def crop(only):
    for folder, names, size, margin, out in (("icons", ICONS, 64, 0.04, "icons"),
                                             ("tech", TECHS, 256, 0.06, "technology")):
        for name in names:
            path = os.path.join(RAW, folder, name + ".png")
            if (only and name not in only) or not os.path.exists(path):
                continue
            img = mg.fit_square(Image.open(path).convert("RGBA"), margin)
            mg.save(mg.shrink(img, size), f"{out}/{name}.png")


def contact_sheet():
    tiles = []
    for out, names in (("icons", ICONS), ("technology", TECHS)):
        for name in names:
            path = os.path.join(REPO, "graphics", out, name + ".png")
            if os.path.exists(path):
                tiles.append(Image.open(path).convert("RGBA"))
    S, cols = 160, 8
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (S * cols, S * rows), (58, 52, 60))
    for i, img in enumerate(tiles):
        img = img.resize((S - 16, S - 16), Image.LANCZOS) if img.width < S - 16 else img.copy()
        img.thumbnail((S - 16, S - 16))
        cell = Image.new("RGBA", (S, S), (58, 52, 60, 255))
        cell.alpha_composite(img, ((S - img.width) // 2, (S - img.height) // 2))
        sheet.paste(cell.convert("RGB"), ((i % cols) * S, (i // cols) * S))
    path = os.path.join(HERE, "build", "magneta-icons-sheet.png")
    sheet.save(path)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    if not args.skip_render:
        extra = ["--only", *args.only] if args.only else []
        subprocess.run([mg.BLENDER, "--background", "--factory-startup", "--python",
                        os.path.join(HERE, "render_magneta_icons.py"), "--", *extra], check=True)
    crop(set(args.only or []))
    print("contact sheet:", contact_sheet())


if __name__ == "__main__":
    main()
