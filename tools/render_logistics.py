"""Renders Wax-O's wax logistics with Blender 5.2 (run through tools/make_logistics.py).

Usage:
  blender --background --factory-startup --python tools/render_logistics.py -- [job ...] [--tiers soy,...]

Jobs: belts, undergrounds, splitters, inserter, poles, crate, lantern, icons.
Raw renders go to tools/build/raw/logistics/; make_logistics.py assembles
them into Factorio sheets.

Belts: a ribbon of poured wax on wooden rails, one wax per tier. The ribbon
carries chevron-shaped lips of poured wax (the way molten wax sets in
ridges), repeating every half tile; frame k shifts the pattern by k/32 tile
forward, so 16 frames loop exactly (animation_speed_coefficient 32).
Rows follow Factorio's belt sheet: 1-4 straight E W N S, 5-12 curves
(pairs share the same arc: N+E, N+W, S+E, S+W), 13-20 ends (made from the
straight rows by make_logistics.py).
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw", "logistics")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
JOBS = [a for a in ARGS if not a.startswith("--") and "," not in a and a not in ("soy", "ceresin", "beeswax", "carnauba", "paraffin")]
TIERS_ARG = next((ARGS[i + 1] for i, a in enumerate(ARGS) if a == "--tiers"), None)

TIERS = {
    # name: base colour, lip colour, roughness, subsurface scale, extra effect
    "ceresin": dict(base=(0.40, 0.21, 0.06), lip=(0.70, 0.42, 0.14), rough=0.62, sss=0.08, effect="grain"),
    "soy": dict(base=(0.66, 0.58, 0.42), lip=(0.92, 0.86, 0.74), rough=0.45, sss=0.15, effect="frost"),
    "beeswax": dict(base=(0.82, 0.50, 0.10), lip=(1.00, 0.75, 0.30), rough=0.40, sss=0.12, effect="honeycomb"),
    "carnauba": dict(base=(0.48, 0.58, 0.30), lip=(0.70, 0.80, 0.50), rough=0.15, sss=0.06, effect="stripes"),
    "paraffin": dict(base=(0.90, 0.90, 0.88), lip=(1.00, 1.00, 1.00), rough=0.25, sss=0.40, effect="glow"),
}
TIER_LIST = TIERS_ARG.split(",") if TIERS_ARG else list(TIERS)

FRAMES = 16
RIBBON_HALF = 0.38
RAIL_IN, RAIL_OUT, RAIL_TOP = 0.39, 0.48, 0.13


# ---------------------------------------------------------------- scene

def fresh():
    c.reset()
    c.MATS.clear()
    scene = bpy.context.scene
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    c.SCALE = 1.0
    return scene


def render(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def ground_catcher():
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    return ground


def projected(canvas_tiles, px_per_tile=64, sun=2.4):
    """Lights, shadow catcher and Factorio camera for the current models."""
    ground_catcher()
    c.world(False)
    c.sun(sun, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    c.stretch_all()
    c.factorio_camera(canvas_tiles, (int(canvas_tiles * px_per_tile),) * 2, centre=(0, 0))


# ---------------------------------------------------------------- materials

def ribbon_material(tier):
    """Moving wax ribbon. A value node named "belt_offset" (tiles) shifts the pattern."""
    t = TIERS[tier]
    m = bpy.data.materials.new("ribbon-" + tier)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]

    def math_node(op, a=None, bval=None):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, bval)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                links.new(v, n.inputs[i])
        return n.outputs[0]

    def map_range(value, a, bb, c0, c1, smooth=True):
        n = nodes.new("ShaderNodeMapRange")
        if smooth:
            n.interpolation_type = "SMOOTHSTEP"
        links.new(value, n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = a, bb
        n.inputs[3].default_value, n.inputs[4].default_value = c0, c1
        return n.outputs[0]

    uv = nodes.new("ShaderNodeUVMap")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(uv.outputs[0], sep.inputs[0])
    u, v = sep.outputs[0], sep.outputs[1]
    offset = nodes.new("ShaderNodeValue")
    offset.name = "belt_offset"
    offset.outputs[0].default_value = 0.0
    p = math_node("SUBTRACT", u, offset.outputs[0])
    # chevron lips: ph = fract(2p + 0.35|v|), sharp front, long tail
    av = math_node("ABSOLUTE", v)
    ph = math_node("FRACT", math_node("ADD", math_node("MULTIPLY", p, 2.0), math_node("MULTIPLY", av, 0.35)))
    front = map_range(ph, 0.0, 0.10, 0.0, 1.0)
    tail = map_range(ph, 0.10, 0.55, 1.0, 0.0)
    lip = math_node("MULTIPLY", front, tail)
    trough = map_range(ph, 0.80, 1.0, 0.0, 1.0)  # the shadowed hollow just before each lip
    # periodic coordinates for noise: (cos 4πp, sin 4πp, v)
    ang = math_node("MULTIPLY", p, 4 * math.pi)
    comb = nodes.new("ShaderNodeCombineXYZ")
    links.new(math_node("COSINE", ang), comb.inputs[0])
    links.new(math_node("SINE", ang), comb.inputs[1])
    links.new(math_node("MULTIPLY", v, 1.6), comb.inputs[2])
    vec = comb.outputs[0]

    base = nodes.new("ShaderNodeRGB")
    base.outputs[0].default_value = (*t["base"], 1)
    lipc = nodes.new("ShaderNodeRGB")
    lipc.outputs[0].default_value = (*t["lip"], 1)
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    links.new(math_node("MULTIPLY", lip, 0.9), mix.inputs["Factor"])
    links.new(base.outputs[0], mix.inputs[6])
    links.new(lipc.outputs[0], mix.inputs[7])
    shade = nodes.new("ShaderNodeMix")
    shade.data_type = "RGBA"
    links.new(math_node("MULTIPLY", trough, 0.55), shade.inputs["Factor"])
    links.new(mix.outputs[2], shade.inputs[6])
    dim = nodes.new("ShaderNodeRGB")
    dim.outputs[0].default_value = tuple(x * 0.35 for x in t["base"]) + (1,)
    links.new(dim.outputs[0], shade.inputs[7])
    colour = shade.outputs[2]
    height = math_node("SUBTRACT", lip, math_node("MULTIPLY", trough, 0.6))
    rough = t["rough"]

    effect = t["effect"]
    if effect in ("grain", "frost"):
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.0 if effect == "grain" else 1.8
        noise.inputs["Detail"].default_value = 6
        links.new(vec, noise.inputs["Vector"])
        if effect == "grain":
            m2 = nodes.new("ShaderNodeMix")
            m2.data_type = "RGBA"
            links.new(map_range(noise.outputs["Fac"], 0.3, 0.7, 0.0, 0.35, smooth=False), m2.inputs["Factor"])
            links.new(colour, m2.inputs[6])
            dark = nodes.new("ShaderNodeRGB")
            dark.outputs[0].default_value = (0.18, 0.09, 0.03, 1)
            links.new(dark.outputs[0], m2.inputs[7])
            colour = m2.outputs[2]
            height = math_node("ADD", height, math_node("MULTIPLY", noise.outputs["Fac"], 0.3))
        else:  # frosting: white blooms on soy wax
            frost = map_range(noise.outputs["Fac"], 0.55, 0.68, 0.0, 0.8)
            m2 = nodes.new("ShaderNodeMix")
            m2.data_type = "RGBA"
            links.new(frost, m2.inputs["Factor"])
            links.new(colour, m2.inputs[6])
            white = nodes.new("ShaderNodeRGB")
            white.outputs[0].default_value = (0.97, 0.96, 0.93, 1)
            links.new(white.outputs[0], m2.inputs[7])
            colour = m2.outputs[2]
    elif effect == "honeycomb":
        cells = nodes.new("ShaderNodeTexVoronoi")
        cells.feature = "DISTANCE_TO_EDGE"
        cells.inputs["Scale"].default_value = 2.2
        links.new(vec, cells.inputs["Vector"])
        walls = map_range(cells.outputs["Distance"], 0.0, 0.07, 1.0, 0.0)
        m2 = nodes.new("ShaderNodeMix")
        m2.data_type = "RGBA"
        links.new(math_node("MULTIPLY", walls, 0.55), m2.inputs["Factor"])
        links.new(colour, m2.inputs[6])
        dark = nodes.new("ShaderNodeRGB")
        dark.outputs[0].default_value = (0.45, 0.22, 0.03, 1)
        links.new(dark.outputs[0], m2.inputs[7])
        colour = m2.outputs[2]
        height = math_node("ADD", height, math_node("MULTIPLY", walls, 0.8))
    elif effect == "stripes":
        stripes = math_node("SINE", math_node("MULTIPLY", v, 38.0))
        m2 = nodes.new("ShaderNodeMix")
        m2.data_type = "RGBA"
        links.new(map_range(stripes, -1, 1, 0.0, 0.25, smooth=False), m2.inputs["Factor"])
        links.new(colour, m2.inputs[6])
        dark = nodes.new("ShaderNodeRGB")
        dark.outputs[0].default_value = (0.30, 0.40, 0.18, 1)
        links.new(dark.outputs[0], m2.inputs[7])
        colour = m2.outputs[2]
    elif effect == "glow":
        b.inputs["Emission Color"].default_value = (1.0, 0.85, 0.6, 1)
        b.inputs["Emission Strength"].default_value = 0.08

    links.new(colour, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.35)
    b.inputs["Subsurface Scale"].default_value = t["sss"]
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.2
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.05
    links.new(height, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def rail_material():
    m = c.MATS.get("rail")
    if m:
        return m
    m = c.plain((0.20, 0.11, 0.05), 0.55, "rail")
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Coat Weight"].default_value = 0.5  # waxed wood
    b.inputs["Coat Roughness"].default_value = 0.3
    return m


# ---------------------------------------------------------------- belt geometry

def sweep(name, path, profile, mat, steps, uv_scale=1.0):
    """Sweeps `profile` [(lateral, z)] along path(t) -> (point, tangent), t in [0, 1].
    UV: u = t * uv_scale (along), v = lateral / RIBBON_HALF."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    for i in range(steps + 1):
        t = i / steps
        point, tangent = path(t)
        normal = Vector((-tangent.y, tangent.x, 0))
        rings.append([(bm.verts.new(point + normal * lat + Vector((0, 0, z))), t, lat) for lat, z in profile])
    for i in range(steps):
        for j in range(len(profile) - 1):
            a, b_, cc, d = rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]
            face = bm.faces.new((a[0], b_[0], cc[0], d[0]))
            for loop, src in zip(face.loops, (a, b_, cc, d)):
                loop[uv_layer].uv = (src[1] * uv_scale, src[2] / RIBBON_HALF)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    return c.link(bpy.data.objects.new(name, me))


EDGE = {"N": Vector((0, 0.5, 0)), "S": Vector((0, -0.5, 0)), "E": Vector((0.5, 0, 0)), "W": Vector((-0.5, 0, 0))}
CORNER = {"NE": Vector((0.5, 0.5, 0)), "NW": Vector((-0.5, 0.5, 0)), "SE": Vector((0.5, -0.5, 0)), "SW": Vector((-0.5, -0.5, 0))}

# sheet rows 1-12: (entry edge, exit edge, arc centre or None)
ROWS = {
    1: ("W", "E", None), 2: ("E", "W", None), 3: ("S", "N", None), 4: ("N", "S", None),
    5: ("E", "N", "NE"), 6: ("N", "E", "NE"), 7: ("W", "N", "NW"), 8: ("N", "W", "NW"),
    9: ("S", "E", "SE"), 10: ("E", "S", "SE"), 11: ("S", "W", "SW"), 12: ("W", "S", "SW"),
}


def row_path(row):
    entry, exit_, centre = ROWS[row]
    a, b_ = EDGE[entry], EDGE[exit_]
    if centre is None:
        d = (b_ - a).normalized()
        return (lambda t: (a + (b_ - a) * t, d)), 6
    cc = CORNER[centre]
    a0 = math.atan2(a.y - cc.y, a.x - cc.x)
    a1 = math.atan2(b_.y - cc.y, b_.x - cc.x)
    delta = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi

    def path(t):
        ang = a0 + delta * t
        point = cc + Vector((math.cos(ang), math.sin(ang), 0)) * 0.5
        tangent = Vector((-math.sin(ang), math.cos(ang), 0)) * (1 if delta > 0 else -1)
        return point, tangent
    return path, 24


RIBBON_PROFILE = [(-0.38, 0.03), (-0.355, 0.062), (-0.30, 0.072), (-0.15, 0.078), (0.0, 0.080),
                  (0.15, 0.078), (0.30, 0.072), (0.355, 0.062), (0.38, 0.03)]


def rail_profile(side):
    s = side
    return [(s * RAIL_IN, 0.0), (s * RAIL_IN, RAIL_TOP), (s * (RAIL_IN + 0.02), RAIL_TOP + 0.012),
            (s * (RAIL_OUT - 0.02), RAIL_TOP + 0.012), (s * RAIL_OUT, RAIL_TOP), (s * RAIL_OUT, 0.0)]


def belt_piece(row, tier, ribbon):
    path, steps = row_path(row)
    sweep("ribbon", path, RIBBON_PROFILE, ribbon, steps)
    sweep("bed", path, [(-0.40, 0.025), (0.40, 0.025)], c.plain((0.10, 0.06, 0.03), 0.8, "bed"), steps)
    for side in (-1, 1):
        prof = rail_profile(side)
        if side < 0:
            prof = list(reversed(prof))
        sweep(f"rail{side}", path, prof, rail_material(), steps)
    # brass rivets on the rails, every quarter tile
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    for i in range(4):
        t = (i + 0.5) / 4
        point, tangent = path(t)
        normal = Vector((-tangent.y, tangent.x, 0))
        for side in (-1, 1):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.018, segments=12, ring_count=6,
                                                 location=point + normal * side * 0.435 + Vector((0, 0, RAIL_TOP + 0.012)))
            bpy.context.object.data.materials.append(brass)


def job_belts():
    for tier in TIER_LIST:
        for row in ((1, 3, 5, 9) if "--quick" in ARGS else range(1, 13)):
            fresh()
            ribbon = ribbon_material(tier)
            belt_piece(row, tier, ribbon)
            projected(2)
            offset = ribbon.node_tree.nodes["belt_offset"]
            for frame in (range(0, FRAMES, 4) if "--quick" in ARGS else range(FRAMES)):
                offset.outputs[0].default_value = frame / 32
                render(os.path.join(RAW, "belts", tier, f"row{row:02d}", f"f{frame:02d}.png"), 24)


# ---------------------------------------------------------------- undergrounds

def hood(tier, mouth):
    """Underground entrance: a wax arch over the belt, framed by two candle
    holders. Built with the mouth facing +Y, then turned to `mouth` (N E S W)."""
    t = TIERS[tier]
    wax = c.wax(t["base"], "hood-" + tier, scale=t["sss"] * 2)
    lipwax = c.wax(t["lip"], "hoodlip-" + tier, scale=0.04)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    objs_before = set(bpy.context.scene.objects)
    # block on the underground side: y from -0.5 to 0.1
    block = c.box((0.96, 0.62, 0.52), (0, -0.2, 0), wax, bevel=0.08)
    # arched opening facing +Y
    bpy.ops.mesh.primitive_cylinder_add(radius=0.34, depth=0.9, location=(0, -0.05, 0.12), rotation=(math.pi / 2, 0, 0))
    cutter = bpy.context.object
    cut = block.modifiers.new("arch", "BOOLEAN")
    cut.object = cutter
    cut.operation = "DIFFERENCE"
    cutter.hide_render = True
    # dark inside of the tunnel
    c.box((0.62, 0.5, 0.38), (0, -0.2, 0.01), c.plain((0.03, 0.02, 0.02), 0.9, "tunnel"), bevel=0.02)
    # a lip of poured wax over the arch and short runs down the front
    bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.035, location=(0, 0.1, 0.12),
                                     rotation=(math.pi / 2, 0, 0), major_segments=48)
    bpy.context.object.data.materials.append(lipwax)
    bpy.context.object.data.shade_smooth()
    # candle holders on both front corners
    for x in (-0.4, 0.4):
        c.cylinder(0.075, 0.05, (x, 0.08, 0.52), brass, segments=24)
        c.cylinder(0.05, 0.2, (x, 0.08, 0.57), c.wax(c.IVORY, "taper", scale=0.05), segments=24)
        tip = c.wick((x, 0.08, 0.77), 0.05, 0.006, 0.0)
        c.flame(tip, 0.1)
    new = [o for o in bpy.context.scene.objects if o not in objs_before and o.parent is None]
    pivot = bpy.data.objects.new("pivot", None)
    c.link(pivot)
    for o in new:
        o.parent = pivot
    pivot.rotation_euler = (0, 0, {"N": 0, "W": math.pi / 2, "S": math.pi, "E": -math.pi / 2}[mouth])


def job_undergrounds():
    for tier in TIER_LIST:
        for mouth in "NESW":
            fresh()
            hood(tier, mouth)
            projected(3)
            render(os.path.join(RAW, "undergrounds", tier, f"mouth-{mouth}.png"), 96)


# ---------------------------------------------------------------- splitters

def splitter_model(tier, direction):
    """A sculpted wax block across both belts, a candle burning on top."""
    t = TIERS[tier]
    wax = c.wax(t["base"], "split-" + tier, scale=t["sss"] * 2)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    objs_before = set(bpy.context.scene.objects)
    c.box((1.8, 0.42, 0.36), (0, 0, 0), wax, bevel=0.1)
    c.box((1.5, 0.3, 0.12), (0, 0, 0.36), c.wax(t["lip"], "split-lip-" + tier, scale=0.05), bevel=0.05)
    # carved grooves over each belt
    for x in (-0.5, 0.5):
        c.box((0.5, 0.44, 0.06), (x, 0, 0.22), c.plain((0.08, 0.05, 0.03), 0.8, "groove"), bevel=0.02)
    c.cylinder(0.09, 0.06, (0, 0, 0.48), brass, segments=24)
    c.cylinder(0.06, 0.26, (0, 0, 0.54), c.wax(c.IVORY, "taper", scale=0.05), segments=24)
    tip = c.wick((0, 0, 0.8), 0.06, 0.007, 0.0)
    c.flame(tip, 0.12)
    new = [o for o in bpy.context.scene.objects if o not in objs_before and o.parent is None]
    pivot = bpy.data.objects.new("pivot", None)
    c.link(pivot)
    for o in new:
        o.parent = pivot
    # belts run along +Y for north: the block lies across X
    pivot.rotation_euler = (0, 0, 0 if direction in "NS" else math.pi / 2)


def job_splitters():
    for tier in TIER_LIST:
        for direction in "NESW":
            fresh()
            splitter_model(tier, direction)
            projected(3)
            render(os.path.join(RAW, "splitters", tier, f"{direction}.png"), 96)


# ---------------------------------------------------------------- inserter

def job_inserter():
    """Platform (4 directions, projected) and the arm parts, seen from straight
    above (the game turns them): a brass rod sleeved in wax, a snuffer as hand."""
    def brass_mat():
        return c.metal((0.95, 0.75, 0.40), 0.3)
    for i, d in enumerate("NESW"):
        fresh()
        brass = brass_mat()
        c.cylinder(0.33, 0.1, (0, 0, 0), c.wax(c.IVORY, "plat", scale=0.1), segments=48, bevel=0.03)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.3, minor_radius=0.025, location=(0, 0, 0.1), major_segments=48)
        bpy.context.object.data.materials.append(brass)
        ang = {"N": math.pi / 2, "E": 0, "S": -math.pi / 2, "W": math.pi}[d]
        c.box((0.1, 0.1, 0.05), (0.22 * math.cos(ang), 0.22 * math.sin(ang), 0.1), brass, bevel=0.02)
        projected(2)
        render(os.path.join(RAW, "inserter", f"platform-{d}.png"), 64)

    def top_camera(width_tiles, px):
        cam = bpy.data.cameras.new("camera")
        cam.type = "ORTHO"
        cam.ortho_scale = width_tiles
        obj = c.link(bpy.data.objects.new("camera", cam))
        obj.location = (0, 0, 10)
        scene = bpy.context.scene
        scene.camera = obj
        scene.render.resolution_x, scene.render.resolution_y = int(width_tiles * px), int(width_tiles * px)

    # arm: along +Y, 2 tiles long canvas
    fresh()
    brass = brass_mat()
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=1.0, location=(0, 0, 0.0), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(brass)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.6, location=(0, 0, 0.0), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(c.wax(c.ROSE, "sleeve", scale=0.05))
    c.world(False)
    c.sun(3.0, (0.6, -0.3, -0.75), (1.0, 0.92, 0.82))
    top_camera(2.2, 64)
    render(os.path.join(RAW, "inserter", "hand-base.png"), 48)
    for state, tilt in (("open", 0.0), ("closed", 0.6)):
        fresh()
        brass = brass_mat()
        bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.5, location=(0, -0.3, 0), rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(brass)
        bpy.ops.mesh.primitive_cone_add(radius1=0.13, radius2=0.03, depth=0.22, location=(0, 0.02, 0),
                                        rotation=(math.pi / 2 + tilt, 0, 0))
        bpy.context.object.data.materials.append(brass)
        c.world(False)
        c.sun(3.0, (0.6, -0.3, -0.75), (1.0, 0.92, 0.82))
        top_camera(2.6, 64)
        render(os.path.join(RAW, "inserter", f"hand-{state}.png"), 48)


# ---------------------------------------------------------------- poles, crate, lantern

# The crate's depth and height scales: its top edge lands about 0.65 tile
# above the tile centre, close to the vanilla wooden chest (0.57).
CRATE_DEPTH, CRATE_HEIGHT = 0.8, 0.45


def candelabra(arms, height, yaw):
    """Wax column on a brass foot, arms with candles; the wires leave from the arms."""
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    wax = c.wax(c.IVORY, "column", scale=0.15)
    c.cylinder(0.2, 0.1, (0, 0, 0), brass, segments=32)
    c.cylinder(0.1, height, (0, 0, 0.1), wax, segments=32, r_top=0.08)
    c.cylinder(0.13, 0.06, (0, 0, height + 0.08), brass, segments=32)
    top = height + 0.13
    c.cylinder(0.055, 0.32, (0, 0, top), c.wax(c.IVORY, "taper", scale=0.05), segments=16)
    c.flame(c.wick((0, 0, top + 0.3), 0.04, 0.005, 0.0), 0.09)
    for i in range(arms):
        a = yaw + i * 2 * math.pi / arms
        end = Vector((0.38 * math.cos(a), 0.38 * math.sin(a), top - 0.1))
        start = Vector((0, 0, top - 0.18))
        d = end - start
        bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=d.length, location=(start + end) / 2)
        o = bpy.context.object
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        o.data.materials.append(brass)
        c.cylinder(0.05, 0.03, (end.x, end.y, end.z), brass, segments=16)
        c.cylinder(0.045, 0.2, (end.x, end.y, end.z + 0.03), c.wax(c.ROSE, "arm-taper", scale=0.05), segments=16)
        c.flame(c.wick((end.x, end.y, end.z + 0.23), 0.03, 0.005, 0.0), 0.09)


def job_poles():
    for name, arms, height in (("candelabra-pole", 2, 1.9), ("great-candelabra", 4, 2.6)):
        for i, yaw in enumerate((0, math.pi / 4, math.pi / 2, 3 * math.pi / 4)):
            scene = fresh()
            candelabra(arms, height, yaw)
            projected(7)
            ground = scene.objects["ground"]
            models = [o for o in scene.objects if o.type in ("MESH", "CURVE") and o is not ground]
            ground.hide_render = True
            render(os.path.join(RAW, "poles", name, f"dir{i}.png"), 64)
            ground.hide_render = False
            for o in models:
                o.visible_camera = False
            render(os.path.join(RAW, "poles", name, f"dir{i}-shadow.png"), 32)


def squat(depth, height):
    """Scales the models built so far: the game draws a building's height above
    its footprint, so a box as deep and tall as a real crate sticks out of its
    tile at the back. A shallower, lower crate keeps its top over its own tile,
    as the vanilla chests do."""
    root = c.link(bpy.data.objects.new("squat", None))
    for obj in list(bpy.context.scene.objects):
        if obj is not root and obj.parent is None and obj.type not in ("LIGHT", "CAMERA"):
            obj.parent = root
    root.scale = (1, depth, height)


def job_crate():
    fresh()
    wood = c.plain((0.42, 0.25, 0.12), 0.75, "crate-wood")
    dark = c.plain((0.25, 0.14, 0.06), 0.8, "crate-dark")
    c.box((0.86, 0.86, 0.66), (0, 0, 0), wood, bevel=0.03)
    for z in (0.08, 0.58):
        c.box((0.9, 0.9, 0.06), (0, 0, z - 0.03), dark, bevel=0.01)
    seal = c.wax((0.70, 0.08, 0.08), "seal", scale=0.03, rough=0.3)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.03, location=(0, -0.44, 0.38), rotation=(math.pi / 2, 0, 0))
    bpy.context.object.data.materials.append(seal)
    c.cylinder(0.11, 0.025, (0, 0, 0.66), seal, segments=32)
    c.box((0.04, 0.9, 0.012), (0, 0, 0.66), c.plain((0.85, 0.75, 0.55), 0.8, "string"), bevel=0)
    squat(CRATE_DEPTH, CRATE_HEIGHT)
    projected(2)
    render(os.path.join(RAW, "crate", "crate.png"), 96)


def job_lantern():
    for state in ("off", "on"):
        fresh()
        brass = c.metal((0.95, 0.75, 0.40), 0.28)
        c.cylinder(0.2, 0.06, (0, 0, 0), brass, segments=32)
        c.cylinder(0.17, 0.42, (0, 0, 0.06), c.glass(), segments=32)
        c.cylinder(0.2, 0.05, (0, 0, 0.48), brass, segments=32, r_top=0.08)
        bpy.ops.mesh.primitive_torus_add(major_radius=0.07, minor_radius=0.015, location=(0, 0, 0.6), rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(brass)
        c.cylinder(0.07, 0.2, (0, 0, 0.06), c.wax(c.IVORY, "lantern-candle", scale=0.05), segments=24)
        if state == "on":
            c.flame(c.wick((0, 0, 0.26), 0.04, 0.005, 0.0), 0.1)
        projected(2)
        render(os.path.join(RAW, "lantern", f"{state}.png"), 96)


# ---------------------------------------------------------------- icons

def icon_render(name, build):
    scene = fresh()
    build()
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE") and not o.hide_render
           for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * 2.1
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(25), math.radians(40)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(os.path.join(RAW, "icons", name + ".png"), 96)


def pipe_model(to_ground=False):
    copper = c.metal((0.95, 0.52, 0.32), 0.25)
    carnauba = c.wax((0.55, 0.62, 0.35), "pipe-wax", scale=0.05, rough=0.2)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=1.0, location=(0, 0, 0.25), rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(carnauba)
    bpy.context.object.data.shade_smooth()
    for x in (-0.45, 0.45):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.23, depth=0.1, location=(x, 0, 0.25), rotation=(0, math.pi / 2, 0))
        bpy.context.object.data.materials.append(copper)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.42, location=(0, 0, 0.25), rotation=(0, 0, 0))
    bpy.context.object.data.materials.append(c.glass())
    if to_ground:
        c.box((0.3, 0.6, 0.3), (0.5, 0, 0), c.wax(c.IVORY, "ptg", scale=0.1), bevel=0.05)


def icons():
    out = {}
    for tier in TIERS:
        def belt(tier=tier):
            ribbon = ribbon_material(tier)
            belt_piece(1, tier, ribbon)
            ribbon.node_tree.nodes["belt_offset"].outputs[0].default_value = 0.1
        out[f"wax-o-{tier}-belt"] = belt
        out[f"wax-o-{tier}-belt-underground"] = (lambda tier=tier: hood(tier, "S"))
        out[f"wax-o-{tier}-belt-splitter"] = (lambda tier=tier: splitter_model(tier, "N"))
    out["wax-o-wax-pipe"] = pipe_model
    out["wax-o-wax-pipe-to-ground"] = lambda: pipe_model(True)
    out["wax-o-candelabra-pole"] = lambda: candelabra(2, 1.9, 0)
    out["wax-o-great-candelabra"] = lambda: candelabra(4, 2.6, math.pi / 4)
    out["wax-o-candle-lantern"] = lambda: (job_lantern_icon())
    return out


def job_lantern_icon():
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    c.cylinder(0.2, 0.06, (0, 0, 0), brass, segments=32)
    c.cylinder(0.17, 0.42, (0, 0, 0.06), c.glass(), segments=32)
    c.cylinder(0.2, 0.05, (0, 0, 0.48), brass, segments=32, r_top=0.08)
    c.cylinder(0.07, 0.2, (0, 0, 0.06), c.wax(c.IVORY, "lantern-candle", scale=0.05), segments=24)
    c.flame(c.wick((0, 0, 0.26), 0.04, 0.005, 0.0), 0.1)


def job_icons():
    for name, build in icons().items():
        icon_render(name, build)


def main():
    jobs = {"belts": job_belts, "undergrounds": job_undergrounds, "splitters": job_splitters,
            "inserter": job_inserter, "poles": job_poles, "crate": job_crate, "lantern": job_lantern,
            "icons": job_icons}
    for job in JOBS or list(jobs):
        jobs[job]()
    print("RENDERED", ", ".join(JOBS or list(jobs)), "tiers", ",".join(TIER_LIST))


main()
