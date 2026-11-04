"""Technology pictures of the first steps on Wax-O (prototypes/progression.lua),
made from the 512 px icon renders of tools/render.py (tools/build/raw/icons/).

Usage: python tools/make_progression.py   (after tools/make_graphics.py)
"""

import os

from PIL import Image, ImageFilter

from make_graphics import RAW, fit_square, save

PICTURES = {
    "wax-o-fossil-wax": ["wax-o-ozokerite"],
    "wax-o-rushlights": ["wax-o-rush", "wax-o-rush-wick"],
    "wax-o-first-pour": ["wax-o-melter"],
    "wax-o-candle-making": ["wax-o-ozokerite-candle"],
}


def picture(names):
    """One render, or two side by side (the first larger, behind)."""
    images = [fit_square(Image.open(os.path.join(RAW, "icons", n + ".png")).convert("RGBA"), 0.02) for n in names]
    canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    if len(images) == 1:
        canvas.alpha_composite(images[0].resize((480, 480), Image.LANCZOS), (16, 16))
    else:
        canvas.alpha_composite(images[0].resize((400, 400), Image.LANCZOS), (8, 8))
        canvas.alpha_composite(images[1].resize((300, 300), Image.LANCZOS), (204, 204))
    small = canvas.resize((256, 256), Image.LANCZOS)
    return small.filter(ImageFilter.UnsharpMask(radius=1.0, percent=40, threshold=2))


def main():
    for tech, names in PICTURES.items():
        save(picture(names), f"technology/{tech}.png")
    print("technology pictures written")


if __name__ == "__main__":
    main()
