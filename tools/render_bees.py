"""Renders the "bees" module's graphics with Blender 5.2 (run through tools/make_bees.py).

Usage:
  blender --background --factory-startup --python tools/render_bees.py -- [job ...]

Jobs: machines, skeps, icons, tech (default: all). Raw renders go to
tools/build/raw/ (see render.py for the projection and the three passes).
Helpers are copied from render.py, which runs its own jobs when imported.
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw")
PX_PER_TILE = 64
GLOW_MATERIALS = ("flame", "burner")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
# --names a,b,c: only these machines
NAMES = ARGS[ARGS.index("--names") + 1].split(",") if "--names" in ARGS else None
if NAMES:
    ARGS = [a for a in ARGS if a != "--names" and a != ",".join(NAMES)]
JOBS = [a for a in ARGS if not a.startswith("--")] or ["machines", "skeps", "icons", "tech"]


# ---------------------------------------------------------------- helpers (from render.py)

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
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=d.length, location=(a + b) / 2, vertices=segments)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    return obj_mat(o, mat)


def pipe_stub(fx, fy, direction, z=0.35):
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
    side = size - 0.3
    c.box((side, side, height), (0, 0, 0), mat, bevel=0.12)
    if runs:
        starts = [(rng.uniform(-side / 2 + 0.2, side / 2 - 0.2), -side / 2 + 0.02, height - 0.02, (0, -1))
                  for _ in range(int(size * 2.5))]
        c.runs(f"runs-{mat.name}", c.wax(mat_colour(mat), "drips-" + mat.name, scale=0.04),
               starts, rng, width=(0.04, 0.07), length=(0.06, 0.2))
    return height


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


def heap(make, count, radius, rng, height=0.5):
    for _ in range(count):
        a = rng.uniform(0, 2 * math.pi)
        d = radius * math.sqrt(rng.uniform(0, 1))
        z = height * (1 - (d / radius) ** 2) * rng.uniform(0.6, 1.0)
        make(Vector((d * math.cos(a), d * math.sin(a), z)), rng)


# ---------------------------------------------------------------- bee materials

def wood(shade=1.0, name="hive-wood"):
    """Pale painted-pine wood with a light grain."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    grain = nodes.new("ShaderNodeTexWave")
    grain.inputs["Scale"].default_value = 6
    grain.inputs["Distortion"].default_value = 4
    grain.inputs["Detail"].default_value = 3
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.62 * shade, 0.40 * shade, 0.18 * shade, 1)
    ramp.color_ramp.elements[1].color = (0.80 * shade, 0.58 * shade, 0.30 * shade, 1)
    links.new(grain.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    c.MATS[name] = m
    return m


def comb(capped=True, name=None):
    """Honeycomb: hexagonal-looking cells (Voronoi edges) of golden honey
    under pale wax walls; capped comb is matte and paler."""
    name = name or ("comb-capped" if capped else "comb-open")
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    cells = nodes.new("ShaderNodeTexVoronoi")
    cells.feature = "DISTANCE_TO_EDGE"
    cells.inputs["Scale"].default_value = 28
    cells.inputs["Randomness"].default_value = 0.15
    links.new(coords.outputs["Object"], cells.inputs["Vector"])
    walls = nodes.new("ShaderNodeValToRGB")
    walls.color_ramp.elements[0].position = 0.0
    walls.color_ramp.elements[0].color = (0.95, 0.80, 0.45, 1)
    walls.color_ramp.elements[1].position = 0.08
    inside = (0.90, 0.72, 0.38) if capped else (0.85, 0.45, 0.04)
    walls.color_ramp.elements[1].color = (*inside, 1)
    links.new(cells.outputs["Distance"], walls.inputs[0])
    links.new(walls.outputs[0], b.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.invert = True
    links.new(cells.outputs["Distance"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.55 if capped else 0.12
    b.inputs["Subsurface Weight"].default_value = 0.6
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.3)
    b.inputs["Subsurface Scale"].default_value = 0.05
    c.MATS[name] = m
    return m


def honey_mat():
    if "honey" in c.MATS:
        return c.MATS["honey"]
    m = bpy.data.materials.new("honey")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.85, 0.42, 0.03, 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.6
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.15)
    b.inputs["Subsurface Scale"].default_value = 0.1
    b.inputs["IOR"].default_value = 1.49
    c.MATS["honey"] = m
    return m


def straw_mat():
    """Coiled straw of a skep: bands around the dome."""
    if "straw" in c.MATS:
        return c.MATS["straw"]
    m = bpy.data.materials.new("straw")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    bands = nodes.new("ShaderNodeTexWave")
    bands.wave_type = "BANDS"
    bands.bands_direction = "Z"
    bands.inputs["Scale"].default_value = 7
    bands.inputs["Distortion"].default_value = 1.5
    bands.inputs["Detail"].default_value = 4
    links.new(coords.outputs["Object"], bands.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.45, 0.32, 0.12, 1)
    ramp.color_ramp.elements[1].color = (0.86, 0.70, 0.36, 1)
    links.new(bands.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    links.new(bands.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.8
    c.MATS["straw"] = m
    return m


def bees(centre, count, spread, rng, height=(0.1, 0.9), scale=1.0):
    """A little cloud of bees: amber bodies, dark bands, pale wings."""
    body = c.plain((0.55, 0.32, 0.04), 0.5, "bee-body")
    dark = c.plain((0.06, 0.04, 0.02), 0.5, "bee-dark")
    wing = c.plain((0.92, 0.95, 1.0), 0.2, "bee-wing")
    for _ in range(count):
        p = Vector((centre[0] + rng.gauss(0, spread), centre[1] + rng.gauss(0, spread),
                    rng.uniform(*height)))
        yaw = rng.uniform(0, 2 * math.pi)
        s = 0.028 * scale
        sphere(s, p, body, scale=(1.6, 1.0, 1.0), segments=8, rings=6, rotation=(0, 0, yaw))
        sphere(s * 0.75, p + Vector((math.cos(yaw), math.sin(yaw), 0)) * s * 1.3, dark, segments=8, rings=6)
        for side in (-1, 1):
            w = sphere(s * 0.9, p + Vector((-math.sin(yaw) * side, math.cos(yaw) * side, 0.6)) * s * 1.1, wing,
                       scale=(1.2, 0.5, 0.15), segments=8, rings=6, rotation=(0, 0, yaw))
            w.visible_shadow = False


def lantern(x, y, z, rng, height=0.32):
    """A small glass lantern with a lit candle: the 'working' light."""
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    c.cylinder(0.09, 0.03, (x, y, z), brass, segments=24)
    c.cylinder(0.08, height, (x, y, z + 0.03), c.glass(), segments=24)
    c.cylinder(0.1, 0.03, (x, y, z + 0.03 + height), brass, segments=24, r_top=0.05)
    torus(0.05, 0.01, (x, y, z + height + 0.1), brass, rotation=(math.pi / 2, 0, 0), segments=24)
    c.cylinder(0.035, height * 0.45, (x, y, z + 0.03), c.wax(c.IVORY), segments=16)
    c.flame((x, y, z + 0.03 + height * 0.45 + 0.01), 0.14)


def hive_body(x, y, rng, supers=2):
    """A Langstroth hive: wide brood box, honey supers, telescoping roof,
    landing board facing south. Returns the height of the roof top."""
    w, d = 0.95, 0.78
    z = 0.12
    c.box((w + 0.1, d + 0.12, z), (x, y, 0), wood(0.6, "stand-wood"), bevel=0.02)
    board = c.box((w * 0.8, 0.22, 0.04), (x, y - d / 2 - 0.08, z - 0.01), wood(0.9), bevel=0.01)
    heights = [0.40] + [0.24] * supers
    shades = [1.0, 0.92, 1.05, 0.96]
    for i, h in enumerate(heights):
        c.box((w, d, h - 0.012), (x, y, z), wood(shades[i % 4], f"hive-wood-{i}"), bevel=0.015)
        # hand holds on the sides
        for side in (-1, 1):
            c.box((0.02, 0.22, 0.05), (x + side * (w / 2 + 0.002), y, z + h * 0.6), wood(0.45, "hold"), bevel=0.005)
        z += h
    # entrance: a dark slot at the bottom of the brood box
    c.box((w * 0.55, 0.02, 0.035), (x, y - d / 2 - 0.004, 0.125), c.plain((0.03, 0.02, 0.01), 0.9, "slot"), bevel=0)
    # roof: copper sheet over a wooden lid
    c.box((w + 0.1, d + 0.1, 0.06), (x, y, z), wood(0.7, "lid"), bevel=0.01)
    c.box((w + 0.14, d + 0.14, 0.05), (x, y, z + 0.06), c.metal((0.85, 0.50, 0.30), 0.35), bevel=0.02)
    return z + 0.11


# ---------------------------------------------------------------- machines

def beehive(rng):
    """Ruche (2x2): a hive on a honey-wax stand among a few flowers, bees at
    the entrance, a lantern on the corner."""
    plinth(2, c.wax((0.88, 0.70, 0.36), "hive-plinth", scale=0.3), rng, height=0.1, runs=False)
    top = hive_body(-0.05, 0.05, rng, supers=2)
    bees((-0.05, -0.55), 26, 0.22, rng, height=(0.12, 0.5))
    bees((0.1, 0.05), 10, 0.45, rng, height=(top - 0.1, top + 0.35))
    # rapeseed sprigs and a comb frame leaning on the hive
    for px in (-0.72, 0.68):
        for k in range(4):
            stem = rod((px + rng.uniform(-0.06, 0.06), -0.6, 0.1), (px + rng.uniform(-0.12, 0.12), -0.6, 0.4 + k * 0.05),
                       0.012, c.plain((0.30, 0.45, 0.12), 0.6, "stem"), segments=6)
            sphere(0.05, (stem.location.x * 2 - px, -0.6, 0.42 + k * 0.05), c.plain((0.98, 0.82, 0.10), 0.5, "petal"),
                   segments=10, rings=6)
    lantern(0.62, 0.55, 0.1, rng)


def honey_house(rng):
    """Miellerie (3x3): uncapping tray with frames, a tin centrifugal
    extractor with its crank, a honey gate pouring into a bucket, jars."""
    body = c.wax((0.94, 0.80, 0.52), "honeyhouse-body", scale=0.35)
    tin = c.metal((0.80, 0.80, 0.82), 0.25)
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    h = plinth(3, body, rng)
    # extractor
    ex, ey = 0.5, 0.35
    c.cylinder(0.55, 0.85, (ex, ey, h), tin, segments=64)
    torus(0.55, 0.03, (ex, ey, h + 0.85), brass)
    for k in (0.25, 0.6):
        torus(0.555, 0.015, (ex, ey, h + k), tin)
    rod((ex - 0.55, ey, h + 0.86), (ex + 0.55, ey, h + 0.86), 0.035, brass)   # lid bar
    rod((ex, ey, h + 0.86), (ex, ey, h + 1.05), 0.03, brass)                    # spindle
    rod((ex, ey, h + 1.05), (ex + 0.3, ey, h + 1.05), 0.025, brass)            # crank
    rod((ex + 0.3, ey, h + 1.05), (ex + 0.3, ey, h + 1.2), 0.035, wood(0.5, "handle"))
    for leg in range(3):
        a = leg * 2 * math.pi / 3 + 0.3
        rod((ex + 0.5 * math.cos(a), ey + 0.5 * math.sin(a), h), (ex + 0.5 * math.cos(a), ey + 0.5 * math.sin(a), h + 0.1),
            0.03, tin)
    # honey gate, stream and bucket
    gate = Vector((ex, ey - 0.56, h + 0.18))
    rod(gate, gate + Vector((0, -0.12, 0)), 0.04, brass)
    bx, by = ex, ey - 0.95
    c.cylinder(0.2, 0.28, (bx, by, h), tin, segments=48, r_top=0.23)
    c.cylinder(0.215, 0.002, (bx, by, h + 0.24), honey_mat(), segments=48)
    c.cylinder(0.016, gate.z - (h + 0.24), (bx, by + 0.2, h + 0.24), honey_mat(), segments=12, r_top=0.022)
    # uncapping tray with standing frames
    tx, ty = -0.65, 0.45
    c.box((0.9, 0.55, 0.28), (tx, ty, h), tin, bevel=0.03)
    for k in range(4):
        fx = tx - 0.3 + k * 0.18
        c.box((0.03, 0.48, 0.42), (fx, ty, h + 0.28), comb(k % 2 == 0), bevel=0.005)
        c.box((0.04, 0.52, 0.03), (fx, ty, h + 0.7), wood(), bevel=0.005)
    # a stack of full frames and a row of jars
    for k in range(4):
        c.box((0.5, 0.36, 0.05), (-0.75, -0.5, h + k * 0.055), comb(True, "comb-stack"), bevel=0.01)
    for k in range(3):
        jx = -0.25 + k * 0.22
        c.cylinder(0.08, 0.17, (jx, -0.95, h), c.glass(), segments=24)
        c.cylinder(0.075, 0.13, (jx, -0.95, h + 0.005), honey_mat(), segments=24)
        c.cylinder(0.085, 0.03, (jx, -0.95, h + 0.17), c.metal((0.85, 0.65, 0.3), 0.3), segments=24)
    pipe_stub(-1, 0, "W", z=h + 0.2)
    pipe_stub(1, 0, "E", z=h + 0.2)
    c.candle(-1.05, 1.05, 0.11, 0.75, c.IVORY, rng)


def solar_wax_melter(rng):
    """Cérificateur solaire (2x2): a wooden box with a sloped glass lid
    facing the sun; inside, a tin pan of comb melting into a golden tray."""
    tin = c.metal((0.80, 0.80, 0.82), 0.25)
    frame = wood(0.85, "melter-wood")
    w, d = 1.5, 1.2
    c.box((w + 0.1, d + 0.1, 0.08), (0, 0, 0), wood(0.55, "melter-base"), bevel=0.02)
    # walls: low at the front (south), high at the back
    front, back = 0.32, 0.72
    bm = bmesh.new()
    verts = [bm.verts.new(v) for v in (
        (-w / 2, -d / 2, 0.08), (w / 2, -d / 2, 0.08), (w / 2, d / 2, 0.08), (-w / 2, d / 2, 0.08),
        (-w / 2, -d / 2, front), (w / 2, -d / 2, front), (w / 2, d / 2, back), (-w / 2, d / 2, back))]
    # open top: the slanted glass pane closes the box
    for face in ((0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        bm.faces.new([verts[i] for i in face])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    c.mesh_object("melter-box", bm, frame, smooth=False)
    # the glass over a dark interior: a slanted pane
    slope = math.atan2(back - front, d)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, (front + back) / 2 + 0.03))
    pane = bpy.context.object
    pane.scale = (w * 0.94, d / math.cos(slope) * 0.94, 1)
    pane.rotation_euler = (slope, 0, 0)
    obj_mat(pane, c.glass())
    # inside: a pan of comb and the warm melting wax (glows)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, (front + back) / 2 - 0.05))
    pan = bpy.context.object
    pan.scale = (w * 0.8, d / math.cos(slope) * 0.75, 1)
    pan.rotation_euler = (slope, 0, 0)
    # real solar wax melters are painted black inside to catch the heat
    obj_mat(pan, c.metal((0.05, 0.05, 0.05), 0.5, "black-pan"))
    for k in range(9):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(rng.uniform(-0.5, 0.5), rng.uniform(-0.25, 0.35),
                                                           (front + back) / 2 - 0.02))
        lump = bpy.context.object
        lump.scale = (0.22, 0.16, 0.04)
        lump.rotation_euler = (slope, 0, rng.uniform(-0.4, 0.4))
        obj_mat(lump, comb(True, "comb-old"))
    # melted wax gathering at the low end, warm and glowing in the sun
    melt = burner_mat(1.6)
    melt.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.62, 0.12, 1)
    melt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.6, 0.1, 1)
    c.box((w * 0.75, 0.16, 0.02), (0, -d / 2 + 0.2, front - 0.06), melt, bevel=0.005)
    # a cake of yellow wax cooling in a tray in front
    c.box((0.42, 0.22, 0.05), (0.42, -d / 2 - 0.05, 0.08), tin, bevel=0.01)
    c.box((0.36, 0.17, 0.05), (0.42, -d / 2 - 0.05, 0.1), c.wax((0.92, 0.70, 0.18), "beeswax-cake", scale=0.05), bevel=0.02)
    for leg in ((-0.7, -0.55), (0.7, -0.55), (-0.7, 0.55), (0.7, 0.55)):
        c.cylinder(0.04, 0.08, (leg[0], leg[1], 0), frame, segments=8)


def barrel(x, y, z, length, radius, rotation_z, rng):
    """An oak barrel lying on its side, with iron hoops."""
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, vertices=48, location=(x, y, z + radius),
                                        rotation=(0, math.pi / 2, rotation_z))
    o = bpy.context.object
    for v in o.data.vertices:
        t = v.co.z / (length / 2)  # -1..1 along the axis (local z)
        bulge = 1 + 0.12 * (1 - t * t)
        v.co.x *= bulge
        v.co.y *= bulge
    o.data.shade_smooth()
    obj_mat(o, wood(0.7, "oak"))
    iron = c.metal((0.25, 0.25, 0.27), 0.45)
    for t in (-0.38, -0.15, 0.15, 0.38):
        r = radius * (1 + 0.12 * (1 - (2 * t) ** 2)) + 0.008
        torus(r, 0.012, (x + t * length * math.cos(rotation_z), y + t * length * math.sin(rotation_z), z + radius), iron,
              rotation=(0, math.pi / 2, rotation_z))


def fermenter(rng):
    """Fermenteur (3x3): two oak barrels on wax cradles with a glass airlock,
    a copper pot still with its swan neck over a small fire."""
    body = c.wax((0.80, 0.62, 0.40), "fermenter-body", scale=0.35)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    h = plinth(3, body, rng)
    # two barrels lying front to back: their round heads face the viewer
    for bx in (-0.88, -0.2):
        for cy in (0.55, -0.15):
            c.box((0.6, 0.12, 0.2), (bx, cy, h), c.wax((0.88, 0.72, 0.48), "cradle", scale=0.2), bevel=0.04)
        barrel(bx, 0.2, h + 0.05, 1.05, 0.3, math.pi / 2, rng)
        # the barrel head: darker end grain with a bung
        for end in (-1, 1):
            o = c.cylinder(0.285, 0.01, (0, 0, 0), wood(0.45, "barrel-head"), segments=48)
            o.rotation_euler = (math.pi / 2, 0, 0)
            o.location = (bx, 0.2 + end * 0.53, h + 0.35)
        # airlock: a small glass bubbler on top
        ax, az = bx, h + 0.05 + 0.66
        c.cylinder(0.035, 0.05, (ax, 0.2, az - 0.02), wood(0.4, "bung"), segments=12)
        c.cylinder(0.03, 0.12, (ax, 0.2, az + 0.03), c.glass(), segments=16)
        sphere(0.045, (ax, 0.2, az + 0.17), c.glass(), segments=12, rings=8)
    # pot still: copper pot, helmet, swan neck to a condenser coil
    sx, sy = 0.65, 0.45
    c.cylinder(0.3, 0.12, (sx, sy, h), c.metal((0.2, 0.2, 0.2), 0.6), segments=32)  # firebox
    c.box((0.25, 0.02, 0.08), (sx, sy - 0.3, h + 0.02), burner_mat(), bevel=0.01)
    c.cylinder(0.32, 0.4, (sx, sy, h + 0.12), copper, segments=48)
    sphere(0.32, (sx, sy, h + 0.52), copper, scale=(1, 1, 0.55), segments=48, rings=24)
    sphere(0.12, (sx, sy, h + 0.75), copper, segments=24, rings=12)
    neck_a = Vector((sx, sy, h + 0.85))
    rod(neck_a, Vector((sx + 0.2, sy - 0.35, h + 0.9)), 0.035, copper)
    rod(Vector((sx + 0.2, sy - 0.35, h + 0.9)), Vector((sx + 0.35, sy - 0.75, h + 0.45)), 0.03, copper)
    c.cylinder(0.16, 0.45, (sx + 0.35, sy - 0.85, h), c.metal((0.75, 0.75, 0.78), 0.3), segments=32)
    torus(0.16, 0.015, (sx + 0.35, sy - 0.85, h + 0.45), brass)
    # a jug catching the spirit
    c.cylinder(0.1, 0.2, (sx - 0.05, sy - 1.15, h), stoneware(True), segments=24, r_top=0.06)
    pipe_stub(-1, -1, "W", z=h + 0.2)
    rod((-0.9, 1.0, h + 0.2), (-0.88, 0.7, h + 0.35), 0.07, copper)
    pipe_stub(-1, 1, "W", z=h + 0.2)
    rod((-0.9, -1.0, h + 0.2), (-0.88, -0.33, h + 0.3), 0.07, copper)
    pipe_stub(1, 0, "E", z=h + 0.2)


def skep(seed):
    """A traditional straw skep on a flat stone, bees around its entrance."""
    rng = random.Random(seed)
    c.cylinder(0.42, 0.06, (0, 0, 0), c.plain((0.45, 0.42, 0.38), 0.8, "stone"), segments=12)
    r = rng.uniform(0.32, 0.38)
    hgt = rng.uniform(0.5, 0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(0, 0, 0.06), segments=48, ring_count=24)
    dome = bpy.context.object
    dome.scale = (r, r, hgt)
    me = dome.data
    for v in me.vertices:
        if v.co.z < 0:
            v.co.z = 0
    me.shade_smooth()
    obj_mat(dome, straw_mat())
    # entrance hole
    sphere(0.06, (0, -r + 0.01, 0.1), c.plain((0.03, 0.02, 0.01), 0.9, "hole"), scale=(1.4, 0.4, 0.8))
    bees((0, -r - 0.1), 12, 0.15, rng, height=(0.08, 0.45))


# ---------------------------------------------------------------- projection passes (from render.py)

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


MACHINES = {
    "wax-o-beehive": (beehive, 2),
    "wax-o-honey-house": (honey_house, 3),
    "wax-o-solar-wax-melter": (solar_wax_melter, 2),
    "wax-o-fermenter": (fermenter, 3),
}


def job_machines():
    for name, (fn, size) in MACHINES.items():
        if NAMES and name not in NAMES:
            continue
        projection_passes(name, lambda fn=fn: fn(random.Random(7)), 8)


def job_skeps():
    for i in (1, 2):
        projection_passes(f"wax-o-wild-hive-{i}", lambda i=i: skep(i * 13), 3)


# ---------------------------------------------------------------- icons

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


def frame_model(full=True, x=0.0):
    """A hive frame: wooden top bar with lugs, sides and bottom bar, filled with comb."""
    w, h, t = 1.2, 0.75, 0.06
    c.box((w + 0.3, t + 0.04, 0.06), (x, 0, h), wood(), bevel=0.01)          # top bar with lugs
    c.box((0.05, t, h), (x - w / 2, 0, 0), wood(), bevel=0.005)
    c.box((0.05, t, h), (x + w / 2, 0, 0), wood(), bevel=0.005)
    c.box((w, t, 0.04), (x, 0, 0), wood(), bevel=0.005)
    if full:
        # golden comb full of honey, capped white along the top
        c.box((w - 0.05, t + 0.03, h - 0.05), (x, 0, 0.04), comb(False, "comb-honey"), bevel=0.02)
        c.box((w - 0.05, t + 0.035, (h - 0.05) * 0.35), (x, 0, 0.04 + (h - 0.05) * 0.65), comb(True), bevel=0.02)
    else:
        sheet = c.wax((0.93, 0.80, 0.50), "foundation", scale=0.03)
        c.box((w - 0.05, 0.008, h - 0.05), (x, 0, 0.04), comb(False, "foundation-comb"), bevel=0.0)
        c.box((w - 0.05, 0.004, h - 0.05), (x, 0.004, 0.04), sheet, bevel=0.0)


def flat_frame(full):
    def build():
        frame_model(full)
        for o in bpy.context.scene.objects:
            if o.type == "MESH":
                o.rotation_euler = (0, 0, 0)
    return build


def icon_colony():
    """A small swarm clustered on a twig."""
    rng = random.Random(3)
    rod((-0.7, 0, 0.8), (0.7, 0, 0.9), 0.04, wood(0.45, "twig"))
    for k in range(140):
        a, b = rng.uniform(0, 2 * math.pi), rng.uniform(0, math.pi)
        r = 0.35 * rng.uniform(0.7, 1.0)
        bees((r * math.cos(a) * math.sin(b), r * math.sin(a) * math.sin(b) * 0.8), 1, 0.0, rng,
             height=(0.55 - r * math.cos(b) * 1.2, 0.55 - r * math.cos(b) * 1.2), scale=2.2)


def lumps(mat_name, colour, count=7, seed=1, scale=0.12, flat=False, marble=None):
    def build():
        rng = random.Random(seed)
        mat = c.wax(colour, mat_name, scale=0.04, rough=0.45, marble=marble)
        def make(p, rng):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=scale * rng.uniform(0.7, 1.3), location=p)
            o = bpy.context.object
            o.scale = (1.2, 1.0, 0.35 if flat else 0.8)
            o.rotation_euler = (rng.uniform(0, 0.5), rng.uniform(0, 0.5), rng.uniform(0, 3))
            o.data.shade_smooth()
            obj_mat(o, mat)
        heap(make, count, 0.45, rng, 0.35)
    return build


def wax_block(colour, name, round_cake=False):
    def build():
        mat = c.wax(colour, name, scale=0.1, rough=0.7)
        if round_cake:
            c.cylinder(0.6, 0.35, (0, 0, 0), mat, segments=64, r_top=0.55, bevel=0.05)
        else:
            c.box((1.0, 0.6, 0.35), (0, 0, 0), mat, bevel=0.06)
    return build


def icon_cappings():
    rng = random.Random(5)
    mat = comb(True, "cappings")
    def make(p, rng):
        bpy.ops.mesh.primitive_cube_add(size=1, location=p)
        o = bpy.context.object
        o.scale = (rng.uniform(0.15, 0.3), rng.uniform(0.1, 0.2), 0.025)
        o.rotation_euler = (rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 3))
        obj_mat(o, mat)
    heap(make, 22, 0.55, rng, 0.35)


def icon_pollen():
    rng = random.Random(8)
    cols = [(0.95, 0.62, 0.08), (0.98, 0.78, 0.15), (0.85, 0.45, 0.06), (0.92, 0.70, 0.30)]
    def make(p, rng):
        sphere(0.07, p, c.plain(rng.choice(cols), 0.8, "pollen-%d" % rng.randint(0, 3)), segments=10, rings=8)
    heap(make, 70, 0.5, rng, 0.4)


def icon_propolis():
    lumps("propolis", (0.28, 0.10, 0.03), 6, 4, 0.16, marble=(0.55, 0.25, 0.06))()


def icon_foundation():
    for k in range(3):
        o = c.box((1.1, 0.7, 0.03), (k * 0.08, k * 0.06, k * 0.035), comb(False, "foundation-comb"), bevel=0.005)
        o.rotation_euler = (0, 0, 0.1 * k)


def droplet(colour, name, mat_fn=None):
    def build():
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
        mat = mat_fn() if mat_fn else c.liquid(colour, name, scale=0.1)
        c.mesh_object("drop", bm, mat)
        c.cylinder(0.75, 0.04, (0.1, 0, 0), mat, segments=64)
    return build


def clear_liquid(colour, name):
    def fn():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*colour, 1)
        b.inputs["Transmission Weight"].default_value = 0.95
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["IOR"].default_value = 1.36
        return m
    return fn


def icon_honey_pot():
    c.cylinder(0.45, 0.75, (0, 0, 0), stoneware(), segments=64, r_top=0.4)
    torus(0.41, 0.04, (0, 0, 0.75), stoneware())
    c.cylinder(0.39, 0.01, (0, 0, 0.7), honey_mat(), segments=64)
    rod((0.0, 0.1, 0.55), (0.45, 0.35, 1.2), 0.035, wood(0.6, "dipper"))
    for k in range(4):
        torus(0.06 - k * 0.008, 0.02, (0.0, 0.1, 0.58 + k * 0.035), wood(0.6, "dipper"))
    # a honey drip over the rim
    c.cylinder(0.05, 0.25, (0.38, -0.2, 0.52), honey_mat(), segments=16, r_top=0.06)


def icon_tincture():
    dark = tinted_glass((0.25, 0.12, 0.04), "amber-glass")
    c.cylinder(0.3, 0.7, (0, 0, 0), dark, segments=48)
    sphere(0.3, (0, 0, 0.7), dark, scale=(1, 1, 0.5), segments=48, rings=16)
    c.cylinder(0.1, 0.25, (0, 0, 0.8), dark, segments=24)
    c.cylinder(0.12, 0.08, (0, 0, 1.03), c.plain((0.1, 0.1, 0.1), 0.6, "cap"), segments=24)
    sphere(0.12, (0, 0, 1.15), c.plain((0.1, 0.1, 0.1), 0.6, "cap"), scale=(1, 1, 0.6))
    c.box((0.5, 0.01, 0.35), (0, -0.3, 0.15), c.plain((0.92, 0.88, 0.76), 0.8, "label"), bevel=0.0)


def tinted_glass(colour, name):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.05
    c.MATS[name] = m
    return m


def icon_taper():
    rng = random.Random(2)
    mat = c.wax((0.92, 0.66, 0.16), "beeswax-taper", scale=0.08)
    c.cylinder(0.12, 1.8, (0, 0, 0), mat, segments=48, r_top=0.09)
    c.wick((0, 0, 1.8), 0.12, 0.015, 0.1)
    c.flame((0.01, 0, 1.87), 0.3)
    # a stand of brass
    c.cylinder(0.35, 0.06, (0, 0, -0.06), c.metal((0.95, 0.75, 0.40), 0.3), segments=48)
    c.cylinder(0.16, 0.15, (0, 0, -0.02), c.metal((0.95, 0.75, 0.40), 0.3), segments=48)


def icon_pillar():
    c.candle(0, 0, 0.45, 1.3, (0.92, 0.66, 0.16), random.Random(6))


def icon_rolled():
    """A rolled candle: a foundation sheet spiral around a wick."""
    mat = comb(False, "rolled-comb")
    mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.4
    c.cylinder(0.4, 1.2, (0, 0, 0), mat, segments=64)
    # the outer edge of the sheet, a little proud of the roll
    c.box((0.03, 0.2, 1.2), (0.4, -0.06, 0), mat, bevel=0.0)
    c.wick((0, 0, 1.2), 0.15, 0.02, 0.1)
    c.flame((0.01, 0, 1.28), 0.35)


def icon_hive():
    beehive(random.Random(7))


ICONS = {
    "wax-o-beehive": icon_hive,
    "wax-o-honey-house": lambda: honey_house(random.Random(7)),
    "wax-o-solar-wax-melter": lambda: solar_wax_melter(random.Random(7)),
    "wax-o-fermenter": lambda: fermenter(random.Random(7)),
    "wax-o-wild-hive": lambda: skep(13),
    "wax-o-bee-colony": icon_colony,
    "wax-o-empty-frame": flat_frame(False),
    "wax-o-honeycomb-frame": flat_frame(True),
    "wax-o-foundation-sheet": icon_foundation,
    "wax-o-cappings": icon_cappings,
    "wax-o-raw-beeswax": lumps("raw-beeswax", (0.45, 0.28, 0.07), 6, 2, 0.17, marble=(0.25, 0.14, 0.04)),
    "wax-o-beeswax": wax_block((0.92, 0.64, 0.12), "yellow-beeswax", round_cake=True),
    "wax-o-white-beeswax": wax_block((0.98, 0.96, 0.90), "white-beeswax", round_cake=True),
    "wax-o-propolis": icon_propolis,
    "wax-o-pollen": icon_pollen,
    "wax-o-beeswax-taper": icon_taper,
    "wax-o-beeswax-pillar-candle": icon_pillar,
    "wax-o-rolled-beeswax-candle": icon_rolled,
    "wax-o-honey-pot": icon_honey_pot,
    "wax-o-propolis-tincture": icon_tincture,
    "wax-o-honey": droplet(None, "honey-drop", honey_mat),
    "wax-o-mead": droplet(None, "mead", clear_liquid((0.85, 0.58, 0.20), "mead")),
    "wax-o-ethanol": droplet(None, "ethanol", clear_liquid((0.92, 0.96, 1.0), "ethanol")),
    "wax-o-molten-beeswax": droplet((0.92, 0.66, 0.16), "molten-beeswax"),
}

TECH = {
    "wax-o-beekeeping": icon_hive,
    "wax-o-fermentation": lambda: fermenter(random.Random(7)),
}


def job_icons():
    only = [a for a in ARGS if a.startswith("--icon=")]
    names = [a.split("=", 1)[1] for a in only]
    for name, build in ICONS.items():
        if not names or name in names:
            icon(name, build)


def job_tech():
    for name, build in TECH.items():
        icon(name, build, "tech-bees")


def main():
    jobs = {"machines": job_machines, "skeps": job_skeps, "icons": job_icons, "tech": job_tech}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
