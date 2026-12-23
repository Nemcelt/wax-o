"""Renders the art of Magneta's act III (module `magneta_field`) with Blender 5.2:
the sintering furnace, the levitation melter, Magneta's shuttle silo, their
item icons and technology pictures.

Usage (normally through tools/make_magneta_field.py):
  blender --background --factory-startup --python tools/render_magneta_field.py -- \
      [sprites] [icons] [beauty] [items] [tech] [--only name...] [--fast]

Raw renders go to tools/build/raw/magneta_field/:
  <building>/color.png, shadow.png, glow.png, color-NN.png, glow-NN.png
  icons/<name>.png (buildings and items), tech/<name>.png, beauty/<name>.png

The building helpers, materials and Factorio-projection passes are those of
tools/render_magneta_buildings.py, the icon helpers and camera those of
tools/render_magneta_icons.py: both files are loaded without their final
`main()` call (they render when imported), so Magneta keeps one look.
"""

import math
import os
import random
import sys
import types

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "magneta_field")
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

VIOLET, GREEN, COPPER = B.VIOLET, B.GREEN, B.COPPER
TITANIUM_LIGHT = (1.0, 0.86, 0.62)
EMISSIVE = B.EMISSIVE  # same list: fresh() clears it, set_glow() scales it


# ---------------------------------------------------------------- materials

def molten_titanium(name, phase, strength=3.2):
    """Molten titanium: white-gold currents under a pale amber skin; `phase`
    slides the noise on a circle so frames loop. Name starts with molten- (glow)."""
    m, nodes, links, b = B.new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Location"].default_value = (0.3 * math.cos(2 * math.pi * phase),
                                                0.3 * math.sin(2 * math.pi * phase), 0)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 9
    n.inputs["Detail"].default_value = 5
    n.inputs["Distortion"].default_value = 1.2
    links.new(mapping.outputs[0], n.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (1.0, 0.55, 0.18, 1)
    els[1].position, els[1].color = 0.68, (1.0, 0.97, 0.88, 1)
    e = els.new(0.5)
    e.color = (1.0, 0.82, 0.5, 1)
    links.new(n.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Emission Color"])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["Metallic"].default_value = 0.6
    return m


def hot_part(name, strength=1.6, colour=(1.0, 0.42, 0.10)):
    """A just-sintered part, still red hot (name starts with hot-: glow)."""
    if B.cached(name):
        return B.cached(name)
    m, nodes, links, b = B.new_mat(name)
    b.inputs["Base Color"].default_value = (0.25, 0.07, 0.03, 1)
    b.inputs["Emission Color"].default_value = (*colour, 1)
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    b.inputs["Roughness"].default_value = 0.6
    b.inputs["Metallic"].default_value = 0.4
    return m


def nickel_plating():
    return c.metal((0.80, 0.79, 0.76), 0.12, "nickel-plating")


def titanium(name="pure-titanium"):
    return c.metal((0.80, 0.80, 0.84), 0.14, name)


def amber_varnish():
    if B.cached("amber-varnish"):
        return B.cached("amber-varnish")
    m, nodes, links, b = B.new_mat("amber-varnish")
    b.inputs["Base Color"].default_value = (1.0, 0.70, 0.30, 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.95
    b.inputs["IOR"].default_value = 1.52
    b.inputs["Coat Weight"].default_value = 1.0
    return m


# ---------------------------------------------------------------- shared pieces

def drop_mesh(centre, radius, t, mat, seed=3):
    """A wobbling molten drop: squashes and stretches twice per loop, ripples slide."""
    from mathutils import noise
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=radius)
    w = 2 * math.pi * t
    sq = 0.07 * math.sin(2 * w)
    off = Vector((math.cos(w), math.sin(w), 0)) * 0.6 + Vector((seed, 0, 0))
    for v in bm.verts:
        d = 1 + 0.045 * noise.noise(v.co * (3.0 / radius) + off)
        v.co.x *= d * (1 + sq * 0.5)
        v.co.y *= d * (1 + sq * 0.5)
        v.co.z *= d * (1 - sq)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(centre))
    return c.mesh_object("drop", bm, mat)


def stepped_dais(rng, outer=4.8, inner=3.6, step_h=0.2):
    """Two steps of basalt columns (as the Magneta Relay); returns the top height."""
    B.basalt_plinth(outer, rng, h=step_h, step=0.2)
    before = set(bpy.data.objects)
    B.basalt_plinth(inner, rng, h=step_h, step=0.2)
    for obj in set(bpy.data.objects) - before:
        obj.location.z += step_h
    return 2 * step_h


def capacitor_bank(x, y, h, n=4, r=0.11, height=0.55, spacing=0.27, axis="x"):
    B.box_at((spacing * n + 0.15, 0.4, 0.08) if axis == "x" else (0.4, spacing * n + 0.15, 0.08),
             (x, y, h + 0.04), B.iron())
    tops = []
    for i in range(n):
        d = -spacing * (n - 1) / 2 + i * spacing
        px, py = (x + d, y) if axis == "x" else (x, y + d)
        c.cylinder(r, height, (px, py, h + 0.08), B.black_glass(), segments=32, bevel=0.01)
        c.cylinder(r * 0.7, 0.05, (px, py, h + 0.08 + height), B.copper(), segments=24)
        tops.append((px, py, h + 0.13 + height))
    B.rod(tops[0], tops[-1], 0.022, B.copper())
    return tops


# ---------------------------------------------------------------- the buildings

def sintering_furnace(rng, t, spark):
    """Four de frittage (4x4): a great C-less electromagnet yoke, two copper
    coils on its pole pieces; between the poles the vacuum chamber, where a
    hydraulic press packs NdFeB powder while the field aligns the grains. The
    ram strokes once per loop; hot sintered blocks cool on the tray in front."""
    h = B.iron_plinth(3.8)
    iron, steel, copper = B.iron(), B.steel(), B.copper()
    yc, zc = 0.15, h + 1.15  # yoke plane, pole axis height
    # the yoke: two limbs, top and bottom beams (laminated look: thin steel strips)
    yoke = c.metal((0.17, 0.17, 0.20), 0.38, "yoke")
    for sx in (-1, 1):
        B.box_at((0.5, 0.7, 2.3), (sx * 1.5, yc, h + 1.15), yoke, bevel=0.03)
        for k in range(6):
            B.box_at((0.52, 0.72, 0.014), (sx * 1.5, yc, h + 0.25 + k * 0.36), steel, bevel=0.0)
    B.box_at((3.5, 0.55, 0.36), (0, yc + 0.08, h + 2.3 + 0.18), yoke, bevel=0.04)
    for x in (-1.1, -0.55, 0.55, 1.1):
        B.box_at((0.014, 0.57, 0.38), (x, yc + 0.08, h + 2.48), steel, bevel=0.0)
    B.box_at((3.5, 0.7, 0.28), (0, yc, h + 0.14), yoke, bevel=0.03)
    # pole pieces and coils
    yrot = (0, math.pi / 2, 0)
    for sx in (-1, 1):
        B.cyl_at(0.3, 0.6, (sx * 0.95, yc, zc), steel, rotation=yrot)
        B.cyl_at(0.2, 0.25, (sx * 0.58, yc, zc), c.metal((0.75, 0.75, 0.78), 0.1, "pole-tip"), rotation=yrot)
        B.cyl_at(0.62, 0.46, (sx * 1.0, yc, zc), B.winding("yoke-wire", "z", 34), rotation=yrot, segments=96)
        for dx in (-0.25, 0.25):
            B.cyl_at(0.66, 0.04, (sx * 1.0 + dx, yc, zc), B.black_glass(), rotation=yrot, segments=96, bevel=0.01)
        # coil leads down to the bus
        B.curve_path([(sx * 1.0, yc - 0.5, zc - 0.3), (sx * 1.0, yc - 0.6, h + 0.5), (sx * 0.7, yc - 0.55, h + 0.3)],
                     0.03, copper, "lead")
    # the vacuum chamber between the poles: steel bell, black glass band, violet viewport
    c.cylinder(0.38, 1.3, (0, yc, h + 0.28), steel, segments=64, bevel=0.02)
    B.torus(0.39, 0.035, (0, yc, h + 0.32), iron, segments=64)
    B.torus(0.39, 0.035, (0, yc, h + 1.56), iron, segments=64)
    c.cylinder(0.395, 0.22, (0, yc, zc - 0.11), B.black_glass(), segments=64)
    for k in range(12):  # flange bolts
        a = k * math.pi / 6
        B.sphere(0.025, (0.42 * math.cos(a), yc + 0.42 * math.sin(a), h + 1.56), steel, segments=8, rings=4)
    view = B.lamp("lamp-violet-view", VIOLET, 2.2 + 0.8 * math.sin(2 * math.pi * t))
    B.cyl_at(0.15, 0.06, (0, yc - 0.37, zc + 0.3), view, rotation=(math.pi / 2, 0, 0), segments=32)
    B.torus(0.16, 0.025, (0, yc - 0.4, zc + 0.3), B.brass(), rotation=(math.pi / 2, 0, 0), segments=32)
    seam = B.emissive("glow-violet-seam", VIOLET, 1.6)
    B.torus(0.4, 0.008, (0, yc, zc), seam, segments=96)
    # the press: hydraulic cylinder on the top beam, ram, crosshead, bellows
    c.cylinder(0.27, 0.75, (0, yc, h + 2.72), steel, segments=48, bevel=0.02)
    c.cylinder(0.3, 0.06, (0, yc, h + 3.47), iron, segments=48)
    B.sphere(0.05, (0.2, yc - 0.2, h + 3.2), B.lamp("lamp-green", GREEN), segments=12, rings=8)
    B.curve_path([(0.27, yc, h + 3.3), (0.6, yc + 0.3, h + 3.0), (1.1, yc + 0.45, h + 2.75)], 0.03, B.rubber(), "hose")
    stroke = 0.5 + 0.5 * math.cos(2 * math.pi * t)  # 1 = up, 0 = pressed
    zr = h + 1.68 + 0.35 * stroke
    B.rod((0, yc, h + 2.3), (0, yc, zr), 0.09, c.metal((0.85, 0.85, 0.88), 0.08, "ram"))
    B.box_at((0.62, 0.5, 0.07), (0, yc, zr), iron, bevel=0.01)
    for sx in (-1, 1):  # guide columns
        B.rod((sx * 0.26, yc, h + 1.58), (sx * 0.26, yc, h + 2.3), 0.035, steel)
    bel_h = zr - (h + 1.6)
    for k in range(5):
        B.torus(0.14, 0.03, (0, yc, h + 1.6 + bel_h * (k + 0.5) / 5), B.rubber(), segments=32, minor_segments=8)
    # vacuum pump and line at the back
    B.cyl_at(0.2, 0.5, (-0.9, 1.45, h + 0.3), B.winding("motor-wire", "x", 18), rotation=yrot)
    B.box_at((0.7, 0.4, 0.1), (-0.9, 1.45, h + 0.05), iron)
    B.curve_path([(-0.6, 1.45, h + 0.3), (-0.2, 1.0, h + 0.5), (0, yc + 0.38, h + 0.7)], 0.05, steel, "vacuum-line")
    capacitor_bank(0.9, 1.45, h, n=3)
    # the tray in front: sintered blocks, the newest still glowing
    ty = -1.35
    B.box_at((2.6, 0.62, 0.06), (-0.35, ty, h + 0.42), steel, bevel=0.01)
    for x in (-1.55, 0.85):
        for dy in (-0.25, 0.25):
            B.rod((x, ty + dy, h), (x, ty + dy, h + 0.4), 0.03, iron)
    hot = hot_part("hot-sintered", 1.4 + 0.4 * math.sin(2 * math.pi * t))
    plated = nickel_plating()
    for i in range(5):
        for j in range(2):
            x = -1.4 + i * 0.36
            mat = hot if i < 2 else (B.magnetite() if i < 4 else plated)
            B.box_at((0.24, 0.18, 0.12), (x, ty - 0.13 + j * 0.26, h + 0.51), mat, bevel=0.012)
    # control post on the east front
    B.box_at((0.36, 0.22, 0.6), (1.45, -1.35, h + 0.3), iron)
    B.control_panel(1.45, -1.47, h + 0.68, 0.3, 0.3, (GREEN, VIOLET))
    B.light((0, yc - 0.6, zc + 0.3), 18, VIOLET, 0.3)
    B.light((-0.9, ty - 0.3, h + 0.8), 12, (1.0, 0.45, 0.12), 0.3)
    # working: field arcs across the pole gaps, crackling
    for sx in (-1, 1):
        for k in range(2):
            B.arc((sx * 0.45, yc + spark.uniform(-0.12, 0.12), zc + spark.uniform(-0.12, 0.12)),
                  (sx * 0.39, yc - 0.1 + spark.uniform(-0.1, 0.1), zc + spark.uniform(-0.3, 0.3)), spark,
                  "violet" if k == 0 else "green", jag=0.3, segs=8, thickness=0.008, branches=0)
    B.aurora([(-1.2, yc + 0.3, h + 2.75), (0, yc + 0.5, h + 2.95), (1.2, yc + 0.3, h + 2.75)], 0.55, t, "aurora-sinter",
             fold=0.06)


def levitation_melter(rng, t, spark):
    """Creuset froid à lévitation (5x5), the monument: on a stepped basalt dais,
    a cold crucible of segmented water-cooled copper fingers inside a huge
    induction coil; a drop of molten titanium floats in its heart, touching
    nothing. Insulator pylons at the corners throw aurora arcs to the coil."""
    h = stepped_dais(rng)
    iron, steel, copper = B.iron(), B.steel(), B.copper()
    c.cylinder(1.45, 0.16, (0, 0, h), iron, segments=12, bevel=0.03)
    seam = B.emissive("glow-violet-seam", VIOLET, 1.6)
    B.torus(1.3, 0.014, (0, 0, h + 0.16), seam, segments=96)
    h += 0.16
    # water manifold ring and the segmented crucible fingers
    zc = h + 1.45  # drop centre
    B.torus(0.62, 0.06, (0, 0, h + 0.18), steel, segments=96)
    c.cylinder(0.3, 0.32, (0, 0, h), iron, segments=24)
    n_fingers = 18
    for k in range(n_fingers):
        a = 2 * math.pi * k / n_fingers
        pts = []
        for j in range(9):  # cup profile: from the stem, out and up
            s = j / 8
            r = 0.12 + 0.48 * math.sin(s * math.pi / 2)
            z = h + 0.32 + 1.15 * s ** 1.4
            pts.append((r * math.cos(a), r * math.sin(a), z))
        B.curve_path(pts, 0.045, copper, "finger")
        top = pts[-1]
        B.sphere(0.05, top, copper, segments=12, rings=6)
        # cooling tube from the manifold to each finger
        B.curve_path([(0.62 * math.cos(a), 0.62 * math.sin(a), h + 0.18),
                      (0.5 * math.cos(a), 0.5 * math.sin(a), h + 0.5), pts[3]], 0.014, steel, "cooling")
    # the great coil: thick copper tube, six turns, black glass spacer bars
    R = 0.98
    B.helix((0, 0), R, h + 0.7, h + 2.05, 4, 0.08, copper)
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        B.box_at((0.09, 0.09, 1.5), (1.08 * math.cos(a), 1.08 * math.sin(a), h + 1.4), B.black_glass())
        B.rod((1.08 * math.cos(a), 1.08 * math.sin(a), h + 0.6), (1.2 * math.cos(a), 1.2 * math.sin(a), h), 0.05, iron)
    B.torus(R, 0.03, (0, 0, h + 2.15), steel, segments=96)
    # coil leads to the capacitor bank and the power cabinet at the back
    for k, z in enumerate((h + 0.75, h + 2.05)):
        B.curve_path([(R, 0.0, z), (1.35, 0.6, h + 0.9 - 0.3 * k), (1.15, 1.55, h + 0.65)], 0.05, copper, "lead")
    capacitor_bank(1.1, 1.65, h - 0.16, n=4, axis="x")
    B.box_at((0.85, 0.55, 1.1), (-1.25, 1.55, h + 0.55), iron)
    B.control_panel(-1.25, 1.26, h + 0.7, 0.6, 0.55, (GREEN, (1.0, 0.75, 0.4), VIOLET))
    # four insulator pylons at the corners of the dais
    tips = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 1.85, sy * 1.85
            c.cylinder(0.2, 0.1, (x, y, 0.4), iron, segments=8)
            B.rod((x, y, 0.5), (x, y, 1.3), 0.06, iron)
            tips.append(B.insulator(x, y, 1.3, rings=6, r=0.11))
    # pure titanium ingots poured into moulds at the front step
    for i in range(3):
        x = -0.6 + i * 0.6
        B.box_at((0.42, 0.24, 0.1), (x, -2.15, 0.25), iron)
        B.box_at((0.34, 0.16, 0.06), (x, -2.15, 0.31), titanium() if i else hot_part("hot-titanium", 1.2,
                                                                                         (1.0, 0.75, 0.4)), bevel=0.02)
    # the drop: floating, bobbing and wobbling
    bob = 0.06 * math.sin(2 * math.pi * t)
    drop_mesh((0, 0, zc + bob), 0.3, t, molten_titanium("molten-titanium", t))
    halo = B.emissive("glow-titanium-halo", TITANIUM_LIGHT, 1.2, alpha=0.25)
    with B.only_glow():
        B.sphere(0.46, (0, 0, zc + bob), halo, segments=32, rings=16).visible_shadow = False
    B.light((0, -0.2, zc + bob), 120, TITANIUM_LIGHT, 0.3)
    B.light((0, -1.2, h + 2.4), 25, VIOLET, 0.5)
    # working: arcs from the pylons to the coil top, aurora over the monument
    for k, tip in enumerate(tips):
        a = math.atan2(tip.y, tip.x) + spark.uniform(-0.3, 0.3)
        B.arc(tuple(tip), (R * math.cos(a), R * math.sin(a), h + 2.1 + spark.uniform(-0.05, 0.1)), spark,
              "green" if k % 2 else "violet", jag=0.1, segs=16, branches=1)
    for k in range(2):
        a = spark.uniform(0, 2 * math.pi)
        B.arc((0.62 * math.cos(a), 0.62 * math.sin(a), h + 1.5), (0.3 * math.cos(a), 0.3 * math.sin(a), zc + bob),
              spark, "violet", jag=0.15, segs=10, thickness=0.007, branches=0)
    B.aurora([(-2.1, 0.7, h + 2.3), (-0.9, 1.3, h + 2.7), (0.5, 1.0, h + 2.6), (2.1, 1.4, h + 2.3)], 0.9, t,
             "aurora-melter-a")
    B.aurora([(-1.6, 1.5, h + 2.5), (0.0, 1.7, h + 2.8), (1.6, 1.5, h + 2.5)], 0.6, t + 0.41, "aurora-melter-b",
             fold=0.08)


SHUTTLE_H = 0.36                # top of the iron pad
SHUTTLE_BASE_Z = SHUTTLE_H + 0.3  # foot of the shuttle's hull


def magneta_ship():
    """Magneta's shuttle alone: dark iron hull, copper bands, nose and fins,
    black glass portholes."""
    copper = B.copper()
    base_z = SHUTTLE_BASE_Z
    # dark hull tapering up, copper bands, copper nose and fins
    hull = c.metal((0.10, 0.10, 0.115), 0.35, "shuttle-hull")
    c.cylinder(0.5, 2.7, (0, 0, base_z), hull, segments=96, r_top=0.42)
    for z in (0.35, 1.3, 2.25):
        r = 0.5 - 0.08 * z / 2.7 + 0.012
        c.cylinder(r, 0.12, (0, 0, base_z + z), copper, segments=96)
    c.cylinder(0.42, 0.75, (0, 0, base_z + 2.7), copper, segments=96, r_top=0.05)
    tip = B.insulator(0, 0, base_z + 3.43, rings=2, r=0.06)
    B.sphere(0.06, tuple(tip), B.lamp("lamp-violet", VIOLET), segments=16, rings=8)
    for z in (0.85, 1.8):  # portholes facing the camera
        r = 0.5 - 0.08 * z / 2.7
        B.cyl_at(0.11, 0.05, (0, -r, base_z + z), B.black_glass(), rotation=(math.pi / 2, 0, 0), segments=32)
        B.torus(0.12, 0.022, (0, -r - 0.01, base_z + z), B.brass(), rotation=(math.pi / 2, 0, 0), segments=32)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        fin = c.box((0.05, 0.42, 0.75), (0, 0, 0), copper, bevel=0.015)
        fin.location = (0.58 * math.cos(a), 0.58 * math.sin(a), base_z - 0.3)
        fin.rotation_euler = (0, 0, a + math.pi / 2)
    c.cylinder(0.32, 0.22, (0, 0, base_z - 0.22), copper, segments=48, r_top=0.26)
    engine = B.lamp("lamp-violet-engine", VIOLET, 3.0)
    c.cylinder(0.25, 0.02, (0, 0, base_z - 0.23), engine, segments=48)


RAIL = []  # the launch rail of the last pad: render_shuttle.py draws it once more, in front of the climbing ship


def magneta_pad(rng):
    """Its launch pad: iron on basalt, a launch rail of ring coils held by
    three iron rails, a capacitor bank, black glass fuel spheres. It stays when
    the shuttle has left. Returns the tips of the crown insulators."""
    B.basalt_plinth(4.8, rng, h=0.2, step=0.2)
    h = 0.2
    iron, steel, copper = B.iron(), B.steel(), B.copper()
    c.cylinder(1.35, 0.16, (0, 0, h), iron, segments=8, bevel=0.03)
    seam = B.emissive("glow-violet-seam", VIOLET, 1.6)
    B.torus(1.2, 0.014, (0, 0, h + 0.16), seam, segments=96)
    h = SHUTTLE_H
    base_z = SHUTTLE_BASE_Z
    # the launch rail: three iron rails, five ring coils climbing them
    before = set(bpy.data.objects)
    Rr, rails = 0.92, [math.pi / 2 + k * 2 * math.pi / 3 for k in range(3)]
    for a in rails:
        x, y = Rr * math.cos(a), Rr * math.sin(a)
        c.cylinder(0.16, 0.1, (x, y, h), iron, segments=8)
        B.box_at((0.12, 0.12, 3.5), (x, y, h + 1.75), iron, rotation=(0, 0, a), bevel=0.02)
    for i, z in enumerate((0.8, 1.65, 2.5, 3.35)):
        B.torus(0.8, 0.11 - 0.008 * i, (0, 0, h + z), B.winding("rail-wire", "angle", 56), segments=96,
                minor_segments=20)
        B.torus(0.8, 0.125 - 0.008 * i, (0, 0, h + z), B.black_glass(), segments=96, minor_segments=8,
                rotation=(0, 0, 0)).scale = (1, 1, 0.25)
        B.torus(0.66, 0.01, (0, 0, h + z), seam, segments=96)
        for a in rails:  # clamps to the rails
            B.rod((0.88 * math.cos(a), 0.88 * math.sin(a), h + z), (Rr * math.cos(a), Rr * math.sin(a), h + z),
                  0.045, steel)
    # crown: three insulators on top of the rails
    tops = [B.insulator(Rr * math.cos(a), Rr * math.sin(a), h + 3.5, rings=3, r=0.09) for a in rails]
    RAIL[:] = set(bpy.data.objects) - before
    # equipment: capacitor bank (east), fuel spheres (west), cables, control post
    caps = capacitor_bank(1.75, 0.6, 0.2, n=4, axis="y")
    for (x, y) in ((-1.7, 0.95), (-1.65, -0.15)):
        c.cylinder(0.12, 0.35, (x, y, 0.2), iron, segments=8)
        B.sphere(0.36, (x, y, 0.85), B.black_glass(), segments=48, rings=24)
        B.torus(0.37, 0.025, (x, y, 0.85), copper, segments=64)
    B.curve_path([(-1.7, 0.6, 0.6), (-1.2, 0.3, 0.45), (-0.5, 0.0, base_z + 0.1)], 0.05, steel, "fuel-line")
    B.cable([caps[0], (1.4, 0.2, 0.25), (Rr * math.cos(rails[2]) + 0.1, Rr * math.sin(rails[2]), h + 0.4)])
    B.box_at((0.36, 0.22, 0.6), (1.6, -1.7, 0.5), iron)
    B.control_panel(1.6, -1.82, 0.88, 0.3, 0.3, (GREEN, VIOLET))
    B.light((0, -1.0, h + 2.0), 30, VIOLET, 0.6)
    return tops


def shuttle_silo(rng, t, spark):
    """Navette de Magneta (5x5, the shuttle silo's Magneta look): the shuttle
    inside its launch rail."""
    tops = magneta_pad(rng)
    magneta_ship()
    # glow: arcs joining the crown insulators over the nose
    for k, tip_ in enumerate(tops):
        B.arc(tuple(tip_), (0, 0, SHUTTLE_BASE_Z + 3.52), spark, "violet" if k % 2 == 0 else "green", jag=0.08, segs=12,
              thickness=0.009, branches=0)


# name: (build, size, canvas tiles, moving parts (colour frames), glow frames) - as render_magneta_buildings
BUILDINGS = {
    "magneta-sintering-furnace": (sintering_furnace, 4, 11, True, True),
    "magneta-levitation-melter": (levitation_melter, 5, 13, True, True),
    "magneta-shuttle-silo": (shuttle_silo, 5, 14, False, False),
}
_B["BUILDINGS"] = BUILDINGS


# ---------------------------------------------------------------- item icons

def icon_ndfeb_powder():
    """NdFeB powder: a silvery, glinting heap on a steel dish, filings standing up on top."""
    powder = I.principled("ndfeb-powder", (0.20, 0.20, 0.22), 0.6, metallic=0.7, bump=1.5, bump_scale=420)
    I.lathe([(0, 0), (0.6, 0), (0.66, 0.08), (0.64, 0.09), (0.58, 0.03), (0, 0.03)], I.dark_steel())
    I.heap(0.56, 0.6, powder, (0, 0, 0.03), seed=11, grains=24, grain=0.035)
    # the grains stand up along the field at the tip of the heap
    rng = random.Random(4)
    pts = []
    for _ in range(30):
        a, d = rng.uniform(0, 6.28), rng.uniform(0, 0.12)
        pts.append(((d * math.cos(a), d * math.sin(a), 0.6 - d * 0.8), (d * math.cos(a), d * math.sin(a), 0.3)))
    I.filings(pts, mat=powder, length=0.1, seed=4)
    c.point((0, -0.4, 1.0), 20, colour=VIOLET, radius=0.3)


def icon_sintered_magnet():
    """Sintered NdFeB blocks, nickel-plated; an arrow etched on top shows the aligned field."""
    n = I.nickel()
    red = c.plain((0.72, 0.07, 0.05), 0.4, "pole-red")
    for k in range(3):  # three blocks stacked, each a little turned
        z = k * 0.27
        rot = (0, 0, 0.1 * k - 0.1)
        I.obox((0.95, 0.6, 0.25), (0.02 * k, 0.03 * k, z + 0.125), n, rotation=rot, bevel=0.025)
        I.obox((0.47, 0.605, 0.25), (0.02 * k - 0.24 * math.cos(rot[2]), 0.03 * k - 0.24 * math.sin(rot[2]),
                                      z + 0.125), red, rotation=rot, bevel=0.025)
    # an arrow etched on top: the direction the press field aligned the grains
    mark = c.plain((0.10, 0.10, 0.12), 0.5, "etch")
    rot = 0.1
    I.obox((0.42, 0.06, 0.008), (0.04, 0.06, 0.81), mark, rotation=(0, 0, rot), bevel=0)
    for s in (-1, 1):
        I.obox((0.16, 0.05, 0.008), (0.22, 0.08 + s * 0.045, 0.81), mark, rotation=(0, 0, rot - s * 0.7), bevel=0)


def icon_pure_titanium():
    """Two bright ingots of pure titanium, a faint straw and blue temper sheen at the edges."""
    ti = I.principled("pure-titanium", (0.86, 0.86, 0.90), 0.12, metallic=1.0, coat=0.3,
                      coat_tint=(0.95, 0.9, 0.75))

    def ingot():
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= 1.1
            v.co.y *= 0.5
            v.co.z *= 0.26
            if v.co.z > 0:
                v.co.x *= 0.82
                v.co.y *= 0.7
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.13))
        o = c.mesh_object("ingot", bm, ti, smooth=False)
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width = 0.03
        mod.segments = 3
        return o

    ingot()
    I.group(ingot, (0.1, 0.12, 0.26), (0, 0, 0.18))
    c.point((-0.6, -0.8, 1.0), 40, colour=(0.75, 0.85, 1.0), radius=0.4)


def icon_precision_inductor():
    """A potted toroidal inductor: copper turns under amber varnish, in a black cup, two pins."""
    I.lathe([(0, 0), (0.62, 0), (0.64, 0.02), (0.64, 0.22), (0.6, 0.24), (0.58, 0.05), (0, 0.05)], I.bakelite())
    c.cylinder(0.58, 0.14, (0, 0, 0.05), amber_varnish(), segments=96)
    wire = B.winding("inductor-wire", "angle", 30)
    I.torus(0.38, 0.17, (0, 0, 0.3), wire, segments=160)
    I.torus(0.38, 0.178, (0, 0, 0.3), amber_varnish(), segments=160)
    c.cylinder(0.17, 0.25, (0, 0, 0.18), I.ferrite(), segments=48)
    for x in (-0.3, 0.3):
        I.rod((x, -0.55, 0.12), (x, -0.85, 0.12), 0.025, I.copper())
        I.rod((x, -0.85, 0.12), (x, -0.85, -0.12), 0.025, I.copper())


def levitron(scale=1.0, glow=GREEN):
    """A magnet base with a copper ring and, floating over it, a spinning brass top."""
    s = scale
    c.cylinder(0.62 * s, 0.22 * s, (0, 0, 0), I.black_glass(), segments=4, bevel=0.03 * s).rotation_euler = (0, 0, math.pi / 4)
    c.cylinder(0.42 * s, 0.03 * s, (0, 0, 0.22 * s), I.ferrite(), segments=64)
    I.torus(0.36 * s, 0.03 * s, (0, 0, 0.25 * s), I.copper(), segments=64)
    I.torus(0.2 * s, 0.008 * s, (0, 0, 0.255 * s), I.emission(glow, 4, "levi-ring"), segments=64)
    z = 0.55 * s
    prof = [(0, 0), (0.07, 0.05), (0.18, 0.12), (0.27, 0.2), (0.29, 0.23), (0.25, 0.28), (0.12, 0.32),
            (0.035, 0.34), (0.03, 0.5), (0, 0.51)]
    tilt = (0.12, 0.06, 0)
    I.lathe([(r * s, zz * s) for r, zz in prof], I.brass(), loc=(0, 0, z), rotation=tilt)
    I.torus(0.2 * s, 0.018 * s, (0, 0, z + 0.3 * s), I.copper(), rotation=tilt, segments=64)
    I.torus(0.29 * s, 0.012 * s, (0, 0, z + 0.225 * s), I.emission(glow, 3, "spin-ring"), rotation=tilt,
            segments=96)
    # field lines from the base to the top
    field = I.emission(VIOLET, 2.0, "levi-field")
    for k in range(2):
        a = k * math.pi + 0.4
        pts = [(0.3 * s * math.cos(a), 0.3 * s * math.sin(a), 0.26 * s),
               (0.5 * s * math.cos(a), 0.5 * s * math.sin(a), 0.45 * s),
               (0.32 * s * math.cos(a), 0.32 * s * math.sin(a), z + 0.05 * s)]
        I.curve_path(pts, 0.006 * s, field, "field").visible_shadow = False


def icon_levitron():
    levitron()


def icon_levitation_pack():
    """Science pack: under a glass dome on a tall copper and black glass case, a
    spinning top levitates over its magnet, lit green by the aurora."""
    face = I.principled("levi-face", (0.03, 0.06, 0.05), 0.4)
    face.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*GREEN, 1)
    face.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.15
    I.lathe([(0, 0), (0.5, 0), (0.52, 0.03), (0.52, 0.45), (0.5, 0.48), (0, 0.48)], I.black_glass())
    for z in (0.06, 0.42):
        I.torus(0.52, 0.035, (0, 0, z), I.copper(), segments=96)
    I.torus(0.53, 0.012, (0, 0, 0.24), I.emission(GREEN, 3, "pack-band"), segments=96)
    c.cylinder(0.46, 0.02, (0, 0, 0.48), face, segments=96)
    I.group(lambda: levitron(0.6), (0, 0, 0.5))
    I.lathe([(0.47, 0), (0.47, 0.35), (0.4, 0.62), (0.22, 0.78), (0, 0.83)], I.glass(), loc=(0, 0, 0.48),
            sharp_angle=80)
    I.torus(0.48, 0.03, (0, 0, 0.5), I.brass(), segments=96)
    c.point((0, -0.1, 1.0), 6, colour=GREEN, radius=0.2)


ICONS = {
    "magneta-ndfeb-powder": icon_ndfeb_powder,
    "magneta-sintered-magnet": icon_sintered_magnet,
    "magneta-pure-titanium": icon_pure_titanium,
    "magneta-precision-inductor": icon_precision_inductor,
    "magneta-levitron": icon_levitron,
    "magneta-levitation-pack": icon_levitation_pack,
}


# ---------------------------------------------------------------- technology pictures

def tech_sintering():
    """Two coils face a die; the block being pressed glows, field lines run pole to pole."""
    yoke = I.dark_steel()
    I.obox((2.2, 0.5, 0.2), (0, 0, 0.1), yoke, bevel=0.02)
    for sx in (-1, 1):
        I.obox((0.3, 0.5, 1.1), (sx * 0.95, 0, 0.75), yoke, bevel=0.02)
        I.group(lambda: I.bobbin(0.32, 0.14, 0.42, 0.28, turns=14), (sx * 0.4, 0, 0.75), (0, sx * math.pi / 2, 0))
    I.obox((0.32, 0.32, 0.26), (0, 0, 0.75), c.plain((0.4, 0.4, 0.42), 0.8), bevel=0.01)
    I.obox((0.22, 0.18, 0.14), (0, -0.07, 0.75), hot_part("hot-block", 3.0), bevel=0.01)
    I.rod((0, 0, 0.9), (0, 0, 1.5), 0.07, I.steel(0.15))
    I.obox((0.5, 0.4, 0.08), (0, 0, 1.5), yoke, bevel=0.01)
    field = I.emission(VIOLET, 2.5, "sinter-field")
    for dz in (-0.08, 0.0, 0.08):
        I.curve_path([(-0.18, -0.2, 0.75 + dz), (0, -0.25, 0.75 + dz * 1.4), (0.18, -0.2, 0.75 + dz)], 0.006,
                     field, "field").visible_shadow = False
    c.point((0, -0.6, 0.9), 30, colour=(1.0, 0.5, 0.2), radius=0.2)
    c.point((0, -0.4, 1.3), 20, colour=VIOLET, radius=0.3)


def tech_levitation_melting():
    """The cold crucible: copper fingers under a coil, the titanium drop floating above."""
    cu = I.copper()
    for k in range(14):
        a = 2 * math.pi * k / 14
        pts = []
        for j in range(7):
            s = j / 6
            r = 0.1 + 0.4 * math.sin(s * math.pi / 2)
            pts.append((r * math.cos(a), r * math.sin(a), 0.1 + 0.8 * s ** 1.4))
        I.curve_path(pts, 0.04, cu, "finger")
    c.cylinder(0.25, 0.12, (0, 0, 0), I.dark_steel(), segments=48)
    I.helix((0, 0), 0.75, 0.45, 1.3, 4, 0.06, cu)
    ti = I.emission((1.0, 0.85, 0.6), 6, "ti-drop")
    I.sphere(0.24, (0, 0, 1.0), ti, scale=(1.05, 1.05, 0.92))
    I.sphere(0.34, (0, 0, 1.0), I.veil((1.0, 0.7, 0.4), 2.0, "ti-halo"))
    c.point((0, -0.3, 1.0), 80, colour=(1.0, 0.8, 0.5), radius=0.25)
    I.arc((0.75, 0, 1.33), (0.2, 0, 1.08), 5, colour=VIOLET, thick=0.01, jag=0.04, bow=(0, 0, 0.08), light=10,
          branches=1)
    I.arc((-0.72, 0.1, 1.3), (-0.22, 0, 1.05), 9, colour=GREEN, thick=0.01, jag=0.04, bow=(0, 0, 0.08), light=10,
          branches=1)


def tech_precision_inductors():
    I.group(icon_precision_inductor, (-0.35, 0.15, 0), scale=1.0)
    I.group(icon_precision_inductor, (0.75, -0.35, 0), scale=0.55)
    I.group(lambda: I.bobbin(0.18, 0.07, 0.3, 0.15, turns=10), (0.7, 0.6, 0), (0, 0, 0))


def tech_field_mastery():
    """Mastery of the field: a great wound toroid, closed field loops (violet and
    green) threading its eye, a titanium sphere held still above its centre."""
    wire = B.winding("mastery-wire", "angle", 64)
    I.torus(0.85, 0.24, (0, 0, 0.4), wire, segments=160)
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        I.group(lambda: I.torus(0.26, 0.03, (0, 0, 0), I.dark_steel(), segments=48),
                (0.85 * math.cos(a), 0.85 * math.sin(a), 0.4), (math.pi / 2, 0, a + math.pi / 2))
    for k in range(8):  # field loops: up through the eye, back down around the outside
        a = k * math.pi / 4
        col = VIOLET if k % 2 == 0 else GREEN
        pts = []
        for j in range(33):
            s = j / 32 * 2 * math.pi
            r = 0.85 + 0.62 * math.cos(s)
            pts.append((r * math.cos(a), r * math.sin(a), 0.4 + 0.75 * math.sin(s)))
        I.curve_path(pts, 0.007, I.emission(col, 3.0, "mastery-%d" % (k % 2)), "loop", smooth=False).visible_shadow = False
    I.sphere(0.2, (0, 0, 1.25), I.principled("ti-ball", (0.86, 0.86, 0.9), 0.08, metallic=1.0))
    I.sphere(0.3, (0, 0, 1.25), I.veil(GREEN, 1.6, "mastery-halo"))
    c.cylinder(1.25, 0.1, (0, 0, -0.1), I.principled("basalt", (0.10, 0.10, 0.11), 0.7, bump=0.3, bump_scale=20),
               segments=6, bevel=0.03)
    c.point((0, -0.4, 1.0), 40, colour=VIOLET, radius=0.4)
    c.point((0, 0.4, 1.4), 25, colour=GREEN, radius=0.4)


TECHS = {
    "magneta-sintering": tech_sintering,
    "magneta-levitation-melting": tech_levitation_melting,
    "magneta-levitation-science": icon_levitation_pack,
    "magneta-precision-inductors": tech_precision_inductors,
    "magneta-field-mastery": tech_field_mastery,
}
PITCH = {"magneta-levitation-melting": 28}


# ---------------------------------------------------------------- jobs

def wanted(name):
    return ONLY is None or name in ONLY


def main():
    _B["ONLY"] = ONLY
    if "sprites" in JOBS:
        B.job_sprites()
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
