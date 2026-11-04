"""Renders Magneta's enemies with Blender 5.2 (through tools/make_magneta_enemies.py).

Usage:
  blender --background --factory-startup --python tools/render_magneta_enemies.py -- [job ...] [--quick] [--test]

Jobs: crawler, colossus (animations of the filing crawlers), statics (the
filing nest and its remains), icons. Default: all. --quick renders fewer
samples; --test renders one frame per animation and direction 0 only.

The filing crawlers are swarms of living iron filings. Each animation frame
is generated from scratch: thousands of thin prisms laid along the field
lines of a magnet whose poles are the creature's head and tail, so the swarm
reshapes as it moves (the field lines drift around the body), with legs,
mandibles and a crest of Rosensweig spikes made of filings too, around a
small lodestone shard. Units are tiles; the creature faces +Y (north).

Frames are rendered for every direction (0 = north, clockwise) in color and
shadow passes: tools/build/raw/<creature>/<animation>/<pass>/d<dir>_f<frame>.png.
Statics use Factorio's projection (color, shadow and glow passes on a square
canvas centred on the entity): tools/build/raw/<name>/<pass>.png.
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
import concept as c  # noqa: E402

RAW = os.path.join(HERE, "build", "raw")
PX_PER_TILE = 64
GLOW_MATERIALS = ("glint",)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGS
TEST = "--test" in ARGS
JOBS = [a for a in ARGS if not a.startswith("--")] or ["crawler", "colossus", "statics", "icons"]

DIRECTIONS = {"run": 16, "attack": 16, "die": 8}
FRAMES = {"run": 12, "attack": 10, "die": 12}

# Shapes of the two creatures (tiles). The colossus is the crawler grown
# large: more field lines, more legs, a lodestone shard riding on its back.
CREATURES = {
    "magneta-filing-crawler": dict(
        S=1.0, length=0.95, radius=0.21, height=0.22, lines=34, shells=(0.38, 0.62, 0.84, 1.0), per_line=15,
        legs=3, reach=0.42, stride=0.13, lift=0.08, crest=6, crest_h=0.12, head_tuft=70, flen=(0.05, 0.10),
        width=0.018, core=0.085, core_up=0.02, canvas=3, centre=0.2, seed=3),
    "magneta-filing-colossus": dict(
        S=2.3, length=0.95, radius=0.22, height=0.21, lines=46, shells=(0.3, 0.5, 0.68, 0.85, 1.0), per_line=24,
        legs=4, reach=0.40, stride=0.10, lift=0.06, crest=9, crest_h=0.13, head_tuft=180, flen=(0.07, 0.15),
        width=0.024, core=0.13, core_up=0.16, canvas=6, centre=0.45, seed=7),
}


# ---------------------------------------------------------------- scene helpers

def render(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = max(8, samples // 4) if QUICK else samples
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
    scene.cycles.max_bounces = 8
    return scene


def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    c.link(obj)
    obj.location = location
    if parent:
        obj.parent = parent
    return obj


def magneta_world(strength=0.9):
    """A dim violet-grey sky with a green band low down: steel picks up the
    aurora's colours, as on the planet."""
    w = bpy.data.worlds.new("magneta-sky")
    w.use_nodes = True
    nodes, links = w.node_tree.nodes, w.node_tree.links
    bg = nodes["Background"]
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.03, 0.03, 0.035, 1)
    els[1].position, els[1].color = 1.0, (0.62, 0.60, 0.72, 1)
    for pos, col in ((0.50, (0.10, 0.11, 0.12)), (0.54, (0.18, 0.55, 0.40)), (0.62, (0.38, 0.30, 0.66))):
        e = els.new(pos)
        e.color = (*col, 1)
    links.new(coords.outputs["Generated"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs[0])
    links.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    bpy.context.scene.world = w


def lights(sun_strength=4.2):
    """Factorio's sun from the top left, and a violet aurora fill without shadow."""
    c.sun(sun_strength, (0.7, -0.25, -0.7), (1.0, 0.95, 0.9))
    fill = bpy.data.lights.new("fill", "SUN")
    fill.energy = 0.9
    fill.color = (0.62, 0.45, 1.0)
    fill.use_shadow = False
    obj = c.link(bpy.data.objects.new("sun-fill", fill))
    obj.rotation_euler = Vector((-0.6, 0.5, -0.5)).normalized().to_track_quat("-Z", "Y").to_euler()


def shadow_ground():
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    return ground


# ---------------------------------------------------------------- materials

def filings_material():
    """Iron filings: metallic, each filing tinted by its own `tint` attribute
    (steel greys, a few violet glints)."""
    if "filings" in c.MATS:
        return c.MATS["filings"]
    m = bpy.data.materials.new("filings")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "tint"
    links.new(attr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.32
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.1
    c.MATS["filings"] = m
    return m


def rock_material():
    """The lodestone: iron-grey magnetite, metallic sheen, rust patches
    (as the lodestone rocks of tools/render_magneta_world.py)."""
    if "lodestone" in c.MATS:
        return c.MATS["lodestone"]
    m = bpy.data.materials.new("lodestone")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    co = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = 3.0
    patches.inputs["Detail"].default_value = 8.0
    links.new(co, patches.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.52, (0.06, 0.06, 0.07, 1)
    els[1].position, els[1].color = 0.66, (0.30, 0.10, 0.04, 1)
    links.new(patches.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.5
    b.inputs["Roughness"].default_value = 0.6
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 24.0
    grain.inputs["Detail"].default_value = 10.0
    links.new(co, grain.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.03
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    c.MATS["lodestone"] = m
    return m


def sand_material():
    """Black magnetite sand heaped by the swarm: near-black, a fine metallic grain."""
    if "nest-sand" in c.MATS:
        return c.MATS["nest-sand"]
    m = bpy.data.materials.new("nest-sand")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    co = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    big = nodes.new("ShaderNodeTexNoise")
    big.inputs["Scale"].default_value = 2.0
    links.new(co, big.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.3, (0.030, 0.030, 0.034, 1)
    els[1].position, els[1].color = 0.7, (0.075, 0.070, 0.080, 1)
    links.new(big.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    flakes = nodes.new("ShaderNodeTexVoronoi")
    flakes.inputs["Scale"].default_value = 160.0
    links.new(co, flakes.inputs["Vector"])
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(flakes.outputs["Color"], sep.inputs[0])
    glint = nodes.new("ShaderNodeMath")
    glint.operation = "GREATER_THAN"
    glint.inputs[1].default_value = 0.85
    links.new(sep.outputs[0], glint.inputs[0])
    links.new(glint.outputs[0], b.inputs["Metallic"])
    b.inputs["Roughness"].default_value = 0.45
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.01
    links.new(sep.outputs[1], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    c.MATS["nest-sand"] = m
    return m


def glint_material():
    """Violet sparks at the lodestone's pole: rendered in the glow pass."""
    if "glint" in c.MATS:
        return c.MATS["glint"]
    m = bpy.data.materials.new("glint")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.2, 0.1, 0.4, 1)
    b.inputs["Emission Color"].default_value = (0.62, 0.32, 1.0, 1)
    b.inputs["Emission Strength"].default_value = 9.0
    c.MATS["glint"] = m
    return m


def plain(colour, rough, name):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    c.MATS[name] = m
    return m


# ---------------------------------------------------------------- geometry

def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def tints(nr, n, violet=0.07, bright=0.04):
    """Per-filing colours: steel greys, a few violet glints, a few bright edges."""
    grey = nr.uniform(0.30, 0.62, n)
    col = np.stack([grey * 0.96, grey * 0.97, grey * 1.04], 1)
    roll = nr.random(n)
    vio = roll < violet
    col[vio] = np.stack([nr.uniform(0.35, 0.5, vio.sum()), nr.uniform(0.18, 0.28, vio.sum()),
                         nr.uniform(0.7, 0.95, vio.sum())], 1)
    hi = (roll >= violet) & (roll < violet + bright)
    col[hi] = nr.uniform(0.75, 0.9, (hi.sum(), 1)) * np.array([[1.0, 1.0, 1.05]])
    return col


def filings_mesh(name, centres, tangents, lengths, colours, width, parent=None):
    """One mesh of thin triangular prisms, each along its tangent, tapered to a point."""
    t = unit(tangents)
    up = np.where(np.abs(t[:, 2:3]) > 0.9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    n1 = unit(np.cross(t, up))
    n2 = np.cross(t, n1)
    n = len(centres)
    L = lengths[:, None]
    verts = []
    for end in (-0.5, 0.5):
        for a in (0.0, 2.094, 4.189):
            verts.append(centres + t * L * end + (n1 * math.cos(a) + n2 * math.sin(a)) * width
                         * (0.3 if end > 0 else 1.0))
    verts = np.stack(verts, 1).reshape(-1, 3)
    base = (np.arange(n) * 6)[:, None]
    tf = np.array([[0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5], [0, 2, 1, 0], [3, 4, 5, 3]])
    quads = (tf[None, :3, :] + base[:, :, None]).reshape(-1, 4)
    tris = (tf[None, 3:, :3] + base[:, :, None]).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.astype(np.float32).tolist(), [], quads.tolist() + tris.tolist())
    attr = me.attributes.new("tint", "FLOAT_COLOR", "POINT")
    rgba = np.concatenate([np.repeat(colours, 6, axis=0), np.ones((n * 6, 1))], 1)
    attr.data.foreach_set("color", rgba.astype(np.float32).ravel())
    me.materials.append(filings_material())
    obj = c.link(bpy.data.objects.new(name, me))
    if parent:
        obj.parent = parent
    return obj


def shard(seed, size, mat):
    """A broken lodestone shard: few facets, slightly lumpy."""
    w, d, h = size
    off = Vector((seed * 1.7, seed * 0.9, seed * 2.3))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        disp = noise.noise(p * 1.1 + off) * 0.28 + noise.noise(p * 2.6 + off) * 0.08
        v.co = p * (1 + disp)
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h
    obj = c.mesh_object("shard", bm, mat, smooth=False)
    return obj


# ---------------------------------------------------------------- the swarm

def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Swarm:
    """Fixed random parameters of every filing; pose(animation, t) places them."""

    def __init__(self, p):
        self.p = p
        S = p["S"]
        nr = np.random.default_rng(p["seed"])
        self.nr = nr
        L, shells, K = p["lines"], p["shells"], p["per_line"]
        ii, ss, kk = np.meshgrid(np.arange(L), np.arange(len(shells)), np.arange(K), indexing="ij")
        ii, ss, kk = ii.ravel(), ss.ravel(), kk.ravel()
        n = ii.size
        self.b_phi = 2 * math.pi * (ii + 0.5 * (ss % 2)) / L + nr.normal(0, 0.04, n)
        self.b_shell = np.asarray(shells)[ss] * nr.uniform(0.9, 1.08, n)
        self.b_u = np.clip((kk + 0.5 + nr.uniform(-0.45, 0.45, n)) / K, 0.015, 0.985)
        self.b_jit = nr.normal(0, 1, (n, 3)) * 0.012 * S
        self.b_wob = nr.uniform(0, 2 * math.pi, n)
        # head tuft: filings radiating forward from the head pole
        nh = p["head_tuft"]
        self.h_dir = unit(np.array([[0, 1.3, 0.1]]) + nr.normal(0, 0.55, (nh, 3)))
        self.h_dist = (0.02 + 0.09 * nr.random(nh) ** 0.7) * S
        # mandibles: two chains of 14 points, 3 filings each
        self.m_v = np.repeat(np.linspace(0, 1, 14), 3)
        self.m_jit = nr.normal(0, 1, (len(self.m_v) * 2, 3)) * 0.01 * S
        # crest spikes along the back
        self.c_u = np.linspace(0.22, 0.82, p["crest"])
        m = 14
        self.c_v = np.tile(np.linspace(0.0, 1.0, m), p["crest"])
        self.c_k = np.repeat(np.arange(p["crest"]), m)
        self.c_a = nr.uniform(0, 2 * math.pi, len(self.c_v))
        self.c_r = nr.uniform(0.3, 1.0, len(self.c_v))
        # legs
        self.l_v = np.repeat(np.linspace(0, 1, 16), 3)
        self.l_jit = nr.normal(0, 1, (2 * p["legs"] * len(self.l_v), 3)) * 0.013 * S
        total = n + nh + len(self.m_v) * 2 + len(self.c_v) + 2 * p["legs"] * len(self.l_v)
        self.lengths = nr.uniform(*p["flen"], total)
        self.colours = tints(nr, total)
        # the dead pile: where each filing ends up, and when it falls
        self.d_delay = nr.uniform(0, 0.4, total)
        self.d_spread = nr.uniform(1.05, 1.6, total)
        self.d_heap = nr.random(total)
        self.d_jit = nr.normal(0, 1, (total, 3))
        self.d_tan = np.concatenate([nr.normal(0, 1, (total, 2)), nr.normal(0, 0.15, (total, 1))], 1)

    # spine: u = 0 at the tail, 1 at the head
    def spine(self, u, st):
        p, S = self.p, self.p["S"]
        x = st["wave"] * np.sin(2 * math.pi * (u * 1.1 - st["t"])) * np.sqrt(np.sin(math.pi * u) + 1e-6)
        y = (u - 0.5) * p["length"] * S + st["lunge"]
        z = p["height"] * S + st["bob"] + st["rear"] * u ** 2
        return np.stack([x, y, z], -1)

    def radius(self, u, phi, st):
        p, S = self.p, self.p["S"]
        breath = 1 + 0.10 * np.sin(3 * phi + 2 * math.pi * st["t"]) + st["swell"]
        return p["radius"] * S * np.sin(math.pi * u) ** 0.7 * breath

    def body_points(self, u, phi, shell, st):
        r = self.radius(u, phi, st) * shell
        return self.spine(u, st) + np.stack([r * np.cos(phi), np.zeros_like(r), 0.8 * r * np.sin(phi)], -1)

    def state(self, animation, t):
        S = self.p["S"]
        st = dict(t=t, wave=0.035 * S, bob=0.0, rear=0.0, lunge=0.0, swell=0.0, phase=0.0, head=1.0, open=0.3,
                  crest=1.0, gait=True, claw=0.0, strike=0.0)
        if animation == "run":
            st["bob"] = 0.012 * S * math.sin(4 * math.pi * t)
            st["phase"] = 2 * math.pi * t / self.p["lines"]  # the field lines drift round the body
            st["crest"] = 1 + 0.2 * math.sin(2 * math.pi * t)
        elif animation == "attack":
            strike = math.sin(math.pi * t) ** 2
            st.update(strike=strike, lunge=0.16 * S * strike, rear=0.13 * S * strike, swell=0.12 * strike,
                      head=1 + 1.1 * strike, open=0.3 + 0.9 * max(0.0, math.sin(2 * math.pi * t)),
                      crest=1 + 0.7 * strike, gait=False, claw=strike, wave=0.02 * S,
                      phase=0.5 * math.sin(2 * math.pi * t) / self.p["lines"])
        return st

    def alive(self, animation, t):
        """Filing centres and tangents of a living pose."""
        p, S = self.p, self.p["S"]
        st = self.state(animation, t)
        cs, ts = [], []
        # body: field lines from the head pole to the tail pole
        phi = self.b_phi + st["phase"]
        u = self.b_u
        wob = 0.4 * np.sin(self.b_wob + 2 * math.pi * t)[:, None]
        pts = self.body_points(u, phi, self.b_shell, st) + self.b_jit * (1 + wob)
        tan = self.body_points(np.minimum(u + 0.01, 1), phi, self.b_shell, st) - \
            self.body_points(np.maximum(u - 0.01, 0), phi, self.b_shell, st)
        cs.append(pts)
        ts.append(tan + np.random.default_rng(1).normal(0, 0.004, tan.shape))
        # head tuft, longer when it strikes
        head = self.spine(np.array([1.0]), st)[0]
        reach = self.h_dist * st["head"]
        cs.append(head + self.h_dir * reach[:, None])
        ts.append(self.h_dir)
        # mandibles: open, then snap shut
        v = self.m_v
        for k, side in enumerate((-1, 1)):
            spread = (0.05 + 0.10 * st["open"] * np.sin(math.pi * v ** 0.8)) * S
            fwd = (0.03 + 0.20 * v * (0.8 + 0.4 * st["strike"])) * S
            pts = np.stack([side * spread, fwd, -0.06 * S * v], -1) + head
            d = np.stack([side * 0.10 * st["open"] * np.cos(math.pi * v) * math.pi, 0.20 * np.ones_like(v),
                          -0.06 * np.ones_like(v)], -1)
            cs.append(pts + self.m_jit[k * len(v):(k + 1) * len(v)])
            ts.append(d)
        # crest of spikes along the back, swept back a little
        uc = self.c_u[self.c_k]
        base = self.spine(uc, st) + np.stack([np.zeros_like(uc), np.zeros_like(uc),
                                              0.8 * self.radius(uc, np.full_like(uc, math.pi / 2), st)], -1)
        pulse = st["crest"] * (1 + 0.25 * np.sin(2 * math.pi * (2 * t + uc)))
        h = p["crest_h"] * S * (0.6 + 0.6 * np.sin(math.pi * uc)) * pulse
        vv = self.c_v
        ring = (1 - vv) * 0.04 * S * self.c_r
        pts = base + np.stack([ring * np.cos(self.c_a), ring * np.sin(self.c_a) - 0.3 * vv * h, vv * h], -1)
        tan = np.stack([np.cos(self.c_a) * (1 - vv) * 0.5, np.sin(self.c_a) * (1 - vv) * 0.5 - 0.3,
                        np.ones_like(vv)], -1)
        cs.append(pts)
        ts.append(tan)
        # legs: a tripod gait when running, planted wide (front pair raised) when striking
        n_legs = p["legs"]
        v = self.l_v
        j = 0
        for side in (-1, 1):
            for i in range(n_legs):
                ui = 0.25 + 0.5 * i / (n_legs - 1)
                anchor = self.spine(np.array([ui]), st)[0] + np.array([side * 0.7 * p["radius"] * S, 0, -0.03 * S])
                if st["gait"]:
                    phase = 2 * math.pi * t * (1 if animation == "run" else 0) + math.pi * ((i + (side > 0)) % 2)
                    fy = anchor[1] + p["stride"] * S * math.cos(phase)
                    fz = p["lift"] * S * max(0.0, math.sin(phase))
                else:
                    front = i == n_legs - 1
                    fy = anchor[1] + (0.12 * S * st["claw"] if front else -0.03 * S)
                    fz = 0.16 * S * st["claw"] if front else 0.0
                foot = np.array([side * p["reach"] * S, fy, fz + 0.01])
                knee = (anchor + foot) / 2 + np.array([side * 0.05 * S, 0, 0.11 * S])
                vv = v[:, None]
                pts = (1 - vv) ** 2 * anchor + 2 * (1 - vv) * vv * knee + vv ** 2 * foot
                tan = 2 * (1 - vv) * (knee - anchor) + 2 * vv * (foot - knee)
                cs.append(pts + self.l_jit[j:j + len(v)])
                ts.append(tan)
                j += len(v)
        centres, tangents = np.concatenate(cs), np.concatenate(ts)
        low = centres[:, 2] < 0.012
        centres[low, 2] = 0.012
        tangents[low, 2] *= 0.2
        return centres, tangents, st

    def core_pose(self, st):
        p, S = self.p, self.p["S"]
        at = self.spine(np.array([0.55]), st)[0] + np.array([0, 0, p["core_up"] * S])
        return Vector(at), (0.15 * st["rear"] / S, 0.0, 0.0)

    def pose(self, animation, frame):
        """(centres, tangents, core location, core rotation) of one frame."""
        if animation != "die":
            t = frame / FRAMES[animation]
            centres, tangents, st = self.alive(animation, t)
            loc, rot = self.core_pose(st)
            return centres, tangents, loc, rot
        # die: the field lets go; filings slump and spread into a flat pile
        S = self.p["S"]
        k = frame / (FRAMES["die"] - 1)
        centres, tangents, st = self.alive("run", 0.0)
        r = np.hypot(centres[:, 0], centres[:, 1])
        pile = np.stack([centres[:, 0] * self.d_spread, centres[:, 1] * (0.8 + 0.4 * (self.d_spread - 1)),
                         np.zeros(len(r))], 1)
        pile[:, :2] += self.d_jit[:, :2] * 0.05 * S
        pile[:, 2] = 0.012 + 0.10 * S * np.exp(-(r / (0.4 * S)) ** 2) * self.d_heap
        ki = smoothstep((k - self.d_delay) / 0.6)[:, None]
        burst = (np.sin(math.pi * ki) * 0.05 * S) * unit(centres - np.array([0, 0, 0.1 * S]))
        out = centres * (1 - ki) + pile * ki + burst
        out[:, 2] = centres[:, 2] * (1 - ki[:, 0] ** 2) + pile[:, 2] * ki[:, 0] ** 2
        out[:, 2] = np.maximum(out[:, 2], 0.012)
        tan = unit(tangents) * (1 - ki) + unit(self.d_tan) * ki
        loc, _ = self.core_pose(st)
        fall = min(1.0, (k / 0.7) ** 2)
        loc = Vector((loc.x, loc.y, loc.z * (1 - fall) + self.p["core"] * S * 0.45 * fall))
        return out, tan, loc, (0.9 * fall, 0.5 * fall, 0.0)


def creature_scene(name):
    p = CREATURES[name]
    scene = fresh()
    root = empty("creature")
    core = shard(p["seed"], (p["core"] * p["S"], p["core"] * p["S"] * 1.2, p["core"] * p["S"] * 1.6), rock_material())
    core.parent = root
    ground = shadow_ground()
    magneta_world()
    lights()
    c.stretch_all()
    c.factorio_camera(p["canvas"], (p["canvas"] * PX_PER_TILE,) * 2, centre=(0, p["centre"]))
    return scene, root, core, ground


def place(swarm, root, core, animation, frame, old=None):
    if old is not None:
        mesh = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(mesh)
    centres, tangents, loc, rot = swarm.pose(animation, frame)
    # fallen filings lie flat and catch the sky: dim them as they settle
    dim = 1 - 0.35 * frame / (FRAMES["die"] - 1) if animation == "die" else 1.0
    obj = filings_mesh("filings", centres, tangents, swarm.lengths, swarm.colours * dim,
                       swarm.p["width"] * (1 + 0.3 * (swarm.p["S"] - 1) / 1.3), parent=root)
    core.location = loc
    core.rotation_euler = rot
    return obj


def job_creature(name):
    swarm = Swarm(CREATURES[name])
    scene, root, core, ground = creature_scene(name)
    filings = None
    for animation, frames in FRAMES.items():
        dirs = DIRECTIONS[animation]
        for frame in (sorted({0, frames // 2, frames - 1}) if TEST else range(frames)):
            filings = place(swarm, root, core, animation, frame, filings)
            for direction in range(1 if TEST else dirs):
                root.rotation_euler = (0, 0, -direction * 2 * math.pi / dirs)
                bpy.context.view_layer.update()
                base = os.path.join(RAW, name, animation)
                ground.hide_render = True
                for obj in (filings, core):
                    obj.visible_camera = True
                render(os.path.join(base, "color", f"d{direction}_f{frame}.png"), 48)
                ground.hide_render = False
                for obj in (filings, core):
                    obj.visible_camera = False
                render(os.path.join(base, "shadow", f"d{direction}_f{frame}.png"), 12)


# ---------------------------------------------------------------- the nest

def pole_field(p, north, south):
    a = p - north
    b = p - south
    return (a / (np.linalg.norm(a, axis=-1, keepdims=True) ** 3 + 1e-9)
            - b / (np.linalg.norm(b, axis=-1, keepdims=True) ** 3 + 1e-9))


def mound(radius, peak, rng, flat=False):
    """A low heap of black sand: the swarm's dune."""
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=radius)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    off = Vector((rng.uniform(0, 50), rng.uniform(0, 50), 0))
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y) / radius
        h = peak * max(0.0, 1 - r * r) ** 1.4
        h += 0.06 * noise.noise(v.co * 2.2 + off) * (1 - r)
        v.co.z = max(0.0, h * (0.45 if flat else 1.0))
    return c.mesh_object("mound", bm, sand_material())


def nest_filings(rng, north, south, extent):
    """Filings along the shard's field lines, down to the mound; bristles on
    the mound standing along the field; Rosensweig spikes in a ring."""
    nr = np.random.default_rng(rng.randint(0, 10 ** 6))
    north, south = np.asarray(north, float), np.asarray(south, float)
    dirs = []
    for k in range(40):
        for j, alpha in enumerate(np.linspace(0.75, 2.0, 7)):
            phi = 2 * math.pi * (k + 0.5 * (j % 2) + rng.uniform(-0.25, 0.25)) / 40
            a = alpha + rng.uniform(-0.05, 0.05)
            dirs.append((math.sin(a) * math.cos(phi), math.sin(a) * math.sin(phi), math.cos(a)))
    pos = north + np.asarray(dirs) * 0.42  # from the shard's skin outward
    alive = np.ones(len(pos), bool)
    cs, ts = [], []
    for _ in range(260):
        B = pole_field(pos, north, south)
        t = unit(B)
        d = np.linalg.norm(pos - north, axis=1, keepdims=True)
        keep = alive & (nr.random(len(pos)) < np.clip(1.4 - d[:, 0] / extent, 0.25, 1.0))
        count = int(keep.sum())
        for _ in range(2):
            cs.append(pos[keep] + nr.normal(0, 1, (count, 3)) * (0.012 + 0.02 * d[keep]))
            ts.append(t[keep] + nr.normal(0, 0.08, (count, 3)))
        pos = pos + t * 0.045
        alive &= (pos[:, 2] > 0.06) & (pos[:, 2] < 1.1) & (np.hypot(pos[:, 0], pos[:, 1]) < extent)
        if not alive.any():
            break
    # bristles on the mound
    nb = 5000
    rad = extent * np.sqrt(nr.uniform(0.04, 1.0, nb))
    phi = nr.uniform(0, 2 * math.pi, nb)
    height = lambda r: 0.42 * np.maximum(0, 1 - (r / (extent * 1.05)) ** 2) ** 1.4  # noqa: E731
    gp = np.stack([rad * np.cos(phi), rad * np.sin(phi), height(rad) + 0.03], 1)
    gB = unit(pole_field(gp + np.array([0, 0, 0.2]), north, south))
    gB[:, 2] = np.abs(gB[:, 2]) + 0.5
    cs.append(gp)
    ts.append(gB)
    # Rosensweig spikes in a ring on the mound
    for k in range(13):
        a = 2 * math.pi * k / 13 + rng.uniform(-0.15, 0.15)
        r = extent * rng.uniform(0.45, 0.8)
        base = np.array([r * math.cos(a), r * math.sin(a), float(height(np.array([r]))[0])])
        hgt = rng.uniform(0.25, 0.45)
        m = 60
        v = nr.random(m) ** 0.8
        ang = nr.uniform(0, 2 * math.pi, m)
        ring = (1 - v) * 0.09
        tilt = np.array([math.cos(a), math.sin(a), 0]) * 0.25
        pts = base + np.stack([ring * np.cos(ang), ring * np.sin(ang), v * hgt], 1) + tilt[None, :] * v[:, None] * hgt
        tan = np.stack([np.cos(ang) * (1 - v) * 0.4, np.sin(ang) * (1 - v) * 0.4, np.ones(m)], 1) + tilt
        cs.append(pts)
        ts.append(tan)
    centres, tangents = np.concatenate(cs), np.concatenate(ts)
    lengths = nr.uniform(0.07, 0.16, len(centres))
    filings_mesh("nest-filings", centres, tangents, lengths, tints(nr, len(centres)), 0.02)


def burrows(rng, extent, z_of):
    hole = plain((0.006, 0.005, 0.008), 0.9, "burrow")
    for k in range(3):
        a = rng.uniform(0, 2 * math.pi) if k else -math.pi / 2 + 0.4
        r = extent * rng.uniform(0.55, 0.75)
        x, y = r * math.cos(a), r * math.sin(a)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=0.16)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(1.2, 0.8, 0.35))
        obj = c.mesh_object("burrow", bm, hole)
        obj.location = (x, y, z_of(r) - 0.02)
        obj.rotation_euler = (0, 0, a)


def filing_nest(rng):
    """The nest: a bristling heap of filings around a small lodestone shard."""
    extent = 1.75
    mound(extent, 0.42, rng)
    rock = shard(5, (0.36, 0.30, 1.45), rock_material())
    rock.location = (0.05, 0.1, 0.15)
    rock.rotation_euler = (0.12, -0.18, 0.4)
    for k in range(3):  # chips of lodestone at its foot
        a = rng.uniform(0, 2 * math.pi)
        chip = shard(20 + k, (0.13, 0.11, 0.09), rock_material())
        chip.location = (0.55 * math.cos(a), 0.55 * math.sin(a), 0.3)
    nest_filings(rng, north=(0.08, 0.12, 1.0), south=(0.0, 0.0, -0.9), extent=extent)
    burrows(rng, extent, lambda r: 0.42 * max(0.0, 1 - (r / (extent * 1.05)) ** 2) ** 1.4)
    glint = glint_material()
    for _ in range(26):  # violet sparks at the pole
        a, z = rng.uniform(0, 2 * math.pi), rng.uniform(1.0, 1.5)
        r = rng.uniform(0.3, 0.36) * (1.6 - z * 0.6)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rng.uniform(0.012, 0.026))
        obj = c.mesh_object("glint", bm, glint)
        obj.location = (0.08 + r * math.cos(a), 0.12 + r * math.sin(a), z)


def filing_nest_remains(rng):
    """What is left: the shard tipped over and cracked, the filings fallen flat."""
    extent = 1.75
    mound(extent * 0.85, 0.42, rng, flat=True)
    a = shard(5, (0.42, 0.36, 0.6), rock_material())
    a.location = (0.0, 0.05, 0.22)
    a.rotation_euler = (1.0, 0.3, 0.4)
    b = shard(9, (0.3, 0.25, 0.4), rock_material())
    b.location = (0.55, -0.25, 0.12)
    b.rotation_euler = (0.4, 1.2, 0.1)
    nr = np.random.default_rng(rng.randint(0, 10 ** 6))
    n = 7000
    phi = nr.uniform(0, 2 * math.pi, n)
    lobes = 1 + 0.18 * np.sin(3 * phi + 1.0) + 0.1 * np.sin(5 * phi)
    rad = extent * 1.1 * lobes * np.sqrt(nr.uniform(0.0, 1.0, n))
    z = 0.42 * 0.45 * np.maximum(0, 1 - (rad / (extent * 1.05)) ** 2) ** 1.4 + 0.02
    centres = np.stack([rad * np.cos(phi), rad * np.sin(phi), z], 1)
    swirl = phi + math.pi / 2 + nr.normal(0, 0.6, n)
    tangents = np.stack([np.cos(swirl), np.sin(swirl), nr.normal(0, 0.12, n)], 1)
    filings_mesh("remains-filings", centres, tangents, nr.uniform(0.07, 0.16, n), tints(nr, n, violet=0.03) * 0.6, 0.02)


def projection_passes(name, build, canvas_tiles, centre=(0, 0)):
    """Color, shadow and glow passes of `build()` (as tools/render.py)."""
    scene = fresh()
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    ground = shadow_ground()
    magneta_world()
    lights(3.2)
    lamps = [o for o in scene.objects if o.type == "LIGHT"]
    c.stretch_all()
    c.factorio_camera(canvas_tiles, (canvas_tiles * PX_PER_TILE,) * 2, centre=centre)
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
        for lamp in lamps:
            lamp.hide_render = True
        background.inputs[1].default_value = 0.0
        render(os.path.join(out, "glow.png"), 48)


def job_statics():
    projection_passes("magneta-filing-nest", lambda: filing_nest(random.Random(6)), 8, centre=(0, 0.6))
    projection_passes("magneta-filing-nest-remains", lambda: filing_nest_remains(random.Random(6)), 8)


# ---------------------------------------------------------------- icons

def icon_lights():
    magneta_world(1.2)
    key = bpy.data.lights.new("key", "SUN")
    key.energy = 4.0
    key.color = (1.0, 0.95, 0.9)
    key.angle = math.radians(6)
    obj = c.link(bpy.data.objects.new("key", key))
    obj.rotation_euler = Vector((0.6, 0.35, -0.75)).normalized().to_track_quat("-Z", "Y").to_euler()
    for loc, energy, colour in (((-3, 4, 3), 300, (0.55, 0.3, 1.0)), ((4, 3, 1.5), 160, (0.2, 1.0, 0.6))):
        data = bpy.data.lights.new("area", "AREA")
        data.energy = energy
        data.color = colour
        data.size = 3
        lamp = c.link(bpy.data.objects.new("area", data))
        lamp.location = loc
        lamp.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def creature_icon(name):
    def make():
        swarm = Swarm(CREATURES[name])
        root = empty("creature")
        p = CREATURES[name]
        core = shard(p["seed"], (p["core"] * p["S"], p["core"] * p["S"] * 1.2, p["core"] * p["S"] * 1.6), rock_material())
        core.parent = root
        place(swarm, root, core, "attack", 3)
        root.rotation_euler = (0, 0, -0.7)
        s = 1 / p["S"]
        root.scale = (s, s, s)
    return make


ICONS = {
    "magneta-filing-crawler": creature_icon("magneta-filing-crawler"),
    "magneta-filing-colossus": creature_icon("magneta-filing-colossus"),
    "magneta-filing-nest": lambda: filing_nest(random.Random(6)),
}


def icon(name, build, size=512):
    scene = fresh()
    build()
    icon_lights()
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(corner) for o in scene.objects if o.type in ("MESH", "CURVE")
           for corner in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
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
    scene.render.resolution_x = scene.render.resolution_y = size
    render(os.path.join(RAW, "icons", name + ".png"), 128)


def job_icons():
    for name, build in ICONS.items():
        icon(name, build)


def main():
    jobs = {"crawler": lambda: job_creature("magneta-filing-crawler"),
            "colossus": lambda: job_creature("magneta-filing-colossus"),
            "statics": job_statics, "icons": job_icons}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
