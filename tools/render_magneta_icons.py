"""Renders Magneta's item icons and technology pictures with Blender 5.2.

Usage (normally through tools/make_magneta_icons.py):
  blender --background --factory-startup --python tools/render_magneta_icons.py -- [icons] [tech] [--only names...]

Raw 512 px renders go to tools/build/raw/magneta/icons/ and
tools/build/raw/magneta/tech/. Materials and shapes come from concept.py;
the icon camera is the same as tools/render_workshop.py (copied, since the
module render scripts run on import). Magneta items are metal, ferrite,
enamelled copper and black glass with violet/green aurora accents; the
Wax-O export items keep the warm wax tones.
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

RAW = os.path.join(HERE, "build", "raw", "magneta")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = set(ARGS[ARGS.index("--only") + 1:]) if "--only" in ARGS else None
JOBS = [a for a in (ARGS[:ARGS.index("--only")] if "--only" in ARGS else ARGS) if a in ("icons", "tech")] or ["icons", "tech"]

VIOLET = (0.62, 0.25, 1.0)
GREEN = (0.20, 1.0, 0.50)
PARAFFIN = (0.97, 0.96, 0.92)


# ---------------------------------------------------------------- scene helpers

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


def torus(major, minor, loc, mat, rotation=(0, 0, 0), segments=64, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, location=loc, rotation=rotation,
                                     major_segments=segments, minor_segments=12)
    o = bpy.context.object
    o.scale = scale
    o.data.shade_smooth()
    return obj_mat(o, mat)


def rod(a, b, radius, mat, segments=24):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=max(d.length, 1e-4), location=(a + b) / 2, vertices=segments)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.data.shade_smooth()
    sharp(o)
    return obj_mat(o, mat)


def obox(size, loc, mat, rotation=(0, 0, 0), bevel=0.01):
    """A box centred on `loc`, rotated (concept.box bakes its location)."""
    o = c.box(size, (0, 0, -size[2] / 2), mat, bevel=bevel)
    o.rotation_euler = rotation
    o.location = loc
    return o


def curve_path(points, thickness, mat, name="path", smooth=True, extrude=0.0):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 3
    curve.extrude = extrude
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


def ring(r_out, r_in, h, loc, mat, rotation=(0, 0, 0), chamfer=0.01, segments=64):
    k = chamfer
    return lathe([(r_in + k, 0), (r_out - k, 0), (r_out, k), (r_out, h - k), (r_out - k, h), (r_in + k, h),
                  (r_in, h - k), (r_in, k)], mat, loc, rotation, segments)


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
    empty.scale = (scale,) * 3
    return empty


def sheet(width, depth, loc, mat, wave=0.02, waves=2.0, rotation=(0, 0, 0)):
    """A thin wavy sheet (paper, tape)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=40, y_segments=6, size=0.5)
    for v in bm.verts:
        x, y = v.co.x * width, v.co.y * depth
        v.co = Vector((x, y, wave * math.sin((x / width + 0.5) * waves * math.pi)))
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.006)
    o = c.mesh_object("sheet", bm, mat)
    o.rotation_euler = rotation
    o.location = loc
    return o


def rock(radius, loc, mat, seed, roughness=0.35, scale=(1, 1, 1)):
    """A lumpy stone: an icosphere pushed by noise."""
    from mathutils import noise
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.9))
    for v in bm.verts:
        n = noise.fractal(v.co * (1.6 / radius) + off, 0.6, 2.0, 4)
        v.co *= 1 + roughness * n
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    o = c.mesh_object("rock", bm, mat)
    o.location = loc
    return o


# ---------------------------------------------------------------- materials

def principled(name, colour, rough=0.4, metallic=0.0, coat=0.0, coat_tint=None, transmission=0.0, ior=1.45,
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
    if coat_tint:
        b.inputs["Coat Tint"].default_value = (*coat_tint, 1)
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


def copper():
    return c.metal((0.95, 0.52, 0.32), 0.22)


def enamel():
    """Enamelled magnet wire: copper under a thin amber-red varnish."""
    return principled("enamel", (0.90, 0.40, 0.18), 0.25, 1.0, coat=1.0, coat_tint=(0.95, 0.55, 0.30))


def brass():
    return c.metal((0.95, 0.75, 0.40), 0.28)


def steel(rough=0.32):
    return c.metal((0.62, 0.62, 0.64), rough)


def dark_steel():
    return c.metal((0.30, 0.30, 0.32), 0.4, "dark-steel")


def nickel():
    return c.metal((0.80, 0.79, 0.76), 0.10, "nickel")


def ferrite():
    """Sintered ferrite: grey-black, satin, finely pitted."""
    return principled("ferrite", (0.085, 0.085, 0.09), 0.5, bump=0.25, bump_scale=260)


def ferrite_powder():
    return principled("ferrite-powder", (0.11, 0.105, 0.10), 0.85, metallic=0.25, bump=1.0, bump_scale=400)


def black_glass():
    return principled("black-glass", (0.008, 0.008, 0.012), 0.03, coat=1.0)


def bakelite():
    return principled("bakelite", (0.10, 0.05, 0.03), 0.3, coat=0.6)


def glass():
    return principled("clear-glass", (0.95, 0.97, 1.0), 0.02, transmission=1.0, ior=1.5)


def ferrofluid():
    return principled("ferrofluid", (0.01, 0.01, 0.012), 0.06, coat=1.0)


def paint(colour, name, rough=0.4):
    return principled(name, colour, rough, coat=0.5)


def lodestone():
    return principled("lodestone", (0.09, 0.085, 0.085), 0.35, metallic=0.7, bump=0.3, bump_scale=8)


def paraffin_paper():
    return principled("paraffin-paper", (0.94, 0.88, 0.70), 0.22, coat=0.6, transmission=0.35,
                      subsurface=0.6, sss_scale=0.02)


def emission(colour, strength, name=None):
    name = name or "emit-%.2f-%.2f-%.2f-%.1f" % (*colour, strength)
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    e = nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    e.inputs["Strength"].default_value = strength
    links.new(e.outputs[0], nodes["Material Output"].inputs["Surface"])
    c.MATS[name] = m
    return m


def veil(colour, strength, name, rim=False):
    """Soft glowing curtain (aurora, plume): fades out at grazing edges;
    rim=True does the opposite (a thin atmosphere seen against space)."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    e = nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*colour, 1)
    e.inputs["Strength"].default_value = strength
    edge = nodes.new("ShaderNodeMapRange")
    if rim:
        # glow only where the surface is seen edge-on: |N.I| small
        geo0 = nodes.new("ShaderNodeNewGeometry")
        dot = nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        links.new(geo0.outputs["Normal"], dot.inputs[0])
        links.new(geo0.outputs["Incoming"], dot.inputs[1])
        absv = nodes.new("ShaderNodeMath")
        absv.operation = "ABSOLUTE"
        links.new(dot.outputs["Value"], absv.inputs[0])
        edge.inputs[1].default_value = 0.0
        edge.inputs[2].default_value = 0.35
        edge.inputs[3].default_value = 1.0
        edge.inputs[4].default_value = 0.0
        links.new(absv.outputs[0], edge.inputs[0])
    else:
        weight = nodes.new("ShaderNodeLayerWeight")
        weight.inputs["Blend"].default_value = 0.6
        edge.inputs[1].default_value = 0.1
        edge.inputs[2].default_value = 0.95
        links.new(weight.outputs["Facing"], edge.inputs[0])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(edge.outputs[0], mix.inputs[0])
    links.new(e.outputs[0], mix.inputs[2 if rim else 1])
    links.new(clear.outputs[0], mix.inputs[1 if rim else 2])
    out = mix
    if rim:
        # the far side of the shell must not glow through the planet
        geo = nodes.new("ShaderNodeNewGeometry")
        back = nodes.new("ShaderNodeMixShader")
        links.new(geo.outputs["Backfacing"], back.inputs[0])
        links.new(mix.outputs[0], back.inputs[1])
        links.new(clear.outputs[0], back.inputs[2])
        out = back
    links.new(out.outputs[0], nodes["Material Output"].inputs["Surface"])
    c.MATS[name] = m
    return m


# ---------------------------------------------------------------- effects

def arc(a, b, seed, colour=VIOLET, thick=0.012, jag=0.07, bow=(0, 0, 0.15), light=40, branches=2):
    """An electric arc: a jagged glowing path with a light at its middle."""
    rng = random.Random(seed)
    a, b, bow = Vector(a), Vector(b), Vector(bow)

    def path(p, q, n, amp):
        pts = []
        for i in range(n + 1):
            t = i / n
            s = math.sin(math.pi * t)
            jitter = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * amp * s
            pts.append(tuple(p + (q - p) * t + bow * s + jitter))
        return pts

    main = path(a, b, 16, jag)
    glow = emission(colour, 4, "arc-%.2f" % colour[0])
    o = curve_path(main, thick, glow, "arc", smooth=False)
    o.visible_shadow = False
    core = curve_path(main, thick * 0.35, emission((0.95, 0.8, 1.0), 8, "arc-core"), "arc-core", smooth=False)
    core.visible_shadow = False
    halo = curve_path(main, thick * 3.5, veil(colour, 1.5, "arc-halo-%.2f" % colour[0]), "arc-halo", smooth=False)
    halo.visible_shadow = False
    for k in range(branches):
        i = rng.randint(4, 11)
        start = Vector(main[i])
        end = start + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1))).normalized() * (b - a).length * 0.2
        br = curve_path(path(start, end, 6, jag * 0.6), thick * 0.5, glow, "arc-branch", smooth=False)
        br.visible_shadow = False
    mid = Vector(main[len(main) // 2])
    c.point(mid, light, colour=colour, radius=0.1)


def filings(points, mat=None, length=0.07, seed=1):
    """Iron filings: tiny needles, each along the direction given."""
    mat = mat or dark_steel()
    rng = random.Random(seed)
    for p, d in points:
        d = Vector(d).normalized()
        jitter = Vector((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)))
        d = (d + jitter).normalized()
        p = Vector(p)
        rod(p - d * length / 2, p + d * length / 2, 0.006, mat, segments=4)


def heap(radius, height, mat, loc=(0, 0, 0), seed=1, grains=30, grain=0.04):
    """A conical heap of powder with a rounded top, loose grains around it."""
    from mathutils import noise
    rng = random.Random(seed)
    x, y, z = loc
    prof = [(0, 0)]
    for i in range(16):
        t = i / 15
        prof.append((radius * (1 - t) + 0.001, height * (1 - (1 - t) ** 1.5)))
    prof.append((0, height))
    o = lathe(prof, mat, (x, y, z), segments=64, sharp_angle=80)
    off = Vector((seed, seed * 2.3, 0))
    for v in o.data.vertices:
        n = noise.fractal(v.co * 3.0 + off, 0.6, 2.0, 3)
        v.co.x *= 1 + 0.08 * n
        v.co.y *= 1 + 0.08 * n
    for _ in range(grains):
        a, d = rng.uniform(0, 6.28), radius * rng.uniform(0.9, 1.35)
        bpy.ops.mesh.primitive_ico_sphere_add(radius=grain * rng.uniform(0.5, 1.0), subdivisions=1,
                                              location=(x + d * math.cos(a), y + d * math.sin(a), z + 0.01))
        obj_mat(bpy.context.object, mat)


# ---------------------------------------------------------------- parts

def bobbin(r_flange, r_core, length, winding_r, mat_wire=None, flange=None, grooves=True, turns=26):
    """An upright bobbin from z=0 to `length` with a winding of wire."""
    flange = flange or bakelite()
    t = length * 0.07
    c.cylinder(r_flange, t, (0, 0, 0), flange, segments=64, bevel=0.01)
    c.cylinder(r_flange, t, (0, 0, length - t), flange, segments=64, bevel=0.01)
    c.cylinder(r_core, length, (0, 0, 0), flange, segments=48)
    wire = mat_wire or enamel()
    c.cylinder(winding_r, length - 2 * t, (0, 0, t), wire, segments=64)
    if grooves:
        helix((0, 0), winding_r, t + 0.01, length - t - 0.01, turns, length * 0.012, wire)


def coil(leads=True):
    bobbin(0.5, 0.2, 0.9, 0.42)
    if leads:
        curve_path([(0.42, 0, 0.8), (0.6, -0.1, 0.92), (0.85, -0.25, 0.95)], 0.018, enamel(), "lead")
        curve_path([(0.42, 0.05, 0.12), (0.65, 0.1, 0.06), (0.9, 0.05, 0.04)], 0.018, enamel(), "lead")
        for end in ((0.85, -0.25, 0.95), (0.9, 0.05, 0.04)):
            sphere(0.022, end, copper())


def compass_rose(r, z, needle_len, needle_w, face, pointer=True):
    """A compass face with ticks and a two-coloured needle on a jewelled pivot."""
    c.cylinder(r, 0.01, (0, 0, z), face, segments=96)
    tick = c.plain((0.08, 0.07, 0.07), 0.6, "tick")
    for k in range(32):
        a = 2 * math.pi * k / 32
        long = k % 8 == 0
        size = (0.012, 0.09 if long else 0.05, 0.004)
        rr = r * 0.86
        obox(size, (rr * math.cos(a), rr * math.sin(a), z + 0.012), tick, (0, 0, a + math.pi / 2), bevel=0)
    # north marker
    north = c.plain((0.80, 0.08, 0.06), 0.5, "north")
    obox((0.07, 0.07, 0.004), (0, r * 0.7, z + 0.012), north, (0, 0, math.pi / 4), bevel=0)
    if pointer:
        needle(needle_len, needle_w, (0, 0, z + 0.05), math.radians(15))


def needle(length, width, loc, angle):
    """A flat diamond needle: red north half, polished steel south half, brass cap."""
    x, y, z = loc
    for sign, mat in ((1, c.plain((0.85, 0.08, 0.06), 0.35, "needle-red")), (-1, nickel())):
        bm = bmesh.new()
        tip = Vector((0, sign * length / 2, 0))
        side_a, side_b = Vector((width / 2, 0, 0)), Vector((-width / 2, 0, 0))
        top = Vector((0, 0, width * 0.15))
        vs = [bm.verts.new(v) for v in (tip, side_a, side_b, top)]
        bm.faces.new((vs[0], vs[1], vs[3]))
        bm.faces.new((vs[0], vs[3], vs[2]))
        bm.faces.new((vs[0], vs[2], vs[1]))
        bm.faces.new((vs[1], vs[2], vs[3]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        o = c.mesh_object("needle", bm, mat, smooth=False)
        o.location = (x, y, z)
        o.rotation_euler = (0, 0, angle)
    c.cylinder(width * 0.06, 0.05, (x, y, z - 0.05), brass(), segments=16)
    sphere(width * 0.28, (x, y, z + width * 0.1), brass(), scale=(1, 1, 0.6))


def motor():
    """An electric motor lying along X: finned painted housing, end bells, shaft, feet, terminal box."""
    body = paint((0.12, 0.20, 0.25), "motor-paint")
    alu = c.metal((0.78, 0.78, 0.80), 0.35, "alu")
    rod((-0.55, 0, 0.55), (0.45, 0, 0.55), 0.42, body, segments=64)
    for k in range(14):
        a = 2 * math.pi * k / 14
        if math.sin(a) < -0.5:
            continue
        obox((0.9, 0.035, 0.09), (-0.05, 0.44 * math.cos(a), 0.55 + 0.44 * math.sin(a)), body, (a, 0, 0), bevel=0.008)
    for x0, x1 in ((-0.7, -0.55), (0.45, 0.6)):
        rod((x0, 0, 0.55), (x1, 0, 0.55), 0.38, alu, segments=64)
    sphere(0.3, (-0.7, 0, 0.55), alu, scale=(0.35, 1, 1))
    rod((0.6, 0, 0.55), (1.0, 0, 0.55), 0.07, steel(0.2))
    obox((0.12, 0.02, 0.02), (0.85, 0, 0.625), steel(), bevel=0.002)
    for y in (-0.3, 0.3):
        obox((0.95, 0.14, 0.22), (-0.05, y, 0.11), body, bevel=0.02)
    obox((0.32, 0.3, 0.2), (-0.05, 0, 1.02), body, bevel=0.03)
    rod((-0.05, -0.15, 1.02), (-0.05, -0.27, 1.02), 0.05, c.plain((0.05, 0.05, 0.05), 0.5, "gland"))


def compass_case(r, h, dome_h, face, ribbon=None):
    """Brass case (lathe), face, needle, glass dome, bow."""
    lathe([(0, 0), (r, 0), (r + 0.02, 0.02), (r + 0.02, h), (r - 0.03, h), (r - 0.04, h - 0.03), (0, h - 0.03)],
          brass())
    compass_rose(r - 0.07, h - 0.03, (r - 0.1) * 1.8, 0.14, face)
    sphere(r - 0.03, (0, 0, h - 0.03), glass(), scale=(1, 1, dome_h / (r - 0.03)), segments=64, rings=32)
    torus(r - 0.02, 0.025, (0, 0, h), brass())
    # stem and bow
    rod((0, r + 0.02, h * 0.55), (0, r + 0.14, h * 0.55), 0.05, brass())
    torus(0.1, 0.025, (0, r + 0.25, h * 0.55), brass(), rotation=(0, math.pi / 2, 0))
    if ribbon:
        torus(r + 0.035, 0.03, (0, 0, h * 0.45), c.plain(ribbon, 0.6, "ribbon"), scale=(1, 1, 1.4))


def rocket(body, band, flame_colour, x):
    """A small shuttle: ogive body, bands, four fins, exhaust plume."""
    # straight body to 0.95, then an ogive to the tip
    prof = [(0, 0.2), (0.2, 0.2), (0.22, 0.3)]
    for i in range(12):
        t = i / 11
        prof.append((0.22 * (1 - t ** 1.8) ** 0.8 + 0.001, 0.95 + 0.6 * t))
    prof.append((0, 1.56))
    lathe(prof, body, (x, 0, 0), segments=64)
    for z in (0.45, 0.85):
        torus(0.222, 0.018, (x, 0, z), band)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        obox((0.22, 0.025, 0.3), (x + 0.26 * math.cos(a), 0.26 * math.sin(a), 0.33), band, (0, 0, a), bevel=0.01)
    plume = veil(flame_colour, 3, "plume-%.2f" % flame_colour[0])
    c.cylinder(0.16, 0.5, (x, 0, -0.3), plume, segments=32, r_top=0.12)
    c.cylinder(0.07, 0.45, (x, 0, -0.25), emission((1.0, 0.85, 0.6), 5, "plume-core"), segments=24, r_top=0.08)
    c.point((x, 0, -0.1), 60, colour=flame_colour, radius=0.15)


def magneta_planet(radius, loc):
    """Black magnetite sand, dark red hematite plateaux, mirror-black ferrofluid lakes; aurora at the pole."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=128, ring_count=64)
    ball = bpy.context.object
    ball.data.shade_smooth()
    m = bpy.data.materials.new("magneta-planet")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    land = nodes.new("ShaderNodeTexNoise")
    land.inputs["Scale"].default_value = 2.2
    land.inputs["Detail"].default_value = 8
    land.inputs["Distortion"].default_value = 0.8
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.38, (0.025, 0.024, 0.03, 1)
    els[1].position, els[1].color = 0.74, (0.34, 0.085, 0.05, 1)
    e = els.new(0.56)
    e.color = (0.075, 0.07, 0.075, 1)
    links.new(coords.outputs["Object"], land.inputs["Vector"])
    links.new(land.outputs["Fac"], ramp.inputs[0])
    lakes = nodes.new("ShaderNodeTexNoise")
    lakes.inputs["Scale"].default_value = 1.4
    lakes.inputs["Detail"].default_value = 3
    links.new(coords.outputs["Object"], lakes.inputs["Vector"])
    mask = nodes.new("ShaderNodeMapRange")
    mask.inputs[1].default_value = 0.63
    mask.inputs[2].default_value = 0.645
    links.new(lakes.outputs["Fac"], mask.inputs[0])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    links.new(mask.outputs[0], mix.inputs["Factor"])
    links.new(ramp.outputs[0], mix.inputs["A"])
    mix.inputs["B"].default_value = (0.004, 0.004, 0.006, 1)
    links.new(mix.outputs["Result"], b.inputs["Base Color"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs[3].default_value = 0.85
    rough.inputs[4].default_value = 0.04
    links.new(mask.outputs[0], rough.inputs[0])
    links.new(rough.outputs[0], b.inputs["Roughness"])
    links.new(mask.outputs[0], b.inputs["Coat Weight"])
    ball.data.materials.append(m)
    x, y, z = loc
    # aurora curtains around the north magnetic pole, tilted a little
    tilt = (math.radians(14), math.radians(-8), 0)
    for k, (col, lat, s) in enumerate(((GREEN, 64, 3.0), (VIOLET, 56, 2.4), (VIOLET, 72, 2.0))):
        la = math.radians(lat)
        torus(radius * math.cos(la) * 1.03, radius * 0.03, (x, y, z + radius * math.sin(la) * 1.02),
              veil(col, 0.7 if col == GREEN else 1.0, "aurora-%d" % k), rotation=tilt, scale=(1, 1, s), segments=96)
    sphere(radius * 1.03, loc, veil((0.50, 0.30, 1.0), 1.5, "magneta-air", rim=True), segments=96, rings=48)


def wax_planet(radius, loc):
    """Wax-O as on its star map: a marbled ball of wax with glowing molten seas."""
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc, segments=128, ring_count=64)
    ball = bpy.context.object
    ball.data.shade_smooth()
    m = c.wax(c.IVORY, "wax-planet", scale=0.08 * radius, rough=0.35)
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    swirl = nodes.new("ShaderNodeTexNoise")
    swirl.inputs["Scale"].default_value = 1.2 / radius
    swirl.inputs["Detail"].default_value = 6
    swirl.inputs["Distortion"].default_value = 3
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.32, (*c.LAVENDER, 1)
    els[1].position, els[1].color = 0.70, (0.95, 0.52, 0.12, 1)
    for pos, col in ((0.42, c.ROSE), (0.5, c.IVORY), (0.58, (0.9, 0.85, 0.75)), (0.64, c.SAGE)):
        e = els.new(pos)
        e.color = (*col, 1)
    links.new(coords.outputs["Object"], swirl.inputs["Vector"])
    links.new(swirl.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    seas = nodes.new("ShaderNodeMapRange")
    seas.inputs[1].default_value = 0.66
    seas.inputs[2].default_value = 0.72
    seas.inputs[3].default_value = 0.0
    seas.inputs[4].default_value = 1.5
    links.new(swirl.outputs["Fac"], seas.inputs[0])
    b.inputs["Emission Color"].default_value = (1.0, 0.45, 0.1, 1)
    links.new(seas.outputs[0], b.inputs["Emission Strength"])
    ball.data.materials.append(m)
    sphere(radius * 1.03, loc, veil((1.0, 0.7, 0.4), 0.6, "wax-air", rim=True), segments=96, rings=48)


def field_ring(n=8, radius=0.75, arcs=True):
    """Magneta's relay / field coil: coils in a ring around a black glass core."""
    c.cylinder(1.15, 0.2, (0, 0, 0), principled("basalt", (0.10, 0.10, 0.11), 0.7, bump=0.3, bump_scale=20),
               segments=6, bevel=0.03)
    sphere(0.38, (0, 0, 0.62), black_glass(), segments=64, rings=32)
    c.cylinder(0.28, 0.25, (0, 0, 0.2), dark_steel(), segments=48)
    for k in range(n):
        a = 2 * math.pi * k / n
        group(lambda: bobbin(0.2, 0.08, 0.42, 0.17, turns=14),
              (radius * math.cos(a), radius * math.sin(a), 0.62), (0, math.pi / 2, a), 1.0)
    torus(radius, 0.025, (0, 0, 0.62), copper(), segments=96)
    if arcs:
        for k in range(0, n, 2):
            a = 2 * math.pi * k / n + 0.2
            arc((0.36 * math.cos(a), 0.36 * math.sin(a), 0.7),
                ((radius - 0.2) * math.cos(a), (radius - 0.2) * math.sin(a), 0.72), k + 3,
                thick=0.008, jag=0.035, bow=(0, 0, 0.06), light=8, branches=0)
        c.point((0, 0, 0.7), 30, colour=VIOLET, radius=0.3)


def wax_chest():
    """Wax-O's relay: a sealed chest of ivory wax, a red seal, candles at the corners."""
    body = c.wax(c.IVORY, "chest-wax", scale=0.08)
    c.box((1.2, 0.9, 0.6), (0, 0, 0), body, bevel=0.06)
    c.box((1.26, 0.96, 0.14), (0, 0, 0.6), c.wax(c.HONEY, "chest-lid", scale=0.06), bevel=0.04)
    sphere(0.13, (0, -0.47, 0.45), c.wax((0.65, 0.08, 0.06), "seal-wax", scale=0.02), scale=(1, 0.35, 1))
    rng = random.Random(4)
    for dx, dy in ((-0.5, -0.35), (0.5, -0.35), (-0.5, 0.35), (0.5, 0.35)):
        before = {o.name for o in bpy.context.scene.objects}
        c.candle(dx, dy, 0.06, 0.3, c.IVORY, rng)
        for o in bpy.context.scene.objects:
            if o.name not in before:
                o.location.z += 0.74


def balance():
    """A brass trade balance; returns the two pan centres."""
    b = brass()
    c.cylinder(0.35, 0.08, (0, 0, 0), b, segments=48, bevel=0.01)
    rod((0, 0, 0.08), (0, 0, 1.35), 0.04, b)
    sphere(0.06, (0, 0, 1.38), b)
    rod((-0.85, 0, 1.33), (0.85, 0, 1.33), 0.025, b)
    pans = []
    for x in (-0.8, 0.8):
        z = 0.6
        for k in range(3):
            a = 2 * math.pi * k / 3
            rod((x, 0, 1.33), (x + 0.3 * math.cos(a), 0.3 * math.sin(a), z + 0.06), 0.006, b, segments=6)
        lathe([(0, z), (0.3, z + 0.06), (0.32, z + 0.07), (0.3, z + 0.075), (0, z + 0.015)], b)
        pans.append((x, 0, z + 0.03))
    return pans


# ---------------------------------------------------------------- item icons

def icon_ferrite_powder():
    heap(0.6, 0.35, ferrite_powder(), seed=3, grains=40, grain=0.035)


def icon_mica_tape():
    mica = principled("mica", (0.78, 0.58, 0.32), 0.18, coat=0.6, transmission=0.55, ior=1.58)
    core = c.plain((0.60, 0.46, 0.30), 0.85, "cardboard")
    ring(0.55, 0.3, 0.3, (0, 0, 0), mica)
    ring(0.3, 0.22, 0.32, (0, 0, -0.01), core)
    sheet(0.7, 0.3, (0.35, -0.555, 0.15), mica, wave=0.03, waves=1.5, rotation=(math.pi / 2, 0, 0))


def icon_insulated_wire():
    """A loose coil of cotton-covered, varnished wire; the ends stripped to copper."""
    cover = principled("wire-cover", (0.42, 0.12, 0.06), 0.45, coat=0.8, bump=0.3, bump_scale=300)
    rng = random.Random(2)
    pts = []
    turns, n = 4, 4 * 40
    for i in range(n + 1):
        t = 2 * math.pi * turns * i / n
        r = 0.5 + 0.03 * math.sin(i * 0.37) + rng.uniform(-0.01, 0.01)
        pts.append((r * math.cos(t), r * math.sin(t) * 0.92, 0.05 + 0.09 * i / n + 0.015 * math.sin(t * 3)))
    lead_a = [pts[0], (0.75, -0.15, 0.04), (0.95, -0.3, 0.03)]
    lead_b = [pts[-1], (0.7, 0.2, 0.2), (0.92, 0.32, 0.22)]
    curve_path(pts, 0.035, cover, "coil", smooth=False)
    curve_path(lead_a, 0.035, cover, "lead")
    curve_path(lead_b, 0.035, cover, "lead")
    rod((0.95, -0.3, 0.03), (1.08, -0.39, 0.03), 0.02, copper())
    rod((0.92, 0.32, 0.22), (1.06, 0.4, 0.23), 0.02, copper())


def icon_coil():
    group(coil, (0, 0, 0.5), (0, math.radians(90), math.radians(20)))


def icon_ferrite_magnet():
    f = ferrite()
    ring(0.55, 0.22, 0.2, (0, 0, 0), f)
    ring(0.55, 0.22, 0.2, (0.15, 0.62, 0.1), f, rotation=(math.radians(-62), 0, 0))
    pts = []
    rng = random.Random(5)
    for _ in range(26):
        a = rng.uniform(math.pi * 1.1, math.pi * 1.9)
        r = 0.56
        pts.append((((r + 0.02) * math.cos(a), (r + 0.02) * math.sin(a), rng.uniform(0.03, 0.18)),
                    (math.cos(a), math.sin(a), 0.2)))
    filings(pts, length=0.08, seed=5)


def icon_rare_earth_oxide():
    porcelain = principled("porcelain", (0.92, 0.92, 0.90), 0.15, coat=0.6)
    lathe([(0, 0), (0.45, 0), (0.7, 0.18), (0.68, 0.2), (0.44, 0.04), (0, 0.04)], porcelain)
    heap(0.48, 0.28, principled("nd-oxide", (0.62, 0.60, 0.80), 0.95, bump=0.5, bump_scale=150), (0, 0, 0.04),
         seed=7, grains=0)


def icon_neodymium_magnet():
    n = nickel()
    for i in range(5):
        c.cylinder(0.4, 0.1, (0.015 * (i % 2), 0, i * 0.105), n, segments=96, bevel=0.012)
    group(lambda: c.cylinder(0.4, 0.1, (0, 0, -0.05), n, segments=96, bevel=0.012), (0.62, -0.25, 0.32),
          (0, math.radians(72), math.radians(-20)))
    rng = random.Random(9)
    pts = []
    for _ in range(30):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.25, 0.4)
        pts.append(((d * math.cos(a), d * math.sin(a), 0.56), (d * math.cos(a), d * math.sin(a), 0.9)))
    filings(pts, length=0.09, seed=9)


def icon_electromagnet():
    yoke = dark_steel()
    obox((1.25, 0.38, 0.22), (0, 0, 0.11), yoke, bevel=0.02)
    for x in (-0.42, 0.42):
        c.cylinder(0.15, 1.0, (x, 0, 0.22), yoke, segments=48)
        group(lambda: bobbin(0.3, 0.16, 0.6, 0.27, turns=18), (x, 0, 0.3))
        c.cylinder(0.17, 0.06, (x, 0, 1.22), steel(0.2), segments=48, bevel=0.01)
    obox((1.25, 0.34, 0.16), (0, 0, 1.36), steel(0.25), bevel=0.02)
    curve_path([(-0.69, 0, 0.6), (-0.85, -0.2, 0.4), (-0.95, -0.35, 0.05)], 0.02, enamel(), "lead")
    curve_path([(0.69, 0, 0.6), (0.85, -0.2, 0.4), (0.95, -0.35, 0.05)], 0.02, enamel(), "lead")


def icon_electric_motor():
    motor()


def icon_capacitor():
    sleeve = paint((0.20, 0.10, 0.36), "cap-sleeve", 0.35)
    alu = c.metal((0.80, 0.80, 0.82), 0.3, "alu")
    c.cylinder(0.33, 0.95, (0, 0, 0), sleeve, segments=96, bevel=0.03)
    obox((0.12, 0.012, 0.8), (0.0, -0.33, 0.48), c.plain((0.85, 0.85, 0.88), 0.4, "stripe"), bevel=0)
    for z in range(4):
        obox((0.06, 0.016, 0.015), (0.0, -0.335, 0.2 + z * 0.17), c.plain((0.2, 0.1, 0.36), 0.4, "minus"), bevel=0)
    c.cylinder(0.31, 0.03, (0, 0, 0.95), bakelite(), segments=96, bevel=0.01)
    torus(0.31, 0.02, (0, 0, 0.94), alu)
    for x in (-0.13, 0.13):
        c.cylinder(0.06, 0.1, (x, 0, 0.98), brass(), segments=6, bevel=0.005)
        c.cylinder(0.025, 0.08, (x, 0, 1.08), brass(), segments=16)
    obox((0.04, 0.04, 0.03), (-0.13, 0.12, 0.99), c.plain((0.8, 0.1, 0.1), 0.5, "plus"), bevel=0)


def icon_thermostat():
    base = bakelite()
    c.cylinder(0.6, 0.14, (0, 0, 0), base, segments=96, bevel=0.03)
    torus(0.57, 0.03, (0, 0, 0.14), brass(), segments=96)
    for k in range(12):
        a = math.radians(-60 + k * 20)
        obox((0.012, 0.06, 0.006), (0.5 * math.cos(a), 0.5 * math.sin(a), 0.15), c.plain((0.95, 0.92, 0.85), 0.5,
             "scale-mark"), (0, 0, a + math.pi / 2), bevel=0)
    # bimetallic spiral: copper face outward, steel inward
    for mat, dr in ((copper(), 0.0), (steel(0.25), -0.012)):
        pts = []
        turns, n = 3.2, 160
        for i in range(n + 1):
            t = 2 * math.pi * turns * i / n
            r = 0.07 + 0.3 * i / n + dr
            pts.append((r * math.cos(t), r * math.sin(t), 0.22))
        curve_path(pts, 0.0, mat, "bimetal", smooth=False, extrude=0.06)
    c.cylinder(0.06, 0.18, (0, 0, 0.14), brass(), segments=24)
    end = (0.37 * math.cos(2 * math.pi * 3.2), 0.37 * math.sin(2 * math.pi * 3.2), 0.22)
    rod(end, (0.42, -0.25, 0.28), 0.015, brass())
    sphere(0.035, (0.42, -0.25, 0.28), c.metal((0.9, 0.9, 0.92), 0.1, "silver"))
    c.cylinder(0.04, 0.16, (0.48, -0.28, 0.14), brass(), segments=6)
    # adjusting knob
    c.cylinder(0.12, 0.12, (-0.32, -0.3, 0.14), c.plain((0.75, 0.10, 0.08), 0.35, "knob"), segments=24, bevel=0.02)


def icon_compass():
    compass_case(0.55, 0.2, 0.12, c.plain((0.93, 0.89, 0.78), 0.6, "face-cream"))


def icon_compass_pack():
    """Science pack: a tall brass compass case under a glass dome, the face lit by the aurora."""
    face = principled("aurora-face", (0.03, 0.04, 0.08), 0.4)
    face.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (*GREEN, 1)
    face.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0.12
    compass_case(0.5, 0.55, 0.42, face, ribbon=(0.50, 0.22, 0.75))
    torus(0.41, 0.014, (0, 0, 0.535), emission(VIOLET, 3, "pack-ring"), segments=96)
    torus(0.3, 0.008, (0, 0, 0.535), emission(GREEN, 2, "pack-ring-2"), segments=96)
    c.point((0, -0.1, 0.8), 6, colour=GREEN, radius=0.2)


def icon_paraffin_paper():
    paper = paraffin_paper()
    core = c.plain((0.60, 0.46, 0.30), 0.85, "cardboard")
    ring(0.36, 0.11, 1.0, (0, 0, 0.36), paper, rotation=(0, math.pi / 2, 0))
    ring(0.11, 0.08, 1.02, (-0.01, 0, 0.36), core, rotation=(0, math.pi / 2, 0))
    sheet(1.0, 0.75, (0.5, -0.38, 0.004), paper, wave=0.03, waves=2.5, rotation=(0, 0, math.pi / 2))


def icon_wax_cartridge():
    """A sealed steel cartridge of white paraffin (phase-change coolant), seen through a glass band."""
    s = steel(0.25)
    wax = c.wax(PARAFFIN, "paraffin", scale=0.03)
    y, z = 0, 0.3
    rod((-0.6, y, z), (0.6, y, z), 0.26, wax, segments=64)
    rod((-0.6, y, z), (-0.12, y, z), 0.28, s, segments=64)
    rod((0.22, y, z), (0.6, y, z), 0.28, s, segments=64)
    rod((-0.12, y, z), (0.22, y, z), 0.285, glass(), segments=64)
    for x in (-0.12, 0.22, -0.45, 0.45):
        group(lambda: torus(0.285, 0.02, (0, 0, 0), s), (x, y, z), (0, math.pi / 2, 0))
    for x0, x1 in ((-0.66, -0.6), (0.6, 0.66)):
        rod((x0, y, z), (x1, y, z), 0.26, brass(), segments=64)
    rod((0.66, y, z), (0.78, y, z), 0.1, brass(), segments=6)
    sphere(0.12, (-0.67, y, z + 0.0), c.wax((0.65, 0.08, 0.06), "seal-wax", scale=0.02), scale=(0.35, 1, 1))
    obox((0.9, 0.15, 0.06), (0, 0, 0.03), s, bevel=0.01)


def icon_wax_grease():
    tin = c.metal((0.82, 0.82, 0.80), 0.22, "tin")
    grease = c.liquid((0.86, 0.62, 0.22), "grease", scale=0.02)
    lathe([(0, 0), (0.5, 0), (0.52, 0.02), (0.52, 0.32), (0.5, 0.34), (0.48, 0.32), (0.48, 0.03), (0, 0.03)], tin)
    c.cylinder(0.48, 0.24, (0, 0, 0.03), grease, segments=96)
    for k, (r, z) in enumerate(((0.22, 0.27), (0.14, 0.33), (0.07, 0.38))):
        sphere(r, (0.04 * k, 0.02, z), grease, scale=(1, 1, 0.5))
    # the lid, leaning on the tin
    def lid():
        lathe([(0, 0), (0.54, 0), (0.54, 0.07), (0.52, 0.07), (0.52, 0.01), (0, 0.01)], tin)
        c.cylinder(0.4, 0.004, (0, 0, -0.004), c.plain((0.92, 0.75, 0.35), 0.6, "lid-label"), segments=64)
        torus(0.3, 0.012, (0, 0, -0.006), c.plain((0.55, 0.20, 0.08), 0.6, "lid-ring"))
    group(lid, (0.1, 0.62, 0.45), (math.radians(-70), 0, 0))


ICONS = {
    "magneta-ferrite-powder": icon_ferrite_powder,
    "magneta-mica-tape": icon_mica_tape,
    "magneta-insulated-wire": icon_insulated_wire,
    "magneta-coil": icon_coil,
    "magneta-ferrite-magnet": icon_ferrite_magnet,
    "magneta-rare-earth-oxide": icon_rare_earth_oxide,
    "magneta-neodymium-magnet": icon_neodymium_magnet,
    "magneta-electromagnet": icon_electromagnet,
    "magneta-electric-motor": icon_electric_motor,
    "magneta-capacitor": icon_capacitor,
    "magneta-thermostat": icon_thermostat,
    "magneta-compass": icon_compass,
    "magneta-compass-pack": icon_compass_pack,
    "wax-o-paraffin-paper": icon_paraffin_paper,
    "wax-o-wax-cartridge": icon_wax_cartridge,
    "wax-o-wax-grease": icon_wax_grease,
}


# ---------------------------------------------------------------- technology pictures

def tech_first_spark():
    rock(0.6, (0, 0, 0.35), lodestone(), 4, roughness=0.22, scale=(1.2, 1, 0.75))
    rng = random.Random(3)
    pts = []
    for _ in range(40):
        a, b = rng.uniform(-0.6, 0.9), rng.uniform(0, 6.28)
        d = Vector((math.cos(b) * math.cos(a) * 0.72, math.sin(b) * math.cos(a) * 0.6, 0.35 + math.sin(a) * 0.45))
        pts.append((tuple(d), tuple(d - Vector((0, 0, 0.35)))))
    filings(pts, length=0.06, seed=3)
    cover = principled("wire-cover", (0.42, 0.12, 0.06), 0.45, coat=0.8)
    curve_path([(1.6, -0.6, 0.02), (1.3, -0.35, 0.2), (1.1, -0.15, 0.55)], 0.035, cover, "wire")
    rod((1.1, -0.15, 0.55), (1.0, -0.08, 0.66), 0.02, copper())
    arc((1.0, -0.08, 0.66), (0.62, 0.0, 0.62), 11, thick=0.014, jag=0.05, bow=(0, 0, 0.1), light=60)


def tech_induction():
    ceramic = principled("crucible", (0.55, 0.52, 0.48), 0.8, bump=0.3, bump_scale=60)
    lathe([(0, 0), (0.38, 0), (0.42, 0.75), (0.36, 0.75), (0.32, 0.08), (0, 0.08)], ceramic)
    hot = principled("hot-iron", (0.3, 0.08, 0.02), 0.4)
    hot.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.30, 0.04, 1)
    hot.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 3
    c.cylinder(0.355, 0.5, (0, 0, 0.1), hot, segments=64, r_top=0.36)
    c.point((0, 0, 0.9), 80, colour=(1.0, 0.5, 0.2), radius=0.2)
    helix((0, 0), 0.6, 0.05, 0.7, 5, 0.05, copper())
    rod((0.6, 0, 0.05), (1.2, 0, 0.05), 0.05, copper())
    rod((0.6, 0, 0.7), (1.2, 0, 0.7), 0.05, copper())
    c.cylinder(0.75, 0.04, (0, 0, -0.04), bakelite(), segments=64)


def tech_winding():
    wood = c.plain((0.40, 0.23, 0.11), 0.65, "wood")
    group(lambda: bobbin(0.42, 0.12, 0.6, 0.34, flange=wood, turns=20), (-0.9, 0, 0.42), (0, math.pi / 2, 0))
    group(lambda: bobbin(0.35, 0.12, 0.6, 0.22, turns=10), (0.9, 0, 0.35), (0, math.pi / 2, 0))
    for x in (-0.9, 0.9):
        rod((x - 0.4, 0, 0.42 if x < 0 else 0.35), (x + 0.4, 0, 0.42 if x < 0 else 0.35), 0.03, steel())
    torus(0.14, 0.03, (0, -0.0, 0.95), brass(), rotation=(0, math.pi / 2, 0))
    rod((0, 0, 0), (0, 0, 0.82), 0.03, brass())
    curve_path([(-0.6, 0, 0.76), (-0.2, 0, 1.05), (0.0, 0, 1.09), (0.25, 0, 1.0), (0.6, 0, 0.57)], 0.012, enamel(), "span")
    obox((2.6, 0.6, 0.06), (0, 0, -0.03), wood, bevel=0.01)
    for x in (-0.9, 0.9):
        for y in (-0.28, 0.28):
            rod((x, y, 0), (x, y, 0.42 if x < 0 else 0.35), 0.03, wood)


def tech_magnetism():
    red = paint((0.72, 0.07, 0.05), "magnet-red", 0.35)
    pts = [(0.5, 0.35, 0.15), (-0.2, 0.35, 0.15)]
    for i in range(1, 12):
        a = math.pi / 2 + math.pi * i / 12
        pts.append((-0.2 + 0.35 * math.cos(a), 0.35 * math.sin(a), 0.15))
    pts += [(-0.2, -0.35, 0.15), (0.5, -0.35, 0.15)]
    curve_path(pts, 0.13, red, "horseshoe", smooth=False)
    for y in (0.35, -0.35):
        rod((0.5, y, 0.15), (0.72, y, 0.15), 0.13, steel(0.2))
    field = emission(VIOLET, 2.0, "field")
    rng = random.Random(2)
    fpts = []
    for k, spread in enumerate((0.25, 0.45, 0.7, 1.0)):
        line = []
        for i in range(25):
            t = i / 24
            a = math.pi * t
            x = 0.74 + spread * math.sin(a)
            y = 0.35 * math.cos(a) * (1 + spread * 0.9)
            line.append((x, y, 0.15 + 0.12 * spread * math.sin(a)))
            if i % 2 == 0 and 0 < i < 24:
                da = Vector((math.cos(a) * spread, -math.sin(a) * 0.35 * (1 + spread * 0.9), 0))
                fpts.append(((x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), 0.01), tuple(da)))
        o = curve_path(line, 0.008, field, "field-line")
        o.visible_shadow = False
    filings(fpts, length=0.07, seed=2)
    c.point((1.1, 0, 0.5), 25, colour=VIOLET, radius=0.3)


def tech_separation():
    s = steel(0.3)
    rod((0, -0.6, 0.9), (0, 0.6, 0.9), 0.45, s, segments=96)
    for y in (-0.62, 0.62):
        rod((0, y - 0.02, 0.9), (0, y + 0.02, 0.9), 0.47, dark_steel(), segments=96)
    # magnet sector glowing faintly through the drum shell
    group(lambda: torus(0.455, 0.006, (0, 0, 0), emission(VIOLET, 10, "sector")), (0, -0.3, 0.9), (math.pi / 2, 0, 0))
    group(lambda: torus(0.455, 0.006, (0, 0, 0), emission(VIOLET, 10, "sector")), (0, 0.3, 0.9), (math.pi / 2, 0, 0))
    lathe([(0.12, 0), (0.45, 0.45), (0.42, 0.45), (0.1, 0.02)], dark_steel(), (-0.3, 0, 1.25), segments=48)
    sand = ferrite_powder()
    mona = principled("monazite", (0.70, 0.55, 0.32), 0.9, bump=0.5, bump_scale=150)
    rng = random.Random(4)
    for _ in range(40):
        t = rng.uniform(0, 1)
        sphere(0.025, (-0.3 + 0.1 * t, rng.uniform(-0.4, 0.4), 1.3 - 0.0 * t), sand if rng.random() < 0.6 else mona)
    for _ in range(40):
        z = rng.uniform(0.05, 0.75)
        sphere(0.025, (0.55 + 0.25 * (0.75 - z), rng.uniform(-0.4, 0.4), z), mona)
    for _ in range(25):
        a = rng.uniform(math.pi * 1.1, math.pi * 1.45)
        sphere(0.025, (0.48 * math.cos(a), rng.uniform(-0.4, 0.4), 0.9 + 0.48 * math.sin(a)), sand)
    heap(0.4, 0.3, sand, (-0.6, 0, 0), seed=5, grains=10, grain=0.03)
    heap(0.4, 0.3, mona, (0.85, 0, 0), seed=6, grains=10, grain=0.03)
    obox((0.04, 1.2, 0.5), (0.15, 0, 0.25), dark_steel(), bevel=0.005)


def tech_ferrofluid():
    s = steel(0.3)
    c.cylinder(0.55, 0.12, (0, 0, -0.14), nickel(), segments=96, bevel=0.01)
    c.cylinder(0.85, 0.03, (0, 0, -0.02), s, segments=96, bevel=0.005)
    f = ferrofluid()
    sphere(0.72, (0, 0, 0.01), f, scale=(1, 1, 0.12), segments=96, rings=32)
    R, step = 0.6, 0.13
    for i in range(-7, 8):
        for j in range(-7, 8):
            x = (i + 0.5 * (j % 2)) * step
            y = j * step * 0.866
            d = math.hypot(x, y)
            if d > R:
                continue
            h = 0.08 + 0.55 * (1 - (d / R) ** 2)
            c.cylinder(0.07, h, (x, y, 0.02), f, segments=24, r_top=0.002)
    c.point((-0.9, -0.6, 0.9), 60, colour=VIOLET, radius=0.3)
    c.point((0.8, 0.6, 0.9), 40, colour=GREEN, radius=0.3)


def tech_motors():
    motor()
    teeth = 16
    def gear():
        c.cylinder(0.3, 0.1, (0, 0, -0.05), brass(), segments=64)
        for k in range(teeth):
            a = 2 * math.pi * k / teeth
            obox((0.08, 0.06, 0.1), (0.32 * math.cos(a), 0.32 * math.sin(a), 0), brass(), (0, 0, a), bevel=0.005)
    group(gear, (0.95, 0, 0.55), (0, math.pi / 2, 0))
    group(lambda: bobbin(0.3, 0.1, 0.5, 0.25, turns=14), (-0.5, -0.9, 0), (0, 0, 0))


def tech_rare_earths():
    group(icon_neodymium_magnet, (-0.55, 0.2, 0), scale=1.0)
    group(icon_rare_earth_oxide, (0.6, 0.25, 0), scale=0.85)
    heap(0.35, 0.18, principled("monazite", (0.70, 0.55, 0.32), 0.9, bump=0.5, bump_scale=150), (0.1, -0.7, 0),
         seed=8, grains=20, grain=0.03)


def tech_planet():
    magneta_planet(1.0, (0, 0, 0))


def tech_field_mastery():
    field_ring()


def tech_first_contact():
    c.candle(-0.6, 0, 0.22, 0.9, c.IVORY, random.Random(3))
    # the electrode: a copper rod rising from a coil
    group(lambda: bobbin(0.28, 0.08, 0.45, 0.24, turns=12), (0.7, 0, 0))
    rod((0.7, 0, 0.45), (0.7, 0, 1.05), 0.035, copper())
    sphere(0.07, (0.7, 0, 1.08), copper())
    arc((0.66, 0, 1.1), (-0.5, 0, 1.18), 21, thick=0.014, jag=0.03, bow=(0, 0, 0.25), light=60, branches=1)
    c.point((-0.1, -0.3, 1.2), 15, colour=(1.0, 0.6, 0.3), radius=0.3)


def tech_exchange():
    (lx, ly, lz), (rx, ry, rz) = balance()
    group(lambda: c.candle(0, 0, 0.13, 0.42, c.HONEY, random.Random(2)), (lx, ly, lz))
    group(lambda: bobbin(0.17, 0.06, 0.32, 0.14, turns=10), (rx, ry, rz + 0.17), (0, math.pi / 2, 0.3))
    arc((lx + 0.2, 0, lz + 0.55), (rx - 0.2, 0, rz + 0.4), 7, thick=0.008, jag=0.04, bow=(0, 0, 0.25), light=20,
        branches=0)


def tech_departure():
    pad = principled("pad", (0.40, 0.40, 0.42), 0.7, bump=0.2, bump_scale=30)
    c.cylinder(1.3, 0.12, (0, 0, -0.62), pad, segments=8, bevel=0.02)
    group(lambda: rocket(c.wax(c.IVORY, "rocket-wax", scale=0.05), c.wax(c.HONEY, "rocket-band", scale=0.03),
                         (1.0, 0.55, 0.2), 0), (-0.5, 0, 0))
    group(lambda: rocket(ferrite(), emission(VIOLET, 2.5, "rocket-glow"), VIOLET, 0), (0.5, 0, 0.15))


def tech_relay_link():
    group(wax_chest, (-1.0, 0, 0), scale=0.8)
    group(lambda: field_ring(arcs=False), (1.0, 0, 0), scale=0.6)
    cable = principled("cable", (0.08, 0.08, 0.08), 0.5)
    curve_path([(-0.5, -0.1, 0.25), (-0.1, -0.35, 0.03), (0.3, -0.3, 0.03), (0.65, -0.1, 0.25)], 0.035, cable, "cable")
    arc((-0.5, 0, 0.75), (0.7, 0, 0.55), 17, thick=0.012, jag=0.05, bow=(0, 0, 0.35), light=50)


def tech_choice():
    wax_planet(0.8, (-0.95, 0, 0))
    magneta_planet(0.8, (0.95, 0, 0))


TECHS = {
    "magneta-first-spark": tech_first_spark,
    "magneta-induction": tech_induction,
    "magneta-winding": tech_winding,
    "magneta-magnetism": tech_magnetism,
    "magneta-compass-science": icon_compass_pack,
    "magneta-separation": tech_separation,
    "magneta-ferrofluid": tech_ferrofluid,
    "magneta-motors": tech_motors,
    "magneta-rare-earths": tech_rare_earths,
    "planet-discovery-magneta": tech_planet,
    # "magneta-field-mastery": now rendered by tools/make_magneta_field.py
    "wax-o-twin-first-contact": tech_first_contact,
    "wax-o-twin-exchange": tech_exchange,
    "wax-o-twin-departure": tech_departure,
    "wax-o-twin-relay-link": tech_relay_link,
    "wax-o-twin-choice": tech_choice,
}
# pictures looked at from lower down (planets, rockets, standing scenes)
PITCH = {"planet-discovery-magneta": 20, "wax-o-twin-choice": 12, "wax-o-twin-departure": 18,
         "wax-o-twin-first-contact": 22, "wax-o-twin-exchange": 15}


# ---------------------------------------------------------------- camera

def icon(name, build, folder="icons", pitch_deg=35):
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
    yaw, pitch = math.radians(25), math.radians(pitch_deg)
    direction = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 512
    render(os.path.join(RAW, folder, name + ".png"), 128 if folder == "tech" else 96)


def wanted(name):
    return ONLY is None or name in ONLY


def main():
    if "icons" in JOBS:
        for name, build in ICONS.items():
            if wanted(name):
                icon(name, build)
    if "tech" in JOBS:
        for name, build in TECHS.items():
            if wanted(name):
                icon(name, build, "tech", PITCH.get(name, 35))
    print("RENDERED", ", ".join(JOBS))


main()
