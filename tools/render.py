"""Renders Wax-O's graphics with Blender 5.2 (run through tools/make_graphics.py).

Usage:
  blender --background --factory-startup --python tools/render.py -- [job ...]

Jobs: buildings, rushes, icons, planet (default: all). Writes raw renders to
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
JOBS = [a for a in ARGS if not a.startswith("--")] or ["buildings", "rushes", "icons", "planet"]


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


def icon(name, build):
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
    render(os.path.join(RAW, "icons", name + ".png"), 96)


def job_icons():
    for name, build in ICONS.items():
        icon(name, build)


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
    jobs = {"buildings": job_buildings, "rushes": job_rushes, "icons": job_icons, "planet": job_planet}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
