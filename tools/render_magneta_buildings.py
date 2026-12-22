"""Renders Magneta's buildings and the two Duo Relays with Blender 5.2.

Usage (normally through tools/make_magneta_buildings.py):
  blender --background --factory-startup --python tools/render_magneta_buildings.py -- \
      [sprites] [icons] [beauty] [--only name...] [--fast]

Raw renders go to tools/build/raw/magneta_buildings/<name>/:
  color.png, shadow.png, glow.png         static Factorio-projection passes (frame 0)
  color-NN.png                            full-building frames (machines with moving parts)
  glow-NN.png                             glow frames (arcs, molten metal, pulsing lights)
and tools/build/raw/magneta_buildings/icons/<name>.png, .../beauty/<name>.png.

Each building is `build(rng, t, spark)`: `t` in [0, 1) is the animation phase
(loops seamlessly), `rng` is reseeded identically every frame (static parts do
not move), `spark` is reseeded per frame (arcs crackle). Objects made inside
`with only_glow():` exist only in the glow passes (arcs, aurora curtains).
Shapes and wax materials come from concept.py; pass and icon code follows
tools/render_workshop.py (copied: render scripts render when imported).
"""

import contextlib
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "magneta_buildings")
PX_PER_TILE = 64
FRAMES = 16
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAST = "--fast" in ARGS
ONLY = None
if "--only" in ARGS:
    ONLY = set(a for a in ARGS[ARGS.index("--only") + 1:] if not a.startswith("--"))
JOBS = [a for a in ARGS if a in ("sprites", "icons", "beauty")] or ["sprites", "icons", "beauty"]

# glowing materials: drawn in the glow passes, dimmed in the colour pass
GLOW_PREFIXES = ("glow-", "arc-", "molten", "hot-", "lamp-", "aurora", "flame")
EMISSIVE = []  # (socket, full strength): scaled by set_glow()
COLOUR_GLOW = 0.5

VIOLET = (0.62, 0.22, 1.0)
GREEN = (0.22, 1.0, 0.55)
COPPER = (0.97, 0.56, 0.36)


def samples(n):
    return max(8, n // 4) if FAST else n


# ---------------------------------------------------------------- scene helpers

def render(path, n):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples(n)
    scene.cycles.seed = 7
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def fresh():
    c.reset()
    c.MATS.clear()
    EMISSIVE.clear()
    scene = bpy.context.scene
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    return scene


def set_glow(level):
    for socket, full in EMISSIVE:
        socket.default_value = full * level


@contextlib.contextmanager
def only_glow():
    before = set(bpy.data.objects)
    yield
    for obj in set(bpy.data.objects) - before:
        obj["only_glow"] = True


def obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def sphere(radius, loc, mat, scale=(1, 1, 1), segments=32, rings=16, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=segments, ring_count=rings,
                                         rotation=rotation)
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
    """A cylinder centred on `loc` along its local z, then rotated (object coords stay local)."""
    o = c.cylinder(r, h, (0, 0, -h / 2), mat, segments=segments, r_top=r_top, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def box_at(size, loc, mat, rotation=(0, 0, 0), bevel=0.02):
    """A box centred on `loc` (concept.box stands on its loc)."""
    o = c.box(size, (0, 0, -size[2] / 2), mat, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def prism(r, h, loc, mat, sides=6, rot=0.0, bevel=0.01):
    """A flat-shaded prism standing on `loc` (basalt columns, bolts)."""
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


def pivot(centre):
    """An empty to rotate parts around `centre`; parent with attach()."""
    e = c.link(bpy.data.objects.new("pivot", None))
    e.location = centre
    return e


def attach(objs, p):
    inv = Matrix.Translation(p.location).inverted()
    for o in objs:
        o.parent = p
        o.matrix_parent_inverse = inv


@contextlib.contextmanager
def collect(into):
    before = set(bpy.data.objects)
    yield
    into.extend(o for o in set(bpy.data.objects) - before if o.type != "LIGHT")


def light(loc, energy, colour, radius=0.1):
    return c.point(loc, energy, colour, radius)


# ---------------------------------------------------------------- materials

def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    c.MATS[name] = m
    return m, nodes, links, nodes["Principled BSDF"]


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


def brass():
    return c.metal((0.95, 0.75, 0.40), 0.25, "brass")


def winding(name, axis="z", count=60.0, colour=COPPER):
    """Polished copper wire wound in tight turns. axis 'z'/'x'/'y': turns stacked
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


def speckled(name, colour, metal_fleck=0.7, rough=0.7, scale=220):
    """Granular stuff (black sand, magnetite): metallic glints in a matte bed."""
    if cached(name):
        return cached(name)
    m, nodes, links, b = new_mat(name)
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 1
    mr = nodes.new("ShaderNodeMapRange")
    mr.inputs[1].default_value = 0.55
    mr.inputs[2].default_value = 0.62
    mr.inputs[4].default_value = metal_fleck
    links.new(n.outputs["Fac"], mr.inputs[0])
    links.new(mr.outputs[0], b.inputs["Metallic"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    links.new(n.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def black_sand():
    return speckled("black-sand", (0.035, 0.034, 0.038))


def magnetite():
    return speckled("magnetite", (0.07, 0.07, 0.075), 0.9, 0.38, 120)


def monazite():
    return speckled("monazite", (0.62, 0.45, 0.26), 0.2, 0.85)


def rubber():
    return c.plain((0.015, 0.015, 0.016), 0.45, "rubber")


def refractory():
    return c.plain((0.52, 0.47, 0.42), 0.95, "refractory")


def emissive(name, colour, strength, alpha=1.0):
    """Pure light (arcs, lamps, aurora). `alpha` < 1: a see-through halo."""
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


def molten(name, phase, strength=2.2):
    """Molten iron: yellow-white currents under a darker orange skin; `phase`
    slides the noise on a circle so frames loop."""
    m, nodes, links, b = new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Location"].default_value = (0.25 * math.cos(2 * math.pi * phase),
                                                0.25 * math.sin(2 * math.pi * phase), 0)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 7
    n.inputs["Detail"].default_value = 6
    n.inputs["Distortion"].default_value = 1.5
    links.new(mapping.outputs[0], n.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.35, (0.9, 0.18, 0.02, 1)
    els[1].position, els[1].color = 0.7, (1.0, 0.85, 0.45, 1)
    e = els.new(0.52)
    e.color = (1.0, 0.45, 0.06, 1)
    links.new(n.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Emission Color"])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    b.inputs["Roughness"].default_value = 0.2
    return m


def ferrofluid():
    if cached("ferrofluid"):
        return cached("ferrofluid")
    m, nodes, links, b = new_mat("ferrofluid")
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
    b.inputs["Metallic"].default_value = 0.55
    b.inputs["Roughness"].default_value = 0.035
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.01
    return m


def aurora_mat(name, phase):
    """A curtain of aurora: green at the hem, violet higher up, fading at the
    top and the ends; folds slide with `phase`."""
    m, nodes, links, b = new_mat(name)
    nodes.remove(b)
    out = nodes["Material Output"]
    uv = nodes.new("ShaderNodeUVMap")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(uv.outputs[0], sep.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*GREEN, 1)
    els[1].position, els[1].color = 0.75, (*VIOLET, 1)
    links.new(sep.outputs["Y"], ramp.inputs[0])
    # rays: vertical streaks along the curtain
    rays = nodes.new("ShaderNodeTexWave")
    rays.wave_type = "BANDS"
    rays.inputs["Scale"].default_value = 5
    rays.inputs["Distortion"].default_value = 7
    rays.inputs["Detail"].default_value = 3
    rays.inputs["Phase Offset"].default_value = 2 * math.pi * phase
    links.new(uv.outputs[0], rays.inputs["Vector"])
    # alpha: rise fast at the hem, fade to the top and at both ends
    hem = nodes.new("ShaderNodeMapRange")
    hem.inputs[1].default_value = 0.0
    hem.inputs[2].default_value = 0.12
    links.new(sep.outputs["Y"], hem.inputs[0])
    top = nodes.new("ShaderNodeMapRange")
    top.inputs[1].default_value = 1.0
    top.inputs[2].default_value = 0.2
    links.new(sep.outputs["Y"], top.inputs[0])
    ends = nodes.new("ShaderNodeMath")
    ends.operation = "PINGPONG"
    ends.inputs[1].default_value = 0.5
    links.new(sep.outputs["X"], ends.inputs[0])
    endr = nodes.new("ShaderNodeMapRange")
    endr.inputs[1].default_value = 0.0
    endr.inputs[2].default_value = 0.25
    links.new(ends.outputs[0], endr.inputs[0])
    a1 = nodes.new("ShaderNodeMath")
    a1.operation = "MULTIPLY"
    links.new(hem.outputs[0], a1.inputs[0])
    links.new(top.outputs[0], a1.inputs[1])
    a2 = nodes.new("ShaderNodeMath")
    a2.operation = "MULTIPLY"
    links.new(a1.outputs[0], a2.inputs[0])
    links.new(endr.outputs[0], a2.inputs[1])
    a3 = nodes.new("ShaderNodeMath")
    a3.operation = "MULTIPLY"
    links.new(a2.outputs[0], a3.inputs[0])
    links.new(rays.outputs["Fac"], a3.inputs[1])
    a4 = nodes.new("ShaderNodeMath")
    a4.operation = "MULTIPLY"
    a4.inputs[1].default_value = 0.85
    links.new(a3.outputs[0], a4.inputs[0])
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.2
    EMISSIVE.append((emit.inputs["Strength"], 1.2))
    links.new(ramp.outputs[0], emit.inputs["Color"])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(a4.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(emit.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    m.use_transparent_shadow = True
    return m


# ---------------------------------------------------------------- shared pieces

def arc(a, b, spark, colour="violet", jag=0.12, segs=14, thickness=0.011, branches=1):
    """A jagged electric arc from a to b (glow only), with a soft halo."""
    tint = VIOLET if colour == "violet" else GREEN
    core = emissive(f"arc-{colour}-core", tuple(0.55 + 0.45 * v for v in tint), 8)
    halo = emissive(f"arc-{colour}-halo", tint, 1.4, alpha=0.35)
    a, b = Vector(a), Vector(b)
    d = b - a
    p1 = d.orthogonal().normalized()
    p2 = d.cross(p1).normalized()
    pts = []
    for i in range(segs + 1):
        s = i / segs
        env = math.sin(math.pi * s) ** 0.7
        off = (p1 * spark.uniform(-1, 1) + p2 * spark.uniform(-1, 1)) * jag * env * d.length
        pts.append(tuple(a + d * s + off))
    with only_glow():
        curve_path(pts, thickness, core, "arc", smooth=False)
        curve_path(pts, thickness * 3.5, halo, "arc-halo", smooth=False)
        for _ in range(branches):
            k = spark.randint(3, segs - 3)
            start = Vector(pts[k])
            direction = (d.normalized() * 0.5 + p1 * spark.uniform(-1, 1) + p2 * spark.uniform(-1, 1)).normalized()
            length = d.length * spark.uniform(0.15, 0.3)
            bpts = [tuple(start)]
            for j in range(1, 5):
                q = start + direction * length * j / 4 + (p1 * spark.uniform(-1, 1) + p2 * spark.uniform(-1, 1)) * 0.03
                bpts.append(tuple(q))
            curve_path(bpts, thickness * 0.6, core, "arc-branch", smooth=False)


def aurora(points, height, phase, name="aurora", fold=0.12):
    """A small aurora curtain hanging along `points` (glow only)."""
    n = 64
    path = curve_points(points, n)
    verts, faces, uvs = [], [], []
    rows = 6
    for i, p in enumerate(path):
        u = i / (len(path) - 1)
        sway = fold * math.sin(2 * math.pi * (u * 2.5 + phase))
        for r in range(rows + 1):
            v = r / rows
            verts.append((p.x + sway * 0.4, p.y + sway, p.z + v * height))
    for i in range(len(path) - 1):
        for r in range(rows):
            a = i * (rows + 1) + r
            faces.append((a, a + rows + 1, a + rows + 2, a + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new()
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            i, r = divmod(vi, rows + 1)
            uv.data[li].uv = (i / (len(path) - 1), r / rows)
    me.materials.append(aurora_mat(name + "-mat", phase))
    with only_glow():
        obj = c.link(bpy.data.objects.new(name, me))
        obj.visible_shadow = False
    return obj


def curve_points(points, n):
    """Catmull-Rom resample of a polyline into n points."""
    pts = [Vector(p) for p in points]
    pts = [pts[0]] + pts + [pts[-1]]
    out = []
    segs = len(pts) - 3
    for k in range(n):
        s = k / (n - 1) * segs
        i = min(int(s), segs - 1)
        t = s - i
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t * t * t))
    return out


def basalt_plinth(side, rng, h=0.26, step=0.16):
    """Packed basalt organ-pipe columns, cut flat on top, ragged edges."""
    mat = basalt()
    r = step * 0.58
    rows = int(side / (step * 0.866)) + 1
    for j in range(rows):
        y = -side / 2 + step * 0.5 + j * step * 0.866
        off = (j % 2) * step / 2
        x = -side / 2 + step * 0.5 + off
        while x < side / 2 - step * 0.3:
            edge = min(side / 2 - abs(x), side / 2 - abs(y))
            hh = h + rng.uniform(-0.015, 0.015) if edge > step else h * rng.uniform(0.55, 0.95)
            prism(r, hh, (x, y, 0), mat, rot=math.pi / 6 + rng.uniform(-0.05, 0.05), bevel=0.012)
            x += step
    return h


def iron_plinth(side, h=0.22, rng=None):
    c.box((side, side, h), (0, 0, 0), iron(), bevel=0.05)
    bolts(side, h)
    return h


def bolts(side, h, spacing=0.36, inset=0.09):
    n = int((side - 2 * inset) / spacing) + 1
    for i in range(n):
        s = -side / 2 + inset + i * (side - 2 * inset) / max(1, n - 1)
        for (x, y) in ((s, -side / 2 + inset), (s, side / 2 - inset), (-side / 2 + inset, s), (side / 2 - inset, s)):
            prism(0.025, 0.025, (x, y, h), steel(), bevel=0.004)


def insulator(x, y, z, rings=5, r=0.09, mat=None):
    """A stack of black glass insulator discs with a copper terminal."""
    mat = mat or black_glass()
    rod((x, y, z), (x, y, z + rings * 0.07 + 0.02), r * 0.45, mat)
    for k in range(rings):
        cyl_at(r, 0.025, (x, y, z + 0.04 + k * 0.07), mat, segments=32, bevel=0.008)
    top = z + rings * 0.07 + 0.02
    sphere(r * 0.55, (x, y, top + 0.03), copper())
    return Vector((x, y, top + 0.05))


def tub(r_in, r_out, z0, z1, inner, outer):
    """An open-topped round wall (basin rim): outer and inner skins and a lip."""
    for r, mat in ((r_out, outer), (r_in, inner)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=128, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, (z0 + z1) / 2))
        c.mesh_object("tub", bm, mat)
    torus((r_in + r_out) / 2, (r_out - r_in) / 2, (0, 0, z1), outer, segments=128, minor_segments=12)


def cable(points, r=0.035):
    return curve_path(points, r, rubber(), "cable")


def pipe_stub(fx, fy, direction, z=0.32):
    """Copper pipe + iron flange at a Factorio fluid connection (+y south)."""
    dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[direction]
    x, y = fx, -fy
    edge = Vector((x + dx * 0.5, y + dy * 0.5, z))
    inner = Vector((x - dx * 0.15, y - dy * 0.15, z))
    rod(inner, edge, 0.11, copper())
    rod(edge - Vector((dx, dy, 0)) * 0.07, edge, 0.155, iron())


def gauge(x, y, z, facing=(0, -1), colour=GREEN, r=0.07):
    """A round dial with a lit face."""
    rot = (math.pi / 2, 0, math.atan2(facing[0], -facing[1]))
    cyl_at(r * 1.25, 0.04, (x, y, z), brass(), rotation=rot, segments=32)
    cyl_at(r, 0.045, (x + facing[0] * 0.005, y + facing[1] * 0.005, z), lamp("lamp-" + str(colour), colour, 2.0),
           rotation=rot, segments=32)


def control_panel(x, y, z, w, h, colours=(GREEN, VIOLET, GREEN)):
    """Black glass panel in an iron frame, lit buttons."""
    box_at((w + 0.06, 0.08, h + 0.06), (x, y, z), iron())
    box_at((w, 0.09, h), (x, y - 0.002, z), black_glass(), bevel=0.01)
    n = len(colours)
    for i, col in enumerate(colours):
        cx = x - w / 2 + w * (i + 0.5) / n
        sphere(0.028, (cx, y - 0.05, z - h * 0.2), lamp("lamp-" + str(col), col))
    gauge(x, y - 0.05, z + h * 0.18, r=min(w, h) * 0.18)


# ---------------------------------------------------------------- the buildings

def field_coil(rng, t, spark):
    """Bobine de champ (3x3): a great wound copper toroid in iron clamps over a
    basalt plinth; a black lodestone spindle stands in its eye. The planet's
    field threads the toroid; aurora light plays in it when it works."""
    h = basalt_plinth(2.8, rng)
    # iron cradle: four splayed feet holding the ring
    R, r, zc = 0.95, 0.27, h + 0.78
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        foot = Vector((1.18 * math.cos(a), 1.18 * math.sin(a), h))
        under = Vector((R * math.cos(a), R * math.sin(a), zc - r * 0.9))
        prism(0.13, 0.08, (foot.x, foot.y, h), iron(), sides=8, bevel=0.01)
        rod(foot + Vector((0, 0, 0.05)), under, 0.065, iron())
        rod(foot + Vector((0, 0, 0.05)), under * 0.85 + Vector((0, 0, zc * 0.15 - 0.15)), 0.03, steel())
    # the toroid: copper windings, iron clamp bands, black glass spacers
    torus(R, r, (0, 0, zc), winding("toroid-wire", "angle", 64), segments=128, minor_segments=32)
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        torus(r * 1.08, 0.035, (R * math.cos(a), R * math.sin(a), zc), iron(),
              rotation=(math.pi / 2, 0, a + math.pi / 2), segments=48, minor_segments=8)
    torus(R, 0.05, (0, 0, zc + r + 0.01), steel(), segments=96)  # top binding strap
    # lodestone spindle in the eye: black glass, faceted, violet seams
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.24, radius2=0.04, depth=1.55)
    for v in bm.verts:
        v.co.x += rng.uniform(-0.02, 0.02)
        v.co.y += rng.uniform(-0.02, 0.02)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h + 0.775))
    spindle = c.mesh_object("spindle", bm, black_glass(), smooth=False)
    seam = emissive("glow-violet-seam", VIOLET, 1.6)
    for k in range(3):
        a = k * 2.1 + 0.3
        rod((0.2 * math.cos(a), 0.2 * math.sin(a), h + 0.12), (0.06 * math.cos(a), 0.06 * math.sin(a), h + 1.35),
            0.009, seam, segments=6)
    cyl_at(0.36, 0.1, (0, 0, h + 0.05), iron(), segments=8)
    # terminals and bus bars at the front corners, glowing taps
    for sx in (-1, 1):
        x, y = sx * 1.12, -1.12
        tip = insulator(x, y, h, rings=4)
        curve_path([tuple(tip), (sx * 1.0, -0.95, zc - 0.1), (sx * R * 0.72, -R * 0.72, zc)], 0.03, copper(), "bus")
    # control post at the back right
    box_at((0.28, 0.2, 0.5), (1.1, 1.05, h + 0.25), iron())
    sphere(0.06, (1.1, 0.94, h + 0.42), lamp("lamp-green", GREEN))
    sphere(0.045, (1.1, 0.94, h + 0.3), lamp("lamp-violet", VIOLET))
    light((0, 0, zc + 0.6), 25, VIOLET, 0.4)
    # working: aurora curtain through the ring, arcs from the spindle to the windings
    ph = t
    aurora([(-1.25, 0.15, zc + 0.15), (-0.5, -0.25, zc + 0.35), (0.3, 0.2, zc + 0.3), (1.25, -0.1, zc + 0.15)],
           0.95, ph, "aurora-a")
    aurora([(-1.0, 0.6, zc + 0.5), (0.0, 0.85, zc + 0.75), (1.0, 0.5, zc + 0.5)], 0.7, ph + 0.37, "aurora-b",
           fold=0.08)
    for k in range(3):
        a = spark.uniform(0, 2 * math.pi)
        zz = h + spark.uniform(0.5, 1.2)
        rad = 0.24 * (1 - (zz - h) / 1.55) + 0.02
        arc((rad * math.cos(a), rad * math.sin(a), zz),
            ((R - r * 0.9) * math.cos(a + 0.3), (R - r * 0.9) * math.sin(a + 0.3), zc + spark.uniform(-0.12, 0.12)),
            spark, "violet" if k % 2 == 0 else "green", branches=1)
    return spindle


def lodestone_spindle(x, y, z, r, h, rng, seams=4):
    """A faceted black glass lodestone on an iron foot, violet seams."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=r, radius2=r * 0.18, depth=h)
    for v in bm.verts:
        v.co.x += rng.uniform(-0.02, 0.02)
        v.co.y += rng.uniform(-0.02, 0.02)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(x, y, z + h / 2))
    c.mesh_object("spindle", bm, black_glass(), smooth=False)
    seam = emissive("glow-violet-seam", VIOLET, 1.6)
    for k in range(seams):
        a = 2 * math.pi * k / seams + 0.3
        rod((x + r * 0.85 * math.cos(a), y + r * 0.85 * math.sin(a), z + 0.12),
            (x + r * 0.25 * math.cos(a), y + r * 0.25 * math.sin(a), z + h * 0.9), 0.013, seam, segments=6)
    cyl_at(r * 1.5, 0.1, (x, y, z + 0.05), iron(), segments=8)


def big_field_coil(rng, t, spark):
    """Grande bobine de champ (5x5): four wound toroids in a clover, tied by
    copper bars to one tall lodestone; arcs run from it to every coil. The
    whole model stays inside the selection box (back edge + height <= 2.5)."""
    before = set(bpy.data.objects)
    h = basalt_plinth(4.66, rng, step=0.2)
    for o in set(bpy.data.objects) - before:
        o.location.y -= 0.12  # the plinth's own height must fit too
    cy, zc, R, r = -0.55, 0.9, 0.73, 0.22
    corners = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
    for sx, sy in corners:
        x, y = sx * 1.22, cy + sy * 0.98
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            foot = Vector((x + 0.8 * math.cos(a), y + 0.8 * math.sin(a), h))
            prism(0.11, 0.08, tuple(foot), iron(), sides=8)
            rod(foot + Vector((0, 0, 0.05)), (x + R * math.cos(a), y + R * math.sin(a), zc - r * 0.9), 0.055, iron())
        torus(R, r, (x, y, zc), winding("clover-wire", "angle", 52), segments=160, minor_segments=32)
        for k in range(6):
            a = (k + 0.5) * math.pi / 3
            torus(r * 1.08, 0.04, (x + R * math.cos(a), y + R * math.sin(a), zc), iron(),
                  rotation=(math.pi / 2, 0, a + math.pi / 2), segments=48, minor_segments=8)
        torus(R, 0.055, (x, y, zc + r + 0.01), steel(), segments=128)
        lodestone_spindle(x, y, h, 0.17, 1.05, rng)
        curve_path([(sx * 0.72, cy + sy * 0.55, zc + 0.05), (sx * 0.4, cy + sy * 0.3, zc + 0.2),
                    (sx * 0.14, cy + sy * 0.1, zc + 0.1)], 0.05, copper(), "bus")
    lodestone_spindle(0, cy, h, 0.3, 2.1, rng)
    torus(0.36, 0.06, (0, cy, zc + 0.1), copper())
    light((0, cy, zc + 1), 45, VIOLET, 0.5)
    # working: one aurora curtain over the clover, an arc from the lodestone to each coil
    aurora([(-2.1, cy - 0.2, zc + 0.3), (-0.7, cy + 0.4, zc + 0.5), (0.7, cy - 0.3, zc + 0.5),
            (2.1, cy + 0.2, zc + 0.3)], 1.1, t, "aurora-a")
    for sx, sy in corners:
        arc((0, cy, h + 1.7), (sx * 0.85, cy + sy * 0.75, zc + 0.25), spark, "violet" if sx > 0 else "green")


def induction_furnace(rng, t, spark):
    """Four à induction (3x3): a refractory crucible inside a water-cooled
    copper coil on a tilting frame; capacitor rack and cabinet behind, ingot
    moulds in front. Molten iron churns (electromagnetic stirring) when it works."""
    h = iron_plinth(2.8)
    cx, cy = 0.05, -0.05
    # trunnion posts and tilting cradle
    for sx in (-1, 1):
        box_at((0.16, 0.3, 0.9), (cx + sx * 0.95, cy, h + 0.45), iron())
        cyl_at(0.12, 0.2, (cx + sx * 0.85, cy, h + 0.8), steel(), rotation=(0, math.pi / 2, 0))
    zc = h + 0.2
    # crucible (hot wall seen between the coil turns)
    hot, _, _, hot_l = new_mat("hot-wall")
    hot_l.inputs["Base Color"].default_value = (0.35, 0.08, 0.03, 1)
    hot_l.inputs["Emission Color"].default_value = (1.0, 0.25, 0.05, 1)
    hot_l.inputs["Emission Strength"].default_value = 1.0 + 0.35 * math.sin(2 * math.pi * t)
    EMISSIVE.append((hot_l.inputs["Emission Strength"], hot_l.inputs["Emission Strength"].default_value))
    hot_l.inputs["Roughness"].default_value = 0.9
    c.cylinder(0.5, 1.05, (cx, cy, zc), hot, segments=64)
    c.cylinder(0.6, 0.12, (cx, cy, zc - 0.06), refractory(), segments=64, bevel=0.02)
    torus(0.52, 0.07, (cx, cy, zc + 1.06), refractory(), segments=64)
    # spout toward the front
    rod((cx, cy - 0.45, zc + 1.02), (cx, cy - 0.72, zc + 0.98), 0.07, refractory())
    # molten surface: domed by the stirring
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=16, radius=0.47)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(1, 1, 0.12))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, zc + 1.01))
    c.mesh_object("melt", bm, molten("molten-iron", t))
    # the coil: square copper tube, turns spread along the crucible
    coil = copper()
    helix((cx, cy), 0.6, zc + 0.08, zc + 0.98, 8, 0.036, coil)
    for k in range(4):  # phenolic spacer bars holding the turns
        a = k * math.pi / 2 + math.pi / 4
        box_at((0.06, 0.06, 1.0), (cx + 0.66 * math.cos(a), cy + 0.66 * math.sin(a), zc + 0.53), black_glass())
    # coil leads to the capacitor rack behind
    for k, xx in enumerate((-0.1, 0.12)):
        curve_path([(cx + 0.55, cy + 0.25, zc + 0.1 + k * 0.85), (0.75, 0.45, zc + 0.3 + k * 0.5),
                    (0.65 + xx, 0.95, h + 0.75)], 0.04, coil, "lead")
    # capacitor rack: black cans with copper caps
    box_at((1.6, 0.5, 0.08), (0.2, 1.05, h + 0.04), iron())
    for i in range(5):
        x = -0.4 + i * 0.3
        c.cylinder(0.12, 0.6, (x, 1.05, h + 0.08), black_glass(), segments=32, bevel=0.01)
        c.cylinder(0.08, 0.06, (x, 1.05, h + 0.68), copper(), segments=24)
    rod((-0.45, 1.05, h + 0.74), (0.85, 1.05, h + 0.74), 0.025, coil)
    # control cabinet at the back left
    box_at((0.6, 0.5, 1.15), (-0.95, 0.95, h + 0.575), iron())
    control_panel(-0.95, 0.69, h + 0.75, 0.42, 0.5, (GREEN, (1.0, 0.45, 0.1), VIOLET))
    # cooling lines (ferrofluid loop) from the cabinet into the coil
    curve_path([(-0.7, 0.75, h + 0.2), (-0.5, 0.3, h + 0.15), (cx - 0.6, cy, zc + 0.12)], 0.035, steel(), "cool")
    # ingot moulds in front: last pour still glowing
    for i in range(3):
        x = -0.75 + i * 0.5
        box_at((0.36, 0.22, 0.1), (x, -1.08, h + 0.05), iron())
        box_at((0.28, 0.14, 0.05), (x, -1.08, h + 0.085), molten("molten-ingot", 0.3, 1.0) if i == 2 else steel(),
               bevel=0.015)
    light((cx, cy - 0.2, zc + 1.4), 60, (1.0, 0.45, 0.12), 0.3)
    light((cx, cy - 0.9, zc + 0.5), 25, (1.0, 0.35, 0.08), 0.3)
    # sparks spitting from the melt
    sparkle = emissive("molten-spark", (1.0, 0.7, 0.3), 4)
    with only_glow():
        for _ in range(6):
            a = spark.uniform(0, 2 * math.pi)
            d = spark.uniform(0, 0.3)
            p = Vector((cx + d * math.cos(a), cy + d * math.sin(a), zc + 1.08))
            q = p + Vector((spark.uniform(-0.15, 0.15), spark.uniform(-0.15, 0.15), spark.uniform(0.15, 0.4)))
            curve_path([tuple(p.lerp(q, 0.6)), tuple(q)], 0.006, sparkle, "spark", smooth=False)


def magnetic_separator(rng, t, spark):
    """Séparateur magnétique à tambour (4x4, dry drum type): black sand slides
    off a vibrating feeder onto the turning drum; the fixed magnet inside holds
    the magnetite on the front of the polished shell, bristling along the field
    lines, until it drops into the magnetite bin under the drum; monazite sand
    is thrown off the front into its own bin."""
    h = iron_plinth(3.8)
    axis_y, axis_z, R, L = -0.25, h + 1.0, 0.62, 2.5
    shell = c.metal((0.62, 0.62, 0.66), 0.16, "drum-shell")
    # side frames: A-frames with bearing blocks
    for sx in (-1, 1):
        x = sx * (L / 2 + 0.2)
        box_at((0.16, 1.4, 0.12), (x, axis_y, h + 0.06), iron())
        rod((x, axis_y - 0.6, h + 0.1), (x, axis_y, axis_z), 0.07, iron())
        rod((x, axis_y + 0.6, h + 0.1), (x, axis_y, axis_z), 0.07, iron())
        cyl_at(0.17, 0.22, (x, axis_y, axis_z), steel(), rotation=(0, math.pi / 2, 0))
        cyl_at(0.08, 0.26, (x, axis_y, axis_z), brass(), rotation=(0, math.pi / 2, 0))
    # drive at the east end: wound motor, belt to the drum pulley
    mx, my = L / 2 + 0.62, axis_y + 0.35
    box_at((0.5, 0.6, 0.12), (mx, my, h + 0.06), iron())
    cyl_at(0.24, 0.48, (mx, my, h + 0.38), winding("motor-wire", "x", 18), rotation=(0, math.pi / 2, 0))
    for k in range(7):
        cyl_at(0.27, 0.02, (mx - 0.18 + k * 0.06, my, h + 0.38), iron(), rotation=(0, math.pi / 2, 0), segments=32)
    cyl_at(0.12, 0.1, (mx + 0.29, my, h + 0.38), steel(), rotation=(0, math.pi / 2, 0))
    belt = rubber()
    px = L / 2 + 0.36
    curve_path([(px, my - 0.12, h + 0.38), (px, axis_y - 0.26, axis_z)], 0.035, belt, "belt", smooth=False)
    curve_path([(px, my + 0.12, h + 0.38), (px, axis_y + 0.26, axis_z)], 0.035, belt, "belt", smooth=False)
    # the drum, turning: polished shell, iron lifter bars, copper end rings
    drum = []
    p = pivot(Vector((0, axis_y, axis_z)))
    period = 2 * math.pi / 4
    theta = period * t  # one pattern period per loop: seamless
    with collect(drum):
        cyl_at(R, L, (0, axis_y, axis_z), shell, rotation=(0, math.pi / 2, 0), segments=128)
        for sx in (-1, 1):
            torus(R + 0.005, 0.045, (sx * (L / 2 - 0.03), axis_y, axis_z), copper(), rotation=(0, math.pi / 2, 0),
                  segments=96)
            cyl_at(R * 0.55, 0.05, (sx * (L / 2 + 0.02), axis_y, axis_z), iron(), rotation=(0, math.pi / 2, 0),
                   segments=8)
        cyl_at(0.27, 0.05, (px, axis_y, axis_z), iron(), rotation=(0, math.pi / 2, 0), segments=8)  # pulley
        n_bars = 16
        for k in range(n_bars):
            a = k * 2 * math.pi / n_bars
            box_at((L * 0.96, 0.03, 0.025), (0, axis_y + R * math.cos(a), axis_z + R * math.sin(a)), iron(),
                   rotation=(a + math.pi / 2, 0, 0), bevel=0.005)
        tuft_rng = random.Random(11)
        pattern = [(tuft_rng.uniform(0, period), tuft_rng.uniform(-L / 2 + 0.12, L / 2 - 0.12),
                    tuft_rng.uniform(0.035, 0.065), [(tuft_rng.uniform(1.3, 2.6), tuft_rng.uniform(-0.015, 0.015))
                                                     for _ in range(4)]) for _ in range(46)]
        tuft = magnetite()
        for q in range(4):
            for (da, x, s, bristles) in pattern:
                a = q * period + da
                # angle in the y-z plane from +y: 90 top, 180 front (camera side), 270 bottom.
                # The fixed magnet holds tufts from under the feeder, over the front, to the bottom.
                ang = math.degrees((a + theta) % (2 * math.pi))
                if not (100 < ang < 265):
                    continue
                n = Vector((0, math.cos(a), math.sin(a)))
                base = Vector((x, axis_y, axis_z)) + n * R
                sphere(s, tuple(base), tuft, scale=(1.4, 1, 1), segments=10, rings=6)
                for (length, dx) in bristles:  # bristles stand along the field lines
                    rod(base, base + n * s * length + Vector((dx, 0, 0)), s * 0.16, tuft, segments=5)
    attach(drum, p)
    p.rotation_euler = (theta, 0, 0)
    # feed: hopper at the back, vibrating feeder tray sloping onto the drum top
    hy, hz = axis_y + 1.3, axis_z + 0.3
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.18, radius2=0.6, depth=0.42)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 4, 3, "Z"))
    bmesh.ops.scale(bm, verts=bm.verts, vec=(2.3, 0.6, 1))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, hy, hz + 0.21))
    c.mesh_object("hopper", bm, iron(), smooth=False)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=12, radius=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(0.9, 0.22, 0.09))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, hy, hz + 0.41))
    c.mesh_object("feed", bm, black_sand())
    for sx in (-1, 1):
        rod((sx * 1.0, hy, h + 0.1), (sx * 1.0, hy, hz + 0.25), 0.045, iron())
    tray_a, tray_b = Vector((0, hy - 0.2, hz + 0.02)), Vector((0, axis_y + 0.3, axis_z + R + 0.06))
    mid = (tray_a + tray_b) / 2
    slope = math.atan2(tray_a.z - tray_b.z, tray_a.y - tray_b.y)
    box_at((L * 0.92, (tray_a - tray_b).length, 0.03), tuple(mid), iron(), rotation=(slope, 0, 0))
    box_at((L * 0.88, (tray_a - tray_b).length * 0.9, 0.015), tuple(mid + Vector((0, 0, 0.022))), black_sand(),
           rotation=(slope, 0, 0), bevel=0.0)
    # bins: magnetite under the drum, monazite in front; a splitter plate between
    box_at((L, 0.85, 0.32), (0, axis_y + 0.25, h + 0.16), iron())
    for k in range(10):
        sphere(rng.uniform(0.08, 0.14), (rng.uniform(-1.05, 1.05), axis_y + 0.25 + rng.uniform(-0.2, 0.2), h + 0.32),
               magnetite(), scale=(1.8, 1.3, 0.45), segments=12, rings=6)
    box_at((L, 0.8, 0.26), (0, -1.45, h + 0.13), iron())
    box_at((L - 0.1, 0.7, 0.02), (0, -1.45, h + 0.25), monazite(), bevel=0.0)
    for k in range(10):
        sphere(rng.uniform(0.05, 0.09), (rng.uniform(-1.05, 1.05), -1.45 + rng.uniform(-0.25, 0.25), h + 0.25),
               monazite(), scale=(1.8, 1.3, 0.3), segments=12, rings=6)
    box_at((L, 0.025, 0.42), (0, -0.98, h + 0.45), copper(), rotation=(-0.35, 0, 0))  # splitter
    # monazite curtain thrown off the front of the drum (grains loop with t)
    grain = monazite()
    gr = random.Random(5)
    for k in range(110):
        x = gr.uniform(-L / 2 + 0.1, L / 2 - 0.1)
        s = (gr.random() + t) % 1.0
        a0 = math.radians(140)
        y = axis_y + R * math.cos(a0) - s * 0.55
        z = axis_z + R * math.sin(a0) - 1.1 * s * s
        sphere(0.014, (x, y, z), grain, segments=6, rings=4)
    # control panel on the west, cable to the motor
    box_at((0.42, 0.16, 0.5), (-1.55, -1.55, h + 0.25), iron())
    control_panel(-1.55, -1.64, h + 0.62, 0.36, 0.34)
    cable([(-1.45, -1.45, h + 0.15), (-1.7, 0.5, h + 0.06), (0.0, 1.6, h + 0.06), (mx, my + 0.3, h + 0.2)])
    light((0, -1.3, axis_z + 0.5), 10, GREEN, 0.4)


def coil_winder(rng, t, spark):
    """Bobineuse (3x3): a bobbin on a cantilevered spindle out of the
    headstock, its flange facing you; bare copper wire pays off a supply reel,
    runs over a tension pulley and a traverse guide that sweeps along the
    bobbin and lays the wire turn by turn."""
    h = iron_plinth(2.8)
    axis = (0, math.pi / 2, 0)  # unused; bobbins below turn about the y axis
    yrot = (math.pi / 2, 0, 0)  # local z -> world y
    # headstock at the back with its motor and gearbox
    hx, hy = 0.15, 0.85
    box_at((0.9, 0.55, 1.25), (hx, hy, h + 0.625), iron())
    box_at((0.92, 0.57, 0.05), (hx, hy, h + 1.25), steel())
    cyl_at(0.22, 0.5, (hx, hy + 0.05, h + 1.5), winding("motor-wire", "x", 18), rotation=(0, math.pi / 2, 0))
    for k in range(6):
        cyl_at(0.25, 0.02, (hx - 0.2 + k * 0.08, hy + 0.05, h + 1.5), iron(), rotation=(0, math.pi / 2, 0), segments=32)
    bz = h + 0.82
    by0, by1 = -0.6, 0.3  # bobbin from the front flange to the back flange
    cyl_at(0.14, 0.2, (hx, hy - 0.37, bz), steel(), rotation=yrot)  # spindle nose
    # the bobbin, turning: black glass flanges with copper rims and windows, copper winding
    parts = []
    p = pivot(Vector((hx, 0, bz)))
    with collect(parts):
        cyl_at(0.05, 1.3, (hx, -0.15, bz), steel(), rotation=yrot)
        for y in (by0, by1):
            cyl_at(0.5, 0.05, (hx, y, bz), black_glass(), rotation=yrot, segments=96)
            torus(0.5, 0.022, (hx, y, bz), copper(), rotation=yrot, segments=96, minor_segments=8)
        for k in range(6):
            a = k * math.pi / 3
            cyl_at(0.06, 0.06, (hx + 0.36 * math.cos(a), by0, bz + 0.36 * math.sin(a)), copper(), rotation=yrot,
                   segments=20)
            box_at((0.025, 0.06, 0.22), (hx + 0.2 * math.cos(a + 0.52), by0 - 0.005, bz + 0.2 * math.sin(a + 0.52)),
                   brass(), rotation=(0, -(a + 0.52) + math.pi / 2, 0), bevel=0.005)
        cyl_at(0.11, 0.07, (hx, by0 - 0.04, bz), brass(), rotation=yrot, segments=6)
        cyl_at(0.33, by1 - by0 - 0.05, (hx, (by0 + by1) / 2, bz), winding("bobbin-wire", "z", 14), rotation=yrot,
               segments=128)
    attach(parts, p)
    p.rotation_euler = (0, 2 * math.pi * t / 6, 0)  # one window spacing per loop
    # supply reel on the west, facing you too, turning the other way
    sx_, sz_ = -0.95, h + 0.55
    for dy in (-0.35, 0.35):
        rod((sx_, dy + 0.15, h), (sx_, dy + 0.15, sz_), 0.045, iron())
    sup = []
    q = pivot(Vector((sx_, 0, sz_)))
    with collect(sup):
        cyl_at(0.035, 0.9, (sx_, 0.15, sz_), steel(), rotation=yrot)
        for y in (-0.15, 0.45):
            cyl_at(0.4, 0.035, (sx_, y, sz_), iron(), rotation=yrot, segments=96)
        for k in range(4):
            box_at((0.72, 0.04, 0.05), (sx_, -0.175, sz_), steel(), rotation=(0, k * math.pi / 4, 0))
        cyl_at(0.33, 0.56, (sx_, 0.15, sz_), winding("supply-wire", "z", 14, (0.92, 0.48, 0.28)), rotation=yrot,
               segments=128)
    attach(sup, q)
    q.rotation_euler = (0, -2 * math.pi * t / 4, 0)
    # tension pulley on a post, traverse arm from the east sweeping along the bobbin
    tx, tz = -0.55, h + 1.3
    rod((tx, 0.35, h), (tx, 0.15, tz), 0.04, iron())
    cyl_at(0.1, 0.035, (tx, 0.15, tz), brass(), rotation=(0, math.pi / 2, 0))
    gy = -0.15 + 0.3 * math.sin(2 * math.pi * t)
    rail_z = bz + 0.62
    for y in (-0.75, 0.45):
        rod((1.05, y, h), (1.05, y, rail_z), 0.04, iron())
    rod((1.05, -0.75, rail_z), (1.05, 0.45, rail_z), 0.03, steel())
    box_at((0.14, 0.14, 0.14), (1.05, gy, rail_z), iron())
    rod((1.0, gy, rail_z), (hx + 0.05, gy, rail_z - 0.1), 0.025, iron())
    cyl_at(0.06, 0.03, (hx + 0.05, gy, rail_z - 0.16), brass(), rotation=(0, math.pi / 2, 0))
    wire = copper()
    curve_path([(sx_ + 0.05, 0.15, sz_ + 0.33), (tx, 0.15, tz + 0.1)], 0.008, wire, "wire", smooth=False)
    curve_path([(tx + 0.08, 0.15, tz + 0.05), (hx + 0.05, gy, rail_z - 0.1)], 0.008, wire, "wire", smooth=False)
    curve_path([(hx + 0.05, gy, rail_z - 0.2), (hx + 0.02, gy, bz + 0.33)], 0.008, wire, "wire", smooth=False)
    # finished coils stacked at the front right, control pedestal
    for i, (x, y, z) in enumerate(((0.85, -1.1, 0), (1.12, -0.88, 0), (0.98, -0.98, 0.16))):
        cyl_at(0.14, 0.14, (x, y, h + z + 0.07), winding("done-wire", "z", 16), segments=48)
        cyl_at(0.16, 0.02, (x, y, h + z + 0.145), black_glass(), segments=48)
    box_at((0.4, 0.3, 0.55), (-0.95, -0.95, h + 0.275), iron())
    control_panel(-0.95, -1.11, h + 0.4, 0.32, 0.26, (GREEN, VIOLET))
    cable([(-0.95, -0.8, h + 0.1), (-0.5, 0.6, h + 0.05), (hx - 0.3, hy, h + 0.2)])
    light((hx, -0.9, bz + 0.6), 14, (1.0, 0.75, 0.55), 0.4)


def magnetizer(rng, t, spark):
    """Aimanteur (3x3): a massive laminated C-shaped iron yoke with two great
    copper coils; a pulse from the capacitor bank snaps the field through the
    ferrite between the polished pole pieces, and violet sparks leap the gap."""
    h = basalt_plinth(2.8, rng)
    lam = c.metal((0.26, 0.26, 0.30), 0.32, "laminations")
    # a steel deck under the yoke
    c.box((2.4, 1.0, 0.04), (0.0, 0.1, h), steel(), bevel=0.01)
    h += 0.04
    x0, x1 = -0.95, 0.75
    w, th = 0.5, 0.34
    zb, zt = h + 0.3, h + 1.9
    box_at((th, w, zt - zb + th), (x0, 0.1, (zb + zt) / 2), lam, bevel=0.04)
    box_at((x1 - x0 + th / 2, w, th), ((x0 + x1) / 2 + th / 4, 0.1, zt), lam, bevel=0.04)
    box_at((x1 - x0 + th / 2, w, th), ((x0 + x1) / 2 + th / 4, 0.1, zb), lam, bevel=0.04)
    for k in range(10):  # lamination seams on the front face
        y = 0.1 - w / 2 - 0.003
        zz = zb - th / 2 + 0.05 + k * (zt - zb + th - 0.1) / 9
        rod((x0 - th / 2, y, zz), (x0 + th / 2, y, zz), 0.004, steel(), segments=4)
    for z in (zb, zt):
        for k in range(4):
            zz = z - th / 2 + 0.06 + k * (th - 0.12) / 3
            rod((x0 + th / 2, 0.1 - w / 2 - 0.003, zz), (x1 + th / 2, 0.1 - w / 2 - 0.003, zz), 0.004, steel(), segments=4)
    pole = c.metal((0.8, 0.8, 0.85), 0.06, "pole")
    px = x1 + 0.02
    gap0, gap1 = zb + th / 2 + 0.28, zt - th / 2 - 0.28
    c.cylinder(0.24, 0.28, (px, 0.1, zb + th / 2), pole, segments=64, r_top=0.14, bevel=0.01)
    c.cylinder(0.14, 0.28, (px, 0.1, gap1), pole, segments=64, r_top=0.24, bevel=0.01)
    # coils around the back column (one great coil) and the upper arm
    cyl_at(0.36, 0.75, (x0, 0.1, (zb + zt) / 2), winding("magnet-wire-v", "z", 16), segments=96)
    for dz in (-0.39, 0.39):
        cyl_at(0.4, 0.04, (x0, 0.1, (zb + zt) / 2 + dz), black_glass(), segments=96)
    for z in (zb, zt):
        cyl_at(0.3, 0.55, (-0.1, 0.1, z), winding("magnet-wire", "z", 16), rotation=(0, math.pi / 2, 0), segments=96)
        for dx in (-0.3, 0.3):
            cyl_at(0.34, 0.04, (-0.1 + dx, 0.1, z), black_glass(), rotation=(0, math.pi / 2, 0), segments=96)
    # brass anvil and the ferrite workpiece on the lower pole
    c.cylinder(0.13, 0.05, (px, 0.1, gap0), brass(), segments=32)
    work_top = gap0 + 0.17
    box_at((0.18, 0.18, 0.12), (px, 0.1, gap0 + 0.11), c.plain((0.16, 0.14, 0.13), 0.55, "ferrite"), bevel=0.015)
    # capacitor bank at the front left, low; cables to the coils
    for i in range(3):
        x = -1.05 + i * 0.32
        c.cylinder(0.13, 0.5, (x, -0.95, h), black_glass(), segments=32, bevel=0.01)
        c.cylinder(0.09, 0.05, (x, -0.95, h + 0.5), copper(), segments=24)
        sphere(0.028, (x, -1.09, h + 0.38), lamp("lamp-violet", VIOLET))
    rod((-1.1, -0.95, h + 0.56), (-0.41, -0.95, h + 0.56), 0.022, copper())
    cable([(-0.45, -0.95, h + 0.56), (-0.6, -0.4, h + 0.3), (x0 + 0.2, -0.2, (zb + zt) / 2 - 0.3)], 0.04)
    cable([(-0.75, -0.95, h + 0.56), (-0.4, -0.5, zt - 0.2), (-0.1, -0.2, zt)], 0.04)
    # control desk at the front right
    box_at((0.42, 0.3, 0.42), (0.95, -1.05, h + 0.21), iron())
    control_panel(0.95, -1.21, h + 0.3, 0.34, 0.22, (VIOLET, GREEN))
    # iron filings on the deck tracing the fringing field
    filings = magnetite()
    for k in range(5):
        rr = 0.36 + k * 0.1
        pts = [(px + rr * math.cos(a), 0.1 - rr * math.sin(a) * 0.9, h + 0.01) for a in [i * math.pi / 14 for i in range(15)]]
        curve_path(pts, 0.011, filings, "filings")
    light((px, -0.3, (gap0 + gap1) / 2), 30, VIOLET, 0.2)
    # working: arcs from the workpiece to the upper pole, a violet haze, fringing field lines
    for k in range(5):
        a = spark.uniform(0, 2 * math.pi)
        ra = spark.uniform(0.02, 0.08)
        arc((px + ra * math.cos(a), 0.1 + ra * math.sin(a), work_top),
            (px + 0.1 * math.cos(a + 1), 0.1 + 0.1 * math.sin(a + 1), gap1 - 0.005), spark,
            "green" if k == 0 else "violet", jag=0.25, segs=10)
    with only_glow():
        sphere(0.2, (px, 0.1, (work_top + gap1) / 2), emissive("glow-haze", VIOLET, 0.5 + 0.5 * math.sin(math.pi * t) ** 2,
                                                                alpha=0.25), scale=(1.2, 1.2, 0.8))
    field = emissive("glow-field", VIOLET, 0.6 + 1.0 * math.sin(math.pi * t) ** 2, alpha=0.4)
    with only_glow():
        for k in range(12):
            phi = k * 2 * math.pi / 12 + 0.2
            bulge = 0.1 + 0.09 * (k % 3)
            pts = []
            for i in range(13):
                s = i / 12
                rr = 0.17 + bulge * math.sin(math.pi * s)
                pts.append((px + rr * math.cos(phi), 0.1 + rr * math.sin(phi), gap0 + 0.05 + (gap1 - gap0 - 0.05) * s))
            curve_path(pts, 0.005, field, "field")


def ferrofluid_basin(rng, t, spark):
    """Bassin de ferrofluide (3x3): a round iron basin of black ferrofluid ringed
    by a copper field coil; when the coil is fed the fluid rises in a lattice
    of sharp spikes (Rosensweig instability) that breathe with the current."""
    h = basalt_plinth(2.8, rng)
    R = 1.05
    level = h + 0.5
    amp = 0.45 + 0.55 * (0.5 - 0.5 * math.cos(2 * math.pi * t))
    # basin: iron tub, copper coil band around it, black glass rim
    c.cylinder(R + 0.12, 0.47, (0, 0, h), iron(), segments=96, bevel=0.02)
    tub(R + 0.02, R + 0.12, h + 0.4, h + 0.62, black_glass(), iron())
    c.cylinder(R + 0.17, 0.28, (0, 0, h + 0.18), winding("basin-wire", "z", 18), segments=128)
    for z in (h + 0.17, h + 0.47):
        torus(R + 0.17, 0.025, (0, 0, z), black_glass(), segments=128, minor_segments=8)
    torus(R + 0.06, 0.07, (0, 0, h + 0.62), black_glass(), segments=128)
    ring = emissive("glow-violet-ring", VIOLET, 1.8)
    torus(R + 0.0, 0.012, (0, 0, h + 0.6), ring, segments=128, minor_segments=6)
    # the fluid surface with its spike lattice
    n = 260
    step = 2 * R / n
    spacing, rs = 0.19, 0.095
    spikes = []
    rot = 0.08 * math.sin(2 * math.pi * t)
    for j in range(-8, 9):
        for i in range(-8, 9):
            x = (i + 0.5 * (j % 2)) * spacing
            y = j * spacing * 0.866
            x, y = x * math.cos(rot) - y * math.sin(rot), x * math.sin(rot) + y * math.cos(rot)
            d = math.hypot(x, y)
            if d < R - 0.1:
                hgt = 0.34 * amp * (1 - 0.55 * (d / R) ** 2) * (0.9 + 0.2 * random.Random(i * 31 + j).random())
                spikes.append((x, y, hgt))
    heights = {}
    for (sx, sy, sh) in spikes:
        i0, i1 = int((sx - rs + R) / step), int((sx + rs + R) / step) + 1
        j0, j1 = int((sy - rs + R) / step), int((sy + rs + R) / step) + 1
        for i in range(max(0, i0), min(n, i1) + 1):
            for j in range(max(0, j0), min(n, j1) + 1):
                x, y = -R + i * step, -R + j * step
                d = math.hypot(x - sx, y - sy) / rs
                if d < 1:
                    z = sh * (1 - d) ** 2.3
                    if z > heights.get((i, j), 0):
                        heights[(i, j)] = z
    verts, index, faces = [], {}, []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -R + i * step, -R + j * step
            d = math.hypot(x, y)
            if d > R + 0.03:
                continue
            z = level + heights.get((i, j), 0) + 0.035 * math.exp(-max(0, R - d) / 0.05)
            index[(i, j)] = len(verts)
            verts.append((x, y, z))
    for j in range(n):
        for i in range(n):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(k in index for k in q):
                faces.append(tuple(index[k] for k in q))
    me = bpy.data.meshes.new("ferrofluid")
    me.from_pydata(verts, [], faces)
    me.shade_smooth()
    me.materials.append(ferrofluid())
    c.link(bpy.data.objects.new("ferrofluid", me))
    # corner posts with lamps, pump and pipes (fluid in from the north, out to the south)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        x, y = 1.2 * math.cos(a), 1.2 * math.sin(a)
        prism(0.1, 0.75, (x, y, h), iron(), sides=8, bevel=0.01)
        sphere(0.07, (x, y, h + 0.8), lamp("lamp-violet", VIOLET) if k % 2 else lamp("lamp-green", GREEN))
    pipe_stub(0, -1, "N", z=h + 0.22)
    pipe_stub(0, 1, "S", z=h + 0.22)
    # small pump on the north pipe
    cyl_at(0.17, 0.3, (0.0, 1.0, h + 0.4), winding("motor-wire", "z", 18), rotation=(0, math.pi / 2, 0))
    rod((0, 1.0, h + 0.22), (0, 1.0, h + 0.3), 0.08, iron())
    control_panel(1.12, -1.15, h + 0.35, 0.3, 0.26)
    box_at((0.34, 0.12, 0.35), (1.12, -1.07, h + 0.175), iron())
    light((0, -0.6, h + 1.4), 20, VIOLET, 0.6)
    light((0.4, 0.6, h + 1.2), 8, GREEN, 0.4)


def relay_magneta(rng, t, spark):
    """Relais du duo, Magneta (5x5): a ring of eight copper coils on a stepped
    basalt dais around a floating black core; violet arcs join the coil
    terminals to the core. A black glass hatch in front is the shared hold."""
    basalt_plinth(4.8, rng, h=0.2, step=0.2)
    before = set(bpy.data.objects)
    basalt_plinth(3.6, rng, h=0.2, step=0.2)
    for obj in set(bpy.data.objects) - before:
        obj.location.z += 0.2
    h = 0.4
    c.cylinder(1.0, 0.18, (0, 0, h), iron(), segments=8, bevel=0.03)
    seam = emissive("glow-violet-seam", VIOLET, 1.6)
    torus(0.85, 0.015, (0, 0, h + 0.18), seam, segments=96)
    Rr = 1.75
    tops = []
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        x, y = Rr * math.cos(a), Rr * math.sin(a)
        c.cylinder(0.32, 0.12, (x, y, h), iron(), segments=32, bevel=0.02)
        z0 = h + 0.12
        c.cylinder(0.27, 1.25, (x, y, z0), winding("relay-wire", "z", 16), segments=64)
        for dz in (0, 1.25):
            c.cylinder(0.31, 0.05, (x, y, z0 + dz - 0.025), black_glass(), segments=64, bevel=0.01)
        top = insulator(x, y, z0 + 1.27, rings=3, r=0.12)
        tops.append(top)
    # copper bus ring linking the terminals
    torus(Rr, 0.03, (0, 0, h + 1.45), copper(), segments=128, minor_segments=8)
    # the core: a black glass orb held between two iron claws, violet heart
    zc = h + 1.55
    sphere(0.6, (0, 0, zc), black_glass(), segments=64, rings=32)
    sphere(0.22, (0, 0, zc), emissive("glow-violet-heart", VIOLET, 1.5, alpha=0.6), segments=32, rings=16)
    for k in range(3):
        a = k * 2 * math.pi / 3
        curve_path([(0.35 * math.cos(a), 0.35 * math.sin(a), h + 0.18), (0.7 * math.cos(a), 0.7 * math.sin(a), zc - 0.3),
                    (0.62 * math.cos(a), 0.62 * math.sin(a), zc + 0.1)], 0.05, iron(), "claw")
    torus(0.66, 0.02, (0, 0, zc), seam, rotation=(math.pi / 2.3, 0, 0.4), segments=96)
    # the hold: black glass hatch with a lit frame on the front step
    box_at((1.1, 0.3, 0.55), (0, -1.95, 0.475), iron())
    box_at((0.9, 0.05, 0.42), (0, -2.1, 0.47), black_glass())
    for dx in (-0.48, 0.48):
        box_at((0.03, 0.06, 0.42), (dx, -2.11, 0.47), lamp("lamp-violet", VIOLET), bevel=0.0)
    sphere(0.05, (0, -2.12, 0.78), lamp("lamp-green", GREEN))
    light((0, -0.3, zc), 80, VIOLET, 0.5)
    for k, top in enumerate(tops):
        a = math.atan2(top.y, top.x)
        arc(tuple(top), (0.55 * math.cos(a), 0.55 * math.sin(a), zc + spark.uniform(-0.15, 0.15)), spark,
            "green" if k % 3 == 0 else "violet", jag=0.08, segs=16)
    aurora([(-2.0, 0.6, h + 1.7), (-0.8, 1.2, h + 2.1), (0.6, 0.9, h + 2.0), (2.0, 1.3, h + 1.7)], 1.0, 0.2,
           "aurora-relay")


def relay_wax_o(rng, t, spark):
    """Relais du duo, Wax-O (5x5): a great sealed wax chest on a stepped altar
    of poured wax, brass-banded, a red seal on its front; tall brass
    candelabras burn at the four corners, pillar candles on the steps."""
    ivory = c.wax((0.66, 0.56, 0.42), "relay-ivory", scale=0.2)
    honey = c.wax((0.48, 0.30, 0.13), "relay-honey", scale=0.15)
    # stepped altar
    c.box((4.8, 4.8, 0.2), (0, 0, 0), honey, bevel=0.06)
    c.box((4.0, 4.0, 0.2), (0, 0, 0.2), ivory, bevel=0.06)
    starts = [(rng.uniform(-1.8, 1.8), -2.0, 0.39, (0, -1)) for _ in range(10)]
    starts += [(2.0, rng.uniform(-1.8, 1.8), 0.39, (1, 0)) for _ in range(5)]
    c.runs("altar-runs", c.wax((0.62, 0.50, 0.36), "altar-drip", scale=0.05), starts, rng, width=(0.05, 0.08),
           length=(0.08, 0.18))
    h = 0.4
    # the chest: carnauba-yellow wax body, brass bands and corners, moulded lid
    carn = c.wax((0.70, 0.46, 0.14), "relay-carnauba", scale=0.15)
    c.box((2.6, 1.7, 1.0), (0, 0.1, h), carn, bevel=0.06)
    c.box((2.75, 1.85, 0.12), (0, 0.1, h + 1.0), ivory, bevel=0.04)
    c.box((2.5, 1.55, 0.25), (0, 0.1, h + 1.12), carn, bevel=0.1)
    b = brass()
    for x in (-0.9, 0.9):
        c.box((0.12, 1.74, 1.0), (x, 0.1, h), b, bevel=0.02)
        c.box((0.12, 1.6, 0.27), (x, 0.1, h + 1.11), b, bevel=0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c.box((0.16, 0.16, 1.02), (sx * 1.25, 0.1 + sy * 0.8, h - 0.01), b, bevel=0.02)
    # drips down the chest front
    starts = [(rng.uniform(-1.1, 1.1), -0.75, h + 1.0, (0, -1)) for _ in range(9)]
    c.runs("chest-runs", c.wax((0.75, 0.62, 0.42), "chest-drip", scale=0.05), starts, rng, width=(0.04, 0.07),
           length=(0.12, 0.5))
    # the seal: red wax disc with a raised ring and a star, ribbon tails
    red = c.wax((0.62, 0.05, 0.06), "seal-red", scale=0.06, rough=0.3)
    cyl_at(0.28, 0.08, (0, -0.79, h + 0.55), red, rotation=(math.pi / 2, 0, 0), segments=48, bevel=0.03)
    torus(0.2, 0.025, (0, -0.84, h + 0.55), red, rotation=(math.pi / 2, 0, 0))
    for k in range(8):
        a = k * math.pi / 4
        rod((0, -0.84, h + 0.55), (0.12 * math.cos(a), -0.84, h + 0.55 + 0.12 * math.sin(a)), 0.018 if k % 2 else 0.03,
            red, segments=6)
    for sx in (-1, 1):
        curve_path([(sx * 0.1, -0.8, h + 0.3), (sx * 0.18, -0.82, h + 0.05), (sx * 0.3, -0.85, h - 0.05)], 0.03,
                   c.plain((0.45, 0.06, 0.08), 0.6, "ribbon"), "ribbon")
    # pillar candles on the lid and the steps (flames larger than life, so they read in game)
    def candle_at(x, y, z, r, hh, colour, seed):
        rr = random.Random(seed)
        mat = c.wax(colour)
        c.cylinder(r, hh, (x, y, z), mat, segments=48)
        c.drips(f"drips-{x:.2f}-{y:.2f}-{z:.2f}", (x, y), r, z + hh, c.wax(colour, f"drip-{x:.2f}-{y:.2f}", scale=0.04),
                rr.randint(3, 6), rr, hh * 0.6)
        tip = c.wick((x, y, z + hh - r * 0.05), max(0.03, r * 0.35), max(0.004, r * 0.035), rr.uniform(-0.2, 0.2))
        c.flame(tip, max(0.13, r * 1.3))
    for i, (x, y, r, hh) in enumerate(((-0.6, 0.3, 0.16, 0.55), (-0.25, 0.45, 0.12, 0.38), (0.5, 0.25, 0.17, 0.7),
                                       (0.15, 0.55, 0.1, 0.3))):
        candle_at(x, y, h + 1.37, r, hh, c.CANDLE_COLOURS[i], 20 + i)
    for i, (x, y) in enumerate(((-1.6, -1.75), (1.55, -1.7), (-1.75, 1.0), (1.7, 0.6), (0.6, -1.75))):
        candle_at(x, y, 0.4, 0.12, 0.25 + 0.1 * (i % 3), c.CANDLE_COLOURS[(i + 3) % 9], 40 + i)
    # tealights along the front step
    for i in range(9):
        x = -1.6 + i * 0.4
        c.cylinder(0.075, 0.05, (x, -2.25, 0.2), c.metal((0.8, 0.8, 0.82), 0.35), segments=24)
        c.cylinder(0.065, 0.051, (x, -2.25, 0.2), c.wax(c.IVORY), segments=24)
        c.flame((x, -2.25, 0.26), 0.11)
    # warm light leaking from under the lid and around the seal: the hold is alive
    seam = lamp("hot-amber", (1.0, 0.55, 0.18), 2.0)
    c.box((2.66, 1.76, 0.045), (0, 0.1, h + 0.965), seam, bevel=0.0)
    # amber beeswax panes in the chest front, lit from inside
    pane = lamp("hot-amber-pane", (1.0, 0.62, 0.22), 1.4)
    for x in (-0.5, 0.5):
        box_at((0.5, 0.03, 0.55), (x, -0.76, h + 0.52), pane, bevel=0.01)
        box_at((0.56, 0.035, 0.61), (x, -0.755, h + 0.52), b, bevel=0.01)
        box_at((0.5, 0.04, 0.55), (x, -0.765, h + 0.52), pane, bevel=0.01)
    torus(0.31, 0.012, (0, -0.8, h + 0.55), seam, rotation=(math.pi / 2, 0, 0), minor_segments=6)
    # four candelabras at the corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 2.12, sy * 2.12
            c.cylinder(0.2, 0.08, (x, y, 0.2), b, segments=32, bevel=0.02)
            c.cylinder(0.07, 1.5, (x, y, 0.28), b, segments=24)
            for k, z in enumerate((0.3, 0.75, 1.15)):
                torus(0.07, 0.02, (x, y, 0.2 + z), b)
            top = 1.58
            arms = [(0, 0)] + [(0.36 * math.cos(a), 0.36 * math.sin(a)) for a in (0.3, 2.4, 4.5)]
            for (ax, ay) in arms:
                if ax or ay:
                    curve_path([(x, y, top - 0.15), (x + ax * 0.5, y + ay * 0.5, top - 0.2), (x + ax, y + ay, top)],
                               0.03, b, "arm")
                c.cylinder(0.09, 0.03, (x + ax, y + ay, top), b, segments=24)
                candle_at(x + ax, y + ay, top + 0.03, 0.07, 0.34 if ax or ay else 0.46, c.IVORY, int(100 + x * 10 + ax * 7))
    # a copper conduit ring under the lid: the current Magneta sends arrives here
    torus(0.45, 0.03, (0, -0.79, h + 0.55), copper(), rotation=(math.pi / 2, 0, 0))
    c.point((0, -1.6, 1.4), 60, (1.0, 0.6, 0.25), 0.8)


# name: (build, size, canvas tiles, moving parts (colour frames), glow frames)
BUILDINGS = {
    "magneta-field-coil": (field_coil, 3, 8, False, True),
    "magneta-big-field-coil": (big_field_coil, 5, 9, False, True),
    "magneta-induction-furnace": (induction_furnace, 3, 8, False, True),
    "magneta-magnetic-separator": (magnetic_separator, 4, 10, True, True),
    "magneta-coil-winder": (coil_winder, 3, 8, True, False),
    "magneta-magnetizer": (magnetizer, 3, 8, False, True),
    "magneta-ferrofluid-basin": (ferrofluid_basin, 3, 8, True, False),
    "wax-o-twin-relay-magneta": (relay_magneta, 5, 13, False, False),
    "wax-o-twin-relay-wax-o": (relay_wax_o, 5, 13, False, False),
}


# ---------------------------------------------------------------- Factorio-projection passes

def is_glow(obj):
    return any(s.material and s.material.name.split(".")[0].startswith(GLOW_PREFIXES) for s in obj.material_slots)


def setup_projection(name, t, frame, canvas_tiles):
    scene = fresh()
    fn = BUILDINGS[name][0]
    fn(random.Random(5), t, random.Random(1000 + frame))
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(3.2, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    c.stretch_all()
    c.SCALE = 1.0
    c.factorio_camera(canvas_tiles, (canvas_tiles * PX_PER_TILE,) * 2, centre=(0, 0))
    return scene, ground


def pass_colour(scene, ground, path, n=128):
    for o in scene.objects:
        if o.get("only_glow"):
            o.hide_render = True
    ground.hide_render = True
    set_glow(COLOUR_GLOW)
    scene.view_settings.view_transform = "AgX"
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


def pass_glow(scene, ground, path, n=48):
    ground.hide_render = True
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META") and o is not ground]
    glowing = [o for o in meshes if is_glow(o)]
    for o in scene.objects:
        if o.get("only_glow"):
            o.hide_render = False
    for o in meshes:
        o.is_holdout = not is_glow(o)
    for o in scene.objects:
        if o.type == "LIGHT":
            o.hide_render = True
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    set_glow(1.0)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    render(path, n)
    return bool(glowing)


def wanted(name):
    return ONLY is None or name in ONLY


def job_sprites():
    for name, (fn, size, canvas, moving, glowing) in BUILDINGS.items():
        if not wanted(name):
            continue
        out = os.path.join(RAW, name)
        os.makedirs(out, exist_ok=True)
        for f in os.listdir(out):
            os.remove(os.path.join(out, f))
        scene, ground = setup_projection(name, 0.0, 0, canvas)
        pass_colour(scene, ground, os.path.join(out, "color.png"))
        pass_shadow(scene, ground, os.path.join(out, "shadow.png"))
        pass_glow(scene, ground, os.path.join(out, "glow.png"))
        for frame in range(FRAMES if (moving or glowing) and "--static" not in ARGS else 0):
            t = frame / FRAMES
            if moving:
                scene, ground = setup_projection(name, t, frame, canvas)
                pass_colour(scene, ground, os.path.join(out, "color-%02d.png" % frame), 96)
                pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)
            else:
                scene, ground = setup_projection(name, t, frame, canvas)
                pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)


# ---------------------------------------------------------------- icons and beauty shots

def bounds(scene):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE", "META")
           and not o.get("only_glow") for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def icon(name):
    scene = fresh()
    BUILDINGS[name][0](random.Random(5), 0.5, random.Random(77))
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    set_glow(0.8)
    lo, hi = bounds(scene)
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


def magneta_ground(size=30):
    """Black magnetite sand in low dunes, a few basalt stubs."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=200, y_segments=200, size=size / 2)
    from mathutils import noise
    for v in bm.verts:
        p = Vector((v.co.x * 0.12, v.co.y * 0.12, 0.7))
        v.co.z = noise.fractal(p, 1.0, 2.0, 4) * 0.25 - 0.02
        d = max(abs(v.co.x), abs(v.co.y))
        if d < 3.2:
            v.co.z *= max(0.0, (d - 2.6) / 0.6)
    c.mesh_object("ground", bm, black_sand())


def aurora_sky():
    w = bpy.data.worlds.new("aurora-sky")
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    bg = nodes["Background"]
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.02, 0.04, 0.03, 1)
    els[1].position, els[1].color = 0.75, (0.015, 0.01, 0.04, 1)
    e = els.new(0.15)
    e.color = (0.10, 0.45, 0.25, 1)
    e = els.new(0.38)
    e.color = (0.25, 0.08, 0.45, 1)
    links.new(coords.outputs["Normal"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.2
    bpy.context.scene.world = w


def beauty(name):
    scene = fresh()
    BUILDINGS[name][0](random.Random(5), 0.5, random.Random(77))
    lo, hi = bounds(scene)
    wax_side = name == "wax-o-twin-relay-wax-o"
    if wax_side:
        g = c.ground(30, pools=False)
        for v in g.data.vertices:  # flatten under the altar
            d = max(abs(v.co.x), abs(v.co.y))
            v.co.z = (v.co.z - 0.05) * min(1.0, max(0.0, (d - 2.6) / 1.2))
        c.world(False)
        c.sun(1.6, (0.8, -0.4, -0.35), (1.0, 0.72, 0.5))
    else:
        magneta_ground()
        aurora_sky()
        c.sun(0.9, (0.5, 0.6, -0.6), (0.7, 0.75, 1.0))
    for o in scene.objects:
        if o.get("only_glow"):
            o.hide_render = False
    set_glow(1.0)
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.lens = 50
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(-28), math.radians(28)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * radius * 3.3
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_x = scene.render.resolution_y = 1024
    c.bloom()
    render(os.path.join(RAW, "beauty", name + ".png"), 160)


def job_icons():
    for name in BUILDINGS:
        if wanted(name):
            icon(name)


def job_beauty():
    for name in BUILDINGS:
        if wanted(name):
            beauty(name)


def main():
    jobs = {"sprites": job_sprites, "icons": job_icons, "beauty": job_beauty}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
