"""Lists the Wax-O names Factorio would show as "Unknown key", in French and English.

Usage: python tools/check_locale.py [dump.json]
Reads the prototype dump made by tools/test-load.ps1 (.test/data-raw-dump.json)
and every locale/<lang>/*.cfg. Exit code 1 when a key is missing.

A recipe needs its own recipe-name unless it is named exactly like its product.
"""

import glob
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_TYPES = {"corpse", "explosion", "optimized-particle", "particle", "trivial-smoke", "smoke-with-trigger",
              "sticker", "projectile", "stream", "fire", "item-subgroup", "recipe-category", "noise-expression",
              "noise-function", "autoplace-control-dummy", "surface-property", "resource-category",
              "fuel-category", "ammo-category", "item-group-dummy", "space-connection", "custom-input",
              "sprite", "font", "tips-and-tricks-item-category", "gui-style", "mod-data", "virtual-signal", "delayed-active-trigger",
              "rail-remnants", "highlight-box", "arrow", "deconstructible-tile-proxy", "item-request-proxy"}


def load_locale(lang):
    keys = set()
    for path in glob.glob(os.path.join(REPO, "locale", lang, "*.cfg")):
        section = None
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1]
            elif "=" in line and section:
                keys.add(section + "." + line.split("=", 1)[0])
    return keys


def section_of(kind, proto):
    if kind == "recipe":
        return "recipe-name"
    if kind == "technology":
        return "technology-name"
    if kind == "fluid":
        return "fluid-name"
    if kind == "tile":
        return "tile-name"
    if kind == "autoplace-control":
        return "autoplace-control-names"
    if kind == "tips-and-tricks-item":
        return "tips-and-tricks-item-name"
    if kind == "item-group":
        return "item-group-name"
    if kind in ("planet", "space-location"):
        return "space-location-name"
    if kind == "equipment-grid" or kind.endswith("-equipment"):
        return "equipment-name"
    if "stack_size" in proto:  # every item type (item, capsule, tool, ammo...)
        return "item-name"
    return "entity-name"


def recipe_named_by_product(recipe):
    """Factorio 2.1 shows "Unknown key" for a recipe named differently from its
    product, even with a single product: only a recipe named exactly like its
    product borrows the product's name."""
    if "localised_name" in recipe:
        return True
    results = recipe.get("results") or []
    product = recipe.get("main_product") or (results[0]["name"] if len(results) == 1 else None)
    return product == recipe["name"]


def missing_keys(dump, keys):
    missing = []
    # shown in the building conditions of a tooltip, even when the property is hidden
    for name, proto in dump.get("surface-property", {}).items():
        if name.startswith(("wax-o", "magneta")):
            if "localised_name" not in proto:
                missing.append("surface-property-name." + name)
            if "localised_unit_key" not in proto:
                missing.append("surface-property-unit." + name)
    missing = [key for key in missing if key not in keys]
    for kind, protos in dump.items():
        if kind in SKIP_TYPES:
            continue
        for name, proto in protos.items():
            if not name.startswith(("wax-o", "magneta")) or proto.get("hidden") or "localised_name" in proto:
                continue
            if kind == "recipe" and recipe_named_by_product(proto):
                continue
            # an entity placed by an item, or an item placing an entity, can share either name
            key = section_of(kind, proto) + "." + name
            if key in keys:
                continue
            if key.startswith("item-name.") and ("entity-name." + name) in keys:
                continue
            if key.startswith("entity-name.") and ("item-name." + name) in keys:
                continue
            missing.append(key)
    return sorted(set(missing))


def main():
    dump_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, ".test", "data-raw-dump.json")
    dump = json.load(open(dump_path, encoding="utf-8"))
    failed = False
    for lang in ("fr", "en"):
        missing = missing_keys(dump, load_locale(lang))
        print(f"{lang}: {len(missing)} missing")
        for key in missing:
            print("  " + key)
        failed = failed or bool(missing)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
