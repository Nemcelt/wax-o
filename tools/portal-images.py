"""Builds the pictures of the mod portal page (docs/portal/images/).

Sources: the in-game pictures of tools/screenshots.ps1 (tools/build/screenshots/)
and the renders of docs/images/. Output: light JPEGs, linked from
docs/portal/description.md through raw.githubusercontent.com.

Usage: python tools/portal-images.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "tools" / "build" / "screenshots"
RENDERS = ROOT / "docs" / "images"
OUT = ROOT / "docs" / "portal" / "images"
FONT = "C:/Windows/Fonts/bahnschrift.ttf"
TEXT = (255, 230, 192)
BG = (27, 26, 28)
WIDTH = 1280


def font(size):
    return ImageFont.truetype(FONT, size)


def save(img, name):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    img.convert("RGB").save(path, "JPEG", quality=84, optimize=True, progressive=True)
    print(f"{name}: {img.size[0]}x{img.size[1]}, {path.stat().st_size // 1024} KB")


def crop(path, box=None, width=WIDTH):
    img = Image.open(path).convert("RGB")
    if box:
        img = img.crop(box)
    return img.resize((width, round(img.size[1] * width / img.size[0])), Image.LANCZOS)


def shadowed_text(img, xy, text, size, fill=TEXT):
    draw_font = font(size)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((xy[0] + 2, xy[1] + 3), text, font=draw_font, fill=(0, 0, 0, 230))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
    ImageDraw.Draw(img).text(xy, text, font=draw_font, fill=fill)


def labelled_strip(images, labels, cell, gap=8, label_size=22, pad=16):
    n = len(images)
    w = n * cell[0] + (n - 1) * gap + 2 * pad
    h = cell[1] + label_size + 3 * pad
    strip = Image.new("RGBA", (w, h), BG + (255,))
    for i, (img, label) in enumerate(zip(images, labels)):
        img = img.convert("RGBA")
        img.thumbnail(cell, Image.LANCZOS)
        x = pad + i * (cell[0] + gap)
        strip.alpha_composite(img, (x + (cell[0] - img.size[0]) // 2, pad + (cell[1] - img.size[1]) // 2))
        ImageDraw.Draw(strip).text((x + cell[0] // 2, pad * 2 + cell[1]), label, font=font(label_size),
                                   fill=TEXT, anchor="mt")
    return strip


def banner():
    img = crop(RENDERS / "planet-pair.png", (0, 50, 1600, 450), 1600).convert("RGBA")
    shade = Image.new("RGBA", img.size)
    draw = ImageDraw.Draw(shade)
    for y in range(img.size[1]):
        alpha = int(200 * max(0.0, (y - img.size[1] * 0.45) / (img.size[1] * 0.55)))
        draw.line([(0, y), (img.size[0], y)], fill=(8, 8, 12, alpha))
    img.alpha_composite(shade)
    shadowed_text(img, (60, 250), "WAXO & MAGNETA", 84)
    shadowed_text(img, (64, 348), "Twin starting planets for Duo Stars", 32, fill=(243, 217, 168))
    save(img, "banner.jpg")


def day_and_night():
    """The Waxo landing site by day and by night, side by side."""
    box = (480, 200, 1440, 740)
    day = crop(SHOTS / "wax-o-day.png", box, 636)
    night = crop(SHOTS / "wax-o-night.png", box, 636)
    img = Image.new("RGB", (WIDTH, day.size[1]), BG)
    img.paste(day, (0, 0))
    img.paste(night, (WIDTH - night.size[0], 0))
    save(img, "waxo.jpg")


def machines(names, labels, out):
    images = [Image.open(RENDERS / f"building-{n}.png") for n in names]
    save(labelled_strip(images, labels, (230, 230)), out)


def main():
    missing = [n for n in ("wax-o-day.png", "wax-o-night.png", "magneta-day.png") if not (SHOTS / n).exists()]
    if missing:
        raise SystemExit(f"missing {missing}: run tools/test-load.ps1 -WithDuo, then tools/screenshots.ps1")
    banner()
    day_and_night()
    save(crop(SHOTS / "magneta-day.png", (240, 120, 1820, 960)), "magneta.jpg")
    save(crop(SHOTS / "wax-o-wide.png"), "waxo-wide.jpg")
    machines(["wax-o-vacuum-column", "wax-o-dewaxer", "wax-o-lost-wax-foundry", "wax-o-twin-relay-wax-o"],
             ["Vacuum column", "Dewaxer", "Lost-wax foundry", "Duo Relay"], "machines-waxo.jpg")
    machines(["magneta-induction-furnace", "magneta-coil-winder", "magneta-field-coil", "magneta-levitation-melter"],
             ["Induction furnace", "Coil winder", "Field coil", "Levitation melter"], "machines-magneta.jpg")


if __name__ == "__main__":
    main()
