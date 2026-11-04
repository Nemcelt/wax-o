"""Magneta concept renders: hero shots for the spec (run inside Blender 5.2).

Usage:
  blender --background --factory-startup --python tools/render_magneta_world.py -- <shot> [--samples N] [--scale 50]

Game assets (raw renders for tools/make_magneta_world.py, in tools/build/raw/):
  icons     magnetite, monazite, mica, ferrofluid icons (--names a,b for some only)
  rocks     the lodestone rock, 4 variations, in Factorio projection (color + shadow)
  planet    Magneta from space, wrapped in its auroral ovals
  ores      the ore sheets (magnetite, monazite, mica): 8 variations x 8 richness stages, shadows baked
  decor     every decorative (iron filings, pebbles, basalt, mica flakes, ferrofluid puddles...), one grid
  tech      the magneta-first-spark technology picture (a lodestone bristling with filings)

Shots:
  dunes     black magnetite dunes under the permanent aurora, basalt organs on the horizon
  lake      a ferrofluid lake: a black mirror bristling with Rosensweig spikes, a lodestone on the far shore
  monolith  a giant lodestone, iron filings standing along its field lines
  plateau   dark red hematite mesas and basalt organs, a ferrofluid pool reflecting the aurora

Writes tools/build/magneta-concept/<shot>.png (1920x1080). Units are metres.
The aurora curtains are additive emissive ribbons: they are the main light of
every shot, so the ground takes their green and violet.
"""

import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402  (reset, bloom, mesh helpers)

BUILD = os.path.join(HERE, "build", "magneta-concept")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOT = ARGS[0] if ARGS and not ARGS[0].startswith("--") else "dunes"
PERCENT = int(ARGS[ARGS.index("--scale") + 1]) if "--scale" in ARGS else 100

AURORA_GREEN = (0.10, 1.0, 0.35)
AURORA_TEAL = (0.05, 0.85, 0.65)
AURORA_VIOLET = (0.45, 0.08, 1.0)
AURORA_MAGENTA = (0.85, 0.10, 0.75)


# ---------------------------------------------------------------- numpy noise

def _hash(i, j, seed):
    return np.modf(np.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453)[0] % 1.0


def vnoise(x, y, seed=0):
    """Smooth value noise in 0..1, vectorised."""
    xi, yi = np.floor(x), np.floor(y)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b = _hash(xi, yi, seed), _hash(xi + 1, yi, seed)
    cc, d = _hash(xi, yi + 1, seed), _hash(xi + 1, yi + 1, seed)
    return a + (b - a) * u + (cc - a) * v + (a - b - cc + d) * u * v


def fbm(x, y, octaves=5, seed=0):
    total, amp, norm = 0.0, 1.0, 0.0
    for k in range(octaves):
        total = total + vnoise(x, y, seed + k * 13) * amp
        norm += amp
        x, y, amp = x * 2.03 + 5.1, y * 2.03 + 1.7, amp * 0.5
    return total / norm


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- mesh helpers

def mesh_from_arrays(name, verts, faces, mat, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts, dtype=np.float32).tolist(), [], np.asarray(faces).tolist())
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        loop_vi = np.zeros(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loop_vi)
        layer.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32)[loop_vi].ravel())
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    return c.link(bpy.data.objects.new(name, me))


def grid_terrain(name, x0, x1, y0, y1, nx, ny, height, mat, ypow=1.0):
    xs = np.linspace(x0, x1, nx)
    ys = y0 + (y1 - y0) * np.linspace(0, 1, ny) ** ypow  # finer near the camera
    X, Y = np.meshgrid(xs, ys)
    Z = height(X, Y)
    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], -1)
    idx = np.arange(nx * ny).reshape(ny, nx)
    faces = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], -1)
    return mesh_from_arrays(name, verts, faces, mat)


def instances(name, template_v, template_f, transforms, mat, smooth=True):
    """Copies a small template mesh many times. transforms: (N, 4, 4)."""
    tv = np.concatenate([template_v, np.ones((len(template_v), 1))], 1)
    verts = np.einsum("nij,vj->nvi", transforms, tv)[..., :3].reshape(-1, 3)
    offsets = (np.arange(len(transforms)) * len(template_v))[:, None]
    faces = []
    for face in template_f:
        faces.append(np.asarray(face)[None, :] + offsets)
    # mixed face sizes: keep them as python lists
    all_faces = [f for group in faces for f in group.tolist()]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.astype(np.float32).tolist(), [], all_faces)
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    return c.link(bpy.data.objects.new(name, me))


def trs(pos, scale=(1, 1, 1), rot_z=0.0, tilt=(0.0, 0.0)):
    cz, sz = math.cos(rot_z), math.sin(rot_z)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    ax, ay = tilt
    rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
    ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
    m = np.eye(4)
    m[:3, :3] = rx @ ry @ rz @ np.diag(scale)
    m[:3, 3] = pos
    return m


# ---------------------------------------------------------------- shader helpers

class Nodes:
    def __init__(self, mat):
        self.nodes, self.links = mat.node_tree.nodes, mat.node_tree.links

    def new(self, kind, **inputs):
        n = self.nodes.new(kind)
        for key, value in inputs.items():
            if isinstance(value, bpy.types.NodeSocket):
                self.links.new(value, n.inputs[key])
            else:
                n.inputs[key].default_value = value
        return n

    def link(self, a, b):
        self.links.new(a, b)

    def ramp(self, fac, stops):
        r = self.nodes.new("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
        els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
        for pos, col in stops[1:-1]:
            e = els.new(pos)
            e.color = (*col, 1)
        self.links.new(fac, r.inputs[0])
        return r.outputs[0]

    def math(self, op, a, b=0.0, clamp=False):
        n = self.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for sock, v in ((n.inputs["Factor"], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.links.new(v, sock)
            else:
                sock.default_value = (*v, 1) if len(v) == 3 else v
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.nodes.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        for sock, v in ((n.inputs["Factor"], fac), (n.inputs[2], a), (n.inputs[3], b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.links.new(v, sock)
            else:
                sock.default_value = v
        return n.outputs[0]


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, Nodes(m), m.node_tree.nodes["Principled BSDF"]


def obj_coords(n):
    return n.new("ShaderNodeTexCoord").outputs["Object"]


def black_sand(rough=0.5, metal=0.55):
    """Magnetite sand: near-black, a fine metallic grain that glints with the aurora."""
    m, n, b = new_material("black-sand")
    co = obj_coords(n)
    big = n.new("ShaderNodeTexNoise", Vector=co, Scale=0.08, Detail=4.0)
    b_col = n.mix(big.outputs["Fac"], (0.018, 0.018, 0.021), (0.045, 0.041, 0.044))
    flakes = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=90.0)
    sep = n.new("ShaderNodeSeparateColor", Color=flakes.outputs["Color"])
    glint = n.math("GREATER_THAN", sep.outputs[0], 0.9)
    n.link(b_col, b.inputs["Base Color"])
    n.link(n.mixf(glint, metal, 1.0), b.inputs["Metallic"])
    n.link(n.mixf(glint, rough, 0.12), b.inputs["Roughness"])
    # wind ripples + random flake facets
    ripples = n.new("ShaderNodeTexWave", Vector=co, Scale=4.0, Distortion=5.0, Detail=2.0)
    ripples.bands_direction = "X"
    bump1 = n.new("ShaderNodeBump", Height=ripples.outputs["Fac"], Strength=0.12, Distance=0.02)
    bump2 = n.new("ShaderNodeBump", Height=sep.outputs[1], Strength=0.5, Distance=0.004, Normal=bump1.outputs["Normal"])
    n.link(bump2.outputs["Normal"], b.inputs["Normal"])
    return m


def ferrofluid():
    """Glossy black ferrofluid: a perfect dark mirror with a violet-blue thin-film sheen."""
    m, n, b = new_material("ferrofluid")
    b.inputs["Base Color"].default_value = (0.002, 0.002, 0.003, 1)
    b.inputs["Metallic"].default_value = 0.0
    b.inputs["Roughness"].default_value = 0.025
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.0
    b.inputs["Coat Tint"].default_value = (0.75, 0.75, 1.0, 1)
    if "Thin Film Thickness" in b.inputs:
        b.inputs["Thin Film Thickness"].default_value = 380.0
        b.inputs["Thin Film IOR"].default_value = 1.45
    return m


def lodestone():
    m, n, b = new_material("lodestone")
    co = obj_coords(n)
    patches = n.new("ShaderNodeTexNoise", Vector=co, Scale=0.35, Detail=8.0, Roughness=0.65)
    rust = n.ramp(patches.outputs["Fac"], [(0.56, (0, 0, 0)), (0.68, (0.8, 0.8, 0.8))])
    rustf = n.new("ShaderNodeRGBToBW", Color=rust).outputs[0]
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=6.0, Detail=10.0)
    rust_col = n.mix(grain.outputs["Fac"], (0.16, 0.045, 0.015), (0.30, 0.10, 0.03))
    dark = n.mix(grain.outputs["Fac"], (0.020, 0.020, 0.024), (0.055, 0.052, 0.058))
    n.link(n.mix(rustf, dark, rust_col), b.inputs["Base Color"])
    n.link(n.mixf(rustf, 0.75, 0.0), b.inputs["Metallic"])
    n.link(n.mixf(rustf, 0.42, 0.9), b.inputs["Roughness"])
    crags = n.new("ShaderNodeTexNoise", Vector=co, Scale=0.9, Detail=12.0, Roughness=0.7, Distortion=0.6)
    bump = n.new("ShaderNodeBump", Height=crags.outputs["Fac"], Strength=0.8, Distance=0.6)
    bump2 = n.new("ShaderNodeBump", Height=grain.outputs["Fac"], Strength=0.4, Distance=0.05, Normal=bump.outputs["Normal"])
    n.link(bump2.outputs["Normal"], b.inputs["Normal"])
    return m


def hematite():
    """Hematite rock: layered blood red, rust and maroon, specularite sparkle."""
    m, n, b = new_material("hematite")
    co = obj_coords(n)
    sep = n.new("ShaderNodeSeparateXYZ", Vector=co)
    warp = n.new("ShaderNodeTexNoise", Vector=co, Scale=0.05, Detail=3.0)
    z = n.math("ADD", sep.outputs["Z"], n.math("MULTIPLY", warp.outputs["Fac"], 6.0))
    bands = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=6.0)
    comb = n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", z, 0.9), Y=0.0, Z=0.0)
    n.link(comb.outputs[0], bands.inputs["Vector"])
    col = n.ramp(bands.outputs["Fac"], [(0.30, (0.035, 0.008, 0.006)), (0.42, (0.13, 0.018, 0.010)),
                                        (0.52, (0.24, 0.055, 0.018)), (0.60, (0.09, 0.014, 0.010)),
                                        (0.70, (0.19, 0.030, 0.014))])
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=3.0, Detail=10.0)
    col = n.mix(n.math("MULTIPLY", grain.outputs["Fac"], 0.35), col, (0.03, 0.01, 0.01))
    n.link(col, b.inputs["Base Color"])
    spec = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=60.0)
    ss = n.new("ShaderNodeSeparateColor", Color=spec.outputs["Color"])
    glint = n.math("GREATER_THAN", ss.outputs[0], 0.9)
    n.link(n.mixf(glint, 0.1, 1.0), b.inputs["Metallic"])
    n.link(n.mixf(glint, 0.85, 0.2), b.inputs["Roughness"])
    bump = n.new("ShaderNodeBump", Height=bands.outputs["Fac"], Strength=0.5, Distance=0.4)
    bump2 = n.new("ShaderNodeBump", Height=grain.outputs["Fac"], Strength=0.5, Distance=0.06, Normal=bump.outputs["Normal"])
    n.link(bump2.outputs["Normal"], b.inputs["Normal"])
    return m


def basalt():
    m, n, b = new_material("basalt")
    co = obj_coords(n)
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=4.0, Detail=10.0)
    n.link(n.mix(grain.outputs["Fac"], (0.012, 0.012, 0.015), (0.035, 0.035, 0.040)), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Metallic"].default_value = 0.15
    bump = n.new("ShaderNodeBump", Height=grain.outputs["Fac"], Strength=0.35, Distance=0.05)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def filings_material():
    m, n, b = new_material("filings")
    b.inputs["Base Color"].default_value = (0.42, 0.42, 0.46, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.25
    return m


def aurora_material(name, strength, hue_shift=0.0):
    """Additive curtain: bright green lower edge, violet then magenta above, vertical rays."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = Nodes(m)
    nodes = m.node_tree.nodes
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    uv = n.new("ShaderNodeTexCoord").outputs["UV"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=uv)
    u, v = sep.outputs["X"], sep.outputs["Y"]
    # lower edge waves a little up and down
    edge = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=2.0)
    n.link(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 9.0), Y=3.3 + hue_shift, Z=0.0).outputs[0],
           edge.inputs["Vector"])
    v2 = n.math("SUBTRACT", n.math("ADD", v, 0.07), n.math("MULTIPLY", edge.outputs["Fac"], 0.16))
    colour = n.ramp(v2, [(0.0, AURORA_GREEN), (0.22, AURORA_GREEN), (0.42, AURORA_TEAL),
                         (0.62 - hue_shift * 0.2, AURORA_VIOLET), (1.0, AURORA_MAGENTA)])
    profile = n.ramp(v2, [(0.0, (0, 0, 0)), (0.025, (1.6, 1.6, 1.6)), (0.12, (0.6, 0.6, 0.6)),
                          (0.3, (0.38, 0.38, 0.38)), (0.6, (0.2, 0.2, 0.2)), (1.0, (0, 0, 0))])
    prof = n.new("ShaderNodeRGBToBW", Color=profile).outputs[0]
    # rays: thin vertical streaks and broad folds
    rays = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=6.0, Roughness=0.6)
    n.link(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 140.0), Y=n.math("MULTIPLY", v, 0.6),
                 Z=hue_shift * 7).outputs[0], rays.inputs["Vector"])
    rays_f = n.math("POWER", n.new("ShaderNodeMapRange", Value=rays.outputs["Fac"], **{
        "From Min": 0.3, "From Max": 0.75, "To Min": 0.02, "To Max": 1.3}).outputs[0], 2.5)
    folds = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=1.0)
    n.link(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 14.0), Y=hue_shift * 3, Z=1.0).outputs[0],
           folds.inputs["Vector"])
    folds_f = n.new("ShaderNodeMapRange", Value=folds.outputs["Fac"], **{
        "From Min": 0.38, "From Max": 0.62, "To Min": 0.0, "To Max": 1.5}).outputs[0]
    # fade at the curtain's ends
    ends = n.math("MULTIPLY", n.math("MULTIPLY", u, 8.0, clamp=True),
                  n.math("MULTIPLY", n.math("SUBTRACT", 1.0, u), 8.0, clamp=True))
    k = n.math("MULTIPLY", n.math("MULTIPLY", prof, rays_f), n.math("MULTIPLY", folds_f, ends))
    emit = n.new("ShaderNodeEmission", Color=colour, Strength=n.math("MULTIPLY", k, strength))
    clear = n.new("ShaderNodeBsdfTransparent")
    add = n.new("ShaderNodeAddShader")
    n.link(clear.outputs[0], add.inputs[0])
    n.link(emit.outputs[0], add.inputs[1])
    n.link(add.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- scene pieces

def sky(horizon=(0.006, 0.02, 0.016), zenith=(0.003, 0.001, 0.008), stars=1.0):
    w = bpy.data.worlds.new("magneta-sky")
    w.use_nodes = True
    n = Nodes(w)
    bg = w.node_tree.nodes["Background"]
    co = n.new("ShaderNodeTexCoord").outputs["Generated"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=co)
    grad = n.ramp(sep.outputs["Z"], [(0.0, (0.002, 0.002, 0.002)), (0.5, horizon), (0.62, zenith), (1.0, zenith)])
    vor = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=260.0)
    star = n.new("ShaderNodeMapRange", Value=vor.outputs["Distance"], **{
        "From Min": 0.0, "From Max": 0.06, "To Min": 1.0, "To Max": 0.0}).outputs[0]
    star = n.math("POWER", star, 6.0)
    tw = n.new("ShaderNodeTexNoise", Vector=co, Scale=60.0)
    star = n.math("MULTIPLY", star, n.math("MULTIPLY", n.math("POWER", tw.outputs["Fac"], 2.0), 25.0 * stars))
    above = n.math("GREATER_THAN", sep.outputs["Z"], 0.5)
    star = n.math("MULTIPLY", star, above)
    col = n.new("ShaderNodeMix")
    col.data_type = "RGBA"
    col.blend_type = "ADD"
    col.inputs["Factor"].default_value = 1.0
    n.link(grad, col.inputs[6])
    n.link(n.new("ShaderNodeCombineColor", Red=star, Green=star, Blue=star).outputs[0], col.inputs[7])
    n.link(col.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    bpy.context.scene.world = w


def curtain(name, points, z_bottom, height, mat, rows=2):
    """A ribbon hanging from a path in plan: UV u along it, v up it."""
    pts = np.asarray(points, dtype=np.float64)
    count = len(pts)
    verts, uvs = [], []
    for r in range(rows):
        t = r / (rows - 1)
        for i, (x, y) in enumerate(pts):
            zb = z_bottom + 6.0 * math.sin(i * 0.05 + x * 0.01)
            # the rays lean slightly, as magnetic field lines do
            verts.append((x + t * height * 0.08, y + t * height * 0.15, zb + t * height))
            uvs.append((i / (count - 1), t))
    faces = []
    for r in range(rows - 1):
        for i in range(count - 1):
            a = r * count + i
            faces.append((a, a + 1, a + 1 + count, a + count))
    obj = mesh_from_arrays(name, verts, faces, mat, smooth=False, uvs=uvs)
    obj.visible_shadow = False
    return obj


def aurora(centre_y, width, z_bottom, height, strength, seed, count=4, depth=70.0):
    rng = random.Random(seed)
    for k in range(count):
        y0 = centre_y + k * depth / max(1, count - 1) * rng.uniform(0.7, 1.2)
        phase, amp = rng.uniform(0, 6), rng.uniform(0.06, 0.12) * width
        pts = []
        for i in range(500):
            t = i / 499
            x = -width / 2 + t * width + rng.uniform(-0.2, 0.2) * 0
            y = (y0 + amp * math.sin(t * 4.0 + phase) + 0.35 * amp * math.sin(t * 11 + phase * 2)
                 + noise.noise(Vector((t * 6, k * 3.1, seed))) * amp * 0.3)
            pts.append((x, y))
        mat = aurora_material(f"aurora-{k}", strength * rng.uniform(0.6, 1.0), hue_shift=rng.uniform(0, 0.4))
        curtain(f"aurora-{k}", pts, z_bottom + rng.uniform(-10, 15), height * rng.uniform(0.8, 1.2), mat)


def aurora_fill(colour, energy, direction, angle=40, glossy=False):
    """The diffuse glow of the whole aurora on the ground (a soft coloured sun)."""
    data = bpy.data.lights.new("aurora-fill", "SUN")
    data.energy = energy
    data.color = colour
    data.angle = math.radians(angle)
    obj = c.link(bpy.data.objects.new("aurora-fill", data))
    obj.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
    obj.visible_glossy = glossy  # no wide sun disc in the mirrors
    return obj


def camera(location, target, lens=28):
    cam = bpy.data.cameras.new("camera")
    cam.lens = lens
    cam.clip_end = 3000
    obj = c.link(bpy.data.objects.new("camera", cam))
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = obj
    return obj


def hex_columns(name, centre, radius, rng, mat, col_r=0.55, h_min=1.0, h_max=8.0, falloff=1.0, seed=0, jitter=0.4, shape=2.0):
    """Basalt organs: hexagonal prisms packed in a honeycomb, heights by noise."""
    ang = [math.radians(30 + 60 * i) for i in range(6)]
    tv = [(math.cos(a), math.sin(a), 0.0) for a in ang] + [(math.cos(a), math.sin(a), 1.0) for a in ang]
    tf = [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)] + [tuple(range(11, 5, -1))]
    tv = np.asarray(tv)
    tv[:6, 2] = -2.0
    pitch = col_r * math.sqrt(3) * 1.02
    transforms = []
    n_side = int(radius / pitch) + 2
    for j in range(-n_side * 2, n_side * 2 + 1):
        for i in range(-n_side, n_side + 1):
            x = (i + 0.5 * (j % 2)) * pitch
            y = j * pitch * math.sqrt(3) / 2
            d = math.hypot(x, y) / radius
            if d > 1.0 or rng.random() < 0.05:
                continue
            nval = noise.noise(Vector((x * 0.12, y * 0.12, seed))) * 0.5 + 0.5
            h = (h_min + (h_max - h_min) * (1 - d ** shape) ** falloff * (0.55 + 0.6 * nval)) * (
                1 + rng.uniform(-jitter, jitter))
            m = trs((centre[0] + x, centre[1] + y, centre[2]), (col_r * 0.97, col_r * 0.97, max(0.3, h)), 0.0,
                    (rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02)))
            transforms.append(m)
    return instances(name, tv, tf, np.asarray(transforms), mat, smooth=False)


def spikes(name, clusters, mat, rng, pitch=0.32):
    """Rosensweig instability: sharp cones in a hexagonal array over mounds of ferrofluid."""
    seg, rings = 10, 7
    tv, tf = [], []
    for r in range(rings):
        t = r / rings
        rad = (1 - t) ** 1.7
        for s in range(seg):
            a = 2 * math.pi * s / seg
            tv.append((rad * math.cos(a), rad * math.sin(a), t))
    tv.append((0, 0, 1.0))
    tip = len(tv) - 1
    for r in range(rings - 1):
        for s in range(seg):
            a, b = r * seg + s, r * seg + (s + 1) % seg
            tf.append((a, b, b + seg, a + seg))
    for s in range(seg):
        a, b = (rings - 1) * seg + s, (rings - 1) * seg + (s + 1) % seg
        tf.append((a, b, tip))
    tv = np.asarray(tv)
    tv[:seg, 2] = -0.15  # sink the base into the mound
    transforms = []
    for (cx, cy, radius, peak) in clusters:
        rot = rng.uniform(0, math.pi / 3)
        cr, sr = math.cos(rot), math.sin(rot)
        n_side = int(radius / pitch) + 2
        for j in range(-n_side * 2, n_side * 2 + 1):
            for i in range(-n_side, n_side + 1):
                x0 = (i + 0.5 * (j % 2)) * pitch
                y0 = j * pitch * math.sqrt(3) / 2
                x, y = x0 * cr - y0 * sr, x0 * sr + y0 * cr
                d = math.hypot(x, y) / radius
                if d > 1.0:
                    continue
                env = math.exp(-d * d * 2.2)
                h = peak * env * rng.uniform(0.85, 1.1)
                if h < 0.05:
                    continue
                base = mound_height(d * radius, radius, peak)
                transforms.append(trs((cx + x, cy + y, base), (pitch * 0.5, pitch * 0.5, h), rng.uniform(0, 6)))
    return instances(name, tv, tf, np.asarray(transforms), mat)


def mound_height(r, radius, peak):
    return peak * 0.35 * math.exp(-(r / (radius * 0.8)) ** 2)


def mounds(clusters, mat):
    for k, (cx, cy, radius, peak) in enumerate(clusters):
        def h(X, Y, cx=cx, cy=cy, radius=radius, peak=peak):
            r = np.hypot(X - cx, Y - cy)
            return peak * 0.35 * np.exp(-(r / (radius * 0.8)) ** 2) - 0.01
        grid_terrain(f"mound-{k}", cx - radius * 1.8, cx + radius * 1.8, cy - radius * 1.8, cy + radius * 1.8,
                     90, 90, h, mat)


def monolith(name, base, size, mat, seed, lean=0.0):
    """A lodestone: a tall cracked slab, tapering, rough."""
    w, d, h = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=14, use_grid_fill=True)
    off = Vector((seed * 3.1, seed * 1.7, seed * 0.3))
    for v in bm.verts:
        z = v.co.z + 0.5
        taper = 1.0 - 0.35 * z
        p = Vector((v.co.x * w, v.co.y * d, z * h))
        disp = noise.fractal(p * 0.25 + off, 0.6, 2.0, 5) * 0.9 + noise.noise(p * 0.05 + off) * 1.2
        v.co.x = v.co.x * w * taper + v.co.x * disp * 0.8 + lean * z * h
        v.co.y = v.co.y * d * taper + v.co.y * disp * 0.8
        v.co.z = z * h + (disp * 0.6 if z > 0.95 else 0) - 0.6
    bmesh.ops.translate(bm, verts=bm.verts, vec=base)
    return c.mesh_object(name, bm, mat, smooth=True)


def boulder(name, loc, radius, mat, seed):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=radius)
    off = Vector((seed, seed * 2.3, seed * 0.7))
    for v in bm.verts:
        v.co *= 1 + 0.3 * noise.noise(v.co * (1.5 / radius) + off)
        v.co.z *= 0.75
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc)
    return c.mesh_object(name, bm, mat)


def pole_field(p, north, south):
    """Field of a bar magnet modelled as two poles: out of `north`, into `south`."""
    a = p - north
    b = p - south
    return (a / (np.linalg.norm(a, axis=-1, keepdims=True) ** 3 + 1e-9)
            - b / (np.linalg.norm(b, axis=-1, keepdims=True) ** 3 + 1e-9))


def field_filings(name, north, south, rng, mat, azimuths=34, polar=(0.12, 2.0, 9), step=0.09, tufts=4,
                  start_radius=3.4, ground=12000, ground_radius=(4.0, 40.0), max_radius=30.0):
    """Iron filings standing along the field lines of a lodestone: lines are
    traced from the north pole (top of the stone) until they reach the ground.
    Each filing is a thin prism along the local field."""
    north, south = np.asarray(north, float), np.asarray(south, float)
    dirs = []
    for k in range(azimuths):
        for j, alpha in enumerate(np.linspace(polar[0], polar[1], polar[2])):
            phi = 2 * math.pi * (k + 0.5 * (j % 2) + rng.uniform(-0.2, 0.2)) / azimuths
            a = alpha + rng.uniform(-0.04, 0.04)
            dirs.append((math.sin(a) * math.cos(phi), math.sin(a) * math.sin(phi), math.cos(a)))
    dirs = np.asarray(dirs)
    pos = north + dirs * start_radius
    alive = np.ones(len(pos), bool)
    centres, tangents = [], []
    nr = np.random.default_rng(rng.randint(0, 10 ** 6))
    for it in range(1400):
        B = pole_field(pos, north, south)
        t = B / (np.linalg.norm(B, axis=1, keepdims=True) + 1e-12)
        strength = np.linalg.norm(B, axis=1)
        # filings thin out where the field weakens
        keep = alive & (nr.random(len(pos)) < np.clip(strength * 260, 0.15, 1.0))
        count = int(keep.sum())
        for _ in range(tufts):
            spread = 0.03 + 0.004 * np.linalg.norm(pos - north, axis=1, keepdims=True)
            centres.append(pos[keep] + nr.normal(0, 1, (count, 3)) * spread[keep])
            tangents.append(t[keep] + nr.normal(0, 0.1, (count, 3)))
        pos = pos + t * step * (1 + 0.02 * np.linalg.norm(pos - north, axis=1, keepdims=True))
        alive &= ((pos[:, 2] > 0.05) & (np.linalg.norm(pos - north, axis=1) < 90)
                  & (np.linalg.norm(pos - south, axis=1) > start_radius))
        if not alive.any():
            break
    # filings bristling on the ground around the stone, standing along the field
    rad = np.minimum(ground_radius[0] + nr.exponential(7.0, ground), ground_radius[1])
    phi = nr.uniform(0, 2 * math.pi, ground)
    gp = np.stack([north[0] + rad * np.cos(phi), north[1] + rad * np.sin(phi), np.full(ground, 0.08)], 1)
    gB = pole_field(gp + np.array([0, 0, 0.3]), north, south)
    gB /= np.linalg.norm(gB, axis=1, keepdims=True)
    gB[:, 2] = np.abs(gB[:, 2]) + 0.35  # stand up a little, as filings do on sand
    centres.append(gp)
    tangents.append(gB)
    centres = np.concatenate(centres)
    tangents = np.concatenate(tangents)
    near = np.hypot(centres[:, 0] - north[0], centres[:, 1] - north[1]) < max_radius
    centres, tangents = centres[near], tangents[near]
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True) + 1e-9
    n = len(centres)
    up = np.where(np.abs(tangents[:, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    n1 = np.cross(tangents, up)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    n2 = np.cross(tangents, n1)
    length = np.random.default_rng(1).uniform(0.10, 0.26, n)[:, None]
    width = 0.014
    verts = []
    for end in (-0.5, 0.5):
        for a in (0.0, 2.094, 4.189):
            verts.append(centres + tangents * length * end + (n1 * math.cos(a) + n2 * math.sin(a)) * width
                         * (0.35 if end > 0 else 1.0))
    verts = np.stack(verts, 1).reshape(-1, 3)
    base = (np.arange(n) * 6)[:, None]
    tf = np.array([[0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]])
    faces = (tf[None, :, :] + base[:, :, None]).reshape(-1, 4)
    print("FILINGS", n)
    return mesh_from_arrays(name, verts, faces, mat, smooth=False)


def dunes_height(X, Y, amp=3.0, wavelength=26.0, seed=0, angle=0.36):
    warp = fbm(X / 60, Y / 60, 3, seed) * 40
    u = (X * math.sin(angle) + Y * math.cos(angle) + warp) / wavelength
    f = u - np.floor(u)
    # asymmetric dune: long windward slope, short steep lee face, sharp crest
    profile = np.where(f < 0.78, f / 0.78, (1 - f) / 0.22)
    profile = profile ** 1.6
    big = fbm(X / 120, Y / 120, 3, seed + 5)
    return amp * profile * (0.5 + big) + fbm(X / 15, Y / 15, 4, seed + 9) * 0.8


# ---------------------------------------------------------------- shots

def setup(samples=192):
    scene = c.reset()
    scene.cycles.samples = int(ARGS[ARGS.index("--samples") + 1]) if "--samples" in ARGS else samples
    scene.cycles.transparent_max_bounces = 64
    scene.cycles.max_bounces = 8
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.render.resolution_percentage = PERCENT
    try:
        scene.view_settings.look = "AgX - High Contrast"
    except TypeError:
        pass
    return scene


def shot_dunes():
    scene = setup()
    sky()
    sand = black_sand(rough=0.3, metal=0.85)
    def crest(Y, x0, amp, period, phase):
        return x0 + amp * np.sin(Y / period + phase) + 0.12 * Y

    def star_dune(X, Y, x0, amp, period, phase, H, wind, lee):
        d = X - crest(Y, x0, amp, period, phase)
        Hy = H * (0.75 + 0.5 * fbm(Y / 80, x0, 3, 4)) * smoothstep(-40, 10, Y)
        windward = Hy * np.clip(1 + d / wind, 0, 1) ** 1.3
        leeward = Hy * np.clip(1 - d / lee, 0, 1) ** 1.8
        return np.where(d < 0, windward, leeward)

    def h(X, Y):
        return dunes_height(X, Y, 7.0, 42, 1, angle=-0.6) * (1 + np.maximum(Y, 0) / 400) - 0.5
    grid_terrain("dunes", -700, 700, -40, 1400, 1500, 900, h, sand, ypow=2.4)
    cam_x = 0.0
    ys = np.linspace(-30, 0, 300)
    hs = h(np.zeros_like(ys), ys)
    cam_y = float(ys[np.argmax(hs)])
    eye = float(hs.max()) + 2.0
    # basalt organs on the horizon, faint against the aurora
    rng = random.Random(5)
    bas = basalt()
    hex_columns("organs-a", (-120, 420, 2), 26, rng, bas, col_r=1.4, h_min=6, h_max=70, seed=1, jitter=0.06, shape=4)
    hex_columns("organs-b", (160, 520, 2), 18, rng, bas, col_r=1.4, h_min=4, h_max=45, seed=2, jitter=0.06, shape=3)
    hex_columns("organs-c", (-30, 600, 2), 12, rng, bas, col_r=1.4, h_min=3, h_max=26, seed=3, jitter=0.08)
    stone = lodestone()
    # a line of lodestone menhirs leads the eye across the dunes
    for k, (x, y, hh) in enumerate(((-9, 24, 8), (-1, 46, 14), (13, 80, 11), (30, 128, 19), (62, 200, 14))):
        z = float(h(np.array([x * 1.0]), np.array([y * 1.0]))[0])
        monolith(f"menhir-{k}", (x, y, z - 0.5), (hh * 0.28, hh * 0.2, hh), stone, 10 + k, lean=0.03 * (k % 3 - 1))
    for k, (x, y, r) in enumerate(((9, 30, 1.6), (-22, 70, 3.0), (30, 120, 4.0))):
        boulder(f"stone-{k}", (x, y, float(h(np.array([x * 1.0]), np.array([y * 1.0]))[0]) + r * 0.2), r, stone, k + 3)
    aurora(centre_y=700, width=2600, z_bottom=70, height=330, strength=0.55, seed=11, count=3, depth=350)
    aurora(centre_y=300, width=900, z_bottom=150, height=200, strength=0.25, seed=12, count=1, depth=100)
    aurora_fill((0.25, 1.0, 0.5), 1.6, (0.0, -0.7, -0.3))
    aurora_fill((0.6, 0.3, 1.0), 9.0, (-1.0, 0.35, -0.14), angle=6, glossy=True)
    camera((cam_x, cam_y, eye), (10, cam_y + 200, eye + 30), lens=22)
    scene.view_settings.exposure = 0.9


def shot_lake():
    scene = setup()
    sky()
    fluid = ferrofluid()
    sand = black_sand()
    # the lake: a still mirror; the shores rise around it
    grid_terrain("lake", -300, 300, -40, 500, 4, 4, lambda X, Y: X * 0, fluid)

    def shore(X, Y):
        rn = np.hypot(X / 160, (Y - 80) / 125) + (fbm(X / 40, Y / 40, 4, 3) - 0.5) * 0.35
        rim = smoothstep(0.88, 1.15, rn)
        return rim * (1.5 + dunes_height(X, Y, 2.5, 24, 4)) - 0.4
    grid_terrain("shores", -500, 500, -60, 900, 600, 600, shore, sand, ypow=1.5)
    rng = random.Random(9)
    clusters = [(0.8, 4.5, 2.4, 1.5), (-6.5, 11.0, 2.0, 1.0), (7.5, 16.0, 3.4, 1.8), (-14.0, 26.0, 4.0, 1.5),
                (2.0, 32.0, 2.5, 1.0), (20.0, 40.0, 5.0, 2.0), (-30, 60, 6.0, 2.2)]
    mounds(clusters, fluid)
    spikes("spikes", clusters, fluid, rng, pitch=0.30)
    # a lodestone on the far shore
    monolith("lodestone", (44, 175, 3.0), (11, 8, 52), lodestone(), 2, lean=0.05)
    boulder("stone-2", (-4, 170, 4.0), 5.0, lodestone(), 5)
    boulder("stone-3", (62, 168, 3.5), 3.0, lodestone(), 6)
    aurora(centre_y=650, width=2600, z_bottom=22, height=340, strength=1.0, seed=21, count=3, depth=300)
    aurora_fill((0.25, 1.0, 0.5), 0.6, (0.0, -0.6, -0.35))
    aurora_fill((0.6, 0.3, 1.0), 6.0, (-1.0, 0.35, -0.16), angle=6, glossy=True)
    camera((-1.5, -7, 2.3), (1, 60, 6.0), lens=24)
    scene.view_settings.exposure = 0.4


def shot_monolith():
    scene = setup()
    sky()
    sand = black_sand()
    grid_terrain("ground", -220, 220, -40, 400, 440, 440, lambda X, Y: dunes_height(X, Y, 1.4, 18, 7)
                 * smoothstep(8, 30, np.hypot(X, Y - 30)) - 0.3, sand)
    stone = lodestone()
    monolith("lodestone", (0, 30, 0), (9.5, 6.5, 25), stone, 4, lean=0.04)
    rng = random.Random(3)
    for k in range(7):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(9, 20)
        boulder(f"shard-{k}", (math.cos(a) * r, 30 + math.sin(a) * r, 0.2), rng.uniform(0.4, 1.3), stone, k)
    field_filings("filings", (0.8, 30, 21.5), (0, 30, 3.0), rng, filings_material(), azimuths=36,
                  polar=(0.2, 1.9, 10), tufts=5, start_radius=4.6, ground_radius=(5.5, 26.0))
    bas = basalt()
    hex_columns("organs", (120, 330, -1), 18, rng, bas, col_r=1.6, h_min=4, h_max=36, falloff=0.6, seed=4)
    aurora(centre_y=520, width=2600, z_bottom=40, height=380, strength=1.0, seed=31, count=3, depth=300)
    aurora_fill((0.3, 1.0, 0.55), 0.6, (0.1, -0.6, -0.4))
    aurora_fill((0.65, 0.3, 1.0), 7.0, (-1.0, 0.3, -0.2), angle=6, glossy=True)
    camera((-13, -20, 1.6), (0, 30, 17.0), lens=20)
    scene.view_settings.exposure = 0.4


def shot_plateau():
    scene = setup()
    sky()
    sand = black_sand()
    rock = hematite()

    table = [(-75, 150, 55, 30), (95, 210, 65, 42), (10, 430, 110, 26), (30, 95, 11, 30), (-30, 260, 22, 36)]

    def mesas(X, Y):
        h = X * 0.0
        for k, (cx, cy, r, top) in enumerate(table):
            d = np.hypot(X - cx, Y - cy) / r + (fbm(X / 18 + k, Y / 18, 4, 20 + k) - 0.5) * 0.45
            cliff = smoothstep(1.0, 0.94, d)
            talus = smoothstep(1.35, 0.98, d) ** 1.6 * 0.28
            h = np.maximum(h, top * np.maximum(cliff, talus) * (0.92 + 0.12 * fbm(X / 30, Y / 30, 3, k)))
        layer = 3.0
        q = h / layer
        h = (np.floor(q) + smoothstep(0.62, 1.0, q - np.floor(q))) * layer
        return h + fbm(X / 2.5, Y / 2.5, 3, 8) * 0.6 * smoothstep(0.5, 3, h) - 0.6
    grid_terrain("mesas", -400, 400, 0, 700, 900, 800, mesas, rock, ypow=1.4)
    def floor(X, Y):
        dip = np.exp(-((X + 2) ** 2 / 60 + (Y - 11) ** 2 / 25))
        return dunes_height(X, Y, 0.8, 14, 2) * (1 - dip) - 0.4 - 1.4 * dip
    grid_terrain("floor", -260, 260, -30, 460, 500, 420, floor, sand, ypow=1.8)
    # a ferrofluid pool in the foreground holds the aurora
    grid_terrain("pool", -20, 16, 0, 24, 3, 3, lambda X, Y: X * 0 - 0.55, ferrofluid())
    rng = random.Random(17)
    bas = basalt()
    hex_columns("organs-1", (14, 26, -0.6), 7.0, rng, bas, col_r=0.45, h_min=0.4, h_max=15, falloff=1.0, seed=5,
                jitter=0.06, shape=5.0)
    hex_columns("organs-2", (-17, 36, -0.6), 4.0, rng, bas, col_r=0.45, h_min=0.4, h_max=6, seed=6, jitter=0.1,
                shape=3.0)
    hex_columns("organs-3", (-1, 70, -0.6), 9.0, rng, bas, col_r=0.55, h_min=1, h_max=26, falloff=1.0, seed=7,
                jitter=0.05, shape=6.0)
    aurora(centre_y=750, width=2800, z_bottom=60, height=380, strength=1.1, seed=41, count=3, depth=300)
    aurora_fill((0.3, 1.0, 0.55), 0.7, (0.1, -0.6, -0.4))
    aurora_fill((0.7, 0.3, 1.0), 4.5, (-1.0, 0.3, -0.22), angle=6, glossy=True)
    camera((-3, -7, 2.6), (4, 60, 9.0), lens=20)
    scene.view_settings.exposure = 0.4


# ================================================================ game assets
# Jobs: icons, rocks, planet. Raw renders go to tools/build/raw/ (like
# tools/render.py); tools/make_magneta_world.py crops them into graphics/.

RAW = os.path.join(HERE, "build", "raw")
PX_PER_TILE = 64


def render_to(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = samples
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def fresh():
    scene = c.reset()
    c.MATS.clear()
    c.SCALE = 1.0
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    scene.cycles.transparent_max_bounces = 32
    return scene


def studio_world(strength=1.0):
    """Icon studio: dark floor, a cool violet-grey sky, a teal band at the
    horizon, so glossy black catches aurora-coloured highlights."""
    w = bpy.data.worlds.new("studio")
    w.use_nodes = True
    n = Nodes(w)
    bg = w.node_tree.nodes["Background"]
    co = n.new("ShaderNodeTexCoord").outputs["Generated"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=co)
    grad = n.ramp(sep.outputs["Z"], [(0.0, (0.01, 0.01, 0.012)), (0.48, (0.05, 0.06, 0.07)),
                                     (0.53, (0.10, 0.45, 0.32)), (0.6, (0.25, 0.18, 0.55)),
                                     (1.0, (0.5, 0.48, 0.62))])
    n.link(grad, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w


def area(location, target, energy, colour, size=2.0):
    data = bpy.data.lights.new("area", "AREA")
    data.energy = energy
    data.color = colour
    data.size = size
    obj = c.link(bpy.data.objects.new("area", data))
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return obj


def frame_and_render(path, pixels=512, samples=128, yaw=25, pitch=35, margin=2.2):
    """Orthographic 3/4 view framing every mesh (as tools/render.py's icons)."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE")
           for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre, radius = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = radius * margin
    obj = c.link(bpy.data.objects.new("camera", cam))
    y, p = math.radians(yaw), math.radians(pitch)
    direction = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    obj.location = centre + direction * 30
    obj.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = pixels
    render_to(path, samples)


def icon_lights():
    studio_world(1.3)
    sun = bpy.data.lights.new("key", "SUN")
    sun.energy = 4.0
    sun.color = (1.0, 0.95, 0.9)
    sun.angle = math.radians(6)
    key = c.link(bpy.data.objects.new("key", sun))
    key.rotation_euler = Vector((0.6, 0.35, -0.75)).normalized().to_track_quat("-Z", "Y").to_euler()
    area((-3, 4, 3), (0, 0, 0.3), 300, (0.55, 0.3, 1.0), size=3)    # violet rim from behind
    area((4, 3, 1.5), (0, 0, 0.3), 160, (0.2, 1.0, 0.6), size=2)     # aurora-green kicker


def magnetite_mat():
    m, n, b = new_material("magnetite")
    co = obj_coords(n)
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=18.0, Detail=6.0)
    n.link(n.mix(grain.outputs["Fac"], (0.16, 0.165, 0.19), (0.26, 0.27, 0.30)), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.95
    n.link(n.mixf(grain.outputs["Fac"], 0.18, 0.32), b.inputs["Roughness"])
    # growth striations across the octahedron faces
    wave = n.new("ShaderNodeTexWave", Vector=co, Scale=14.0, Distortion=1.5, Detail=1.0)
    bump = n.new("ShaderNodeBump", Height=wave.outputs["Fac"], Strength=0.12, Distance=0.01)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def octahedron(loc, size, rot, mat, stretch=1.0):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, stretch), (0, 0, -stretch))]
    for a, b_, cc in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
        bm.faces.new((vs[a], vs[b_], vs[cc]))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.035, segments=2, affect="EDGES")
    bmesh.ops.scale(bm, verts=bm.verts, vec=(size, size, size))
    obj = c.mesh_object("octahedron", bm, mat, smooth=False)
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def lumpy(name, loc, radius, mat, seed, squash=0.7, rough=0.3, subdiv=4):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    off = Vector((seed * 1.3, seed * 2.1, seed * 0.7))
    for v in bm.verts:
        v.co *= 1 + rough * noise.noise(v.co * (1.8 / radius) + off) + 0.1 * noise.noise(v.co * (6 / radius) + off)
        v.co.z *= squash
    bmesh.ops.translate(bm, verts=bm.verts, vec=loc)
    return c.mesh_object(name, bm, mat)


def icon_magnetite():
    mat = magnetite_mat()
    lumpy("matrix", (0, 0, -0.1), 0.6, lodestone(), 3, squash=0.35)
    rng = random.Random(4)
    octahedron((0.05, 0.0, 0.45), 0.58, (0.35, 0.2, 0.7), mat)
    octahedron((-0.5, 0.25, 0.25), 0.34, (0.6, -0.3, 0.2), mat)
    octahedron((0.5, -0.3, 0.2), 0.3, (-0.4, 0.5, 1.1), mat)
    for _ in range(5):
        octahedron((rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), 0.15), rng.uniform(0.08, 0.14),
                   (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3)), mat)


def monazite_mat(dark=False):
    m, n, b = new_material("monazite-dark" if dark else "monazite")
    co = obj_coords(n)
    v = n.new("ShaderNodeTexNoise", Vector=co, Scale=9.0, Detail=4.0)
    lo, hi = ((0.14, 0.045, 0.02), (0.30, 0.10, 0.035)) if dark else ((0.36, 0.17, 0.05), (0.62, 0.36, 0.11))
    n.link(n.mix(v.outputs["Fac"], lo, hi), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.28
    b.inputs["Subsurface Weight"].default_value = 0.4
    b.inputs["Subsurface Radius"].default_value = (0.4, 0.15, 0.05)
    b.inputs["Subsurface Scale"].default_value = 0.03
    return m


def prism(loc, radius, length, rot, mat, sides=6):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=length)
    for v in bm.verts:  # wedge tip, as monazite crystals end
        if v.co.z > 0:
            v.co.x *= 0.55
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=radius * 0.08, segments=1, affect="EDGES")
    obj = c.mesh_object("prism", bm, mat, smooth=False)
    obj.location = loc
    obj.rotation_euler = rot
    return obj


def icon_monazite():
    rng = random.Random(9)
    grains = [monazite_mat(), monazite_mat(True)]
    sand = black_sand(rough=0.4, metal=0.6)
    for i in range(320):
        r = rng.uniform(0, 0.8) ** 0.8
        a = rng.uniform(0, 2 * math.pi)
        x, y = r * math.cos(a), r * math.sin(a) * 0.8
        z = 0.5 * math.exp(-(r / 0.55) ** 2) + rng.uniform(-0.02, 0.04)
        mat = sand if rng.random() < 0.18 else grains[rng.random() < 0.3]
        lumpy("grain", (x, y, z), rng.uniform(0.045, 0.085), mat, i, squash=0.8, rough=0.35, subdiv=2)
    prism((0.1, 0.05, 0.62), 0.1, 0.42, (0.5, 0.3, 0.4), grains[0])
    prism((-0.25, -0.05, 0.5), 0.07, 0.3, (-0.6, 0.4, 1.0), grains[0])


def mica_mat(rough=0.12):
    m, n, b = new_material("mica")
    co = obj_coords(n)
    v = n.new("ShaderNodeTexNoise", Vector=co, Scale=4.0, Detail=3.0)
    n.link(n.mix(v.outputs["Fac"], (0.30, 0.22, 0.12), (0.55, 0.46, 0.32)), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.6
    sparkle = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=40.0)
    bump = n.new("ShaderNodeBump", Height=sparkle.outputs["Distance"], Strength=0.15, Distance=0.01)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = 0.4
    if "Thin Film Thickness" in b.inputs:
        b.inputs["Thin Film Thickness"].default_value = 520.0
        b.inputs["Thin Film IOR"].default_value = 1.58
    return m


def sheet_outline(rng, radius):
    """A pseudo-hexagonal mica outline, chipped."""
    pts = []
    for i in range(6):
        for k in range(3):
            a = math.radians(60 * i + 20 * k)
            r = radius * (1.0 if k == 0 else 0.93) * rng.uniform(0.92, 1.04)
            pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def mica_sheet(rng, radius, thickness, mat):
    bm = bmesh.new()
    verts = [bm.verts.new((x, y, 0)) for x, y in sheet_outline(rng, radius)]
    face = bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    moved = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, 0, thickness))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return c.mesh_object("sheet", bm, mat, smooth=False)


def icon_mica():
    rng = random.Random(5)
    mat, edge = mica_mat(0.22), mica_mat(0.5)
    z = 0.0
    for i in range(14):
        th = rng.uniform(0.022, 0.035)
        obj = mica_sheet(rng, 0.85 - i * 0.012, th, mat if i % 3 else edge)
        obj.location = (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), z)
        obj.rotation_euler = (0, 0, rng.uniform(-0.12, 0.12))
        z += th
    # the top sheet peels off, catching the light
    top = mica_sheet(rng, 0.7, 0.025, mat)
    top.location = (0.25, -0.1, z + 0.15)
    top.rotation_euler = (math.radians(-18), math.radians(12), 0.4)


def spike_template(seg=12, rings=8):
    tv, tf = [], []
    for r in range(rings):
        t = r / rings
        rad = (1 - t) ** 1.6
        for s in range(seg):
            a = 2 * math.pi * s / seg
            tv.append((rad * math.cos(a), rad * math.sin(a), t))
    tv.append((0, 0, 1.0))
    tip = len(tv) - 1
    for r in range(rings - 1):
        for s in range(seg):
            a, b_ = r * seg + s, r * seg + (s + 1) % seg
            tf.append((a, b_, b_ + seg, a + seg))
    for s in range(seg):
        a, b_ = (rings - 1) * seg + s, (rings - 1) * seg + (s + 1) % seg
        tf.append((a, b_, tip))
    tv = np.asarray(tv)
    tv[:seg, 2] = -0.2
    return tv, tf


def icon_ferrofluid():
    """A drop of ferrofluid on a magnet: a black mirror bristling with spikes."""
    mat = ferrofluid()
    rng = random.Random(2)

    rr, aa = np.meshgrid(np.linspace(0, 1.0, 60), np.linspace(0, 2 * math.pi, 97)[:-1])
    zz = 0.34 * np.exp(-(rr / 0.6) ** 2) * (1 - rr ** 6) - 0.0
    verts = np.stack([rr * np.cos(aa), rr * np.sin(aa), zz], -1).reshape(-1, 3)
    na, nrad = rr.shape
    idx = np.arange(na * nrad).reshape(na, nrad)
    nxt = np.roll(idx, -1, axis=0)
    faces = np.stack([idx[:, :-1].ravel(), idx[:, 1:].ravel(), nxt[:, 1:].ravel(), nxt[:, :-1].ravel()], -1)
    mesh_from_arrays("drop", verts, faces, mat)
    tv, tf = spike_template()
    pitch = 0.3
    transforms = []
    for j in range(-6, 7):
        for i in range(-6, 7):
            x = (i + 0.5 * (j % 2)) * pitch
            y = j * pitch * math.sqrt(3) / 2
            d = math.hypot(x, y)
            if d > 0.8:
                continue
            hgt = 1.0 * math.exp(-(d / 0.55) ** 2) * rng.uniform(0.9, 1.05)
            base = 0.34 * math.exp(-(d / 0.6) ** 2) * (1 - d ** 6)
            if hgt < 0.15:
                continue
            transforms.append(trs((x, y, base), (pitch * 0.45, pitch * 0.45, hgt), rng.uniform(0, 6)))
    instances("spikes", tv, tf, np.asarray(transforms), mat)


ICONS = {
    "magneta-magnetite": icon_magnetite,
    "magneta-monazite": icon_monazite,
    "magneta-mica": icon_mica,
    "magneta-ferrofluid": icon_ferrofluid,
}


def job_icons():
    names = ARGS[ARGS.index("--names") + 1].split(",") if "--names" in ARGS else None
    for name, build in ICONS.items():
        if names and name not in names:
            continue
        fresh()
        build()
        icon_lights()
        frame_and_render(os.path.join(RAW, "icons", name + ".png"), pitch={"magneta-ferrofluid": 34, "magneta-mica": 48}.get(name, 35))


# ---------------------------------------------------------------- the lodestone rock (Factorio projection)

def projection_passes(name, build, canvas_tiles, sun_strength=3.2):
    """Color and shadow passes on a square canvas centred on the entity
    (copied from tools/render.py, without the glow pass)."""
    scene = fresh()
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(sun_strength, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    # a faint violet fill from the aurora side, so the black stone keeps its shape
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 0.6
    fill.color = (0.6, 0.45, 1.0)
    fill.use_shadow = False
    fobj = c.link(bpy.data.objects.new("sun-fill", fill))
    fobj.rotation_euler = Vector((-0.6, 0.5, -0.5)).normalized().to_track_quat("-Z", "Y").to_euler()
    c.stretch_all()
    c.factorio_camera(canvas_tiles, (canvas_tiles * PX_PER_TILE,) * 2, centre=(0, 0))
    out = os.path.join(RAW, name)
    ground.hide_render = True
    render_to(os.path.join(out, "color.png"), 128)
    ground.hide_render = False
    for obj in meshes:
        obj.visible_camera = False
    render_to(os.path.join(out, "shadow.png"), 48)


def orient(dirs):
    dirs = dirs / (np.linalg.norm(dirs, axis=1, keepdims=True) + 1e-9)
    up = np.where(np.abs(dirs[:, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    n1 = np.cross(dirs, up)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    return dirs, n1, np.cross(dirs, n1)


def filings_mesh(name, centres, tangents, lengths, mat, width=0.016):
    t, n1, n2 = orient(tangents)
    n = len(centres)
    L = lengths[:, None]
    verts = []
    for end in (-0.5, 0.5):
        for a in (0.0, 2.094, 4.189):
            verts.append(centres + t * L * end + (n1 * math.cos(a) + n2 * math.sin(a)) * width * (0.4 if end > 0 else 1.0))
    verts = np.stack(verts, 1).reshape(-1, 3)
    base = (np.arange(n) * 6)[:, None]
    tf = np.array([[0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]])
    faces = (tf[None, :, :] + base[:, :, None]).reshape(-1, 4)
    return mesh_from_arrays(name, verts, faces, mat, smooth=False)


def rock_filings(height, rng, count=1400, reach=0.55):
    """Filings bristling around the stone's top pole, along a dipole field
    (north pole just under the top, south pole under the ground)."""
    north = np.array([0.0, 0.0, height * 0.85])
    south = np.array([0.0, 0.0, -height * 1.4])
    nr = np.random.default_rng(rng.randint(0, 10 ** 6))
    phi = nr.uniform(0, 2 * math.pi, count)
    a = nr.uniform(0.0, 1.0, count) ** 1.5 * 1.3
    pos = north + np.stack([np.sin(a) * np.cos(phi), np.sin(a) * np.sin(phi), np.cos(a)], 1) * height * 0.2
    centres, tangents = [], []
    steps = nr.integers(1, 6, count)
    for k in range(6):
        B = pole_field(pos, north, south)
        tt = B / (np.linalg.norm(B, axis=1, keepdims=True) + 1e-12)
        live = steps > k
        centres.append(pos[live])
        tangents.append(tt[live] + nr.normal(0, 0.08, (int(live.sum()), 3)))
        pos = pos + tt * reach * 0.07
    centres, tangents = np.concatenate(centres), np.concatenate(tangents)
    keep = centres[:, 2] > 0.05
    centres, tangents = centres[keep], tangents[keep]
    lengths = nr.uniform(0.05, 0.11, len(centres))
    filings_mesh("filings", centres, tangents, lengths, filings_material(), width=0.012)


def rock_material():
    """The lodestone in game: iron-grey magnetite, metallic sheen, rust patches.
    Lighter than the concept stone so it reads on the black sand."""
    m, n, b = new_material("lodestone-rock")
    co = obj_coords(n)
    patches = n.new("ShaderNodeTexNoise", Vector=co, Scale=1.6, Detail=8.0, Roughness=0.65)
    rustf = n.new("ShaderNodeRGBToBW", Color=n.ramp(patches.outputs["Fac"], [(0.55, (0, 0, 0)), (0.66, (1, 1, 1))])).outputs[0]
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=14.0, Detail=10.0)
    rust_col = n.mix(grain.outputs["Fac"], (0.20, 0.06, 0.02), (0.38, 0.13, 0.04))
    dark = n.mix(grain.outputs["Fac"], (0.055, 0.056, 0.064), (0.13, 0.13, 0.145))
    n.link(n.mix(rustf, dark, rust_col), b.inputs["Base Color"])
    n.link(n.mixf(rustf, 0.7, 0.0), b.inputs["Metallic"])
    n.link(n.mixf(rustf, 0.4, 0.85), b.inputs["Roughness"])
    bump = n.new("ShaderNodeBump", Height=grain.outputs["Fac"], Strength=0.35, Distance=0.03)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def lodestone_rock(seed, size, menhir=False):
    rng = random.Random(seed)
    mat = rock_material()
    w, d, h = size
    bm = bmesh.new()
    # few facets: broken stone, not a potato
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    off = Vector((seed * 1.7, seed * 0.9, seed * 2.3))
    for v in bm.verts:
        p = v.co.copy()
        disp = noise.noise(p * 1.1 + off) * 0.25 + noise.noise(p * 2.6 + off) * 0.08
        v.co = p * (1 + disp)
        z = max(v.co.z, -0.15)
        v.co.x *= w
        v.co.y *= d
        v.co.z = (z + 0.15) / 1.15 * h
        if menhir:
            taper = 1 - 0.4 * v.co.z / h
            v.co.x *= taper
            v.co.y *= taper
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    for v in bm.verts:
        v.co += Vector((noise.noise(v.co * 5 + off), noise.noise(v.co * 5 + off + Vector((3, 0, 0))),
                        noise.noise(v.co * 5 + off + Vector((0, 7, 0))))) * 0.035
    obj = c.mesh_object("lodestone", bm, mat, smooth=False)
    obj.location = (0, 0, -0.05)
    # broken pieces at its foot
    for i in range(rng.randint(2, 4)):
        a = rng.uniform(0, 2 * math.pi)
        r = max(w, d) * rng.uniform(0.95, 1.25)
        lumpy("chip", (r * math.cos(a), r * math.sin(a) * 0.8, 0.0), rng.uniform(0.09, 0.18), mat, seed * 10 + i,
              squash=0.6, subdiv=1).data.shade_flat()
    rock_filings(h, rng, count=1300 if menhir else 1000, reach=min(h, 1.2) * 0.6)


ROCKS = [
    (11, (0.95, 0.75, 0.95), False),
    (23, (0.85, 0.85, 0.75), False),
    (37, (1.05, 0.7, 1.1), False),
    (41, (0.55, 0.45, 2.3), True),
]


def job_rocks():
    for i, (seed, size, menhir) in enumerate(ROCKS, start=1):
        projection_passes(f"magneta-lodestone-{i}", lambda s=seed, z=size, m=menhir: lodestone_rock(s, z, m),
                          8 if menhir else 4)


# ---------------------------------------------------------------- planet

def planet_surface():
    """Magneta from space: black sand, dark red hematite plateaus, glossy
    black ferrofluid seas, the faint grain of the dunes."""
    m, n, b = new_material("magneta-planet")
    co = obj_coords(n)
    land = n.new("ShaderNodeTexNoise", Vector=co, Scale=1.7, Detail=8.0, Distortion=0.35)
    seas = n.ramp(land.outputs["Fac"], [(0.40, (1, 1, 1)), (0.43, (0, 0, 0))])
    seasf = n.new("ShaderNodeRGBToBW", Color=seas).outputs[0]
    plates = n.new("ShaderNodeTexNoise", Vector=co, Scale=3.2, Detail=5.0, Distortion=1.2)
    hem = n.ramp(plates.outputs["Fac"], [(0.56, (0, 0, 0)), (0.64, (1, 1, 1))])
    hemf = n.new("ShaderNodeRGBToBW", Color=hem).outputs[0]
    dunes = n.new("ShaderNodeTexNoise", Vector=co, Scale=14.0, Detail=6.0, Distortion=2.0)
    sand = n.mix(dunes.outputs["Fac"], (0.014, 0.014, 0.017), (0.05, 0.048, 0.056))
    red = n.mix(plates.outputs["Fac"], (0.07, 0.012, 0.008), (0.16, 0.03, 0.014))
    ground = n.mix(hemf, sand, red)
    col = n.mix(seasf, ground, (0.004, 0.004, 0.008))
    n.link(col, b.inputs["Base Color"])
    n.link(n.mixf(seasf, 0.62, 0.06), b.inputs["Roughness"])
    n.link(n.mixf(seasf, 0.35, 0.0), b.inputs["Metallic"])
    bump = n.new("ShaderNodeBump", Height=plates.outputs["Fac"], Strength=0.25, Distance=0.02)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def air_material():
    m = bpy.data.materials.new("air")
    m.use_nodes = True
    n = Nodes(m)
    nodes = m.node_tree.nodes
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    weight = n.new("ShaderNodeLayerWeight", Blend=0.25)
    rim = n.new("ShaderNodeMapRange", Value=weight.outputs["Facing"], **{"From Min": 0.55, "From Max": 1.0})
    # the whole polar sky glows green under the ovals
    obj = n.new("ShaderNodeTexCoord").outputs["Object"]
    z = n.math("ABSOLUTE", n.new("ShaderNodeSeparateXYZ", Vector=obj).outputs["Z"])
    polar = n.new("ShaderNodeMapRange", Value=z, **{"From Min": 0.8, "From Max": 0.97}).outputs[0]
    colour = n.mix(polar, (0.42, 0.25, 1.0), (0.15, 1.0, 0.45))
    emit = n.new("ShaderNodeEmission", Color=colour, Strength=0.9)
    halo = n.math("MAXIMUM", rim.outputs[0], n.math("MULTIPLY", polar, 0.12))
    mix = n.new("ShaderNodeMixShader", Fac=halo)
    n.link(n.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    n.link(emit.outputs[0], mix.inputs[2])
    n.link(mix.outputs[0], out.inputs["Surface"])
    return m


def oval_material(name, strength, seed):
    """Auroral oval seen from space: a continuous glowing ribbon, green at
    its foot, violet then magenta higher up, streaked by rays."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = Nodes(m)
    nodes = m.node_tree.nodes
    nodes.remove(nodes["Principled BSDF"])
    out = nodes["Material Output"]
    uv = n.new("ShaderNodeTexCoord").outputs["UV"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=uv)
    u, v = sep.outputs["X"], sep.outputs["Y"]
    colour = n.ramp(v, [(0.0, AURORA_GREEN), (0.14, AURORA_GREEN), (0.3, AURORA_TEAL), (0.48, AURORA_VIOLET),
                        (0.85, AURORA_MAGENTA), (1.0, AURORA_MAGENTA)])
    profile = n.new("ShaderNodeRGBToBW", Color=n.ramp(v, [(0.0, (0, 0, 0)), (0.04, (1.5, 1.5, 1.5)),
                                                          (0.25, (0.8, 0.8, 0.8)), (0.7, (0.6, 0.6, 0.6)),
                                                          (1.0, (0, 0, 0))])).outputs[0]
    rays = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=4.0)
    n.link(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 260.0), Y=n.math("MULTIPLY", v, 0.8), Z=seed)
           .outputs[0], rays.inputs["Vector"])
    surge = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=1.0)
    n.link(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 12.0), Y=seed, Z=0.0).outputs[0], surge.inputs["Vector"])
    k = n.math("MULTIPLY", profile, n.math("POWER", rays.outputs["Fac"], 2.0))
    k = n.math("MULTIPLY", k, n.math("ADD", n.math("MULTIPLY", surge.outputs["Fac"], 2.0), 0.2))
    emit = n.new("ShaderNodeEmission", Color=colour, Strength=n.math("MULTIPLY", k, strength * 2.0))
    add = n.new("ShaderNodeAddShader")
    n.link(n.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    n.link(emit.outputs[0], add.inputs[1])
    n.link(add.outputs[0], out.inputs["Surface"])
    return m


def polar_curtain(name, pole, colatitude, height, strength, seed, count=360):
    """An auroral oval: a ribbon standing on the sphere around a pole."""
    rng = random.Random(seed)
    verts, uvs, faces = [], [], []
    for i in range(count + 1):
        t = i / count
        phi = 2 * math.pi * t
        th = colatitude + 0.06 * math.sin(phi * 3 + seed) + 0.03 * math.sin(phi * 7 + seed * 2)
        if pole < 0:
            th = math.pi - th
        normal = Vector((math.sin(th) * math.cos(phi), math.sin(th) * math.sin(phi), math.cos(th)))
        for r, v in ((1.0, 0.0), (1.0 + height, 1.0)):
            verts.append(tuple(normal * r))
            uvs.append((t, v))
    for i in range(count):
        a = 2 * i
        faces.append((a, a + 2, a + 3, a + 1))
    mat = oval_material(name, strength, rng.uniform(0, 10))
    obj = mesh_from_arrays(name, verts, faces, mat, smooth=True, uvs=uvs)
    obj.visible_shadow = False
    return obj


def job_planet():
    scene = fresh()
    try:
        scene.view_settings.look = "AgX - High Contrast"
    except TypeError:
        pass
    w = bpy.data.worlds.new("space")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0, 0.0, 0.0, 1)
    scene.world = w
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.0
    sun.color = (1.0, 0.94, 0.88)
    sobj = c.link(bpy.data.objects.new("sun", sun))
    sobj.rotation_euler = Vector((-0.9, 0.45, -0.25)).normalized().to_track_quat("-Z", "Y").to_euler()
    root = c.link(bpy.data.objects.new("tilt", None))
    root.rotation_euler = (math.radians(36), math.radians(-6), math.radians(10))
    for radius, mat in ((1.0, planet_surface()), (1.04, air_material())):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=192, ring_count=96)
        ball = bpy.context.object
        ball.data.shade_smooth()
        ball.data.materials.append(mat)
        ball.parent = root
        if mat.name == "air":
            ball.visible_shadow = False
    for k, (pole, colat, hgt, s) in enumerate(((1, 0.42, 0.32, 0.7), (1, 0.53, 0.22, 0.5), (1, 0.32, 0.16, 0.4),
                                               (-1, 0.42, 0.3, 0.7), (-1, 0.34, 0.2, 0.45))):
        polar_curtain(f"oval-{k}", pole, colat, hgt, s, 7 + k).parent = root
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = 2.5
    obj = c.link(bpy.data.objects.new("camera", cam))
    obj.location = (0, -10, 0)
    obj.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = obj
    scene.render.resolution_x = scene.render.resolution_y = 1024
    c.bloom()
    render_to(os.path.join(RAW, "magneta-planet.png"), 160)


# ---------------------------------------------------------------- the ground in game (ores, decoratives, tech picture)
#
# Rendered in Factorio's projection at 64 px per tile, sun from the top left,
# shadows baked in by a shadow catcher (ore sheets and decoratives are single
# pictures in Factorio). One scene per job, laid out as a grid of cells that
# tools/make_magneta_world.py cuts apart.

GROUND_RAW = os.path.join(RAW, "magneta-ground")


def ground_world(strength=0.85):
    """A cool violet-grey dome, teal at the horizon: black metal, mica and
    ferrofluid reflect the aurora's tones rather than a warm sky."""
    w = bpy.data.worlds.new("ground-sky")
    w.use_nodes = True
    n = Nodes(w)
    bg = w.node_tree.nodes["Background"]
    co = n.new("ShaderNodeTexCoord").outputs["Normal"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=co)
    grad = n.ramp(sep.outputs["Z"], [(0.0, (0.05, 0.10, 0.09)), (0.25, (0.20, 0.19, 0.30)),
                                     (1.0, (0.46, 0.44, 0.56))])
    n.link(grad, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    bpy.context.scene.world = w


def ground_lights(sun_strength=3.4):
    c.sun(sun_strength, (0.7, -0.25, -0.7), (1.0, 0.95, 0.9), softness=3)
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 0.55
    fill.color = (0.62, 0.45, 1.0)
    fill.use_shadow = False
    fobj = c.link(bpy.data.objects.new("sun-fill", fill))
    fobj.rotation_euler = Vector((-0.6, 0.5, -0.5)).normalized().to_track_quat("-Z", "Y").to_euler()


def shadow_catcher(half_w, half_h):
    me = bpy.data.meshes.new("catcher")
    me.from_pydata([(-half_w, -half_h, 0), (half_w, -half_h, 0), (half_w, half_h, 0), (-half_w, half_h, 0)], [],
                   [(0, 1, 2, 3)])
    obj = c.link(bpy.data.objects.new("catcher", me))
    obj.is_shadow_catcher = True
    return obj


def ground_render(path, tiles, samples=128):
    """Square picture `tiles` wide centred on the origin, shadows baked."""
    shadow_catcher(tiles, tiles)
    ground_world()
    ground_lights()
    c.stretch_all()
    c.factorio_camera(tiles, (tiles * PX_PER_TILE, tiles * PX_PER_TILE), centre=(0, 0))
    render_to(path, samples)


# ---------------------------------------------------------------- geometry helpers

def bm_template(bm):
    bm.verts.index_update()
    verts = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def mat4(pos, R=None, scale=(1, 1, 1)):
    m = np.eye(4)
    m[:3, :3] = (np.eye(3) if R is None else R) @ np.diag(scale)
    m[:3, 3] = pos
    return m


def rot_z(a):
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


def rot_x(a):
    return np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])


def rot_y(a):
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def random_rotation(nr):
    u1, u2, u3 = nr.random(3)
    x, y = math.sqrt(1 - u1) * math.sin(2 * math.pi * u2), math.sqrt(1 - u1) * math.cos(2 * math.pi * u2)
    z, w = math.sqrt(u1) * math.sin(2 * math.pi * u3), math.sqrt(u1) * math.cos(2 * math.pi * u3)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def tilted(nr, max_tilt):
    """A random yaw and a tilt of at most `max_tilt` radians."""
    return rot_z(nr.uniform(0, 2 * math.pi)) @ rot_x(nr.uniform(-max_tilt, max_tilt)) @ rot_y(
        nr.uniform(-max_tilt, max_tilt))


def instances_mi(name, template, transforms, mats, face_mats=None, smooth=False):
    """Copies a template (verts, faces) with one 4x4 transform per copy; one
    mesh, several materials (face_mats: material index per template face)."""
    tv, tf = template
    transforms = np.asarray(transforms)
    if len(transforms) == 0:
        return None
    tv1 = np.concatenate([tv, np.ones((len(tv), 1))], 1)
    verts = np.einsum("nij,vj->nvi", transforms, tv1)[..., :3].reshape(-1, 3)
    offsets = np.arange(len(transforms)) * len(tv)
    faces = [[i + int(o) for i in f] for o in offsets for f in tf]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.astype(np.float32).tolist(), [], faces)
    for m in mats:
        me.materials.append(m)
    if face_mats is not None:
        idx = np.tile(np.asarray(face_mats, np.int32), len(transforms))
        me.polygons.foreach_set("material_index", idx)
    if smooth:
        me.shade_smooth()
    return c.link(bpy.data.objects.new(name, me))


def octa_template(bevel=0.07):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    for a, b_, cc in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
        bm.faces.new((vs[a], vs[b_], vs[cc]))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect="EDGES")
    return bm_template(bm)


def grain_template(seed, subdiv=1, rough=0.28):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = Vector((seed * 1.9, seed * 0.7, seed * 2.9))
    for v in bm.verts:
        v.co *= 1 + rough * noise.noise(v.co * 1.4 + off)
    return bm_template(bm)


def chip_template(seed, squash=0.55):
    """An angular broken stone: few facets, flattened."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    off = Vector((seed * 2.3, seed * 1.1, seed * 0.4))
    for v in bm.verts:
        v.co *= 1 + 0.45 * noise.noise(v.co * 0.9 + off)
        v.co.z = v.co.z * squash
    return bm_template(bm)


def hex_prism_template():
    """Unit hexagonal prism, z from 0 to 1; faces: 6 sides (0), top (1), bottom (0)."""
    ang = [math.radians(30 + 60 * i) for i in range(6)]
    tv = [(math.cos(a), math.sin(a), 0.0) for a in ang] + [(math.cos(a), math.sin(a), 1.0) for a in ang]
    tf = [[i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)] + [list(range(6, 12)), list(range(5, -1, -1))]
    return (np.asarray(tv), tf), [0] * 6 + [1, 0]


def sheet_template(seed):
    """A chipped pseudo-hexagonal mica sheet, radius 1, z from 0 to 1;
    faces: top and bottom (0), edges (1)."""
    rng = random.Random(seed)
    pts = []
    for i in range(6):
        for k in range(3):
            a = math.radians(60 * i + 20 * k + rng.uniform(-4, 4))
            r = (1.0 if k == 0 else 0.93) * rng.uniform(0.86, 1.05)
            pts.append((r * math.cos(a), r * math.sin(a)))
    n = len(pts)
    tv = [(x, y, 0.0) for x, y in pts] + [(x, y, 1.0) for x, y in pts]
    tf = [list(range(n - 1, -1, -1)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i]
                                                                 for i in range(n)]
    return (np.asarray(tv), tf), [0, 0] + [1] * n


def spike_cone_template(seg=8, rings=5):
    tv, tf = spike_template(seg, rings)
    return np.asarray(tv, dtype=np.float64), [list(f) for f in tf]


def scatter(rng, count, radius, sizes, gap=1.0, squash=0.85, centre=(0.0, 0.0), tries=3000):
    """Non-overlapping discs (x, y, size) in an ellipse: the pieces of a pile."""
    pts = []
    for _ in range(tries):
        if len(pts) >= count:
            break
        r = radius * math.sqrt(rng.random())
        a = rng.uniform(0, 2 * math.pi)
        x, y = centre[0] + r * math.cos(a), centre[1] + r * math.sin(a) * squash
        s = rng.uniform(*sizes)
        if all(math.hypot(x - px, y - py) > (s + ps) * gap for px, py, ps in pts):
            pts.append((x, y, s))
    return pts


# ---------------------------------------------------------------- materials (game scale: 1 m = 1 tile)

def magnetite_game():
    m, n, b = new_material("magnetite-game")
    co = obj_coords(n)
    grain = n.new("ShaderNodeTexNoise", Vector=co, Scale=30.0, Detail=4.0)
    n.link(n.mix(grain.outputs["Fac"], (0.15, 0.155, 0.18), (0.26, 0.265, 0.30)), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.92
    n.link(n.mixf(grain.outputs["Fac"], 0.16, 0.3), b.inputs["Roughness"])
    wave = n.new("ShaderNodeTexWave", Vector=co, Scale=60.0, Distortion=2.0, Detail=1.0)
    bump = n.new("ShaderNodeBump", Height=wave.outputs["Fac"], Strength=0.1, Distance=0.002)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def magnetite_grit():
    m, n, b = new_material("magnetite-grit")
    b.inputs["Base Color"].default_value = (0.055, 0.055, 0.065, 1)
    b.inputs["Metallic"].default_value = 0.7
    b.inputs["Roughness"].default_value = 0.4
    return m


def plain_mat(name, colour, rough=0.5, metallic=0.0, coat=0.0, sss=0.0, glints=0.0):
    m, n, b = new_material(name)
    co = obj_coords(n)
    v = n.new("ShaderNodeTexNoise", Vector=co, Scale=25.0, Detail=3.0)
    dark = tuple(x * 0.75 for x in colour)
    n.link(n.mix(v.outputs["Fac"], dark, colour), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.08
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.4, 0.18, 0.06)
        b.inputs["Subsurface Scale"].default_value = 0.01
    if glints:
        spec = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=90.0)
        ss = n.new("ShaderNodeSeparateColor", Color=spec.outputs["Color"])
        g = n.math("GREATER_THAN", ss.outputs[0], 1 - glints)
        n.link(n.mixf(g, metallic, 1.0), b.inputs["Metallic"])
        n.link(n.mixf(g, rough, 0.12), b.inputs["Roughness"])
    return m


def mica_face(bronze=False):
    m, n, b = new_material("mica-face-bronze" if bronze else "mica-face")
    co = obj_coords(n)
    v = n.new("ShaderNodeTexNoise", Vector=co, Scale=12.0, Detail=3.0)
    lo, hi = ((0.50, 0.38, 0.24), (0.76, 0.62, 0.44)) if bronze else ((0.62, 0.60, 0.56), (0.86, 0.85, 0.82))
    n.link(n.mix(v.outputs["Fac"], lo, hi), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.45
    b.inputs["Roughness"].default_value = 0.22
    b.inputs["Coat Weight"].default_value = 0.7
    b.inputs["Coat Roughness"].default_value = 0.05
    sparkle = n.new("ShaderNodeTexVoronoi", Vector=co, Scale=160.0)
    bump = n.new("ShaderNodeBump", Height=sparkle.outputs["Distance"], Strength=0.12, Distance=0.001)
    n.link(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def mica_edge():
    return plain_mat("mica-edge", (0.34, 0.24, 0.13), rough=0.45, metallic=0.4)


def steel_filings(colour=(0.56, 0.56, 0.62), rough=0.3):
    m, n, b = new_material("filings-game")
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    return m


def ferrofluid_game():
    """Ferrofluid in game: a dark violet chrome mirror (a plain black
    dielectric reads as a hole from Factorio's 45 degrees)."""
    m, n, b = new_material("ferrofluid-game")
    b.inputs["Base Color"].default_value = (0.21, 0.18, 0.30, 1)
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.06
    return m


def basalt_game(top=False):
    colour = (0.13, 0.135, 0.155) if top else (0.085, 0.088, 0.10)
    return plain_mat("basalt-top" if top else "basalt-game", colour, rough=0.6 if top else 0.5, metallic=0.1,
                     glints=0.04)


def hematite_game():
    return plain_mat("hematite-game", (0.17, 0.045, 0.03), rough=0.55, metallic=0.2, glints=0.1)


# ---------------------------------------------------------------- ore piles

def pile_size(stage):
    """Richness of a stage: 1 for the richest (row 0), 0 for the poorest (row 7)."""
    return 1.0 - stage / 7.0


def magnetite_pile(cx, cy, rng, nr, s, acc):
    pieces = scatter(rng, int(round(2 + 12 * s ** 1.2)), 0.36 + 0.36 * s, (0.075 + 0.04 * s, 0.13 + 0.08 * s),
                     gap=0.85, centre=(cx - 0.06, cy + 0.04))
    for x, y, size in pieces:
        k = 1 if rng.random() < 0.55 else rng.randint(2, 3)  # single crystals and twins
        for i in range(k):
            sz = size * (1.0 if i == 0 else rng.uniform(0.5, 0.8))
            off = np.zeros(3) if i == 0 else np.append(nr.normal(0, size * 0.45, 2), 0)
            stretch = (1.0, 1.0, rng.uniform(0.85, 1.35))
            z = sz * rng.uniform(0.05, 0.4)
            acc["crystal"].append(mat4((x + off[0], y + off[1], z), random_rotation(nr), np.array(stretch) * sz))
    # black grit and tiny crystals around the pile
    for x, y, size in scatter(rng, int(30 + 110 * s), 0.5 + 0.38 * s, (0.012, 0.028), gap=0.6,
                              centre=(cx - 0.06, cy + 0.04)):
        acc["grit" if rng.random() < 0.6 else "crystal"].append(mat4((x, y, 0.0), random_rotation(nr), (size,) * 3))


def monazite_pile(cx, cy, rng, nr, s, acc):
    mounds = scatter(rng, int(round(2 + 11 * s ** 1.2)), 0.34 + 0.36 * s, (0.07 + 0.04 * s, 0.12 + 0.08 * s),
                     gap=0.5, centre=(cx - 0.06, cy + 0.04))
    shades = ["dark", "dark", "mid", "mid", "mid", "honey"]
    for x, y, r in mounds:
        peak = r * rng.uniform(0.55, 0.85)
        sx, sy = rng.uniform(0.75, 1.25), rng.uniform(0.75, 1.25)  # heaps are not round
        for _ in range(int(55 * (r / 0.12) ** 2)):
            rr = r * math.sqrt(rng.random())
            a = rng.uniform(0, 2 * math.pi)
            z = peak * (1 - (rr / r) ** 1.6) * rng.uniform(0.7, 1.0)
            rr *= 1 + 0.25 * math.sin(3 * a + r * 40)
            g = rng.uniform(0.014, 0.028)
            acc[rng.choice(shades)].append(mat4((x + rr * math.cos(a) * sx, y + rr * math.sin(a) * sy, z - g * 0.3),
                                                random_rotation(nr), (g, g, g * 0.8)))
        if rng.random() < 0.25 + 0.3 * s:  # a small honey crystal on top
            L = rng.uniform(0.05, 0.09)
            R = rot_z(rng.uniform(0, 6.3)) @ rot_x(rng.uniform(0.6, 1.3))
            acc["prism"].append(mat4((x, y, peak * 0.6), R, (0.022, 0.016, L)))
    for x, y, g in scatter(rng, int(60 + 160 * s), 0.5 + 0.38 * s, (0.011, 0.022), gap=0.5,
                           centre=(cx - 0.06, cy + 0.04)):
        acc[rng.choice(shades)].append(mat4((x, y, 0.0), random_rotation(nr), (g, g, g * 0.8)))


def mica_book(x, y, r, rng, nr, acc, standing):
    """A book of mica: thin sheets stacked along the local z, splayed a little
    like pages, tilted up out of the sand so their edges show."""
    if standing:
        tilt = rng.uniform(0.5, 1.2)
        R = rot_z(rng.uniform(0, 2 * math.pi)) @ rot_x(tilt)
        z0 = -r * math.sin(tilt) * rng.uniform(0.1, 0.35)
    else:
        R = tilted(nr, 0.3)
        z0 = 0.0
    t = 0.0
    splay = rng.uniform(0.02, 0.07)
    hinge = rng.uniform(0, 2 * math.pi)
    tone = rng.randint(0, 1)
    for k in range(rng.randint(5, 10)):
        th = rng.uniform(0.006, 0.01)
        rk = r * (1 - 0.035 * k) * rng.uniform(0.92, 1.04)
        local = mat4((0, 0, t), rot_z(hinge) @ rot_x(splay * k) @ rot_z(-hinge + rng.uniform(-0.2, 0.2)),
                     (rk, rk, th))
        acc["sheet%d" % (tone * 2 + rng.randint(0, 1))].append(mat4((x, y, z0), R) @ local)
        t += th * 1.15


def mica_pile(cx, cy, rng, nr, s, acc):
    books = scatter(rng, int(round(2 + 8 * s ** 1.2)), 0.36 + 0.34 * s, (0.09 + 0.03 * s, 0.14 + 0.08 * s),
                    gap=0.9, centre=(cx - 0.06, cy + 0.04))
    for x, y, r in books:
        mica_book(x, y, r, rng, nr, acc, rng.random() < 0.7)
    for x, y, r in scatter(rng, int(12 + 40 * s), 0.5 + 0.36 * s, (0.012, 0.028), gap=0.8,
                           centre=(cx - 0.06, cy + 0.04)):
        acc["sheet%d" % rng.randint(0, 3)].append(mat4((x, y, 0.0), tilted(nr, 0.5), (r, r, 0.006)))


def job_ores():
    """The three ore sheets: 8 variations (columns) x 8 richness stages (rows,
    richest on top), 2 x 2 tiles per cell, as Factorio's own ores."""
    for ore in ("magneta-magnetite", "magneta-monazite", "magneta-mica"):
        fresh()
        rng = random.Random({"magneta-magnetite": 11, "magneta-monazite": 22, "magneta-mica": 33}[ore])
        nr = np.random.default_rng(rng.randint(0, 10 ** 6))
        acc = {}
        if ore == "magneta-magnetite":
            acc = {"crystal": [], "grit": []}
            build = magnetite_pile
        elif ore == "magneta-monazite":
            acc = {"dark": [], "mid": [], "honey": [], "prism": []}
            build = monazite_pile
        else:
            acc = {"sheet0": [], "sheet1": [], "sheet2": [], "sheet3": []}
            build = mica_pile
        for row in range(8):
            for col in range(8):
                build(2 * col - 7, 7 - 2 * row, rng, nr, pile_size(row), acc)
        if ore == "magneta-magnetite":
            octa = octa_template()
            instances_mi("crystals", octa, acc["crystal"], [magnetite_game()])
            instances_mi("grit", grain_template(3, rough=0.35), acc["grit"], [magnetite_grit()])
        elif ore == "magneta-monazite":
            colours = {"dark": (0.17, 0.065, 0.035), "mid": (0.30, 0.13, 0.055), "honey": (0.58, 0.36, 0.12)}
            for k, (key, colour) in enumerate(colours.items()):
                mat = plain_mat("monazite-" + key, colour, rough=0.32, coat=0.5, sss=0.3)
                instances_mi("grains-" + key, grain_template(k + 5), acc[key], [mat])
            prism_t, _ = hex_prism_template()
            instances_mi("prisms", prism_t, acc["prism"],
                         [plain_mat("monazite-crystal", (0.78, 0.50, 0.16), rough=0.15, coat=0.8, sss=0.5)])
        else:
            faces, edge = [mica_face(), mica_face(True)], mica_edge()
            for k in range(4):
                tpl, fm = sheet_template(40 + k)
                instances_mi("sheets-%d" % k, tpl, acc["sheet%d" % k], [faces[k // 2], edge], fm)
        ground_render(os.path.join(GROUND_RAW, "ores", ore + ".png"), 16, samples=160)


# ---------------------------------------------------------------- decoratives

DECOR_CELL = 4      # tiles per cell
DECOR_COLS = 8      # variations per family


def poles_field(p, poles):
    """Field of magnetic charges [(position, charge)] at points p (N, 3)."""
    B = np.zeros_like(p)
    for pos, q in poles:
        d = p - np.asarray(pos)
        B += q * d / (np.linalg.norm(d, axis=1, keepdims=True) ** 3 + 1e-9)
    return B


def trace_filings(poles, nr, lines=18, polars=4, step=0.012, max_steps=90, reach=0.5, keep=0.7,
                  length=(0.03, 0.055), start=0.035):
    """Filings standing along the field lines that leave every north pole."""
    centres, tangents = [], []
    for pos, q in poles:
        if q <= 0:
            continue
        pos = np.asarray(pos, float)
        dirs = []
        for j, alpha in enumerate(np.linspace(0.15, 1.45, polars)):
            for k in range(lines):
                phi = 2 * math.pi * (k + 0.5 * (j % 2) + nr.uniform(-0.25, 0.25)) / lines
                dirs.append((math.sin(alpha) * math.cos(phi), math.sin(alpha) * math.sin(phi), math.cos(alpha)))
        p = pos + np.asarray(dirs) * start
        alive = np.ones(len(p), bool)
        for _ in range(max_steps):
            B = poles_field(p, poles)
            t = B / (np.linalg.norm(B, axis=1, keepdims=True) + 1e-12)
            pick = alive & (nr.random(len(p)) < keep)
            centres.append(p[pick] + nr.normal(0, 0.004, (int(pick.sum()), 3)))
            tangents.append(t[pick] + nr.normal(0, 0.15, (int(pick.sum()), 3)))
            p = p + t * step
            # lines start under the sand: they die only when they come back down into it
            alive &= ~((p[:, 2] < 0.004) & (t[:, 2] < 0)) & (np.linalg.norm(p - pos, axis=1) < reach)
            for other, q2 in poles:
                if q2 < 0:
                    alive &= np.linalg.norm(p - np.asarray(other), axis=1) > start
            if not alive.any():
                break
    centres, tangents = np.concatenate(centres), np.concatenate(tangents)
    return centres, tangents, nr.uniform(*length, len(centres))


def ground_filings(poles, centre, nr, count, spread):
    """Filings lying on the sand in the field-line pattern of the buried poles."""
    p = np.concatenate([np.asarray(centre)[None, :2] + nr.normal(0, spread, (count, 2)), np.full((count, 1), 0.006)], 1)
    B = poles_field(p + np.array([0, 0, 0.02]), poles)
    B[:, 2] = np.abs(B[:, 2]) * 0.25
    return p, B, nr.uniform(0.03, 0.05, count)


def deco_filings(cx, cy, rng, nr, k, mats):
    kind = ["pole", "dipole", "dipole", "chain", "pole", "dipole", "chain", "dipole"][k]
    depth = -0.05
    if kind == "pole":
        poles = [((cx, cy, depth), 1.0), ((cx, cy, -1.2), -1.0)]
        reach, spread = rng.uniform(0.16, 0.26), 0.14
    elif kind == "dipole":
        d, a = rng.uniform(0.35, 0.7), rng.uniform(0, math.pi)
        dx, dy = math.cos(a) * d / 2, math.sin(a) * d / 2 * 0.8
        poles = [((cx - dx, cy - dy, depth), 1.0), ((cx + dx, cy + dy, depth), -1.0)]
        reach, spread = d * 0.95, d * 0.45
    else:
        a = rng.uniform(0, math.pi)
        d = rng.uniform(0.3, 0.42)
        poles = [((cx + math.cos(a) * d * i, cy + math.sin(a) * d * i * 0.8, depth), (-1.0) ** i) for i in (-1, 0, 1)]
        reach, spread = d * 1.1, d * 0.75
    c1, t1, l1 = trace_filings(poles, nr, lines=14, reach=reach, keep=0.4)
    c2, t2, l2 = ground_filings(poles, (cx, cy), nr, int(300 * (spread / 0.25) ** 2), spread)
    filings_mesh("filings", np.concatenate([c1, c2]), np.concatenate([t1, t2]), np.concatenate([l1, l2]),
                 mats["filings"], width=0.0085)


def deco_pebbles(cx, cy, rng, nr, k, mats):
    radius = rng.uniform(0.12, 0.38)
    for x, y, s in scatter(rng, rng.randint(3, 10), radius, (0.04, 0.09), gap=1.05, centre=(cx, cy)):
        lumpy("pebble", (x, y, s * 0.15), s, mats["pebble"], rng.randint(0, 999), squash=rng.uniform(0.5, 0.75),
              rough=0.35, subdiv=2)


def deco_basalt_shards(cx, cy, rng, nr, k, mats, acc):
    for x, y, s in scatter(rng, rng.randint(2, 7), rng.uniform(0.2, 0.45), (0.05, 0.13), gap=1.0, centre=(cx, cy)):
        if rng.random() < 0.35:  # a broken column lying down
            L = rng.uniform(1.6, 3.0) * s
            R = rot_z(rng.uniform(0, 6.3)) @ rot_y(math.pi / 2 + rng.uniform(-0.15, 0.15))
            acc["prism"].append(mat4((x, y, s * 0.55), R @ rot_z(rng.uniform(0, 1)), (s * 0.6, s * 0.6, L)) @ mat4(
                (0, 0, -0.5)))
        else:
            acc["chip%d" % rng.randint(0, 2)].append(mat4((x, y, s * 0.1), tilted(nr, 0.3),
                                                          (s * rng.uniform(0.8, 1.3), s * rng.uniform(0.6, 1.0), s)))


def deco_basalt_columns(cx, cy, rng, nr, k, mats, acc):
    r = rng.uniform(0.09, 0.13)
    pitch = r * math.sqrt(3) * 1.04
    slots = [(0, 0)]
    for ring in range(1, 3):
        for i in range(6 * ring):
            a = math.radians(60 * (i // ring)) + math.radians(30)
            slots.append((ring * pitch * math.cos(a + 0.5 * (i % ring)), ring * pitch * math.sin(a + 0.5 * (i % ring))))
    n = [1, 2, 3, 4, 5, 6, 3, 7][k]
    hmax = rng.uniform(0.3, 0.6)
    for i, (x, y) in enumerate(slots[:n]):
        h = hmax * (1 - 0.13 * i) * rng.uniform(0.75, 1.05)
        acc["column"].append(mat4((cx + x, cy + y * 0.9, -0.05), tilted(nr, 0.05), (r * 0.98, r * 0.98, h)))
    for x, y, s in scatter(rng, rng.randint(1, 4), 0.35, (0.03, 0.06), centre=(cx + 0.05, cy - 0.12)):
        acc["chip%d" % rng.randint(0, 2)].append(mat4((x, y, 0.0), tilted(nr, 0.4), (s, s * 0.8, s * 0.7)))


def deco_mica_flakes(cx, cy, rng, nr, k, mats, acc):
    for x, y, r in scatter(rng, rng.randint(4, 12), rng.uniform(0.18, 0.4), (0.025, 0.07), gap=0.9, centre=(cx, cy)):
        acc["sheet%d" % rng.randint(0, 3)].append(mat4((x, y, 0.0), tilted(nr, 0.35), (r, r, 0.006)))
    if k % 3 == 0:
        mica_book(cx + 0.05, cy, rng.uniform(0.06, 0.09), rng, nr, acc, True)


def deco_puddle(cx, cy, rng, nr, k, mats):
    """A little pool of ferrofluid with Rosensweig spikes where the field is strongest."""
    R = rng.uniform(0.2, 0.42)
    rr, aa = np.meshgrid(np.linspace(0, 1.0, 26), np.linspace(0, 2 * math.pi, 65)[:-1])
    seed = rng.uniform(0, 100)
    edge = np.array([1 + 0.22 * noise.noise(Vector((math.cos(a) * 1.3, math.sin(a) * 1.3, seed)))
                     + 0.1 * noise.noise(Vector((math.cos(a) * 3.1, math.sin(a) * 3.1, seed + 9))) for a in aa[:, 0]])
    rad = rr * R * edge[:, None]
    zz = 0.014 * np.sqrt(np.clip(1 - rr ** 2, 0, 1)) + 0.002
    verts = np.stack([cx + rad * np.cos(aa), cy + rad * np.sin(aa) * 0.9, zz], -1).reshape(-1, 3)
    na, nrad = rr.shape
    idx = np.arange(na * nrad).reshape(na, nrad)
    nxt = np.roll(idx, -1, axis=0)
    faces = np.stack([idx[:, :-1].ravel(), idx[:, 1:].ravel(), nxt[:, 1:].ravel(), nxt[:, :-1].ravel()], -1)
    mesh_from_arrays("puddle", verts, faces, mats["ferro"])
    pitch = rng.uniform(0.05, 0.065)
    peak = rng.uniform(0.08, 0.13) * (R / 0.3)
    core = R * rng.uniform(0.45, 0.65)
    transforms = []
    for j in range(-12, 13):
        for i in range(-12, 13):
            x = (i + 0.5 * (j % 2)) * pitch
            y = j * pitch * math.sqrt(3) / 2
            d = math.hypot(x, y) / core
            if d > 1:
                continue
            h = peak * math.exp(-d * d * 2.0) * rng.uniform(0.85, 1.1)
            if h > 0.012:
                transforms.append(mat4((cx + x, cy + y * 0.9, 0.012), rot_z(rng.uniform(0, 6)),
                                       (pitch * 0.48, pitch * 0.48, h)))
    instances_mi("spikes", spike_cone_template(), transforms, [mats["ferro"]], smooth=True)


def deco_lodestone_chips(cx, cy, rng, nr, k, mats):
    for i, (x, y, s) in enumerate(scatter(rng, 1 if k < 4 else rng.randint(2, 3), 0.28, (0.13, 0.22), gap=1.2,
                                          centre=(cx, cy))):
        h = s * rng.uniform(0.9, 1.5)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        off = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
        for v in bm.verts:
            v.co *= 1 + noise.noise(v.co * 1.1 + off) * 0.28
            v.co.x *= s
            v.co.y *= s * 0.85
            v.co.z = (max(v.co.z, -0.2) + 0.2) / 1.2 * h
        obj = c.mesh_object("chip", bm, mats["lodestone"], smooth=False)
        obj.location = (x, y, -0.02)
        north = np.array([x, y, h * 0.8])
        cs, ts, ls = trace_filings([(north, 1.0), ((x, y, -h * 1.6), -1.0)], nr, lines=14, polars=3, step=0.01,
                                   reach=h * 0.7, keep=0.6, length=(0.025, 0.045), start=h * 0.22)
        filings_mesh("chip-filings", cs, ts, ls, mats["filings"], width=0.008)


def deco_hematite(cx, cy, rng, nr, k, mats, acc):
    for x, y, s in scatter(rng, rng.randint(3, 8), rng.uniform(0.2, 0.42), (0.04, 0.12), gap=1.0, centre=(cx, cy)):
        acc["hem%d" % rng.randint(0, 2)].append(mat4((x, y, 0.0), tilted(nr, 0.2),
                                                     (s * rng.uniform(0.9, 1.4), s, s * rng.uniform(0.4, 0.7))))


# family name, builder, uses the instancing accumulator
DECORATIVES = [
    ("magneta-iron-filings", deco_filings, False),
    ("magneta-magnetite-pebbles", deco_pebbles, False),
    ("magneta-basalt-shards", deco_basalt_shards, True),
    ("magneta-basalt-columns", deco_basalt_columns, True),
    ("magneta-mica-flakes", deco_mica_flakes, True),
    ("magneta-ferrofluid-puddle", deco_puddle, False),
    ("magneta-lodestone-chips", deco_lodestone_chips, False),
    ("magneta-hematite-rubble", deco_hematite, True),
]


def job_decor():
    """Every decorative in one picture: a row per family, a column per
    variation, DECOR_CELL tiles per cell."""
    fresh()
    mats = {"filings": steel_filings((0.36, 0.36, 0.41), 0.34),
            "pebble": plain_mat("pebble", (0.11, 0.11, 0.13), rough=0.16, metallic=0.8),
            "ferro": ferrofluid_game(), "lodestone": rock_material()}
    acc = {key: [] for key in ("prism", "column", "chip0", "chip1", "chip2", "sheet0", "sheet1", "sheet2", "sheet3",
                               "hem0", "hem1", "hem2")}
    acc_kind = {}
    rows = len(DECORATIVES)
    half = DECOR_COLS * DECOR_CELL / 2
    for row, (name, build, instanced) in enumerate(DECORATIVES):
        rng = random.Random(1000 + row)
        nr = np.random.default_rng(2000 + row)
        for col in range(DECOR_COLS):
            cx = -half + DECOR_CELL * (col + 0.5)
            cy = half - DECOR_CELL * (row + 0.5)
            if instanced:
                build(cx, cy, rng, nr, col, mats, acc)
            else:
                build(cx, cy, rng, nr, col, mats)
        acc_kind[name] = row
    prism_t, prism_fm = hex_prism_template()
    basalt_side, basalt_top = basalt_game(), basalt_game(True)
    instances_mi("prisms", prism_t, acc["prism"], [basalt_side, basalt_top], prism_fm)
    instances_mi("columns", prism_t, acc["column"], [basalt_side, basalt_top], prism_fm)
    for k in range(3):
        instances_mi("chips-%d" % k, chip_template(70 + k), acc["chip%d" % k], [basalt_side])
        instances_mi("hem-%d" % k, chip_template(80 + k, squash=0.5), acc["hem%d" % k], [hematite_game()])
    faces, edge = [mica_face(), mica_face(True)], mica_edge()
    for k in range(4):
        tpl, fm = sheet_template(40 + k)
        instances_mi("sheets-%d" % k, tpl, acc["sheet%d" % k], [faces[k // 2], edge], fm)
    assert rows * DECOR_CELL <= DECOR_COLS * DECOR_CELL
    ground_render(os.path.join(GROUND_RAW, "decoratives.png"), DECOR_COLS * DECOR_CELL, samples=160)


# ---------------------------------------------------------------- technology picture

def spark_curve(points, thick, mat):
    cu = bpy.data.curves.new("spark", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thick
    cu.bevel_resolution = 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
    obj = c.link(bpy.data.objects.new("spark", cu))
    obj.data.materials.append(mat)
    obj.visible_shadow = False
    return obj


def emission_mat(name, colour, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    nodes.remove(nodes["Principled BSDF"])
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*colour, 1)
    em.inputs["Strength"].default_value = strength
    m.node_tree.links.new(em.outputs[0], nodes["Material Output"].inputs["Surface"])
    return m


def job_tech():
    """magneta-first-spark: a lodestone, iron filings bristling along its
    field lines into a crown, a violet spark leaping between two tufts."""
    fresh()
    rng = random.Random(7)
    nr = np.random.default_rng(7)
    w, d, h = 0.62, 0.52, 0.95
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    off = Vector((3.1, 7.7, 1.3))
    for v in bm.verts:
        p = v.co.copy()
        v.co = p * (1 + noise.noise(p * 1.1 + off) * 0.3 + noise.noise(p * 2.7 + off) * 0.08)
        z = max(v.co.z, -0.2)
        v.co.x *= w * (1 - 0.2 * max(z, 0))
        v.co.y *= d * (1 - 0.2 * max(z, 0))
        v.co.z = (z + 0.2) / 1.2 * h
    c.mesh_object("lodestone", bm, rock_material(), smooth=False)
    filings = steel_filings()
    # a short magnet inside the stone: the lines leave its crown and arc down to the sand around its foot
    north, south = np.array([0.0, 0.0, h * 0.72]), np.array([0.0, 0.0, h * 0.05])
    cs, ts, ls = trace_filings([(north, 1.0), (south, -1.0)], nr, lines=30, polars=5, step=0.018, max_steps=200,
                               reach=1.25, keep=0.75, length=(0.05, 0.08), start=h * 0.3)
    # filings lying on the ground in a ring around the foot
    gc, gt, gl = ground_filings([(north, 1.0), (south, -1.0)], (0, 0), nr, 1400, 0.6)
    rad = np.hypot(gc[:, 0] / w, gc[:, 1] / d)
    ring = (rad > 1.05) & (np.hypot(gc[:, 0], gc[:, 1]) < 1.15)
    filings_mesh("filings", np.concatenate([cs, gc[ring]]), np.concatenate([ts, gt[ring]]),
                 np.concatenate([ls, gl[ring] * 1.6]), filings, width=0.014)
    # the first spark: between two tufts of the crown
    a, b = Vector((-0.2, -0.15, h * 1.25)), Vector((0.22, -0.1, h * 1.22))
    pts = []
    for i in range(13):
        t = i / 12
        s = math.sin(math.pi * t)
        p = a + (b - a) * t + Vector((0, 0, 0.12 * s))
        p += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.035 * s
        pts.append(tuple(p))
    spark_curve(pts, 0.012, emission_mat("spark", (0.62, 0.3, 1.0), 6))
    spark_curve(pts, 0.004, emission_mat("spark-core", (0.95, 0.85, 1.0), 14))
    c.point(tuple((a + b) / 2 + Vector((0, 0, 0.1))), 12, colour=(0.62, 0.3, 1.0), radius=0.1)
    c.world(False)
    c.sun(3.5, (0.6, 0.35, -0.75), (1.0, 0.92, 0.82))
    frame_and_render(os.path.join(GROUND_RAW, "tech", "magneta-first-spark.png"), pixels=512, samples=128)


GAME_JOBS = {"icons": job_icons, "rocks": job_rocks, "planet": job_planet,
             "ores": job_ores, "decor": job_decor, "tech": job_tech}


def main():
    if SHOT in GAME_JOBS:
        GAME_JOBS[SHOT]()
        print("RENDERED", SHOT)
        return
    {"dunes": shot_dunes, "lake": shot_lake, "monolith": shot_monolith, "plateau": shot_plateau}[SHOT]()
    c.bloom()
    os.makedirs(BUILD, exist_ok=True)
    path = os.path.join(BUILD, SHOT + ".png")
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("WROTE", path)


main()
