"""Renders Magneta's basic logistics with Blender 5.2 (run through tools/make_magneta_logistics.py).

Usage:
  blender --background --factory-startup --python tools/render_magneta_logistics.py -- [job ...] [--fast]

Jobs: poles, lamp, crates, inserter, icons. Raw renders go to
tools/build/raw/magneta_logistics/; make_magneta_logistics.py crops them into
graphics/entity/magneta-logistics/ and writes prototypes/sprites_magneta_logistics.lua.

Materials follow tools/render_magneta_buildings.py (copied, since render
scripts render when imported): dark cast iron, polished copper windings,
black glass insulators, mu-metal (satin nickel-iron), violet and green
aurora light.

Poles: four variants each (yaw 0, 45, 90, 135 degrees, as Factorio picks
them from the wire directions). The wire points are measured on the model
and written next to the renders (poles/<name>.json), in screen tiles from
the entity centre: a point (x, y, z) is drawn at (x, -(y + z)) and its
shadow at (x + 1.414 z, -(y - 0.357 z)) for the sun used here.
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "magneta_logistics")
PX = 64
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAST = "--fast" in ARGS
JOBS = [a for a in ARGS if not a.startswith("--")]

SUN_DIR = (0.7, -0.25, -0.7)
VIOLET = (0.62, 0.22, 1.0)
GREEN = (0.22, 1.0, 0.55)
COPPER = (0.97, 0.56, 0.36)
EMISSIVE = []  # (socket, full strength)

YAWS = (0, math.pi / 4, math.pi / 2, 3 * math.pi / 4)


def samples(n):
    return max(8, n // 4) if FAST else n


# ---------------------------------------------------------------- scene

def fresh():
    c.reset()
    c.MATS.clear()
    EMISSIVE.clear()
    scene = bpy.context.scene
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    c.SCALE = 1.0
    return scene


def render(path, n):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples(n)
    scene.cycles.seed = 7
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def set_glow(level):
    for socket, full in EMISSIVE:
        socket.default_value = full * level


def projected(canvas_tiles, sun=3.2):
    """Shadow catcher, lights and Factorio camera for the current models."""
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(sun, SUN_DIR, (1.0, 0.92, 0.82))
    c.stretch_all()
    c.factorio_camera(canvas_tiles, (int(canvas_tiles * PX),) * 2, centre=(0, 0))
    return ground


def pass_colour(scene, ground, path, n=128, glow=0.5):
    ground.hide_render = True
    set_glow(glow)
    render(path, n)
    ground.hide_render = False


def pass_shadow(scene, ground, path):
    ground.hide_render = False
    for o in scene.objects:
        if o.type in ("MESH", "CURVE", "META") and o is not ground:
            o.visible_camera = False
    render(path, 48)
    for o in scene.objects:
        o.visible_camera = True


def top_camera(width_tiles):
    """Straight down, for the inserter arm parts (Factorio turns them)."""
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = width_tiles
    obj = c.link(bpy.data.objects.new("camera", cam))
    obj.location = (0, 0, 10)
    scene = bpy.context.scene
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = int(width_tiles * PX)


# ---------------------------------------------------------------- materials (after render_magneta_buildings.py)

def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    c.MATS[name] = m
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def cached(name):
    return c.MATS.get(name)


def iron():
    """Dark cast iron: blotchy roughness, fine pitted surface."""
    if cached("iron"):
        return cached("iron")
    m, nodes, links, b = new_mat("iron")
    b.inputs["Base Color"].default_value = (0.075, 0.075, 0.082, 1)
    b.inputs["Metallic"].default_value = 0.9
    blotch = nodes.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 6
    blotch.inputs["Detail"].default_value = 6
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value = 0.32
    rough.inputs[4].default_value = 0.62
    links.new(blotch.outputs["Fac"], rough.inputs[0])
    links.new(rough.outputs[0], b.inputs["Roughness"])
    pits = nodes.new("ShaderNodeTexNoise")
    pits.inputs["Scale"].default_value = 160
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    links.new(pits.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def steel():
    return c.metal((0.42, 0.42, 0.45), 0.22, "steel")


def copper():
    return c.metal(COPPER, 0.13, "copper")


def mu_metal():
    """Mu-metal: a soft nickel-iron sheet, satin silver with a cold tint, brushed."""
    if cached("mu-metal"):
        return cached("mu-metal")
    m, nodes, links, b = new_mat("mu-metal")
    b.inputs["Base Color"].default_value = (0.50, 0.52, 0.56, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.34
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1, 1, 60)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    brush = nodes.new("ShaderNodeTexNoise")
    brush.inputs["Scale"].default_value = 30
    links.new(mapping.outputs[0], brush.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    links.new(brush.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def winding(name, axis="z", count=60.0, colour=COPPER):
    """Polished copper wire wound in tight turns. axis 'x'/'y'/'z': turns stacked
    along that object axis (`count` per unit); 'angle': turns around the object
    z axis (`count` turns per revolution, a toroid)."""
    if cached(name):
        return cached(name)
    m, nodes, links, b = new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Object"], sep.inputs[0])
    if axis == "angle":
        ang = nodes.new("ShaderNodeMath")
        ang.operation = "ARCTAN2"
        links.new(sep.outputs["Y"], ang.inputs[0])
        links.new(sep.outputs["X"], ang.inputs[1])
        src, k = ang.outputs[0], count
    else:
        src, k = sep.outputs[axis.upper()], 2 * math.pi * count
    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = k
    links.new(src, mul.inputs[0])
    sine = nodes.new("ShaderNodeMath")
    sine.operation = "SINE"
    links.new(mul.outputs[0], sine.inputs[0])
    absn = nodes.new("ShaderNodeMath")
    absn.operation = "ABSOLUTE"
    links.new(sine.outputs[0], absn.inputs[0])
    prof = nodes.new("ShaderNodeMath")
    prof.operation = "POWER"
    prof.inputs[1].default_value = 0.4
    links.new(absn.outputs[0], prof.inputs[0])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.004
    links.new(prof.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (colour[0] * 0.35, colour[1] * 0.25, colour[2] * 0.2, 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (*colour, 1)
    links.new(prof.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.16
    return m


def black_glass():
    if cached("black-glass"):
        return cached("black-glass")
    m, nodes, links, b = new_mat("black-glass")
    b.inputs["Base Color"].default_value = (0.006, 0.006, 0.010, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["IOR"].default_value = 1.55
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.02
    return m


def basalt():
    if cached("basalt"):
        return cached("basalt")
    m, nodes, links, b = new_mat("basalt")
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 9
    n.inputs["Detail"].default_value = 8
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.028, 0.028, 0.033, 1)
    ramp.color_ramp.elements[1].color = (0.085, 0.080, 0.085, 1)
    links.new(n.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.78
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 90
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    links.new(fine.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def lamp(name, colour, strength=2.5):
    """A glass lens lit from inside."""
    if cached(name):
        return cached(name)
    m, nodes, links, b = new_mat(name)
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.1
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Emission Color"].default_value = (*colour, 1)
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    return m


def emissive(name, colour, strength, alpha=1.0):
    """Pure light. `alpha` < 1: a see-through halo."""
    if cached(name):
        return cached(name)
    m, nodes, links, b = new_mat(name)
    nodes.remove(b)
    out = nodes["Material Output"]
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*colour, 1)
    emit.inputs["Strength"].default_value = strength
    EMISSIVE.append((emit.inputs["Strength"], strength))
    if alpha < 1.0:
        clear = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        links.new(clear.outputs[0], mix.inputs[1])
        links.new(emit.outputs[0], mix.inputs[2])
        links.new(mix.outputs[0], out.inputs["Surface"])
    else:
        links.new(emit.outputs[0], out.inputs["Surface"])
    m.use_transparent_shadow = True
    return m


def smoked_glass():
    """Clear glass with a faint violet tint (the lamp globe)."""
    if cached("smoked-glass"):
        return cached("smoked-glass")
    m, nodes, links, b = new_mat("smoked-glass")
    b.inputs["Base Color"].default_value = (0.86, 0.82, 0.96, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.03
    b.inputs["IOR"].default_value = 1.45
    return m


# ---------------------------------------------------------------- shapes (after render_magneta_buildings.py)

def obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def sphere(radius, loc, mat, scale=(1, 1, 1), segments=32, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=segments, ring_count=rings)
    o = bpy.context.object
    o.scale = scale
    o.data.shade_smooth()
    return obj_mat(o, mat)


def torus(major, minor, loc, mat, rotation=(0, 0, 0), segments=64, minor_segments=16):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rotation,
                                     major_segments=segments, minor_segments=minor_segments)
    o = bpy.context.object
    o.data.shade_smooth()
    return obj_mat(o, mat)


def rod(a, b, radius, mat, segments=16):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=max(d.length, 1e-4), location=(a + b) / 2,
                                        vertices=segments)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    return obj_mat(o, mat)


def cyl_at(r, h, loc, mat, rotation=(0, 0, 0), segments=48, r_top=None, bevel=0.0):
    """A cylinder centred on `loc` along its local z, then rotated."""
    o = c.cylinder(r, h, (0, 0, -h / 2), mat, segments=segments, r_top=r_top, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def box_at(size, loc, mat, rotation=(0, 0, 0), bevel=0.02):
    """A box centred on `loc`."""
    o = c.box(size, (0, 0, -size[2] / 2), mat, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def prism(r, h, loc, mat, sides=6, rot=0.0, bevel=0.01):
    """A flat-shaded prism standing on `loc` (basalt columns)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r, radius2=r, depth=h)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(rot, 3, "Z"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc) + Vector((0, 0, h / 2)))
    obj = c.mesh_object("prism", bm, mat, smooth=False)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return obj


def insulator(x, y, z, rings=3, r=0.06):
    """A stack of black glass discs with a copper ball terminal; returns the wire point."""
    mat = black_glass()
    rod((x, y, z), (x, y, z + rings * 0.05 + 0.02), r * 0.45, mat)
    for k in range(rings):
        cyl_at(r, 0.02, (x, y, z + 0.03 + k * 0.05), mat, segments=32, bevel=0.006)
    top = z + rings * 0.05 + 0.02
    sphere(r * 0.55, (x, y, top + 0.02), copper())
    return Vector((x, y, top + 0.03))


def basalt_foot(r_col, rng_heights, h):
    """Seven basalt columns packed into a hexagonal foot."""
    mat = basalt()
    step = r_col * 1.73
    spots = [(0, 0)] + [(step * math.cos(a), step * math.sin(a)) for a in [k * math.pi / 3 + math.pi / 6 for k in range(6)]]
    for (x, y), dh in zip(spots, rng_heights):
        prism(r_col, h + dh, (x, y, 0), mat, rot=math.pi / 6, bevel=0.008)


def turned(point, yaw):
    """A local point (arm along +x) turned by `yaw` around the mast."""
    p = Vector(point)
    return Vector((p.x * math.cos(yaw) - p.y * math.sin(yaw), p.x * math.sin(yaw) + p.y * math.cos(yaw), p.z))


def screen_points(p):
    """Wire point and its shadow, in Factorio screen tiles (y down)."""
    k = -SUN_DIR[1] / -SUN_DIR[2]  # 0.357
    wire = [round(p.x, 4), round(-(p.y + p.z), 4)]
    shadow = [round(p.x + math.sqrt(2) * p.z * (SUN_DIR[0] / -SUN_DIR[2]), 4), round(-(p.y - k * p.z), 4)]
    return wire, shadow


# ---------------------------------------------------------------- poles

def coil_pylon(yaw):
    """Small pole: an iron mast wound with copper, a black glass insulator on top
    (copper wire), two short arms with insulators (red and green)."""
    basalt_foot(0.075, (0.0, 0.02, -0.01, 0.015, -0.02, 0.01, 0.0), 0.12)
    c.cylinder(0.09, 0.05, (0, 0, 0.12), iron(), segments=32, bevel=0.01)
    c.cylinder(0.05, 2.0, (0, 0, 0.17), iron(), segments=24, r_top=0.04)
    # the winding: a solenoid around the mast, copper flanges at both ends
    c.cylinder(0.078, 0.8, (0, 0, 0.75), winding("mast-winding", "z", 45), segments=48)
    for z in (0.73, 1.55):
        c.cylinder(0.105, 0.025, (0, 0, z), copper(), segments=48, bevel=0.006)
    # arm and insulators
    a, b = turned((-0.27, 0, 2.02), yaw), turned((0.27, 0, 2.02), yaw)
    rod(a, b, 0.024, iron())
    cyl_at(0.05, 0.06, (0, 0, 2.02), iron(), segments=24)
    red = insulator(*turned((0.24, 0, 2.03), yaw), rings=2, r=0.045)
    green = insulator(*turned((-0.24, 0, 2.03), yaw), rings=2, r=0.045)
    copper_point = insulator(0, 0, 2.17, rings=3, r=0.055)
    # a small green lamp under the arm: the line is live
    sphere(0.022, turned((0, -0.06, 1.88), yaw), lamp("lamp-green", GREEN, 2.0))
    return {"copper": copper_point, "red": red, "green": green}


def great_pylon(yaw):
    """Medium pole: a tapered iron mast on basalt, two copper toroids, a long arm
    with three insulators."""
    basalt_foot(0.11, (0.0, 0.03, -0.02, 0.02, -0.03, 0.01, 0.015), 0.16)
    c.cylinder(0.16, 0.06, (0, 0, 0.16), iron(), segments=4, bevel=0.01)
    mast = c.cylinder(0.12, 2.6, (0, 0, 0.22), iron(), segments=4, r_top=0.06)
    mast.rotation_euler = (0, 0, yaw + math.pi / 4)
    for z in (1.05, 1.65):
        torus(0.16, 0.055, (0, 0, z), winding("toroid", "angle", 90))
        torus(0.16, 0.012, (0, 0, z + 0.056), copper(), minor_segments=8)
    # crossarm
    a, b = turned((-0.42, 0, 2.62), yaw), turned((0.42, 0, 2.62), yaw)
    rod(a, b, 0.032, iron(), segments=8)
    for s in (-1, 1):  # braces
        rod(turned((0, 0, 2.3), yaw), turned((s * 0.3, 0, 2.6), yaw), 0.016, iron(), segments=8)
    red = insulator(*turned((0.38, 0, 2.64), yaw), rings=3, r=0.055)
    green = insulator(*turned((-0.38, 0, 2.64), yaw), rings=3, r=0.055)
    copper_point = insulator(0, 0, 2.82, rings=4, r=0.065)
    sphere(0.028, turned((0, -0.075, 2.4), yaw), lamp("lamp-violet", VIOLET, 2.4))
    return {"copper": copper_point, "red": red, "green": green}


POLES = {"magneta-coil-pylon": (coil_pylon, 8), "magneta-great-pylon": (great_pylon, 9)}


def job_poles():
    for name, (build, canvas) in POLES.items():
        variants = []
        for i, yaw in enumerate(YAWS):
            scene = fresh()
            points = build(yaw)
            ground = projected(canvas)
            pass_colour(scene, ground, os.path.join(RAW, "poles", name, f"dir{i}.png"), 128)
            pass_shadow(scene, ground, os.path.join(RAW, "poles", name, f"dir{i}-shadow.png"))
            wire, shadow = {}, {}
            for key, p in points.items():
                wire[key], shadow[key] = screen_points(p)
            variants.append({"wire": wire, "shadow": shadow})
        with open(os.path.join(RAW, "poles", name + ".json"), "w", encoding="utf-8") as f:
            json.dump(variants, f, indent=1)


# ---------------------------------------------------------------- lamp

def aurora_lamp(on):
    """An iron foot, a glass globe and, inside, two copper electrodes with a
    ribbon of aurora between them (green at the foot, violet higher up)."""
    c.cylinder(0.24, 0.07, (0, 0, 0), iron(), segments=8, bevel=0.012)
    torus(0.19, 0.022, (0, 0, 0.08), winding("lamp-winding", "angle", 70))
    c.cylinder(0.12, 0.06, (0, 0, 0.07), iron(), segments=24, bevel=0.01)
    for x in (-0.05, 0.05):
        rod((x, 0, 0.12), (x * 0.6, 0, 0.36), 0.011, copper())
    sphere(0.15, (0, 0, 0.3), smoked_glass(), segments=48, rings=24)
    c.cylinder(0.07, 0.04, (0, 0, 0.44), iron(), segments=24, bevel=0.008)
    sphere(0.025, (0, 0, 0.5), copper())
    if on:
        # the glow inside the globe: two twisted ribbons and a soft halo
        for colour, name, phase, z0, z1 in ((GREEN, "aurora-green", 0.0, 0.17, 0.33),
                                            (VIOLET, "aurora-violet", math.pi, 0.24, 0.41)):
            pts = []
            for k in range(25):
                s = k / 24
                ang = phase + 2.2 * math.pi * s
                pts.append((0.06 * math.cos(ang), 0.06 * math.sin(ang), z0 + (z1 - z0) * s))
            curve = bpy.data.curves.new(name, "CURVE")
            curve.dimensions = "3D"
            curve.bevel_depth = 0.018
            spline = curve.splines.new("POLY")
            spline.points.add(len(pts) - 1)
            for p, co in zip(spline.points, pts):
                p.co = (*co, 1)
            curve.materials.append(emissive(name, colour, 9))
            c.link(bpy.data.objects.new(name, curve))
        sphere(0.12, (0, 0, 0.3), emissive("aurora-halo", (0.45, 0.6, 1.0), 1.2, alpha=0.25))
        c.point((0, 0, 0.3), 6, (0.55, 0.62, 1.0), radius=0.06)


def job_lamp():
    for state in ("off", "on"):
        scene = fresh()
        aurora_lamp(state == "on")
        ground = projected(3)
        pass_colour(scene, ground, os.path.join(RAW, "lamp", f"{state}.png"), 128, glow=1.0)
        if state == "off":
            pass_shadow(scene, ground, os.path.join(RAW, "lamp", "shadow.png"))


# ---------------------------------------------------------------- crates

def shielded_crate():
    """Wooden-chest size: a mu-metal box (magnetic shield), copper corner straps."""
    c.box((0.78, 0.74, 0.56), (0, 0, 0), mu_metal(), bevel=0.04)
    c.box((0.82, 0.78, 0.05), (0, 0, 0.42), iron(), bevel=0.012)
    c.box((0.82, 0.78, 0.04), (0, 0, 0.02), iron(), bevel=0.012)
    for x in (-0.38, 0.38):
        for y in (-0.36, 0.36):
            c.box((0.07, 0.07, 0.58), (x, y, 0), copper(), bevel=0.012)
    # a black glass tag with a green lamp on the front
    box_at((0.24, 0.02, 0.12), (0, -0.375, 0.27), black_glass(), bevel=0.006)
    sphere(0.02, (0.07, -0.39, 0.27), lamp("lamp-green", GREEN, 2.0))
    box_at((0.1, 0.012, 0.02), (-0.04, -0.388, 0.27), copper(), bevel=0.002)


def shielded_chest():
    """Iron-chest size: an iron frame holding mu-metal panels, a ferrite band and
    a violet lamp."""
    c.box((0.86, 0.82, 0.66), (0, 0, 0), iron(), bevel=0.035)
    for y in (-0.411, 0.411):  # front and back panels
        box_at((0.68, 0.01, 0.46), (0, y, 0.31), mu_metal(), bevel=0.004)
    for x in (-0.431, 0.431):
        box_at((0.01, 0.62, 0.46), (x, 0, 0.31), mu_metal(), bevel=0.004)
    c.box((0.7, 0.66, 0.012), (0, 0, 0.66), mu_metal(), bevel=0.004)
    c.box((0.9, 0.86, 0.06), (0, 0, 0.5), c.plain((0.05, 0.05, 0.055), 0.6, "ferrite"), bevel=0.01)
    for x in (-0.28, 0.28):  # copper hinges on the lid
        cyl_at(0.03, 0.14, (x, 0.42, 0.62), copper(), rotation=(0, math.pi / 2, 0), segments=16)
    for x in (-0.36, 0.36):  # rivets
        for z in (0.1, 0.56):
            sphere(0.017, (x, -0.415, z), steel(), segments=12, rings=6)
    box_at((0.2, 0.02, 0.1), (0, -0.42, 0.38), black_glass(), bevel=0.006)
    sphere(0.022, (0, -0.435, 0.38), lamp("lamp-violet", VIOLET, 2.4))


CRATES = {"magneta-shielded-crate": shielded_crate, "magneta-shielded-chest": shielded_chest}
# Depth and height scales of the placed crates (not their icons): the game
# draws a building's height above its footprint, so a box as deep and tall as
# a real chest sticks out of its tile at the back. Shallower and lower, the top
# edge lands about 0.65 tile above the tile centre, close to the vanilla chests.
CRATE_DEPTH, CRATE_HEIGHT = 0.8, 0.45


def squat(depth, height):
    """Scales the models built so far around the tile centre."""
    root = c.link(bpy.data.objects.new("squat", None))
    for obj in list(bpy.context.scene.objects):
        if obj is not root and obj.parent is None and obj.type not in ("LIGHT", "CAMERA"):
            obj.parent = root
    root.scale = (1, depth, height)


def job_crates():
    for name, build in CRATES.items():
        scene = fresh()
        build()
        squat(CRATE_DEPTH, CRATE_HEIGHT)
        ground = projected(3)
        pass_colour(scene, ground, os.path.join(RAW, "crates", name + ".png"), 128)
        pass_shadow(scene, ground, os.path.join(RAW, "crates", name + "-shadow.png"))


# ---------------------------------------------------------------- inserter

def inserter_platform(d):
    """Iron disc ringed with a copper toroid; a copper tab shows the drop side."""
    c.cylinder(0.31, 0.06, (0, 0, 0), iron(), segments=48, bevel=0.012)
    torus(0.24, 0.04, (0, 0, 0.07), winding("platform-winding", "angle", 80))
    c.cylinder(0.12, 0.1, (0, 0, 0.05), iron(), segments=32, bevel=0.01)
    sphere(0.05, (0, 0, 0.15), copper())
    ang = {"N": math.pi / 2, "E": 0, "S": -math.pi / 2, "W": math.pi}[d]
    box_at((0.09, 0.09, 0.05), (0.27 * math.cos(ang), 0.27 * math.sin(ang), 0.08), copper(), bevel=0.015)


def magnet_hand(energised):
    """A pot magnet seen from above: iron cup, copper winding ring, steel pole;
    the wrist leaves towards -y (the platform)."""
    rod((0, -0.1, 0), (0, -0.42, 0), 0.022, iron())
    cyl_at(0.13, 0.08, (0, 0, 0), iron(), segments=48, bevel=0.01)
    ring = winding("hand-winding", "angle", 60) if not energised else lamp("hand-live", (0.75, 0.45, 1.0), 1.5)
    torus(0.085, 0.024, (0, 0, 0.04), ring)
    cyl_at(0.045, 0.1, (0, 0, 0.01), steel(), segments=32)
    if energised:
        # a few iron filings standing on the energised pole
        for k in range(7):
            a = k * 2 * math.pi / 7
            rod((0.03 * math.cos(a), 0.03 * math.sin(a), 0.05), (0.055 * math.cos(a), 0.055 * math.sin(a), 0.1),
                0.006, steel(), segments=6)


def job_inserter():
    for d in "NESW":
        scene = fresh()
        inserter_platform(d)
        ground = projected(2)
        pass_colour(scene, ground, os.path.join(RAW, "inserter", f"platform-{d}.png"), 96)
    # arm parts, straight from above
    fresh()
    rod((0, -0.5, 0), (0, 0.5, 0), 0.034, iron())
    c_ = cyl_at(0.055, 0.56, (0, 0, 0), winding("arm-winding", "z", 50), rotation=(math.pi / 2, 0, 0), segments=32)
    for y in (-0.28, 0.28):
        cyl_at(0.07, 0.02, (0, y, 0), copper(), rotation=(math.pi / 2, 0, 0), segments=32)
    c.world(False)
    c.sun(3.0, (0.6, -0.3, -0.75), (1.0, 0.92, 0.82))
    top_camera(2.2)
    set_glow(1.0)
    render(os.path.join(RAW, "inserter", "hand-base.png"), 64)
    for state, energised in (("open", False), ("closed", True)):
        fresh()
        magnet_hand(energised)
        c.world(False)
        c.sun(3.0, (0.6, -0.3, -0.75), (1.0, 0.92, 0.82))
        top_camera(1.4)
        set_glow(1.0)
        render(os.path.join(RAW, "inserter", f"hand-{state}.png"), 64)


# ---------------------------------------------------------------- icons

def inserter_icon():
    inserter_platform("N")
    a, b = Vector((0, 0, 0.15)), Vector((0, 0.45, 0.62))
    rod(a, b, 0.034, iron())
    cyl_at(0.055, 0.3, (a + b) / 2, winding("arm-winding", "z", 50),
           rotation=(b - a).to_track_quat("Z", "Y").to_euler(), segments=32)
    rod(b, Vector((0, 0.7, 0.3)), 0.028, iron())
    cyl_at(0.13, 0.08, (0, 0.7, 0.24), iron(), segments=48, bevel=0.01)
    torus(0.085, 0.024, (0, 0.7, 0.2), lamp("hand-live", (0.75, 0.45, 1.0), 1.5))
    c.box((0.3, 0.3, 0.06), (0, 0.7, 0.0), steel(), bevel=0.01)  # a plate held up


def basalt_wall_icon():
    c.box((1.3, 0.62, 0.08), (0, 0, 0), iron(), bevel=0.01)
    mat = basalt()
    k = 0
    for row, y in enumerate((-0.14, 0.14)):
        for i in range(5):
            x = -0.5 + i * 0.25 + (0.125 if row else 0)
            if x > 0.55:
                continue
            prism(0.14, 0.72 + 0.06 * math.sin(k * 2.3), (x, y, 0.08), mat, rot=math.pi / 6, bevel=0.012)
            k += 1
    c.box((1.34, 0.66, 0.06), (0, 0, 0.6), iron(), bevel=0.01)


ICONS = {
    "magneta-coil-pylon": lambda: coil_pylon(0),
    "magneta-great-pylon": lambda: great_pylon(0),
    "magneta-aurora-lamp": lambda: aurora_lamp(True),
    "magneta-shielded-crate": shielded_crate,
    "magneta-shielded-chest": shielded_chest,
    "magneta-electromagnetic-inserter": inserter_icon,
    "magneta-basalt-wall": basalt_wall_icon,
}


def icon_render(name, build):
    scene = fresh()
    build()
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    set_glow(0.9)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE") and not o.hide_render
           for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * 2.0
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(25), math.radians(35)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(os.path.join(RAW, "icons", name + ".png"), 96)


def job_icons():
    for name, build in ICONS.items():
        icon_render(name, build)


def main():
    jobs = {"poles": job_poles, "lamp": job_lamp, "crates": job_crates, "inserter": job_inserter, "icons": job_icons}
    for job in JOBS or list(jobs):
        jobs[job]()
    print("RENDERED", ", ".join(JOBS or list(jobs)))


main()
