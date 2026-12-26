"""Wax-O concept renders (run inside Blender 5.2).

Usage:
  blender --background --factory-startup --python tools/wax-o/concept.py -- <shot> [--night] [--scale 0.5] [--samples N]

Shots:
  scene     a patch of Wax-O seen like Factorio (orthographic, 45 degrees):
            marbled wax ground, pools of liquid wax, giant candles, the melter
  melter    the melter (fondoir) alone, close up

Writes tools/wax-o/build/<shot>[-night].png. Units are tiles (1 tile = 1 m).
Wax is a subsurface material: light enters it and glows back out, which is
what makes it read as wax rather than plastic.
"""

import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build", "concept")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "scene"
NIGHT = "--night" in ARGS
SCALE = float(ARGS[ARGS.index("--scale") + 1]) if "--scale" in ARGS else 1.0
SAMPLES = int(ARGS[ARGS.index("--samples") + 1]) if "--samples" in ARGS else 128

# Wax colours (linear). Pastels of a candle maker's shelf.
IVORY = (0.80, 0.70, 0.52)
ROSE = (0.92, 0.45, 0.50)
LAVENDER = (0.55, 0.45, 0.75)
SAGE = (0.50, 0.65, 0.42)
HONEY = (0.90, 0.55, 0.15)
SKY = (0.45, 0.62, 0.82)
CORAL = (0.95, 0.45, 0.30)
CANDLE_COLOURS = [IVORY, ROSE, LAVENDER, SAGE, HONEY, SKY, CORAL, IVORY, ROSE]
FLAME_LIGHT = (1.0, 0.55, 0.22)


# ---------------------------------------------------------------- scene

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == "OPTIX"
    scene.cycles.device = "GPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 12
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    return scene


def world(night):
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    bg = nodes["Background"]
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    if night:
        ramp.color_ramp.elements[0].color = (0.010, 0.008, 0.020, 1)
        ramp.color_ramp.elements[1].color = (0.050, 0.040, 0.110, 1)
        bg.inputs[1].default_value = 1.0
    else:
        ramp.color_ramp.elements[0].color = (0.30, 0.22, 0.20, 1)
        ramp.color_ramp.elements[1].color = (0.95, 0.80, 0.70, 1)
        bg.inputs[1].default_value = 0.9
    links.new(coords.outputs["Normal"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], bg.inputs[0])
    bpy.context.scene.world = w


def sun(energy, direction, colour, softness=4):
    data = bpy.data.lights.new("sun", "SUN")
    data.energy = energy
    data.color = colour
    data.angle = math.radians(softness)
    obj = bpy.data.objects.new("sun", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()


def point(location, energy, colour=FLAME_LIGHT, radius=0.05):
    data = bpy.data.lights.new("flame", "POINT")
    data.energy = energy
    data.color = colour
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new("flame-light", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    return obj


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------- materials

MATS = {}


def wax(colour, name=None, scale=0.25, rough=0.38, marble=None):
    """Solid wax: subsurface scattering, slightly satin surface, faint grain.
    `marble`: a second colour swirled through (a hand-poured layered candle)."""
    name = name or "wax-%.2f-%.2f-%.2f" % colour + ("-m" if marble else "")
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.55, 0.30)
    b.inputs["Subsurface Scale"].default_value = scale
    b.inputs["Roughness"].default_value = rough
    b.inputs["IOR"].default_value = 1.45
    b.inputs["Coat Weight"].default_value = 0.15
    b.inputs["Coat Roughness"].default_value = 0.25
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 40
    grain.inputs["Detail"].default_value = 8
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if marble:
        coords = nodes.new("ShaderNodeTexCoord")
        wave = nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value = 1.6
        wave.inputs["Distortion"].default_value = 9
        wave.inputs["Detail"].default_value = 4
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.45
        ramp.color_ramp.elements[0].color = (*colour, 1)
        ramp.color_ramp.elements[1].position = 0.75
        ramp.color_ramp.elements[1].color = (*marble, 1)
        links.new(coords.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Fac"], ramp.inputs[0])
        links.new(ramp.outputs[0], b.inputs["Base Color"])
    MATS[name] = m
    return m


def liquid(colour, name=None, scale=0.6):
    """Molten wax: glossy, darker and clearer than set wax."""
    name = name or "liquid-%.2f-%.2f-%.2f" % colour
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.35)
    b.inputs["Subsurface Scale"].default_value = scale
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["IOR"].default_value = 1.45
    MATS[name] = m
    return m


def metal(colour, rough=0.3, name=None):
    name = name or "metal-%.2f-%.2f-%.2f" % colour
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    MATS[name] = m
    return m


def plain(colour, rough=0.8, name=None):
    name = name or "plain-%.2f-%.2f-%.2f" % colour
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    MATS[name] = m
    return m


def glass():
    if "glass" in MATS:
        return MATS["glass"]
    m = bpy.data.materials.new("glass")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.02
    b.inputs["IOR"].default_value = 1.5
    MATS["glass"] = m
    return m


def flame_material():
    """Blue at the root, white-gold core, orange tip; soft edges."""
    if "flame" in MATS:
        return MATS["flame"]
    m = bpy.data.materials.new("flame")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.15, 0.30, 1.0, 1)
    els[1].position, els[1].color = 1.0, (1.0, 0.25, 0.03, 1)
    e = els.new(0.18)
    e.color = (1.0, 0.85, 0.55, 1)
    e = els.new(0.45)
    e.color = (1.0, 0.70, 0.25, 1)
    links.new(coords.outputs["Generated"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs[0])
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 18
    links.new(ramp.outputs[0], emit.inputs["Color"])
    # edges facing away from the camera fade out
    weight = nodes.new("ShaderNodeLayerWeight")
    weight.inputs["Blend"].default_value = 0.55
    edge = nodes.new("ShaderNodeMapRange")
    edge.inputs[1].default_value = 0.2
    edge.inputs[2].default_value = 0.9
    links.new(weight.outputs["Facing"], edge.inputs[0])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(edge.outputs[0], mix.inputs[0])
    links.new(emit.outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    MATS["flame"] = m
    return m


def ground_material():
    """Set wax poured over set wax: swirled pastels, satin, faint ripples."""
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    warp = nodes.new("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 0.08
    warp.inputs["Detail"].default_value = 3
    warp.inputs["Distortion"].default_value = 2.5
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.30, (0.82, 0.70, 0.55, 1)
    els[1].position, els[1].color = 0.72, (0.62, 0.50, 0.72, 1)
    for pos, col in ((0.42, (0.88, 0.62, 0.58)), (0.50, (0.86, 0.76, 0.60)), (0.58, (0.66, 0.74, 0.56)),
                     (0.64, (0.86, 0.70, 0.66))):
        e = els.new(pos)
        e.color = (*col, 1)
    links.new(coords.outputs["Object"], warp.inputs["Vector"])
    links.new(warp.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Subsurface Weight"].default_value = 0.8
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.35)
    b.inputs["Subsurface Scale"].default_value = 0.2
    b.inputs["Roughness"].default_value = 0.45
    ripple = nodes.new("ShaderNodeTexWave")
    ripple.inputs["Scale"].default_value = 0.6
    ripple.inputs["Distortion"].default_value = 6
    ripple.inputs["Detail"].default_value = 3
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    links.new(coords.outputs["Object"], ripple.inputs["Vector"])
    links.new(ripple.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


# ---------------------------------------------------------------- shapes

def mesh_object(name, bm, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def cylinder(r, h, loc, mat, segments=64, r_top=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r if r_top is None else r_top,
                          depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc) + Vector((0, 0, h / 2)))
    obj = mesh_object("cyl", bm, mat)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 4
        mod.limit_method = "ANGLE"
    return obj


def box(size, loc, mat, bevel=0.05):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc) + Vector((0, 0, size[2] / 2)))
    obj = mesh_object("box", bm, mat, smooth=False)
    if bevel:
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 5
        obj.data.shade_smooth()
    return obj


def flame(base, height):
    """A teardrop flame standing on `base`, with its light."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    for v in bm.verts:
        z = v.co.z
        if z > 0:
            k = (1 - z) ** 1.6
            v.co.x *= k
            v.co.y *= k
            v.co.z = z * 2.2
    bmesh.ops.scale(bm, verts=bm.verts, vec=(height * 0.17, height * 0.17, height * 0.31))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(base) + Vector((0, 0, height * 0.31)))
    obj = mesh_object("flame", bm, flame_material())
    obj.visible_shadow = False
    point(Vector(base) + Vector((0, 0, height * 0.9)), energy=160 * height ** 2, radius=height * 0.3)
    return obj


def wick(top, length, thickness, lean=0.15):
    """A braided cotton wick, slightly bent and charred at the tip."""
    curve = bpy.data.curves.new("wick", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 3
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(1)
    p0, p1 = spline.bezier_points
    p0.co = Vector(top) - Vector((0, 0, length * 0.4))
    p1.co = Vector(top) + Vector((lean * length, 0, length * 0.6))
    for p in (p0, p1):
        p.handle_left_type = p.handle_right_type = "AUTO"
    curve.materials.append(plain((0.05, 0.035, 0.03), 0.9, "wick"))
    obj = link(bpy.data.objects.new("wick", curve))
    return Vector(top) + Vector((lean * length, 0, length * 0.6))


def drips(name, centre, radius, top, mat, count, rng, max_len):
    """Melted rim and wax runs down the side: metaballs merge into one body."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = 0.04 * radius
    mb.render_resolution = 0.02 * radius
    mb.threshold = 0.6
    obj = link(bpy.data.objects.new(name, mb))
    mb.materials.append(mat)
    cx, cy = centre
    lip = radius * 0.12
    # rounded lip all round the melt pool
    n = int(36 * max(1, radius))
    for i in range(n):
        a = 2 * math.pi * i / n
        el = mb.elements.new()
        el.co = (cx + (radius - lip * 0.6) * math.cos(a), cy + (radius - lip * 0.6) * math.sin(a), top)
        el.radius = lip * 1.6
    for _ in range(count):
        a = rng.uniform(0, 2 * math.pi)
        length = rng.uniform(0.25, 1.0) * max_len
        width = radius * rng.uniform(0.08, 0.14)
        steps = max(4, int(length / (width * 0.6)))
        for s in range(steps + 1):
            t = s / steps
            z = top - t * length
            r = radius + width * 0.35 + width * 0.25 * math.sin(t * 9 + a)
            el = mb.elements.new()
            el.co = (cx + r * math.cos(a), cy + r * math.sin(a), z)
            el.radius = width * (1.3 - 0.3 * t)
        el = mb.elements.new()  # the drop at the end of the run
        el.co = (cx + (radius + width * 0.6) * math.cos(a), cy + (radius + width * 0.6) * math.sin(a), top - length)
        el.radius = width * 1.8
    return obj


def candle(x, y, radius, height, colour, rng, lit=True, marble=None):
    """A pillar candle that has burned a while: sunken melt pool, drips, wick, flame."""
    mat = wax(colour, marble=marble)
    cylinder(radius, height, (x, y, 0), mat, segments=96)
    pool = height - radius * 0.06
    cylinder(radius * 0.88, 0.001, (x, y, pool), liquid(tuple(c * 0.9 for c in colour)))
    # thin runs scatter less light through them, or they wash out pale
    drip_mat = wax(colour, f"drip-{x:.2f}-{y:.2f}", scale=0.04)
    drips(f"drips-{x:.2f}-{y:.2f}", (x, y), radius, height, drip_mat, rng.randint(4, 9), rng, height * 0.7)
    if lit:
        tip = wick((x, y, pool), radius * 0.35, radius * 0.035, rng.uniform(-0.25, 0.25))
        flame(tip, radius * 0.75)


# ---------------------------------------------------------------- the melter

def runs(name, mat, starts, rng, width=(0.07, 0.11), length=(0.15, 0.65)):
    """Wax runs: each start is (x, y, z, outward normal); a thick tongue of
    wax creeps down and ends in a drop."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution, mb.render_resolution = 0.03, 0.012
    mb.threshold = 0.6
    link(bpy.data.objects.new(name, mb))
    mb.materials.append(mat)
    for (px, py, pz, (nx, ny)) in starts:
        w = rng.uniform(*width)
        L = rng.uniform(*length)
        # over the edge: from a little inside the top, out to the rim
        for k in range(4):
            el = mb.elements.new()
            inset = 0.18 * (1 - k / 3)
            el.co = (px - nx * inset, py - ny * inset, pz + 0.02 - 0.03 * k / 3)
            el.radius = w * 1.25
        steps = int(L / (w * 0.3)) + 3
        for s in range(steps + 1):
            t = s / steps
            el = mb.elements.new()
            el.co = (px + nx * w * 0.35, py + ny * w * 0.35, pz - t * L)
            el.radius = w * (1.15 - 0.3 * t + 0.08 * math.sin(t * 11 + L * 20))
        el = mb.elements.new()
        el.co = (px + nx * w * 0.45, py + ny * w * 0.45, pz - L + w * 0.1)
        el.radius = w * 1.2
    return mb


def puddle(name, mat, centre, radius, z, rng, blobs=40):
    """Overflowed wax set in a soft puddle."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution, mb.render_resolution = 0.03, 0.012
    link(bpy.data.objects.new(name, mb))
    mb.materials.append(mat)
    for _ in range(blobs):
        a = rng.uniform(0, 2 * math.pi)
        d = radius * math.sqrt(rng.uniform(0.0, 1.0))
        el = mb.elements.new()
        el.type = "ELLIPSOID"
        el.size_x = el.size_y = 1.0
        el.size_z = 0.25
        el.co = (centre[0] + d * math.cos(a), centre[1] + d * math.sin(a), z)
        el.radius = rng.uniform(0.18, 0.32)
    return mb


def melter(x, y, rng):
    """Fondoir (3x3): an ivory wax plinth carrying a copper double boiler of
    molten rose wax. A spout pours into jars on a shelf at the front; the
    chimney is a giant candle whose flame says the melter is working. A
    burner glows through the wax from inside."""
    body = wax(IVORY, "melter-body", scale=0.4)
    copper = metal((0.95, 0.52, 0.32), 0.22)
    brass = metal((0.95, 0.75, 0.40), 0.28)
    bx, by, bw, bd, bh = x, y + 0.3, 2.7, 2.2, 0.85
    box((bw, bd, bh), (bx, by, 0), body, bevel=0.25)
    # overflow puddle on the top and runs down every side
    starts = []
    for _ in range(9):
        starts.append((bx + rng.uniform(-1.1, 1.1), by - bd / 2 + 0.02, bh - 0.02, (0, -1)))
    for _ in range(4):
        side = rng.choice((-1, 1))
        starts.append((bx + side * (bw / 2 - 0.02), by + rng.uniform(-0.8, 0.8), bh - 0.02, (side, 0)))
    runs("melter-runs", body, starts, rng)
    # burner: a warm opening at the front, the plinth glows around it
    glowmat = bpy.data.materials.new("burner")
    glowmat.use_nodes = True
    gb = glowmat.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.08, 0.02, 0.01, 1)
    gb.inputs["Emission Color"].default_value = (1.0, 0.42, 0.10, 1)
    gb.inputs["Emission Strength"].default_value = 3.5
    box((0.7, 0.06, 0.32), (bx - 0.55, by - bd / 2 - 0.005, 0.1), glowmat, bevel=0.1)
    point((bx - 0.55, by - bd / 2 + 0.35, 0.3), 25, radius=0.25)
    # double boiler: open copper pot, brass rim, molten wax inside
    px, py = bx + 0.1, by + 0.05
    cylinder(0.72, 0.6, (px, py, bh - 0.05), copper, r_top=0.70)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.70, minor_radius=0.045, location=(px, py, bh + 0.56),
                                     major_segments=96)
    bpy.context.object.data.materials.append(brass)
    bpy.context.object.data.shade_smooth()
    cylinder(0.69, 0.002, (px, py, bh + 0.552), liquid(ROSE, "pot-wax", scale=0.02))
    for a in (0, math.pi):  # handles
        bpy.ops.mesh.primitive_torus_add(major_radius=0.14, minor_radius=0.035,
                                         location=(px + 0.77 * math.cos(a), py, bh + 0.38),
                                         rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(brass)
    # spout: a short copper beak at the front right, pouring into a jar
    jar_x, jar_y = px + 0.75, y - 1.15
    lip = Vector((jar_x, jar_y + 0.22, bh + 0.42))
    spout = Vector((px + 0.45, py - 0.45, bh + 0.45))
    mid = (lip + spout) / 2
    direction = lip - spout
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=direction.length + 0.1, location=mid)
    obj = bpy.context.object
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(copper)
    # the pour: a falling ribbon of molten wax, thinning as it falls
    shelf_top = 0.24
    cylinder(0.03, lip.z - shelf_top - 0.12, (lip.x, lip.y - 0.02, shelf_top + 0.12),
             liquid(ROSE), segments=24, r_top=0.045)
    # shelf of jars
    box((1.9, 0.42, shelf_top), (x + 0.15, jar_y, 0), wax(SAGE, "shelf"), bevel=0.08)
    for i, (fill, colour) in enumerate(((0.35, ROSE), (0.85, LAVENDER), (0.85, HONEY), (0.0, None))):
        jx = jar_x - i * 0.38
        cylinder(0.14, 0.3, (jx, jar_y, shelf_top), glass(), segments=48)
        if fill:
            cylinder(0.132, 0.3 * fill, (jx, jar_y, shelf_top + 0.01), wax(colour), segments=48)
        if fill > 0.5:
            wick((jx, jar_y, shelf_top + 0.3 * fill), 0.08, 0.008, 0.1)
    # chimney: a tall candle at the back left, lit while the melter works
    cx, cy = bx - 0.95, by + 0.75
    candle(cx, cy, 0.3, bh + 1.25, IVORY, rng)


# ---------------------------------------------------------------- shots

def stretched_root():
    root = bpy.data.objects.new("root", None)
    link(root)
    root.scale = (1, math.sqrt(2), math.sqrt(2))
    return root


def factorio_camera(width_tiles, res, centre=(0, 0)):
    scene = bpy.context.scene
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = width_tiles
    obj = link(bpy.data.objects.new("camera", cam))
    obj.rotation_euler = (math.radians(45), 0, 0)
    obj.location = Vector((centre[0], -40 + centre[1] * math.sqrt(2), 40))
    scene.camera = obj
    scene.render.resolution_x, scene.render.resolution_y = int(res[0] * SCALE), int(res[1] * SCALE)


def ground(size, pools):
    """Displaced wax ground; low places fill with liquid wax."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=240, y_segments=240, size=size / 2)
    for v in bm.verts:
        p = Vector((v.co.x * 0.09, v.co.y * 0.09, 0.3))
        h = noise.fractal(p, 1.0, 2.0, 4) * 0.35
        v.co.z = h
    obj = mesh_object("ground", bm, ground_material())
    if pools:
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -0.12))
        pool = liquid((1.0, 0.62, 0.22), "pool")
        pb = pool.node_tree.nodes["Principled BSDF"]
        # kept molten by the planet's warmth: a faint glow from below
        pb.inputs["Base Color"].default_value = (0.75, 0.38, 0.10, 1)
        pb.inputs["Emission Color"].default_value = (1.0, 0.40, 0.08, 1)
        nodes, links = pool.node_tree.nodes, pool.node_tree.links
        cells = nodes.new("ShaderNodeTexNoise")  # warmer and cooler currents
        cells.inputs["Scale"].default_value = 0.5
        cells.inputs["Detail"].default_value = 2
        warp = nodes.new("ShaderNodeTexNoise")
        warp.inputs["Scale"].default_value = 0.4
        coords = nodes.new("ShaderNodeTexCoord")
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "VECTOR"
        mix.inputs["Factor"].default_value = 0.25
        links.new(coords.outputs["Object"], mix.inputs[4])
        links.new(warp.outputs["Color"], mix.inputs[5])
        links.new(mix.outputs[1], cells.inputs["Vector"])
        level = nodes.new("ShaderNodeMapRange")
        level.inputs[1].default_value = 0.35
        level.inputs[2].default_value = 0.65
        level.inputs[3].default_value = 0.03 if NIGHT else 0.0
        level.inputs[4].default_value = 0.22 if NIGHT else 0.0
        links.new(cells.outputs["Fac"], level.inputs[0])
        links.new(level.outputs[0], pb.inputs["Emission Strength"])
        mesh_object("pools", bm, pool, smooth=False)
    return obj


def lighting():
    if NIGHT:
        world(True)
        sun(0.35, (0.4, 0.6, -0.7), (0.55, 0.6, 1.0), softness=2)  # moonlight
    else:
        world(False)
        sun(3.2, (0.7, -0.25, -0.7), (1.0, 0.88, 0.75))


def shot_scene():
    reset()
    lighting()
    rng = random.Random(7)
    ground(60, pools=True)
    melter(0, 0, rng)
    spots = [(-6.5, 2.5, 0.9, 3.6), (-4.2, 4.6, 0.55, 2.2), (-8.4, -1.0, 0.7, 2.8), (-5.0, -3.6, 0.45, 1.5),
             (5.5, 3.8, 1.1, 4.5), (8.2, 1.0, 0.6, 2.4), (6.6, -2.8, 0.75, 3.0), (3.6, 5.6, 0.4, 1.6),
             (-2.5, 6.4, 0.7, 3.2), (10.2, 4.8, 0.5, 1.9), (-10.5, 4.2, 0.8, 3.4), (1.5, -5.6, 0.35, 1.2),
             (-1.2, -6.0, 0.5, 1.8), (10.6, -3.4, 0.9, 3.8), (-11.0, -4.8, 0.55, 2.0), (3.0, 8.4, 0.9, 3.5)]
    for i, (x, y, r, h) in enumerate(spots):
        colour = CANDLE_COLOURS[i % len(CANDLE_COLOURS)]
        marble = CANDLE_COLOURS[(i + 3) % len(CANDLE_COLOURS)] if i % 4 == 1 else None
        candle(x, y, r, h, colour, rng, lit=NIGHT or i % 3 == 0, marble=marble)
    # tealights scattered like pebbles
    for _ in range(26):
        x, y = rng.uniform(-13, 13), rng.uniform(-8, 9)
        if abs(x) < 2.4 and abs(y) < 2.4:
            continue
        cylinder(0.16, 0.08, (x, y, 0.05), metal((0.8, 0.8, 0.82), 0.35), segments=24)
        cylinder(0.14, 0.081, (x, y, 0.05), wax(IVORY), segments=24)
        if NIGHT:
            flame((x, y, 0.15), 0.18)
    stretch_all()
    factorio_camera(26, (1920, 1080), centre=(0, 1.0))


def stretch_all():
    root = stretched_root()
    for obj in list(bpy.context.scene.objects):
        if obj is not root and obj.parent is None and not obj.name.startswith("sun"):
            obj.parent = root


def shot_melter():
    reset()
    lighting()
    rng = random.Random(3)
    ground(20, pools=False)
    melter(0, 0, rng)
    stretch_all()
    factorio_camera(6, (1200, 1200), centre=(0, 0.8))


def bloom():
    """Flames and glowing wax bleed a soft halo, as candlelight does."""
    scene = bpy.context.scene
    try:
        tree = bpy.data.node_groups.new("compositor", "CompositorNodeTree")
        scene.compositing_node_group = tree
        nodes, links = tree.nodes, tree.links
        layers = nodes.new("CompositorNodeRLayers")
        glare = nodes.new("CompositorNodeGlare")
        out = nodes.new("NodeGroupOutput")
        tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        for name, value in (("Type", "Bloom"), ("Quality", "High"), ("Threshold", 0.9), ("Size", 0.6),
                            ("Strength", 0.6)):
            if name in glare.inputs:
                socket = glare.inputs[name]
                socket.default_value = value
        links.new(layers.outputs["Image"], glare.inputs["Image"])
        links.new(glare.outputs["Image"], out.inputs[0])
    except Exception as error:  # compositor API differs: render without bloom
        print("NO BLOOM", error)


def shot_planet():
    """Wax-O on the star map: a marbled ball of wax with a few molten seas."""
    reset()
    bpy.context.scene.render.film_transparent = True
    sun(4.0, (0.8, 0.5, -0.3), (1.0, 0.9, 0.8))
    world(True)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=128, ring_count=64)
    ball = bpy.context.object
    ball.data.shade_smooth()
    m = wax(IVORY, "planet", scale=0.08, rough=0.35)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    swirl = nodes.new("ShaderNodeTexNoise")
    swirl.inputs["Scale"].default_value = 1.2
    swirl.inputs["Detail"].default_value = 6
    swirl.inputs["Distortion"].default_value = 3
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.32, (*LAVENDER, 1)
    els[1].position, els[1].color = 0.70, (0.95, 0.52, 0.12, 1)
    for pos, col in ((0.42, ROSE), (0.5, IVORY), (0.58, (0.9, 0.85, 0.75)), (0.64, SAGE)):
        e = els.new(pos)
        e.color = (*col, 1)
    links.new(coords.outputs["Object"], swirl.inputs["Vector"])
    links.new(swirl.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    # molten seas glow on the night side
    seas = nodes.new("ShaderNodeMapRange")
    seas.inputs[1].default_value = 0.66
    seas.inputs[2].default_value = 0.72
    seas.inputs[3].default_value = 0.0
    seas.inputs[4].default_value = 1.5
    links.new(swirl.outputs["Fac"], seas.inputs[0])
    b.inputs["Emission Color"].default_value = (1.0, 0.45, 0.1, 1)
    links.new(seas.outputs[0], b.inputs["Emission Strength"])
    ball.data.materials.append(m)
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.3
    obj = link(bpy.data.objects.new("camera", cam))
    obj.location = (0, -10, 0)
    obj.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.scene.camera = obj
    bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = int(1024 * SCALE)


def main():
    {"scene": shot_scene, "melter": shot_melter, "planet": shot_planet}[SHOT]()
    bloom()
    os.makedirs(BUILD, exist_ok=True)
    path = os.path.join(BUILD, SHOT + ("-night" if NIGHT else "") + ".png")
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("WROTE", path)


if __name__ == "__main__":
    main()
