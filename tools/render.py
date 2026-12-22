"""Renders Wax-O's graphics with Blender 5.2 (run through tools/make_graphics.py).

Usage:
  blender --background --factory-startup --python tools/render.py -- [job ...]

Jobs: buildings, rushes, machines, plants, icons (all icons), icons2 (milestone 2
icons only), tech, planet (default: all). Writes raw renders to
tools/build/raw/; make_graphics.py crops them into graphics/ and writes
prototypes/sprites.lua.

Buildings and rushes use Factorio's projection (see concept.py): an
orthographic camera pitched 45 degrees over a world stretched by sqrt(2) on
Y and Z, 64 px per tile. Each one is rendered on a square canvas centred on
the entity, in three passes:
  color   the model, lit by a sun from the top left
  shadow  only the shadow it casts on the ground
  glow    only its flames and burners (drawn additive at night in game)
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402  (shared materials and shapes)

RAW = os.path.join(HERE, "build", "raw")
PX_PER_TILE = 64
GLOW_MATERIALS = ("flame", "burner")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
# --names a,b,c: only these icons (or machines, with the machines job)
NAMES = ARGS[ARGS.index("--names") + 1].split(",") if "--names" in ARGS else None
if NAMES:
    ARGS = [a for a in ARGS if a != "--names" and a != ",".join(NAMES)]
JOBS = [a for a in ARGS if not a.startswith("--")] or ["buildings", "rushes", "machines", "plants", "icons", "tech",
                                                        "planet"]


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


# ---------------------------------------------------------------- models

def pouring_line(rng):
    """Ligne de coulée (3x3): a heated copper reservoir on a wax plinth feeds a
    nozzle over a row of tin moulds; poured candles wait at the end of the
    row; a spool of wick at the back; a taper burns on the corner."""
    body = c.wax(c.ROSE, "line-body", scale=0.35)
    trim = c.wax(c.IVORY, "line-trim", scale=0.3)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    tin = c.metal((0.78, 0.78, 0.80), 0.3)
    wood = c.plain((0.30, 0.17, 0.08), 0.7)
    ozo = c.wax((0.34, 0.18, 0.05), "ozokerite-wax", scale=0.15)
    c.box((2.7, 2.7, 0.32), (0, 0, 0), body, bevel=0.14)
    c.box((2.5, 0.5, 0.06), (0, 0.95, 0.32), trim, bevel=0.03)
    # wax runs over the front edge of the plinth
    starts = [(rng.uniform(-1.1, 1.1), -1.33, 0.3, (0, -1)) for _ in range(7)]
    c.runs("line-runs", c.wax(c.ROSE, "line-drips", scale=0.04), starts, rng, width=(0.05, 0.08), length=(0.08, 0.22))
    # reservoir: copper drum on legs, burner glowing under it
    rx, ry, rz = -0.55, 0.55, 0.5
    for dx, dy in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)):
        c.cylinder(0.05, rz - 0.32, (rx + dx, ry + dy, 0.32), brass, segments=16)
    c.cylinder(0.62, 0.85, (rx, ry, rz), copper)
    for z in (rz + 0.12, rz + 0.73):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.63, minor_radius=0.025, location=(rx, ry, z), major_segments=96)
        bpy.context.object.data.materials.append(brass)
    c.cylinder(0.6, 0.06, (rx, ry, rz + 0.85), brass, r_top=0.45)
    burner = bpy.data.materials.get("burner") or bpy.data.materials.new("burner")
    burner.use_nodes = True
    gb = burner.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.08, 0.02, 0.01, 1)
    gb.inputs["Emission Color"].default_value = (1.0, 0.42, 0.10, 1)
    gb.inputs["Emission Strength"].default_value = 4.0
    c.cylinder(0.4, 0.04, (rx, ry, 0.33), burner, segments=48)
    c.point((rx, ry - 0.2, 0.42), 30, radius=0.3)
    # nozzle arm reaching over the moulds
    arm_start = Vector((rx + 0.45, ry - 0.3, rz + 0.55))
    nozzle = Vector((-0.15, -0.55, 0.95))
    mid = (arm_start + nozzle) / 2
    d = nozzle - arm_start
    bpy.ops.mesh.primitive_cylinder_add(radius=0.055, depth=d.length, location=mid)
    obj = bpy.context.object
    obj.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(copper)
    c.cylinder(0.07, 0.14, (nozzle.x, nozzle.y, nozzle.z - 0.14), brass, r_top=0.05)
    # the mould track: a wooden rail with tin moulds
    c.box((2.5, 0.5, 0.08), (0, -0.55, 0.32), wood, bevel=0.02)
    mould_top = 0.32 + 0.08 + 0.3
    for i, x in enumerate((-1.0, -0.55, -0.15, 0.3, 0.75)):
        c.cylinder(0.15, 0.3, (x, -0.55, 0.4), tin, segments=40)
        if x > -0.6:  # filled moulds
            level = 0.27 if x > -0.2 else 0.12
            c.cylinder(0.135, level, (x, -0.55, 0.41), ozo, segments=40)
            if x > -0.2:
                c.wick((x, -0.55, 0.41 + level), 0.12, 0.012, 0.0)
    # the pour from the nozzle into the third mould
    c.cylinder(0.022, nozzle.z - 0.14 - 0.53, (nozzle.x, nozzle.y, 0.53), c.liquid((0.80, 0.48, 0.15), "pour"),
               segments=16, r_top=0.03)
    # unmoulded candles waiting at the end
    c.cylinder(0.13, 0.5, (1.15, -0.45, 0.4), ozo, segments=40)
    c.wick((1.15, -0.45, 0.9), 0.1, 0.012, 0.1)
    # spool of wick on a stand
    sx, sy = 0.75, 0.75
    c.box((0.12, 0.5, 0.35), (sx - 0.25, sy, 0.38), wood, bevel=0.02)
    c.box((0.12, 0.5, 0.35), (sx + 0.25, sy, 0.38), wood, bevel=0.02)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.38, location=(sx, sy, 0.62), rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(c.plain((0.92, 0.88, 0.78), 0.9, "cotton"))
    # a taper on the corner: lit while the line works
    c.candle(1.1, 1.05, 0.12, 1.2, c.IVORY, rng)


def rushes(seed):
    """A clump of rushes (joncs): tapering green stems, a few brown tufts."""
    rng = random.Random(seed)
    greens = [(0.20, 0.36, 0.10), (0.28, 0.42, 0.12), (0.36, 0.44, 0.16), (0.24, 0.30, 0.10)]
    tuft = c.plain((0.36, 0.20, 0.08), 0.8, "tuft")
    for i in range(rng.randint(22, 32)):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0, 0.28)
        x, y = r * math.cos(a), r * math.sin(a)
        h = rng.uniform(0.55, 1.15)
        mat = c.plain(rng.choice(greens), 0.55)
        stem = c.cylinder(0.016, h, (0, 0, 0), mat, segments=8, r_top=0.002)
        stem.location = (x, y, 0)
        lean = 0.12 + r * 0.6
        stem.rotation_euler = (lean * math.sin(a) * -1, lean * math.cos(a), 0)
        if rng.random() < 0.35:
            t = rng.uniform(0.6, 0.8)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.035, location=(0, 0.02, h * t), segments=12, ring_count=8)
            blob = bpy.context.object
            blob.scale = (0.8, 0.8, 1.6)
            blob.data.materials.append(tuft)
            blob.parent = stem


# ---------------------------------------------------------------- milestone 2: shared parts

def burner_mat(strength=4.0):
    """Glowing burner/heater surface (drawn in the glow pass)."""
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
    """Glazed stoneware with speckles."""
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


def tinted_glass(colour, name):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["IOR"].default_value = 1.33
    c.MATS[name] = m
    return m


def oil(colour, name, murky=False):
    """Vegetable oil: glossy, clear (refined) or cloudy (crude)."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["IOR"].default_value = 1.47
    if murky:
        b.inputs["Subsurface Weight"].default_value = 1.0
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.7, 0.3)
        b.inputs["Subsurface Scale"].default_value = 0.08
    else:
        b.inputs["Transmission Weight"].default_value = 0.85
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
    """A cylinder from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=d.length, location=(a + b) / 2, vertices=segments)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    return obj_mat(o, mat)


def curve_path(points, thickness, mat, name="path"):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 3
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
    return curve_path(pts, thickness, mat, "helix")


def pipe_stub(fx, fy, direction, z=0.35):
    """A copper pipe and brass flange where a Factorio fluid connection is:
    (fx, fy) the tile offset (+y south), direction "N", "E", "S" or "W"."""
    copper = c.metal((0.95, 0.52, 0.32), 0.25)
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[direction]
    x, y = fx, -fy
    edge = Vector((x + dx * 0.5, y + dy * 0.5, z))
    inner = Vector((x - dx * 0.1, y - dy * 0.1, z))
    rod(inner, edge, 0.11, copper)
    rod(edge - Vector((dx, dy, 0)) * 0.06, edge, 0.15, brass)


def mat_colour(mat):
    return tuple(mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)[:3]


def plinth(size, mat, rng, height=0.28, runs=True):
    """The wax base of a machine, with wax runs over its front edge."""
    side = size - 0.3
    c.box((side, side, height), (0, 0, 0), mat, bevel=0.12)
    if runs:
        starts = [(rng.uniform(-side / 2 + 0.2, side / 2 - 0.2), -side / 2 + 0.02, height - 0.02, (0, -1))
                  for _ in range(int(size * 2.5))]
        c.runs(f"runs-{mat.name}", c.wax(mat_colour(mat), "drips-" + mat.name, scale=0.04),
               starts, rng, width=(0.04, 0.07), length=(0.06, 0.2))
    return height


def wood():
    return c.plain((0.36, 0.20, 0.09), 0.7, "wood")


# ---------------------------------------------------------------- milestone 2: machines

def huller(rng):
    """Décortiqueuse (2x2): beans fall from a wooden hopper into a brass drum
    that cracks the hulls; hulls slide out to the left, kernels to the right."""
    body = c.wax(c.SAGE, "huller-body", scale=0.3)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    copper = c.metal((0.95, 0.52, 0.32), 0.25)
    h = plinth(2, body, rng)
    for x in (-0.55, 0.55):
        c.box((0.12, 0.7, 0.55), (x, 0.1, h), c.wax(c.IVORY, "huller-frame", scale=0.25), bevel=0.04)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.3, depth=1.0, location=(0, 0.1, h + 0.55),
                                        rotation=(0, math.pi / 2, 0), vertices=48)
    obj_mat(bpy.context.object, brass).data.shade_smooth()
    for x in (-0.35, 0.0, 0.35):
        torus(0.305, 0.022, (x, 0.1, h + 0.55), copper, rotation=(0, math.pi / 2, 0))
    hopper = c.cylinder(0.14, 0.45, (0, 0.18, h + 0.8), wood(), segments=4, r_top=0.5)
    hopper.rotation_euler = (0, 0, math.pi / 4)
    bean = c.plain((0.80, 0.64, 0.40), 0.5, "bean")
    for _ in range(40):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.28)
        sphere(0.05, (r * math.cos(a), 0.18 + r * math.sin(a), h + 1.22 + rng.uniform(0, 0.05)), bean,
               scale=(1.2, 0.9, 0.8), segments=10, rings=6)
    rod((-0.35, -0.2, h + 0.4), (-0.6, -0.6, h + 0.08), 0.06, copper)
    rod((0.35, -0.2, h + 0.4), (0.6, -0.6, h + 0.08), 0.06, copper)
    hull = c.plain((0.45, 0.30, 0.15), 0.8, "hull")
    kernel = c.plain((0.95, 0.85, 0.55), 0.5, "kernel")
    for _ in range(22):
        sphere(0.04, (-0.6 + rng.uniform(-0.12, 0.12), -0.62 + rng.uniform(-0.1, 0.1), h + 0.02 + rng.uniform(0, 0.05)),
               hull, scale=(1.3, 1.0, 0.35), segments=8, rings=5,
               rotation=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)))
    c.cylinder(0.16, 0.12, (0.6, -0.6, h), c.plain((0.30, 0.17, 0.08), 0.7, "basket"), segments=24)
    for _ in range(14):
        sphere(0.04, (0.6 + rng.uniform(-0.09, 0.09), -0.6 + rng.uniform(-0.09, 0.09), h + 0.12), kernel,
               scale=(1.1, 0.9, 0.5), segments=8, rings=5)
    c.box((0.3, 0.3, 0.3), (0.55, 0.6, h), copper, bevel=0.03)
    c.box((0.14, 0.02, 0.1), (0.55, 0.44, h + 0.1), burner_mat(), bevel=0.01)
    c.candle(-0.6, 0.62, 0.07, 0.55, c.IVORY, rng)


def screw_press(rng):
    """Presse à vis (3x3): a bronze screw drives a plate down into a slatted
    cage of seeds; golden oil runs from the cage into a trough; pressed
    oilcake is stacked at the front."""
    body = c.wax(c.IVORY, "press-body", scale=0.35)
    bronze = c.metal((0.80, 0.55, 0.28), 0.32)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    iron = c.metal((0.35, 0.34, 0.33), 0.45)
    h = plinth(3, body, rng)
    cx, cy = 0.0, 0.25
    for x in (-0.6, 0.6):
        c.cylinder(0.1, 2.0, (cx + x, cy, h), bronze, segments=24)
        c.cylinder(0.16, 0.1, (cx + x, cy, h), brass, segments=24)
    c.box((1.5, 0.32, 0.22), (cx, cy, h + 1.95), bronze, bevel=0.04)
    c.cylinder(0.08, 1.2, (cx, cy, h + 0.95), brass, segments=24)
    helix((cx, cy), 0.1, h + 1.0, h + 2.1, 7, 0.035, brass)
    torus(0.36, 0.03, (cx, cy, h + 2.35), iron)
    for a in range(4):
        ang = a * math.pi / 4
        rod((cx - 0.36 * math.cos(ang), cy - 0.36 * math.sin(ang), h + 2.35),
            (cx + 0.36 * math.cos(ang), cy + 0.36 * math.sin(ang), h + 2.35), 0.018, iron)
    c.cylinder(0.06, 0.2, (cx, cy, h + 2.17), brass, segments=16)
    c.cylinder(0.5, 0.1, (cx, cy, h + 0.9), iron, segments=48)
    c.cylinder(0.46, 0.55, (cx, cy, h + 0.25), c.plain((0.55, 0.36, 0.14), 0.8, "seedmash"), segments=48)
    for i in range(20):
        a = 2 * math.pi * i / 20
        _o = c.box((0.06, 0.03, 0.6), (cx + 0.49 * math.cos(a), cy + 0.49 * math.sin(a), h + 0.25), wood(), bevel=0.005)
        _o.rotation_euler = (0, 0, a + math.pi / 2)
    torus(0.5, 0.03, (cx, cy, h + 0.3), iron)
    torus(0.5, 0.03, (cx, cy, h + 0.8), iron)
    c.cylinder(0.56, 0.06, (cx, cy, h + 0.2), iron, segments=48)
    golden = oil((0.85, 0.55, 0.08), "press-oil")
    rod((cx + 0.2, cy - 0.5, h + 0.26), (cx + 0.3, cy - 0.85, h + 0.22), 0.05, brass)
    c.cylinder(0.025, 0.12, (cx + 0.3, cy - 0.88, h + 0.1), golden, segments=12)
    c.box((1.2, 0.3, 0.14), (cx + 0.4, -1.0, h), wood(), bevel=0.02)
    c.box((1.12, 0.22, 0.02), (cx + 0.4, -1.0, h + 0.11), golden, bevel=0.005)
    rod((cx + 1.0, -1.0, h + 0.07), (1.2, -0.1, h + 0.07), 0.05, brass)
    pipe_stub(1, 0, "E", z=h + 0.1)
    cake = c.plain((0.42, 0.26, 0.11), 0.85, "oilcake")
    for i in range(4):
        c.cylinder(0.2, 0.06, (-0.95, -0.85, h + i * 0.065), cake, segments=24)
    for i in range(3):
        c.cylinder(0.2, 0.06, (-0.55, -1.0, h + i * 0.065), cake, segments=24)
    c.candle(1.05, 0.95, 0.11, 1.0, c.HONEY, rng)


def oil_refinery(rng):
    """Raffinerie d'huile (4x4): four tanks in a row for degumming,
    neutralising, bleaching and deodorising; sight glasses show the oil
    getting clearer, from dark amber to pale gold."""
    body = c.wax(c.ROSE, "refinery-body", scale=0.35)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    h = plinth(4, body, rng)
    colours = [(0.55, 0.26, 0.04), (0.75, 0.42, 0.06), (0.90, 0.62, 0.12), (1.0, 0.85, 0.35)]
    xs = (-1.3, -0.43, 0.43, 1.3)
    for i, (x, col) in enumerate(zip(xs, colours)):
        y = 0.45
        tank_h = 1.5 - i * 0.12
        c.cylinder(0.36, tank_h, (x, y, h), c.wax(c.IVORY, "tank-wax", scale=0.3), segments=48)
        for z in (0.1, tank_h - 0.1):
            torus(0.365, 0.025, (x, y, h + z), brass)
        sphere(0.36, (x, y, h + tank_h), copper, scale=(1, 1, 0.45), segments=32, rings=16)
        c.box((0.12, 0.05, tank_h * 0.7), (x, y - 0.35, h + tank_h * 0.15), c.glass(), bevel=0.02)
        c.box((0.1, 0.04, tank_h * 0.55), (x, y - 0.355, h + tank_h * 0.16),
              oil(col, f"refinery-oil-{i}", murky=i < 2), bevel=0.01)
        if i < 3:
            rod((x, y, h + tank_h + 0.05), (xs[i + 1], y, h + tank_h - 0.07), 0.05, copper)
    rod((-2.0, 0.5, h + 0.3), (-1.6, 0.5, h + 0.3), 0.07, copper)
    # the second input, two tiles further south, climbs to the front manifold
    rod((-1.55, -1.5, h + 0.3), (-1.55, -0.2, h + 0.35), 0.07, copper)
    rod((-1.55, -0.2, h + 0.35), (-1.45, -0.2, h + 0.35), 0.07, copper)
    pipe_stub(-1.5, -0.5, "W", z=h + 0.3)
    pipe_stub(-1.5, 1.5, "W", z=h + 0.3)
    rod((1.3, 0.1, h + 0.2), (1.3, -0.5, h + 0.2), 0.07, copper)
    rod((1.3, -0.5, h + 0.2), (1.6, -0.5, h + 0.2), 0.07, copper)
    pipe_stub(1.5, 0.5, "E", z=h + 0.2)
    c.box((0.4, 0.06, 0.16), (0.43, 0.06, h + 0.02), burner_mat(), bevel=0.02)
    # front manifold with a hand valve under each tank
    iron = c.metal((0.30, 0.29, 0.28), 0.45)
    rod((-1.45, -0.2, h + 0.35), (1.45, -0.2, h + 0.35), 0.06, copper)
    for x in xs:
        rod((x, 0.1, h + 0.35), (x, -0.2, h + 0.35), 0.05, copper)
        c.cylinder(0.03, 0.2, (x, -0.2, h + 0.35), brass, segments=12)
        torus(0.1, 0.018, (x, -0.2, h + 0.57), iron)
        for k in range(3):
            ang = k * math.pi / 3
            rod((x - 0.1 * math.cos(ang), -0.2 - 0.1 * math.sin(ang), h + 0.57),
                (x + 0.1 * math.cos(ang), -0.2 + 0.1 * math.sin(ang), h + 0.57), 0.01, iron)
    # a pallet of bleaching earth sacks
    c.box((0.9, 0.6, 0.08), (-0.7, -1.15, h), wood(), bevel=0.01)
    sack = c.plain((0.86, 0.80, 0.68), 0.9, "sack")
    for (x, y, z) in ((-0.92, -1.15, 0), (-0.48, -1.15, 0), (-0.7, -1.15, 0.2)):
        c.box((0.4, 0.5, 0.2), (x, y, h + 0.08 + z), sack, bevel=0.07)
    c.candle(1.45, -1.3, 0.11, 0.8, c.IVORY, rng)


def electrolyser(rng):
    """Électrolyseur (2x2): two glass bells over copper electrodes in a tub
    of water; hydrogen bubbles rise under the bells."""
    body = c.wax(c.SKY, "electrolyser-body", scale=0.3)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    tub = c.wax(c.IVORY, "tub-wax", scale=0.25)
    h = plinth(2, body, rng, height=0.2)
    c.box((1.5, 1.0, 0.42), (0, 0.15, h), tub, bevel=0.08)
    water = tinted_glass((0.35, 0.65, 0.85), "water")
    c.box((1.36, 0.86, 0.02), (0, 0.15, h + 0.38), water, bevel=0.01)
    bubble = tinted_glass((0.95, 0.98, 1.0), "bubble")
    for x in (-0.38, 0.38):
        sphere(0.3, (x, 0.15, h + 0.4), tinted_glass((0.70, 0.85, 0.95), "bell-glass"), scale=(1, 1, 1.4),
               segments=32, rings=16)
        torus(0.3, 0.02, (x, 0.15, h + 0.42), brass)
        sphere(0.04, (x, 0.15, h + 0.82), brass, segments=12, rings=8)
        c.cylinder(0.035, 0.6, (x, 0.15, h + 0.2), copper, segments=12)
        for _ in range(9):
            sphere(rng.uniform(0.015, 0.035), (x + rng.uniform(-0.12, 0.12), 0.15 + rng.uniform(-0.12, 0.12),
                                                 h + 0.45 + rng.uniform(0, 0.3)), bubble, segments=10, rings=6)
        rod((x, 0.15, h + 0.82), (x, 0.65, h + 0.82), 0.025, copper)
    c.box((1.0, 0.12, 0.08), (0, 0.65, h + 0.78), copper, bevel=0.01)
    c.box((0.5, 0.2, 0.5), (0, 0.68, h + 0.35), tub, bevel=0.04)
    sphere(0.05, (0, 0.56, h + 0.72), burner_mat(), segments=12, rings=8)
    pipe_stub(-0.5, 0.5, "W", z=h + 0.2)
    pipe_stub(0.5, 0.5, "E", z=h + 0.2)
    rod((0.38, 0.15, h + 0.95), (0.6, -0.5, h + 0.95), 0.03, brass)
    rod((0.6, -0.5, h + 0.95), (0.6, -0.5, h + 0.2), 0.03, brass)


def hydrogenator(rng):
    """Hydrogénateur (3x3): a riveted autoclave on wax saddles where oil and
    hydrogen meet a copper catalyst; set wax leaves as flakes down a chute."""
    body = c.wax(c.LAVENDER, "hydro-body", scale=0.35)
    steel = c.metal((0.62, 0.62, 0.64), 0.35)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    h = plinth(3, body, rng)
    for x in (-0.75, 0.75):
        c.box((0.3, 1.1, 0.5), (x, 0.25, h), c.wax(c.IVORY, "saddle", scale=0.3), bevel=0.06)
    y, z, r = 0.25, h + 0.95, 0.55
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=1.9, location=(0, y, z), rotation=(0, math.pi / 2, 0),
                                        vertices=64)
    obj_mat(bpy.context.object, steel).data.shade_smooth()
    for x in (-0.95, 0.95):
        sphere(r, (x, y, z), steel, scale=(0.4, 1, 1), segments=48, rings=24)
    rivet = c.metal((0.45, 0.45, 0.47), 0.4)
    for x in (-0.85, -0.3, 0.3, 0.85):
        torus(r + 0.01, 0.03, (x, y, z), copper, rotation=(0, math.pi / 2, 0))
        for k in range(16):
            a = 2 * math.pi * k / 16
            sphere(0.022, (x + 0.06, y + (r + 0.02) * math.cos(a), z + (r + 0.02) * math.sin(a)), rivet,
                   segments=8, rings=5)
    c.cylinder(0.18, 0.12, (0.35, y, z + r - 0.05), steel, segments=32)
    c.cylinder(0.035, 0.3, (-0.3, y, z + r - 0.05), brass, segments=12)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=0.06, location=(-0.3, y - 0.02, z + r + 0.35),
                                        rotation=(math.pi / 2, 0, 0), vertices=32)
    obj_mat(bpy.context.object, brass)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.135, depth=0.01, location=(-0.3, y - 0.055, z + r + 0.35),
                                        rotation=(math.pi / 2, 0, 0), vertices=32)
    obj_mat(bpy.context.object, c.plain((0.95, 0.93, 0.88), 0.4, "gauge-face"))
    _o = c.box((0.012, 0.01, 0.11), (-0.3, y - 0.065, z + r + 0.3), c.plain((0.05, 0.05, 0.05), 0.5, "needle"), bevel=0)
    _o.rotation_euler = (0, 0.7, 0)
    rod((0.5, y - 0.4, z - 0.4), (0.75, -1.0, h + 0.3), 0.07, copper)
    c.box((0.55, 0.4, 0.25), (0.8, -1.05, h), wood(), bevel=0.02)
    flake = c.wax((0.92, 0.88, 0.78), "flake-wax", scale=0.03)
    for _ in range(40):
        _o = c.box((0.07, 0.05, 0.008), (0.8 + rng.uniform(-0.22, 0.22), -1.05 + rng.uniform(-0.16, 0.16),
                                     h + 0.24 + rng.uniform(0, 0.05)), flake, bevel=0)
        _o.rotation_euler = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 3))
    c.box((0.6, 0.35, 0.3), (0, y - 0.35, h), c.metal((0.25, 0.24, 0.23), 0.5), bevel=0.03)
    c.box((0.4, 0.02, 0.16), (0, y - 0.53, h + 0.07), burner_mat(), bevel=0.01)
    for k in range(4):
        c.box((0.02, 0.03, 0.18), (-0.15 + k * 0.1, y - 0.545, h + 0.06), c.metal((0.25, 0.24, 0.23), 0.5), bevel=0)
    pipe_stub(-1, -1, "W", z=h + 0.35)
    rod((-0.95, 1.0, h + 0.35), (-0.75, y + 0.3, z - 0.2), 0.06, copper)
    pipe_stub(-1, 1, "W", z=h + 0.35)
    rod((-0.95, -1.0, h + 0.35), (-0.55, y - 0.35, z - 0.35), 0.06, copper)
    c.candle(-0.2, -1.1, 0.1, 0.7, c.IVORY, rng)


def winterisation_tank(rng):
    """Cuve de winterisation (3x3): sunflower oil is chilled in a frosted tank
    wrapped in cooling coils; the window shows white wax crystals settling."""
    body = c.wax(c.IVORY, "winter-body", scale=0.35)
    frost = bpy.data.materials.new("frost")
    frost.use_nodes = True
    fb = frost.node_tree.nodes["Principled BSDF"]
    fb.inputs["Base Color"].default_value = (0.80, 0.88, 0.95, 1)
    fb.inputs["Metallic"].default_value = 0.6
    fb.inputs["Roughness"].default_value = 0.55
    fb.inputs["Coat Weight"].default_value = 0.5
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    h = plinth(3, body, rng)
    x0, y0 = 0.0, 0.3
    nodes, links = frost.node_tree.nodes, frost.node_tree.links
    rime = nodes.new("ShaderNodeTexNoise")
    rime.inputs["Scale"].default_value = 60
    rime.inputs["Detail"].default_value = 6
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (0.80, 0.86, 0.92, 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (0.97, 0.98, 1.0, 1)
    links.new(rime.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], fb.inputs["Base Color"])
    c.cylinder(0.8, 1.2, (x0, y0, h), frost, segments=64)
    sphere(0.8, (x0, y0, h + 1.2), frost, scale=(1, 1, 0.22), segments=48, rings=16)
    helix((x0, y0), 0.84, h + 0.95, h + 1.18, 3, 0.035, copper)
    c.box((0.6, 0.12, 0.62), (x0, y0 - 0.82, h + 0.25), c.glass(), bevel=0.04)
    c.box((0.54, 0.06, 0.55), (x0, y0 - 0.8, h + 0.28), oil((0.92, 0.82, 0.40), "winter-oil"), bevel=0.02)
    crystal = c.wax((0.97, 0.97, 0.95), "crystal-wax", scale=0.02, rough=0.25)
    for _ in range(30):
        _o = c.box((0.035, 0.015, rng.uniform(0.05, 0.12)), (x0 + rng.uniform(-0.22, 0.22), y0 - 0.86,
                                                      h + 0.3 + rng.uniform(0, 0.25) ** 1.5), crystal, bevel=0)
        _o.rotation_euler = (0, rng.uniform(-0.8, 0.8), 0)
    c.box((0.66, 0.06, 0.05), (x0, y0 - 0.86, h + 0.85), brass, bevel=0.01)
    c.box((0.66, 0.06, 0.05), (x0, y0 - 0.86, h + 0.22), brass, bevel=0.01)
    c.box((0.6, 0.6, 0.6), (0.85, 0.85, h), copper, bevel=0.05)
    for k in range(4):
        c.box((0.5, 0.02, 0.04), (0.85, 0.54, h + 0.12 + k * 0.12), brass, bevel=0)
    c.box((0.5, 0.4, 0.2), (-0.85, -1.0, h), wood(), bevel=0.02)
    for _ in range(20):
        _o = c.box((0.04, 0.02, 0.06), (-0.85 + rng.uniform(-0.18, 0.18), -1.0 + rng.uniform(-0.13, 0.13),
                                   h + 0.2 + rng.uniform(0, 0.04)), crystal, bevel=0)
        _o.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3))
    pipe_stub(-1, 0, "W", z=h + 0.3)
    rod((-1.2, 0, h + 0.3), (-0.75, y0 - 0.1, h + 0.3), 0.06, copper)
    pipe_stub(1, 0, "E", z=h + 0.3)
    rod((1.2, 0, h + 0.3), (0.75, y0 - 0.1, h + 0.3), 0.06, copper)
    c.candle(1.05, -1.0, 0.1, 0.7, c.IVORY, rng)


# ---------------------------------------------------------------- milestone 2: plants

LEAF_GREENS = [(0.16, 0.34, 0.08), (0.22, 0.40, 0.10), (0.28, 0.44, 0.12)]


def leaf(loc, length, width, mat, yaw, pitch=0.3):
    """A flattened ellipsoid leaf pointing along `yaw`, tilted by `pitch`."""
    o = sphere(1.0, loc, mat, scale=(length, width, length * 0.08), segments=12, rings=8)
    o.rotation_euler = (0, -pitch, yaw)
    return o


def soy_plant(seed):
    """Soybean bush: trifoliate leaves on branching stems, hairy pods."""
    rng = random.Random(seed)
    stem = c.plain((0.30, 0.38, 0.14), 0.6, "soy-stem")
    pod = c.plain((0.55, 0.52, 0.25), 0.9, "soy-pod")
    leaves = [c.plain(col, 0.5, f"soy-leaf-{i}") for i, col in enumerate(LEAF_GREENS)]
    for _ in range(rng.randint(10, 14)):
        a = rng.uniform(0, 2 * math.pi)
        reach = rng.uniform(0.25, 0.62)
        top = Vector((reach * math.cos(a), reach * math.sin(a), rng.uniform(0.55, 0.95)))
        rod((0, 0, 0), top, 0.018, stem, segments=8)
        for _ in range(rng.randint(1, 2)):
            centre = top + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), rng.uniform(-0.05, 0.08)))
            yaw0 = rng.uniform(0, 2 * math.pi)
            mat = rng.choice(leaves)
            for k in range(3):
                yaw = yaw0 + (k - 1) * 0.9
                off = Vector((math.cos(yaw), math.sin(yaw), 0)) * 0.1
                leaf(centre + off, 0.13, 0.075, mat, yaw, pitch=rng.uniform(0.1, 0.5))
        for _ in range(rng.randint(2, 4)):
            p = top * rng.uniform(0.35, 0.8)
            o = sphere(1.0, p, pod, scale=(0.07, 0.022, 0.022), segments=10, rings=6)
            o.rotation_euler = (0, rng.uniform(0.6, 1.2), a + rng.uniform(-0.5, 0.5))


def rapeseed_plant(seed):
    """Colza: tall stems, blue-green leaves below, bright yellow flower
    clusters (four petals) at the top, a few green seed pods."""
    rng = random.Random(seed)
    stem = c.plain((0.34, 0.46, 0.22), 0.5, "colza-stem")
    blue_leaf = c.plain((0.22, 0.36, 0.24), 0.45, "colza-leaf")
    yellow = c.plain((1.0, 0.82, 0.05), 0.5, "colza-flower")
    bud = c.plain((0.75, 0.70, 0.10), 0.5, "colza-bud")
    for _ in range(rng.randint(5, 8)):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.05, 0.35)
        base = Vector((r * math.cos(a), r * math.sin(a), 0))
        top = base + Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.uniform(1.4, 1.95)))
        rod(base, top, 0.022, stem, segments=8)
        for k in range(3):
            p = base + (top - base) * (0.12 + 0.18 * k)
            leaf(p, 0.24 - k * 0.05, 0.09, blue_leaf, rng.uniform(0, 2 * math.pi), pitch=0.4)
        for _ in range(26):
            u, v = rng.uniform(0, 2 * math.pi), rng.uniform(0, 1)
            p = top + Vector((0.13 * v * math.cos(u), 0.13 * v * math.sin(u), -0.18 * v * v + 0.02))
            for k in range(4):
                ang = k * math.pi / 2 + u
                o = sphere(1.0, p + Vector((math.cos(ang), math.sin(ang), 0)) * 0.018, yellow,
                           scale=(0.022, 0.014, 0.004), segments=8, rings=4)
                o.rotation_euler = (0, 0, ang)
        sphere(0.03, top + Vector((0, 0, 0.04)), bud, segments=8, rings=6)
        for _ in range(4):
            p = base + (top - base) * rng.uniform(0.6, 0.85)
            o = sphere(1.0, p, stem, scale=(0.09, 0.008, 0.008), segments=8, rings=4)
            o.rotation_euler = (0, -0.9, rng.uniform(0, 2 * math.pi))


def sunflower_plant(seed):
    """Two or three sunflowers: stems, heart-shaped leaves, big heads with a
    dark seed disc and a ring of yellow petals, facing the sun (south)."""
    from mathutils import Quaternion
    rng = random.Random(seed)
    stem = c.plain((0.30, 0.42, 0.14), 0.6, "sun-stem")
    leaf_mat = c.plain((0.20, 0.38, 0.09), 0.5, "sun-leaf")
    petal = c.plain((1.0, 0.72, 0.04), 0.5, "sun-petal")
    disc = c.plain((0.18, 0.10, 0.04), 0.9, "sun-disc")
    disc_ring = c.plain((0.42, 0.26, 0.06), 0.8, "sun-disc-ring")
    for i in range(rng.randint(2, 3)):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.15, 0.4) if i else 0.05
        base = Vector((r * math.cos(a), r * math.sin(a), 0))
        height = rng.uniform(1.8, 2.3) - 0.3 * i
        top = base + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.15, 0.0), height))
        rod(base, top, 0.035, stem, segments=10)
        for k in range(5):
            p = base + (top - base) * (0.15 + 0.15 * k)
            yaw = rng.uniform(0, 2 * math.pi)
            leaf(p + Vector((math.cos(yaw), math.sin(yaw), 0)) * 0.12, 0.2 - k * 0.02, 0.15 - k * 0.015,
                 leaf_mat, yaw, pitch=0.5)
        radius = rng.uniform(0.2, 0.27)
        tilt = math.radians(rng.uniform(50, 65))
        facing = Vector((0, -math.sin(tilt), math.cos(tilt)))
        centre = top + facing * 0.03
        q = facing.to_track_quat("Z", "Y")
        bpy.ops.mesh.primitive_cylinder_add(radius=radius * 0.62, depth=0.06, location=centre, vertices=32)
        o = obj_mat(bpy.context.object, disc)
        o.rotation_euler = q.to_euler()
        torus(radius * 0.62, 0.02, centre + facing * 0.03, disc_ring, rotation=q.to_euler())
        sphere(radius * 0.7, centre - facing * 0.05, stem, scale=(1, 1, 0.35), rotation=q.to_euler())
        n = 22
        for k in range(n):
            ang = 2 * math.pi * k / n
            local = Vector((math.cos(ang), math.sin(ang), 0)) * radius * 0.95
            o = sphere(1.0, centre + q @ local, petal, scale=(radius * 0.42, radius * 0.14, 0.01),
                       segments=10, rings=6)
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = q @ Quaternion((0, 0, 1), ang)


M2_MACHINES = {
    "wax-o-huller": (huller, 2),
    "wax-o-screw-press": (screw_press, 3),
    "wax-o-oil-refinery": (oil_refinery, 4),
    "wax-o-electrolyser": (electrolyser, 2),
    "wax-o-hydrogenator": (hydrogenator, 3),
    "wax-o-winterisation-tank": (winterisation_tank, 3),
}
PLANTS = {"wax-o-soy-plant": soy_plant, "wax-o-rapeseed-plant": rapeseed_plant,
          "wax-o-sunflower-plant": sunflower_plant}


# ---------------------------------------------------------------- Factorio-projection passes

def projection_passes(name, build, canvas_tiles, sun_strength=3.2):
    """Renders color, shadow and glow passes of `build()` on a square canvas
    of `canvas_tiles` tiles centred on the entity."""
    scene = fresh()
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    lights = [o for o in scene.objects if o.type == "LIGHT"]
    # ground shadow catcher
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
    # color: no ground
    ground.hide_render = True
    render(os.path.join(out, "color.png"), 128)
    # shadow: only what falls on the ground (flames cast none)
    ground.hide_render = False
    for obj in meshes:
        obj.visible_camera = False
    render(os.path.join(out, "shadow.png"), 48)
    for obj in meshes:
        obj.visible_camera = True
    ground.hide_render = True
    # glow: only flames and burners, hidden behind the rest of the model
    glowing = [o for o in meshes if is_glow(o)]
    if glowing:
        for obj in meshes:
            obj.is_holdout = not is_glow(obj)
        for light in lights + [sun]:
            light.hide_render = True
        background.inputs[1].default_value = 0.0
        render(os.path.join(out, "glow.png"), 48)


def job_buildings():
    projection_passes("wax-o-melter", lambda: c.melter(0, 0, random.Random(3)), 8)
    projection_passes("wax-o-pouring-line", lambda: pouring_line(random.Random(5)), 8)


def job_rushes():
    for i in range(1, 5):
        projection_passes(f"wax-o-rushes-{i}", lambda i=i: rushes(i * 17), 3)


def job_machines():
    """Milestone 2 machines."""
    for name, (fn, size) in M2_MACHINES.items():
        if NAMES and name not in NAMES:
            continue
        projection_passes(name, lambda fn=fn: fn(random.Random(5)), 10 if size > 3 else 8)


def job_plants():
    for name, fn in PLANTS.items():
        for i in range(1, 5):
            projection_passes(f"{name}-{i}", lambda fn=fn, i=i: fn(i * 31 + len(name)), 6)


# ---------------------------------------------------------------- icons

def lump(seed, radius, location, mat):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)
    offset = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    for v in bm.verts:
        n = noise.noise(v.co * (2.2 / radius) + offset)
        v.co *= 1 + 0.28 * n
    v_scale = (1.0, 0.85, 0.7)
    bmesh.ops.scale(bm, verts=bm.verts, vec=v_scale)
    bmesh.ops.translate(bm, verts=bm.verts, vec=location)
    return c.mesh_object("lump", bm, mat)


def icon_ozokerite():
    mat = c.wax((0.26, 0.13, 0.035), "ozokerite-lump", scale=0.06, rough=0.45, marble=(0.62, 0.38, 0.10))
    lump(1, 0.5, (0, 0, 0.35), mat)
    lump(2, 0.28, (0.62, -0.3, 0.2), mat)
    lump(3, 0.22, (-0.55, -0.4, 0.15), mat)


def icon_rush():
    mat = c.plain((0.28, 0.42, 0.12), 0.55)
    for i, (dx, rot) in enumerate(((-0.08, 0.5), (0.0, 0.42), (0.08, 0.34))):
        stem = c.cylinder(0.045, 2.0, (0, 0, 0), mat, segments=12, r_top=0.008)
        stem.location = (dx - 0.5, 0, 0)
        stem.rotation_euler = (0, rot + 0.3, 0)
    band = c.plain((0.62, 0.48, 0.30), 0.8, "band")
    bpy.ops.mesh.primitive_torus_add(major_radius=0.12, minor_radius=0.03, location=(-0.05, 0, 0.55),
                                     rotation=(0, 0.8, 0))
    bpy.context.object.data.materials.append(band)


def icon_rush_wick():
    curve = bpy.data.curves.new("pith", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 0.07
    curve.bevel_resolution = 4
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(2)
    for p, co in zip(spline.bezier_points, ((-0.9, 0, 0.1), (0, 0.15, 0.35), (0.85, -0.05, 0.2))):
        p.co = co
        p.handle_left_type = p.handle_right_type = "AUTO"
    curve.materials.append(c.wax((0.92, 0.88, 0.74), "pith", scale=0.05, rough=0.7))
    c.link(bpy.data.objects.new("pith", curve))
    tip = c.plain((0.06, 0.04, 0.03), 0.9, "char")
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.075, location=(0.86, -0.05, 0.2))
    bpy.context.object.data.materials.append(tip)


def icon_candle():
    c.candle(0, 0, 0.45, 1.3, (0.34, 0.18, 0.05), random.Random(4))


def icon_group():
    c.candle(0, 0, 0.45, 1.4, c.ROSE, random.Random(9))


def icon_molten():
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
    c.mesh_object("drop", bm, c.liquid((0.80, 0.46, 0.13), "drop", scale=0.1))
    c.cylinder(0.75, 0.04, (0.1, 0, 0), c.liquid((0.80, 0.46, 0.13), "drop", scale=0.1), segments=64)


ICONS = {
    "wax-o-ozokerite": icon_ozokerite,
    "wax-o-rush": icon_rush,
    "wax-o-rush-wick": icon_rush_wick,
    "wax-o-ozokerite-candle": icon_candle,
    "wax-o-molten-ozokerite": icon_molten,
    "wax-o-melter": lambda: c.melter(0, 0, random.Random(3)),
    "wax-o-pouring-line": lambda: pouring_line(random.Random(5)),
    "wax-o": icon_group,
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
        icon(name, build)
    job_icons2()


def job_icons2():
    """Milestone 2 icons only."""
    for name, build in M2_ICONS.items():
        if NAMES is None or name in NAMES:
            icon(name, build)


def job_tech():
    for name, build in TECH.items():
        icon(name, build, "tech")


# ---------------------------------------------------------------- milestone 2: icons

def heap(make, count, radius, rng, height=0.5):
    """Scatters `count` small things in a rounded heap."""
    for i in range(count):
        a = rng.uniform(0, 2 * math.pi)
        d = radius * math.sqrt(rng.uniform(0, 1))
        z = height * (1 - (d / radius) ** 2) * rng.uniform(0.6, 1.0)
        make(Vector((d * math.cos(a), d * math.sin(a), z)), rng)


def icon_soybean():
    mat = c.plain((0.82, 0.66, 0.40), 0.45, "bean")
    hilum = c.plain((0.35, 0.22, 0.10), 0.6, "hilum")

    def bean(p, rng):
        o = sphere(0.14, p, mat, scale=(1.15, 0.95, 0.85), segments=16, rings=10,
                   rotation=(rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)))
    heap(bean, 26, 0.6, random.Random(1), 0.45)
    sphere(0.14, (0.1, -0.2, 0.55), mat, scale=(1.15, 0.95, 0.85))
    sphere(0.04, (0.1, -0.33, 0.58), hilum, scale=(1.5, 0.5, 0.5))


def icon_rapeseed():
    mat = c.plain((0.10, 0.06, 0.05), 0.35, "rapeseed")
    red = c.plain((0.28, 0.10, 0.06), 0.4, "rapeseed-red")
    heap(lambda p, rng: sphere(0.05, p, rng.choice([mat, mat, red]), segments=12, rings=8), 220, 0.6,
         random.Random(2), 0.4)


def striped(name, dark, light):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 2.5
    wave.inputs["Distortion"].default_value = 1.5
    wave.bands_direction = "Y"
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.6
    ramp.color_ramp.elements[1].color = (*light, 1)
    links.new(coords.outputs["Object"], wave.inputs["Vector"])
    links.new(wave.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.4
    c.MATS[name] = m
    return m


def seed_shape(p, mat, rng, size=0.16):
    o = sphere(size, p, mat, scale=(1.0, 0.45, 0.28), segments=16, rings=10)
    bm_obj = o
    bm_obj.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 3.2))
    return o


def icon_sunflower_seed():
    mat = striped("sunseed", (0.06, 0.05, 0.05), (0.75, 0.74, 0.70))
    heap(lambda p, rng: seed_shape(p, mat, rng), 30, 0.6, random.Random(3), 0.4)


def icon_sunflower_kernel():
    mat = c.plain((0.80, 0.78, 0.70), 0.5, "kernel-grey")
    heap(lambda p, rng: seed_shape(p, mat, rng, 0.13), 30, 0.55, random.Random(4), 0.4)


def icon_dehulled_soybean():
    mat = c.plain((0.96, 0.86, 0.52), 0.45, "split-bean")

    def half(p, rng):
        o = sphere(0.14, p, mat, scale=(1.1, 0.9, 0.45), segments=16, rings=10)
        o.rotation_euler = (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 3))
    heap(half, 28, 0.6, random.Random(5), 0.4)


def icon_straw():
    gold = c.plain((0.92, 0.74, 0.32), 0.6, "straw")
    gold2 = c.plain((0.80, 0.60, 0.22), 0.6, "straw2")
    rng = random.Random(6)
    for _ in range(60):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.22)
        o = c.cylinder(0.022, 1.8, (0, 0, 0), rng.choice([gold, gold2]), segments=8)
        o.location = (r * math.cos(a) - 0.55, r * math.sin(a), 0.3)
        o.rotation_euler = (0, math.radians(62) + rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08))
    torus(0.25, 0.04, (0.0, 0, 0.55), c.plain((0.45, 0.28, 0.12), 0.7, "twine"), rotation=(0, math.radians(62), 0))


def icon_hulls():
    mats = [c.plain((0.48, 0.32, 0.16), 0.8, "hull"), c.plain((0.30, 0.22, 0.14), 0.8, "hull-dark")]

    def shell(p, rng):
        o = sphere(0.14, p, rng.choice(mats), scale=(1.2, 0.8, 0.25), segments=14, rings=8)
        o.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3))
    heap(shell, 40, 0.65, random.Random(7), 0.4)


def icon_oilcake():
    cake = bpy.data.materials.new("cake")
    cake.use_nodes = True
    nodes, links = cake.node_tree.nodes, cake.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.40, 0.25, 0.10, 1)
    b.inputs["Roughness"].default_value = 0.9
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 30
    tex.inputs["Detail"].default_value = 8
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    for i, (x, y) in enumerate(((0, 0.15), (0.0, -0.05))):
        o = c.cylinder(0.65, 0.3, (0, 0, 0), cake, segments=64, bevel=0.06)
        o.location = (x, y, i * 0.31)
    piece = c.cylinder(0.65, 0.3, (0, 0, 0), cake, segments=6, bevel=0.03)
    piece.scale = (0.45, 0.3, 1)
    piece.location = (0.75, -0.5, 0.0)
    piece.rotation_euler = (0.2, 0.1, 0.6)


def icon_bleaching_earth():
    """A mound of pale activated clay powder."""
    clay = bpy.data.materials.new("clay")
    clay.use_nodes = True
    nodes, links = clay.node_tree.nodes, clay.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.86, 0.80, 0.66, 1)
    b.inputs["Roughness"].default_value = 0.95
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 60
    grain.inputs["Detail"].default_value = 8
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=0.85)
    for v in bm.verts:
        v.co.z = max(v.co.z, 0) * 0.75 + 0.04 * noise.noise(v.co * 5)
    c.mesh_object("mound", bm, clay)
    rng = random.Random(8)
    for _ in range(10):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0.85, 1.05)
        sphere(rng.uniform(0.03, 0.06), (r * math.cos(a), r * math.sin(a), 0.02), clay, scale=(1, 1, 0.5))


def icon_copper_catalyst():
    mats = [c.plain((0.25, 0.52, 0.42), 0.6, "verdigris"), c.metal((0.85, 0.48, 0.30), 0.35)]

    def pellet(p, rng):
        o = c.cylinder(0.07, 0.16, (0, 0, 0), rng.choice(mats), segments=16)
        o.location = p
        o.rotation_euler = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3))
    heap(pellet, 45, 0.6, random.Random(9), 0.4)


def pot(dark=False, scale=1.0, lip=False):
    """A thrown stoneware pot; returns the height of its rim."""
    mat = stoneware(dark)
    h = 0.9 * scale
    c.cylinder(0.5 * scale, h, (0, 0, 0), mat, segments=64, r_top=0.46 * scale, bevel=0.05)
    torus(0.46 * scale, 0.04 * scale, (0, 0, h), mat)
    if lip:
        sphere(0.12 * scale, (0, -0.47 * scale, h - 0.02), mat, scale=(0.8, 1.4, 0.35))
    return h


def icon_stoneware_pot():
    h = pot()
    c.cylinder(0.43, 0.01, (0, 0, h - 0.02), c.plain((0.18, 0.14, 0.11), 0.8, "pot-inside"), segments=48)


def jar_candle(dark=False, lip=False, wax_colour=c.IVORY, oily=False):
    rng = random.Random(10)
    h = pot(dark, lip=lip)
    top = h - 0.12
    c.cylinder(0.44, 0.005, (0, 0, top), c.wax(wax_colour, "jar-wax", scale=0.2), segments=48)
    if oily:
        c.cylinder(0.25, 0.006, (0, 0, top + 0.002), c.liquid((0.95, 0.85, 0.55), "massage-oil", scale=0.05),
                   segments=48)
    tip = c.wick((0, 0, top), 0.12, 0.012, 0.1)
    c.flame(tip, 0.3)


def icon_soy_jar_candle():
    jar_candle()


def icon_massage_candle():
    jar_candle(dark=True, lip=True, oily=True)


def icon_rapeseed_pillar_candle():
    c.candle(0, 0, 0.45, 1.3, (0.95, 0.86, 0.50), random.Random(11))


def flakes(colour, name, seed):
    mat = c.wax(colour, name, scale=0.02, rough=0.35)

    def flake(p, rng):
        o = sphere(1.0, p, mat, scale=(rng.uniform(0.08, 0.12), rng.uniform(0.05, 0.08), 0.022), segments=12, rings=6)
        o.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 3))
    heap(flake, 150, 0.6, random.Random(seed), 0.6)


def icon_sunflower_wax():
    mat = c.wax((0.98, 0.98, 0.96), "sun-crystal", scale=0.03, rough=0.2)
    rng = random.Random(12)
    for _ in range(14):
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(0, 0.4)
        length = rng.uniform(0.4, 0.9)
        o = c.cylinder(0.08, length, (0, 0, 0), mat, segments=6, r_top=0.0)
        o.location = (r * math.cos(a), r * math.sin(a), 0)
        o.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0)


def droplet(colour, name, murky=True):
    """A drop of liquid over a small puddle (fluid icons)."""
    mat = oil(colour, name, murky=murky) if murky is not None else colour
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
    c.mesh_object("drop", bm, mat)
    c.cylinder(0.75, 0.04, (0.1, 0, 0), mat, segments=64)


def creamy(colour, name):
    return c.liquid(colour, name, scale=0.1)


def icon_hydrogen():
    rng = random.Random(13)
    mat = tinted_glass((0.75, 0.88, 1.0), "h2")
    glow = bpy.data.materials.new("h2-glow")
    glow.use_nodes = True
    gb = glow.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.70, 0.85, 1.0, 1)
    gb.inputs["Transmission Weight"].default_value = 0.7
    gb.inputs["Roughness"].default_value = 0.05
    gb.inputs["Emission Color"].default_value = (0.6, 0.8, 1.0, 1)
    gb.inputs["Emission Strength"].default_value = 0.4
    for (x, y, z, r) in ((0, 0, 0.45, 0.42), (0.5, -0.1, 0.2, 0.25), (-0.45, 0.1, 0.25, 0.28),
                         (0.25, 0.2, 0.85, 0.2), (-0.2, -0.2, 0.95, 0.15), (0.55, 0.1, 0.6, 0.12)):
        sphere(r, (x, y, z), glow, segments=32, rings=20)


def plant_icon(fn, seed):
    return lambda: fn(seed)


def icon_fields_tech():
    sunflower_plant(41)
    for o in list(bpy.context.scene.objects):
        if o.type in ("MESH", "CURVE"):
            o.location.x += 0.45
    objs = set(bpy.context.scene.objects)
    soy_plant(42)
    for o in set(bpy.context.scene.objects) - objs:
        if o.type in ("MESH", "CURVE"):
            o.location.x -= 0.55
            o.location.y -= 0.3


M2_ICONS = {
    "wax-o-soybean": icon_soybean,
    "wax-o-rapeseed": icon_rapeseed,
    "wax-o-sunflower-seed": icon_sunflower_seed,
    "wax-o-straw": icon_straw,
    "wax-o-hulls": icon_hulls,
    "wax-o-oilcake": icon_oilcake,
    "wax-o-dehulled-soybean": icon_dehulled_soybean,
    "wax-o-sunflower-kernel": icon_sunflower_kernel,
    "wax-o-bleaching-earth": icon_bleaching_earth,
    "wax-o-copper-catalyst": icon_copper_catalyst,
    "wax-o-stoneware-pot": icon_stoneware_pot,
    "wax-o-soy-wax": lambda: flakes((0.90, 0.84, 0.70), "soy-flake", 14),
    "wax-o-rapeseed-wax": lambda: flakes((0.93, 0.70, 0.22), "colza-flake", 15),
    "wax-o-sunflower-wax": icon_sunflower_wax,
    "wax-o-soy-jar-candle": icon_soy_jar_candle,
    "wax-o-rapeseed-pillar-candle": icon_rapeseed_pillar_candle,
    "wax-o-massage-candle": icon_massage_candle,
    "wax-o-crude-soy-oil": lambda: droplet((0.55, 0.30, 0.06), "crude-soy", True),
    "wax-o-crude-rapeseed-oil": lambda: droplet((0.45, 0.42, 0.08), "crude-colza", True),
    "wax-o-crude-sunflower-oil": lambda: droplet((0.70, 0.48, 0.06), "crude-sun", True),
    "wax-o-soy-oil": lambda: droplet((0.95, 0.80, 0.35), "soy-oil", False),
    "wax-o-rapeseed-oil": lambda: droplet((0.92, 0.70, 0.12), "colza-oil", False),
    "wax-o-sunflower-oil": lambda: droplet((1.0, 0.92, 0.45), "sun-oil", False),
    "wax-o-hydrogen": icon_hydrogen,
    "wax-o-molten-soy-wax": lambda: droplet(creamy((0.95, 0.90, 0.78), "molten-soy"), None, None),
    "wax-o-molten-rapeseed-wax": lambda: droplet(creamy((0.96, 0.86, 0.50), "molten-colza"), None, None),
    "wax-o-soy-plant": lambda: soy_plant(21),
    "wax-o-rapeseed-plant": lambda: rapeseed_plant(22),
    "wax-o-sunflower-plant": lambda: sunflower_plant(23),
}
for _name, (_fn, _size) in M2_MACHINES.items():
    M2_ICONS[_name] = (lambda fn: lambda: fn(random.Random(5)))(_fn)

TECH = {
    "wax-o-fields": icon_fields_tech,
    "wax-o-oil-refining": lambda: oil_refinery(random.Random(5)),
    "wax-o-hydrogenation": lambda: hydrogenator(random.Random(5)),
}


# ---------------------------------------------------------------- planet

def planet_material():
    """Wax-O from space: cream wax continents veined with pastels, golden
    sunflower prairies, green plains, turquoise seas, amber wax lakes that
    glow on the night side."""
    m = bpy.data.materials.new("planet")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")

    def tex(scale, detail, distortion=0.0, w=0.0):
        t = nodes.new("ShaderNodeTexNoise")
        t.noise_dimensions = "4D"
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = detail
        t.inputs["Distortion"].default_value = distortion
        t.inputs["W"].default_value = w
        links.new(coords.outputs["Object"], t.inputs["Vector"])
        return t

    def ramp(stops):
        r = nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
        els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
        for pos, col in stops[1:-1]:
            e = els.new(pos)
            e.color = (*col, 1)
        return r

    def mix(fac, a, b_):
        n = nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        links.new(fac, n.inputs["Factor"])
        links.new(a, n.inputs[6])
        links.new(b_, n.inputs[7])
        return n.outputs[2]

    land_mask_noise = tex(1.6, 8, 0.4, 1.0)
    land = ramp([(0.47, (0, 0, 0)), (0.5, (1, 1, 1))])
    links.new(land_mask_noise.outputs["Fac"], land.inputs[0])
    # wax ground
    wax_swirl = tex(2.5, 6, 3.0, 2.0)
    wax_col = ramp([(0.3, (0.86, 0.72, 0.60)), (0.42, (0.90, 0.62, 0.62)), (0.5, (0.92, 0.84, 0.72)),
                    (0.6, (0.72, 0.62, 0.82)), (0.7, (0.90, 0.80, 0.66))])
    links.new(wax_swirl.outputs["Fac"], wax_col.inputs[0])
    # fields: golden sunflowers and green plains
    fields_noise = tex(5.0, 4, 0.0, 3.0)
    fields = ramp([(0.35, (0.30, 0.42, 0.14)), (0.5, (0.78, 0.62, 0.12)), (0.62, (0.95, 0.75, 0.15))])
    links.new(fields_noise.outputs["Fac"], fields.inputs[0])
    fields_where = ramp([(0.5, (0, 0, 0)), (0.58, (1, 1, 1))])
    links.new(tex(1.2, 3, 0.0, 4.0).outputs["Fac"], fields_where.inputs[0])
    land_col = mix(fields_where.outputs[0], wax_col.outputs[0], fields.outputs[0])
    # seas
    sea = ramp([(0.3, (0.05, 0.28, 0.36)), (0.47, (0.18, 0.55, 0.58))])
    links.new(land_mask_noise.outputs["Fac"], sea.inputs[0])
    surface = mix(land.outputs[0], sea.outputs[0], land_col)
    # molten wax lakes, inland
    lakes_noise = tex(7.0, 3, 0.0, 5.0)
    lakes = ramp([(0.66, (0, 0, 0)), (0.68, (1, 1, 1))])
    links.new(lakes_noise.outputs["Fac"], lakes.inputs[0])
    lake_mask = nodes.new("ShaderNodeMath")
    lake_mask.operation = "MULTIPLY"
    links.new(lakes.outputs[0], lake_mask.inputs[0])
    links.new(land.outputs[0], lake_mask.inputs[1])
    amber = nodes.new("ShaderNodeRGB")
    amber.outputs[0].default_value = (0.95, 0.55, 0.12, 1)
    final = mix(lake_mask.outputs[0], surface, amber.outputs[0])
    links.new(final, b.inputs["Base Color"])
    # glossy seas and lakes, satin wax
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value = 0.12
    rough.inputs[4].default_value = 0.55
    links.new(land.outputs[0], rough.inputs[0])
    links.new(rough.outputs[0], b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.3
    b.inputs["Subsurface Scale"].default_value = 0.02
    b.inputs["Emission Color"].default_value = (1.0, 0.45, 0.1, 1)
    glow = nodes.new("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    glow.inputs[1].default_value = 0.8
    links.new(lake_mask.outputs[0], glow.inputs[0])
    links.new(glow.outputs[0], b.inputs["Emission Strength"])
    return m


def clouds_material():
    m = bpy.data.materials.new("clouds")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    coords = nodes.new("ShaderNodeTexCoord")
    t = nodes.new("ShaderNodeTexNoise")
    t.noise_dimensions = "4D"
    t.inputs["Scale"].default_value = 3.0
    t.inputs["Detail"].default_value = 8
    t.inputs["Distortion"].default_value = 1.2
    t.inputs["W"].default_value = 9.0
    links.new(coords.outputs["Object"], t.inputs["Vector"])
    r = nodes.new("ShaderNodeMapRange")
    r.inputs[1].default_value = 0.55
    r.inputs[2].default_value = 0.75
    links.new(t.outputs["Fac"], r.inputs[0])
    white = nodes.new("ShaderNodeBsdfDiffuse")
    white.inputs["Color"].default_value = (1, 0.97, 0.94, 1)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mixer = nodes.new("ShaderNodeMixShader")
    links.new(r.outputs[0], mixer.inputs[0])
    links.new(clear.outputs[0], mixer.inputs[1])
    links.new(white.outputs[0], mixer.inputs[2])
    links.new(mixer.outputs[0], out.inputs["Surface"])
    return m


def atmosphere_material():
    m = bpy.data.materials.new("air")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    weight = nodes.new("ShaderNodeLayerWeight")
    weight.inputs["Blend"].default_value = 0.2
    rim = nodes.new("ShaderNodeMapRange")
    rim.inputs[1].default_value = 0.6
    rim.inputs[2].default_value = 1.0
    links.new(weight.outputs["Facing"], rim.inputs[0])
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (1.0, 0.78, 0.55, 1)
    emit.inputs["Strength"].default_value = 0.5
    clear = nodes.new("ShaderNodeBsdfTransparent")
    add = nodes.new("ShaderNodeMixShader")
    links.new(rim.outputs[0], add.inputs[0])
    links.new(clear.outputs[0], add.inputs[1])
    links.new(emit.outputs[0], add.inputs[2])
    links.new(add.outputs[0], out.inputs["Surface"])
    return m


def job_planet():
    scene = fresh()
    c.world(True)
    c.sun(4.5, (0.85, 0.35, -0.35), (1.0, 0.92, 0.82))
    for radius, mat in ((1.0, planet_material()), (1.012, clouds_material()), (1.035, atmosphere_material())):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=160, ring_count=80)
        ball = bpy.context.object
        ball.data.shade_smooth()
        ball.data.materials.append(mat)
        ball.rotation_euler = (math.radians(20), 0, math.radians(30))
        if mat.name == "air":
            ball.visible_shadow = False
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.12
    obj = c.link(bpy.data.objects.new("camera", cam))
    obj.location = (0, -10, 0)
    obj.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 1024
    render(os.path.join(RAW, "planet.png"), 128)


def main():
    jobs = {"buildings": job_buildings, "rushes": job_rushes, "icons": job_icons, "planet": job_planet,
            "machines": job_machines, "plants": job_plants, "icons2": job_icons2, "tech": job_tech}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
