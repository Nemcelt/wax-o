"""Renders the parts of the two shuttles' departure with Blender 5.2 (through
tools/make_shuttle.py): the ship without its launch pad, the pad without its
ship, the capsule coming down and its parachute.

Usage:
  blender --background --factory-startup --python tools/render_shuttle.py -- wax-o|magneta [--quick] [--only pad-front,...]

The models are those of tools/render_departure.py (Waxo) and
tools/render_magneta_field.py (Magneta), loaded without their final `main()`.
Raw renders: tools/build/raw/shuttle/<planet>/<part>.png, on canvases centred
like the entities (CANVAS in tools/make_shuttle.py).
"""

import math
import os
import random
import sys
import types

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept as c  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:]
PLANET = ARGS[0]
QUICK = "--quick" in ARGS
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None  # some shots, by name
RAW = os.path.join(HERE, "build", "raw", "shuttle", PLANET)
MAGNETA = PLANET == "magneta"
CANVAS = 14            # tiles; centred 1.5 tile north of the entity
CENTRE = (0, 1.5)


def load_without_main(filename, name):
    path = os.path.join(HERE, filename)
    with open(path, encoding="utf-8") as f:
        body, tail = f.read().rstrip().rsplit("\n", 1)
    assert tail.strip() == "main()", filename + " no longer ends with main()"
    ns = {"__file__": path, "__name__": name}
    exec(compile(body, path, "exec"), ns)
    return types.SimpleNamespace(**ns)


sys.argv = [sys.argv[0], "--"]
D = load_without_main("render_departure.py", "departure_lib")
F = load_without_main("render_magneta_field.py", "field_lib") if MAGNETA else None


def canopy():
    """The parachute over the capsule: twelve gores in two colours, open."""
    if MAGNETA:
        colours = (c.plain((0.10, 0.09, 0.13), 0.8, "gore-a"), c.plain((0.62, 0.30, 0.16), 0.7, "gore-b"))
        cord = c.plain((0.35, 0.33, 0.36), 0.8, "cord")
    else:
        colours = (c.plain((0.86, 0.78, 0.60), 0.8, "gore-a"), c.plain((0.80, 0.42, 0.09), 0.8, "gore-b"))
        cord = c.plain((0.45, 0.34, 0.20), 0.8, "cord")
    top, radius, height, gores = 5.0, 1.9, 1.15, 12
    for g in range(gores):
        bm = bmesh.new()
        rows = []
        for i in range(9):
            phi = 0.10 + (math.pi / 2 - 0.10) * i / 8
            row = []
            for j in range(7):
                s = j / 6
                a = 2 * math.pi * (g + s) / gores
                puff = 1 + 0.07 * math.sin(math.pi * s)   # each gore bulges between its cords
                r = radius * math.sin(phi) * puff
                hem = 0.10 * math.sin(math.pi * s) if i == 8 else 0
                row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), top - height + height * math.cos(phi) + hem)))
            rows.append(row)
        for i in range(8):
            for j in range(6):
                bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
        c.mesh_object("gore", bm, colours[g % 2])
        a = 2 * math.pi * g / gores
        D.rod((0.12 * math.cos(a), 0.12 * math.sin(a), 1.45),
              (radius * math.cos(a), radius * math.sin(a), top - height), 0.013, cord)


def column():
    """What the climbing shuttle hides behind it: a tall hull-wide column."""
    c.cylinder(0.5, 12.0, (0, 0, 0.36), c.plain((1, 1, 1), 1, "column"), segments=64).is_holdout = True


def rail_only():
    """The pad as it lights and shades its launch rail, but only the rail is seen."""
    pad()
    for obj in bpy.context.scene.objects:
        if obj not in F.RAIL:
            obj.visible_camera = False
    column()


def shot(name, build, shadow=False):
    """Colour pass of `build()`, and its shadow on the ground (own file)."""
    if ONLY and name not in ONLY:
        return
    scene = (F.B if MAGNETA else D).fresh()  # each library also forgets its own materials
    build()
    meshes = [o for o in scene.objects if o.type in ("MESH", "CURVE", "META")]
    ground = None
    if shadow:
        me = bpy.data.meshes.new("ground")
        me.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)])
        ground = c.link(bpy.data.objects.new("ground", me))
        ground.is_shadow_catcher = True
        ground.hide_render = True
    c.world(False)
    c.sun(3.2, (0.7, -0.25, -0.7), (1.0, 0.92, 0.82))
    c.stretch_all()
    c.SCALE = 1.0
    c.factorio_camera(CANVAS, (CANVAS * 64,) * 2, centre=CENTRE)
    n = 32 if QUICK else 128
    D.render(os.path.join(RAW, name + ".png"), n)
    if shadow:
        ground.hide_render = False
        for obj in meshes:
            obj.visible_camera = False
        D.render(os.path.join(RAW, name + "-shadow.png"), n // 2)


rng = random.Random(2)
pad = (lambda: F.magneta_pad(random.Random(2))) if MAGNETA else (lambda: D.launch_pad(random.Random(2)))
shot("ship", F.magneta_ship if MAGNETA else D.ship, shadow=True)
shot("pad", pad, shadow=True)
if MAGNETA:
    shot("pad-front", rail_only)
    shot("capsule", lambda: D.capsule(random.Random(4), magneta=True), shadow=True)
    if not ONLY:
        D.icon("magneta-shuttle-capsule", lambda: D.capsule(random.Random(4), magneta=True))
shot("capsule-down", lambda: D.capsule(random.Random(4), magneta=MAGNETA, landed=False))
shot("parachute", canopy)
print("RENDERED", PLANET)
