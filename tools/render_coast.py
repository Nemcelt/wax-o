"""Renders the coast module's graphics with Blender 5.2 (run through tools/make_coast.py).

Usage:
  blender --background --factory-startup --python tools/render_coast.py -- [job ...]

Jobs: machines, palms, icons, tech (default: all). Raw renders go to
tools/build/raw/<name>/{color,shadow,glow}.png, tools/build/raw/icons/ and
tools/build/raw/tech/. Projection and passes as in tools/render.py (copied
here because render.py runs when imported).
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
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw")
PX_PER_TILE = 64
GLOW_MATERIALS = ("flame", "burner")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
JOBS = [a for a in ARGS if not a.startswith("--")] or ["machines", "palms", "icons", "tech"]
ONLY = [a[7:] for a in ARGS if a.startswith("--only=")]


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


# ---------------------------------------------------------------- shared parts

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


def curve_path(points, thickness, mat, name="path", radii=None):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 4
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for i, (p, co) in enumerate(zip(spline.points, points)):
        p.co = (*co, 1)
        if radii:
            p.radius = radii[i]
    curve.materials.append(mat)
    return c.link(bpy.data.objects.new(name, curve))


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


def plinth(size, mat, rng, height=0.28):
    side = size - 0.3
    c.box((side, side, height), (0, 0, 0), mat, bevel=0.12)
    starts = [(rng.uniform(-side / 2 + 0.2, side / 2 - 0.2), -side / 2 + 0.02, height - 0.02, (0, -1))
              for _ in range(int(size * 2.5))]
    c.runs(f"runs-{mat.name}", c.wax(mat_colour(mat), "drips-" + mat.name, scale=0.04),
           starts, rng, width=(0.04, 0.07), length=(0.06, 0.2))
    return height


def wood(colour=(0.36, 0.20, 0.09)):
    return c.plain(colour, 0.7, "wood-%.2f" % colour[0])


def textured(name, colour, scale, strength=0.3, rough=0.7, dark=0.55, kind="noise"):
    """A plain material with a noise or wave pattern and matching bump."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    if kind == "rings":
        t = nodes.new("ShaderNodeTexWave")
        t.wave_type = "BANDS"
        t.bands_direction = "Z"
        t.inputs["Scale"].default_value = scale
        t.inputs["Distortion"].default_value = 2
        out = t.outputs["Fac"]
    else:
        t = nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        t.inputs["Detail"].default_value = 8
        out = t.outputs["Fac"]
    links.new(coords.outputs["Object"], t.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = tuple(v * dark for v in colour) + (1,)
    ramp.color_ramp.elements[1].color = (*colour, 1)
    links.new(out, ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    links.new(out, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    c.MATS[name] = m
    return m


def leafy(name, colour, sss=0.3, rough=0.45):
    """Leaves: a little light passes through, both sides lit."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    t = nodes.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = 6
    links.new(coords.outputs["Object"], t.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = tuple(v * 0.75 for v in colour) + (1,)
    ramp.color_ramp.elements[1].color = tuple(min(1, v * 1.15) for v in colour) + (1,)
    links.new(t.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (0.4, 1.0, 0.3)
    b.inputs["Subsurface Scale"].default_value = 0.02
    c.MATS[name] = m
    return m


def oil(colour, name, murky=False):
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


def lump(seed, radius, location, mat, squash=(1.0, 0.85, 0.7), rough=0.28, subdiv=3):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    offset = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    for v in bm.verts:
        v.co *= 1 + rough * noise.noise(v.co * (2.2 / radius) + offset)
    bmesh.ops.scale(bm, verts=bm.verts, vec=squash)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                     matrix=__import__("mathutils").Matrix.Rotation(rng.uniform(0, 6.3), 3, "Z"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=location)
    return c.mesh_object("lump", bm, mat)


def bowl(radius, location, outer, inner=None, depth=1.0, rotation=(0, 0, 0)):
    """Half a coconut: a hemispherical shell, open at the top."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=radius)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.0001], context="VERTS")
    for v in bm.verts:
        v.co.z *= depth
    obj = c.mesh_object("bowl", bm, outer)
    mod = obj.modifiers.new("shell", "SOLIDIFY")
    mod.thickness = radius * 0.12
    if inner:
        obj.data.materials.append(inner)
        mod.material_offset = 1
    obj.location = location
    obj.rotation_euler = rotation
    return obj


# ---------------------------------------------------------------- palms

def bark(dark=False):
    colour = (0.30, 0.24, 0.18) if not dark else (0.22, 0.17, 0.12)
    return textured("bark" + ("-dark" if dark else ""), colour, 9, strength=0.6, rough=0.85, dark=0.45, kind="rings")


def trunk(rng, height, lean, radius):
    a = rng.uniform(0, 2 * math.pi)
    pts, radii = [], []
    n = 16
    for i in range(n + 1):
        t = i / n
        bend = lean * t ** 1.6
        pts.append((bend * math.cos(a), bend * math.sin(a), height * t))
        radii.append(1.25 - 0.45 * t if t > 0.08 else 1.6 - 4 * t)
    curve_path(pts, radius, bark(), "trunk", radii)
    return Vector(pts[-1])


def frond_mesh(bm, crown, yaw, length, rise, droop, leaflets, leaflet_len, rng, fan=False):
    """One palm frond as faces in `bm`: a rib and its leaflets.
    Pinnate (coconut): leaflets along the rib. Fan (carnauba): a radiating fan at the tip."""
    dir_h = Vector((math.cos(yaw), math.sin(yaw), 0))
    side = Vector((-math.sin(yaw), math.cos(yaw), 0))

    def rib(t):
        return crown + dir_h * (length * t) + Vector((0, 0, rise * length * t - droop * length * t * t))

    if not fan:
        for k in range(leaflets):
            t = 0.12 + 0.88 * k / leaflets
            p = rib(t)
            ln = leaflet_len * (1 - 0.6 * abs(t - 0.45) / 0.55)
            for s in (-1, 1):
                tip = p + side * s * ln * 0.85 + dir_h * ln * 0.35 + Vector((0, 0, -ln * (0.35 + 0.4 * t)))
                mid = p + side * s * ln * 0.45 + dir_h * ln * 0.15 + Vector((0, 0, -ln * 0.08))
                w = Vector((0, 0, 0.02)) + dir_h * 0.035
                v = [bm.verts.new(p - w), bm.verts.new(p + w), bm.verts.new(mid + w * 0.8),
                     bm.verts.new(tip), bm.verts.new(mid - w * 0.8)]
                bm.faces.new(v)
    else:
        tip = rib(1.0)
        normal = (dir_h * 0.5 + Vector((0, 0, 0.9))).normalized()
        u = side
        vv = normal.cross(u).normalized()
        for k in range(leaflets):
            ang = math.radians(-100 + 200 * k / (leaflets - 1))
            d = (u * math.sin(ang) + vv * math.cos(ang) * -1).normalized()
            d = (d + dir_h * 0.6).normalized()
            end = tip + d * leaflet_len + Vector((0, 0, -leaflet_len * 0.35 * abs(math.sin(ang))))
            w = u.cross(d).normalized() * 0.03 + side * 0.0
            v = [bm.verts.new(tip), bm.verts.new(tip + (end - tip) * 0.5 + w), bm.verts.new(end),
                 bm.verts.new(tip + (end - tip) * 0.5 - w)]
            bm.faces.new(v)
    return [rib(i / 10) for i in range(11)]


def coconut_palm(seed):
    rng = random.Random(seed)
    height = rng.uniform(3.0, 3.9)
    crown = trunk(rng, height, rng.uniform(0.35, 0.9), 0.14)
    bm = bmesh.new()
    ribs = []
    n = rng.randint(11, 14)
    for k in range(n):
        yaw = 2 * math.pi * k / n + rng.uniform(-0.2, 0.2)
        young = k % 4 == 0
        ribs.append(frond_mesh(bm, crown, yaw, rng.uniform(1.5, 2.0) * (0.75 if young else 1.0),
                               rng.uniform(0.5, 0.9) if young else rng.uniform(0.2, 0.5),
                               rng.uniform(0.7, 1.0), 22, 0.55, rng))
    obj = c.mesh_object("fronds", bm, leafy("palm-frond", (0.22, 0.42, 0.10)), smooth=False)
    obj.modifiers.new("thick", "SOLIDIFY").thickness = 0.01
    rib_mat = c.plain((0.45, 0.48, 0.22), 0.6, "rib")
    for pts in ribs:
        curve_path([tuple(p) for p in pts], 0.02, rib_mat, "rib")
    # coconuts under the crown
    nut_mats = [c.plain((0.30, 0.42, 0.12), 0.5, "nut-green"), c.plain((0.42, 0.28, 0.12), 0.6, "nut-brown")]
    for i in range(rng.randint(5, 8)):
        a = rng.uniform(0, 2 * math.pi)
        p = crown + Vector((0.16 * math.cos(a), 0.16 * math.sin(a), -0.15 - rng.uniform(0, 0.12)))
        sphere(0.11, p, rng.choice(nut_mats), scale=(1, 1, 1.15))
    # the base of the trunk flares a little into the sand
    c.cylinder(0.24, 0.12, (0, 0, 0), bark(True), segments=24, r_top=0.15)


def carnauba_palm(seed):
    rng = random.Random(seed)
    height = rng.uniform(2.6, 3.4)
    crown = trunk(rng, height, rng.uniform(0.05, 0.3), 0.12)
    # old leaf bases spiral up the trunk
    base_mat = c.plain((0.32, 0.25, 0.17), 0.85, "leaf-base")
    for i in range(26):
        t = 0.35 + 0.6 * i / 26
        a = i * 2.4
        p = Vector((crown.x * t ** 1.6, crown.y * t ** 1.6, height * t))
        d = Vector((math.cos(a), math.sin(a), 0.5)).normalized()
        rod(p, p + d * 0.17, 0.035, base_mat, segments=6)
    bm = bmesh.new()
    n = rng.randint(14, 18)
    ribs = []
    for k in range(n):
        yaw = 2 * math.pi * k / n + rng.uniform(-0.25, 0.25)
        ribs.append(frond_mesh(bm, crown, yaw, rng.uniform(0.55, 0.85), rng.uniform(0.6, 1.2), 0.4,
                               26, rng.uniform(0.55, 0.7), rng, fan=True))
    # carnauba leaves wear their wax as a blue-grey bloom
    obj = c.mesh_object("fans", bm, leafy("carnauba-leaf", (0.30, 0.46, 0.38), sss=0.2, rough=0.35), smooth=False)
    obj.modifiers.new("thick", "SOLIDIFY").thickness = 0.01
    rib_mat = c.plain((0.40, 0.42, 0.30), 0.6, "petiole")
    for pts in ribs:
        curve_path([tuple(p) for p in pts], 0.018, rib_mat, "petiole")
    c.cylinder(0.22, 0.12, (0, 0, 0), bark(True), segments=24, r_top=0.14)


# ---------------------------------------------------------------- machines

def thatch():
    return textured("thatch", (0.72, 0.58, 0.30), 40, strength=0.5, rough=0.9, dark=0.6)


def copra_dryer(rng):
    """Séchoir à coprah: slatted racks of copra under a palm-thatch roof, over a
    smouldering fire pit (hot air dryer, the traditional kiln-dried copra)."""
    body = c.wax(c.SAGE, "dryer-body", scale=0.3)
    h = plinth(3, body, rng)
    timber = wood()
    copra = c.plain((0.86, 0.80, 0.62), 0.7, "copra")
    # four posts and a sloped thatch roof
    # a lean-to roof over the back of the racks: the copra in front dries in the sun
    for x, y in ((-1.15, 0.2), (1.15, 0.2), (-1.15, 1.15), (1.15, 1.15)):
        rod((x, y, h), (x, y, h + (1.45 if y > 0.5 else 1.15)), 0.06, timber)
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((-1.4, 0.05, h + 1.1), (1.4, 0.05, h + 1.1), (1.4, 1.45, h + 1.5), (-1.4, 1.45, h + 1.5))]
    bm.faces.new(v)
    roof = c.mesh_object("roof", bm, thatch(), smooth=False)
    roof.modifiers.new("thick", "SOLIDIFY").thickness = 0.12
    # three racks with copra pieces
    for k, z in enumerate((h + 0.25, h + 0.5, h + 0.75)):
        c.box((2.1, 1.9, 0.03), (0, 0.1, z), timber, bevel=0.01)
        for i in range(26):
            lump(rng.randint(0, 9999), 0.09, (rng.uniform(-0.95, 0.95), rng.uniform(-0.75, 0.95), z + 0.05),
                 copra, squash=(1.2, 0.8, 0.35), subdiv=2)
    # fire pit in front: glowing embers in a stone ring
    stone = c.plain((0.45, 0.42, 0.40), 0.8, "pit-stone")
    for i in range(10):
        a = 2 * math.pi * i / 10
        lump(i, 0.09, (0.5 * math.cos(a), -1.0 + 0.25 * math.sin(a), h + 0.04), stone, subdiv=2)
    c.box((0.7, 0.3, 0.05), (0, -1.0, h), burner_mat(), bevel=0.02)
    c.point((0, -1.0, h + 0.3), 30, radius=0.3)


def charcoal_kiln(rng):
    """Four à charbon: a brick dome, its door glowing; shells go in, charcoal
    comes out; water for steam activation from the west."""
    body = c.wax(c.IVORY, "kiln-body", scale=0.3)
    h = plinth(3, body, rng)
    brick = textured("kiln-brick", (0.62, 0.32, 0.20), 6, strength=0.4, rough=0.85, dark=0.6)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.05, location=(0, 0.2, h), segments=48, ring_count=24)
    dome = bpy.context.object
    dome.scale = (1, 1, 0.95)
    dome.data.shade_smooth()
    obj_mat(dome, brick)
    # wax poured over the top of the dome, running down
    c.runs("kiln-runs", c.wax(c.IVORY, "kiln-drips", scale=0.05),
           [(0.9 * math.cos(a), 0.2 + 0.9 * math.sin(a), h + 0.45, (math.cos(a), math.sin(a))) for a in
            [rng.uniform(0, 6.28) for _ in range(9)]], rng, width=(0.05, 0.08), length=(0.15, 0.35))
    sphere(0.55, (0, 0.2, h + 0.85), c.wax(c.IVORY, "kiln-cap", scale=0.3), scale=(1, 1, 0.35))
    # arched door, glowing
    c.box((0.55, 0.25, 0.55), (0, -0.82, h), burner_mat(5.0), bevel=0.12)
    c.point((0, -1.0, h + 0.3), 40, radius=0.3)
    # chimney
    c.cylinder(0.12, 0.7, (0.45, 0.55, h + 0.7), brick, segments=24)
    # charcoal heap and a sack of shells
    char = c.plain((0.04, 0.04, 0.045), 0.4, "charcoal")
    for i in range(14):
        lump(100 + i, 0.08, (0.95 + rng.uniform(-0.2, 0.2), -0.9 + rng.uniform(-0.2, 0.2), h + 0.05 + rng.uniform(0, 0.12)),
             char, subdiv=2)
    pipe_stub(-1, 0, "W", z=h + 0.15)


# green, as fuels made from plants are usually shown: apart from the golden oils
BIODIESEL = (0.30, 0.62, 0.06)


def biodiesel_reactor(rng):
    """Réacteur à biodiesel: a glass column where oil and ethanol react, the
    biodiesel above, the darker glycerine settling below; a stirrer motor on top."""
    body = c.wax(c.HONEY, "reactor-body", scale=0.3)
    h = plinth(3, body, rng)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    glass = c.glass()
    c.cylinder(0.62, 0.15, (0, 0.15, h), brass)
    c.cylinder(0.55, 1.5, (0, 0.15, h + 0.15), glass, segments=64)
    c.cylinder(0.52, 0.35, (0, 0.15, h + 0.17), oil((0.35, 0.18, 0.05), "glycerine-layer", murky=True), segments=64)
    c.cylinder(0.52, 0.9, (0, 0.15, h + 0.53), oil(BIODIESEL, "biodiesel-layer"), segments=64)
    c.cylinder(0.62, 0.12, (0, 0.15, h + 1.65), brass)
    for a in range(4):
        x, y = 0.6 * math.cos(a * math.pi / 2 + 0.6), 0.15 + 0.6 * math.sin(a * math.pi / 2 + 0.6)
        rod((x, y, h + 0.15), (x, y, h + 1.65), 0.035, copper)
    c.box((0.35, 0.35, 0.35), (0, 0.15, h + 1.77), c.metal((0.25, 0.35, 0.28), 0.4), bevel=0.05)
    rod((0, 0.15, h + 1.77), (0, 0.15, h + 0.6), 0.03, copper)
    # pipes: oil and ethanol from the west, biodiesel out east
    pipe_stub(-1, -1, "W", z=h + 0.2)
    pipe_stub(-1, 1, "W", z=h + 0.2)
    pipe_stub(1, 0, "E", z=h + 0.2)
    rod((-0.95, 1.0, h + 0.2), (-0.45, 0.4, h + 0.5), 0.06, copper)
    rod((-0.95, -1.0, h + 0.2), (-0.42, -0.2, h + 0.4), 0.06, copper)
    rod((0.5, 0.15, h + 1.2), (1.2, 0, h + 0.2), 0.06, copper)
    c.candle(1.05, -1.0, 0.12, 0.9, c.HONEY, rng)


def biomass_boiler(rng):
    """Chaudière à biomasse: a copper boiler drum on a wax firebox; straw bales
    beside; water through from west to east, steam up north."""
    body = c.wax(c.CORAL, "boiler-body", scale=0.3)
    h = plinth(3, body, rng)
    copper = c.metal((0.95, 0.52, 0.32), 0.22)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    c.box((2.2, 1.4, 0.65), (0, 0.15, h), c.wax(c.IVORY, "firebox", scale=0.3), bevel=0.15)
    c.box((0.8, 0.08, 0.32), (0, -0.56, h + 0.12), burner_mat(5.0), bevel=0.06)
    c.point((0, -0.7, h + 0.3), 40, radius=0.35)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=2.3, location=(0, 0.2, h + 1.05), rotation=(0, math.pi / 2, 0),
                                        vertices=64)
    drum = bpy.context.object
    drum.data.shade_smooth()
    obj_mat(drum, copper)
    for x in (-0.8, 0, 0.8):
        torus(0.51, 0.025, (x, 0.2, h + 1.05), brass, rotation=(0, math.pi / 2, 0))
    rod((0, 0.4, h + 1.5), (0, 1.35, h + 1.5), 0.08, copper)
    c.cylinder(0.12, 0.9, (-0.8, 0.6, h + 0.65), c.metal((0.25, 0.22, 0.20), 0.5), segments=24)
    for x in (-0.9, 0.9):
        pipe_stub(-1 if x < 0 else 1, 0, "W" if x < 0 else "E", z=h + 0.2)
    pipe_stub(0, -1, "N", z=h + 1.5)
    # straw bales
    straw = textured("straw-bale", (0.85, 0.70, 0.30), 30, strength=0.4, rough=0.9, dark=0.65)
    c.box((0.55, 0.35, 0.3), (0.9, -0.95, h), straw, bevel=0.04)
    c.box((0.55, 0.35, 0.3), (0.85, -0.95, h + 0.3), straw, bevel=0.04)


def biodiesel_generator(rng):
    """Générateur au biodiesel: a single-cylinder engine with a big flywheel,
    a golden fuel tank, an exhaust stack; a small lamp says it runs."""
    body = c.wax(c.LAVENDER, "generator-body", scale=0.3)
    h = plinth(3, body, rng)
    iron = c.metal((0.35, 0.36, 0.38), 0.45)
    brass = c.metal((0.95, 0.75, 0.40), 0.28)
    c.box((1.3, 0.9, 0.7), (-0.25, 0.25, h), iron, bevel=0.08)
    c.cylinder(0.25, 0.65, (-0.45, 0.25, h + 0.7), iron, segments=32)
    c.cylinder(0.3, 0.08, (-0.45, 0.25, h + 1.35), brass)
    # flywheel
    torus(0.62, 0.08, (0.7, 0.2, h + 0.75), iron, rotation=(0, math.pi / 2, 0))
    for k in range(6):
        a = k * math.pi / 3
        rod((0.7, 0.2, h + 0.75), (0.7, 0.2 + 0.6 * math.cos(a), h + 0.75 + 0.6 * math.sin(a)), 0.035, iron)
    c.cylinder(0.1, 0.25, (0.6, 0.2, h + 0.75), brass)
    # fuel tank, glass gauge showing biodiesel
    c.cylinder(0.3, 0.75, (-0.85, -0.75, h), brass, segments=32)
    c.cylinder(0.07, 0.6, (-0.55, -0.85, h + 0.08), c.glass(), segments=16)
    c.cylinder(0.06, 0.4, (-0.55, -0.85, h + 0.1), oil((0.95, 0.70, 0.20), "biodiesel-layer"), segments=16)
    # exhaust stack with a glowing tip
    c.cylinder(0.09, 1.2, (-0.95, 0.85, h), iron, segments=24)
    c.cylinder(0.1, 0.05, (-0.95, 0.85, h + 1.2), burner_mat(3.0), segments=24)
    pipe_stub(-1, 0, "W", z=h + 0.2)
    pipe_stub(1, 0, "E", z=h + 0.2)
    c.candle(1.0, -1.0, 0.11, 0.7, c.LAVENDER, rng)


MACHINES = {
    "wax-o-copra-dryer": copra_dryer,
    "wax-o-charcoal-kiln": charcoal_kiln,
    "wax-o-biodiesel-reactor": biodiesel_reactor,
    "wax-o-biomass-boiler": biomass_boiler,
    "wax-o-biodiesel-generator": biodiesel_generator,
}
PALMS = {"wax-o-coconut-palm": coconut_palm, "wax-o-carnauba-palm": carnauba_palm}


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
    return not ONLY or any(o in name for o in ONLY)


def job_machines():
    for name, fn in MACHINES.items():
        if wanted(name):
            projection_passes(name, lambda fn=fn: fn(random.Random(7)), 8)


def job_palms():
    for name, fn in PALMS.items():
        for i in range(1, 5):
            if wanted(name):
                projection_passes(f"{name}-{i}", lambda fn=fn, i=i: fn(i * 41 + len(name)), 11)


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


def heap(make, count, radius, rng, height=0.5):
    for _ in range(count):
        a = rng.uniform(0, 2 * math.pi)
        d = radius * math.sqrt(rng.uniform(0, 1))
        z = height * (1 - (d / radius) ** 2) * rng.uniform(0.6, 1.0)
        make(Vector((d * math.cos(a), d * math.sin(a), z)), rng)


def husk():
    return textured("husk", (0.50, 0.33, 0.16), 25, strength=0.7, rough=0.9, dark=0.5)


def shell_mat():
    return textured("shell", (0.30, 0.18, 0.09), 14, strength=0.5, rough=0.6, dark=0.55)


def meat_mat():
    return c.plain((0.95, 0.94, 0.90), 0.5, "coconut-meat")


def icon_coconut():
    lump(1, 0.55, (0, 0.1, 0.5), husk(), squash=(1.0, 0.9, 1.05), rough=0.12)
    bowl(0.42, (0.75, -0.4, 0.42), shell_mat(), meat_mat(), rotation=(0.35, 0.2, 0))


def icon_coir():
    rng = random.Random(3)
    mat = c.plain((0.62, 0.40, 0.18), 0.85, "coir-fibre")
    for _ in range(45):
        a = rng.uniform(0, math.pi)
        pts = []
        for k in range(8):
            t = k / 7
            pts.append((math.cos(a) * (t - 0.5) * 1.6 + rng.uniform(-0.05, 0.05),
                        math.sin(a) * (t - 0.5) * 1.6 * 0.4 + rng.uniform(-0.05, 0.05),
                        0.25 + 0.15 * math.sin(t * 3 + a) + rng.uniform(-0.04, 0.04)))
        curve_path(pts, 0.012, mat, "fibre")


def icon_coconut_shell():
    bowl(0.5, (-0.3, 0, 0.5), shell_mat(), shell_mat(), rotation=(0.3, 0, 0))
    bowl(0.5, (0.45, -0.35, 0.3), shell_mat(), shell_mat(), rotation=(2.6, 0.3, 0))


def icon_coconut_meat():
    rng = random.Random(5)
    skin = c.plain((0.55, 0.40, 0.25), 0.6, "meat-skin")
    for i in range(7):
        a = rng.uniform(0, 6.28)
        d = rng.uniform(0, 0.45)
        o = lump(i, 0.22, (d * math.cos(a), d * math.sin(a), 0.12 + rng.uniform(0, 0.15)), meat_mat(),
                 squash=(1.3, 0.7, 0.35), subdiv=3, rough=0.15)


def icon_copra():
    rng = random.Random(6)
    mat = textured("copra-piece", (0.80, 0.68, 0.45), 20, strength=0.4, rough=0.8, dark=0.7)
    heap(lambda p, r: lump(r.randint(0, 999), 0.2, p, mat, squash=(1.3, 0.8, 0.35), subdiv=3), 14, 0.6, rng, 0.35)


def icon_shell_charcoal():
    rng = random.Random(7)
    mat = c.plain((0.05, 0.05, 0.055), 0.35, "charcoal-gloss")
    heap(lambda p, r: lump(r.randint(0, 999), 0.2, p, mat, squash=(1.1, 0.9, 0.6), subdiv=3, rough=0.35), 12, 0.6, rng, 0.4)


def icon_activated_carbon():
    rng = random.Random(8)
    mat = c.plain((0.03, 0.03, 0.035), 0.9, "carbon-matte")
    heap(lambda p, r: sphere(0.06, p, mat, scale=(1, 1, 1.8), segments=10, rings=6,
                             rotation=(r.uniform(0, 3), r.uniform(0, 3), 0)), 140, 0.6, rng, 0.45)


def icon_carnauba_seed():
    rng = random.Random(9)
    mat = c.plain((0.24, 0.14, 0.06), 0.35, "carnauba-seed")
    heap(lambda p, r: sphere(0.13, p, mat, scale=(1, 0.85, 1.3), rotation=(r.uniform(0, 1), r.uniform(0, 1), 0)),
         7, 0.4, rng, 0.25)


def fan_leaf(mat, rng):
    bm = bmesh.new()
    frond_mesh(bm, Vector((-0.8, 0, 0.1)), 0.0, 0.6, 0.2, 0.0, 28, 1.1, rng, fan=True)
    obj = c.mesh_object("fan", bm, mat, smooth=False)
    obj.modifiers.new("thick", "SOLIDIFY").thickness = 0.015
    curve_path([(-1.4, 0, 0.0), (-0.8, 0, 0.1), (-0.2, 0, 0.22)], 0.03, c.plain((0.4, 0.42, 0.3), 0.6, "stem"))


def icon_carnauba_leaves():
    fan_leaf(leafy("carnauba-leaf", (0.30, 0.46, 0.38), sss=0.2, rough=0.35), random.Random(1))


def icon_dried_carnauba_leaves():
    fan_leaf(leafy("dry-leaf", (0.62, 0.52, 0.30), sss=0.1, rough=0.6), random.Random(2))


def powder_mound(colour, name):
    mat = textured(name, colour, 60, strength=0.3, rough=0.95, dark=0.85)
    lump(4, 0.7, (0, 0, 0.05), mat, squash=(1.0, 1.0, 0.5), rough=0.08, subdiv=4)


def icon_carnauba_powder():
    powder_mound((0.82, 0.80, 0.62), "carnauba-dust")


def flakes(colour, name, seed, count=30):
    rng = random.Random(seed)
    mat = c.wax(colour, name, scale=0.03, rough=0.35)
    heap(lambda p, r: lump(r.randint(0, 999), 0.16, p, mat, squash=(1.4, 1.0, 0.22), subdiv=2, rough=0.2),
         count, 0.65, rng, 0.4)


def icon_carnauba_wax():
    flakes((0.85, 0.72, 0.25), "carnauba-flake", 11)


def icon_coconut_wax():
    rng = random.Random(12)
    mat = c.wax((0.97, 0.95, 0.90), "coconut-wax-lump", scale=0.05, rough=0.5)
    heap(lambda p, r: lump(r.randint(0, 999), 0.22, p, mat, squash=(1.0, 1.0, 0.7), subdiv=3, rough=0.12),
         9, 0.5, rng, 0.35)


def icon_glycerine():
    glass = c.glass()
    c.cylinder(0.35, 0.8, (0, 0, 0), glass, segments=48)
    c.cylinder(0.12, 0.3, (0, 0, 0.8), glass, segments=32, r_top=0.1)
    c.cylinder(0.32, 0.55, (0, 0, 0.03), oil((0.92, 0.90, 0.80), "glycerine-liquid"), segments=48)
    c.cylinder(0.11, 0.12, (0, 0, 1.1), c.plain((0.4, 0.25, 0.12), 0.7, "cork"), segments=24)


def icon_coir_composite():
    mat = textured("coir-panel", (0.55, 0.36, 0.17), 18, strength=0.8, rough=0.35, dark=0.45)
    c.box((1.6, 1.0, 0.1), (0, 0, 0), mat, bevel=0.03)
    c.box((1.6, 1.0, 0.1), (0.15, 0.15, 0.12), mat, bevel=0.03)


def icon_coconut_candle():
    rng = random.Random(4)
    bowl(0.55, (0, 0, 0.45), husk(), shell_mat(), depth=0.8)
    c.cylinder(0.5, 0.15, (0, 0, 0.25), c.wax((0.96, 0.92, 0.82), "coco-candle-wax", scale=0.012, rough=0.4), segments=48)
    tip = c.wick((0, 0, 0.42), 0.12, 0.012, 0.05)
    c.flame(tip, 0.3)


def droplet(mat):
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


def biodiesel_drop():
    """A green drop with a flame in its heart: a fuel, not one more oil."""
    droplet(oil(BIODIESEL, "biodiesel"))
    flame = c.plain((1.0, 0.62, 0.10), 0.5, "fuel-flame")
    heart = c.plain((1.0, 0.92, 0.55), 0.5, "fuel-heart")
    for size, mat, front in ((1.0, flame, 0.0), (0.55, heart, 0.07)):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.27 * size)
        for v in bm.verts:
            if v.co.z > 0:
                k = max(0.0, 1 - v.co.z / (0.27 * size))
                v.co.x *= k ** 0.7
                v.co.z *= 2.0
            v.co.y *= 0.3
        # in front of the drop, facing the icon camera (25 degrees to the right)
        o = c.mesh_object("flame-sign", bm, mat)
        o.rotation_euler = (0, 0, math.radians(25))
        reach = 0.55 + front
        o.location = (math.sin(math.radians(25)) * reach, -math.cos(math.radians(25)) * reach, 0.62 - 0.09 * (1 - size))


FLUID_ICONS = {
    "wax-o-coconut-oil": lambda: droplet(oil((0.98, 0.92, 0.68), "coconut-oil")),
    "wax-o-molten-coconut-rapeseed-wax": lambda: droplet(c.liquid((0.94, 0.90, 0.76), "coco-colza", scale=0.1)),
    "wax-o-molten-carnauba-wax": lambda: droplet(c.liquid((0.86, 0.72, 0.28), "molten-carnauba", scale=0.1)),
    "wax-o-biodiesel": lambda: biodiesel_drop(),
    "wax-o-bio-lubricant": lambda: droplet(oil((0.55, 0.62, 0.18), "bio-lubricant")),
}

ICONS = {
    "wax-o-coconut": icon_coconut,
    "wax-o-coir": icon_coir,
    "wax-o-coconut-shell": icon_coconut_shell,
    "wax-o-coconut-meat": icon_coconut_meat,
    "wax-o-copra": icon_copra,
    "wax-o-shell-charcoal": icon_shell_charcoal,
    "wax-o-activated-carbon": icon_activated_carbon,
    "wax-o-carnauba-seed": icon_carnauba_seed,
    "wax-o-carnauba-leaves": icon_carnauba_leaves,
    "wax-o-dried-carnauba-leaves": icon_dried_carnauba_leaves,
    "wax-o-carnauba-powder": icon_carnauba_powder,
    "wax-o-carnauba-wax": icon_carnauba_wax,
    "wax-o-coconut-wax": icon_coconut_wax,
    "wax-o-glycerine": icon_glycerine,
    "wax-o-coir-composite": icon_coir_composite,
    "wax-o-coconut-container-candle": icon_coconut_candle,
    "wax-o-coconut-palm": lambda: coconut_palm(5),
    "wax-o-carnauba-palm": lambda: carnauba_palm(6),
}
ICONS.update(FLUID_ICONS)
for _name, _fn in MACHINES.items():
    ICONS[_name] = lambda fn=_fn: fn(random.Random(7))

TECH = {
    "wax-o-coconut": lambda: (coconut_palm(5), bowl(0.5, (1.4, -0.9, 0.45), shell_mat(), meat_mat())),
    "wax-o-carnauba": lambda: (carnauba_palm(6),),
    "wax-o-biofuels": lambda: biodiesel_reactor(random.Random(7)),
}


def job_icons():
    for name, build in ICONS.items():
        if wanted(name):
            icon(name, build)


def job_tech():
    for name, build in TECH.items():
        if wanted(name):
            icon(name, build, "tech")


def main():
    jobs = {"machines": job_machines, "palms": job_palms, "icons": job_icons, "tech": job_tech}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
