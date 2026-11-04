"""The mod portal thumbnail (thumbnail.png, 144x144): Waxo and Magneta meet.
A lit pillar candle on poured wax (left) and a Magneta copper coil on black
magnetite sand (right); a violet arc leaps from the coil's terminal to the
candle flame. Big, simple shapes so it reads at 144 px.

Usage:
  python tools/make_thumbnail.py [--skip-render] [--fast]

Run with Python: renders this same file in Blender 5.2 (it builds the scene
when imported by Blender), writes tools/build/raw/thumbnail.png (576 px), then
shrinks it to thumbnail.png at the repository root.
"""

import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RAW = os.path.join(HERE, "build", "raw", "thumbnail.png")
SIZE = 576

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


# ---------------------------------------------------------------- Blender side

def blender_main():
    import bmesh
    import bpy
    from mathutils import Vector

    sys.path.insert(0, HERE)
    import concept as c

    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    fast = "--fast" in args
    c.reset()
    c.MATS.clear()
    scene = bpy.context.scene
    scene.view_settings.look = "AgX - Medium High Contrast"
    rng = random.Random(11)
    VIOLET = (0.62, 0.22, 1.0)

    # ground: poured wax on the left, black magnetite sand on the right
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=8)
    ground_mat = bpy.data.materials.new("thumb-ground")
    ground_mat.use_nodes = True
    nodes, links = ground_mat.node_tree.nodes, ground_mat.node_tree.links
    out = nodes["Material Output"]
    nodes.remove(nodes["Principled BSDF"])
    wax = nodes.new("ShaderNodeBsdfPrincipled")
    wax.inputs["Base Color"].default_value = (0.78, 0.55, 0.42, 1)
    wax.inputs["Subsurface Weight"].default_value = 1.0
    wax.inputs["Subsurface Scale"].default_value = 0.2
    wax.inputs["Roughness"].default_value = 0.3
    sand = nodes.new("ShaderNodeBsdfPrincipled")
    sand.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)
    sand.inputs["Roughness"].default_value = 0.6
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 700
    fleck = nodes.new("ShaderNodeMapRange")
    fleck.inputs[1].default_value = 0.56
    fleck.inputs[2].default_value = 0.62
    links.new(grain.outputs["Fac"], fleck.inputs[0])
    links.new(fleck.outputs[0], sand.inputs["Metallic"])
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coords.outputs["Object"], sep.inputs[0])
    wobble = nodes.new("ShaderNodeTexNoise")
    wobble.inputs["Scale"].default_value = 1.5
    add = nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.5
    links.new(wobble.outputs["Fac"], add.inputs[0])
    links.new(sep.outputs["X"], add.inputs[2])
    split = nodes.new("ShaderNodeMapRange")
    split.inputs[1].default_value = 0.15
    split.inputs[2].default_value = 0.35
    links.new(add.outputs[0], split.inputs[0])
    mix = nodes.new("ShaderNodeMixShader")
    links.new(split.outputs[0], mix.inputs[0])
    links.new(wax.outputs[0], mix.inputs[1])
    links.new(sand.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    c.mesh_object("ground", bm, ground_mat, smooth=False)

    # sky: warm dusk behind the candle, violet night behind the coil
    w = bpy.data.worlds.new("thumb-sky")
    w.use_nodes = True
    wn, wl = w.node_tree.nodes, w.node_tree.links
    wc = wn.new("ShaderNodeTexCoord")
    ws = wn.new("ShaderNodeSeparateXYZ")
    wl.new(wc.outputs["Generated"], ws.inputs[0])
    ramp = wn.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (0.11, 0.04, 0.012, 1)
    els[1].position, els[1].color = 0.7, (0.035, 0.012, 0.09, 1)
    span = wn.new("ShaderNodeMapRange")
    span.inputs[1].default_value = -0.25
    span.inputs[2].default_value = 0.25
    wl.new(ws.outputs["X"], span.inputs[0])
    wl.new(span.outputs[0], ramp.inputs[0])
    wl.new(ramp.outputs[0], wn["Background"].inputs[0])
    wn["Background"].inputs[1].default_value = 1.0
    scene.world = w

    # the candle: ivory pillar, drips, a big flame (larger than life, it must read)
    cx = -0.62
    r, hh = 0.33, 1.2
    c.cylinder(r, hh, (cx, 0, 0), c.wax(c.IVORY), segments=96)
    pool = hh - r * 0.06
    c.cylinder(r * 0.88, 0.001, (cx, 0, pool), c.liquid(tuple(v * 0.9 for v in c.IVORY)))
    c.drips("drips", (cx, 0), r, hh, c.wax(c.IVORY, "drip", scale=0.04), 7, rng, hh * 0.6)
    tip = c.wick((cx, 0, pool), r * 0.3, r * 0.04, 0.1)
    c.flame(tip, 0.58)
    flame_top = Vector(tip) + Vector((0, 0, 0.48))

    # the coil: copper winding between iron cheeks, two leads to a terminal
    kx, kz, kr, kh = 0.6, 0.52, 0.4, 0.7
    wind = c.metal((0.97, 0.56, 0.36), 0.14, "copper-wind")
    wn2, wl2 = wind.node_tree.nodes, wind.node_tree.links
    tc = wn2.new("ShaderNodeTexCoord")
    sz = wn2.new("ShaderNodeSeparateXYZ")
    wl2.new(tc.outputs["Object"], sz.inputs[0])
    wave = wn2.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.inputs["Scale"].default_value = 18
    wl2.new(tc.outputs["Object"], wave.inputs["Vector"])
    bump = wn2.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    wl2.new(wave.outputs["Fac"], bump.inputs["Height"])
    wl2.new(bump.outputs["Normal"], wn2["Principled BSDF"].inputs["Normal"])
    iron = c.metal((0.08, 0.08, 0.09), 0.45, "iron")
    c.cylinder(kr, kh, (kx, 0, kz - kh / 2), wind, segments=96)
    c.cylinder(0.12, kh + 0.3, (kx, 0, kz - kh / 2 - 0.15), iron, segments=48)
    for z in (kz - kh / 2 - 0.05, kz + kh / 2):
        c.cylinder(kr * 1.3, 0.05, (kx, 0, z), iron, segments=96, bevel=0.01)
    c.cylinder(0.22, kz - kh / 2 - 0.05, (kx, 0, 0), iron, segments=64)
    terminal = Vector((kx - 0.14, -0.05, 1.4))
    for dx in (-0.2, 0.12):
        lead = bpy.data.curves.new("lead", "CURVE")
        lead.dimensions = "3D"
        lead.bevel_depth = 0.022
        sp = lead.splines.new("BEZIER")
        sp.bezier_points.add(2)
        for p, co in zip(sp.bezier_points, ((kx + dx, -kr + 0.02, kz + 0.1), (kx + dx * 0.6, -0.15, kz + kh / 2 + 0.25),
                                            tuple(terminal))):
            p.co = co
            p.handle_left_type = p.handle_right_type = "AUTO"
        lead.materials.append(c.metal((0.97, 0.56, 0.36), 0.13, "copper"))
        c.link(bpy.data.objects.new("lead", lead))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, location=terminal)
    bpy.context.object.data.materials.append(c.metal((0.97, 0.56, 0.36), 0.13, "copper"))
    bpy.context.object.data.shade_smooth()

    # the arc: from the terminal to the flame, jagged, a white-violet core in a halo
    def emit(name, colour, strength, alpha=1.0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        n, l = m.node_tree.nodes, m.node_tree.links
        n.remove(n["Principled BSDF"])
        e = n.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = (*colour, 1)
        e.inputs["Strength"].default_value = strength
        if alpha < 1:
            t = n.new("ShaderNodeBsdfTransparent")
            mx = n.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = alpha
            l.new(t.outputs[0], mx.inputs[1])
            l.new(e.outputs[0], mx.inputs[2])
            l.new(mx.outputs[0], n["Material Output"].inputs["Surface"])
        else:
            l.new(e.outputs[0], n["Material Output"].inputs["Surface"])
        return m

    core = emit("arc-core", tuple(0.6 + 0.4 * v for v in VIOLET), 14)
    halo = emit("arc-halo", VIOLET, 3.0, alpha=0.4)
    a, b = terminal, flame_top + Vector((0.08, 0, -0.12))
    d = b - a
    p1 = Vector((0, 0, 1)).cross(d).normalized()
    p2 = d.cross(p1).normalized()
    spark = random.Random(4)
    pts = []
    for i in range(13):
        s = i / 12
        env = math.sin(math.pi * s) ** 0.7
        off = (p1 * spark.uniform(-1, 1) * 0.6 + p2 * spark.uniform(-1, 1)) * 0.11 * env * d.length
        pts.append(a + d * s + off + Vector((0, 0, 0.18 * env)))
    for thickness, mat in ((0.028, core), (0.09, halo)):
        cu = bpy.data.curves.new("arc", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = thickness
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (*co, 1)
        cu.materials.append(mat)
        o = c.link(bpy.data.objects.new("arc", cu))
        o.visible_shadow = False
    c.point(tuple(a + d * 0.5 + Vector((0, -0.3, 0.2))), 40, VIOLET, 0.3)
    c.point((kx + 0.6, -0.8, 1.0), 25, (0.55, 0.35, 1.0), 0.6)
    c.sun(0.8, (0.6, 0.5, -0.5), (1.0, 0.75, 0.55))
    c.point((kx - 0.1, -1.3, 1.0), 45, (1.0, 0.82, 0.7), 0.5)  # fill: the copper must shine

    cam = bpy.data.cameras.new("camera")
    cam.lens = 68
    obj = c.link(bpy.data.objects.new("camera", cam))
    target = Vector((0.0, 0, 0.82))
    obj.location = target + Vector((0, -6.0, 1.9))
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 48 if fast else 256
    c.bloom()
    os.makedirs(os.path.dirname(RAW), exist_ok=True)
    scene.render.filepath = RAW
    bpy.ops.render.render(write_still=True)
    print("WROTE", RAW)


# ---------------------------------------------------------------- Python side

def main():
    from PIL import Image, ImageFilter
    sys.path.insert(0, HERE)
    import make_graphics as mg

    if "--skip-render" not in sys.argv:
        cmd = [mg.BLENDER, "--background", "--factory-startup", "--python", os.path.abspath(__file__), "--"]
        if "--fast" in sys.argv:
            cmd.append("--fast")
        subprocess.run(cmd, check=True)
    img = Image.open(RAW).convert("RGB")
    small = img.resize((144, 144), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=2))
    path = os.path.join(REPO, "thumbnail.png")
    small.save(path, optimize=True)
    print("thumbnail:", path)


if IN_BLENDER:
    blender_main()
elif __name__ == "__main__":
    main()
