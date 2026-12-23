# Wax-O module contract

Wax-O is built as a core (milestones 1-2) plus self-contained modules developed in parallel. This file fixes the shared names so modules can use each other's products without editing each other's files.

## Files a module owns (module = bees | coast | workshop | logistics | departure | magneta | twin | exchange)

Magneta (the twin starting planet) and the modules `magneta`, `twin` and `exchange`: see `docs/MAGNETA.md`, whose "Noms partagés" section is their contract. Magneta names start with `magneta-`, the link between the planets with `wax-o-twin-`.

| File | Role |
| --- | --- |
| `prototypes/<module>.lua` | All prototypes of the module. Loaded by `data.lua` after the core, in the order bees, coast, workshop, logistics, departure. May change core prototypes through `data.raw` (map gen of `data.raw.planet["wax-o"]`, recipe ingredients...) but never edits core files. |
| `prototypes/sprites_<module>.lua` | Generated sprite sizes/shifts, same format as `prototypes/sprites.lua`; `lib.sprites` merges them all. |
| `scripts/<module>.lua` | Runtime script, returns `{on_init = fn, on_load = fn, on_configuration_changed = fn, events = {[defines.events.x] = fn}, on_nth_tick = {[n] = fn}, remote = {name = fn}}` (all optional). `control.lua` dispatches; several modules may share an event. Use `storage.<module>` for state. |
| `locale/fr/<module>.cfg`, `locale/en/<module>.cfg` | Texts. Factorio loads every .cfg of the folder. French first: plain, warm, accurate to the trade. |
| `tools/render_<module>.py` | Blender 5.2 script for the module's models (import `concept` for shared wax/metal materials and shapes; copy the projection/icon pass code from `tools/render.py` rather than importing it, since `render.py` runs on import). Raw renders go to `tools/build/raw/<name>/` and `tools/build/raw/icons/`. |
| `tools/make_<module>.py` | Crops raw renders into `graphics/` and writes `prototypes/sprites_<module>.lua`. May import functions from `tools/make_graphics.py` (`crop_passes`, `fit_square`, `shrink`, `save`, `periodic_noise`, `ramp`, `shade`...) — guarded by `__main__`, safe to import. |
| `tools/selftest/<module>.lua` | Optional checks: returns `{on_init = function(check, surface) ... end, on_tick = function(check, tick) ... end}`; `check(ok, label, detail)` records a line. Wired into the self-test by the integrator. |
| `graphics/entity/<entity>/`, `graphics/icons/<name>.png`, `graphics/technology/<tech>.png` | Only the module's own names. |

Core files (`data.lua`, `control.lua`, `prototypes/lib.lua|groups.lua|tiles.lua|planet.lua|resources.lua|items.lua|fields.lua|machines.lua|recipes.lua|chain.lua`, `tools/render.py|make_graphics.py|concept.py|preview.py|test-load.ps1`, `tools/selftest/control.lua`) are edited only by the integrator. If a module needs a core change, describe it as an exact snippet in its report.

Helpers to use: `prototypes/lib.lua` (`lib.machine`, `lib.layer`, `lib.fluid_box`, `lib.simple_item`, `lib.simple_fluid`, `lib.item`, `lib.fluid`, `lib.icon`), and the patterns of `prototypes/fields.lua` (plants) and `prototypes/chain.lua` (recipes, technologies). Recipe categories and item subgroups a module needs are declared in its own file. Every name starts with `wax-o-`.

## Core names (exist now)

- Planet `wax-o`; tiles `wax-o-marbled-wax`, `wax-o-poured-wax`, `wax-o-waxy-rock`, `wax-o-fertile-soil`; noise `wax_o_plains`; water and deepwater.
- Raw: `wax-o-ozokerite` (ore, fuel), `wax-o-rush`, `wax-o-rush-wick`, iron, copper, stone (+ Duo Stars tin, lead, quartz when present).
- Plants `wax-o-soy-plant`, `wax-o-rapeseed-plant`, `wax-o-sunflower-plant` (flowering: rapeseed, sunflower); seeds/harvest `wax-o-soybean`, `wax-o-rapeseed`, `wax-o-sunflower-seed`; `wax-o-straw`, `wax-o-hulls`, `wax-o-oilcake` (fuels), `wax-o-dehulled-soybean`, `wax-o-sunflower-kernel`.
- Materials `wax-o-bleaching-earth`, `wax-o-copper-catalyst`, `wax-o-stoneware-pot`.
- Waxes (solid flakes) `wax-o-soy-wax`, `wax-o-rapeseed-wax`, `wax-o-sunflower-wax` (hardener crystals).
- Fluids `wax-o-molten-ozokerite` (75 °C), `wax-o-molten-soy-wax` (65 °C), `wax-o-molten-rapeseed-wax` (70 °C), `wax-o-crude-soy-oil`, `wax-o-crude-rapeseed-oil`, `wax-o-crude-sunflower-oil`, `wax-o-soy-oil`, `wax-o-rapeseed-oil`, `wax-o-sunflower-oil`, `wax-o-hydrogen`.
- Candles `wax-o-ozokerite-candle`, `wax-o-soy-jar-candle`, `wax-o-rapeseed-pillar-candle`, `wax-o-massage-candle`.
- Machines `wax-o-melter` (burner, category `wax-o-melting`, fluid out E), `wax-o-pouring-line` (burner, `wax-o-pouring`, fluid in W and N), `wax-o-huller` (`wax-o-hulling`), `wax-o-screw-press` (`wax-o-pressing`), `wax-o-oil-refinery` (`wax-o-oil-refining`), `wax-o-electrolyser` (`wax-o-electrolysis`), `wax-o-hydrogenator` (`wax-o-hydrogenation`), `wax-o-winterisation-tank` (`wax-o-winterisation`). Modules may add recipes to these categories.
- Technologies `wax-o-fields` (red), `wax-o-oil-refining` (red), `wax-o-hydrogenation` (red+green).
- Item subgroups `wax-o-raw`, `wax-o-crops`, `wax-o-oils`, `wax-o-chemistry`, `wax-o-wax`, `wax-o-wicks`, `wax-o-candles`, `wax-o-machines`, `wax-o-energy` (poles, lanterns, boilers).

## Names each module provides (others may rely on them)

### bees (milestone 3, red+green)
- Entities: `wax-o-beehive` (2x2; production depends on flowering plants within its radius, scripted), `wax-o-honey-house` (miellerie, 3x3: uncapping + centrifugal extractor), `wax-o-solar-wax-melter` (cérificateur solaire, 2x2, works by day only), `wax-o-fermenter` (3x3).
- Items: `wax-o-honeycomb-frame`, `wax-o-cappings`, `wax-o-raw-beeswax`, `wax-o-beeswax` (yellow, filtered), `wax-o-white-beeswax` (sun-bleached), `wax-o-propolis`, `wax-o-pollen`.
- Fluids: `wax-o-honey`, `wax-o-mead`, `wax-o-ethanol`, `wax-o-molten-beeswax` (melter, ~75 °C).
- Candles: `wax-o-beeswax-taper` (dipped, needs the workshop's dipping later; in bees use the pouring line), `wax-o-beeswax-pillar-candle`.
- Technologies `wax-o-beekeeping`, `wax-o-fermentation`.

### coast (milestone 4, red+green)
- Tile `wax-o-coast-sand` (beaches around lakes); plants `wax-o-coconut-palm`, `wax-o-carnauba-palm`.
- Items: `wax-o-coconut`, `wax-o-coir` (husk fibre), `wax-o-coconut-shell`, `wax-o-copra`, `wax-o-shell-charcoal`, `wax-o-activated-carbon`, `wax-o-carnauba-leaves`, `wax-o-carnauba-powder`, `wax-o-carnauba-wax`, `wax-o-coconut-wax`, `wax-o-coir-composite`, `wax-o-glycerine`.
- Fluids: `wax-o-coconut-oil`, `wax-o-biodiesel`, `wax-o-bio-lubricant`, `wax-o-molten-coconut-rapeseed-wax` (coco-colza blend).
- Entities: `wax-o-copra-dryer` (3x3), `wax-o-charcoal-kiln` (3x3, burner), `wax-o-biodiesel-reactor` (3x3, uses `wax-o-ethanol` from bees and rapeseed oil), `wax-o-biomass-boiler` (wax-styled boiler, burns chemical fuel), `wax-o-biodiesel-generator`.
- Candles: `wax-o-coconut-container-candle`.
- Technologies `wax-o-coconut`, `wax-o-carnauba`, `wax-o-biofuels`.

### workshop (milestone 5, red+green + the Workshop pack)
- Plants `wax-o-cotton-plant`, `wax-o-lavender-plant`, `wax-o-madder-plant`, `wax-o-indigo-plant` (on `wax-o-fertile-soil`).
- Items: `wax-o-cotton`, `wax-o-cotton-thread`, `wax-o-braided-wick`, `wax-o-wick-tab` (tin with Duo Stars, iron otherwise), `wax-o-calibrated-wick` (pre-waxed, tabbed), `wax-o-wooden-wick`, `wax-o-lavender`, `wax-o-madder-root`, `wax-o-indigo-leaves`, `wax-o-ochre`, `wax-o-verdigris`, `wax-o-dye-chips` (and per colour `wax-o-dye-chips-<colour>`), `wax-o-fresh-candle` (spoils into cured candles: cure via Space Age spoilage), `wax-o-second-choice-candle`, `wax-o-candle-scraps`, `wax-o-recovered-wax`, `wax-o-workshop-pack` (science pack: scented coloured soy jar candle with calibrated wick).
- Fluids: `wax-o-lavender-essential-oil`, `wax-o-hydrosol`, `wax-o-absolute`, `wax-o-fragrance-oil`.
- Entities: `wax-o-spinning-mill` (filature à mèches), `wax-o-pigment-mill`, `wax-o-still` (alambic), `wax-o-enfleurage-frame`, `wax-o-curing-cabinet` (étuve de cure), `wax-o-candle-recycler`, `wax-o-dipping-carousel` (chandelles trempées), `wax-o-wax-cooler` (refroidisseur: lowers molten wax temperature), labs accept the Workshop pack.
- Technologies `wax-o-wicks`, `wax-o-fragrance`, `wax-o-colours`, `wax-o-curing`, `wax-o-recycling`, `wax-o-workshop-science`.

### logistics (milestone 6)
- Wax belts by tier: `wax-o-ceresin-belt` (15/s), `wax-o-soy-belt` (30/s), `wax-o-beeswax-belt` (45/s), `wax-o-carnauba-belt`, `wax-o-paraffin-belt`; with `-underground` and `-splitter` suffixes (e.g. `wax-o-soy-belt-underground`). Without Duo Stars they replace the vanilla yellow/red/blue belts in recipes (`wax-o-soy-belt` etc. are reskinned copies with Wax-O recipes; vanilla belts stay but are hidden on Wax-O start); with Duo Stars they are Duo's tiers 1-3.
- `wax-o-wax-pipe`, `wax-o-wax-pipe-to-ground` (carnauba sheathed in copper, sight glasses), `wax-o-wax-inserter` (snuffer-shaped hand), `wax-o-candelabra-pole` (small pole), `wax-o-great-candelabra` (medium pole), `wax-o-sealed-crate` (chest with a wax seal; colour per kind), `wax-o-candle-lantern` (lamp), `wax-o-wax-brick-wall`.
- Technology `wax-o-wax-logistics`.

### shuttle (the flight to Nauvis, needs both planets)
- `prototypes/shuttle.lua`, `scripts/shuttle.lua`, `locale/*/shuttle.cfg`, `tools/render_shuttle.py`, `tools/make_shuttle.py` (writes `prototypes/sprites_shuttle.lua`).
- All or nobody: the countdown runs only while every player still on the twin planets is aboard (solo mode: every connected one).
- Entities `wax-o-shuttle-pod`, `magneta-shuttle-pod` (cargo pods), `wax-o-launch-pad`, `magneta-launch-pad` (what stays: chest with the travellers' belongings), `magneta-shuttle-capsule`, `wax-o-shuttle-seat` (hidden vehicle of a waiting player), smokes `*-shuttle-smoke`.
- Processions `wax-o-shuttle-climb`, `-drift`, `-fall`, style 7310: Factorio needs a departure, an intermezzo and an arrival of the same style.
- Remotes: `board_shuttle`, `leave_shuttle`, `launch_shuttle`, `finish_flights` (tests).

### departure (milestone 7)
- Entities `wax-o-shuttle-silo` (one-use silo; boarding and flight: shuttle module), enemies `wax-o-hornet` (+ nests `wax-o-hornet-nest`; target beehives first) and `wax-o-moth` (night only, attracted by lit entities).
- Items `wax-o-shuttle-hull`, `wax-o-shuttle-fuel` (biodiesel based), `wax-o-shuttle-guidance`.
- Technology `wax-o-shuttle` (needs the Workshop pack); `storage.left_wax_o = true` once launched (core uses it).
- Duo Stars integration when present: Wax-O machines get Duo tier names in factoriopedia only (no tiers yet), Duo's missions on Wax-O.
