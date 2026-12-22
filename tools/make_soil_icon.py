"""Icon of the enriched loam (graphics/icons/wax-o-enriched-soil.png): a clod of
the plains' ground, cut from its own texture, with a sprout. Run from the repo root."""
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

K = 8
S = 64 * K
ground = Image.open("graphics/terrain/wax-o-fertile-soil.png").convert("RGB").crop((300, 300, 556, 556)).resize((S, S), Image.LANCZOS)


def face(points, brightness):
    """The ground texture inside a polygon, lit by `brightness`."""
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).polygon([(x * K, y * K) for x, y in points], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(K * 0.6))
    out = ImageEnhance.Brightness(ground).enhance(brightness).convert("RGBA")
    out.putalpha(mask)
    return out


icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
icon.alpha_composite(face([(4, 36), (32, 50), (32, 62), (4, 48)], 0.75))
icon.alpha_composite(face([(60, 36), (32, 50), (32, 62), (60, 48)], 0.5))
icon.alpha_composite(face([(4, 36), (32, 22), (60, 36), (32, 50)], 1.5))
draw = ImageDraw.Draw(icon)


def leaf(tip, side, colour):
    x0, y0 = 32, 24
    x1, y1 = tip
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    steps = 24
    up, down = [], []
    for i in range(steps + 1):
        t = i / steps
        a = (1 - t) ** 2, 2 * t * (1 - t), t ** 2
        up.append(((a[0] * x0 + a[1] * mx + a[2] * x1) * K, (a[0] * y0 + a[1] * (my - 11) + a[2] * y1) * K))
        down.append(((a[0] * x0 + a[1] * (mx + side * 3) + a[2] * x1) * K, (a[0] * y0 + a[1] * (my + 5) + a[2] * y1) * K))
    draw.polygon(up + down[::-1], fill=colour, outline=(38, 70, 24, 255), width=K // 2)


draw.line([(32 * K, 38 * K), (32 * K, 23 * K)], fill=(96, 150, 58, 255), width=3 * K)
leaf((12, 12), -1, (112, 176, 66, 255))
leaf((52, 8), 1, (142, 204, 84, 255))
icon.resize((64, 64), Image.LANCZOS).save("graphics/icons/wax-o-enriched-soil.png")
