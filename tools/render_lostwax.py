"""Renders Waxo's act III, the lost wax (module lostwax), with Blender 5.2:
the vacuum column, the dewaxer and the lost-wax foundry, their icons, the
item icons of the chain and its technology pictures.

Usage (normally through tools/make_lostwax.py):
  blender --background --factory-startup --python tools/render_lostwax.py -- \
      [sprites] [icons] [tech] [beauty] [--only name...] [--fast]

Raw renders go to tools/build/raw/lostwax/:
  <name>/color.png, shadow.png, glow.png   static Factorio-projection passes (frame 0)
  <name>/color-NN.png                      colour frames (moving parts)
  <name>/glow-NN.png                       glow frames (sight glasses, molten titanium...)
  icons/<name>.png, tech/<name>.png, beauty/<name>.png

Same conventions as tools/render_twin_machines.py and
tools/render_magneta_buildings.py (projection, 64 px per tile, glow passes,
16-frame loops), whose helpers are copied here: render scripts render when
imported. Each building is `build(rng, t, spark)`, `t` in [0, 1) the loop phase.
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

RAW = os.path.join(HERE, "build", "raw", "lostwax")
PX_PER_TILE = 64
FRAMES = 16
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FAST = "--fast" in ARGS
ONLY = None
if "--only" in ARGS:
    ONLY = set(a for a in ARGS[ARGS.index("--only") + 1:] if not a.startswith("--"))
JOBS = [a for a in ARGS if a in ("sprites", "icons", "tech", "beauty")] or ["sprites", "icons", "tech", "beauty"]

# glowing materials: drawn in the glow passes, dimmed in the colour pass
GLOW_PREFIXES = ("glow-", "molten", "hot-", "lamp-", "flame")
EMISSIVE = []  # (socket, full strength): scaled by set_glow()
COLOUR_GLOW = 0.5

AMBER = (1.0, 0.55, 0.12)
GREEN = (0.22, 1.0, 0.55)
ICE = (0.35, 0.75, 1.0)
COPPER = (0.97, 0.56, 0.36)
PARAFFIN = (0.95, 0.94, 0.90)
FOUNDRY_WAX = (0.20, 0.50, 0.46)
TITANIUM = (0.50, 0.56, 0.64)
CARNAUBA = (0.80, 0.62, 0.20)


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


def sharp(obj, degrees=40):
    if hasattr(obj.data, "set_sharp_from_angle"):
        obj.data.set_sharp_from_angle(angle=math.radians(degrees))
    return obj


def sphere(radius, loc, mat, scale=(1, 1, 1), segments=32, rings=16, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=segments, ring_count=rings,
                                         rotation=rotation)
    o = bpy.context.object
    o.scale = scale
    o.data.shade_smooth()
    return obj_mat(o, mat)


def torus(major, minor, loc, mat, rotation=(0, 0, 0), segments=64, minor_segments=16, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rotation,
                                     major_segments=segments, minor_segments=minor_segments)
    o = bpy.context.object
    o.scale = scale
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
    sharp(o)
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


def lathe(profile, mat, loc=(0, 0, 0), rotation=(0, 0, 0), segments=64, sharp_angle=40):
    """A solid of revolution around Z from a closed (r, z) profile."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new((verts[i], verts[(i + 1) % len(verts)])) for i in range(len(verts))]
    bmesh.ops.spin(bm, geom=verts + edges, cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi, steps=segments,
                   use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = c.mesh_object("lathe", bm, mat)
    sharp(o, sharp_angle)
    o.rotation_euler = rotation
    o.location = loc
    return o


def annulus(r_out, r_in, h, loc, mat, segments=96):
    """A flat ring (platform floor, flange) standing on `loc`."""
    k = min(0.01, h / 3)
    return lathe([(r_in, 0), (r_out, 0), (r_out, h - k), (r_out - k, h), (r_in, h)], mat, loc, segments=segments)


def group(build, loc=(0, 0, 0), rotation=(0, 0, 0), scale=1.0):
    """Runs build() and moves everything it made as one piece."""
    before = {o.name for o in bpy.context.scene.objects}
    build()
    empty = c.link(bpy.data.objects.new("group", None))
    for o in bpy.context.scene.objects:
        if o.name not in before and o is not empty and o.parent is None:
            o.parent = empty
    empty.location = loc
    empty.rotation_euler = rotation
    empty.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return empty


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


def facing(a):
    """Rotation of a disc whose normal points radially out at angle `a` (horizontal)."""
    return (math.pi / 2, 0, a + math.pi / 2)


FACE_CAM = (math.radians(45), 0, 0)   # a disc facing the Factorio camera
FACE_SOUTH = (math.pi / 2, 0, 0)       # a disc on a wall facing south (-y)


# ---------------------------------------------------------------- materials

def principled(name, colour, rough=0.4, metallic=0.0, coat=0.0, transmission=0.0, ior=1.45,
               bump=0.0, bump_scale=120.0, subsurface=0.0, sss_scale=0.05):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    if subsurface:
        b.inputs["Subsurface Weight"].default_value = subsurface
        b.inputs["Subsurface Scale"].default_value = sss_scale
    if bump:
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = bump_scale
        tex.inputs["Detail"].default_value = 6
        bmp = nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        links.new(tex.outputs["Fac"], bmp.inputs["Height"])
        links.new(bmp.outputs["Normal"], b.inputs["Normal"])
    c.MATS[name] = m
    return m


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


def stainless():
    """Brushed stainless steel."""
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


def black_glass():
    return principled("black-glass", (0.006, 0.006, 0.010), 0.04, coat=1.0, ior=1.55)


def rubber():
    return c.plain((0.015, 0.015, 0.016), 0.45, "rubber")


def wood():
    return c.plain((0.30, 0.17, 0.08), 0.7, "wood")


def tin():
    return c.metal((0.78, 0.78, 0.80), 0.3, "tin")


def titanium():
    """Cast titanium: grey-blue, satin, a faint as-cast grain."""
    if cached("titanium"):
        return cached("titanium")
    m, nodes, links, b = new_mat("titanium")
    b.inputs["Base Color"].default_value = (*TITANIUM, 1)
    b.inputs["Metallic"].default_value = 1.0
    blotch = nodes.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 12
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value = 0.22
    rough.inputs[4].default_value = 0.42
    links.new(blotch.outputs["Fac"], rough.inputs[0])
    links.new(rough.outputs[0], b.inputs["Roughness"])
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 300
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def ceramic():
    """Investment shell: zircon slurry and stucco sand, white and grainy."""
    return principled("ceramic", (0.88, 0.85, 0.78), 0.92, bump=0.9, bump_scale=140)


def refractory():
    """Refractory brick, mortared."""
    if cached("brick"):
        return cached("brick")
    m, nodes, links, b = new_mat("brick")
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (3, 3, 3)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    brick = nodes.new("ShaderNodeTexBrick")
    brick.inputs["Color1"].default_value = (0.58, 0.30, 0.17, 1)
    brick.inputs["Color2"].default_value = (0.48, 0.24, 0.14, 1)
    brick.inputs["Mortar"].default_value = (0.72, 0.66, 0.56, 1)
    brick.inputs["Scale"].default_value = 3.0
    brick.inputs["Mortar Size"].default_value = 0.015
    links.new(mapping.outputs[0], brick.inputs["Vector"])
    links.new(brick.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.3
    links.new(brick.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def graphite():
    return principled("graphite", (0.12, 0.12, 0.13), 0.6, metallic=0.2, bump=0.2, bump_scale=60)


def sand():
    return principled("sand", (0.78, 0.68, 0.50), 0.95, bump=1.0, bump_scale=500)


def frost():
    """Hoar frost on the cold parts: white, sparkly, lumpy."""
    return principled("frost", (0.86, 0.92, 0.98), 0.5, bump=1.2, bump_scale=320, subsurface=0.3, sss_scale=0.02)


def filter_cloth():
    """Dark filter cloth with frost patches."""
    if cached("cloth"):
        return cached("cloth")
    m, nodes, links, b = new_mat("cloth")
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = 7
    patches.inputs["Detail"].default_value = 6
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.5, (0.13, 0.15, 0.19, 1)
    els[1].position, els[1].color = 0.62, (0.82, 0.88, 0.95, 1)
    links.new(patches.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    weave = nodes.new("ShaderNodeTexNoise")
    weave.inputs["Scale"].default_value = 500
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    links.new(weave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.8
    return m


def crude():
    return principled("crude", (0.012, 0.009, 0.006), 0.05, coat=1.0)


def paint(colour, name, rough=0.45):
    return principled(name, colour, rough, metallic=0.3, coat=0.4)


def paraffin(name="paraffin"):
    return c.wax(PARAFFIN, name, scale=0.12, rough=0.55)


def foundry_wax(name="foundry-wax"):
    return c.wax(FOUNDRY_WAX, name, scale=0.06, rough=0.3)


def slack_wax():
    return c.wax((0.60, 0.46, 0.25), "slack-wax", scale=0.08, rough=0.18)


def micro_wax():
    return c.wax((0.80, 0.46, 0.12), "micro-wax", scale=0.08, rough=0.18)


def petrolatum():
    return c.wax((0.98, 0.85, 0.45), "petrolatum", scale=0.15, rough=0.1)


def cake():
    """Paraffin filter cake: matte, crumbly, chalk white."""
    return principled("cake", (0.95, 0.94, 0.90), 0.9, bump=0.6, bump_scale=90, subsurface=0.2, sss_scale=0.01)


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
    """A glass lens lit from inside (name starts with lamp- or hot-)."""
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


def flowing(name, phase, colours, strength, scale=4.0, sss=True):
    """Molten matter with currents that slide with `phase` (frames loop)."""
    m, nodes, links, b = new_mat(name)
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Location"].default_value = (0.3 * math.cos(2 * math.pi * phase),
                                                0.3 * math.sin(2 * math.pi * phase), 0)
    links.new(coords.outputs["Object"], mapping.inputs[0])
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 4
    n.inputs["Distortion"].default_value = 1.2
    links.new(mapping.outputs[0], n.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (*colours[0], 1)
    els[1].position, els[1].color = 0.8, (*colours[1], 1)
    links.new(n.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    links.new(ramp.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength
    EMISSIVE.append((b.inputs["Emission Strength"], strength))
    if sss:
        b.inputs["Subsurface Weight"].default_value = 1.0
        b.inputs["Subsurface Radius"].default_value = (1.0, 0.6, 0.35)
        b.inputs["Subsurface Scale"].default_value = 0.3
    b.inputs["Roughness"].default_value = 0.08
    return m


def molten_titanium(phase, name="molten-ti", strength=5.0):
    """Molten titanium: white-hot with orange skins drifting on it."""
    return flowing(name, phase, ((1.0, 0.50, 0.14), (1.0, 0.93, 0.72)), strength, scale=6.0, sss=False)


def molten_wax(name, phase, colour=(0.98, 0.72, 0.38), strength=0.5):
    dark = tuple(k * 0.85 for k in colour)
    return flowing(name, phase, (dark, colour), strength)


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


SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g"}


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
    """A digital temperature readout: black glass in a brass bezel, lit segments, a degree dot."""
    box_at((w + 0.05, 0.03, h + 0.05), (x, y + 0.012, z), brass(), bevel=0.008)
    box_at((w, 0.03, h), (x, y, z), black_glass(), bevel=0.004)
    seg = emissive("lamp-" + name, colour, 3.5)
    dw = h * 0.5
    n = len(text)
    for i, ch in enumerate(text):
        digit(ch, x - (n - 1) * dw * 0.65 + i * dw * 1.3 - dw * 0.25, y - 0.017, z, dw, h * 0.72, seg)
    box_at((dw * 0.22, 0.012, dw * 0.22), (x + (n - 1) * dw * 0.65 + dw * 0.55, y - 0.017, z + h * 0.26), seg,
           bevel=0.0)


def gauge(loc, r, rotation, needle, name="gauge"):
    """A brass pressure gauge: ivory dial, red zone, black needle at `needle` (0..1)."""
    def build():
        cyl_at(r, 0.05, (0, 0, 0), brass(), segments=40, bevel=0.01)
        cyl_at(r * 0.84, 0.012, (0, 0, 0.026), c.plain((0.93, 0.90, 0.82), 0.5, "dial"), segments=40)
        for k in range(5):
            a = math.radians(225 - 270 * k / 4)
            box_at((r * 0.04, r * 0.14, 0.006), (r * 0.68 * math.cos(a), r * 0.68 * math.sin(a), 0.034),
                   c.plain((0.05, 0.05, 0.05), 0.5, "ink"), rotation=(0, 0, a - math.pi / 2), bevel=0)
        a = math.radians(225 - 270 * needle)
        box_at((r * 0.7, r * 0.06, 0.008), (r * 0.3 * math.cos(a), r * 0.3 * math.sin(a), 0.04),
               c.plain((0.6, 0.05, 0.04), 0.5, "needle"), rotation=(0, 0, a), bevel=0)
    return group(build, loc, rotation)


def barrel(loc, mat, open_top=False, lying=False):
    """A Nauvis barrel: steel drum, two rolling hoops, a bung on the lid."""
    def build():
        c.cylinder(0.2, 0.56, (0, 0, 0), mat, segments=48, bevel=0.01)
        for z in (0.17, 0.39):
            torus(0.203, 0.012, (0, 0, z), mat, segments=48)
        if open_top:
            c.cylinder(0.185, 0.005, (0, 0, 0.552), crude(), segments=48)
            torus(0.19, 0.012, (0, 0, 0.56), mat, segments=48)
        else:
            c.cylinder(0.035, 0.02, (0.1, 0, 0.56), mat, segments=16)
    rot = (0, math.pi / 2, 0.3) if lying else (0, 0, 0)
    loc = Vector(loc) + (Vector((0.28, 0, 0.2)) if lying else Vector((0, 0, 0)))
    return group(build, loc, rot)


def lit_candle(x, y, z, r, hh, colour, seed, flicker=1.0):
    rr = random.Random(seed)
    mat = c.wax(colour)
    c.cylinder(r, hh, (x, y, z), mat, segments=48)
    c.drips(f"drips-{x:.2f}-{y:.2f}-{z:.2f}", (x, y), r, z + hh, c.wax(colour, f"drip-{x:.2f}-{y:.2f}", scale=0.04),
            rr.randint(3, 6), rr, hh * 0.6)
    tip = c.wick((x, y, z + hh - r * 0.05), max(0.03, r * 0.35), max(0.004, r * 0.035), rr.uniform(-0.2, 0.2))
    c.flame(tip, max(0.13, r * 1.3) * flicker)


def lantern(loc, flicker=1.0):
    """A small brass candle lantern with glass panes."""
    x, y, z = loc
    b = brass()
    c.cylinder(0.09, 0.03, (x, y, z), b, segments=24)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        rod((x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), z), (x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), z + 0.26),
            0.008, b, 8)
    c.cylinder(0.075, 0.24, (x, y, z + 0.02), c.glass(), segments=24)
    c.cylinder(0.1, 0.05, (x, y, z + 0.26), b, segments=24, r_top=0.03)
    torus(0.035, 0.008, (x, y, z + 0.34), b, rotation=(math.pi / 2, 0, 0))
    c.cylinder(0.035, 0.08, (x, y, z + 0.03), c.wax(c.IVORY), segments=16)
    c.flame((x, y, z + 0.11), 0.1 * flicker)


# ---------------------------------------------------------------- blades and wax trees

def blade(mat, span=0.3, chord=0.12, thick=0.035, twist=0.6, root=True):
    """A turbine blade: a twisted, cambered airfoil on a platform and a
    fir-tree root; its span runs along local +z from the platform."""
    bm = bmesh.new()
    rings = []
    N, M = 14, 28
    for i in range(N + 1):
        s = i / N
        z = span * s
        ch = chord * (1 - 0.3 * s)
        th = thick * (1 - 0.45 * s)
        ang = twist * s
        ring = []
        for j in range(M):
            a = 2 * math.pi * j / M
            x = 0.5 * ch * math.cos(a)
            u = 2 * x / ch
            y = 0.5 * th * math.sin(a) * (1.0 if math.sin(a) > 0 else 0.35) + 0.22 * ch * (1 - u * u) * 0.5
            xr = x * math.cos(ang) - y * math.sin(ang)
            yr = x * math.sin(ang) + y * math.cos(ang)
            ring.append(bm.verts.new((xr, yr, z)))
        rings.append(ring)
    for i in range(N):
        for j in range(M):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % M], rings[i + 1][(j + 1) % M], rings[i + 1][j]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    objs = [c.mesh_object("blade", bm, mat)]
    if root:
        objs.append(box_at((chord * 1.2, thick * 2.6, span * 0.06), (0, 0.01, -span * 0.03), mat, bevel=0.004))
        for k in range(3):  # fir-tree root, stepped
            w = chord * (0.8 - 0.15 * k)
            objs.append(box_at((w, thick * (2.2 - 0.4 * k), span * 0.07), (0, 0.01, -span * (0.095 + 0.07 * k)), mat,
                               bevel=0.004))
    return objs


def wax_tree(mat, height=0.75, levels=3, per_level=4, coat=False, seed=1):
    """A wax tree: blade patterns gated onto a central sprue under a pour
    cup (pointing up). `coat`: dipped in ceramic, fatter and grainy."""
    k = 1.0 if not coat else 1.0
    fat = 0.018 if coat else 0.0
    sprue_r = 0.035 + fat
    c.cylinder(sprue_r, height, (0, 0, 0), mat, segments=24)
    c.cylinder(0.05 + fat, 0.1, (0, 0, height), mat, segments=32, r_top=0.1 + fat)
    torus(0.1 + fat, 0.01 + fat * 0.5, (0, 0, height + 0.1), mat, segments=32, minor_segments=8)
    rng = random.Random(seed)
    for lv in range(levels):
        z = height * (0.2 + 0.6 * lv / max(1, levels - 1)) if levels > 1 else height * 0.5
        for i in range(per_level):
            a = 2 * math.pi * (i + 0.5 * (lv % 2)) / per_level + rng.uniform(-0.1, 0.1)
            d = Vector((math.cos(a), math.sin(a), -0.35)).normalized()
            start = Vector((0, 0, z))
            gate_end = start + d * (0.06 + fat)
            rod(start, gate_end, 0.014 + fat * 0.8, mat, 10)
            rot = d.to_track_quat("Z", "Y").to_euler()
            group(lambda: blade(mat, 0.2 * k, 0.085 * k + fat * 1.4, 0.026 + fat * 1.6, root=True),
                  gate_end + d * 0.025, rot)


# ---------------------------------------------------------------- the machines

def vacuum_column(rng, t, spark):
    """Colonne sous vide (4x4): a tall steel distillation column under ivory
    wax lagging, banded at every tray, a sight glass on each band where the
    boiling oil glows amber; two railed brass platforms, a ladder, a candle
    lantern at the top. Crude from Nauvis barrels goes through a fired
    heater (brick, a glowing fire window), a transfer line feeds the foot of
    the column; the overhead vapour line arches to a brass steam-ejector
    train (the vacuum) and a condenser. Slack wax waits on a pallet."""
    body = c.wax(c.IVORY, "vc-body", scale=0.4)
    lag = c.wax((0.92, 0.78, 0.54), "vc-lagging", scale=0.35)
    h = plinth(3.75, body, rng)
    st, b, cu = steel(), brass(), copper()
    cx, cy = -0.45, 0.45
    # skirt and shell
    c.cylinder(0.8, 0.12, (cx, cy, h), iron(), segments=96, bevel=0.02)
    c.cylinder(0.74, 0.4, (cx, cy, h + 0.12), st, segments=96, bevel=0.01)
    for k in range(16):
        a = 2 * math.pi * k / 16
        prism(0.025, 0.03, (cx + 0.77 * math.cos(a), cy + 0.77 * math.sin(a), h + 0.12), st, bevel=0.004)
    z0 = h + 0.52
    sections, pitch = 7, 0.6
    z1 = z0 + sections * pitch
    c.cylinder(0.66, z1 - z0, (cx, cy, z0), st, segments=96)
    for k in range(sections):
        zs = z0 + k * pitch
        c.cylinder(0.70, pitch - 0.04, (cx, cy, zs + 0.02), lag, segments=96)
        torus(0.705, 0.028, (cx, cy, zs + 0.01), st, segments=96, minor_segments=10)
        # sight glass: a brass bezel, glowing amber boiling oil behind it
        a = math.radians(-90 + (28 if k % 2 else -22))
        pos = Vector((cx + 0.71 * math.cos(a), cy + 0.71 * math.sin(a), zs + pitch / 2))
        torus(0.11, 0.024, pos, b, rotation=facing(a), segments=32, minor_segments=8)
        boil = 0.65 + 0.35 * math.sin(2 * math.pi * (t + 0.17 * k))
        cyl_at(0.1, 0.02, pos, lamp(f"lamp-sight-{k}", (1.0, 0.58, 0.18), 3.5 * boil), rotation=facing(a), segments=32)
        for j in range(6):  # bolts on the bezel
            bj = 2 * math.pi * j / 6
            off = Vector((0.135 * math.cos(bj), 0, 0.135 * math.sin(bj)))
            off.rotate(Matrix.Rotation(a + math.pi / 2, 3, "Z"))
            sphere(0.012, pos + off, st, segments=8, rings=6)
    torus(0.705, 0.028, (cx, cy, z1), st, segments=96, minor_segments=10)
    # head, top nozzle
    sphere(0.66, (cx, cy, z1), st, scale=(1, 1, 0.42), segments=64, rings=24)
    c.cylinder(0.14, 0.32, (cx, cy, z1 + 0.18), st, segments=32)
    c.cylinder(0.2, 0.05, (cx, cy, z1 + 0.5), b, segments=32, bevel=0.01)
    # platforms with railings, ladder
    for zp in (z0 + 2 * pitch - 0.02, z1 - 0.3):
        annulus(1.0, 0.7, 0.04, (cx, cy, zp), b)
        torus(1.0, 0.016, (cx, cy, zp + 0.38), b, segments=96, minor_segments=8)
        torus(1.0, 0.012, (cx, cy, zp + 0.2), b, segments=96, minor_segments=8)
        for k in range(14):
            a = 2 * math.pi * k / 14
            rod((cx + math.cos(a), cy + math.sin(a), zp), (cx + math.cos(a), cy + math.sin(a), zp + 0.38), 0.012, b, 8)
        for k in range(4):  # brackets
            a = 2 * math.pi * k / 4 + 0.4
            rod((cx + 0.7 * math.cos(a), cy + 0.7 * math.sin(a), zp - 0.25), (cx + 0.98 * math.cos(a), cy + 0.98 * math.sin(a), zp),
                0.018, b, 8)
    la = math.radians(-138)
    tangent = Vector((-math.sin(la), math.cos(la), 0))
    base = Vector((cx + 0.86 * math.cos(la), cy + 0.86 * math.sin(la), h))
    top_z = z1 - 0.3 + 0.4
    for s in (-1, 1):
        p = base + tangent * 0.13 * s
        rod(p, p + Vector((0, 0, top_z - h)), 0.014, b, 8)
    for k in range(int((top_z - h - 0.15) / 0.16)):
        z = h + 0.15 + 0.16 * k
        rod(base - tangent * 0.13 + Vector((0, 0, z - h)), base + tangent * 0.13 + Vector((0, 0, z - h)), 0.01, b, 8)
    # the candle lantern on the top platform rail, facing the camera
    lantern((cx + 0.98 * math.cos(math.radians(-65)), cy + 0.98 * math.sin(math.radians(-65)), z1 - 0.3 + 0.4),
            0.9 + 0.2 * spark.random())
    # fired heater at the front left: brick box, fire window, stack
    hx, hy = -1.1, -1.05
    c.box((1.0, 0.72, 0.78), (hx, hy, h), refractory(), bevel=0.02)
    c.box((1.06, 0.78, 0.06), (hx, hy, h + 0.78), iron(), bevel=0.01)
    box_at((0.46, 0.04, 0.28), (hx, hy - 0.365, h + 0.36), iron(), bevel=0.01)
    fire = 0.75 + 0.25 * math.sin(2 * math.pi * t) + 0.15 * (spark.random() - 0.5)
    box_at((0.38, 0.02, 0.2), (hx, hy - 0.386, h + 0.36), lamp("hot-fire", (1.0, 0.42, 0.1), 4.0 * fire), bevel=0.004)
    for k in range(4):  # window bars
        x = hx - 0.15 + 0.1 * k
        rod((x, hy - 0.4, h + 0.26), (x, hy - 0.4, h + 0.46), 0.008, iron(), 6)
    c.cylinder(0.11, 0.9, (hx - 0.28, hy + 0.2, h + 0.84), iron(), segments=24)
    c.cylinder(0.14, 0.05, (hx - 0.28, hy + 0.2, h + 1.74), iron(), segments=24)
    gauge((hx + 0.3, hy - 0.37, h + 0.62), 0.1, FACE_SOUTH, 0.62)
    # crude inlet from the west into the heater; transfer line into the column foot
    w_in = pipe_stub(-1.5, 0.5, "W", z=h + 0.12)
    curve_path([tuple(w_in), (-1.55, -0.55, h + 0.35), (hx - 0.45, hy + 0.1, h + 0.5)], 0.07, cu, "crude-in")
    curve_path([(hx + 0.3, hy + 0.2, h + 0.78), (hx + 0.5, hy + 0.55, h + 1.05), (cx - 0.1, cy - 0.68, h + 0.9)],
               0.075, cu, "transfer")
    torus(0.1, 0.02, (cx - 0.1, cy - 0.7, h + 0.9), b, rotation=(math.pi / 2, 0, 0))
    # overhead vapour line over to the ejectors and condenser at the right
    ex, ey = 1.3, 1.05
    curve_path([(cx, cy, z1 + 0.5), (cx + 0.3, cy, z1 + 0.85), (ex - 0.4, ey - 0.1, z1 + 0.75), (ex, ey, z1 - 0.2)],
               0.09, cu, "vapour")
    # steam ejector train: brass cones on a barometric condenser
    bc_top = h + 2.2
    c.cylinder(0.26, bc_top - h - 0.2, (ex, ey, h + 0.2), st, segments=48, bevel=0.01)
    sphere(0.26, (ex, ey, bc_top), st, scale=(1, 1, 0.5))
    c.box((0.7, 0.7, 0.2), (ex, ey, h), iron(), bevel=0.02)
    for k, (dz, length) in enumerate(((0.4, 0.75), (1.15, 0.55))):
        z = bc_top + dz - 0.2
        tip = Vector((ex - 0.15, ey - 0.42, z + length * 0.6))
        rod((ex, ey, z), tip, 0.075, b)
        group(lambda: c.cylinder(0.16, 0.34, (0, 0, 0), b, segments=32, r_top=0.07), tip,
              (tip - Vector((ex, ey, z))).to_track_quat("Z", "Y").to_euler())
        sphere(0.12, tip, b)
        rod(tip, tip + Vector((0, 0, 0.25)), 0.04, b, 12)
    c.cylinder(0.09, z1 - 0.2 - bc_top, (ex, ey, bc_top), b, segments=24)
    gauge((ex - 0.05, ey - 0.3, bc_top - 0.25), 0.11, FACE_CAM, 0.12)  # deep vacuum
    # overhead condenser: horizontal shell along y, copper water lines
    kx, ky, kz = 1.25, -0.15, h + 1.15
    cyl_at(0.27, 1.2, (kx, ky, kz), st, rotation=(math.pi / 2, 0, 0), segments=48, bevel=0.02)
    for y in (ky - 0.6, ky + 0.6):
        cyl_at(0.3, 0.06, (kx, y, kz), b, rotation=(math.pi / 2, 0, 0), segments=48, bevel=0.01)
    for y in (ky - 0.4, ky + 0.4):
        c.box((0.5, 0.16, kz - 0.18 - h), (kx, y, h), iron(), bevel=0.02)
    curve_path([(cx + 0.66, cy - 0.2, z0 + 3.2), (0.7, 0.1, z0 + 2.6), (kx, ky + 0.3, kz + 0.27)], 0.06, cu, "draw-1")
    curve_path([(cx + 0.66, cy - 0.3, z0 + 1.7), (0.85, -0.2, z0 + 1.3), (kx - 0.1, ky - 0.2, kz + 0.27)], 0.05, cu,
               "draw-2")
    curve_path([(kx + 0.25, ky - 0.3, kz), (1.55, -0.7, h + 0.6), (1.45, -1.0, h + 0.15)], 0.04, cu, "water")
    # Nauvis barrels at the front
    drum = paint((0.34, 0.36, 0.40), "barrel")
    barrel((0.15, -1.35, h), drum)
    barrel((0.6, -1.5, h), drum, open_top=True)
    barrel((0.25, -0.85, h), drum, lying=True)
    # slack wax on a pallet at the front right
    c.box((0.7, 0.55, 0.08), (1.35, -1.3, h), wood(), bevel=0.01)
    sw = slack_wax()
    for i in range(3):
        for j in range(2):
            c.box((0.3, 0.24, 0.1), (1.2 + 0.32 * j - 0.02 * i, -1.42 + 0.27 * (i % 2), h + 0.08 + 0.1 * i), sw,
                  bevel=0.03)
    light((cx, cy - 1.0, z0 + 2.2), 40, (1.0, 0.62, 0.3), 0.6)


def dewaxer(rng, t, spark):
    """Déshuileuse (3x3): a rotary drum vacuum filter in its trough of chilled
    slurry; the frosted drum turns, white paraffin cake builds over it and a
    doctor blade peels it off in a curling sheet that breaks into flakes on
    a conveyor to the paraffin bin. Behind, the chiller (frosted coil, ice
    blue readout at -20) and the solvent tank; the soft cuts, amber
    microcrystalline and yellow petrolatum, wait at the side."""
    body = c.wax(c.IVORY, "dw-body", scale=0.4)
    h = plinth(2.75, body, rng)
    st, b, cu, fr = steel(), brass(), copper(), frost()
    # chiller and solvent tank at the back
    bx, by = -0.75, 0.95
    box_at((0.95, 0.5, 1.05), (bx, by, h + 0.525), iron())
    box_at((0.85, 0.03, 0.4), (bx, by - 0.255, h + 0.8), black_glass(), bevel=0.01)
    readout(bx - 0.1, by - 0.28, h + 0.85, "-20", ICE, "chiller-readout", w=0.42, h=0.17)
    blink = (int(t * FRAMES) // 4) % 2 == 0
    sphere(0.03, (bx + 0.26, by - 0.28, h + 0.9), lamp("lamp-ice", ICE, 2.6))
    sphere(0.03, (bx + 0.26, by - 0.28, h + 0.78), lamp("lamp-run", GREEN, 2.6 if blink else 0.4))
    helix((bx, by + 0.02), 0.3, h + 1.07, h + 1.35, 4, 0.04, fr, "chiller-coil")
    c.cylinder(0.05, 0.3, (bx, by + 0.02, h + 1.05), fr, segments=16)
    tx, ty = 0.82, 1.0
    c.cylinder(0.3, 1.25, (tx, ty, h), stainless(), segments=64, bevel=0.02)
    sphere(0.3, (tx, ty, h + 1.25), stainless(), scale=(1, 1, 0.4))
    c.cylinder(0.315, 0.32, (tx, ty, h), fr, segments=64, bevel=0.03)
    gauge((tx, ty - 0.31, h + 0.85), 0.09, FACE_SOUTH, 0.18)
    # trough and slurry
    dx, dy = -0.12, 0.2
    dz = h + 0.6
    R, L = 0.48, 1.6
    c.box((L + 0.2, 1.0, 0.42), (dx, dy, h), st, bevel=0.02)
    c.box((L + 0.1, 0.9, 0.01), (dx, dy, h + 0.41), c.liquid((0.72, 0.70, 0.64), "slurry", scale=0.1), bevel=0.0)
    # drum: frosted filter cloth, end plates, axle on bearings
    cloth = filter_cloth()
    cyl_at(R, L, (dx, dy, dz), cloth, rotation=(0, math.pi / 2, 0), segments=96)
    rot = 2 * (2 * math.pi / 24) * t
    for k in range(24):  # cloth wires: they show the drum turning
        a = 2 * math.pi * k / 24 + rot
        p = Vector((dx, dy + (R + 0.006) * math.cos(a), dz + (R + 0.006) * math.sin(a)))
        rod(p - Vector((L / 2, 0, 0)), p + Vector((L / 2, 0, 0)), 0.008, st, 6)
    for s in (-1, 1):
        cyl_at(R + 0.03, 0.05, (dx + s * (L / 2 + 0.02), dy, dz), st, rotation=(0, math.pi / 2, 0), segments=96,
               bevel=0.01)
        for k in range(6):  # spokes on the end plates
            a = 2 * math.pi * k / 6 + rot
            p0 = Vector((dx + s * (L / 2 + 0.05), dy, dz))
            rod(p0, p0 + Vector((0, 0.4 * math.cos(a), 0.4 * math.sin(a))), 0.018, b, 8)
        cyl_at(0.08, 0.25, (dx + s * (L / 2 + 0.15), dy, dz), st, rotation=(0, math.pi / 2, 0), segments=24)
        c.box((0.16, 0.3, dz - h - 0.05), (dx + s * (L / 2 + 0.2), dy, h), iron(), bevel=0.02)
        cyl_at(0.11, 0.14, (dx + s * (L / 2 + 0.2), dy, dz), fr, rotation=(0, math.pi / 2, 0), segments=24)
    # drive motor and gear at the left end
    cyl_at(0.12, 0.24, (dx - L / 2 - 0.2, dy - 0.34, h + 0.2), iron(), rotation=(0, math.pi / 2, 0), segments=32)
    torus(0.16, 0.025, (dx - L / 2 - 0.12, dy, dz), b, rotation=(0, math.pi / 2, rot * 3))
    # cake: white paraffin from out of the slurry (back) over the top to the blade (front)
    a0, a1 = math.radians(-18), math.radians(152)
    bm = bmesh.new()
    n = 48
    rows = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        row = []
        for r in (R + 0.008, R + 0.06):
            for x in (-L / 2 + 0.03, L / 2 - 0.03):
                row.append(bm.verts.new((dx + x, dy + r * math.cos(a), dz + r * math.sin(a))))
        rows.append(row)
    for i in range(n):
        p, q = rows[i], rows[i + 1]
        for f in ((0, 1), (2, 3), (0, 2), (1, 3)):
            i0, i1 = f
            bm.faces.new((p[i0], p[i1], q[i1], q[i0]) if f in ((0, 1), (1, 3)) else (p[i1], p[i0], q[i0], q[i1]))
    bm.faces.new((rows[0][0], rows[0][1], rows[0][3], rows[0][2]))
    bm.faces.new((rows[-1][2], rows[-1][3], rows[-1][1], rows[-1][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ck = cake()
    c.mesh_object("cake", bm, ck)
    for k in range(24):  # cracks in the cake, turning with the drum
        a = 2 * math.pi * k / 24 + rot + math.pi / 24
        a = math.atan2(math.sin(a), math.cos(a))
        if a0 + 0.05 < a < a1 - 0.05:
            p = Vector((dx, dy + (R + 0.058) * math.cos(a), dz + (R + 0.058) * math.sin(a)))
            rod(p - Vector((L / 2 - 0.05, 0, 0)), p + Vector((L / 2 - 0.05, 0, 0)), 0.007,
                c.wax((0.78, 0.78, 0.76), "cake-crack", scale=0.03, rough=0.9), 6)
    # doctor blade and the peeling sheet
    ab = math.radians(158)
    bp = Vector((dx, dy + (R + 0.08) * math.cos(ab), dz + (R + 0.08) * math.sin(ab)))
    box_at((L, 0.05, 0.2), bp, st, rotation=(math.radians(-30), 0, 0), bevel=0.01)
    bm = bmesh.new()
    sheet = []
    m = 12
    start = Vector((0, dy + (R + 0.03) * math.cos(a1), dz + (R + 0.03) * math.sin(a1)))
    for i in range(m + 1):
        s = i / m
        y = start.y - 0.32 * s - 0.04 * math.sin(math.pi * s)
        z = start.z + 0.05 * math.sin(math.pi * s * 0.8) - 0.38 * s * s
        sheet.append([bm.verts.new((dx + x, y, z)) for x in (-L / 2 + 0.05, L / 2 - 0.05)])
    for i in range(m):
        bm.faces.new((sheet[i][0], sheet[i][1], sheet[i + 1][1], sheet[i + 1][0]))
    end = sheet[-1][0].co.copy()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.02)
    c.mesh_object("peel", bm, ck)
    # flakes falling into the conveyor and riding it east to the bin
    cy_ = -0.78
    cz = h + 0.1
    c.box((L + 0.45, 0.32, 0.08), (dx + 0.25, cy_, h), st, bevel=0.01)
    for s in (-1, 1):
        c.box((L + 0.45, 0.03, 0.14), (dx + 0.25, cy_ + s * 0.16, h), st, bevel=0.005)
    frng = random.Random(4)
    for k in range(10):
        u = (k / 10 + t) % 1.0
        x = dx - L / 2 + 0.15 + frng.uniform(0, L - 0.3)
        p = Vector((x, end.y - 0.02 - 0.16 * u, end.z - (end.z - cz - 0.03) * u))
        box_at((0.09, 0.06, 0.012), p, ck, rotation=(frng.uniform(0, 3), frng.uniform(0, 3), frng.uniform(0, 3)),
               bevel=0.004)
    for k in range(14):
        u = (k / 14 + t) % 1.0
        x = dx - L / 2 + 0.1 + u * (L + 0.25)
        box_at((0.1, 0.08, 0.015), (x, cy_ + frng.uniform(-0.08, 0.08), cz + 0.01), ck,
               rotation=(0, 0, frng.uniform(0, 3)), bevel=0.004)
    # paraffin bin at the east end of the conveyor
    px = 1.08
    c.box((0.42, 0.5, 0.3), (px, cy_ + 0.05, h), tin(), bevel=0.02)
    pf = paraffin()
    for i in range(3):
        c.box((0.34, 0.2, 0.06), (px, cy_ - 0.05 + 0.21 * (i % 2), h + 0.3 + 0.06 * i), pf, bevel=0.015)
    # microcrystalline tub and petrolatum jar at the right
    # in the light along the front: the microcrystalline tub, the petrolatum jar
    c.cylinder(0.17, 0.16, (-0.55, -1.15, h), tin(), segments=48, bevel=0.01)
    c.cylinder(0.155, 0.15, (-0.55, -1.15, h + 0.02), micro_wax(), segments=48)
    c.cylinder(0.13, 0.22, (-0.12, -1.15, h), c.glass(), segments=48)
    c.cylinder(0.122, 0.19, (-0.12, -1.15, h + 0.01), petrolatum(), segments=48)
    sphere(0.095, (-0.12, -1.15, h + 0.2), petrolatum(), scale=(1, 1, 0.5))
    lantern((-1.08, -1.1, h), 0.9 + 0.2 * spark.random())
    # vacuum pump on the right: iron casing, motor, belt guard
    c.box((0.32, 0.5, 0.3), (1.12, 0.05, h), iron(), bevel=0.03)
    cyl_at(0.12, 0.3, (1.12, -0.32, h + 0.18), iron(), rotation=(math.pi / 2, 0, 0), segments=32, bevel=0.01)
    cyl_at(0.125, 0.1, (1.12, -0.3, h + 0.18), c.metal(COPPER, 0.3, "motor-band"), rotation=(math.pi / 2, 0, 0),
           segments=32)
    gauge((1.12, -0.21, h + 0.42), 0.08, FACE_CAM, 0.1)
    # frosted solvent and vacuum lines
    curve_path([(dx + L / 2 + 0.28, dy, dz), (0.75, dy + 0.3, dz + 0.2), (tx - 0.1, ty - 0.2, h + 1.05)], 0.05, cu,
               "vacuum")
    curve_path([(dx + L / 2 + 0.28, dy, dz), (0.75, dy + 0.3, dz + 0.2), (tx - 0.1, ty - 0.2, h + 1.05)], 0.062, fr,
               "vacuum-frost")
    curve_path([(bx + 0.3, by - 0.1, h + 0.3), (bx + 0.4, dy + 0.45, h + 0.3), (dx - 0.3, dy + 0.45, h + 0.4)], 0.045,
               fr, "solvent")
    light((dx, dy - 0.3, dz + 0.9), 18, (0.75, 0.88, 1.0), 0.4)


def foundry(rng, t, spark):
    """Fonderie à la cire perdue (5x5), the monument of act III, read from
    back to front like the trade: wax pattern trees hanging on a brass rack
    and ceramic-coated shells drying on a shelf; the slurry dipping tank
    where a gantry dips a tree; the wax press that injects the patterns; the
    dewax autoclave (bolted door, hand wheel, gauge) whose recovered wax runs
    out into a honey tray; and the crucible: copper induction coil round a
    tilted crucible pouring white-hot titanium into a glowing shell, sparks
    flying. Finished titanium castings wait on a pallet."""
    body = c.wax(c.IVORY, "fd-body", scale=0.4)
    h = plinth(4.75, body, rng, height=0.3)
    st, b, cu = steel(), brass(), copper()
    fw, cer = foundry_wax(), ceramic()
    # ---- pattern rack (back left)
    ry = 1.7
    for x in (-2.1, -0.35):
        c.cylinder(0.12, 0.05, (x, ry, h), b, segments=24)
        c.cylinder(0.04, 1.95, (x, ry, h), b, segments=16)
    rod((-2.1, ry, h + 1.95), (-0.35, ry, h + 1.95), 0.04, b)
    for x in (-2.1, -0.35):
        sphere(0.06, (x, ry, h + 1.95), b)
    for i, x in enumerate((-1.82, -1.45, -1.08, -0.72)):
        rod((x, ry, h + 1.95), (x, ry, h + 1.82), 0.008, st, 6)
        group(lambda i=i: wax_tree(fw, 0.62, 3, 4, seed=10 + i), (x, ry, h + 1.82), (math.pi, 0, 0.3 * i), 0.95)
    # drying shelf with ceramic shells, cup down
    sy = 0.95
    c.box((1.75, 0.5, 0.06), (-1.3, sy, h + 0.3), wood(), bevel=0.01)
    for x in (-2.1, -0.5):
        for dy_ in (-0.2, 0.2):
            c.box((0.05, 0.05, 0.3), (x + (0.05 if x < 0 else -0.05), sy + dy_, h), wood(), bevel=0.005)
    for i, x in enumerate((-1.85, -1.3, -0.78)):
        group(lambda i=i: wax_tree(cer, 0.58, 3, 4, coat=True, seed=20 + i), (x, sy, h + 0.36 + 0.7 * 0.92),
              (math.pi, 0, 0.4 + 0.5 * i), 0.92)
    # ---- slurry dipping tank and gantry (back right)
    dx, dy = 1.3, 1.25
    tub((dx, dy), 0.56, 0.62, h, h + 0.62, stainless(), stainless())
    slurry = flowing("slurry", t, ((0.80, 0.78, 0.72), (0.93, 0.91, 0.86)), 0.0, scale=3.0, sss=False)
    slurry.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.25
    level = h + 0.5
    c.cylinder(0.56, 0.01, (dx, dy, level), slurry, segments=96)
    # slow stirrer paddle
    pa = 2 * math.pi * t
    rod((dx + 0.35 * math.cos(pa), dy + 0.35 * math.sin(pa), level - 0.1),
        (dx + 0.35 * math.cos(pa), dy + 0.35 * math.sin(pa), level + 0.15), 0.015, st, 8)
    gx, gy = dx + 0.55, dy + 0.62
    c.box((0.3, 0.3, 0.08), (gx, gy, h), iron(), bevel=0.02)
    c.cylinder(0.06, 2.15, (gx, gy, h), st, segments=24)
    rod((gx, gy, h + 2.1), (dx, dy, h + 2.1), 0.045, st)
    rod((gx, gy, h + 1.75), (gx - 0.35, gy - 0.4, h + 2.08), 0.025, st)
    c.box((0.14, 0.14, 0.12), (dx, dy, h + 2.0), iron(), bevel=0.01)
    dip = 0.15 * (1 + math.cos(2 * math.pi * t))  # the tree goes in and comes out
    tree_top = level + 0.72 * 0.95 - 0.35 + dip
    rod((dx, dy, h + 2.0), (dx, dy, tree_top), 0.008, st, 6)
    group(lambda: wax_tree(cer, 0.6, 3, 4, coat=True, seed=30), (dx, dy, tree_top), (math.pi, 0, 0.2), 0.95)
    # stucco sand bed beside it
    c.box((0.62, 0.5, 0.32), (0.25, 1.75, h), st, bevel=0.02)
    c.box((0.54, 0.42, 0.01), (0.25, 1.75, h + 0.32), sand(), bevel=0.0)
    srng = random.Random(8)
    for _ in range(30):
        sphere(0.015, (0.25 + srng.uniform(-0.25, 0.25), 1.75 + srng.uniform(-0.18, 0.18), h + 0.33), sand(),
               segments=6, rings=4)
    # ---- wax injection press (centre)
    ix, iy = 0.15, 0.25
    c.box((0.66, 0.5, 0.42), (ix, iy, h), iron(), bevel=0.02)
    for sx in (-1, 1):
        c.cylinder(0.035, 0.6, (ix + sx * 0.25, iy + 0.12, h + 0.42), st, segments=16)
    c.box((0.66, 0.34, 0.1), (ix, iy + 0.12, h + 1.02), iron(), bevel=0.02)
    c.cylinder(0.1, 0.35, (ix, iy + 0.12, h + 1.12), st, segments=24)
    c.box((0.46, 0.3, 0.1), (ix, iy + 0.12, h + 0.42), st, bevel=0.01)  # the die, open
    group(lambda: blade(fw, 0.3, 0.12, 0.035), (ix - 0.05, iy - 0.05, h + 0.55), (0, math.radians(80), 0.2))
    # the green wax pot on top
    tub((ix + 0.05, iy + 0.12), 0.13, 0.15, h + 1.47, h + 1.72, stainless(), stainless())
    c.cylinder(0.13, 0.01, (ix + 0.05, iy + 0.12, h + 1.65), molten_wax("molten-foundry-wax", t, (0.30, 0.66, 0.58),
                                                                         0.35), segments=48)
    gauge((ix + 0.22, iy - 0.25, h + 0.3), 0.08, FACE_SOUTH, 0.55)
    # fresh patterns on the tray in front of the press
    c.box((0.5, 0.3, 0.04), (ix, iy - 0.45, h), tin(), bevel=0.01)
    for k in range(2):
        group(lambda: blade(fw, 0.26, 0.1, 0.03), (ix - 0.12 + 0.22 * k, iy - 0.45, h + 0.06),
              (math.radians(90), 0, math.radians(90 + 15 * k)))
    # ---- dewax autoclave (front right): axis along y, door to the south
    ax, ay, az = 1.45, -0.62, h + 0.56
    AL = 1.25
    shell = stainless()
    cyl_at(0.46, AL, (ax, ay, az), shell, rotation=(math.pi / 2, 0, 0), segments=96, bevel=0.02)
    for y in (ay + AL / 2 - 0.1, ay - AL / 2 + 0.05):
        cyl_at(0.49, 0.08, (ax, y, az), st, rotation=(math.pi / 2, 0, 0), segments=96, bevel=0.01)
    for y in (ay - 0.2, ay + 0.2):
        cyl_at(0.475, 0.06, (ax, y, az), b, rotation=(math.pi / 2, 0, 0), segments=96, bevel=0.01)
    for y in (ay - 0.4, ay + 0.4):
        c.box((0.7, 0.18, az - h - 0.25), (ax, y, h), iron(), bevel=0.02)
    door_y = ay - AL / 2 - 0.02
    sphere(0.46, (ax, door_y, az), shell, scale=(1, 0.3, 1), segments=64, rings=24)
    torus(0.47, 0.04, (ax, door_y, az), iron(), rotation=FACE_SOUTH, segments=96, minor_segments=10)
    for k in range(18):
        a = 2 * math.pi * k / 18
        cyl_at(0.022, 0.06, (ax + 0.47 * math.cos(a), door_y - 0.05, az + 0.47 * math.sin(a)), b,
               rotation=FACE_SOUTH, segments=8)
    wheel = (ax, door_y - 0.18, az)
    torus(0.17, 0.022, wheel, b, rotation=FACE_SOUTH, segments=48, minor_segments=8)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        rod(wheel, (ax + 0.17 * math.cos(a), door_y - 0.18, az + 0.17 * math.sin(a)), 0.014, b, 8)
    rod(wheel, (ax, door_y - 0.1, az), 0.03, b, 12)
    gauge((ax - 0.18, ay - 0.2, az + 0.55), 0.1, FACE_CAM, 0.7)
    rod((ax - 0.18, ay - 0.2, az + 0.42), (ax - 0.18, ay - 0.2, az + 0.55), 0.015, b, 8)
    c.cylinder(0.05, 0.22, (ax + 0.18, ay + 0.3, az + 0.42), b, segments=16)   # safety valve
    sphere(0.06, (ax + 0.18, ay + 0.3, az + 0.66), b)
    blink = (int(t * FRAMES) // 4) % 2 == 0
    sphere(0.035, (ax + 0.33, door_y + 0.05, az + 0.3), lamp("lamp-autoclave", AMBER, 2.6 if blink else 0.5))
    # steam in, from the back
    curve_path([(ax + 0.3, ay + AL / 2, az + 0.2), (ax + 0.6, ay + AL / 2 + 0.3, az + 0.1), (2.0, 0.5, h + 0.2)], 0.05,
               cu, "steam")
    # recovered wax out of the bottom into a honey tray
    honey = c.liquid((0.82, 0.50, 0.12), "recovered-wax", scale=0.2)
    rod((ax - 0.25, ay - 0.3, az - 0.38), (ax - 0.55, ay - 0.95, h + 0.28), 0.03, cu, 10)
    c.box((0.55, 0.42, 0.1), (ax - 0.7, -1.95, h), tin(), bevel=0.01)
    c.box((0.5, 0.37, 0.01), (ax - 0.7, -1.95, h + 0.09), honey, bevel=0.0)
    c.cylinder(0.012, 0.15, (ax - 0.55, -1.75, h + 0.12), honey, segments=8)
    # ---- crucible furnace (front left)
    fx, fy = -1.35, -0.75
    c.box((1.7, 1.35, 0.32), (fx + 0.2, fy, h), refractory(), bevel=0.02)
    pz = h + 0.32
    cz = pz + 1.35
    for s in (-1, 1):
        c.box((0.1, 0.1, cz - pz + 0.08), (fx, fy + s * 0.55, pz), stainless(), bevel=0.015)
        cyl_at(0.08, 0.12, (fx, fy + s * 0.5, cz), b, rotation=(math.pi / 2, 0, 0), segments=24)
    cyl_at(0.12, 0.12, (fx, fy - 0.68, cz), b, rotation=(math.pi / 2, 0, 0), segments=24)  # tilt gear
    torus(0.14, 0.02, (fx, fy - 0.7, cz), b, rotation=FACE_SOUTH, segments=32)
    tilt = math.radians(52)

    def crucible():
        lathe([(0, -0.35), (0.34, -0.35), (0.37, -0.3), (0.38, 0.35), (0.33, 0.35), (0.3, -0.27), (0, -0.27)],
              graphite())
        for k in range(2):  # trunnion collar
            torus(0.39, 0.03, (0, 0, -0.1 + 0.25 * k), iron(), segments=64)
        helix((0, 0), 0.44, -0.3, 0.25, 6, 0.032, cu, "crucible-coil")
        c.cylinder(0.3, 0.01, (0, 0, 0.22), molten_titanium(t, "molten-ti-pool", 4.0), segments=64)
        with only_glow():
            halo = emissive("glow-coil", (1.0, 0.45, 0.12), 1.8 + 0.4 * math.sin(2 * math.pi * t), alpha=0.35)
            helix((0, 0), 0.44, -0.3, 0.25, 6, 0.07, halo, "coil-halo")
        rod((0.38, 0, 0.3), (0.47, 0, 0.36), 0.05, graphite(), 12)   # pouring lip
    group(crucible, (fx, fy, cz), (0, tilt, 0))
    # coil leads to a capacitor bank and power box behind the furnace
    for k in range(2):
        curve_path([(fx - 0.35, fy + 0.1 * k, cz - 0.2), (fx - 0.7, fy + 0.3 + 0.1 * k, pz + 0.2),
                    (fx - 0.65, fy + 0.62, pz + 0.05)], 0.03, cu, "lead")
    box_at((0.4, 0.3, 0.7), (fx - 0.62, fy + 0.72, h + 0.35), iron())
    readout(fx - 0.62, fy + 0.72 - 0.17, h + 0.5, "1668", AMBER, "melt-readout", w=0.34, h=0.11)
    # the pour: from the lip into the shell's cup
    lip = Vector((fx, fy, cz)) + Matrix.Rotation(tilt, 3, "Y") @ Vector((0.47, 0, 0.36))
    mx, my = lip.x + 0.22, fy
    flask_top = pz + 0.5
    c.cylinder(0.28, 0.48, (mx, my, pz), st, segments=48, bevel=0.01)
    c.cylinder(0.25, 0.01, (mx, my, pz + 0.48), sand(), segments=48)
    heat = 0.8 + 0.2 * math.sin(2 * math.pi * t)
    c.cylinder(0.1, 0.12, (mx, my, flask_top - 0.04), lamp("hot-shell", (1.0, 0.42, 0.12), 4.0 * heat), segments=32,
               r_top=0.16)
    c.cylinder(0.11, 0.01, (mx, my, flask_top + 0.075), molten_titanium(t, "molten-ti-cup", 4.0), segments=32)
    with only_glow():
        wob = 1.0 + 0.15 * math.sin(4 * math.pi * t)
        pts = []
        for i in range(9):
            s = i / 8
            pts.append((lip.x + (mx - lip.x) * (1 - (1 - s) ** 2), my, lip.z + (flask_top + 0.06 - lip.z) * s))
        stream = curve_path(pts, 0.03 * wob, molten_titanium(t + 0.25, "molten-ti-stream", 6.0), "stream")
        stream.visible_shadow = False
        halo = curve_path(pts, 0.07 * wob, emissive("glow-stream-halo", (1.0, 0.6, 0.25), 1.2, alpha=0.3), "halo")
        halo.visible_shadow = False
        for _ in range(10):  # sparks off the cup
            a = spark.uniform(0, 2 * math.pi)
            r = spark.uniform(0.08, 0.35)
            sphere(0.012, (mx + r * math.cos(a), my + r * math.sin(a), flask_top + 0.06 + spark.uniform(0.0, 0.3)),
                   emissive("glow-spark", (1.0, 0.85, 0.5), 8.0), segments=6, rings=4)
    # a second shell cooling, dull red
    c.cylinder(0.18, 0.4, (-0.5, -0.25, pz), st, segments=48, bevel=0.01)
    c.cylinder(0.06, 0.08, (-0.5, -0.25, pz + 0.4), lamp("hot-shell-cool", (0.8, 0.18, 0.05), 1.2),
               segments=32, r_top=0.1)
    # ---- finished titanium castings on a pallet (front centre)
    px, py = -0.25, -1.75
    c.box((0.95, 0.6, 0.08), (px, py, h), wood(), bevel=0.01)
    ti = titanium()
    group(lambda: wax_tree(ti, 0.5, 2, 4, seed=40), (px - 0.18, py + 0.02, h + 0.08), (0, 0, 0.5), 0.95)
    for k in range(2):
        group(lambda: blade(ti, 0.3, 0.12, 0.035), (px + 0.22, py - 0.12 + 0.24 * k, h + 0.12),
              (math.radians(90), 0, math.radians(70 + 30 * k)))
    # Waxo's touch: candles burning on the corners
    lit_candle(-2.1, -2.05, h, 0.12, 0.45, c.IVORY, 51, 0.9 + 0.2 * spark.random())
    lit_candle(2.05, 2.05, h, 0.1, 0.35, c.HONEY, 52, 0.9 + 0.2 * spark.random())
    lit_candle(2.1, -2.05, h, 0.09, 0.3, CARNAUBA, 53, 0.9 + 0.2 * spark.random())
    light((mx, my - 0.3, flask_top + 0.5), 60, (1.0, 0.55, 0.22), 0.3)
    light((0.0, 0.0, h + 2.6), 25, (1.0, 0.75, 0.5), 1.5)


# name: (build, size, canvas tiles, moving parts (colour frames), glow frames)
BUILDINGS = {
    "wax-o-vacuum-column": (vacuum_column, 4, 14, False, True),
    "wax-o-dewaxer": (dewaxer, 3, 8, True, True),
    "wax-o-lost-wax-foundry": (foundry, 5, 13, True, True),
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
            scene, ground = setup_projection(name, frame / FRAMES, frame, canvas)
            if moving:
                pass_colour(scene, ground, os.path.join(out, "color-%02d.png" % frame), 96)
            pass_glow(scene, ground, os.path.join(out, "glow-%02d.png" % frame), 32)


# ---------------------------------------------------------------- item icons

def icon_slack_wax():
    """Gatsch: soft, oily, tan wax in crumbly lumps on a slab."""
    sw = slack_wax()
    c.box((1.0, 0.7, 0.22), (0, 0, 0), sw, bevel=0.08)
    rng = random.Random(3)
    mb = bpy.data.metaballs.new("slack-lumps")
    mb.resolution, mb.render_resolution = 0.04, 0.015
    c.link(bpy.data.objects.new("slack-lumps", mb))
    mb.materials.append(sw)
    for _ in range(26):
        el = mb.elements.new()
        el.co = (rng.uniform(-0.4, 0.4), rng.uniform(-0.28, 0.28), 0.22 + rng.uniform(0.0, 0.12))
        el.radius = rng.uniform(0.1, 0.18)
    oil = c.liquid((0.42, 0.28, 0.10), "slack-oil", scale=0.05)
    sphere(0.12, (0.42, -0.36, 0.01), oil, scale=(1.6, 1, 0.08))


def paraffin_slab(loc, rotation=(0, 0, 0), mat=None):
    def build():
        m = mat or paraffin()
        c.box((0.9, 0.55, 0.16), (0, 0, 0), m, bevel=0.05)
        c.box((0.76, 0.42, 0.02), (0, 0, 0.15), principled("paraffin-recess", (0.93, 0.91, 0.85), 0.7,
                                                            subsurface=0.3, sss_scale=0.01), bevel=0.02)
    return group(build, loc, rotation)


def icon_paraffin():
    paraffin_slab((0, 0, 0))
    paraffin_slab((0.06, 0.04, 0.17), (0, 0, 0.12))
    paraffin_slab((-0.03, -0.02, 0.34), (0, 0, -0.08))


def icon_micro():
    """Microcrystalline wax: a slab of tacky amber wax, its top pulled into
    soft folds (it never crystallises flat), a torn lump beside it."""
    m = micro_wax()
    c.box((0.95, 0.6, 0.22), (0, 0, 0), m, bevel=0.07)
    rng = random.Random(6)
    for name, centre, count, spread, rad in (("micro-lump", (0.52, -0.44, 0.07), 9, (0.12, 0.08), (0.08, 0.12)),
                                             ("micro-lump-2", (-0.35, -0.5, 0.05), 5, (0.06, 0.05), (0.06, 0.09))):
        mb = bpy.data.metaballs.new(name)
        mb.resolution, mb.render_resolution = 0.04, 0.012
        c.link(bpy.data.objects.new(name, mb))
        mb.materials.append(m)
        for _ in range(count):
            el = mb.elements.new()
            el.co = (centre[0] + rng.uniform(-spread[0], spread[0]), centre[1] + rng.uniform(-spread[1], spread[1]),
                     centre[2] + rng.uniform(0, 0.05))
            el.radius = rng.uniform(*rad)


def icon_petrolatum():
    """Vaseline: a glass jar of soft yellow jelly, a swirl on top, tin lid beside."""
    jar = c.glass()
    c.cylinder(0.4, 0.62, (0, 0, 0), jar, segments=96, bevel=0.03)
    c.cylinder(0.37, 0.56, (0, 0, 0.03), petrolatum(), segments=96)
    for k, (r, z) in enumerate(((0.3, 0.6), (0.2, 0.67), (0.1, 0.73))):
        torus(r, 0.06, (0.02 * k, 0, z), petrolatum(), segments=48)
    sphere(0.06, (0.05, 0, 0.78), petrolatum(), scale=(1, 1, 1.4))
    t_ = tin()

    def lid():
        lathe([(0, 0), (0.44, 0), (0.44, 0.1), (0.42, 0.1), (0.42, 0.01), (0, 0.01)], t_)
        c.cylinder(0.3, 0.004, (0, 0, -0.004), c.plain((0.20, 0.45, 0.62), 0.5, "lid-label"), segments=64)
    group(lid, (0.62, 0.35, 0.35), (math.radians(-75), 0, 0.3))


def icon_foundry_wax():
    """Foundry wax: a heap of green pastilles before a stamped block."""
    fw = foundry_wax()
    c.box((0.9, 0.55, 0.3), (0, 0.3, 0), fw, bevel=0.06)
    cyl_at(0.12, 0.02, (0, 0.02, 0.17), c.wax((0.14, 0.38, 0.34), "stamp", scale=0.04), rotation=FACE_SOUTH,
           segments=6)
    rng = random.Random(5)
    for k in range(18):
        a = rng.uniform(0, 2 * math.pi)
        d = 0.3 * math.sqrt(rng.uniform(0, 1))
        x, y = 0.05 + d * math.cos(a), -0.3 + d * math.sin(a) * 0.7
        z = 0.04 + (0.3 - d) * 0.45 + rng.uniform(0, 0.03)
        cyl_at(0.08, 0.04, (x, y, z), fw, rotation=(rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0), segments=24,
               bevel=0.012)


def icon_wax_pattern():
    group(lambda: blade(foundry_wax(), 1.0, 0.42, 0.2, twist=0.8), (0, 0, 0), (0, math.radians(40), math.radians(-10)))


def icon_wax_tree():
    wax_tree(foundry_wax(), 0.75, 3, 4, seed=3)


def icon_ceramic_shell():
    wax_tree(ceramic(), 0.75, 3, 4, coat=True, seed=3)
    # a chip broken off shows the green wax inside
    sphere(0.035, (0.0, -0.05, 0.72), foundry_wax(), scale=(1, 0.4, 1))


def icon_titanium_casting():
    ti = titanium()
    group(lambda: blade(ti, 1.0, 0.42, 0.2, twist=0.8), (0, 0, 0), (0, math.radians(40), math.radians(-10)))
    # the gate stub left on the tip where it was cut from the tree
    rod((0.62, 0, 0.78), (0.7, 0, 0.85), 0.05, ti, 16)


def sculpted_candle(height=1.4, r=0.22, lit=True, seed=2):
    """A carved, twisted candle: dipped layers of beeswax over white
    paraffin, cut into six flutes and twisted, on a round foot."""
    bm = bmesh.new()
    N, M = 60, 72
    rings = []
    foot = 0.22 * height
    for i in range(N + 1):
        s = i / N
        z = foot + (height - foot) * s
        taper = 1.0 - 0.18 * s
        twist = 2 * math.pi * 1.25 * s
        ring = []
        for j in range(M):
            a = 2 * math.pi * j / M
            rr = r * taper * (1 + 0.22 * math.cos(6 * (a - twist)))
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for i in range(N):
        for j in range(M):
            bm.faces.new((rings[i][j], rings[i][(j + 1) % M], rings[i + 1][(j + 1) % M], rings[i + 1][j]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    layered = c.wax(c.HONEY, "sculpt-layers", scale=0.08, marble=PARAFFIN)
    c.mesh_object("sculpt", bm, layered)
    # the foot: a moulded paraffin base with a beeswax ring
    lathe([(0, 0), (r * 1.25, 0), (r * 1.3, foot * 0.25), (r * 1.05, foot * 0.55), (r * 1.1, foot), (0, foot)],
          paraffin("sculpt-foot"), sharp_angle=60)
    torus(r * 1.12, r * 0.08, (0, 0, foot * 0.55), c.wax(c.HONEY, "foot-ring", scale=0.05), segments=64)
    top = height
    c.cylinder(r * 0.6, 0.01, (0, 0, top - 0.01), c.liquid((0.92, 0.70, 0.35), "sculpt-pool"), segments=32)
    tip = c.wick((0, 0, top), r * 0.4, r * 0.04, 0.1)
    if lit:
        c.flame(tip, r * 1.3)
    return top


def icon_sculpted_candle():
    sculpted_candle(lit=False)


def icon_chandler_pack():
    """Cirière pack: the sculpted candle on a brass dish, a teal ribbon tied
    round its foot with a wax seal, lit (Waxo's packs burn)."""
    lathe([(0, 0), (0.48, 0), (0.55, 0.05), (0.52, 0.07), (0.44, 0.02), (0, 0.02)], brass())
    group(lambda: sculpted_candle(1.3, 0.21, lit=True), (0, 0, 0.02))
    ribbon = c.plain((0.08, 0.42, 0.44), 0.55, "ribbon")
    torus(0.27, 0.03, (0, 0, 0.2), ribbon, scale=(1, 1, 1.5), segments=64)
    for s in (-1, 1):
        curve_path([(0.1 * s, -0.26, 0.2), (0.2 * s, -0.33, 0.1), (0.28 * s, -0.36, 0.03)], 0.03, ribbon, "tail")
    seal = c.wax((0.62, 0.05, 0.06), "seal-red", scale=0.05, rough=0.3)
    cyl_at(0.08, 0.03, (0, -0.29, 0.2), seal, rotation=FACE_SOUTH, segments=32, bevel=0.01)


# ---------------------------------------------------------------- technology pictures

def tech_paraffin_refining():
    vacuum_column(random.Random(5), 0.0, random.Random(3))


def tech_foundry_wax():
    """The four waxes of the foundry blend, melted together into green wax."""
    tub((0, 0), 0.42, 0.46, 0, 0.42, stainless(), stainless())
    c.cylinder(0.42, 0.01, (0, 0, 0.34), molten_wax("molten-blend", 0.0, (0.30, 0.66, 0.58), 0.25), segments=96)
    blocks = ((PARAFFIN, "paraffin"), ((0.80, 0.52, 0.17), "micro-wax"), (CARNAUBA, "carnauba"),
              (c.HONEY, "beeswax"))
    for k, (col, name) in enumerate(blocks):
        a = math.radians(200 + 48 * k)
        box_at((0.3, 0.22, 0.16), (0.78 * math.cos(a), 0.78 * math.sin(a) + 0.2, 0.08), c.wax(col, name, scale=0.08),
               rotation=(0, 0, a), bevel=0.04)
    fw = foundry_wax()
    rng = random.Random(9)
    for k in range(9):
        x, y = rng.uniform(0.45, 0.85), rng.uniform(-0.85, -0.4)
        cyl_at(0.07, 0.035, (x, y, 0.02 + 0.03 * (k % 3)), fw, rotation=(rng.uniform(-0.4, 0.4), 0, 0), segments=24,
               bevel=0.01)


def tech_chandler_science():
    icon_chandler_pack()


def tech_investment_casting():
    group(lambda: wax_tree(foundry_wax(), 0.75, 3, 4, seed=3), (-0.75, 0.2, 0))
    group(lambda: wax_tree(ceramic(), 0.75, 3, 4, coat=True, seed=3), (0.0, 0.2, 0))
    group(lambda: wax_tree(titanium(), 0.75, 3, 4, seed=3), (0.75, 0.2, 0))


def tech_lost_wax_casting():
    """The pour: a tilted crucible in its copper coil pours white-hot
    titanium into a glowing ceramic shell, sparks flying."""
    tilt = math.radians(55)
    cu = copper()

    def crucible():
        lathe([(0, -0.35), (0.34, -0.35), (0.37, -0.3), (0.38, 0.35), (0.33, 0.35), (0.3, -0.27), (0, -0.27)],
              graphite())
        helix((0, 0), 0.44, -0.3, 0.25, 6, 0.032, cu, "crucible-coil")
        c.cylinder(0.3, 0.01, (0, 0, 0.22), molten_titanium(0.0, "molten-ti-pool", 4.0), segments=64)
        rod((0.38, 0, 0.3), (0.47, 0, 0.36), 0.05, graphite(), 12)
    cz = 1.0
    group(crucible, (-0.6, 0, cz), (0, tilt, 0))
    lip = Vector((-0.6, 0, cz)) + Matrix.Rotation(tilt, 3, "Y") @ Vector((0.47, 0, 0.36))
    mx = lip.x + 0.2
    # the shell, glowing, in its flask of sand
    c.cylinder(0.3, 0.45, (mx, 0, 0), steel(), segments=48, bevel=0.01)
    c.cylinder(0.27, 0.01, (mx, 0, 0.45), sand(), segments=48)
    c.cylinder(0.1, 0.12, (mx, 0, 0.42), lamp("hot-shell", (1.0, 0.42, 0.12), 3.0), segments=32, r_top=0.15)
    pts = [(lip.x + (mx - lip.x) * (1 - (1 - i / 8) ** 2), 0, lip.z + (0.55 - lip.z) * i / 8) for i in range(9)]
    curve_path(pts, 0.035, molten_titanium(0.3, "molten-ti-stream", 7.0), "stream")
    rng = random.Random(4)
    for _ in range(18):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0.1, 0.5)
        sphere(0.014, (mx + r * math.cos(a), r * math.sin(a) * 0.6, 0.56 + rng.uniform(0, 0.4)),
               emissive("glow-spark", (1.0, 0.85, 0.5), 10.0), segments=6, rings=4)
    c.point((mx, -0.2, 0.9), 80, (1.0, 0.55, 0.22), 0.3)
    # a finished titanium blade in front
    group(lambda: blade(titanium(), 0.5, 0.2, 0.06), (0.55, -0.55, 0.05), (math.radians(90), 0, math.radians(110)))


ICONS = {
    "wax-o-slack-wax": icon_slack_wax,
    "wax-o-paraffin": icon_paraffin,
    "wax-o-microcrystalline-wax": icon_micro,
    "wax-o-petrolatum": icon_petrolatum,
    "wax-o-foundry-wax": icon_foundry_wax,
    "wax-o-wax-pattern": icon_wax_pattern,
    "wax-o-wax-tree": icon_wax_tree,
    "wax-o-ceramic-shell": icon_ceramic_shell,
    "wax-o-titanium-casting": icon_titanium_casting,
    "wax-o-sculpted-candle": icon_sculpted_candle,
    "wax-o-chandler-pack": icon_chandler_pack,
}
TECHS = {
    "wax-o-paraffin-refining": tech_paraffin_refining,
    "wax-o-foundry-wax": tech_foundry_wax,
    "wax-o-chandler-science": tech_chandler_science,
    "wax-o-investment-casting": tech_investment_casting,
    "wax-o-lost-wax-casting": tech_lost_wax_casting,
}
PITCH = {"wax-o-paraffin-refining": 25, "wax-o-lost-wax-casting": 18, "wax-o-investment-casting": 22,
         "wax-o-chandler-science": 28, "wax-o-sculpted-candle": 28, "wax-o-chandler-pack": 28}


# ---------------------------------------------------------------- icon camera and beauty shots

def bounds(scene):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE", "META")
           and not o.get("only_glow") for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def shoot(path, scene, pitch_deg=35, zoom=2.2, n=96):
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    for o in scene.objects:  # halos read as a blur at icon size
        if o.get("only_glow"):
            o.hide_render = True
    lo, hi = bounds(scene)
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * zoom
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(25), math.radians(pitch_deg)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(path, n)


def job_icons():
    for name in BUILDINGS:
        if wanted(name):
            scene = fresh()
            BUILDINGS[name][0](random.Random(5), 0.0, random.Random(77))
            set_glow(0.8)
            shoot(os.path.join(RAW, "icons", name + ".png"), scene, 35, 1.9)
    for name, build in ICONS.items():
        if wanted(name):
            scene = fresh()
            build()
            set_glow(1.0)
            shoot(os.path.join(RAW, "icons", name + ".png"), scene, PITCH.get(name, 35))


def job_tech():
    for name, build in TECHS.items():
        if wanted(name):
            scene = fresh()
            build()
            set_glow(1.0)
            shoot(os.path.join(RAW, "tech", name + ".png"), scene, PITCH.get(name, 35), 2.2, 128)


def beauty(name):
    scene = fresh()
    BUILDINGS[name][0](random.Random(5), 0.3, random.Random(77))
    lo, hi = bounds(scene)
    g = c.ground(30, pools=False)
    half = BUILDINGS[name][1] / 2 + 0.1
    for v in g.data.vertices:  # flatten under the building
        d = max(abs(v.co.x), abs(v.co.y))
        v.co.z = (v.co.z - 0.05) * min(1.0, max(0.0, (d - half) / 1.2))
    c.world(False)
    c.sun(1.6, (0.8, -0.4, -0.35), (1.0, 0.72, 0.5))
    for o in scene.objects:
        if o.get("only_glow"):
            o.hide_render = False
    set_glow(1.0)
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.lens = 50
    obj = c.link(bpy.data.objects.new("camera", cam))
    yaw, pitch = math.radians(-28), math.radians(26)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * radius * 3.1
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_x = scene.render.resolution_y = 1024
    c.bloom()
    render(os.path.join(RAW, "beauty", name + ".png"), 160)


def job_beauty():
    for name in BUILDINGS:
        if wanted(name):
            beauty(name)


def main():
    jobs = {"sprites": job_sprites, "icons": job_icons, "tech": job_tech, "beauty": job_beauty}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
