"""Renders the departure module's graphics with Blender 5.2 (through tools/make_departure.py).

Usage:
  blender --background --factory-startup --python tools/render_departure.py -- [job ...] [--quick]

Jobs: statics (shuttle silo, landing capsule, hornet nest), creatures
(hornet and moth animations), icons. Default: all. --quick renders fewer
samples (for checking).

Statics use Factorio's projection like tools/render.py: color, shadow and
glow passes on a square canvas centred on the entity, in
tools/build/raw/<name>/<pass>.png.

Creatures are animated by moving their parts between frames; each frame is
rendered for 8 directions (0 = north, clockwise), in color and shadow passes:
tools/build/raw/<creature>/<animation>/<pass>/d<dir>_f<frame>.png.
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
GLOW_MATERIALS = ("flame", "burner", "engine")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
QUICK = "--quick" in ARGS
JOBS = [a for a in ARGS if not a.startswith("--")] or ["statics", "creatures", "icons"]

DIRECTIONS = 8
ANIMATIONS = {"fly": 8, "attack": 8, "die": 10}


def render(path, samples):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    scene.cycles.samples = max(8, samples // 4) if QUICK else samples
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


def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    c.link(obj)
    obj.location = location
    if parent:
        obj.parent = parent
    return obj


def parent_to(obj, parent):
    obj.parent = parent
    return obj


def sphere(radius, location, mat, scale=(1, 1, 1), segments=32, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=radius)
    bmesh.ops.scale(bm, verts=bm.verts, vec=scale)
    obj = c.mesh_object("part", bm, mat)
    obj.location = location
    if parent:
        obj.parent = parent
    return obj


def rod(a, b, radius, mat, parent=None, r_end=None):
    """A thin tapered cylinder from point a to point b (local to parent)."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=radius, radius2=r_end if r_end is not None else radius,
                          depth=d.length)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, d.length / 2))
    obj = c.mesh_object("rod", bm, mat)
    obj.location = a
    obj.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    if parent:
        obj.parent = parent
    return obj


def wing(outline, mat, parent, location, thickness=0.004):
    """A flat wing from a 2D outline (x outward, y forward), hinged at its root."""
    bm = bmesh.new()
    verts = [bm.verts.new((x, y, 0)) for x, y in outline]
    face = bm.faces.new(verts)
    bmesh.ops.triangulate(bm, faces=[face])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=2, use_grid_fill=True)
    obj = c.mesh_object("wing", bm, mat, smooth=False)
    mod = obj.modifiers.new("solid", "SOLIDIFY")
    mod.thickness = thickness
    hinge = empty("hinge", location, parent)
    obj.parent = hinge
    return hinge


def wing_material(name, colour, alpha, veins=None, mottle=None):
    """Translucent membrane (hornet) or scaled, mottled wing (moth)."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.35 if alpha < 1 else 0.8
    b.inputs["Alpha"].default_value = alpha
    coords = nodes.new("ShaderNodeTexCoord")
    if veins:
        wave = nodes.new("ShaderNodeTexVoronoi")
        wave.feature = "DISTANCE_TO_EDGE"
        wave.inputs["Scale"].default_value = 9
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (*veins, 1)
        ramp.color_ramp.elements[1].position = 0.06
        ramp.color_ramp.elements[1].color = (*colour, 1)
        links.new(coords.outputs["Object"], wave.inputs["Vector"])
        links.new(wave.outputs["Distance"], ramp.inputs[0])
        links.new(ramp.outputs[0], b.inputs["Base Color"])
    if mottle:
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 14
        tex.inputs["Detail"].default_value = 6
        ramp = nodes.new("ShaderNodeValToRGB")
        els = ramp.color_ramp.elements
        els[0].position, els[0].color = 0.35, (*mottle[0], 1)
        els[1].position, els[1].color = 0.65, (*colour, 1)
        e = els.new(0.5)
        e.color = (*mottle[1], 1)
        links.new(coords.outputs["Object"], tex.inputs["Vector"])
        links.new(tex.outputs["Fac"], ramp.inputs[0])
        links.new(ramp.outputs[0], b.inputs["Base Color"])
    c.MATS[name] = m
    return m


def fur(colour, name):
    """Soft fuzzy body: rough with sheen and fine bump."""
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = 0.95
    b.inputs["Sheen Weight"].default_value = 1.0
    b.inputs["Sheen Tint"].default_value = (1, 0.95, 0.85, 1)
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 160
    tex.inputs["Detail"].default_value = 4
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    c.MATS[name] = m
    return m


def chitin(colour, name, rough=0.3):
    if name in c.MATS:
        return c.MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*colour, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = 0.5
    b.inputs["Coat Roughness"].default_value = 0.15
    c.MATS[name] = m
    return m


# ---------------------------------------------------------------- creatures
# Model units are tiles; the creature faces +Y (north) and flies at `height`.

class Creature:
    def __init__(self):
        self.root = empty("creature")
        self.body = empty("body", parent=self.root)
        self.wings = []        # (hinge, side, rest roll)
        self.tail = None       # hornet abdomen pivot
        self.height = 1.0
        self.flap = 1.0        # flap amplitude, radians
        self.fly_cycles = 2    # wing beats per fly loop

    def pose(self, animation, frame, direction):
        """Places the creature for one frame of one animation."""
        n = ANIMATIONS[animation]
        t = frame / n
        yaw = -direction * 2 * math.pi / DIRECTIONS
        height, pitch, roll, lunge, flap, curl, fold = self.height, 0.15, 0.0, 0.0, 0.0, 0.0, 0.0
        if animation == "fly":
            flap = math.sin(t * 2 * math.pi * self.fly_cycles)
            height += 0.06 * math.sin(t * 2 * math.pi)
        elif animation == "attack":
            strike = math.sin(t * math.pi) ** 2
            lunge = 0.25 * strike
            pitch = 0.15 + 0.45 * strike
            curl = 0.9 * strike
            flap = math.sin(t * 2 * math.pi * self.fly_cycles * 1.5)
            height -= 0.25 * strike
        else:  # die: tumble down and land on the back, wings limp
            t = frame / (n - 1)
            fall = t ** 1.6
            height = self.height * (1 - fall) + 0.08 * fall
            roll = math.pi * 0.85 * min(1, t * 1.4)
            pitch = 0.15 + 0.5 * math.sin(t * math.pi)
            flap = math.sin(t * 9) * (1 - t)
            fold = t
            curl = 0.5 * t
        self.root.rotation_euler = (0, 0, yaw)
        self.body.location = (0, lunge, height)
        self.body.rotation_euler = (-pitch, roll, 0)
        for hinge, side, rest in self.wings:
            angle = rest + self.flap * flap * (1 - 0.6 * fold) - 0.8 * fold
            hinge.rotation_euler = (0, -side * angle, 0)
        if self.tail:
            self.tail.rotation_euler = (curl, 0, 0)


def build_hornet():
    """Asian hornet (Vespa velutina): dark brown-black body, a single orange
    band on the fourth abdominal segment, orange face, yellow-tipped legs."""
    h = Creature()
    h.height, h.flap, h.fly_cycles = 0.85, 0.9, 3
    s = 1.0
    black = chitin((0.035, 0.025, 0.02), "hornet-black")
    brown = chitin((0.10, 0.05, 0.02), "hornet-brown")
    orange = chitin((0.85, 0.42, 0.06), "hornet-orange")
    yellow = chitin((0.95, 0.75, 0.15), "hornet-yellow")
    eye = chitin((0.02, 0.02, 0.02), "hornet-eye", rough=0.1)
    body = h.body
    # head: orange face, dark eyes and crown
    sphere(0.085 * s, (0, 0.33, 0.01), orange, (1, 0.8, 0.95), parent=body)
    for x in (-0.055, 0.055):
        sphere(0.045 * s, (x, 0.34, 0.03), eye, (0.7, 1, 1.2), parent=body)
    sphere(0.06, (0, 0.31, 0.06), black, (1.1, 0.9, 0.6), parent=body)
    for x in (-1, 1):  # antennae
        rod((0.03 * x, 0.39, 0.06), (0.09 * x, 0.50, 0.14), 0.008, black, body)
        rod((0.09 * x, 0.50, 0.14), (0.13 * x, 0.58, 0.08), 0.007, black, body, 0.004)
    # thorax
    sphere(0.11, (0, 0.17, 0.02), brown, (0.95, 1.15, 0.95), parent=body)
    # abdomen: five segments, the fourth orange, ending in the sting
    h.tail = empty("abdomen", (0, 0.06, 0.0), body)
    widths = [0.09, 0.115, 0.12, 0.11, 0.085, 0.055]
    for i, w in enumerate(widths):
        mat = orange if i == 3 else (brown if i == 0 else black)
        sphere(w, (0, -0.06 - i * 0.075, -0.01 - i * 0.012), mat, (1, 0.75, 0.9), parent=h.tail)
    rod((0, -0.5, -0.09), (0, -0.56, -0.11), 0.008, black, h.tail, 0.001)
    # legs: dark with yellow tips (the "yellow-legged hornet")
    for i, y in enumerate((0.22, 0.17, 0.12)):
        for x in (-1, 1):
            knee = (0.16 * x, y - 0.02 * i, -0.10)
            rod((0.05 * x, y, -0.04), knee, 0.012, black, body)
            rod(knee, (0.19 * x, y - 0.05 - 0.04 * i, -0.24), 0.009, yellow, body, 0.005)
    # wings: two pairs, smoky amber membranes with dark veins
    membrane = wing_material("hornet-wing", (0.55, 0.38, 0.16), 0.35, veins=(0.12, 0.07, 0.03))
    fore = [(0, 0.04), (0.17, 0.07), (0.42, 0.01), (0.56, -0.07), (0.45, -0.13), (0.14, -0.07), (0, -0.03)]
    hind = [(0, 0.02), (0.22, 0.0), (0.36, -0.07), (0.25, -0.13), (0.05, -0.07)]
    for x in (-1, 1):
        for outline, y, rest in ((fore, 0.2, 0.15), (hind, 0.14, 0.05)):
            pts = [(px * x, py) for px, py in outline]
            if x < 0:
                pts.reverse()
            hinge = wing(pts, membrane, body, (0.07 * x, y, 0.09))
            h.wings.append((hinge, x, rest))
    return h


def build_moth():
    """A night moth: furry cream-brown body, broad mottled wings with a
    darker band and eyespots, feathery antennae."""
    m = Creature()
    m.height, m.flap, m.fly_cycles = 1.0, 0.75, 1
    body_fur = fur((0.55, 0.42, 0.28), "moth-fur")
    pale = fur((0.80, 0.70, 0.52), "moth-pale")
    eye = chitin((0.06, 0.04, 0.03), "moth-eye", rough=0.15)
    b = m.body
    sphere(0.07, (0, 0.24, 0.0), pale, (1, 0.9, 0.9), parent=b)
    for x in (-0.05, 0.05):
        sphere(0.035, (x, 0.27, 0.01), eye, parent=b)
    sphere(0.1, (0, 0.11, 0.0), pale, (1, 1.2, 1), parent=b)
    m.tail = empty("abdomen", (0, 0.02, 0), b)
    for i, w in enumerate((0.085, 0.08, 0.07, 0.055, 0.04)):
        sphere(w, (0, -0.05 - i * 0.065, -0.005 * i), body_fur, (1, 0.9, 0.9), parent=m.tail)
    antenna = fur((0.40, 0.30, 0.20), "moth-antenna")
    for x in (-1, 1):
        rod((0.03 * x, 0.29, 0.04), (0.14 * x, 0.46, 0.12), 0.012, antenna, b, 0.004)
        for k in range(1, 6):  # feathery barbs
            t = k / 6
            p = (0.03 * x + 0.11 * x * t, 0.29 + 0.17 * t, 0.04 + 0.08 * t)
            rod(p, (p[0] + 0.03 * x, p[1] - 0.02, p[2]), 0.003, antenna, b)
    for i, y in enumerate((0.16, 0.11, 0.06)):
        for x in (-1, 1):
            rod((0.05 * x, y, -0.05), (0.12 * x, y - 0.03, -0.18), 0.008, body_fur, b, 0.004)
    wing_mat = wing_material("moth-wing", (0.72, 0.60, 0.42), 1.0,
                             mottle=((0.30, 0.20, 0.12), (0.55, 0.42, 0.28)))
    band = chitin((0.25, 0.16, 0.10), "moth-band", rough=0.9)
    fore = [(0, 0.06), (0.22, 0.12), (0.52, 0.10), (0.60, 0.02), (0.48, -0.08), (0.18, -0.06), (0, -0.02)]
    hind = [(0, 0.0), (0.18, -0.02), (0.36, -0.10), (0.30, -0.24), (0.12, -0.22), (0, -0.08)]
    for x in (-1, 1):
        for outline, y, rest in ((fore, 0.14, 0.1), (hind, 0.06, 0.0)):
            pts = [(px * x, py) for px, py in outline]
            if x < 0:
                pts.reverse()
            hinge = wing(pts, wing_mat, b, (0.06 * x, y, 0.06), thickness=0.006)
            m.wings.append((hinge, x, rest))
        # eyespots on the hind wings
        spot = sphere(0.04, (0.2 * x, -0.07, 0.008), band, (1, 1, 0.12))
        spot.parent = m.wings[-1][0]
    return m


CREATURES = {"wax-o-hornet": build_hornet, "wax-o-moth": build_moth}


def creature_scene(build, canvas_tiles):
    scene = fresh()
    creature = build()
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(3.4, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    c.stretch_all()
    c.SCALE = 1.0
    c.factorio_camera(canvas_tiles, (canvas_tiles * PX_PER_TILE,) * 2, centre=(0, 0.5))
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE")]
    return scene, creature, ground, meshes


def job_creatures():
    for name, build in CREATURES.items():
        scene, creature, ground, meshes = creature_scene(build, 3)
        for animation, frames in ANIMATIONS.items():
            for direction in range(DIRECTIONS):
                for frame in range(frames):
                    creature.pose(animation, frame, direction)
                    bpy.context.view_layer.update()
                    base = os.path.join(RAW, name, animation)
                    ground.hide_render = True
                    for obj in meshes:
                        obj.visible_camera = True
                    render(os.path.join(base, "color", f"d{direction}_f{frame}.png"), 32)
                    ground.hide_render = False
                    for obj in meshes:
                        obj.visible_camera = False
                    render(os.path.join(base, "shadow", f"d{direction}_f{frame}.png"), 12)


# ---------------------------------------------------------------- statics

def launch_pad(rng):
    """Waxo's launch pad (5x5): poured wax on a stone ring, wooden scaffolding
    behind the shuttle, biodiesel tanks. It stays when the shuttle has left."""
    pad = c.wax(c.IVORY, "pad", scale=0.3)
    wood = c.plain((0.32, 0.18, 0.08), 0.75, "scaffold")
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    stone = c.plain((0.45, 0.42, 0.38), 0.9, "pad-stone")
    # pad: stone ring under a poured wax disc, wax running over the rim
    c.cylinder(2.3, 0.12, (0, 0, 0), stone, segments=8, bevel=0.03)
    c.cylinder(2.05, 0.1, (0, 0, 0.12), pad, segments=96)
    c.runs("pad-runs", c.wax(c.IVORY, "pad-drips", scale=0.04),
           [(2.0 * math.cos(a), 2.0 * math.sin(a), 0.21, (math.cos(a), math.sin(a)))
            for a in [rng.uniform(math.pi * 1.05, math.pi * 1.95) for _ in range(10)]],
           rng, width=(0.05, 0.08), length=(0.06, 0.14))
    # scaffolding tower beside the shuttle
    tx, ty = 1.35, 0.9
    for dx, dy in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
        c.box((0.08, 0.08, 3.6), (tx + dx, ty + dy, 0.2), wood, bevel=0.01)
    for z in (0.9, 1.8, 2.7, 3.6):
        c.box((0.6, 0.06, 0.06), (tx, ty - 0.25, z), wood, bevel=0.005)
        c.box((0.6, 0.06, 0.06), (tx, ty + 0.25, z), wood, bevel=0.005)
        c.box((0.06, 0.6, 0.06), (tx - 0.25, ty, z), wood, bevel=0.005)
    c.box((0.9, 0.08, 0.08), (tx - 0.75, ty - 0.2, 2.6), wood, bevel=0.005)
    # biodiesel tanks: green-gold glass bottles in a crate
    gold = c.liquid((0.75, 0.62, 0.12), "biodiesel", scale=0.05)
    for x, y in ((-1.5, 0.7), (-1.5, 1.2), (-1.0, 1.35)):
        c.cylinder(0.2, 0.7, (x, y, 0.22), c.glass(), segments=32)
        c.cylinder(0.18, 0.5, (x, y, 0.23), gold, segments=32)
        c.cylinder(0.08, 0.1, (x, y, 0.92), brass, segments=16)


def ship(launching=False):
    """The wax shuttle alone: a tall rocket shaped like a tapered candle, ivory
    wax with honey bands, copper nose and fins, round portholes, a wick for an
    antenna."""
    copper = c.metal((0.95, 0.52, 0.32), 0.25)
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    hull = c.wax((0.88, 0.80, 0.64), "hull", scale=0.2)
    band = c.wax(c.HONEY, "hull-band", scale=0.15)
    # rocket body: tapered candle
    base_z = 0.45
    c.cylinder(0.62, 3.0, (0, 0, base_z), hull, segments=96, r_top=0.5)
    for z in (base_z + 0.5, base_z + 1.6, base_z + 2.7):
        r = 0.62 - 0.12 * (z - base_z) / 3.0 + 0.012
        c.cylinder(r, 0.14, (0, 0, z), band, segments=96)
    c.cylinder(0.5, 0.75, (0, 0, base_z + 3.0), copper, segments=96, r_top=0.06)  # nose cone
    top = c.wick((0, 0, base_z + 3.75), 0.4, 0.03, 0.08)
    c.flame(top, 0.35)
    # portholes
    for z in (base_z + 1.1, base_z + 2.15):
        r = 0.62 - 0.12 * (z - base_z) / 3.0
        bpy.ops.mesh.primitive_torus_add(major_radius=0.13, minor_radius=0.03, location=(0, -r, z),
                                         rotation=(math.pi / 2, 0, 0))
        bpy.context.object.data.materials.append(brass)
        sphere(0.11, (0, -r + 0.005, z), c.glass(), (1, 0.15, 1))
    # fins
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        fin = c.box((0.06, 0.55, 0.9), (0, 0, 0), copper, bevel=0.02)
        fin.location = (0.75 * math.cos(a), 0.75 * math.sin(a), base_z)
        fin.rotation_euler = (0, 0, a + math.pi / 2)
    # engine bell glowing under the shuttle
    engine = bpy.data.materials.new("engine")
    engine.use_nodes = True
    eb = engine.node_tree.nodes["Principled BSDF"]
    eb.inputs["Base Color"].default_value = (0.1, 0.03, 0.01, 1)
    eb.inputs["Emission Color"].default_value = (1.0, 0.45, 0.12, 1)
    eb.inputs["Emission Strength"].default_value = 3.0 if not launching else 30.0
    c.cylinder(0.38, 0.25, (0, 0, base_z - 0.25), copper, segments=48, r_top=0.3)
    c.cylinder(0.3, 0.02, (0, 0, base_z - 0.26), engine, segments=48)
    if launching:  # ignition: flames burst out around the engine
        for k in range(9):
            a = k * 2 * math.pi / 9
            c.flame((0.45 * math.cos(a), 0.45 * math.sin(a), 0.22), 0.9 + 0.3 * (k % 3))
        c.flame((0, 0, 0.22), 1.6)
        c.point((0, -0.8, 0.6), 600, radius=0.8)


def shuttle(rng, launching=False):
    """The wax shuttle on its launch pad (5x5)."""
    launch_pad(rng)
    ship(launching)


def _plume():
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.05, radius2=0.35, depth=1.6)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -0.8))
    return bm


def capsule(rng, magneta=False, landed=True):
    """The landing capsule on Nauvis (2x2): the shuttle's nose section,
    standing on its scorched base, hatch open. `magneta`: dark iron hull, no
    wax. Not `landed`: as it comes down, hatch closed, no soot ring."""
    if magneta:
        hull = c.metal((0.10, 0.10, 0.115), 0.35, "shuttle-hull")
    else:
        hull = c.wax((0.75, 0.66, 0.52), "capsule-hull", scale=0.15)
    soot = c.plain((0.08, 0.07, 0.06), 0.9, "soot")
    copper = c.metal((0.80, 0.45, 0.30), 0.45)
    c.cylinder(0.75 if landed else 0.58, 0.12, (0, 0, 0), soot, segments=48)
    c.cylinder(0.6, 0.8, (0, 0, 0.1), hull, segments=64, r_top=0.48)
    c.cylinder(0.48, 0.6, (0, 0, 0.9), copper, segments=64, r_top=0.05)
    for k in range(3):
        a = k * 2 * math.pi / 3
        leg = c.box((0.06, 0.06, 0.5), (0, 0, 0), copper, bevel=0.01)
        leg.location = (0.62 * math.cos(a), 0.62 * math.sin(a), 0.0)
        leg.rotation_euler = (0.35 * math.sin(a), -0.35 * math.cos(a), 0)
    if magneta:  # copper bands instead of the wax
        for z in (0.3, 0.72):
            c.cylinder(0.605 - 0.15 * (z - 0.1), 0.09, (0, 0, z), copper, segments=64)
    if landed:
        hatch = c.box((0.4, 0.04, 0.5), (0, 0, 0), hull, bevel=0.02)
        hatch.location = (0.25, -0.75, 0.25)
        hatch.rotation_euler = (0.9, 0, 0.3)
    if magneta:
        return
    c.runs("capsule-runs", c.wax((0.75, 0.66, 0.52), "capsule-drips", scale=0.04),
           [(0.55 * math.cos(a), 0.55 * math.sin(a), 0.85, (math.cos(a), math.sin(a)))
            for a in [rng.uniform(math.pi, 2 * math.pi) for _ in range(6)]],
           rng, width=(0.04, 0.06), length=(0.15, 0.4))


def hornet_nest(rng):
    """An Asian hornet nest: a large papery ball of grey-beige scalloped
    layers, side entrance, hung in the fork of a dead stump."""
    m = bpy.data.materials.new("paper")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    coords = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 6
    wave.inputs["Distortion"].default_value = 6
    wave.inputs["Detail"].default_value = 4
    ramp = nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.2, (0.36, 0.30, 0.24, 1)
    els[1].position, els[1].color = 0.8, (0.72, 0.64, 0.52, 1)
    links.new(coords.outputs["Object"], wave.inputs["Vector"])
    links.new(wave.outputs["Fac"], ramp.inputs[0])
    links.new(ramp.outputs[0], b.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.9
    bark = c.plain((0.22, 0.17, 0.12), 0.95, "bark")
    # dead stump with two branches
    c.cylinder(0.32, 1.4, (0.0, 0.25, 0), bark, segments=16, r_top=0.22)
    rod((0.0, 0.25, 1.3), (-0.55, 0.15, 2.4), 0.12, bark, None, 0.05)
    rod((0.0, 0.25, 1.3), (0.5, 0.35, 2.3), 0.1, bark, None, 0.04)
    # the nest: lumpy ball made of stacked scalloped shells
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=0.75)
    for v in bm.verts:
        n = noise.noise(v.co * 3.0)
        ripple = 0.04 * math.sin(v.co.z * 26 + 3 * noise.noise(v.co * 2))
        v.co *= 1 + 0.08 * n + ripple
        v.co.z *= 1.25
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 2.0))
    c.mesh_object("nest", bm, m)
    hole = c.plain((0.03, 0.02, 0.02), 0.9, "hole")
    sphere(0.12, (0.05, -0.74, 1.65), hole, (1, 0.4, 1))
    # roots and dry leaves at the base
    for _ in range(5):
        a = rng.uniform(0, 2 * math.pi)
        rod((0.0, 0.25, 0.1), (0.7 * math.cos(a), 0.25 + 0.7 * math.sin(a), 0.0), 0.06, bark, None, 0.02)


def projection_passes(name, build, canvas_tiles, centre=(0, 0)):
    """Color, shadow and glow passes of `build()` (as tools/render.py)."""
    scene = fresh()
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    lights = [o for o in scene.objects if o.type == "LIGHT"]
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
    ground = c.link(bpy.data.objects.new("ground", me))
    ground.is_shadow_catcher = True
    c.world(False)
    c.sun(3.2, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    sun = [o for o in scene.objects if o.name.startswith("sun")][0]
    c.stretch_all()
    c.SCALE = 1.0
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
        for light in lights + [sun]:
            light.hide_render = True
        background.inputs[1].default_value = 0.0
        render(os.path.join(out, "glow.png"), 48)


def job_statics():
    # canvas centre raised so tall models fit: the centre stays on the entity centre
    projection_passes("wax-o-shuttle-silo", lambda: shuttle(random.Random(2)), 13, centre=(0, 1.5))
    projection_passes("wax-o-shuttle-capsule", lambda: capsule(random.Random(4)), 5)
    projection_passes("wax-o-hornet-nest", lambda: hornet_nest(random.Random(6)), 8, centre=(0, 1.5))


# ---------------------------------------------------------------- icons

def hull_icon():
    hull = c.wax((0.88, 0.80, 0.64), "hull", scale=0.2)
    band = c.wax(c.HONEY, "hull-band", scale=0.15)
    seg = c.cylinder(0.6, 1.0, (0, 0, 0), hull, segments=96, r_top=0.56)
    c.cylinder(0.612, 0.14, (0, 0, 0.45), band, segments=96)
    copper = c.metal((0.95, 0.52, 0.32), 0.25)
    for k in range(6):
        a = k * math.pi / 3
        sphere(0.04, (0.6 * math.cos(a), 0.6 * math.sin(a), 0.08), copper)
        sphere(0.04, (0.57 * math.cos(a), 0.57 * math.sin(a), 0.92), copper)


def fuel_icon():
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    c.cylinder(0.4, 1.1, (0, 0, 0), c.glass(), segments=48)
    c.cylinder(0.37, 0.85, (0, 0, 0.02), c.liquid((0.75, 0.62, 0.12), "biodiesel", scale=0.05), segments=48)
    c.cylinder(0.18, 0.2, (0, 0, 1.1), brass, segments=32)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.41, minor_radius=0.03, location=(0, 0, 0.6))
    bpy.context.object.data.materials.append(brass)


def guidance_icon():
    board = c.plain((0.10, 0.35, 0.18), 0.6, "board")
    brass = c.metal((0.95, 0.75, 0.40), 0.3)
    c.box((1.2, 0.9, 0.06), (0, 0, 0), board, bevel=0.01)
    c.cylinder(0.32, 0.12, (-0.2, 0.05, 0.06), brass, segments=48)  # gyroscope housing
    bpy.ops.mesh.primitive_torus_add(major_radius=0.28, minor_radius=0.025, location=(-0.2, 0.05, 0.35),
                                     rotation=(math.pi / 2, 0, 0.4))
    bpy.context.object.data.materials.append(brass)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.22, minor_radius=0.025, location=(-0.2, 0.05, 0.35),
                                     rotation=(0.3, math.pi / 2, 0))
    bpy.context.object.data.materials.append(brass)
    for x, y in ((0.35, 0.25), (0.35, -0.2), (0.15, -0.3)):
        c.box((0.18, 0.14, 0.08), (x, y, 0.06), c.plain((0.05, 0.05, 0.05), 0.4, "chip"), bevel=0.01)
    c.candle(0.45, 0.3, 0.06, 0.3, c.IVORY, random.Random(1))


def creature_icon(build, animation="fly", frame=2):
    def make():
        creature = build()
        creature.pose(animation, frame, 1)
        creature.root.rotation_euler = (0, 0, -0.6)
        creature.body.location = (0, 0, 0.3)
    return make


ICONS = {
    "wax-o-shuttle-silo": lambda: shuttle(random.Random(2)),
    "wax-o-shuttle-capsule": lambda: capsule(random.Random(4)),
    "wax-o-hornet-nest": lambda: hornet_nest(random.Random(6)),
    "wax-o-shuttle-hull": hull_icon,
    "wax-o-shuttle-fuel": fuel_icon,
    "wax-o-shuttle-guidance": guidance_icon,
    "wax-o-hornet": creature_icon(build_hornet),
    "wax-o-moth": creature_icon(build_moth, frame=0),
}


def icon(name, build, out=None, size=512, launching=False):
    scene = fresh()
    if launching:
        shuttle(random.Random(2), launching=True)
    else:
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
    scene.render.resolution_x = scene.render.resolution_y = size
    render(out or os.path.join(RAW, "icons", name + ".png"), 96)


def job_icons():
    for name, build in ICONS.items():
        icon(name, build)
    icon("wax-o-shuttle", None, os.path.join(RAW, "technology", "wax-o-shuttle.png"), launching=True)


def main():
    jobs = {"statics": job_statics, "creatures": job_creatures, "icons": job_icons}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
