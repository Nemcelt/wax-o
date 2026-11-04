"""Renders the art of Magneta's grid (module `magneta_grid`) with Blender 5.2:
the flywheel, the magnetometer, the transformer station, their item icons,
the magnetic bearing and transformer icons and the three technology pictures.

Usage (normally through tools/make_magneta_grid.py):
  blender --background --factory-startup --python tools/render_magneta_grid.py -- \
      [sprites] [icons] [beauty] [items] [tech] [--only name...] [--fast]

Raw renders go to tools/build/raw/magneta_grid/:
  magneta-flywheel/            color.png, shadow.png, glow.png, color-NN.png, glow-NN.png (16 frames:
                               the rotor turns, the chase lamps run)
  magneta-magnetometer/        color-NN.png, shadow-NN.png, glow-NN.png (32 directions of the boom,
                               the radar's rotated picture)
  magneta-transformer-station/ color.png, shadow.png, glow.png, wires.json (wire points, tiles)
  icons/<name>.png, tech/<name>.png, beauty/<name>.png

The flywheel's glow is drawn pale: the game tints it violet while it stores
energy and green while it gives it back.

The building helpers, materials and Factorio-projection passes are those of
tools/render_magneta_buildings.py, the icon helpers and camera those of
tools/render_magneta_icons.py: both files are loaded without their final
`main()` call (they render when imported), as tools/render_magneta_field.py does.
"""

import json
import math
import os
import sys
import types

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "magneta_grid")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = None
if "--only" in ARGS:
    ONLY = set(a for a in ARGS[ARGS.index("--only") + 1:] if not a.startswith("--"))
JOBS = [a for a in ARGS if a in ("sprites", "icons", "beauty", "items", "tech")] or \
    ["sprites", "icons", "beauty", "items", "tech"]


def load_without_main(filename, module_name):
    """Executes a render script without its trailing `main()` call; returns its globals."""
    path = os.path.join(HERE, filename)
    with open(path, encoding="utf-8") as f:
        src = f.read()
    body, tail = src.rstrip().rsplit("\n", 1)
    assert tail.strip() == "main()", filename + " no longer ends with main()"
    ns = {"__file__": path, "__name__": module_name}
    exec(compile(body, path, "exec"), ns)
    return ns


_B = load_without_main("render_magneta_buildings.py", "magneta_buildings_lib")
_I = load_without_main("render_magneta_icons.py", "magneta_icons_lib")
_B["RAW"] = RAW
_I["RAW"] = RAW
B = types.SimpleNamespace(**_B)  # buildings: helpers, materials, passes
I = types.SimpleNamespace(**_I)  # items and technologies: helpers, materials, camera

VIOLET, GREEN = B.VIOLET, B.GREEN
PALE = (0.86, 0.82, 1.0)  # the flywheel's glow, tinted by the game
FRAMES = 16
DIRECTIONS = 32
SUN_DIR = (0.7, -0.25, -0.7)  # the sun of render_magneta_buildings.setup_projection
WIRES = {}  # wire points of the transformer station, filled by its build


# ---------------------------------------------------------------- materials

def clear_glass():
    if B.cached("grid-glass"):
        return B.cached("grid-glass")
    m, nodes, links, b = B.new_mat("grid-glass")
    b.inputs["Base Color"].default_value = (0.90, 0.93, 1.0, 1)
    b.inputs["Roughness"].default_value = 0.0
    b.inputs["Transmission Weight"].default_value = 1.0
    # a thin sight glass: a low index keeps its reflection from hiding the rotor
    b.inputs["IOR"].default_value = 1.05
    return m


def cast_resin():
    """The amber epoxy-and-mica skin of a dry transformer coil."""
    if B.cached("cast-resin"):
        return B.cached("cast-resin")
    m, nodes, links, b = B.new_mat("cast-resin")
    b.inputs["Base Color"].default_value = (0.78, 0.42, 0.12, 1)
    b.inputs["Roughness"].default_value = 0.18
    b.inputs["Transmission Weight"].default_value = 0.55
    b.inputs["IOR"].default_value = 1.52
    b.inputs["Coat Weight"].default_value = 0.8
    return m


def mica_line():
    return c.plain((0.80, 0.62, 0.32), 0.3, "mica-line")


def fibreglass():
    """Glass-fibre tube: pale, and nothing magnetic near the sensors."""
    return c.plain((0.78, 0.74, 0.64), 0.35, "fibreglass")


# ---------------------------------------------------------------- the buildings

def flywheel(rng, t, spark):
    """Volant d'inertie (2x2): a ribbed steel vacuum vessel; through its glass
    lid a polished rotor spins (one marking per loop) under a four-armed spider
    that carries the top magnetic bearing, its gap glowing. Chase lamps run on
    the spider's tips; motor-generator terminals, vacuum pump, control post."""
    h = B.iron_plinth(1.8)
    iron, steel, copper = B.iron(), B.steel(), B.copper()
    vessel = c.metal((0.19, 0.20, 0.23), 0.32, "vessel")
    R, H = 0.6, 0.9
    z0, z1 = h, h + H
    c.cylinder(0.67, 0.07, (0, 0, z0), iron, segments=64, bevel=0.02)
    B.tub(R - 0.04, R, z0 + 0.07, z1, c.metal((0.12, 0.12, 0.14), 0.5, "vessel-inner"), vessel)
    c.cylinder(R - 0.04, 0.02, (0, 0, z1 - 0.2), iron, segments=64)  # floor under the rotor
    for z in (z0 + 0.14, z0 + H * 0.52):
        B.torus(R + 0.005, 0.024, (0, 0, z), copper, segments=96, minor_segments=8)
    for k in range(12):
        a = 2 * math.pi * k / 12 + math.pi / 12
        B.box_at((0.05, 0.06, H - 0.16), ((R + 0.02) * math.cos(a), (R + 0.02) * math.sin(a), z0 + 0.07 + (H - 0.07) / 2),
                 vessel, rotation=(0, 0, a), bevel=0.01)
    I.ring(R + 0.07, R - 0.07, 0.07, (0, 0, z1 - 0.02), iron)
    for k in range(16):
        a = 2 * math.pi * k / 16
        B.prism(0.02, 0.022, ((R + 0.025) * math.cos(a), (R + 0.025) * math.sin(a), z1 + 0.05), steel, bevel=0.004)
    # the rotor, spinning: polished steel, copper inlays, ferrite blocks, a lit rim
    parts = []
    p = B.pivot(Vector((0, 0, 0)))
    zr = z1 - 0.13
    rotor = c.metal((0.62, 0.62, 0.66), 0.3, "rotor")
    with B.collect(parts):
        c.cylinder(R - 0.1, 0.14, (0, 0, zr), rotor, segments=96, bevel=0.01)
        c.cylinder(0.16, 0.04, (0, 0, zr + 0.14), steel, segments=48)
        for k in range(6):
            a = 2 * math.pi * k / 6
            B.box_at((0.26, 0.045, 0.012), (0.3 * math.cos(a), 0.3 * math.sin(a), zr + 0.145), copper,
                     rotation=(0, 0, a), bevel=0.003)
            b = a + math.pi / 6
            B.box_at((0.08, 0.1, 0.014), (0.42 * math.cos(b), 0.42 * math.sin(b), zr + 0.145), B.magnetite(),
                     rotation=(0, 0, b), bevel=0.004)
        B.torus(R - 0.1, 0.012, (0, 0, zr + 0.13), B.lamp("lamp-rotor-rim", PALE, 1.5), segments=96, minor_segments=8)
    B.attach(parts, p)
    p.rotation_euler = (0, 0, -2 * math.pi * t / 6)
    glass = c.cylinder(R - 0.06, 0.012, (0, 0, z1 + 0.025), clear_glass(), segments=96)
    glass.visible_shadow = False
    # the spider and the top bearing: a wound stator, its gap glowing, a brass cap
    for a in (math.pi / 4, 3 * math.pi / 4):
        B.box_at((2 * R + 0.1, 0.07, 0.06), (0, 0, z1 + 0.08), iron, rotation=(0, 0, a), bevel=0.01)
    c.cylinder(0.2, 0.08, (0, 0, z1 + 0.05), steel, segments=48, bevel=0.01)
    B.torus(0.17, 0.055, (0, 0, z1 + 0.19), B.winding("bearing-wire", "angle", 40), segments=64, minor_segments=16)
    c.cylinder(0.1, 0.16, (0, 0, z1 + 0.13), steel, segments=48)
    B.sphere(0.1, (0, 0, z1 + 0.29), B.brass(), scale=(1, 1, 0.45))
    gap = B.emissive("glow-bearing-gap", PALE, 2.0 + 0.6 * math.sin(2 * math.pi * t))
    B.torus(0.122, 0.009, (0, 0, z1 + 0.255), gap, segments=64, minor_segments=8)
    for k in range(4):  # chase lamps at the spider tips, one bright at a time
        a = math.pi / 4 + k * math.pi / 2
        bright = 3.0 if k == int(t * 4) % 4 else 0.5
        B.sphere(0.03, ((R + 0.03) * math.cos(a), (R + 0.03) * math.sin(a), z1 + 0.13),
                 B.lamp("lamp-chase-%d" % k, PALE, bright), segments=12, rings=8)
    # motor-generator terminals (front left), into the vessel
    for k, (x, y) in enumerate(((-0.78, -0.56), (-0.56, -0.78))):
        tip = B.insulator(x, y, h, rings=3, r=0.055)
        B.curve_path([tuple(tip), (x * 0.85, y * 0.85, z0 + 0.5), (x * 0.7, y * 0.7, z0 + 0.35)], 0.022, copper, "bus")
    # vacuum pump (back left), its line into the vessel
    B.box_at((0.26, 0.2, 0.12), (-0.68, 0.66, h + 0.06), iron)
    B.cyl_at(0.08, 0.22, (-0.68, 0.66, h + 0.2), B.winding("pump-wire", "x", 18), rotation=(0, math.pi / 2, 0))
    B.curve_path([(-0.6, 0.62, h + 0.25), (-0.5, 0.5, h + 0.45), (-0.42, 0.42, z0 + 0.62)], 0.03, steel, "vacuum-line")
    B.gauge(-0.43, -0.43, z0 + 0.62, facing=(-0.7, -0.7), colour=PALE, r=0.05)
    # capacitors (back right) that smooth what the generator gives back
    for k, (x, y) in enumerate(((0.62, 0.74), (0.76, 0.6))):
        c.cylinder(0.07, 0.3, (x, y, h), B.black_glass(), segments=32, bevel=0.01)
        c.cylinder(0.05, 0.03, (x, y, h + 0.3), copper, segments=24)
    B.rod((0.62, 0.74, h + 0.33), (0.76, 0.6, h + 0.33), 0.012, copper)
    # control post (front right): panel and a charge bar
    B.box_at((0.24, 0.18, 0.44), (0.7, -0.66, h + 0.22), iron)
    B.control_panel(0.7, -0.76, h + 0.32, 0.18, 0.16, (PALE, PALE))
    for k in range(4):
        B.box_at((0.035, 0.02, 0.035), (0.78, -0.76, h + 0.06 + k * 0.05), B.lamp("lamp-charge", PALE, 1.8), bevel=0.004)
    B.light((0, -0.3, z1 + 0.6), 6, PALE, 0.3)


def magnetometer(rng, t, spark):
    """Magnétomètre (3x3): on a basalt plinth inlaid with a brass compass rose,
    a brass column (no iron near the sensors) carries a turning head: a long
    fibreglass boom with a fluxgate sensor at each end (a gradiometer), held
    by copper stays from a short mast. A chart recorder traces the anomaly;
    drill cores of magnetite wait in a tray. `t` is the boom's orientation,
    turning clockwise from north."""
    h = B.basalt_plinth(2.8, rng)
    brass, copper, steel = B.brass(), B.copper(), B.steel()
    # the compass rose on the plinth
    B.torus(1.2, 0.02, (0, 0, h + 0.004), brass, segments=128, minor_segments=8)
    B.torus(1.02, 0.01, (0, 0, h + 0.004), brass, segments=128, minor_segments=6)
    north = c.plain((0.62, 0.08, 0.05), 0.45, "rose-north")
    for k in range(8):
        a = math.pi / 2 - k * math.pi / 4  # k = 0: north (+y)
        length = 0.5 if k % 2 == 0 else 0.3
        r = 1.02 + length / 2 - 0.08
        mat = north if k == 0 else brass
        B.box_at((length, 0.05, 0.014), (r * math.cos(a), r * math.sin(a), h + 0.007), mat,
                 rotation=(0, 0, a), bevel=0.004)
    # the column and the turntable
    c.cylinder(0.44, 0.1, (0, 0, h), B.black_glass(), segments=48, bevel=0.02)
    c.cylinder(0.26, 0.78, (0, 0, h + 0.1), brass, segments=64)
    for z in (h + 0.32, h + 0.62):
        B.torus(0.265, 0.025, (0, 0, z), copper, segments=64, minor_segments=8)
    c.cylinder(0.34, 0.06, (0, 0, h + 0.88), brass, segments=64, bevel=0.01)
    zt = h + 0.94
    # the turning head: boom, sensors, mast and stays
    parts = []
    p = B.pivot(Vector((0, 0, 0)))
    L, zb = 1.32, zt + 0.2
    with B.collect(parts):
        c.cylinder(0.24, 0.2, (0, 0, zt), brass, segments=64, bevel=0.01)
        B.box_at((0.3, 0.2, 0.14), (0.22, 0, zt + 0.27), c.metal((0.30, 0.24, 0.16), 0.35, "head-box"), bevel=0.015)
        B.sphere(0.025, (0.22, -0.105, zt + 0.3), B.lamp("lamp-head", GREEN, 2.5), segments=12, rings=8)
        for dx in (-0.05, 0.05):
            B.rod((dx, -L, zb), (dx, L, zb), 0.034, fibreglass())
        for k in range(-4, 5):
            y = k * L / 4.5
            B.rod((-0.05, y, zb), (0.05, y, zb), 0.016, fibreglass())
            if k != 4:
                B.rod((-0.05, y, zb), (0.05, y + L / 4.5, zb), 0.011, fibreglass())
        B.rod((0, 0, zt + 0.2), (0, 0, zt + 0.95), 0.032, brass)
        tip = B.insulator(0, 0, zt + 0.95, rings=2, r=0.05)
        for s in (-1, 1):
            for f in (1.0, 0.55):
                B.rod(tuple(tip), (0, s * L * f, zb + 0.02), 0.006, copper)
            # the fluxgate sensor: a brass capsule round a wound ring core
            y = s * (L + 0.1)
            B.cyl_at(0.105, 0.4, (0, y, zb), brass, rotation=(math.pi / 2, 0, 0), segments=48)
            B.cyl_at(0.113, 0.15, (0, y, zb), B.winding("fluxgate-wire", "z", 30), rotation=(math.pi / 2, 0, 0),
                     segments=48)
            B.sphere(0.105, (0, y + s * 0.2, zb), B.black_glass(), segments=32, rings=16)
            B.sphere(0.034, (0, y + s * 0.31, zb), B.lamp("lamp-sensor-%d" % s, GREEN if s > 0 else VIOLET, 3.0),
                     segments=12, rings=8)
            B.curve_path([(0.1, 0, zt + 0.22), (0.07, s * L * 0.5, zb - 0.04), (0.04, s * (L - 0.05), zb - 0.02)],
                         0.01, B.rubber(), "sensor-cable")
    B.attach(parts, p)
    p.rotation_euler = (0, 0, -2 * math.pi * t)
    # the chart recorder (front left): a lit trace with a bump over the deposit
    rx, ry = -1.0, -0.98
    B.box_at((0.52, 0.32, 0.5), (rx, ry, h + 0.25), c.metal((0.30, 0.24, 0.16), 0.35, "head-box"), bevel=0.015)
    B.box_at((0.4, 0.02, 0.24), (rx, ry - 0.16, h + 0.32), B.black_glass(), bevel=0.005)
    trace = B.emissive("glow-trace", GREEN, 2.5)
    pts = []
    for i in range(41):
        s = i / 40
        bump = 0.075 * math.exp(-((s - 0.62) / 0.09) ** 2)
        pts.append((rx - 0.18 + 0.36 * s, ry - 0.175, h + 0.26 + 0.012 * math.sin(s * 37) + bump))
    B.curve_path(pts, 0.004, trace, "trace", smooth=False)
    B.cyl_at(0.05, 0.4, (rx, ry + 0.04, h + 0.55), c.plain((0.88, 0.86, 0.78), 0.8, "chart-paper"),
             rotation=(0, math.pi / 2, 0), segments=24)
    B.cable([(rx + 0.2, ry + 0.16, h + 0.08), (-0.5, -0.45, h + 0.03), (-0.2, -0.32, h + 0.12)])
    # drill cores of magnetite in a tray (front right)
    B.box_at((0.56, 0.3, 0.05), (0.98, -1.0, h + 0.025), steel, bevel=0.01)
    for k in range(3):
        B.cyl_at(0.04, 0.48, (0.98, -1.09 + k * 0.09, h + 0.09), B.magnetite(), rotation=(0, math.pi / 2, 0),
                 segments=24)
    B.light((0, -0.4, zt + 1.0), 10, GREEN, 0.4)


def transformer_station(rng, t, spark):
    """Poste de transformation (2x2): a three-limb dry-type transformer, its
    laminated core banded by steel clamps, three amber cast-resin coils with
    the copper of the low-voltage winding showing at the top. Three bushings
    of black glass carry the wires; low-voltage bars run to a cabinet in front.
    Records the wire points in WIRES."""
    h = B.iron_plinth(1.8)
    iron, steel, copper = B.iron(), B.steel(), B.copper()
    core = c.metal((0.15, 0.15, 0.17), 0.42, "core")
    yc = 0.12
    zc0, zc1 = h + 0.14, h + 1.12
    for y in (yc - 0.22, yc + 0.22):  # base channels
        B.box_at((1.55, 0.1, 0.14), (0, y, h + 0.07), iron, bevel=0.01)
    for z in (zc0 + 0.09, zc1 - 0.09):  # yokes, with the mica between the sheets showing on top and front
        B.box_at((1.4, 0.26, 0.18), (0, yc, z), core, bevel=0.01)
        for k in range(7):
            B.box_at((1.402, 0.004, 0.182), (0, yc - 0.12 + k * 0.04, z), mica_line(), bevel=0)
    limbs = (-0.47, 0.0, 0.47)
    for x in limbs:
        B.box_at((0.2, 0.24, zc1 - zc0 - 0.36), (x, yc, (zc0 + zc1) / 2), core, bevel=0.005)
    # clamps: steel beams in front of and behind the yokes, through-bolts, lifting lugs
    for z in (zc0 + 0.09, zc1 - 0.09):
        for s in (-1, 1):
            B.box_at((1.5, 0.05, 0.15), (0, yc + s * 0.16, z), steel, bevel=0.01)
        for x in (-0.68, -0.235, 0.235, 0.68):
            B.rod((x, yc - 0.2, z), (x, yc + 0.2, z), 0.018, iron)
    for x in (-0.68, 0.68):
        I.torus(0.06, 0.016, (x, yc, zc1 + 0.06), steel, rotation=(math.pi / 2, 0, 0), segments=24)
    # the coils: amber resin outside, cooling spacers, copper inside showing at the top
    zl0, zl1 = zc0 + 0.2, zc1 - 0.2
    seam = B.emissive("glow-violet-seam", VIOLET, 1.2)
    for x in limbs:
        c.cylinder(0.2, zl1 - zl0, (x, yc, zl0), cast_resin(), segments=64, bevel=0.02)
        c.cylinder(0.15, zl1 - zl0 + 0.02, (x, yc, zl0 - 0.01), B.winding("lv-wire", "z", 16), segments=48)
        for z in (zl0 + 0.12, (zl0 + zl1) / 2, zl1 - 0.12):
            B.torus(0.203, 0.012, (x, yc, z), cast_resin(), segments=64, minor_segments=8)
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            B.box_at((0.03, 0.03, zl1 - zl0), (x + 0.212 * math.cos(a), yc + 0.212 * math.sin(a), (zl0 + zl1) / 2),
                     B.black_glass(), bevel=0.004)
        B.torus(0.175, 0.006, (x, yc, zl1 + 0.005), seam, segments=64, minor_segments=6)
        # low-voltage bar down to the cabinet
        B.curve_path([(x, yc - 0.2, zl0 + 0.15), (x, yc - 0.42, zl0 + 0.05), (x * 0.8, -0.66, h + 0.32)], 0.02, copper,
                     "lv-bar")
    # the bushings on the top yoke: copper in the middle (taller), red and green on the sides
    tips = {}
    for x, key, rings in ((-0.47, "red", 5), (0.0, "copper", 7), (0.47, "green", 5)):
        c.cylinder(0.08, 0.05, (x, yc, zc1), steel, segments=24)
        tip = B.insulator(x, yc, zc1 + 0.05, rings=rings, r=0.075)
        tips[key] = tip
        B.rod((x + 0.12, yc - 0.1, zl1 - 0.02), (x + 0.06, yc, zc1 + 0.1), 0.014, copper)
    corona = B.emissive("glow-corona", VIOLET, 1.0, alpha=0.3)
    with B.only_glow():
        for tip in tips.values():
            B.sphere(0.06, tuple(tip), corona, segments=16, rings=8).visible_shadow = False
    WIRES.clear()
    WIRES.update({key: tuple(tip) for key, tip in tips.items()})
    # low-voltage cabinet in front, temperature monitor on the right
    B.box_at((1.3, 0.2, 0.32), (0, -0.72, h + 0.16), iron)
    for x in (-0.4, 0.0, 0.4):
        B.box_at((0.2, 0.012, 0.14), (x, -0.825, h + 0.2), B.black_glass(), bevel=0.003)
    B.box_at((0.14, 0.01, 0.09), (0.55, -0.826, h + 0.2), c.plain((0.85, 0.65, 0.08), 0.5, "warning-plate"),
             bevel=0.003)
    B.box_at((0.2, 0.14, 0.5), (-0.76, 0.66, h + 0.25), iron)
    B.control_panel(-0.76, 0.58, h + 0.38, 0.16, 0.16, (GREEN, VIOLET))
    B.light((0, -0.6, zc1 + 0.6), 10, VIOLET, 0.4)


# name: (build, size, canvas tiles, moving parts (colour frames), glow frames) - as render_magneta_buildings
BUILDINGS = {
    "magneta-flywheel": (flywheel, 2, 6, True, True),
    "magneta-magnetometer": (magnetometer, 3, 9, True, True),
    "magneta-transformer-station": (transformer_station, 2, 9, False, False),
}
_B["BUILDINGS"] = BUILDINGS


# ---------------------------------------------------------------- item icons

def icon_magnetic_bearing():
    """An active magnetic bearing: a stator ring with eight wound poles round a
    laminated sleeve on a steel shaft; the shaft floats, the gap glows violet;
    a ferrite ring on top carries the weight."""
    I.ring(0.92, 0.64, 0.34, (0, 0, 0), I.dark_steel())
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        I.obox((0.2, 0.15, 0.3), (0.54 * math.cos(a), 0.54 * math.sin(a), 0.17), I.dark_steel(), rotation=(0, 0, a))
        I.obox((0.12, 0.23, 0.33), (0.56 * math.cos(a), 0.56 * math.sin(a), 0.17), I.enamel(), rotation=(0, 0, a),
               bevel=0.035)
    c.cylinder(0.3, 0.34, (0, 0, 0.0), I.dark_steel(), segments=64)
    for k in range(5):
        I.torus(0.301, 0.004, (0, 0, 0.04 + k * 0.065), c.plain((0.80, 0.62, 0.32), 0.3, "mica-line"), segments=64)
    c.cylinder(0.16, 1.05, (0, 0, -0.3), I.steel(0.1), segments=64)
    I.ring(0.58, 0.36, 0.07, (0, 0, 0.34), I.ferrite())
    I.torus(0.355, 0.007, (0, 0, 0.35), I.emission(VIOLET, 6, "bearing-gap"), segments=96)
    c.point((0, -0.5, 0.9), 25, colour=VIOLET, radius=0.3)


def transformer_core():
    """Single-phase core-type transformer: a laminated window core (mica lines
    between the sheets), a primary bobbin on one limb and a finer secondary on
    the other, brass terminals."""
    core = I.dark_steel()
    mica = c.plain((0.80, 0.62, 0.32), 0.3, "mica-line")
    for x in (-0.47, 0.47):
        I.obox((0.24, 0.34, 1.0), (x, 0, 0.5), core, bevel=0.01)
    for z in (0.11, 0.89):
        I.obox((1.18, 0.34, 0.22), (0, 0, z), core, bevel=0.01)
        for k in range(7):
            I.obox((1.182, 0.004, 0.222), (0, -0.15 + k * 0.05, z), mica, bevel=0)
    I.group(lambda: I.bobbin(0.27, 0.16, 0.56, 0.24, mat_wire=I.enamel(), turns=16), (-0.47, 0, 0.22))
    I.group(lambda: I.bobbin(0.27, 0.16, 0.56, 0.23, mat_wire=I.copper(), turns=30), (0.47, 0, 0.22))
    for x in (-0.62, -0.32, 0.32, 0.62):
        c.cylinder(0.035, 0.1, (x, -0.2, 0.0), I.brass(), segments=16)
        c.cylinder(0.05, 0.02, (x, -0.2, 0.1), I.brass(), segments=6)
    for x0, x1 in ((-0.62, -0.55), (-0.32, -0.38), (0.32, 0.38), (0.62, 0.55)):
        I.curve_path([(x0, -0.2, 0.12), (x1, -0.22, 0.2), (x1, -0.18, 0.3)], 0.012,
                     I.enamel() if x0 < 0 else I.copper(), "lead")


def icon_transformer():
    transformer_core()
    c.point((-0.4, -0.8, 1.2), 20, colour=(1.0, 0.85, 0.7), radius=0.4)


ICONS = {
    "magneta-magnetic-bearing": icon_magnetic_bearing,
    "magneta-transformer": icon_transformer,
}


# ---------------------------------------------------------------- technology pictures

def tech_flywheels():
    """A polished rotor between two magnetic bearings, the gaps glowing, light
    streaks round its rim: it spins on nothing."""
    rotor = I.steel(0.12)
    c.cylinder(0.85, 0.24, (0, 0, 0.3), rotor, segments=128, bevel=0.02)
    for k in range(6):
        a = 2 * math.pi * k / 6
        I.obox((0.4, 0.06, 0.012), (0.45 * math.cos(a), 0.45 * math.sin(a), 0.545), I.copper(), rotation=(0, 0, a))
        b = a + math.pi / 6
        I.obox((0.12, 0.15, 0.014), (0.66 * math.cos(b), 0.66 * math.sin(b), 0.545), I.ferrite(), rotation=(0, 0, b))
    c.cylinder(0.12, 1.5, (0, 0, -0.35), I.steel(0.15), segments=48)
    gap = I.emission(VIOLET, 6, "fly-gap")
    for z in (-0.15, 0.78):
        I.ring(0.34, 0.16, 0.18, (0, 0, z), I.dark_steel())
        I.torus(0.26, 0.075, (0, 0, z + 0.09), I.enamel(), segments=64)
        I.torus(0.15, 0.006, (0, 0, z + (0.18 if z > 0 else 0.0)), gap, segments=64)
    streak = I.emission((0.85, 0.75, 1.0), 4, "fly-streak")
    for k, (start, span, r) in enumerate(((0.2, 1.4, 0.92), (2.3, 1.1, 0.95), (4.0, 1.6, 0.9))):
        pts = [(r * math.cos(start + span * i / 24), r * math.sin(start + span * i / 24), 0.42) for i in range(25)]
        I.curve_path(pts, 0.008 - 0.002 * k, streak, "streak").visible_shadow = False
    c.point((0, -0.6, 1.2), 30, colour=VIOLET, radius=0.4)


def tech_magnetometry():
    """A basalt slab with the contour lines of a magnetic anomaly glowing green
    round a half-buried magnetite lump; a fluxgate sensor hangs above it."""
    c.cylinder(1.25, 0.12, (0, 0, -0.12),
               I.principled("basalt", (0.10, 0.10, 0.11), 0.7, bump=0.3, bump_scale=20), segments=6, bevel=0.03)
    line = I.emission(GREEN, 3.5, "contour")
    cx, cy = 0.25, 0.1
    for k in range(5):
        r = 0.25 + k * 0.19
        pts = []
        for i in range(49):
            a = 2 * math.pi * i / 48
            wob = 1 + 0.08 * math.sin(3 * a + k) + 0.05 * math.sin(5 * a - k)
            pts.append((cx + r * wob * 1.15 * math.cos(a), cy + r * wob * 0.85 * math.sin(a), 0.004))
        I.curve_path(pts, 0.008 if k else 0.012, line, "contour", smooth=False).visible_shadow = False
    I.rock(0.2, (cx, cy, 0.02), I.lodestone(), seed=3, scale=(1.2, 1.0, 0.7))
    # the sensor: a brass capsule round a wound ring core, on its cable
    sx, sy, sz = -0.35, -0.15, 0.85
    tilt = (0, math.pi / 2 - 0.35, 0.4)
    I.group(lambda: (c.cylinder(0.11, 0.5, (0, 0, -0.25), I.brass(), segments=48),
                     c.cylinder(0.118, 0.18, (0, 0, -0.09), B.winding("fluxgate-wire", "z", 30), segments=48),
                     I.sphere(0.11, (0, 0, 0.25), I.black_glass()),
                     I.sphere(0.04, (0, 0, 0.36), I.emission(GREEN, 6, "sensor-tip"))),
            (sx, sy, sz), tilt)
    I.curve_path([(sx - 0.2, sy, sz + 0.08), (sx - 0.5, sy + 0.2, sz + 0.5), (sx - 0.6, sy + 0.4, sz + 0.9)], 0.015,
                 c.plain((0.015, 0.015, 0.016), 0.45, "rubber"), "cable")
    field = I.emission(VIOLET, 2.5, "anomaly-field")
    for k in range(3):
        a = 0.6 + k * 0.5
        pts = [(cx + 0.15 * math.cos(a), cy + 0.15 * math.sin(a), 0.1),
               (cx + 0.35 * math.cos(a), cy + 0.35 * math.sin(a), 0.45),
               (cx + 0.2 * math.cos(a) - 0.2, cy + 0.2 * math.sin(a), 0.8)]
        I.curve_path(pts, 0.006, field, "field").visible_shadow = False
    c.point((cx, cy - 0.3, 0.6), 20, colour=GREEN, radius=0.3)


def tech_high_voltage():
    """The transformer, two tall bushings on its top yoke, a violet arc between them."""
    transformer_core()
    tips = []
    for x in (-0.47, 0.47):
        c.cylinder(0.035, 0.55, (x, 0, 1.0), I.black_glass(), segments=24)
        for k in range(6):
            c.cylinder(0.11 - 0.006 * k, 0.03, (x, 0, 1.04 + k * 0.08), I.black_glass(), segments=32, bevel=0.008)
        I.sphere(0.06, (x, 0, 1.58), I.copper())
        tips.append((x, 0, 1.6))
    I.arc((tips[0][0] + 0.06, 0, 1.62), (tips[1][0] - 0.06, 0, 1.62), 7, colour=VIOLET, thick=0.014, jag=0.06,
          bow=(0, 0, 0.22), light=30, branches=2)


TECHS = {
    "magneta-flywheels": tech_flywheels,
    "magneta-magnetometry": tech_magnetometry,
    "magneta-high-voltage": tech_high_voltage,
}
PITCH = {"magneta-magnetometry": 48}


# ---------------------------------------------------------------- jobs

def wanted(name):
    return ONLY is None or name in ONLY


def screen_points(p):
    """A model point and its shadow in Factorio screen tiles (y down), for SUN_DIR."""
    k = -SUN_DIR[1] / -SUN_DIR[2]
    wire = [round(p[0], 4), round(-(p[1] + p[2]), 4)]
    shadow = [round(p[0] + math.sqrt(2) * p[2] * (SUN_DIR[0] / -SUN_DIR[2]), 4), round(-(p[1] - k * p[2]), 4)]
    return wire, shadow


def clean(out):
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))


def job_sprites():
    for name, (fn, size, canvas, moving, glowing) in BUILDINGS.items():
        if not wanted(name):
            continue
        out = os.path.join(RAW, name)
        clean(out)
        if name == "magneta-magnetometer":
            # the radar's rotated picture: every pass for every direction of the boom
            for frame in range(DIRECTIONS):
                scene, ground = B.setup_projection(name, frame / DIRECTIONS, frame, canvas)
                B.pass_colour(scene, ground, os.path.join(out, "color-%02d.png" % frame), 96)
                B.pass_shadow(scene, ground, os.path.join(out, "shadow-%02d.png" % frame))
                B.pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)
            continue
        scene, ground = B.setup_projection(name, 0.0, 0, canvas)
        B.pass_colour(scene, ground, os.path.join(out, "color.png"))
        B.pass_shadow(scene, ground, os.path.join(out, "shadow.png"))
        B.pass_glow(scene, ground, os.path.join(out, "glow.png"))
        if WIRES and name == "magneta-transformer-station":
            wire, shadow = {}, {}
            for key, p in WIRES.items():
                wire[key], shadow[key] = screen_points(p)
            with open(os.path.join(out, "wires.json"), "w", encoding="utf-8") as f:
                json.dump({"wire": wire, "shadow": shadow}, f)
        if moving or glowing:
            for frame in range(FRAMES):
                scene, ground = B.setup_projection(name, frame / FRAMES, frame, canvas)
                if moving:
                    B.pass_colour(scene, ground, os.path.join(out, "color-%02d.png" % frame), 96)
                B.pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)


def main():
    _B["ONLY"] = ONLY
    if "sprites" in JOBS:
        job_sprites()
    if "icons" in JOBS:
        B.job_icons()
    if "beauty" in JOBS:
        B.job_beauty()
    if "items" in JOBS:
        for name, build in ICONS.items():
            if wanted(name):
                I.icon(name, build)
    if "tech" in JOBS:
        for name, build in TECHS.items():
            if wanted(name):
                I.icon(name, build, "tech", PITCH.get(name, 35))
    print("RENDERED", ", ".join(JOBS))


main()
