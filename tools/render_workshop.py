"""Renders the workshop module's models with Blender 5.2.

Usage (normally through tools/make_workshop.py):
  blender --background --factory-startup --python tools/render_workshop.py -- [machines] [plants] [icons]

Raw renders go to tools/build/raw/workshop/<name>/ (color, shadow, glow passes,
Factorio projection) and tools/build/raw/workshop/icons/. Shapes and
materials come from concept.py; the pass and icon code is the same as
tools/render.py (copied: render.py renders when imported).
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Quaternion, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "workshop")
PX_PER_TILE = 64
GLOW_MATERIALS = ("flame", "burner")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
JOBS = [a for a in ARGS if not a.startswith("--")] or ["machines", "plants", "icons"]
ONLY = None
if "--only" in ARGS:
    ONLY = set(ARGS[ARGS.index("--only") + 1:])
    JOBS = [j for j in JOBS if j in ("machines", "plants", "icons")] or ["machines", "plants", "icons"]

COLOURS = {
    "rose": (0.85, 0.30, 0.40),
    "blue": (0.18, 0.28, 0.72),
    "yellow": (0.92, 0.62, 0.10),
    "green": (0.30, 0.55, 0.30),
}
SOY = (0.90, 0.84, 0.72)


# ---------------------------------------------------------------- scene helpers

def render(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def fresh():
    c.reset()
    c.MATS.clear()
    scene = bpy.context.scene
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    return scene


def burner_mat(strength=4.0):
    m = bpy.data.materials.get("burner")
    if m:
        return m
    m = bpy.data.materials.new("burner")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.08, 0.02, 0.01, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.42, 0.10, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


def stoneware(dark=False):
    name = "stoneware-dark" if dark else "stoneware"
    if name in c.MATS:
        return c.MATS[name]
    colour = (0.26, 0.19, 0.15) if dark else (0.62, 0.56, 0.47)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    speck = nodes.new("ShaderNodeTexNoise")
    speck.inputs["Scale"].default_value = 120
    speck.inputs["Detail"].default_value = 2
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.62
    ramp.color_ramp.elements[0].color = (*colour, 1)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = tuple(v * 0.45 for v in colour) + (1,)
    links.new(speck.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.4
    c.MATS[name] = m
    return m


def tinted_glass(colour, name, rough=0.05):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    b.inputs["IOR"].default_value = 1.45
    c.MATS[name] = m
    return m


def obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def sphere(radius, loc, mat, scale=(1, 1, 1), segments=24, rings=16, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=segments, ring_count=rings,
                                         rotation=rotation)
    o = bpy.context.object
    o.scale = scale
    o.data.shade_smooth()
    return obj_mat(o, mat)


def torus(major, minor, loc, mat, rotation=(0, 0, 0), segments=64):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rotation,
                                     major_segments=segments, minor_segments=12)
    o = bpy.context.object
    o.data.shade_smooth()
    return obj_mat(o, mat)


def rod(a, b, radius, mat, segments=16):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=max(d.length, 1e-4), location=(a + b) / 2, vertices=segments)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    return obj_mat(o, mat)


def curve_path(points, thickness, mat, name="path", smooth=True):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 3
    if smooth:
        spline = curve.splines.new("BEZIER")
        spline.bezier_points.add(len(points) - 1)
        for p, co in zip(spline.bezier_points, points):
            p.co = co
            p.handle_left_type = p.handle_right_type = "AUTO"
    else:
        spline = curve.splines.new("POLY")
        spline.points.add(len(points) - 1)
        for p, co in zip(spline.points, points):
            p.co = (*co, 1)
    curve.materials.append(mat)
    return c.link(bpy.data.objects.new(name, curve))


def helix(centre, radius, z0, z1, turns, thickness, mat):
    n = int(turns * 48)
    pts = [(centre[0] + radius * math.cos(2 * math.pi * turns * i / n),
            centre[1] + radius * math.sin(2 * math.pi * turns * i / n),
            z0 + (z1 - z0) * i / n) for i in range(n + 1)]
    return curve_path(pts, thickness, mat, "helix", smooth=False)


def copper():
    return c.metal((0.95, 0.52, 0.32), 0.22)


def brass():
    return c.metal((0.95, 0.75, 0.40), 0.28)


def wood(dark=False):
    return c.plain((0.24, 0.13, 0.06) if dark else (0.40, 0.23, 0.11), 0.65, "wood-dark" if dark else "wood")


def mat_colour(mat):
    return tuple(mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)[:3]


def pipe_stub(fx, fy, direction, z=0.35):
    """Copper pipe + brass flange at a Factorio fluid connection (+y south)."""
    dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[direction]
    x, y = fx, -fy
    edge = Vector((x + dx * 0.5, y + dy * 0.5, z))
    inner = Vector((x - dx * 0.1, y - dy * 0.1, z))
    rod(inner, edge, 0.11, copper())
    rod(edge - Vector((dx, dy, 0)) * 0.06, edge, 0.15, brass())


def plinth(size, mat, rng, height=0.28, runs=True):
    side = size - 0.3
    c.box((side, side, height), (0, 0, 0), mat, bevel=0.12)
    if runs:
        starts = [(rng.uniform(-side / 2 + 0.2, side / 2 - 0.2), -side / 2 + 0.02, height - 0.02, (0, -1))
                  for _ in range(int(size * 2.5))]
        c.runs(f"runs-{mat.name}", c.wax(mat_colour(mat), "drips-" + mat.name, scale=0.04),
               starts, rng, width=(0.04, 0.07), length=(0.06, 0.2))
    return height


def jar_candle(x, y, z, r, h, colour, rng, lit=True, dark_pot=False, wooden=False, defect=False, label=None):
    """A container candle in a stoneware pot: the wax shows at the top."""
    pot = stoneware(dark_pot)
    c.cylinder(r, h, (x, y, z), pot, segments=64, r_top=r * 0.97, bevel=0.01)
    torus(r * 0.96, r * 0.04, (x, y, z + h), pot)
    # thin layer of wax seen from above: little subsurface, or it washes out pale
    wax = c.wax(colour, "jar-wax-%.2f-%.2f-%.2f" % colour, scale=0.008, rough=0.25)
    # the pot is a closed cylinder: the wax sits just above its top, inside the rim
    top = z + h + 0.006
    c.cylinder(r * 0.93, 0.03, (x, y, top - 0.03), wax, segments=64)
    if label:
        c.cylinder(r * 1.005, h * 0.35, (x, y, z + h * 0.3), c.plain(label, 0.8, "label-%.2f" % label[0]), segments=64)
    if defect:
        # a sinkhole by the wick and frosting on the surface
        sphere(r * 0.25, (x + r * 0.1, y, top + r * 0.02), c.plain((0.12, 0.10, 0.08), 0.9, "hole"),
               scale=(1, 1, 0.3))
        frost = c.plain((0.97, 0.97, 0.95), 0.9, "frost")
        rng2 = random.Random(int(r * 1000))
        for _ in range(7):
            a, d = rng2.uniform(0, 6.28), rng2.uniform(0.3, 0.8) * r
            sphere(r * rng2.uniform(0.08, 0.16), (x + d * math.cos(a), y + d * math.sin(a), top + 0.004), frost,
                   scale=(1, 1, 0.08))
    if wooden:
        c.box((r * 0.55, 0.012, r * 0.35), (x, y, top - r * 0.05), wood(True), bevel=0.0)
        if lit:
            c.flame((x, y, top + r * 0.22), r * 0.8)
            c.flame((x + r * 0.12, y, top + r * 0.2), r * 0.55)
    else:
        tip = c.wick((x, y, top), r * 0.3, r * 0.03, 0.1)
        if lit:
            c.flame(tip, r * 0.6)
    return top


def cyl_at(r, h, loc, mat, rotation=(0, 0, 0), segments=16):
    """A cylinder built at the origin, then rotated and moved (concept.cylinder bakes its location)."""
    o = c.cylinder(r, h, (0, 0, -h / 2), mat, segments=segments)
    o.rotation_euler = rotation
    o.location = loc
    return o


def raise_last(objects_before, dz):
    for obj in bpy.context.scene.objects:
        if obj.name not in objects_before:
            obj.location.z += dz


def candle_on(x, y, z, h=0.6, r=0.09, colour=c.IVORY, seed=1):
    before = {o.name for o in bpy.context.scene.objects}
    c.candle(x, y, r, h, colour, random.Random(seed))
    raise_last(before, z)


# ---------------------------------------------------------------- machines

def spinning_mill(rng):
    """Filature à mèches (3x3): spindles of cotton thread on a wooden frame,
    and a maypole braider whose bobbins dance around the braid."""
    body = c.wax(c.SAGE, "mill-body", scale=0.3)
    h = plinth(3, body, rng)
    w = wood()
    cotton = c.wax((0.97, 0.96, 0.93), "cotton", scale=0.02, rough=0.95)
    # frame
    for x in (-1.15, 1.15):
        rod((x, 0.85, h), (x, 0.85, h + 1.1), 0.05, w)
    rod((-1.15, 0.85, h + 1.1), (1.15, 0.85, h + 1.1), 0.05, w)
    rod((-1.15, 0.85, h + 0.35), (1.15, 0.85, h + 0.35), 0.04, w)
    # spindles with cones of thread, threads rising to the top bar
    for i in range(6):
        x = -0.95 + i * 0.38
        rod((x, 0.85, h + 0.35), (x, 0.85, h + 0.95), 0.012, brass())
        c.cylinder(0.11, 0.3, (x, 0.85, h + 0.4), cotton, segments=24, r_top=0.05)
        rod((x, 0.85, h + 0.7), (0, -0.2, h + 1.05), 0.004, cotton)
    # braider: round brass table, bobbins around, braid rising in the centre
    table_z = h + 0.35
    c.cylinder(0.55, 0.08, (0, -0.35, h), brass(), segments=64)
    c.cylinder(0.12, table_z - h, (0, -0.35, h), wood(True), segments=24)
    for k in range(8):
        a = 2 * math.pi * k / 8
        bx, by = 0.42 * math.cos(a), -0.35 + 0.42 * math.sin(a)
        rod((bx, by, h + 0.08), (bx, by, h + 0.32), 0.015, brass())
        c.cylinder(0.05, 0.14, (bx, by, h + 0.12), cotton, segments=16)
        rod((bx, by, h + 0.26), (0, -0.35, h + 0.75), 0.004, cotton)
    braid = curve_path([(0, -0.35, h + 0.7), (0, -0.35, h + 1.05), (0.15, -0.2, h + 1.15), (0.6, 0.85, h + 1.12)],
                       0.018, cotton, "braid")
    # spool of finished braid
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.3, location=(0.9, -0.6, h + 0.22), rotation=(0, math.pi / 2, 0))
    obj_mat(bpy.context.object, cotton)
    candle_on(-1.15, -1.15, h, 0.55, 0.08, c.IVORY, 3)


def dipping_carousel(rng):
    """Carrousel de trempage (4x4): a wooden wheel turns wicks over a vat of
    hot wax; each arm carries a row of tapers growing layer by layer."""
    body = c.wax(c.IVORY, "carousel-body", scale=0.35)
    h = plinth(4, body, rng)
    w = wood()
    taper = c.wax((0.93, 0.86, 0.62), "taper-wax", scale=0.04)
    # vat on the front-left, burner under it
    vx, vy = -0.75, -0.65
    c.cylinder(0.7, 0.45, (vx, vy, h), copper(), segments=64)
    torus(0.7, 0.04, (vx, vy, h + 0.45), brass())
    c.cylinder(0.66, 0.004, (vx, vy, h + 0.4), c.liquid((0.90, 0.78, 0.45), "vat-wax", scale=0.03), segments=64)
    c.box((0.6, 0.05, 0.16), (vx, vy - 0.69, h + 0.04), burner_mat(), bevel=0.03)
    c.point((vx, vy - 0.4, h + 0.15), 20, radius=0.2)
    # central column and wheel
    cx, cy = 0.2, 0.25
    rod((cx, cy, h), (cx, cy, h + 2.0), 0.09, w)
    torus(1.15, 0.04, (cx, cy, h + 1.75), brass())
    for k in range(8):
        a = 2 * math.pi * k / 8
        ex, ey = cx + 1.15 * math.cos(a), cy + 1.15 * math.sin(a)
        rod((cx, cy, h + 1.85), (ex, ey, h + 1.75), 0.03, w)
        # a bar of tapers hanging from each arm; the one over the vat dips in
        dip = 0.45 if k == 5 else 0.0
        length = 0.55 + 0.15 * ((k * 3) % 4)
        for t in (-0.16, -0.08, 0, 0.08, 0.16):
            tx, ty = ex - t * math.sin(a), ey + t * math.cos(a)
            top = h + 1.7
            rod((tx, ty, top), (tx, ty, top - 0.15), 0.004, c.plain((0.95, 0.93, 0.88), 0.9, "wickcord"))
            c.cylinder(0.045, length, (tx, ty, top - 0.15 - length - dip), taper, segments=16, r_top=0.03)
    candle_on(1.6, -1.6, h, 0.6, 0.09, c.HONEY, 7)


def pigment_mill(rng):
    """Moulin à pigments (2x2): an edge runner, a stone wheel rolling in a
    stone basin, little heaps of colour around."""
    body = c.wax(c.LAVENDER, "pigment-body", scale=0.3)
    h = plinth(2, body, rng, height=0.22)
    stone = c.plain((0.55, 0.52, 0.48), 0.85, "millstone")
    c.cylinder(0.62, 0.18, (0.05, 0.1, h), stone, segments=64)
    c.cylinder(0.52, 0.02, (0.05, 0.1, h + 0.17), c.plain((0.78, 0.35, 0.38), 0.95, "rose-powder"), segments=64)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=0.14, location=(0.25, 0.1, h + 0.48), rotation=(0, math.pi / 2, 0.4))
    obj_mat(bpy.context.object, stone)
    rod((0.05, 0.1, h + 0.18), (0.05, 0.1, h + 0.85), 0.04, wood())
    rod((0.05, 0.1, h + 0.48), (0.25, 0.1, h + 0.48), 0.03, wood())
    for i, (name, col) in enumerate(COLOURS.items()):
        sphere(0.11, (-0.55 + i * 0.3, -0.62, h), c.plain(col, 0.95, "heap-" + name), scale=(1, 1, 0.55))
    candle_on(-0.6, 0.6, h, 0.45, 0.07, c.ROSE, 4)


def still(rng):
    """Alambic (3x3): an onion-shaped copper pot over a fire, a swan neck to a
    copper coil in a wooden vat, and a glass Florentine flask where the
    essential oil floats on the hydrosol."""
    body = c.wax(c.LAVENDER, "still-body", scale=0.3)
    h = plinth(3, body, rng)
    # brick firebox with glowing mouth
    brick = c.plain((0.55, 0.28, 0.18), 0.85, "brick")
    c.box((1.2, 1.2, 0.5), (-0.45, 0.2, h), brick, bevel=0.05)
    c.box((0.45, 0.05, 0.25), (-0.45, -0.41, h + 0.08), burner_mat(), bevel=0.04)
    c.point((-0.45, -0.2, h + 0.2), 25, radius=0.25)
    # onion pot
    sphere(0.55, (-0.45, 0.2, h + 0.95), copper(), scale=(1, 1, 0.85), segments=48, rings=24)
    c.cylinder(0.18, 0.25, (-0.45, 0.2, h + 1.35), copper(), segments=32, r_top=0.12)
    # swan neck to the condenser
    curve_path([(-0.45, 0.2, h + 1.6), (-0.2, 0.2, h + 1.85), (0.5, 0.25, h + 1.55), (0.75, 0.3, h + 1.05)],
               0.05, copper(), "swan-neck")
    # condenser vat with coil
    c.cylinder(0.42, 0.85, (0.75, 0.3, h), wood(), segments=32)
    for z in (h + 0.15, h + 0.7):
        torus(0.43, 0.025, (0.75, 0.3, z), c.metal((0.35, 0.35, 0.38), 0.4))
    c.cylinder(0.4, 0.004, (0.75, 0.3, h + 0.82), c.liquid((0.55, 0.70, 0.85), "cold-water", scale=0.2), segments=32)
    # Florentine flask in front
    fx, fy = 0.6, -0.65
    sphere(0.2, (fx, fy, h + 0.2), tinted_glass((0.95, 0.97, 1.0), "flask"), scale=(1, 1, 1.1))
    sphere(0.18, (fx, fy, h + 0.18), c.liquid((0.72, 0.75, 0.88), "hydrosol", scale=0.1), scale=(1, 1, 0.75))
    c.cylinder(0.16, 0.04, (fx, fy, h + 0.31), c.liquid((0.85, 0.72, 0.95), "lavender-oil", scale=0.05), segments=24)
    rod((fx, fy, h + 0.4), (fx, fy, h + 0.6), 0.03, tinted_glass((0.95, 0.97, 1.0), "flask"))
    rod((0.75, -0.1, h + 0.35), (fx, fy, h + 0.62), 0.02, copper())
    # lavender bunches waiting
    lav = c.plain((0.50, 0.38, 0.75), 0.6, "lavender")
    stem = c.plain((0.42, 0.50, 0.38), 0.6, "lav-stem")
    for k in range(9):
        a = rng.uniform(-0.4, 0.4)
        base = Vector((-1.05 + k * 0.03, -0.75, h))
        top = base + Vector((math.sin(a) * 0.2, -0.15, 0.45))
        rod(base, top, 0.008, stem, segments=6)
        sphere(0.025, top, lav, scale=(1, 1, 2.2), segments=8, rings=6)
    pipe_stub(-1, 0, "W")
    pipe_stub(1, 0, "E")
    pipe_stub(0, 1, "S")


def enfleurage_frame(rng):
    """Châssis d'enfleurage (2x2): stacked wooden frames holding glass plates
    spread with fat, the top one covered in jasmine flowers."""
    body = c.wax(c.IVORY, "enf-body", scale=0.3)
    h = plinth(2, body, rng, height=0.2)
    w = wood()
    fat = c.wax((0.96, 0.93, 0.85), "pomade-fat", scale=0.03)
    petal = c.plain((0.98, 0.98, 0.95), 0.5, "jasmine-petal")
    centre = c.plain((0.95, 0.85, 0.40), 0.6, "jasmine-centre")
    for k in range(5):
        z = h + k * 0.14
        c.box((1.45, 1.25, 0.1), (0, 0.05, z), w, bevel=0.02)
        c.box((1.3, 1.1, 0.02), (0, 0.05, z + 0.1), tinted_glass((0.95, 0.97, 1.0), "plate"), bevel=0.0)
    top = h + 4 * 0.14 + 0.12
    c.box((1.25, 1.05, 0.02), (0, 0.05, top), fat, bevel=0.0)
    for _ in range(45):
        x, y = rng.uniform(-0.55, 0.55), rng.uniform(-0.42, 0.52)
        for p in range(5):
            a = 2 * math.pi * p / 5 + x
            sphere(1, (x + 0.03 * math.cos(a), y + 0.03 * math.sin(a), top + 0.03), petal,
                   scale=(0.035, 0.014, 0.004), rotation=(0, 0, a), segments=8, rings=4)
        sphere(0.008, (x, y, top + 0.034), centre, segments=6, rings=4)
    candle_on(0.7, -0.62, h, 0.4, 0.07, c.IVORY, 5)
    pipe_stub(-0.5, 0.5, "W", z=0.25)
    pipe_stub(0.5, 0.5, "E", z=0.25)


def blending_kettle(rng):
    """Marmite de mélange (2x2): a copper kettle over a burner, a wooden
    paddle in rose-scented wax, amber bottles of fragrance."""
    body = c.wax(c.ROSE, "kettle-body", scale=0.3)
    h = plinth(2, body, rng, height=0.22)
    c.box((0.7, 0.05, 0.14), (0.0, -0.57, h + 0.02), burner_mat(), bevel=0.03)
    c.point((0, -0.3, h + 0.1), 15, radius=0.2)
    for dx, dy in ((-0.4, -0.3), (0.4, -0.3), (0, 0.45)):
        rod((dx, dy, h), (dx * 0.8, dy * 0.8, h + 0.25), 0.03, c.metal((0.2, 0.2, 0.22), 0.5))
    c.cylinder(0.55, 0.55, (0, 0.05, h + 0.22), copper(), segments=64, r_top=0.6)
    torus(0.6, 0.03, (0, 0.05, h + 0.77), brass())
    c.cylinder(0.57, 0.004, (0, 0.05, h + 0.7), c.liquid((0.92, 0.66, 0.68), "scented-wax", scale=0.03), segments=64)
    rod((0.15, 0.1, h + 0.65), (-0.25, 0.4, h + 1.3), 0.025, wood())
    amber = tinted_glass((0.75, 0.38, 0.08), "amber-glass")
    for i in range(3):
        x = 0.45 + i * 0.13
        c.cylinder(0.05, 0.16, (x, -0.55, h), amber, segments=16)
        c.cylinder(0.02, 0.05, (x, -0.55, h + 0.16), c.plain((0.1, 0.1, 0.1), 0.6, "cap"), segments=12)
    candle_on(-0.65, 0.6, h, 0.4, 0.07, c.ROSE, 6)
    pipe_stub(-0.5, 0.5, "W", z=0.3)
    pipe_stub(-0.5, -0.5, "N", z=0.3)
    pipe_stub(0.5, 0.5, "E", z=0.3)


def wax_cooler(rng):
    """Refroidisseur (2x2): a water trough with a copper coil through which
    the scented wax runs, a thermometer, frosty breath on the glass."""
    body = c.wax(c.SKY, "cooler-body", scale=0.3)
    h = plinth(2, body, rng, height=0.22)
    c.box((1.4, 1.1, 0.45), (0, 0.1, h), tinted_glass((0.85, 0.92, 1.0), "trough-glass", rough=0.15), bevel=0.03)
    c.box((1.36, 1.06, 0.36), (0, 0.1, h + 0.02), c.liquid((0.50, 0.68, 0.85), "cool-water", scale=0.3), bevel=0.02)
    helix((0, 0.1), 0.38, h + 0.08, h + 0.42, 4, 0.03, copper())
    rod((-0.5, 0.5, h + 0.42), (-0.5, 0.5, h + 1.0), 0.03, tinted_glass((0.95, 0.97, 1.0), "thermo"))
    rod((-0.5, 0.5, h + 0.45), (-0.5, 0.5, h + 0.7), 0.012, c.plain((0.85, 0.1, 0.1), 0.4, "mercury"))
    candle_on(0.62, 0.6, h, 0.35, 0.07, c.SKY, 8)
    pipe_stub(-0.5, 0.5, "W", z=0.3)
    pipe_stub(0.5, 0.5, "E", z=0.3)


def curing_cabinet(rng):
    """Étuve de cure (2x2): a wooden cupboard with glass doors, shelves of
    resting jar candles, a warm glow inside."""
    body = c.wax(c.HONEY, "cabinet-body", scale=0.3)
    h = plinth(2, body, rng, height=0.18, runs=False)
    w = wood()
    # back, sides and top of the cupboard; the glass door stands open
    c.box((1.5, 0.08, 1.6), (0, 0.66, h), w, bevel=0.02)
    for x in (-0.72, 0.72):
        c.box((0.06, 0.9, 1.6), (x, 0.25, h), w, bevel=0.01)
    c.box((1.56, 0.96, 0.08), (0, 0.25, h + 1.6), w, bevel=0.02)
    c.box((0.7, 0.02, 1.4), (-1.0, -0.05, h + 0.1), tinted_glass((0.95, 0.92, 0.85), "cab-glass", rough=0.02), bevel=0.0)
    for z in (0.45, 0.9, 1.35):
        c.box((1.36, 0.75, 0.03), (0, 0.25, h + z - 0.1), wood(True), bevel=0.0)
    cols = list(COLOURS.values())
    for row, z in enumerate((0.1, 0.55, 1.0)):
        for i in range(4):
            jar_candle(-0.48 + i * 0.32, 0.1, h + z, 0.11, 0.2, cols[(i + row) % 4], rng, lit=False)
    # the warm heater inside, under the bottom shelf
    c.box((1.2, 0.04, 0.05), (0, 0.1, h + 0.05), burner_mat(2.0), bevel=0.0)
    c.point((0, -0.3, h + 0.9), 40, colour=(1.0, 0.75, 0.5), radius=0.5)
    candle_on(-0.62, -0.55, h, 0.35, 0.06, c.IVORY, 9)


def candle_recycler(rng):
    """Recycleur de bougies (3x3): a hopper of broken candles, a copper melting
    tank over a burner, a sieve that catches wicks and soot, clean pots."""
    body = c.wax(c.SAGE, "recycler-body", scale=0.3)
    h = plinth(3, body, rng)
    # hopper with coloured broken candles
    c.cylinder(0.32, 0.6, (-0.55, 0.45, h + 0.6), c.metal((0.55, 0.55, 0.58), 0.4), segments=48, r_top=0.6)
    for _ in range(26):
        col = rng.choice(list(COLOURS.values()) + [c.IVORY, c.HONEY])
        a, d = rng.uniform(0, 6.28), rng.uniform(0, 0.45)
        cyl_at(rng.uniform(0.05, 0.09), rng.uniform(0.08, 0.16),
               (-0.55 + d * math.cos(a), 0.45 + d * math.sin(a), h + 1.17 + rng.uniform(0, 0.06)),
               c.wax(col, "chunk-%.2f" % col[0], scale=0.03), (rng.uniform(0, 1.5), rng.uniform(0, 1.5), 0), 12)
    for dx, dy in ((-0.4, -0.4), (0.4, 0.4), (-0.4, 0.4), (0.4, -0.4)):
        rod((-0.55 + dx, 0.45 + dy, h), (-0.55 + dx * 0.9, 0.45 + dy * 0.9, h + 0.62), 0.04, c.metal((0.3, 0.3, 0.32), 0.5))
    # melting tank and burner
    c.cylinder(0.5, 0.55, (0.6, 0.4, h), copper(), segments=48)
    c.cylinder(0.47, 0.004, (0.6, 0.4, h + 0.5), c.liquid((0.88, 0.78, 0.62), "recovered", scale=0.03), segments=48)
    c.box((0.5, 0.05, 0.15), (0.6, -0.12, h + 0.02), burner_mat(), bevel=0.03)
    c.point((0.6, 0.1, h + 0.1), 18, radius=0.2)
    # sieve with caught wicks and soot
    c.cylinder(0.35, 0.08, (0.55, -0.7, h + 0.15), c.metal((0.4, 0.4, 0.42), 0.5), segments=32)
    for _ in range(8):
        a = rng.uniform(0, 6.28)
        rod((0.55 + 0.2 * math.cos(a), -0.7 + 0.2 * math.sin(a), h + 0.24),
            (0.55 + 0.05 * math.cos(a + 1), -0.7 + 0.05 * math.sin(a + 1), h + 0.25), 0.008, c.plain((0.05, 0.04, 0.03), 0.9, "soot"))
    # stack of clean pots
    for i in range(3):
        c.cylinder(0.14, 0.22, (-0.6 + i * 0.32, -0.75, h), stoneware(), segments=32)
    candle_on(1.15, 1.15, h, 0.5, 0.08, c.IVORY, 10)


MACHINES = {
    "wax-o-spinning-mill": (spinning_mill, 3),
    "wax-o-dipping-carousel": (dipping_carousel, 4),
    "wax-o-pigment-mill": (pigment_mill, 2),
    "wax-o-still": (still, 3),
    "wax-o-enfleurage-frame": (enfleurage_frame, 2),
    "wax-o-blending-kettle": (blending_kettle, 2),
    "wax-o-wax-cooler": (wax_cooler, 2),
    "wax-o-curing-cabinet": (curing_cabinet, 2),
    "wax-o-candle-recycler": (candle_recycler, 3),
}


# ---------------------------------------------------------------- plants

def leaf(loc, length, width, mat, yaw, pitch=0.3):
    o = sphere(1.0, loc, mat, scale=(length, width, length * 0.08), segments=12, rings=8)
    o.rotation_euler = (0, -pitch, yaw)
    return o


def cotton_plant(seed):
    """Cotton: a branching shrub with lobed leaves and open white bolls."""
    rng = random.Random(seed)
    stem = c.plain((0.42, 0.28, 0.18), 0.6, "cot-stem")
    leafm = c.plain((0.18, 0.34, 0.10), 0.5, "cot-leaf")
    bract = c.plain((0.35, 0.22, 0.12), 0.8, "cot-bract")
    fluff = c.wax((0.98, 0.97, 0.94), "cot-fluff", scale=0.02, rough=0.95)
    for _ in range(rng.randint(7, 10)):
        a = rng.uniform(0, 2 * math.pi)
        reach = rng.uniform(0.25, 0.6)
        top = Vector((reach * math.cos(a), reach * math.sin(a), rng.uniform(0.8, 1.25)))
        rod((0, 0, 0), top, 0.02, stem, segments=8)
        for k in range(2):
            p = top * rng.uniform(0.4, 0.95)
            yaw = rng.uniform(0, 6.28)
            for lobe in (-0.5, 0, 0.5):
                leaf(p + Vector((math.cos(yaw + lobe), math.sin(yaw + lobe), 0)) * 0.08, 0.1, 0.07, leafm, yaw + lobe, 0.3)
        for _ in range(rng.randint(1, 3)):
            p = top * rng.uniform(0.6, 1.0) + Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0.02))
            sphere(0.05, p - Vector((0, 0, 0.03)), bract, scale=(1, 1, 0.5), segments=10, rings=6)
            for q in range(4):
                a2 = q * math.pi / 2
                sphere(0.045, p + Vector((math.cos(a2), math.sin(a2), 0.5)) * 0.035, fluff, segments=10, rings=8)


def lavender_plant(seed):
    """Lavender: a rounded grey-green mound, purple flower spikes above."""
    rng = random.Random(seed)
    grey = c.plain((0.40, 0.48, 0.38), 0.7, "lav-grey")
    stalk = c.plain((0.45, 0.52, 0.36), 0.6, "lav-stalk")
    purple = [c.plain(col, 0.6, f"lav-flower-{i}") for i, col in enumerate(((0.45, 0.32, 0.72), (0.52, 0.38, 0.78), (0.40, 0.28, 0.65)))]
    for _ in range(40):
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 0.45)
        base = Vector((r * math.cos(a) * 0.3, r * math.sin(a) * 0.3, 0))
        tip = Vector((r * math.cos(a), r * math.sin(a), 0.35 + rng.uniform(0, 0.15)))
        rod(base, tip, 0.012, grey, segments=6)
    for _ in range(rng.randint(34, 46)):
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 0.55)
        base = Vector((r * math.cos(a) * 0.2, r * math.sin(a) * 0.2, 0.2))
        tip = Vector((r * math.cos(a), r * math.sin(a), rng.uniform(0.75, 1.0)))
        rod(base, tip, 0.006, stalk, segments=5)
        mat = rng.choice(purple)
        d = (tip - base).normalized()
        for k in range(5):
            sphere(0.022, tip - d * k * 0.035, mat, segments=8, rings=6)


def jasmine_plant(seed):
    """Jasmine: a dense bush of small dark leaves starred with white flowers."""
    rng = random.Random(seed)
    stem = c.plain((0.25, 0.32, 0.12), 0.6, "jas-stem")
    leafm = c.plain((0.10, 0.26, 0.07), 0.4, "jas-leaf")
    petal = c.plain((0.98, 0.98, 0.95), 0.5, "jas-petal")
    for _ in range(rng.randint(14, 18)):
        a = rng.uniform(0, 6.28)
        reach = rng.uniform(0.2, 0.62)
        top = Vector((reach * math.cos(a), reach * math.sin(a), rng.uniform(0.5, 1.05)))
        mid = top * 0.5 + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0.1))
        curve_path([(0, 0, 0), tuple(mid), tuple(top)], 0.01, stem, "jas")
        for k in range(6):
            p = top * rng.uniform(0.3, 1.0)
            leaf(p, 0.06, 0.03, leafm, rng.uniform(0, 6.28), 0.4)
        for _ in range(rng.randint(3, 6)):
            p = top + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(-0.1, 0.05)))
            for q in range(5):
                a2 = 2 * math.pi * q / 5
                sphere(1, p + Vector((math.cos(a2), math.sin(a2), 0)) * 0.025, petal,
                       scale=(0.028, 0.012, 0.004), rotation=(0, 0, a2), segments=8, rings=4)


def madder_plant(seed):
    """Madder: sprawling square stems with whorls of narrow leaves and tiny
    pale yellow flowers; the red is hidden in the roots."""
    rng = random.Random(seed)
    stem = c.plain((0.30, 0.42, 0.16), 0.6, "mad-stem")
    leafm = c.plain((0.24, 0.42, 0.12), 0.5, "mad-leaf")
    flower = c.plain((0.92, 0.88, 0.45), 0.6, "mad-flower")
    root = c.plain((0.62, 0.16, 0.10), 0.7, "mad-root")
    for _ in range(rng.randint(9, 13)):
        a = rng.uniform(0, 6.28)
        reach = rng.uniform(0.35, 0.75)
        pts = [(0, 0, 0)]
        for k in range(1, 5):
            t = k / 4
            pts.append((reach * t * math.cos(a), reach * t * math.sin(a), 0.75 * math.sin(t * 2.2) * rng.uniform(0.6, 1.0)))
        curve_path(pts, 0.012, stem, "mad")
        for p in pts[1:]:
            pv = Vector(p)
            for q in range(6):
                leaf(pv, 0.07, 0.015, leafm, 2 * math.pi * q / 6, 0.2)
            for _ in range(3):
                sphere(0.012, pv + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.05)), flower, segments=6, rings=4)
    for _ in range(4):
        a = rng.uniform(0, 6.28)
        rod((0, 0, 0.02), (0.2 * math.cos(a), 0.2 * math.sin(a), 0.0), 0.02, root, segments=8)


def indigo_plant(seed):
    """Indigo: an upright shrub with pinnate leaves of small oval leaflets and
    racemes of small pink-purple flowers."""
    rng = random.Random(seed)
    stem = c.plain((0.32, 0.38, 0.20), 0.6, "ind-stem")
    leafm = c.plain((0.16, 0.36, 0.14), 0.45, "ind-leaf")
    flower = c.plain((0.80, 0.42, 0.62), 0.6, "ind-flower")
    for _ in range(rng.randint(6, 9)):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(0.0, 0.25)
        base = Vector((r * math.cos(a), r * math.sin(a), 0))
        top = base + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(1.0, 1.45)))
        rod(base, top, 0.016, stem, segments=8)
        for k in range(5):
            p = base + (top - base) * (0.3 + 0.13 * k)
            yaw = rng.uniform(0, 6.28)
            d = Vector((math.cos(yaw), math.sin(yaw), 0.15))
            rod(p, p + d * 0.28, 0.004, stem, segments=5)
            for j in range(4):
                for side in (-1, 1):
                    q = p + d * (0.06 + 0.06 * j) + Vector((-math.sin(yaw), math.cos(yaw), 0)) * side * 0.03
                    leaf(q, 0.035, 0.018, leafm, yaw + side * 1.2, 0.2)
        for k in range(8):
            sphere(0.018, top - (top - base).normalized() * k * 0.03 + Vector((0.03 * (k % 2), 0, 0)), flower,
                   segments=8, rings=6)


PLANTS = {
    "wax-o-cotton-plant": cotton_plant,
    "wax-o-lavender-plant": lavender_plant,
    "wax-o-jasmine-plant": jasmine_plant,
    "wax-o-madder-plant": madder_plant,
    "wax-o-indigo-plant": indigo_plant,
}


# ---------------------------------------------------------------- Factorio-projection passes

def projection_passes(name, build, canvas_tiles, sun_strength=3.2):
    scene = fresh()
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    lights = [o for o in scene.objects if o.type == "LIGHT"]
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(sun_strength, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    sun = [o for o in scene.objects if o.name.startswith("sun")][0]
    c.stretch_all()
    c.SCALE = 1.0
    c.factorio_camera(canvas_tiles, (canvas_tiles * PX_PER_TILE,) * 2, centre=(0, 0))
    background = scene.world.node_tree.nodes["Background"]

    def is_glow(obj):
        return any(slot.material and slot.material.name.split(".")[0] in GLOW_MATERIALS for slot in obj.material_slots)

    out = os.path.join(RAW, name)
    ground.hide_render = True
    render(os.path.join(out, "color.png"), 128)
    ground.hide_render = False
    for obj in meshes:
        obj.visible_camera = False
    render(os.path.join(out, "shadow.png"), 48)
    for obj in meshes:
        obj.visible_camera = True
    ground.hide_render = True
    glowing = [o for o in meshes if is_glow(o)]
    if glowing:
        for obj in meshes:
            obj.is_holdout = not is_glow(obj)
        for light in lights + [sun]:
            light.hide_render = True
        background.inputs[1].default_value = 0.0
        render(os.path.join(out, "glow.png"), 48)


def wanted(name):
    return ONLY is None or name in ONLY


def job_machines():
    for name, (fn, size) in MACHINES.items():
        if wanted(name):
            projection_passes(name, lambda fn=fn: fn(random.Random(5)), 10 if size > 3 else 8)


def job_plants():
    for name, fn in PLANTS.items():
        if wanted(name):
            for i in range(1, 5):
                projection_passes(f"{name}-{i}", lambda fn=fn, i=i: fn(i * 37 + len(name)), 5)


# ---------------------------------------------------------------- icons

def pile(build_one, count, radius, seed, height=0.0):
    """A heap of small objects: build_one(location, rng) places one."""
    rng = random.Random(seed)
    for i in range(count):
        a = rng.uniform(0, 6.28)
        r = radius * math.sqrt(rng.uniform(0, 1))
        z = height * (1 - r / radius) + rng.uniform(0, 0.02)
        build_one(Vector((r * math.cos(a), r * math.sin(a), z)), rng)


def droplet(colour, name, scale=0.1, transparent=False):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=1.0)
    for v in bm.verts:
        z = v.co.z
        if z > 0:
            k = (1 - z) ** 1.4
            v.co.x *= k
            v.co.y *= k
            v.co.z = z * 1.9
    bmesh.ops.scale(bm, verts=bm.verts, vec=(0.5, 0.5, 0.5))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
    mat = tinted_glass(colour, name) if transparent else c.liquid(colour, name, scale=scale)
    c.mesh_object("drop", bm, mat)
    c.cylinder(0.75, 0.04, (0.1, 0, 0), mat, segments=64)


def scented_wax():
    """The drop of scented soy wax: the pink of the fragrance bottle and a few
    petals on the puddle, so it is not mistaken for plain molten soy wax."""
    droplet((0.86, 0.36, 0.44), "scented-drop", scale=0.05)
    petal = c.plain((0.80, 0.10, 0.24), 0.5, "scent-petal")
    for x, y, turn, s in ((0.12, -0.62, 0.4, 1.0), (0.52, -0.42, -0.5, 0.9), (-0.30, -0.50, 1.3, 0.8)):
        sphere(1, (x, y, 0.07), petal, scale=(0.17 * s, 0.10 * s, 0.03), rotation=(0.25, 0.1, turn))


def bottle(colour, liquid_colour, name):
    """A small amber/clear bottle with a dropper cap, liquid inside."""
    c.cylinder(0.32, 0.7, (0, 0, 0), tinted_glass(colour, name + "-glass"), segments=48)
    c.cylinder(0.3, 0.5, (0, 0, 0.02), c.liquid(liquid_colour, name + "-liq", scale=0.1), segments=48)
    sphere(0.32, (0, 0, 0.7), tinted_glass(colour, name + "-glass"), scale=(1, 1, 0.35))
    c.cylinder(0.12, 0.2, (0, 0, 0.78), tinted_glass(colour, name + "-glass"), segments=24)
    c.cylinder(0.14, 0.15, (0, 0, 0.95), c.plain((0.08, 0.08, 0.08), 0.5, "cap"), segments=24)
    sphere(0.11, (0, 0, 1.15), c.plain((0.1, 0.1, 0.1), 0.6, "bulb"), scale=(1, 1, 1.4))


def calibrated_wick(thickness, length=1.4, x=0.0):
    tab = c.metal((0.75, 0.75, 0.78), 0.3)
    c.cylinder(0.22, 0.03, (x, 0, 0), tab, segments=32)
    c.cylinder(0.07, 0.12, (x, 0, 0.03), tab, segments=24, r_top=0.05)
    curve_path([(x, 0, 0.1), (x + 0.03, 0, length * 0.5), (x + 0.08, 0, length)], thickness,
               c.wax((0.94, 0.90, 0.80), "prewax", scale=0.02, rough=0.6), "wick")


def icon_cotton():
    bract = c.plain((0.35, 0.22, 0.12), 0.8, "cot-bract")
    fluff = c.wax((0.98, 0.97, 0.94), "cot-fluff", scale=0.02, rough=0.95)
    sphere(0.45, (0, 0, 0.1), bract, scale=(1, 1, 0.45))
    for q in range(4):
        a = q * math.pi / 2 + 0.4
        sphere(0.36, (0.25 * math.cos(a), 0.25 * math.sin(a), 0.45), fluff, segments=24, rings=16)
    sphere(0.3, (0, 0, 0.7), fluff)


def icon_cottonseed():
    seedm = c.plain((0.55, 0.52, 0.48), 0.95, "fuzzy-seed")
    pile(lambda p, r: sphere(0.1, p, seedm, scale=(1.3, 0.8, 0.8), rotation=(0, 0, r.uniform(0, 6))), 26, 0.6, 2, 0.25)


def icon_lavender():
    lavender_plant_bundle()


def lavender_plant_bundle():
    stalk = c.plain((0.42, 0.52, 0.36), 0.6, "lav-stalk")
    purple = c.plain((0.48, 0.34, 0.75), 0.6, "lav-flower")
    rng = random.Random(3)
    for k in range(14):
        a = rng.uniform(-0.25, 0.25)
        base = Vector((-0.9, 0, 0)) + Vector((0, rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)))
        tip = Vector((0.9, math.sin(a) * 0.5, 0.25 + rng.uniform(-0.15, 0.15)))
        rod(base, tip, 0.015, stalk, segments=6)
        d = (tip - base).normalized()
        for j in range(7):
            sphere(0.04, tip - d * j * 0.06, purple, segments=8, rings=6)
    torus(0.08, 0.025, (-0.5, 0, 0.05), c.plain((0.75, 0.55, 0.85), 0.7, "ribbon"), rotation=(0, math.pi / 2, 0))


def icon_jasmine():
    leafm = c.plain((0.10, 0.26, 0.07), 0.4, "jas-leaf")
    petal = c.plain((0.98, 0.98, 0.95), 0.5, "jas-petal")
    centre = c.plain((0.95, 0.85, 0.40), 0.6, "jas-centre")
    for (x, y, s) in ((0, 0, 1.0), (0.45, 0.25, 0.8), (-0.4, 0.3, 0.75)):
        for q in range(5):
            a = 2 * math.pi * q / 5
            sphere(1, (x + 0.16 * s * math.cos(a), y + 0.16 * s * math.sin(a), 0.1), petal,
                   scale=(0.17 * s, 0.07 * s, 0.02), rotation=(0, 0, a), segments=12, rings=6)
        sphere(0.04 * s, (x, y, 0.12), centre)
    for a in (2.2, 3.6, 5.0):
        leaf(Vector((0.4 * math.cos(a), 0.4 * math.sin(a), 0.0)), 0.3, 0.12, leafm, a, 0.1)


def icon_madder_root():
    root = c.plain((0.62, 0.16, 0.10), 0.7, "mad-root")
    rng = random.Random(4)
    for _ in range(9):
        pts = [(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 0.3)]
        a = rng.uniform(0, 6.28)
        for k in range(1, 4):
            pts.append((pts[-1][0] + 0.25 * math.cos(a + rng.uniform(-0.5, 0.5)),
                        pts[-1][1] + 0.25 * math.sin(a + rng.uniform(-0.5, 0.5)), 0.3 - 0.08 * k))
        curve_path(pts, 0.04, root, "root")


def icon_indigo_leaves():
    leafm = c.plain((0.14, 0.34, 0.14), 0.45, "ind-leaf")
    rng = random.Random(5)
    for _ in range(18):
        leaf(Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 0.2))), 0.18, 0.09, leafm,
             rng.uniform(0, 6.28), rng.uniform(-0.2, 0.2))


def icon_indigo_seed():
    seedm = c.plain((0.35, 0.24, 0.12), 0.7, "ind-seed")
    pile(lambda p, r: sphere(0.06, p, seedm, scale=(1.4, 1, 1), rotation=(0, 0, r.uniform(0, 6))), 40, 0.55, 6, 0.2)


def icon_lint():
    fluff = c.wax((0.98, 0.97, 0.94), "cot-fluff", scale=0.02, rough=0.95)
    pile(lambda p, r: sphere(r.uniform(0.18, 0.3), p + Vector((0, 0, 0.15)), fluff), 14, 0.45, 7, 0.3)


def icon_thread():
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=1.1, location=(0, 0, 0.55))
    obj_mat(bpy.context.object, wood())
    c.cylinder(0.32, 0.8, (0, 0, 0.15), c.wax((0.97, 0.96, 0.92), "thread", scale=0.02, rough=0.9), segments=48)
    helix((0, 0), 0.325, 0.18, 0.92, 22, 0.008, c.plain((0.88, 0.86, 0.80), 0.9, "thread-line"))


def icon_braided_wick():
    cord = c.wax((0.96, 0.95, 0.90), "braid", scale=0.02, rough=0.9)
    pts = []
    for i in range(140):
        t = i / 139 * 3.0 * 2 * math.pi
        r = 0.55 - 0.1 * i / 139
        pts.append((r * math.cos(t), r * math.sin(t), 0.04 * i / 139 + 0.05 * math.sin(t * 9) * 0.1))
    curve_path(pts, 0.045, cord, "coil", smooth=False)


def icon_wick_tab():
    tab = c.metal((0.75, 0.75, 0.78), 0.3)
    for (x, y, t) in ((0, 0, 0), (0.45, 0.2, 0.3), (-0.4, 0.25, -0.2), (0.1, 0.5, 0.5)):
        cyl_at(0.25, 0.04, (x, y, 0.1), tab, (t, 0, 0), 48)
        cyl_at(0.08, 0.14, (x, y, 0.17), tab, (t, 0, 0), 24)


def icon_wick(size):
    def build():
        thickness = {"small": 0.02, "medium": 0.035, "large": 0.055}[size]
        calibrated_wick(thickness)
    return build


def icon_wooden_wick():
    c.box((0.6, 0.03, 1.2), (0, 0, 0.12), wood(), bevel=0.0)
    tab = c.metal((0.75, 0.75, 0.78), 0.3)
    c.box((0.35, 0.3, 0.12), (0, 0, 0), tab, bevel=0.02)


def icon_pomade():
    c.cylinder(0.6, 0.25, (0, 0, 0), c.metal((0.75, 0.75, 0.78), 0.25), segments=64)
    c.cylinder(0.55, 0.004, (0, 0, 0.22), c.wax((0.96, 0.93, 0.85), "pomade-fat", scale=0.03), segments=64)
    petal = c.plain((0.98, 0.98, 0.95), 0.5, "jas-petal")
    rng = random.Random(8)
    for _ in range(6):
        x, y = rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)
        for q in range(5):
            a = 2 * math.pi * q / 5
            sphere(1, (x + 0.06 * math.cos(a), y + 0.06 * math.sin(a), 0.235), petal, scale=(0.07, 0.03, 0.01),
                   rotation=(0, 0, a), segments=8, rings=4)


def powder(colour, name):
    def build():
        sphere(0.6, (0, 0, 0), c.plain(colour, 0.95, name), scale=(1, 1, 0.5))
        rng = random.Random(len(name))
        for _ in range(12):
            sphere(0.05, (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0.0), c.plain(colour, 0.95, name),
                   scale=(1, 1, 0.5))
    return build


def icon_verdigris():
    m = c.plain((0.30, 0.66, 0.55), 0.5, "verdigris")
    rng = random.Random(9)
    for _ in range(14):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rng.uniform(0.12, 0.22), subdivisions=1,
                                              location=(rng.uniform(-0.45, 0.45), rng.uniform(-0.45, 0.45), rng.uniform(0, 0.2)))
        obj_mat(bpy.context.object, m)


def dye_chips(colour):
    def build():
        m = c.wax(colour, "chip-%.2f-%.2f" % colour[:2], scale=0.03, rough=0.35)
        pile(lambda p, r: _chip(p, r, m), 22, 0.55, int(colour[0] * 100), 0.25)
    return build


def _chip(p, r, m):
    cyl_at(0.12, 0.04, (p.x, p.y, p.z), m, (r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), 0), 24)


def jar_icon(colour, lit, wooden=False, defect=False, label=None, dark=False):
    def build():
        jar_candle(0, 0, 0, 0.5, 0.55, colour, random.Random(1), lit=lit, wooden=wooden, defect=defect, label=label,
                   dark_pot=dark)
    return build


def icon_taper():
    taper = c.wax((0.93, 0.86, 0.62), "taper-wax", scale=0.05)
    brassm = brass()
    for x, lit in ((-0.25, True), (0.25, False)):
        c.cylinder(0.25, 0.06, (x, 0, 0), brassm, segments=48)
        c.cylinder(0.08, 0.2, (x, 0, 0.06), brassm, segments=24)
        c.cylinder(0.06, 1.6, (x, 0, 0.2), taper, segments=32, r_top=0.045)
        tip = c.wick((x, 0, 1.8), 0.08, 0.008, 0.05)
        if lit:
            c.flame(tip, 0.2)


def icon_scraps():
    rng = random.Random(11)
    cols = list(COLOURS.values()) + [c.IVORY, c.HONEY]
    for _ in range(16):
        col = rng.choice(cols)
        cyl_at(rng.uniform(0.08, 0.15), rng.uniform(0.1, 0.25),
               (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 0.1)),
               c.wax(col, "chunk-%.2f" % col[0], scale=0.03), (rng.uniform(0, 1.5), rng.uniform(0, 1.5), 0))


def icon_recovered():
    c.box((1.2, 0.8, 0.35), (0, 0, 0), c.wax((0.88, 0.80, 0.66), "recovered-block", scale=0.06, marble=(0.92, 0.75, 0.70)),
          bevel=0.08)


def icon_pack():
    jar_candle(0, 0, 0, 0.5, 0.6, COLOURS["rose"], random.Random(2), lit=True, label=(0.95, 0.92, 0.85))
    torus(0.51, 0.025, (0, 0, 0.32), c.plain((0.55, 0.30, 0.65), 0.6, "ribbon"))
    # a sprig of lavender tied to the ribbon
    for k in range(4):
        rod((0.35, -0.38, 0.3 + 0.02 * k), (0.55, -0.32, 0.75 + 0.03 * k), 0.01, c.plain((0.42, 0.52, 0.36), 0.6, "lav-stalk"))
        for j in range(5):
            sphere(0.025, (0.55 - 0.015 * j, -0.32 - 0.004 * j, 0.75 + 0.03 * k - 0.045 * j), c.plain((0.48, 0.34, 0.75), 0.6, "lav-flower"))


ICONS = {
    "wax-o-cotton": icon_cotton,
    "wax-o-cottonseed": icon_cottonseed,
    "wax-o-lavender": icon_lavender,
    "wax-o-jasmine": icon_jasmine,
    "wax-o-madder-root": icon_madder_root,
    "wax-o-indigo-leaves": icon_indigo_leaves,
    "wax-o-indigo-seed": icon_indigo_seed,
    "wax-o-cotton-lint": icon_lint,
    "wax-o-cotton-thread": icon_thread,
    "wax-o-braided-wick": icon_braided_wick,
    "wax-o-wick-tab": icon_wick_tab,
    "wax-o-calibrated-wick-small": icon_wick("small"),
    "wax-o-calibrated-wick": icon_wick("medium"),
    "wax-o-calibrated-wick-large": icon_wick("large"),
    "wax-o-wooden-wick": icon_wooden_wick,
    "wax-o-enfleurage-pomade": icon_pomade,
    "wax-o-ochre": powder((0.82, 0.55, 0.15), "ochre"),
    "wax-o-verdigris": icon_verdigris,
    "wax-o-fresh-crackling-candle": jar_icon(SOY, False, wooden=True, dark=True),
    "wax-o-crackling-candle": jar_icon(SOY, True, wooden=True, dark=True),
    "wax-o-dipped-taper": icon_taper,
    "wax-o-second-choice-candle": jar_icon(c.IVORY, False, defect=True),
    "wax-o-candle-scraps": icon_scraps,
    "wax-o-recovered-wax": icon_recovered,
    "wax-o-workshop-pack": icon_pack,
    "wax-o-lavender-essential-oil": lambda: bottle((0.70, 0.40, 0.10), (0.75, 0.62, 0.85), "lav-bottle"),
    "wax-o-hydrosol": lambda: droplet((0.72, 0.80, 0.95), "hydrosol-drop", scale=0.3),
    "wax-o-absolute": lambda: droplet((0.62, 0.42, 0.12), "absolute-drop", scale=0.05),
    "wax-o-fragrance-oil": lambda: bottle((0.92, 0.88, 0.92), (0.90, 0.55, 0.65), "frag-bottle"),
    "wax-o-scented-soy-wax": scented_wax,
}
for _name, _col in COLOURS.items():
    ICONS["wax-o-dye-chips-" + _name] = dye_chips(_col)
    ICONS["wax-o-fresh-candle-" + _name] = jar_icon(_col, False)
    ICONS["wax-o-scented-jar-candle-" + _name] = jar_icon(_col, True)
for _name, (_fn, _size) in MACHINES.items():
    ICONS[_name] = (lambda fn: (lambda: fn(random.Random(5))))(_fn)
for _name, _fn in PLANTS.items():
    ICONS[_name] = (lambda fn: (lambda: fn(11)))(_fn)

# technology pictures (rendered at 512, reduced to 256 by make_workshop.py)
TECHS = {
    "wax-o-wicks": lambda: (icon_braided_wick(), [calibrated_wick(t, 1.1, x) for t, x in ((0.02, 0.9), (0.035, 1.25), (0.055, 1.6))]),
    "wax-o-fragrance": lambda: still(random.Random(5)),
    "wax-o-colours": lambda: [jar_candle(x, y, 0, 0.35, 0.55, col, random.Random(3), lit=True)
                              for (x, y), col in zip(((-0.4, 0.4), (0.4, 0.4), (-0.4, -0.4), (0.4, -0.4)), COLOURS.values())],
    "wax-o-curing": lambda: curing_cabinet(random.Random(5)),
    "wax-o-recycling": lambda: candle_recycler(random.Random(5)),
    "wax-o-workshop-science": icon_pack,
}


def icon(name, build, folder="icons"):
    scene = fresh()
    build()
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE")
           for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * 2.2
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(25), math.radians(35)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(os.path.join(RAW, folder, name + ".png"), 96)


def job_icons():
    for name, build in ICONS.items():
        if wanted(name):
            icon(name, build)
    for name, build in TECHS.items():
        if wanted(name):
            icon(name, build, "tech")


def main():
    jobs = {"machines": job_machines, "plants": job_plants, "icons": job_icons}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
