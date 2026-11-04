"""Renders Waxo and Magneta seen from space with Blender 5.2 (run through
tools/make_planets.py).

Usage:
  blender --background --factory-startup --python tools/render_planets.py -- [job ...] [--samples N]

Jobs (default: all):
  icons  each planet alone, as on the star map: Waxo lit from the left,
         Magneta from the right, so the two look like a matched pair.
  pair   the same two planets lit from the middle (a sun between them),
         for the beauty shot docs/images/planet-pair.png.

Each render is 1024 px on an opaque black sky; tools/make_planets.py adds the
bloom and turns the glow around the disc into transparency. The disc's centre
and radius in pixels go to <name>.json next to the render.

Waxo (planet view v2): cream continents veined with wax, yellow sunflower
prairies, green plains, coconut-palm coasts, turquoise seas, amber wax lakes,
thin clouds, a warm atmosphere rim; on the night side, thousands of candle
lights.
Magneta: a dark world of black magnetite sand and rust hematite plateaus,
glossy ferrofluid seas glinting in the sun, green and violet auroral ovals
around both poles, a violet atmosphere.
"""

import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "build", "raw", "planets")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAMPLES = int(ARGS[ARGS.index("--samples") + 1]) if "--samples" in ARGS else 160
JOBS = [a for a in ARGS if not a.startswith("--") and not a.isdigit()] or ["icons", "pair"]

RES = 1024
ORTHO = 2.7  # the disc (radius 1) is RES / ORTHO px in radius: room for the aurora


# ---------------------------------------------------------------- node helper

class Nodes:
    """Small wrapper to build shader trees: constants or sockets as inputs."""

    def __init__(self, tree):
        self.tree = tree
        self.nodes = tree.nodes
        self.links = tree.links

    def feed(self, socket, value):
        if value is None:
            return
        if hasattr(value, "is_output") or hasattr(value, "links"):
            self.links.new(value, socket)
        elif isinstance(value, (tuple, list)):
            v = list(value)
            if len(socket.default_value) == 4 and len(v) == 3:
                v.append(1.0)
            socket.default_value = v
        else:
            socket.default_value = value

    def new(self, kind, **inputs):
        node = self.nodes.new(kind)
        for name, value in inputs.items():
            name = name.replace("_", " ")
            if name in node.inputs:
                self.feed(node.inputs[name], value)
            else:
                setattr(node, name.replace(" ", "_"), value)
        return node

    def math(self, op, a, b=None, clamp=False):
        node = self.nodes.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = clamp
        self.feed(node.inputs[0], a)
        if b is not None:
            self.feed(node.inputs[1], b)
        return node.outputs[0]

    def vmath(self, op, a, b=None):
        node = self.nodes.new("ShaderNodeVectorMath")
        node.operation = op
        self.feed(node.inputs[0], a)
        if b is not None:
            if op == "SCALE":
                self.feed(node.inputs["Scale"], b)
            else:
                self.feed(node.inputs[1], b)
        return node.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else node.outputs["Vector"]

    def smooth(self, x, lo, hi):
        """0 below lo, 1 above hi (smoothstep); hi < lo inverts it."""
        node = self.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        self.feed(node.inputs["Value"], x)
        node.inputs["From Min"].default_value = lo
        node.inputs["From Max"].default_value = hi
        return node.outputs["Result"]

    def ramp(self, fac, stops):
        node = self.nodes.new("ShaderNodeValToRGB")
        els = node.color_ramp.elements
        els[0].position, els[0].color = stops[0][0], (*stops[0][1], 1)
        els[1].position, els[1].color = stops[-1][0], (*stops[-1][1], 1)
        for pos, col in stops[1:-1]:
            els.new(pos).color = (*col, 1)
        self.feed(node.inputs["Fac"], fac)
        return node.outputs["Color"]

    def mix(self, fac, a, b):
        node = self.nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        self.feed(node.inputs["Factor"], fac)
        sockets = [s for s in node.inputs if s.type == "RGBA"]
        self.feed(sockets[0], a)
        self.feed(sockets[1], b)
        return [s for s in node.outputs if s.type == "RGBA"][0]

    def noise(self, vector, scale, detail=4.0, distortion=0.0, roughness=0.5, w=0.0):
        node = self.nodes.new("ShaderNodeTexNoise")
        node.noise_dimensions = "4D"
        self.feed(node.inputs["Vector"], vector)
        for name, value in (("Scale", scale), ("Detail", detail), ("Distortion", distortion),
                            ("Roughness", roughness), ("W", w)):
            sockets = [s for s in node.inputs if s.name == name or s.identifier == name]
            sockets[0].default_value = value
        return node

    def voronoi(self, vector, scale, w=0.0):
        node = self.nodes.new("ShaderNodeTexVoronoi")
        node.voronoi_dimensions = "4D"
        self.feed(node.inputs["Vector"], vector)
        node.inputs["Scale"].default_value = scale
        [s for s in node.inputs if s.name == "W" or s.identifier == "W"][0].default_value = w
        return node

    def rgb_r(self, colour):
        return self.new("ShaderNodeSeparateColor", Color=colour).outputs[0]


def material(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    n = Nodes(m.node_tree)
    return m, n, m.node_tree.nodes["Principled BSDF"], m.node_tree.nodes["Material Output"]


def bare(name):
    m, n, b, out = material(name)
    n.nodes.remove(b)
    return m, n, out


def daylight(n, light):
    """dot(normal, direction to the sun) in world space."""
    # the position, not the normal: shells seen from behind keep the right side lit
    position = n.vmath("NORMALIZE", n.new("ShaderNodeNewGeometry").outputs["Position"])
    return n.vmath("DOT_PRODUCT", position, tuple(light))


def glow_shell(n, out, strength, colour):
    """Transparent shell that only adds light (seen on black, made transparent later)."""
    emit = n.new("ShaderNodeEmission", Color=colour, Strength=strength)
    add = n.new("ShaderNodeAddShader")
    n.links.new(n.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
    n.links.new(emit.outputs[0], add.inputs[1])
    n.links.new(add.outputs[0], out.inputs["Surface"])


# ---------------------------------------------------------------- Waxo

CREAM = (0.96, 0.86, 0.66)
ROSE = (0.95, 0.55, 0.58)
LAVENDER = (0.66, 0.56, 0.90)
HONEY = (0.97, 0.66, 0.30)
SUNFLOWER = (0.96, 0.74, 0.10)
PLAIN = (0.36, 0.54, 0.17)
PALM = (0.10, 0.32, 0.12)
AMBER = (0.90, 0.40, 0.05)
CANDLE = (1.0, 0.60, 0.20)


def waxo_surface(light):
    m, n, b, out = material("waxo-ground")
    co = n.new("ShaderNodeTexCoord").outputs["Object"]
    # organic continents: the coordinates warped by a low noise
    warp = n.noise(co, 1.1, 3.0, w=1.7).outputs["Color"]
    co2 = n.vmath("ADD", co, n.vmath("SCALE", n.vmath("SUBTRACT", warp, (0.5, 0.5, 0.5)), 0.55))
    land_f = n.noise(co2, 1.25, 7.0, roughness=0.55, w=4.2).outputs["Fac"]
    land = n.smooth(land_f, 0.462, 0.47)
    inland = n.smooth(land_f, 0.50, 0.58)
    # seas: deep teal far out, turquoise shallows, a pale beach line
    sea = n.ramp(land_f, [(0.28, (0.012, 0.15, 0.28)), (0.39, (0.025, 0.34, 0.46)),
                          (0.452, (0.12, 0.72, 0.72)), (0.466, (0.50, 0.88, 0.80)), (0.47, (0.92, 0.86, 0.68))])
    # biomes: green plains, golden sunflower prairies, cream wax
    bio_f = n.noise(co, 2.0, 5.0, distortion=0.4, w=7.3).outputs["Fac"]
    biome = n.ramp(bio_f, [(0.33, PLAIN), (0.39, (0.48, 0.60, 0.20)), (0.42, SUNFLOWER), (0.48, (0.98, 0.80, 0.18)),
                           (0.51, CREAM), (1.0, CREAM)])
    # wax highlands deep inside the continents
    biome = n.mix(n.smooth(land_f, 0.56, 0.64), biome, CREAM)
    # field patchwork: a little light and dark
    patch = n.noise(co, 22.0, 2.0, w=2.0).outputs["Fac"]
    biome = n.mix(n.math("MULTIPLY", n.smooth(patch, 0.3, 0.7), 0.25), n.mix(0.5, biome, (0.0, 0.0, 0.0)), biome)
    # wax veins: thin pastel threads where the cream shows
    waxy = n.smooth(bio_f, 0.49, 0.53)
    waxy = n.math("MAXIMUM", waxy, n.smooth(land_f, 0.56, 0.64))
    vein_tint = n.ramp(n.noise(co, 1.6, 2.0, w=9.0).outputs["Fac"], [(0.35, ROSE), (0.5, LAVENDER), (0.65, HONEY)])
    for scale, width, w in ((2.6, 0.03, 3.3), (6.5, 0.018, 5.1)):
        v = n.noise(co, scale, 4.0, distortion=2.4, w=w).outputs["Fac"]
        vein = n.smooth(n.math("ABSOLUTE", n.math("SUBTRACT", v, 0.5)), width, 0.0)
        biome = n.mix(n.math("MULTIPLY", vein, n.math("MULTIPLY", waxy, 0.95)), biome, vein_tint)
    # coconut-palm coasts: a dark green fringe
    palm_band = n.math("MULTIPLY", land, n.smooth(land_f, 0.50, 0.476))
    palm_break = n.smooth(n.noise(co, 14.0, 3.0, w=1.1).outputs["Fac"], 0.38, 0.5)
    ground = n.mix(n.math("MULTIPLY", palm_band, palm_break), biome, PALM)
    # amber wax lakes, inland
    lake_f = n.noise(co, 5.0, 3.0, w=6.6).outputs["Fac"]
    lake = n.math("MULTIPLY", n.smooth(lake_f, 0.625, 0.64), inland)
    lake_col = n.mix(n.smooth(lake_f, 0.64, 0.7), (0.98, 0.62, 0.18), AMBER)
    ground = n.mix(lake, ground, lake_col)
    colour = n.mix(land, sea, ground)
    n.feed(b.inputs["Base Color"], colour)
    wet = n.math("MAXIMUM", n.math("SUBTRACT", 1.0, land), lake)
    n.feed(b.inputs["Roughness"], n.math("ADD", 0.62, n.math("MULTIPLY", wet, -0.5)))
    n.feed(b.inputs["Specular IOR Level"], n.math("ADD", 0.3, n.math("MULTIPLY", wet, 0.2)))
    b.inputs["Subsurface Weight"].default_value = 0.15
    b.inputs["Subsurface Radius"].default_value = (0.02, 0.01, 0.006)
    b.inputs["Subsurface Scale"].default_value = 0.02
    # night side: thousands of candles, thickest along the coasts and in clusters
    day = daylight(n, light)
    night = n.smooth(day, 0.06, -0.16)
    cluster = n.smooth(n.noise(co, 3.2, 3.0, w=8.8).outputs["Fac"], 0.42, 0.62)
    coast = n.math("MULTIPLY", land, n.smooth(land_f, 0.53, 0.47))
    where = n.math("MULTIPLY", land, n.math("ADD", 0.3, n.math("ADD", cluster, n.math("MULTIPLY", coast, 1.2))))
    lights = None
    for scale, size, keep, w in ((45.0, 0.2, 0.35, 0.3), (110.0, 0.2, 0.35, 2.9), (240.0, 0.22, 0.4, 5.4)):
        cells = n.voronoi(co, scale, w)
        dot = n.smooth(cells.outputs["Distance"], size, 0.02)
        lit = n.smooth(n.rgb_r(cells.outputs["Color"]), keep, keep + 0.04)
        one = n.math("MULTIPLY", dot, lit)
        lights = one if lights is None else n.math("ADD", lights, one)
    lights = n.math("MULTIPLY", lights, where)
    lights = n.math("MULTIPLY", lights, n.math("SUBTRACT", 1.0, lake))
    glow = n.math("ADD", n.math("MULTIPLY", lights, 14.0), n.math("MULTIPLY", lake, 0.22))
    glow = n.math("MULTIPLY", glow, night)
    glow = n.math("ADD", glow, n.math("MULTIPLY", lake, 0.08))
    n.feed(b.inputs["Emission Color"], n.mix(lake, CANDLE, (0.85, 0.30, 0.04)))
    n.feed(b.inputs["Emission Strength"], glow)
    return m


def waxo_clouds(light):
    m, n, out = bare("waxo-clouds")
    co = n.new("ShaderNodeTexCoord").outputs["Object"]
    stretched = n.vmath("MULTIPLY", co, (1.0, 1.0, 3.2))
    warp = n.noise(co, 2.0, 2.0, w=3.0).outputs["Color"]
    stretched = n.vmath("ADD", stretched, n.vmath("SCALE", n.vmath("SUBTRACT", warp, (0.5, 0.5, 0.5)), 1.4))
    f = n.noise(stretched, 2.6, 9.0, distortion=0.6, roughness=0.62, w=11.0).outputs["Fac"]
    cover = n.math("MULTIPLY", n.smooth(f, 0.53, 0.72), 0.75)
    mix = n.new("ShaderNodeMixShader")
    n.feed(mix.inputs[0], cover)
    n.links.new(n.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
    n.links.new(n.new("ShaderNodeBsdfDiffuse", Color=(1.0, 0.97, 0.93)).outputs[0], mix.inputs[2])
    n.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- Magneta

AURORA_GREEN = (0.15, 1.0, 0.42)
AURORA_TEAL = (0.10, 0.85, 0.80)
AURORA_VIOLET = (0.50, 0.25, 1.0)
AURORA_MAGENTA = (0.95, 0.25, 0.85)


def magneta_surface(light):
    m, n, b, out = material("magneta-ground")
    co = n.new("ShaderNodeTexCoord").outputs["Object"]
    warp = n.noise(co, 1.0, 3.0, w=2.4).outputs["Color"]
    co2 = n.vmath("ADD", co, n.vmath("SCALE", n.vmath("SUBTRACT", warp, (0.5, 0.5, 0.5)), 0.5))
    land_f = n.noise(co2, 1.5, 7.0, roughness=0.55, w=1.3).outputs["Fac"]
    sea = n.smooth(land_f, 0.47, 0.455)                     # 1 on the ferrofluid seas
    plate_f = n.noise(co, 3.0, 5.0, distortion=1.1, w=6.2).outputs["Fac"]
    hematite = n.smooth(plate_f, 0.55, 0.62)
    dunes = n.noise(n.vmath("MULTIPLY", co, (1.0, 1.0, 2.5)), 12.0, 6.0, distortion=1.6, w=0.8).outputs["Fac"]
    sand = n.mix(dunes, (0.012, 0.010, 0.017), (0.036, 0.030, 0.046))
    rust = n.mix(plate_f, (0.13, 0.030, 0.016), (0.26, 0.070, 0.030))
    ground = n.mix(hematite, sand, rust)
    # pale mica salt flats along some shores
    shore = n.math("MULTIPLY", n.smooth(land_f, 0.47, 0.48), n.smooth(land_f, 0.50, 0.485))
    ground = n.mix(n.math("MULTIPLY", shore, 0.2), ground, (0.12, 0.11, 0.15))
    colour = n.mix(sea, ground, (0.006, 0.006, 0.012))
    n.feed(b.inputs["Base Color"], colour)
    n.feed(b.inputs["Roughness"], n.math("ADD", 0.7, n.math("MULTIPLY", sea, -0.62)))
    n.feed(b.inputs["Metallic"], n.math("MULTIPLY", sea, 0.85))
    n.feed(b.inputs["Specular IOR Level"], n.math("ADD", 0.22, n.math("MULTIPLY", sea, 0.4)))
    bump = n.new("ShaderNodeBump", Height=plate_f, Strength=0.3, Distance=0.02)
    n.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    # ferrofluid spikes glinting in the sun, violet and teal sheen at grazing angles
    day = daylight(n, light)
    lit = n.smooth(day, -0.02, 0.25)
    cells = n.voronoi(co, 130.0, 1.7)
    spark = n.math("MULTIPLY", n.smooth(cells.outputs["Distance"], 0.14, 0.02),
                   n.smooth(n.rgb_r(cells.outputs["Color"]), 0.3, 0.35))
    spark = n.math("MULTIPLY", n.math("MULTIPLY", spark, sea), lit)
    fres = n.new("ShaderNodeLayerWeight", Blend=0.35).outputs["Fresnel"]
    sheen = n.math("MULTIPLY", n.math("MULTIPLY", n.math("POWER", fres, 1.5), sea), n.math("ADD", 0.08, n.math("MULTIPLY", lit, 0.5)))
    # the ovals light the ground around the poles, green, on the night side most
    z = n.math("ABSOLUTE", n.new("ShaderNodeSeparateXYZ", Vector=co).outputs["Z"])
    polar = n.smooth(z, 0.66, 0.9)
    night = n.smooth(day, 0.1, -0.2)
    aurora_ground = n.math("MULTIPLY", polar, n.math("ADD", 0.03, n.math("MULTIPLY", night, 0.18)))
    tint = n.mix(n.smooth(fres, 0.3, 0.9), (0.55, 0.30, 1.0), (0.15, 0.80, 0.85))
    tint = n.mix(n.math("MULTIPLY", aurora_ground, 3.0), tint, AURORA_GREEN)
    tint = n.mix(n.smooth(spark, 0.0, 0.3), tint, (0.92, 0.88, 1.0))
    strength = n.math("ADD", n.math("ADD", n.math("MULTIPLY", spark, 9.0), sheen), aurora_ground)
    n.feed(b.inputs["Emission Color"], tint)
    n.feed(b.inputs["Emission Strength"], strength)
    return m


def oval_material(name, strength, seed):
    """An auroral oval: a glowing ribbon, green at its foot, violet then
    magenta higher up, streaked by rays."""
    m, n, out = bare(name)
    uv = n.new("ShaderNodeTexCoord").outputs["UV"]
    sep = n.new("ShaderNodeSeparateXYZ", Vector=uv)
    u, v = sep.outputs["X"], sep.outputs["Y"]
    colour = n.ramp(v, [(0.0, AURORA_GREEN), (0.25, AURORA_GREEN), (0.42, AURORA_TEAL), (0.58, AURORA_VIOLET),
                        (1.0, AURORA_MAGENTA)])
    profile = n.rgb_r(n.ramp(v, [(0.0, (0, 0, 0)), (0.04, (1.8, 1.8, 1.8)), (0.2, (1.0, 1.0, 1.0)),
                                 (0.65, (0.75, 0.75, 0.75)), (1.0, (0, 0, 0))]))
    rays = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=4.0)
    n.links.new(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 220.0), Y=n.math("MULTIPLY", v, 0.8),
                      Z=seed).outputs[0], rays.inputs["Vector"])
    surge = n.new("ShaderNodeTexNoise", Scale=1.0, Detail=1.0)
    n.links.new(n.new("ShaderNodeCombineXYZ", X=n.math("MULTIPLY", u, 10.0), Y=seed, Z=0.0).outputs[0],
                surge.inputs["Vector"])
    k = n.math("MULTIPLY", profile, n.math("ADD", 0.35, n.math("POWER", rays.outputs["Fac"], 2.0)))
    k = n.math("MULTIPLY", k, n.math("ADD", n.math("MULTIPLY", surge.outputs["Fac"], 1.6), 0.3))
    glow_shell(n, out, n.math("MULTIPLY", k, strength * 2.0), colour)
    return m


def polar_curtain(name, pole, colatitude, height, strength, seed, count=360):
    rng = random.Random(seed)
    phase = rng.uniform(0, 6.28)
    verts, uvs, faces = [], [], []
    for i in range(count + 1):
        t = i / count
        phi = 2 * math.pi * t
        th = colatitude + 0.05 * math.sin(phi * 3 + phase) + 0.025 * math.sin(phi * 7 + phase * 2)
        if pole < 0:
            th = math.pi - th
        normal = Vector((math.sin(th) * math.cos(phi), math.sin(th) * math.sin(phi), math.cos(th)))
        for r, v in ((1.0, 0.0), (1.0 + height, 1.0)):
            verts.append(tuple(normal * r))
            uvs.append((t, v))
    for i in range(count):
        a = 2 * i
        faces.append((a, a + 2, a + 3, a + 1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            layer.data[li].uv = uvs[mesh.loops[li].vertex_index]
    mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(oval_material(name, strength, rng.uniform(0, 10)))
    obj.visible_shadow = False
    return obj


# ---------------------------------------------------------------- scene

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "OPTIX"
        scene.cycles.device = "GPU"
    except Exception as error:  # no GPU: CPU is fine, only slower
        print("CPU RENDER", error)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 32
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.resolution_x = scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    # black for the camera, a faint blue night sky for the lighting
    w = bpy.data.worlds.new("space")
    try:
        w.use_nodes = True
    except AttributeError:
        pass
    n = Nodes(w.node_tree)
    bg = w.node_tree.nodes["Background"]
    camera_ray = n.new("ShaderNodeLightPath").outputs["Is Camera Ray"]
    n.feed(bg.inputs["Color"], n.mix(camera_ray, (0.012, 0.014, 0.03), (0.0, 0.0, 0.0)))
    bg.inputs["Strength"].default_value = 1.0
    scene.world = w
    cam = bpy.data.cameras.new("camera")
    cam.type = "ORTHO"
    cam.ortho_scale = ORTHO
    obj = bpy.data.objects.new("camera", cam)
    scene.collection.objects.link(obj)
    obj.location = (0, -10, 0)
    obj.rotation_euler = (math.radians(90), 0, 0)
    scene.camera = obj
    return scene


def sun(light, energy, colour):
    data = bpy.data.lights.new("sun", "SUN")
    data.energy = energy
    data.color = colour
    data.angle = math.radians(2.0)
    obj = bpy.data.objects.new("sun", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = (-light).to_track_quat("-Z", "Y").to_euler()


def sphere(radius, mat, parent, shadow=True):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=256, ring_count=128)
    ball = bpy.context.object
    ball.data.shade_smooth()
    ball.data.materials.append(mat)
    ball.parent = parent
    ball.visible_shadow = shadow
    return ball


def tilt(rotation):
    root = bpy.data.objects.new("tilt", None)
    bpy.context.scene.collection.objects.link(root)
    root.rotation_euler = tuple(math.radians(a) for a in rotation)
    return root


def build_waxo(light):
    sun(light, 4.2, (1.0, 0.93, 0.84))
    root = tilt((18, -8, 28))
    sphere(1.0, waxo_surface(light), root)
    sphere(1.007, waxo_clouds(light), root)
    return root


def build_magneta(light):
    sun(light, 4.8, (1.0, 0.95, 0.90))
    root = tilt((26, 6, -14))
    sphere(1.0, magneta_surface(light), root)
    ovals = ((1, 0.38, 0.13, 0.5), (1, 0.47, 0.09, 0.3), (1, 0.30, 0.07, 0.25),
             (-1, 0.38, 0.13, 0.5), (-1, 0.30, 0.08, 0.28))
    for k, (pole, colat, height, strength) in enumerate(ovals):
        polar_curtain(f"oval-{k}", pole, colat, height, strength, 7 + k).parent = root
    return root


def shoot(name, build, light):
    scene = reset()
    light = Vector(light).normalized()
    root = build(light)
    os.makedirs(RAW, exist_ok=True)
    scene.cycles.samples = SAMPLES
    scene.render.filepath = os.path.join(RAW, name + ".png")
    bpy.ops.render.render(write_still=True)
    with open(os.path.join(RAW, name + ".json"), "w") as f:
        pole = root.matrix_world.to_3x3() @ Vector((0, 0, 1))
        json.dump({"size": RES, "center": [RES / 2, RES / 2], "radius": RES / ORTHO,
                   "light": list(light), "pole": list(pole)}, f)


def job_icons():
    shoot("waxo", build_waxo, (-0.80, -0.42, 0.42))
    shoot("magneta", build_magneta, (0.80, -0.42, 0.42))


def job_pair():
    shoot("waxo-pair", build_waxo, (0.85, -0.05, 0.30))
    shoot("magneta-pair", build_magneta, (-0.85, -0.05, 0.30))


def main():
    jobs = {"icons": job_icons, "pair": job_pair}
    for job in JOBS:
        jobs[job]()
    print("RENDERED", ", ".join(JOBS))


main()
