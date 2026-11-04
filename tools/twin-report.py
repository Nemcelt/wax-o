"""Pacing report for the twin planets Waxo and Magneta (docs/MAGNETA.md).

Reads the prototype dump of the last load test (.test/data-raw-dump.json,
written by tools/test-load.ps1) and, for each planet, walks act I up to each
Duo milestone and act III up to each gate. For every step it counts:

  * trigger technologies (and what their craft/build triggers cost),
  * lab research: packs x count, lab seconds, raw cost and crafting seconds of
    the packs each planet makes,
  * setup: one of each building unlocked in the step that the planet places,
  * shipments through the Relay (Waxo <-> Magneta) and what they cost the
    planet that makes them.

Costs use the recipes the planet can actually run: surface conditions of
recipes and machines (duo-stars-world-<planet> and the others), the planet's
resources (autoplace entities, rocks, plants, tile fluids), and only the
recipes unlocked by the step. Raw units: an item counts 1, a fluid 1/10.
Crafting seconds are recipe seconds at speed 1.

Usage: python tools/twin-report.py [--dump PATH] [--as-dumped]
  --as-dumped  use the prerequisites exactly as dumped (by default, missing
               prerequisites that the Lua source lists are put back, see the
               "Prerequisites lost" section of the report)
Outputs: tools/build/twin-report.md and tools/build/twin-report.html
"""
import argparse
import glob
import html
import json
import math
import os
import re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
DUMP = os.path.join(ROOT, ".test", "data-raw-dump.json")
OUT = os.path.join(HERE, "build")

PLANETS = {"waxo": "wax-o", "magneta": "magneta"}
LABEL = {"waxo": "Waxo", "magneta": "Magneta"}
OTHER = {"waxo": "magneta", "magneta": "waxo"}

ACT_I = [("wax-o-twin-first-contact", "Premier contact"),
         ("wax-o-twin-exchange", "Échange régulier"),
         ("wax-o-twin-noble-recipes", "Recettes nobles"),
         ("wax-o-twin-departure", "Grand départ")]
GATES = {"waxo": "wax-o-lost-wax-casting", "magneta": "magneta-field-mastery"}
KEYS = {"waxo": "wax-o-titanium-casting", "magneta": "magneta-precision-inductor"}

# What each planet sends the other through the Relay (docs/MAGNETA.md). A
# receiving planet always takes these from its twin once the twin can make them.
EXPORTS = {
    "waxo": {"wax-o-cotton-thread", "wax-o-paraffin-paper", "wax-o-wax-cartridge", "wax-o-wax-grease",
             "wax-o-shuttle-fuel", "wax-o-microcrystalline-wax"},
    "magneta": {"magneta-electric-motor", "magneta-ferrite-magnet", "magneta-thermostat", "magneta-coil",
                "magneta-capacitor", "magneta-compass", "magneta-pure-titanium"},
}
# Science packs and who makes them; red is made by the owner of the research.
PACK_HOME = {"wax-o-candle-pack": "waxo", "wax-o-workshop-pack": "waxo", "wax-o-chandler-pack": "waxo",
             "magneta-compass-pack": "magneta", "magneta-levitation-pack": "magneta"}
RED = "automation-science-pack"
FREE = {"water", "steam"}
LOCAL_PREFIXES = ("wax-o-", "magneta-", "duo-stars-wax-o-", "duo-stars-magneta-")
GAP = 0.30


def owner(tech):
    if tech.startswith("wax-o-twin-"):
        return "twin"
    if tech.startswith("wax-o-"):
        return "waxo"
    if tech.startswith("magneta-"):
        return "magneta"
    return "shared"


def as_list(value):
    return list(value) if isinstance(value, list) else []


def amount(result):
    if "amount" in result:
        value = result["amount"]
    else:
        value = (result.get("amount_min", 0) + result.get("amount_max", 0)) / 2
    return value * result.get("probability", 1) * result.get("independent_probability", 1)


def unit(name, data):
    return 0.1 if name in data["fluid"] else 1.0


# ------------------------------------------------------------------ prerequisites lost
def source_prerequisites():
    """Literal prerequisite lists of the Lua source, by technology name."""
    found = {}
    for path in glob.glob(os.path.join(ROOT, "prototypes", "*.lua")):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for match in re.finditer(r"prerequisites\s*=\s*\{([^}]*)\}", text):
            names = re.findall(r'"([^"]+)"', match.group(1))
            if not names:
                continue
            before = text[max(0, match.start() - 400):match.start()]
            cut = max(before.rfind("tech{"), before.rfind("tech {"), before.rfind("type = \"technology\""))
            if cut >= 0:
                before = before[cut:]
            tech = re.findall(r'name\s*=\s*"([^"]+)"', before)
            if tech:
                found.setdefault(tech[-1], names)
    return found


def repair_prerequisites(data):
    techs = data["technology"]
    lost = []
    for name, wanted in source_prerequisites().items():
        if name not in techs:
            continue
        have = as_list(techs[name].get("prerequisites"))
        missing = [p for p in wanted if p in techs and p not in have]
        if missing:
            lost.append((name, have, missing))
    return lost


# ------------------------------------------------------------------ world model
class World:
    def __init__(self, data, lost, repair):
        self.data = data
        self.tech = data["technology"]
        self.prereq = {n: as_list(t.get("prerequisites")) for n, t in self.tech.items()}
        if repair:
            for name, _, missing in lost:
                self.prereq[name] = self.prereq[name] + missing
        self.props = {p: self.surface(PLANETS[p]) for p in PLANETS}
        self.machines = defaultdict(list)
        for typ in ("assembling-machine", "furnace", "rocket-silo", "character"):
            for name, proto in data.get(typ, {}).items():
                for cat in proto.get("crafting_categories", []):
                    self.machines[cat].append(proto)
        self.items = {}
        for typ, protos in data.items():
            if isinstance(protos, dict):
                for name, proto in protos.items():
                    if isinstance(proto, dict) and "stack_size" in proto:
                        self.items.setdefault(name, proto)
        self.entities = {}
        for typ, protos in data.items():
            if isinstance(protos, dict) and typ not in ("item", "recipe", "technology", "fluid"):
                for name, proto in protos.items():
                    if isinstance(proto, dict) and ("collision_box" in proto or "minable" in proto):
                        self.entities.setdefault(name, proto)
        self.raw = {p: self.resources(PLANETS[p]) for p in PLANETS}
        self.recipes = {}
        for name, r in data["recipe"].items():
            if name.endswith("-recycling") or r.get("parameter") or r.get("hidden"):
                continue
            if not r.get("results"):
                continue
            self.recipes[name] = r
        self.unlocked_by = {}
        for tname, t in self.tech.items():
            for e in t.get("effects", []):
                if e.get("type") == "unlock-recipe":
                    self.unlocked_by.setdefault(e["recipe"], tname)
        self.always = {n for n, r in self.recipes.items() if r.get("enabled", True) is not False}
        self.assumed, self.assumed_why = set(), {}
        self.static_ok = {p: {n for n, r in self.recipes.items() if self.recipe_ok(r, p)} for p in PLANETS}

    def surface(self, planet):
        props = {n: sp.get("default_value", 0) for n, sp in self.data["surface-property"].items()}
        props.update(self.data["planet"][planet].get("surface_properties", {}))
        return props

    def cond_ok(self, conds, planet):
        props = self.props[planet]
        for c in conds or []:
            v = props.get(c["property"], 0)
            if "min" in c and v < c["min"]:
                return False
            if "max" in c and v > c["max"]:
                return False
        return True

    def resources(self, planet):
        raw = set()
        auto = self.data["planet"][planet]["map_gen_settings"].get("autoplace_settings", {})
        for name in auto.get("entity", {}).get("settings", {}):
            proto = self.entities.get(name)
            if not proto:
                continue
            minable = proto.get("minable", {})
            if "result" in minable:
                raw.add(minable["result"])
            for res in minable.get("results", []):
                raw.add(res["name"])
            if minable.get("required_fluid"):
                raw.add(minable["required_fluid"])
        for name in auto.get("tile", {}).get("settings", {}):
            fluid = self.data["tile"].get(name, {}).get("fluid")
            if fluid:
                raw.add(fluid)
        return raw

    def recipe_ok(self, r, planet):
        if not self.cond_ok(r.get("surface_conditions"), planet):
            return False
        cats = r.get("categories") or [r.get("category", "crafting")]
        for cat in cats:
            for m in self.machines.get(cat, []):
                if self.cond_ok(m.get("surface_conditions"), planet):
                    return True
        return False

    def closure(self, roots, stop=lambda n: False):
        seen, todo = set(), list(roots)
        while todo:
            n = todo.pop()
            if n in seen or n not in self.tech:
                continue
            seen.add(n)
            if stop(n) and n not in roots:
                continue
            todo.extend(self.prereq.get(n, []))
        return seen

    def place_owner(self, item, planet):
        """Does this planet place this building? (name prefix, then surface conditions)"""
        proto = self.items.get(item)
        if not proto or not proto.get("place_result"):
            return False
        ent = proto["place_result"]
        e = self.entities.get(ent)
        if e and not self.cond_ok(e.get("surface_conditions"), planet):
            return False
        if ent.startswith("wax-o-twin-"):
            return False
        if ent.startswith("wax-o-") or ent.startswith("duo-stars-wax-o-"):
            return planet == "waxo"
        if ent.startswith("magneta-") or ent.startswith("duo-stars-magneta-"):
            return planet == "magneta"
        return True


def net_results(r):
    out = defaultdict(float)
    for res in r["results"]:
        out[res["name"]] += amount(res)
    for ing in r.get("ingredients", []):
        if ing["name"] in out:
            out[ing["name"]] -= ing["amount"]
    return out


def net_ingredients(r):
    made = defaultdict(float)
    for res in r["results"]:
        made[res["name"]] += amount(res)
    out = []
    for ing in r.get("ingredients", []):
        need = ing["amount"] - made.get(ing["name"], 0)
        if need > 1e-9:
            out.append((ing["name"], need))
    return out


def main_products(r):
    if r.get("main_product"):
        return {r["main_product"]}
    if len(r["results"]) == 1:
        return {r["results"][0]["name"]}
    return set()


class Step:
    """Recipes unlocked at one step, what each planet can make, and the bill."""

    def __init__(self, world, techs, brought=False):
        self.w = world
        self.raw = {p: set(world.raw[p]) for p in PLANETS}
        self.brought = set()
        self.unlocked = set(world.always) | world.assumed
        for t in techs:
            for e in world.tech[t].get("effects", []):
                if e.get("type") == "unlock-recipe":
                    self.unlocked.add(e["recipe"])
        self.producers = {p: defaultdict(list) for p in PLANETS}
        for p in PLANETS:
            for name in self.unlocked & world.static_ok[p]:
                r = world.recipes[name]
                mains = main_products(r)
                for item, value in net_results(r).items():
                    if value > 1e-9:
                        self.producers[p][item].append((name, item in mains or not mains))
        self.local = {p: self.reach(p, imports=False) for p in PLANETS}
        self.avail = self.joint_reach()
        if brought:
            # act III: what neither planet makes comes from Nauvis and the Duo
            # worlds (circuits, titanium...); counted apart, not as raw
            seen = self.avail["waxo"] | self.avail["magneta"]
            self.brought = {i for i in world.items if i not in seen and not i.startswith(LOCAL_PREFIXES)}
            for p in PLANETS:
                self.raw[p] |= self.brought
            self.local = {p: self.reach(p, imports=False) for p in PLANETS}
            self.avail = self.joint_reach()
        self.memo = {}
        self.bill = {p: defaultdict(lambda: {"raw": defaultdict(float), "secs": 0.0}) for p in PLANETS}
        self.ships = {p: defaultdict(float) for p in PLANETS}   # sent from p to its twin
        self.substitutes = set()

    def reach(self, planet, imports, extra=frozenset()):
        avail = set(self.raw[planet]) | set(extra) | FREE
        changed = True
        while changed:
            changed = False
            for item, recipes in self.producers[planet].items():
                if item in avail:
                    continue
                for name, _ in recipes:
                    if all(i in avail for i, _ in net_ingredients(self.w.recipes[name])):
                        avail.add(item)
                        changed = True
                        break
        return avail

    def joint_reach(self):
        avail = {p: self.local[p] for p in PLANETS}
        for _ in range(6):
            new = {}
            for p in PLANETS:
                q = OTHER[p]
                given = {i for i in EXPORTS[q] if i in avail[q]} | {i for i, h in PACK_HOME.items() if h == q and i in avail[q]}
                new[p] = self.reach(p, True, given)
            if new == avail:
                break
            avail = new
        return avail

    def imported(self, planet, item):
        q = OTHER[planet]
        return (item in EXPORTS[q] or PACK_HOME.get(item) == q) and item in self.avail[q]

    def candidates(self, planet, item):
        recipes = self.producers[planet].get(item, [])
        main = [n for n, is_main in recipes if is_main] or [n for n, _ in recipes]
        normal = [n for n in main if not n.endswith("-local")]
        return normal or main

    def estimate(self, planet, item, stack=()):
        """Total raw units (both planets) to make one item on this planet."""
        key = (planet, item)
        if key in self.memo:
            return self.memo[key]
        if item in FREE:
            return 0.0
        if self.imported(planet, item):
            if (OTHER[planet], item) in stack:
                return math.inf
            return self.estimate(OTHER[planet], item, stack + (key,))
        if item in self.raw[planet]:
            return unit(item, self.w.data)
        if key in stack:
            return math.inf
        best = math.inf
        for name in self.candidates(planet, item):
            r = self.w.recipes[name]
            if not all(i in self.avail[planet] for i, _ in net_ingredients(r)):
                continue
            made = net_results(r)[item]
            total = sum(self.estimate(planet, i, stack + (key,)) * n for i, n in net_ingredients(r)) / made
            best = min(best, total)
        if not stack:
            self.memo[key] = best
        return best

    def choose(self, planet, item):
        best, choice = math.inf, None
        for name in self.candidates(planet, item):
            r = self.w.recipes[name]
            if not all(i in self.avail[planet] for i, _ in net_ingredients(r)):
                continue
            made = net_results(r)[item]
            total = sum(self.estimate(planet, i, ((planet, item),)) * n for i, n in net_ingredients(r)) / made
            if total < best - 1e-9 or (abs(total - best) < 1e-9 and name == item):
                best, choice = total, name
        return choice

    def produce(self, planet, item, qty, bucket, depth=0):
        """Charge `qty` of `item` made on `planet` to bill[planet][bucket]."""
        if item in FREE or qty <= 0:
            return
        if self.imported(planet, item):
            q = OTHER[planet]
            self.ships[q][item] += qty
            self.produce(q, item, qty, "export", depth + 1)
            return
        entry = self.bill[planet][bucket]
        if item in self.brought:
            entry["raw"]["nauvis:" + item] += qty
            return
        if item in self.raw[planet] or depth > 40:
            entry["raw"][item] += qty * unit(item, self.w.data)
            return
        name = self.choose(planet, item)
        if not name:
            entry["raw"]["?" + item] += qty * unit(item, self.w.data)
            return
        if name.endswith("-local"):
            self.substitutes.add((planet, name))
        r = self.w.recipes[name]
        runs = qty / net_results(r)[item]
        entry["secs"] += runs * r.get("energy_required", 0.5)
        for ing, n in net_ingredients(r):
            self.produce(planet, ing, runs * n, bucket, depth + 1)

    def unit_cost(self, planet, item):
        """Raw units and crafting seconds of one item on its own (no bill change)."""
        saved = (self.bill, self.ships, set(self.substitutes))
        self.bill = {p: defaultdict(lambda: {"raw": defaultdict(float), "secs": 0.0}) for p in PLANETS}
        self.ships = {p: defaultdict(float) for p in PLANETS}
        self.produce(planet, item, 1, "unit")
        raw = sum(sum(b["raw"].values()) for p in PLANETS for b in self.bill[p].values())
        secs = sum(b["secs"] for p in PLANETS for b in self.bill[p].values())
        self.bill, self.ships, self.substitutes = saved
        return raw, secs


# ------------------------------------------------------------------ analysis
def planet_tech(name):
    return owner(name) in ("waxo", "magneta", "twin")


def implicit(world, techs, scope, brought=False):
    """Planet techs the step needs although no prerequisite names them: a recipe
    unlocked in `scope` uses an ingredient nobody can make yet, and only a
    planet tech outside `techs` unlocks a producer of it."""
    techs = set(techs)
    added = {}
    for _ in range(10):
        step = Step(world, techs, brought)
        grow, assumed_new = {}, False
        for t in sorted(scope | set(added)):
            for e in world.tech[t].get("effects", []):
                r = world.recipes.get(e.get("recipe", ""))
                if not r or e["recipe"].endswith("-local"):
                    continue
                for ing, _ in net_ingredients(r):
                    if any(ing in step.avail[p] for p in PLANETS):
                        continue
                    options = []
                    for name, rr in world.recipes.items():
                        if name.endswith("-local") or net_results(rr).get(ing, 0) <= 0:
                            continue
                        src = world.unlocked_by.get(name)
                        if src and planet_tech(src) and src not in techs:
                            extra = world.closure([src]) - techs
                            if all(planet_tech(x) for x in extra):
                                options.append((len(extra), src, extra))
                    if options:
                        _, src, extra = min(options)
                        grow.setdefault(src, (t, ing, extra))
                    elif not brought:
                        # only a Nauvis/Duo tech unlocks it: assume the recipe, report it
                        for name, rr in world.recipes.items():
                            src = world.unlocked_by.get(name)
                            if (not name.endswith("-local") and net_results(rr).get(ing, 0) > 0 and src
                                    and not planet_tech(src) and src not in techs
                                    and any(name in world.static_ok[p] for p in PLANETS)
                                    and all(any(i in step.avail[p] for p in PLANETS) for i, _ in net_ingredients(rr))):
                                world.assumed.add(name)
                                world.assumed_why.setdefault(name, (t, ing, src))
                                assumed_new = True
        if not grow and not assumed_new:
            break
        for src, (t, ing, extra) in grow.items():
            added[src] = (t, ing)
            techs |= extra
    return techs, added


def analyse(world):
    rows = []
    done = set()
    act1_all = set()
    for tech, label in ACT_I:
        closure = world.closure([tech]) | done
        scope = {t for t in closure - done if planet_tech(t)}
        closure, added = implicit(world, closure, scope)
        new = sorted(closure - done)
        done |= closure
        row = measure(world, Step(world, done), tech, label, "I", new)
        row["implicit"] = added
        rows.append(row)
    act1_all = set(done)
    # act III: both gates in one step; stop at Duo's tree (made on Nauvis)
    roots = list(GATES.values())
    stop = lambda n: owner(n) == "shared"
    closure = world.closure(roots, stop)
    everything = world.closure(roots) | act1_all
    scope = {t for t in closure - act1_all if planet_tech(t)}
    everything, added = implicit(world, everything, scope, brought=True)
    new = sorted(t for t in (closure | set(added)) - act1_all if planet_tech(t))
    row = measure(world, Step(world, everything, brought=True), "+".join(roots), "Verrous de l'acte III", "III", new)
    row["implicit"] = added
    rows.append(row)
    act3 = set(new)
    off = {p: [] for p in PLANETS}
    for t, proto in world.tech.items():
        own = owner(t)
        if own not in PLANETS or t in act1_all or t in act3 or not proto.get("unit"):
            continue
        u = proto["unit"]
        packs = {i[0] for i in u["ingredients"]}
        if packs - {RED} - set(PACK_HOME):
            continue
        off[own].append((t, (u.get("count") or 0) * u["time"]))
    return rows, off


def measure(world, step, tech, label, act, new):
    res = {"tech": tech, "label": label, "act": act, "techs": new,
           "planet": {p: {"triggers": [], "lab_techs": [], "packs": defaultdict(float), "lab_s": 0.0,
                          "setup": [], "blocked": []} for p in PLANETS},
           "pack_ship": defaultdict(float)}
    share = {"waxo": {"waxo": 1, "magneta": 0}, "magneta": {"waxo": 0, "magneta": 1},
             "shared": {"waxo": 0.5, "magneta": 0.5}, "twin": {"waxo": 0.5, "magneta": 0.5}}
    for t in new:
        proto = world.tech[t]
        own = owner(t)
        trig = proto.get("research_trigger")
        u = proto.get("unit")
        if trig:
            for p in PLANETS:
                f = share[own][p]
                if not f:
                    continue
                res["planet"][p]["triggers"].append((t, f))
                if trig["type"] == "craft-item":
                    step.produce(p, trig["item"], trig.get("count", 1) * f, "trigger")
                elif trig["type"] == "build-entity":
                    ent = trig["entity"]
                    ent = ent if isinstance(ent, str) else ent.get("name")
                    item = next((i for i, pr in world.items.items() if pr.get("place_result") == ent), ent)
                    step.produce(p, item, f, "trigger")
        elif u:
            count = u.get("count") or 0
            for p in PLANETS:
                f = share[own][p]
                if f:
                    res["planet"][p]["lab_techs"].append((t, f))
                    res["planet"][p]["lab_s"] += count * u["time"] * f
            for pack, n in u["ingredients"]:
                home = PACK_HOME.get(pack)
                if pack == RED:
                    for p in PLANETS:
                        if share[own][p]:
                            res["planet"][p]["packs"][pack] += count * n * share[own][p]
                            step.produce(p, pack, count * n * share[own][p], "lab")
                elif home:
                    res["planet"][home]["packs"][pack] += count * n
                    step.produce(home, pack, count * n, "lab")
                    if own in ("twin", "shared"):
                        # labs on both planets: half of each twin pack crosses the Relay
                        res["pack_ship"][(home, pack)] += count * n / 2
                else:
                    for p in PLANETS:
                        if share[own][p]:
                            res["planet"][p]["packs"][pack] += count * n * share[own][p]
        # setup: one of each building unlocked here, for the planet that places it
        for e in proto.get("effects", []):
            if e.get("type") != "unlock-recipe" or e["recipe"] not in world.recipes:
                continue
            if e["recipe"].endswith("-local"):
                continue
            r = world.recipes[e["recipe"]]
            for item in main_products(r):
                for p in PLANETS:
                    if not (world.place_owner(item, p) and e["recipe"] in world.static_ok[p]):
                        continue
                    missing = [i for i, _ in net_ingredients(r) if i not in step.avail[p]]
                    if item in res["planet"][p]["setup"]:
                        continue
                    if missing:
                        if item not in step.avail[p]:
                            res["planet"][p]["blocked"].append((item, missing))
                    else:
                        res["planet"][p]["setup"].append(item)
                        step.produce(p, item, 1, "setup")
    if act == "III":
        for p in PLANETS:
            if KEYS[p] in step.avail[p]:
                step.produce(p, KEYS[p], 2, "key")
    res["bill"] = {p: {b: {"raw": sum(n for k, n in v["raw"].items() if not k.startswith("nauvis:")),
                           "nauvis": sum(n for k, n in v["raw"].items() if k.startswith("nauvis:")),
                           "secs": v["secs"], "detail": dict(v["raw"])}
                       for b, v in step.bill[p].items()} for p in PLANETS}
    res["ships"] = {p: dict(step.ships[p]) for p in PLANETS}
    for (home, pack), n in res["pack_ship"].items():
        res["ships"][home][pack] = res["ships"][home].get(pack, 0) + n
    res["substitutes"] = sorted(step.substitutes)
    res["pack_cost"] = {}
    for p in PLANETS:
        for pack in list(res["planet"][p]["packs"]):
            if pack in step.avail[p] and (pack == RED or PACK_HOME.get(pack) == p):
                res["pack_cost"][(p, pack)] = step.unit_cost(p, pack)
    res["leaks"] = []
    for q in PLANETS:
        p = OTHER[q]
        for item in sorted(EXPORTS[q]):
            if item in step.local[p] and item not in step.raw[p]:
                via = [n for n, _ in step.producers[p].get(item, []) if not n.endswith("-local")
                       and all(i in step.local[p] for i, _ in net_ingredients(world.recipes[n]))]
                if via:
                    res["leaks"].append((p, item, via))
    return res


def totals(row, p):
    b = row["bill"][p]
    raw = sum(v["raw"] for v in b.values())
    secs = sum(v["secs"] for v in b.values())
    return raw, secs


def gap(a, b):
    lo, hi = min(a, b), max(a, b)
    if hi <= 0:
        return 0.0
    if lo <= 0:
        return math.inf
    return hi / lo - 1


def fmt(x, digits=0):
    if x == math.inf:
        return "∞"
    if abs(x) >= 10000:
        return f"{x/1000:.1f} k".replace(".", ",")
    s = f"{x:,.{digits}f}".replace(",", " ")
    return s.replace(".", ",")


def pct(x):
    return "∞" if x == math.inf else f"{x*100:.0f} %"


METRICS = ["Recherches à déclencheur", "Recherches de labo", "Secondes de labo", "Packs (brut)",
           "Mise en place (brut)", "Envois (brut)", "Total brut", "Total secondes d'artisanat",
           "Apporté de Nauvis (objets)"]
FLAGGED = {"Secondes de labo", "Total brut", "Total secondes d'artisanat"}
STEP = {"lab": "les packs", "setup": "la mise en place", "export": "les envois à l'autre",
        "trigger": "les déclencheurs", "key": "les clés"}


def metrics(row):
    m = {}
    for p in PLANETS:
        pl = row["planet"][p]
        b = row["bill"][p]
        raw, secs = totals(row, p)

        def get(k):
            return b.get(k, {}).get("raw", 0)
        m[p] = dict(zip(METRICS, [
            sum(f for _, f in pl["triggers"]), sum(f for _, f in pl["lab_techs"]), pl["lab_s"],
            get("lab"), get("setup") + get("trigger") + get("key"), get("export"), raw, secs,
            sum(v.get("nauvis", 0) for v in b.values())]))
    return m


def cumulative(rows):
    m = {p: {k: 0.0 for k in METRICS} for p in PLANETS}
    ships = {p: defaultdict(float) for p in PLANETS}
    for row in rows:
        mm = metrics(row)
        for p in PLANETS:
            for k in METRICS:
                m[p][k] += mm[p][k]
            for item, n in row["ships"][p].items():
                ships[p][item] += n
    return m, ships


def suggestions(world, row, m):
    out = []
    for key in ("Secondes de labo", "Total brut", "Total secondes d'artisanat"):
        w, g = m["waxo"][key], m["magneta"][key]
        x = gap(w, g)
        if x <= GAP:
            continue
        heavy = "waxo" if w > g else "magneta"
        light = OTHER[heavy]
        diff = (m[heavy][key] - m[light][key]) / 2
        if key == "Secondes de labo":
            techs = [(world.tech[t]["unit"]["count"] * world.tech[t]["unit"]["time"], t)
                     for t, f in row["planet"][heavy]["lab_techs"] if f == 1]
            if techs:
                cost, t = max(techs)
                u = world.tech[t]["unit"]
                new = max(10, round((u["count"] - diff / u["time"]) / 5) * 5)
                out.append(f"{LABEL[heavy]} a {pct(x)} de labo de plus : passer `{t}` de {u['count']} à {new}, "
                           f"ou ajouter ~{fmt(diff)} s de labo côté {LABEL[light]}.")
            continue
        b = row["bill"][heavy]
        bucket = max(b, key=lambda k: b[k]["raw"] if key == "Total brut" else b[k]["secs"])
        top = sorted(b[bucket]["detail"].items(), key=lambda kv: -kv[1])[:2]
        tops = ", ".join(f"`{k}` {fmt(v)}" for k, v in top)
        hint = ""
        if bucket == "export" and heavy == "magneta":
            hint = " C'est le surplus voulu de Magneta (difficulté asymétrique)."
        elif bucket == "lab":
            hint = " Suit l'écart de labo : corriger les nombres de recherches d'abord."
        elif bucket == "setup":
            items = sorted(set(row["planet"][heavy]["setup"]))
            hint = f" Bâtiments en cause : {', '.join('`' + i + '`' for i in items[:6])}."
        out.append(f"{LABEL[heavy]} : {key.lower()} {pct(x)} au-dessus, surtout dans {STEP[bucket]} ({tops}).{hint}")
    return out


def table(L, m):
    L.append("| Mesure | Waxo | Magneta | Écart |")
    L.append("| --- | ---: | ---: | ---: |")
    for key in METRICS:
        w, g = m["waxo"][key], m["magneta"][key]
        x = gap(w, g)
        flag = " ⚠" if x > GAP and key in FLAGGED else ""
        digits = 1 if any(v and v < 10 and v != int(v) for v in (w, g)) else 0
        L.append(f"| {key} | {fmt(w, digits)} | {fmt(g, digits)} | {pct(x)}{flag} |")
    L.append("")


def ships_line(ships):
    return ", ".join(f"`{k}` ×{fmt(v, 1 if v < 10 and v != int(v) else 0)}"
                     for k, v in sorted(ships.items(), key=lambda kv: -kv[1]))


# ------------------------------------------------------------------ output
INTRO = ("Généré par `python tools/twin-report.py` depuis `.test/data-raw-dump.json`. "
         "Unités brutes : un objet = 1, un fluide = 1/10. Secondes d'artisanat à vitesse 1. "
         "Recherches communes (Duo, vanilla) et jalons du duo : coût partagé moitié-moitié ; "
         "packs bougie/atelier/cirière faits sur Waxo, boussole/lévitation sur Magneta, rouge par le propriétaire "
         "de la recherche (la moitié des packs d'un jalon passe par le Relais, pour les labos de l'autre). "
         "Mise en place : un exemplaire de chaque bâtiment débloqué à l'étape, posé par la planète qui l'utilise. "
         "Envois : ce qu'une planète fabrique pour l'autre (pièces d'échange, packs). "
         "Packs de Nauvis (vert, bleu, espace) comptés en secondes de labo, pas en brut.")


def write_md(world, rows, off, lost, repaired, dumped, path):
    L = ["# Rythme des deux planètes (twin-report)", "", INTRO, ""]
    cm, cships = cumulative([r for r in rows if r["act"] == "I"])
    L += ["## Acte I en entier (départ → Grand départ)", ""]
    table(L, cm)
    for p in PLANETS:
        L += [f"**{LABEL[p]} → {LABEL[OTHER[p]]}** ({len(cships[p])} sortes) : {ships_line(cships[p])}.", ""]
    for p in PLANETS:
        if off[p]:
            total = sum(c for _, c in off[p])
            L += [f"Hors chemin ({LABEL[p]}, aucune étape ne les demande) : "
                  + ", ".join(f"`{t}` {fmt(c)} s" for t, c in sorted(off[p])) + f" — {fmt(total)} s de labo.", ""]
    if lost:
        L += ["## Prérequis perdus" + (" (remis pour ce rapport)" if repaired else " (rapport fait sans eux)"), "",
              "Le source les liste, mais le filtre `if data.raw.technology[name]` des fonctions `tech` tourne avant le "
              "`data:extend` du même lot : un prérequis défini dans le même lot disparaît.", "",
              "| Recherche | Prérequis dans le dump | Perdus |", "| --- | --- | --- |"]
        for name, have, missing in sorted(lost):
            L.append(f"| `{name}` | {', '.join(have) or '—'} | {', '.join(missing)} |")
        L.append("")
        if dumped:
            dm, _ = cumulative([r for r in dumped if r["act"] == "I"])
            L += [f"Effet sur l'acte I : secondes de labo de Waxo {fmt(dm['waxo']['Secondes de labo'])} tel que chargé, "
                  f"{fmt(cm['waxo']['Secondes de labo'])} avec les prérequis remis ; "
                  f"brut total de Waxo {fmt(dm['waxo']['Total brut'])} → {fmt(cm['waxo']['Total brut'])}.", ""]
    if world.assumed_why:
        L += ["## Recettes bloquées derrière Nauvis (supposées débloquées ici)", "",
              "Une recette d'une planète a besoin d'un objet que seule une recherche de Nauvis/Duo débloque. "
              "Le rapport fait comme si la recette était là ; dans le jeu, la chaîne est bloquée.", ""]
        for name, (t, ing, src) in sorted(world.assumed_why.items()):
            L.append(f"- `{ing}` (recette `{name}`, débloquée par `{src}`) : demandé par `{t}`.")
        L.append("")
    L += ["## Étape par étape", ""]
    for row in rows:
        m = metrics(row)
        L += [f"### Acte {row['act']} — {row['label']} (`{row['tech']}`)", ""]
        table(L, m)
        packs = []
        for p in PLANETS:
            pp = row["planet"][p]["packs"]
            if pp:
                packs.append(f"{LABEL[p]} : " + ", ".join(f"{k} ×{fmt(v)}" for k, v in sorted(pp.items())))
        if packs:
            L += ["Packs : " + " ; ".join(packs) + ".", ""]
        for p in PLANETS:
            if row["ships"][p]:
                L += [f"**{LABEL[p]} → {LABEL[OTHER[p]]}** ({len(row['ships'][p])} sortes) : {ships_line(row['ships'][p])}.", ""]
        trig = {p: [t for t, _ in row["planet"][p]["triggers"]] for p in PLANETS}
        if any(trig.values()):
            L += ["Déclencheurs : " + " ; ".join(f"{LABEL[p]} {', '.join(trig[p]) or '—'}" for p in PLANETS) + ".", ""]
        if row.get("implicit"):
            L += ["Prérequis implicites (une recette de l'étape en a besoin, aucun prérequis ne les nomme) : "
                  + ", ".join(f"`{src}` (pour `{ing}`, dans `{t}`)" for src, (t, ing) in sorted(row["implicit"].items()))
                  + ".", ""]
        for p in PLANETS:
            if row["planet"][p]["blocked"]:
                L += [f"Bâtiments de {LABEL[p]} pas encore faisables : "
                      + ", ".join(f"`{i}` (manque {', '.join(miss)})" for i, miss in row["planet"][p]["blocked"]) + ".", ""]
        if row["substitutes"]:
            L += ["Substituts locaux utilisés (l'autre ne sait pas encore faire la pièce) : "
                  + ", ".join(f"{LABEL[p]} `{n}`" for p, n in row["substitutes"]) + ".", ""]
        sug = suggestions(world, row, m)
        L += [f"- ⚠ {s}" for s in sug] + ([""] if sug else [])
    L += ["## Coût d'un pack", "", "| Pack | Planète | Brut | Secondes |", "| --- | --- | ---: | ---: |"]
    seen = {}
    for row in rows:
        for (p, pack), (raw, secs) in row["pack_cost"].items():
            seen.setdefault((pack, p), (raw, secs, row["label"]))
    for (pack, p), (raw, secs, label) in sorted(seen.items()):
        L.append(f"| `{pack}` | {LABEL[p]} (dès {label}) | {fmt(raw, 1)} | {fmt(secs, 1)} |")
    L.append("")
    leaks = {}
    for row in rows:
        for p, item, via in row["leaks"]:
            leaks.setdefault((p, item), (via, row["label"]))
    if leaks:
        L += ["## Pièces d'échange qu'on peut faire chez soi", "",
              "Pièces censées venir de l'autre planète, mais faisables sur place avec les recettes du dump "
              "(les machines et recettes de Magneta n'ont pas de condition de surface).", ""]
        for (p, item), (via, label) in sorted(leaks.items()):
            L.append(f"- {LABEL[p]} peut faire `{item}` dès {label} : {', '.join('`' + v + '`' for v in via)}.")
        L.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


CSS = """
:root{--bg:#fbf8f3;--fg:#2a2522;--muted:#7a6f66;--waxo:#d98b2b;--magneta:#7a4fd6;--line:#e6ddd2;--warn:#c0392b}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#1c1a19;--fg:#eee6dc;--muted:#a59a8f;--line:#3a3532;--waxo:#f0a648;--magneta:#a785ff;--warn:#ff7b6b}}
:root[data-theme="dark"]{--bg:#1c1a19;--fg:#eee6dc;--muted:#a59a8f;--line:#3a3532;--waxo:#f0a648;--magneta:#a785ff;--warn:#ff7b6b}
body{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif;margin:0 auto;padding:24px 16px;max-width:980px}
h1{font-size:1.5em}h2{font-size:1.2em;margin-top:2em;border-bottom:1px solid var(--line)}h3{font-size:1.05em;margin:1.6em 0 .4em}
.m{display:grid;grid-template-columns:minmax(110px,220px) 1fr 64px;gap:3px 10px;align-items:center;font-size:.9em}
.bar{height:9px;border-radius:4px;min-width:1px}.w{background:var(--waxo)}.g{background:var(--magneta)}
.v{font-variant-numeric:tabular-nums;color:var(--muted);font-size:.85em}.warn{color:var(--warn);font-weight:600}
.legend span{display:inline-block;width:12px;height:12px;border-radius:3px;margin:0 4px -1px 12px}
p.s{color:var(--muted);font-size:.9em}ul{padding-left:20px}code{font-size:.9em}
"""


def html_bars(H, m):
    H.append("<div class='m'>")
    for key in METRICS:
        w, g = m["waxo"][key], m["magneta"][key]
        top = max(w, g) or 1
        x = gap(w, g)
        cls = "warn" if x > GAP and key in FLAGGED else "v"
        H.append(f"<div>{html.escape(key)}</div><div>"
                 f"<div class='bar w' style='width:{100*w/top:.1f}%'></div>"
                 f"<div class='bar g' style='width:{100*g/top:.1f}%'></div>"
                 f"<span class='v'>{fmt(w)} / {fmt(g)}</span></div><div class='{cls}'>{pct(x)}</div>")
    H.append("</div>")


def html_ships(H, ships):
    for p in PLANETS:
        if ships[p]:
            H.append(f"<p class='s'><b>{LABEL[p]} → {LABEL[OTHER[p]]}</b> ({len(ships[p])} sortes) : "
                     + html.escape(ships_line(ships[p]).replace("`", "")) + "</p>")


def write_html(world, rows, off, lost, path):
    H = ["<!doctype html><html lang='fr'><head><meta charset='utf-8'>"
         "<meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>Rythme Waxo Magneta</title><style>{CSS}</style></head><body>",
         "<h1>Rythme des deux planètes</h1>",
         "<p class='legend'>Barres :<span class='w'></span>Waxo<span class='g'></span>Magneta. "
         "Écart en rouge au-delà de 30 % (labo, brut, secondes). Détail : twin-report.md.</p>"]
    cm, cships = cumulative([r for r in rows if r["act"] == "I"])
    H.append("<h2>Acte I en entier</h2>")
    html_bars(H, cm)
    html_ships(H, cships)
    H.append("<h2>Étape par étape</h2>")
    for row in rows:
        m = metrics(row)
        H.append(f"<h3>Acte {row['act']} — {html.escape(row['label'])}</h3>")
        html_bars(H, m)
        html_ships(H, row["ships"])
        sug = suggestions(world, row, m)
        if sug:
            H.append("<ul>" + "".join(f"<li>{html.escape(s.replace('`', ''))}</li>" for s in sug) + "</ul>")
    if lost:
        H.append("<h2>Prérequis perdus dans le dump</h2><ul>")
        for name, have, missing in sorted(lost):
            H.append(f"<li><code>{name}</code> : perd {', '.join(missing)}</li>")
        H.append("</ul>")
    H.append("</body></html>")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(H))


def main():
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", default=DUMP)
    ap.add_argument("--as-dumped", action="store_true")
    args = ap.parse_args()
    with open(args.dump, encoding="utf-8") as f:
        data = json.load(f)
    lost = repair_prerequisites(data)
    world = World(data, lost, repair=not args.as_dumped)
    rows, off = analyse(world)
    dumped = None
    if lost and not args.as_dumped:
        dumped, _ = analyse(World(data, lost, repair=False))
    os.makedirs(OUT, exist_ok=True)
    write_md(world, rows, off, lost, not args.as_dumped, dumped, os.path.join(OUT, "twin-report.md"))
    write_html(world, rows, off, lost, os.path.join(OUT, "twin-report.html"))
    cm, _ = cumulative([r for r in rows if r["act"] == "I"])
    for label, m in [("Acte I entier", cm)] + [(r["label"], metrics(r)) for r in rows]:
        line = f"{label:<22}"
        for key in ("Secondes de labo", "Total brut", "Total secondes d'artisanat"):
            w, g = m["waxo"][key], m["magneta"][key]
            line += f" | {key[:12]:<12} W {fmt(w):>8} M {fmt(g):>8} {pct(gap(w, g)):>6}"
        print(line)
    print(f"Prerequisites lost: {len(lost)}. Written tools/build/twin-report.md and .html")


if __name__ == "__main__":
    main()
