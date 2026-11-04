"""Renders the two Waxo machines built from Magneta parts with Blender 5.2:
the induction melter and the precision pouring line (prototypes/exchange.lua).

Usage (normally through tools/make_twin_machines.py):
  blender --background --factory-startup --python tools/render_twin_machines.py -- \
      [sprites] [icons] [--only name...] [--fast]

Raw renders go to tools/build/raw/twin_machines/<name>/:
  color.png, shadow.png, glow.png    static Factorio-projection passes (frame 0)
  glow-NN.png                        glow frames (molten wax, coil halo, readouts)
and tools/build/raw/twin_machines/icons/<name>.png.

Same conventions as Waxo's machines (tools/render.py: projection, 3x3 on an
8-tile canvas, wax plinth with runs) and the glow passes of Magneta's
buildings (tools/render_magneta_buildings.py, whose helpers are copied here:
render scripts render when imported). Each building is `build(rng, t, spark)`,
`t` in [0, 1) the loop phase.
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

RAW = os.path.join(HERE, "build", "raw", "twin_machines")
PX_PER_TILE = 64
FRAMES = 16
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAST = "--fast" in ARGS
ONLY = None
if "--only" in ARGS:
    ONLY = set(a for a in ARGS[ARGS.index("--only") + 1:] if not a.startswith("--"))
JOBS = [a for a in ARGS if a in ("sprites", "icons")] or ["sprites", "icons"]

# glowing materials: drawn in the glow passes, dimmed in the colour pass
GLOW_PREFIXES = ("glow-", "molten", "hot-", "lamp-", "flame")
EMISSIVE = []  # (socket, full strength): scaled by set_glow()
COLOUR_GLOW = 0.5

VIOLET = (0.62, 0.22, 1.0)
GREEN = (0.22, 1.0, 0.55)
AMBER = (1.0, 0.55, 0.12)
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
    """A box centred on `loc` (concept.box stands on its loc)."""
    o = c.box(size, (0, 0, -size[2] / 2), mat, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def prism(r, h, loc, mat, sides=6, rot=0.0, bevel=0.01):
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


def helix(centre, radius, z0, z1, turns, thickness, mat, name="helix"):
    n = int(turns * 48)
    pts = [(centre[0] + radius * math.cos(2 * math.pi * turns * i / n),
            centre[1] + radius * math.sin(2 * math.pi * turns * i / n),
            z0 + (z1 - z0) * i / n) for i in range(n + 1)]
    return curve_path(pts, thickness, mat, name, smooth=False)


def tub(centre, r_in, r_out, z0, z1, inner, outer):
    """An open-topped round vessel: outer and inner skins, a rolled lip, a floor."""
    cx, cy = centre
    for r, mat in ((r_out, outer), (r_in, inner)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=128, radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, (z0 + z1) / 2))
        c.mesh_object("tub", bm, mat)
    torus((r_in + r_out) / 2, (r_out - r_in) / 2 + 0.008, (cx, cy, z1), outer, segments=128, minor_segments=12)
    c.cylinder(r_out, 0.03, (cx, cy, z0), outer, segments=96)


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
    """Magneta's dark cast iron: blotchy roughness, fine pitted surface."""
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


def stainless():
    """Brushed stainless: the induction pan must be ferromagnetic steel, not copper."""
    if cached("stainless"):
        return cached("stainless")
    m, nodes, links, b = new_mat("stainless")
    b.inputs["Base Color"].default_value = (0.66, 0.66, 0.68, 1)
    b.inputs["Metallic"].default_value = 1.0
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2, 2, 160)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    streak = nodes.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value = 4
    links.new(mapping.outputs[0], streak.inputs["Vector"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value = 0.18
    rough.inputs[4].default_value = 0.34
    links.new(streak.outputs["Fac"], rough.inputs[0])
    links.new(rough.outputs[0], b.inputs["Roughness"])
    return m


def copper():
    return c.metal(COPPER, 0.13, "copper")


def brass():
    return c.metal((0.95, 0.75, 0.40), 0.25, "brass")


def winding(name, axis="z", count=60.0, colour=COPPER):
    """Polished copper wire wound in tight turns stacked along an object axis."""
    if cached(name):
        return cached(name)
    m, nodes, links, b = new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Object"], sep.inputs[0])
    mul = nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 2 * math.pi * count
    links.new(sep.outputs[axis.upper()], mul.inputs[0])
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


def rubber():
    return c.plain((0.015, 0.015, 0.016), 0.45, "rubber")


def wood():
    return c.plain((0.30, 0.17, 0.08), 0.7, "wood")


def tin():
    return c.metal((0.78, 0.78, 0.80), 0.3, "tin")


def emissive(name, colour, strength, alpha=1.0):
    """Pure light (readout segments, halos). `alpha` < 1: a see-through halo."""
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
    """A glass lens lit from inside (name starts with lamp-)."""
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


def molten_wax(name, phase, strength=0.55):
    """Molten wax held hot: glossy, translucent, cream to amber currents that
    slide with `phase` (frames loop). A soft glow, not a forge."""
    m, nodes, links, b = new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Location"].default_value = (0.3 * math.cos(2 * math.pi * phase),
                                                0.3 * math.sin(2 * math.pi * phase), 0)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 4
    n.inputs["Detail"].default_value = 4
    n.inputs["Distortion"].default_value = 1.2
    links.new(mapping.outputs[0], n.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (0.86, 0.50, 0.18, 1)
    els[1].position, els[1].color = 0.8, (0.98, 0.72, 0.38, 1)
    links.new(n.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    links.new(ramp.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    b.inputs["Subsurface Weight"].default_value = 1.0
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.35)
    b.inputs["Subsurface Scale"].default_value = 0.3
    b.inputs["Roughness"].default_value = 0.08
    b.inputs["IOR"].default_value = 1.45
    return m


# ---------------------------------------------------------------- shared pieces

def plinth(side, mat, rng, height=0.28):
    """The wax base of a Waxo machine, with wax runs over its front edge."""
    c.box((side, side, height), (0, 0, 0), mat, bevel=0.12)
    colour = tuple(mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)[:3]
    starts = [(rng.uniform(-side / 2 + 0.2, side / 2 - 0.2), -side / 2 + 0.02, height - 0.02, (0, -1))
              for _ in range(int(side * 2.5))]
    c.runs(f"runs-{mat.name}", c.wax(colour, "drips-" + mat.name, scale=0.04), starts, rng,
           width=(0.04, 0.07), length=(0.06, 0.2))
    return height


def pipe_stub(fx, fy, direction, z=0.36):
    """Copper pipe + brass flange at a Factorio fluid connection (+y south)."""
    dx, dy = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}[direction]
    x, y = fx, -fy
    edge = Vector((x + dx * 0.5, y + dy * 0.5, z))
    inner = Vector((x - dx * 0.15, y - dy * 0.15, z))
    rod(inner, edge, 0.1, copper())
    rod(edge - Vector((dx, dy, 0)) * 0.07, edge, 0.145, brass())
    return inner


def bobbin(loc, r, h, name):
    """A small upright Magneta coil: copper winding between two iron cheeks."""
    cyl_at(r, h, loc, winding(name, "z", 180), segments=48)
    for s in (-1, 1):
        cyl_at(r * 1.25, 0.03, Vector(loc) + Vector((0, 0, s * (h / 2 + 0.015))), iron(), segments=48, bevel=0.006)


SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def digit(ch, cx, y, cz, w, hgt, mat):
    """One seven-segment digit on a panel facing south (-y)."""
    th = w * 0.24
    hor = (w - th, 0.012, th)
    ver = (th, 0.012, hgt / 2 - th * 0.6)
    place = {
        "a": (hor, cx, cz + hgt / 2 - th / 2), "g": (hor, cx, cz), "d": (hor, cx, cz - hgt / 2 + th / 2),
        "f": (ver, cx - w / 2 + th / 2, cz + hgt / 4), "b": (ver, cx + w / 2 - th / 2, cz + hgt / 4),
        "e": (ver, cx - w / 2 + th / 2, cz - hgt / 4), "c": (ver, cx + w / 2 - th / 2, cz - hgt / 4),
    }
    for s in SEGMENTS[ch]:
        size, x, z = place[s]
        box_at(size, (x, y, z), mat, bevel=0.0)


def readout(x, y, z, text, colour, name, w=0.5, h=0.2):
    """A digital temperature readout: black glass window in a brass bezel, lit
    segments, a small degree dot."""
    box_at((w + 0.05, 0.03, h + 0.05), (x, y + 0.012, z), brass(), bevel=0.008)
    box_at((w, 0.03, h), (x, y, z), black_glass(), bevel=0.004)
    seg = emissive("lamp-" + name, colour, 3.5)
    dw = h * 0.5
    n = len(text)
    for i, ch in enumerate(text):
        digit(ch, x - (n - 1) * dw * 0.65 + i * dw * 1.3 - dw * 0.25, y - 0.017, z, dw, h * 0.72, seg)
    box_at((dw * 0.22, 0.012, dw * 0.22), (x + (n - 1) * dw * 0.65 + dw * 0.55, y - 0.017, z + h * 0.26), seg,
           bevel=0.0)


# ---------------------------------------------------------------- the machines

def induction_melter(rng, t, spark):
    """Fondoir à induction (3x3): a stainless melting tank on Waxo's ivory wax
    plinth, one Magneta copper coil wound round its foot (the coil heats the
    steel pan itself: no flame, no smoke), a small iron control box, two
    tuning capacitors. A stirrer motor on the rim, the lid propped open, the
    molten wax glows softly; it leaves east through a brass valve, and the
    last jars wait on a sage shelf."""
    body = c.wax(c.IVORY, "im-body", scale=0.4)
    h = plinth(2.75, body, rng)
    tx, ty = 0.0, 0.2
    # iron induction base under the tank, bolted down
    c.cylinder(0.95, 0.1, (tx, ty, h), iron(), segments=96, bevel=0.02)
    for k in range(12):
        a = 2 * math.pi * k / 12
        prism(0.025, 0.025, (tx + 0.89 * math.cos(a), ty + 0.89 * math.sin(a), h + 0.1), steel(), bevel=0.004)
    z0 = h + 0.1
    H = 1.0
    st = stainless()
    tub((tx, ty), 0.66, 0.71, z0, z0 + H, st, st)
    level = z0 + H - 0.14
    c.cylinder(0.66, 0.01, (tx, ty, level - 0.01), molten_wax("molten-wax", t), segments=96)
    # the coil: copper tube in six turns round the foot of the pan, held by
    # phenolic spacer bars
    coil_z0, coil_z1 = z0 + 0.12, z0 + 0.6
    helix((tx, ty), 0.79, coil_z0, coil_z1, 6, 0.045, copper(), "coil")
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3
        box_at((0.06, 0.06, 0.62), (tx + 0.85 * math.cos(a), ty + 0.85 * math.sin(a), (coil_z0 + coil_z1) / 2),
               black_glass(), rotation=(0, 0, a))
    # violet field halo round the coil while it works (Magneta's mark)
    pulse = 0.75 + 0.25 * math.sin(2 * math.pi * t)
    with only_glow():
        halo = emissive("glow-coil-halo", VIOLET, 1.3 * pulse, alpha=0.3)
        helix((tx, ty), 0.79, coil_z0, coil_z1, 6, 0.1, halo, "coil-halo")
    # coil leads (both ends east) to the capacitors at the back right
    for k, z in enumerate((coil_z0, coil_z1)):
        curve_path([(tx + 0.79, ty, z), (tx + 0.98, ty + 0.25 + 0.1 * k, z + 0.05), (0.92 + 0.28 * k, 0.98, h + 0.55)],
                   0.035, copper(), "lead")
    for i, x in enumerate((0.92, 1.2)):
        c.cylinder(0.12, 0.5, (x, 1.0, h), black_glass(), segments=32, bevel=0.01)
        c.cylinder(0.08, 0.06, (x, 1.0, h + 0.5), copper(), segments=24)
    # stirrer: a small Magneta motor on a bracket at the back right of the rim
    mx, my, mz = tx + 0.42, ty + 0.5, z0 + H + 0.22
    rod((tx + 0.5, ty + 0.5, z0 + H - 0.02), (mx, my, mz - 0.1), 0.03, steel())
    cyl_at(0.13, 0.26, (mx, my, mz), iron(), segments=40, bevel=0.01)
    cyl_at(0.135, 0.09, (mx, my, mz + 0.02), winding("motor-winding", "z", 220), segments=40)
    torus(0.13, 0.015, (mx, my, mz + 0.13), steel())
    rod((mx, my, mz - 0.12), (tx + 0.18, ty + 0.15, level - 0.3), 0.022, steel())
    # lid propped open against its hinge at the back
    hinge = Vector((tx, ty + 0.72, z0 + H))
    lid_c = hinge + Vector((0, 0.66 * math.sin(math.radians(55)), 0.66 * math.cos(math.radians(55))))
    cyl_at(0.66, 0.035, lid_c, st, rotation=(math.radians(35), 0, 0), segments=96, bevel=0.01)
    torus(0.1, 0.018, lid_c + Vector((0, -0.02, 0.03)), brass(), rotation=(math.radians(35), 0, 0))
    rod(hinge + Vector((-0.2, 0, 0)), hinge + Vector((0.2, 0, 0)), 0.03, brass())
    # control box at the front left: iron, black glass, two lamps and a readout
    bx, by = -0.85, -0.78
    box_at((0.66, 0.42, 0.62), (bx, by, h + 0.31), iron())
    box_at((0.58, 0.03, 0.48), (bx, by - 0.215, h + 0.33), black_glass(), bevel=0.01)
    readout(bx, by - 0.24, h + 0.46, "75", AMBER, "melter-readout", w=0.38, h=0.15)
    on = (int(t * FRAMES) // 4) % 2 == 0
    sphere(0.035, (bx - 0.15, by - 0.235, h + 0.22), lamp("lamp-green", GREEN, 2.5))
    sphere(0.035, (bx, by - 0.235, h + 0.22), lamp("lamp-violet", VIOLET, 2.5 if on else 0.4))
    sphere(0.035, (bx + 0.15, by - 0.235, h + 0.22), lamp("lamp-amber", AMBER, 1.5))
    curve_path([(bx + 0.33, by + 0.1, h + 0.1), (0.3, -0.35, h + 0.04), (tx + 0.55, ty - 0.55, z0 + 0.05)], 0.03,
               rubber(), "cable")
    # molten wax leaves east through a brass ball valve
    inner = pipe_stub(1, 0, "E", z=h + 0.1)
    rod((tx + 0.5, 0.0, h + 0.1), inner, 0.09, copper())
    sphere(0.12, (1.08, 0.0, h + 0.1), brass())
    rod((1.08, 0.0, h + 0.2), (1.08, -0.22, h + 0.26), 0.02, c.plain((0.6, 0.05, 0.05), 0.5, "lever"))
    # the last jars on a sage wax shelf at the front right
    shelf_top = h + 0.18
    jy = -1.05
    c.box((1.15, 0.4, 0.18), (0.55, jy, h), c.wax(c.SAGE, "shelf"), bevel=0.06)
    for i, (fill, colour) in enumerate(((0.85, c.ROSE), (0.85, c.LAVENDER), (0.4, c.HONEY))):
        jx = 0.2 + i * 0.36
        c.cylinder(0.14, 0.3, (jx, jy, shelf_top), c.glass(), segments=48)
        c.cylinder(0.132, 0.3 * fill, (jx, jy, shelf_top + 0.01), c.wax(colour), segments=48)
        if fill > 0.5:
            c.wick((jx, jy, shelf_top + 0.3 * fill), 0.08, 0.008, 0.1)
    light((tx, ty - 0.1, level + 0.5), 30, (1.0, 0.62, 0.3), 0.4)


def precision_pouring_line(rng, t, spark):
    """Ligne de coulée de précision (3x3): Waxo's pouring line, refined. The
    reservoir is stainless, held by a Magneta copper band heater; a
    thermostat bulb dips into the wax and its capillary runs to an iron
    control box whose two readouts glow (reservoir and nozzle temperature).
    A solenoid valve opens the nozzle; a small Magneta motor steps the moulds."""
    body = c.wax(c.ROSE, "line-body", scale=0.35)
    trim = c.wax(c.IVORY, "line-trim", scale=0.3)
    ozo = c.wax((0.34, 0.18, 0.05), "ozokerite-wax", scale=0.15)
    h = 0.32
    c.box((2.7, 2.7, h), (0, 0, 0), body, bevel=0.14)
    c.box((2.5, 0.5, 0.06), (0, 0.95, h), trim, bevel=0.03)
    starts = [(rng.uniform(-1.1, 1.1), -1.33, 0.3, (0, -1)) for _ in range(7)]
    c.runs("line-runs", c.wax(c.ROSE, "line-drips", scale=0.04), starts, rng, width=(0.05, 0.08), length=(0.08, 0.22))
    # reservoir: open stainless vessel on brass legs
    rx, ry, rz = -0.55, 0.55, 0.52
    for dx, dy in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4), (0.4, 0.4)):
        c.cylinder(0.05, rz - h, (rx + dx, ry + dy, h), brass(), segments=16)
    st = stainless()
    tub((rx, ry), 0.55, 0.6, rz, rz + 0.82, st, st)
    level = rz + 0.7
    c.cylinder(0.55, 0.01, (rx, ry, level - 0.01), molten_wax("molten-wax", t, 0.45), segments=96)
    # band heater: copper winding between brass rings round the foot
    cyl_at(0.618, 0.24, (rx, ry, rz + 0.2), winding("band-heater", "z", 160), segments=96)
    for z in (rz + 0.08, rz + 0.32):
        torus(0.625, 0.018, (rx, ry, z), brass(), segments=96)
    heating = (int(t * FRAMES) // 4) % 2 == 0  # the thermostat switches the heater on and off
    with only_glow():
        halo = emissive("glow-band", (1.0, 0.45, 0.15), 1.0 if heating else 0.35, alpha=0.3)
        cyl_at(0.66, 0.26, (rx, ry, rz + 0.2), halo, segments=96)
    # thermostat bulb dipping into the wax, its disc head on a bracket
    head = Vector((rx + 0.34, ry - 0.36, rz + 1.05))
    rod((rx + 0.38, ry - 0.4, rz + 0.82), head + Vector((0, 0, -0.04)), 0.02, brass())
    rod(head + Vector((-0.02, 0.02, -0.05)), (rx + 0.2, ry - 0.2, level - 0.35), 0.018, st)
    # the disc faces the camera (south, 45 degrees up), like Magneta's thermostat
    face_cam = (math.radians(45), 0, 0)
    cyl_at(0.13, 0.06, head, brass(), rotation=face_cam, segments=40, bevel=0.01)
    cyl_at(0.1, 0.02, head + Vector((0, -0.03, 0.03)), c.metal((0.75, 0.25, 0.15), 0.25, "bimetal"),
           rotation=face_cam, segments=40)
    sphere(0.025, head + Vector((0.06, -0.05, 0.05)), lamp("lamp-thermostat", AMBER, 2.0))
    # control box at the back right with the two readouts
    bx, by = 0.6, 0.85
    box_at((0.74, 0.42, 0.7), (bx, by, h + 0.35), iron())
    face = by - 0.215
    box_at((0.66, 0.03, 0.6), (bx, face, h + 0.36), black_glass(), bevel=0.01)
    nozzle_temps = ["62", "62", "61", "61", "62", "62", "63", "63", "62", "62", "61", "61", "62", "62", "63", "63"]
    tank_temps = ["65"] * 8 + ["66"] * 4 + ["65"] * 4
    frame = int(t * FRAMES) % FRAMES
    readout(bx - 0.06, face - 0.03, h + 0.52, tank_temps[frame], AMBER, "readout-tank", w=0.42, h=0.17)
    readout(bx - 0.06, face - 0.03, h + 0.28, nozzle_temps[frame], GREEN, "readout-nozzle", w=0.42, h=0.17)
    sphere(0.03, (bx + 0.24, face - 0.03, h + 0.52), lamp("lamp-heat", AMBER, 2.5 if heating else 0.3))
    sphere(0.03, (bx + 0.24, face - 0.03, h + 0.28), lamp("lamp-ready", GREEN, 2.5))
    # capillary from the thermostat head to the box
    curve_path([tuple(head + Vector((0.05, 0.02, 0.0))), (0.0, 0.45, rz + 1.0), (bx - 0.3, face + 0.05, h + 0.62)],
               0.008, copper(), "capillary")
    # nozzle arm over the moulds, with a solenoid valve
    arm_start = Vector((rx + 0.45, ry - 0.3, rz + 0.55))
    nozzle = Vector((0.05, -0.55, 0.98))
    rod(arm_start, nozzle, 0.05, copper())
    c.cylinder(0.065, 0.14, (nozzle.x, nozzle.y, nozzle.z - 0.14), brass(), r_top=0.05)
    bobbin((nozzle.x, nozzle.y, nozzle.z + 0.12), 0.08, 0.14, "solenoid-winding")
    sphere(0.025, (nozzle.x, nozzle.y, nozzle.z + 0.24), lamp("lamp-valve", GREEN, 2.5 if frame % 8 < 6 else 0.3))
    curve_path([(nozzle.x + 0.08, nozzle.y + 0.02, nozzle.z + 0.12), (0.4, 0.1, 0.9), (bx - 0.2, face + 0.05, h + 0.2)],
               0.02, rubber(), "cable")
    # mould track: wooden rail and tin moulds, stepped by a Magneta motor
    c.box((2.2, 0.5, 0.08), (0.15, -0.55, h), wood(), bevel=0.02)
    mould_base = h + 0.08
    for x in (-0.75, -0.35, 0.05, 0.45, 0.85):
        c.cylinder(0.15, 0.3, (x, -0.55, mould_base), tin(), segments=40)
        if x >= 0.05:
            fill = 0.12 if x < 0.4 else 0.27
            c.cylinder(0.135, fill, (x, -0.55, mould_base + 0.01), ozo, segments=40)
            if x > 0.4:
                c.wick((x, -0.55, mould_base + 0.01 + fill), 0.12, 0.012, 0.0)
    c.cylinder(0.022, nozzle.z - 0.14 - (mould_base + 0.13), (nozzle.x, nozzle.y, mould_base + 0.13),
               c.liquid((0.80, 0.48, 0.15), "pour"), segments=16, r_top=0.03)
    mo = (-1.12, -0.55, h + 0.17)
    cyl_at(0.15, 0.32, mo, iron(), rotation=(0, math.pi / 2, 0), segments=40, bevel=0.01)
    cyl_at(0.155, 0.12, mo, winding("track-motor", "z", 120), rotation=(0, math.pi / 2, 0), segments=40)
    rod((mo[0] + 0.16, mo[1], mo[2]), (-0.9, -0.55, mo[2]), 0.03, steel())
    # unmoulded candles waiting at the end
    c.cylinder(0.12, 0.48, (1.15, -0.45, mould_base), ozo, segments=40)
    c.wick((1.15, -0.45, mould_base + 0.48), 0.1, 0.012, 0.1)
    # fluid inlets: west and north, piped up into the reservoir
    w_in = pipe_stub(-1, 0, "W", z=h + 0.08)
    curve_path([tuple(w_in), (-0.98, 0.05, rz + 0.1), (-1.0, 0.25, rz + 0.45)], 0.07, copper(), "inlet-w")
    n_in = pipe_stub(0, -1, "N", z=h + 0.08)
    curve_path([tuple(n_in), (-0.02, 0.8, rz + 0.15), (-0.08, 0.72, rz + 0.5)], 0.07, copper(), "inlet-n")
    # spool of wick and a taper on the corner, lit while the line works
    sx, sy = 1.02, 0.12
    for dx in (-0.17, 0.17):
        c.box((0.08, 0.36, 0.3), (sx + dx, sy, h), wood(), bevel=0.02)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=0.26, location=(sx, sy, h + 0.24), rotation=(0, math.pi / 2, 0))
    bpy.context.object.data.materials.append(c.plain((0.92, 0.88, 0.78), 0.9, "cotton"))
    c.candle(1.12, 1.08, 0.12, 1.0, c.IVORY, rng)
    light((rx, ry - 0.2, level + 0.4), 20, (1.0, 0.62, 0.3), 0.3)


# name: (build, size, canvas tiles)
BUILDINGS = {
    "wax-o-induction-melter": (induction_melter, 3, 8),
    "wax-o-precision-pouring-line": (precision_pouring_line, 3, 8),
}


# ---------------------------------------------------------------- Factorio-projection passes

def is_glow(obj):
    return any(s.material and s.material.name.split(".")[0].startswith(GLOW_PREFIXES) for s in obj.material_slots)


def setup_projection(name, t, frame, canvas_tiles):
    scene = fresh()
    BUILDINGS[name][0](random.Random(5), t, random.Random(1000 + frame))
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


def wanted(name):
    return ONLY is None or name in ONLY


def job_sprites():
    for name, (fn, size, canvas) in BUILDINGS.items():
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
        for frame in range(FRAMES if "--static" not in ARGS else 0):
            scene, ground = setup_projection(name, frame / FRAMES, frame, canvas)
            pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)


# ---------------------------------------------------------------- icons

def bounds(scene):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE", "META")
           and not o.get("only_glow") for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def icon(name):
    scene = fresh()
    BUILDINGS[name][0](random.Random(5), 0.0, random.Random(77))
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    set_glow(0.8)
    for o in scene.objects:  # halos read as a blur at 64 px: the copper shows the coil
        if o.get("only_glow"):
            o.hide_render = True
    lo, hi = bounds(scene)
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * 1.9
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(25), math.radians(35)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(os.path.join(RAW, "icons", name + ".png"), 96)


def job_icons():
    for name in BUILDINGS:
        if wanted(name):
            icon(name)


def main():
    jobs = {"sprites": job_sprites, "icons": job_icons}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
