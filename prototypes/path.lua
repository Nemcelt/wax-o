-- The path to the shuttle (docs/MAGNETA.md, "Tout sert à la suite"). Rule: no
-- optional line. Whatever a research unlocks is used by a later step, helps
-- build the planet, or is a better version of something in use; and both
-- planets carry a similar load.
-- Loaded after every module (data.lua), it is the one place that decides:
--   1. which lines are retired: hidden, not deleted, so saves keep them;
--   2. what each research of the path unlocks and requires;
--   3. what each machine of Waxo takes from Magneta;
--   4. where the products of the remaining lines go.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid

local function find(kinds, name)
  for _, kind in pairs(kinds) do
    local proto = data.raw[kind] and data.raw[kind][name]
    if proto then return proto end
  end
end

---------------------------------------------------------------- 1. retired lines

-- Each line led nowhere: its last product was only burnt, or doubled another.
local RETIRED = {
  recipes = {
    -- sunflower (wax for pillars, oil for massage candles)
    "wax-o-dehull-sunflower", "wax-o-press-sunflower", "wax-o-winterisation-tank", "wax-o-winterise-sunflower-oil",
    "wax-o-massage-candle",
    -- rapeseed wax: rapeseed oil goes to biodiesel and grease
    "wax-o-hydrogenate-rapeseed-oil", "wax-o-melt-rapeseed-wax", "wax-o-rapeseed-pillar-candle",
    "wax-o-rapeseed-pillar-candle-calibrated", "wax-o-rapeseed-pillar-candle-carnauba",
    -- coconut and its charcoal
    "wax-o-crack-coconut", "wax-o-dry-copra", "wax-o-press-copra", "wax-o-hydrogenate-coconut-oil",
    "wax-o-melt-coconut-rapeseed-wax", "wax-o-coconut-container-candle", "wax-o-biodiesel-from-coconut",
    "wax-o-charcoal-kiln", "wax-o-shell-charcoal", "wax-o-activated-carbon", "wax-o-refine-soy-oil-carbon",
    "wax-o-refine-rapeseed-oil-carbon", "wax-o-bio-lubricant", "wax-o-lubricant-from-bio",
    -- jasmine
    "wax-o-enfleurage-frame", "wax-o-enfleurage", "wax-o-jasmine-absolute", "wax-o-jasmine-fragrance-oil",
    -- beeswax candles and remedies: the wax goes to the shuttle's hull, then to the foundry wax
    "wax-o-melt-beeswax", "wax-o-beeswax-taper", "wax-o-beeswax-pillar-candle", "wax-o-bleach-beeswax",
    "wax-o-melt-white-beeswax", "wax-o-foundation-sheet", "wax-o-rolled-beeswax-candle", "wax-o-honey-pot",
    "wax-o-propolis-tincture",
    -- the workshop's side products, and the second pass of cooling
    "wax-o-calibrated-wick-small", "wax-o-calibrated-wick", "wax-o-wooden-wick", "wax-o-soy-jar-candle-calibrated",
    "wax-o-dipped-taper", "wax-o-dipped-beeswax-taper", "wax-o-melt-soy-wax-hot", "wax-o-wax-cooler",
    "wax-o-cool-scented-soy-wax", "wax-o-fresh-crackling-candle", "wax-o-cure-crackling-candle",
    "wax-o-candle-recycler", "wax-o-recycle-second-choice", "wax-o-recycle-scraps", "wax-o-melt-recovered-wax",
    -- act III: paraffin candles other than the sculpted one
    "wax-o-paraffin-pillar-candle", "wax-o-paraffin-container-candle",
  },
  items = {
    "wax-o-sunflower-seed", "wax-o-sunflower-kernel", "wax-o-sunflower-wax", "wax-o-winterisation-tank", "wax-o-massage-candle",
    "wax-o-rapeseed-wax", "wax-o-rapeseed-pillar-candle",
    "wax-o-coconut", "wax-o-coir", "wax-o-coconut-shell", "wax-o-coconut-meat", "wax-o-copra", "wax-o-shell-charcoal",
    "wax-o-activated-carbon", "wax-o-coconut-wax", "wax-o-coconut-container-candle", "wax-o-charcoal-kiln",
    "wax-o-jasmine", "wax-o-enfleurage-pomade", "wax-o-enfleurage-frame",
    "wax-o-white-beeswax", "wax-o-foundation-sheet", "wax-o-propolis", "wax-o-beeswax-taper",
    "wax-o-beeswax-pillar-candle", "wax-o-rolled-beeswax-candle", "wax-o-honey-pot", "wax-o-propolis-tincture",
    "wax-o-calibrated-wick-small", "wax-o-calibrated-wick", "wax-o-wooden-wick", "wax-o-dipped-taper",
    "wax-o-wax-cooler", "wax-o-fresh-crackling-candle", "wax-o-crackling-candle", "wax-o-second-choice-candle",
    "wax-o-candle-scraps", "wax-o-recovered-wax", "wax-o-candle-recycler",
    "wax-o-paraffin-pillar-candle", "wax-o-paraffin-container-candle",
  },
  fluids = {
    "wax-o-crude-sunflower-oil", "wax-o-sunflower-oil", "wax-o-molten-rapeseed-wax", "wax-o-coconut-oil",
    "wax-o-molten-coconut-rapeseed-wax", "wax-o-bio-lubricant", "wax-o-absolute", "wax-o-molten-beeswax",
  },
  entities = {
    "wax-o-winterisation-tank", "wax-o-charcoal-kiln", "wax-o-enfleurage-frame", "wax-o-wax-cooler",
    "wax-o-candle-recycler", "wax-o-sunflower-plant", "wax-o-coconut-palm", "wax-o-jasmine-plant",
  },
  -- no longer generated on new ground (what already grows stays)
  wild = {"wax-o-sunflower-plant", "wax-o-coconut-palm", "wax-o-jasmine-plant"},
  technologies = {
    "wax-o-rapeseed-wax", "wax-o-coconut", "wax-o-shell-charcoal", "wax-o-calibrated-wicks", "wax-o-scented-wax",
    "wax-o-enfleurage", "wax-o-beeswax-candles", "wax-o-white-beeswax", "wax-o-recycling",
  },
}

local retired_recipe, retired_tech = {}, {}
for _, name in pairs(RETIRED.recipes) do
  retired_recipe[name] = true
  if data.raw.recipe[name] then data.raw.recipe[name].hidden = true end
end
for _, name in pairs(RETIRED.items) do
  local proto = find({"item", "capsule"}, name)
  if proto then proto.hidden = true end
end
for _, name in pairs(RETIRED.fluids) do
  local proto = data.raw.fluid[name]
  if proto then
    proto.hidden = true
    proto.auto_barrel = false
  end
end
for _, name in pairs(RETIRED.entities) do
  local proto = find({"assembling-machine", "plant"}, name)
  if proto then
    proto.hidden = true
    proto.hidden_in_factoriopedia = true
  end
end
local map = data.raw.planet["wax-o"].map_gen_settings
for _, name in pairs(RETIRED.wild) do map.autoplace_settings.entity.settings[name] = nil end
for _, name in pairs(RETIRED.technologies) do
  retired_tech[name] = true
  local tech = data.raw.technology[name]
  if tech then
    tech.hidden = true
    tech.prerequisites = {}
  end
end

---------------------------------------------------------------- 2. researches

local function only_known(kind, names)
  local kept = {}
  for _, name in pairs(names) do
    -- planet discoveries come later, from prototypes/world.lua
    if data.raw[kind][name] or string.find(name, "^planet%-discovery%-") then table.insert(kept, name) end
  end
  return kept
end

-- Act III: the oilcake of all the pressing becomes ground to sow. The loam laid
-- by hand is a copy of the plains' own, that can be taken back; it goes on the
-- dry ground of Waxo only (not on the coast sand, where carnauba grows).
local SOIL, LOAM = "wax-o-enriched-soil", "wax-o-fertile-soil"
local loam = table.deepcopy(data.raw.tile[LOAM])
loam.name = SOIL
loam.order = loam.order .. "2"
loam.autoplace = nil
loam.layer = loam.layer + 1  -- its own layer, for soft edges (prototypes/tiles.lua)
loam.minable = {mining_time = 0.2, result = SOIL}
data:extend({
  loam,
  {
    type = "item", name = SOIL, icon = "__wax-o__/graphics/icons/" .. SOIL .. ".png", icon_size = 64,
    subgroup = "wax-o-crops", order = "z[enriched-soil]", stack_size = 100,
    place_as_tile = {result = SOIL, condition_size = 1, condition = {layers = {water_tile = true}},
                     tile_condition = {"wax-o-marbled-wax", "wax-o-poured-wax", "wax-o-waxy-rock"}},
  },
  {
    type = "recipe", name = SOIL, enabled = false, energy_required = 5,
    ingredients = {item("wax-o-oilcake", 50), item("stone", 10)}, results = {item(SOIL, 10)},
  },
})
for _, plant in pairs(data.raw.plant) do
  local tiles = plant.autoplace and plant.autoplace.tile_restriction
  for _, tile in pairs(tiles or {}) do
    if tile == LOAM then table.insert(tiles, SOIL) break end
  end
end

local act3_packs = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}, {"chemical-science-pack", 1},
                    {"space-science-pack", 1}, {"wax-o-workshop-pack", 1}}

local cure = {"wax-o-curing-cabinet"}
for _, colour in pairs({"rose", "blue", "yellow", "green"}) do
  table.insert(cure, "wax-o-fresh-candle-" .. colour)
  table.insert(cure, "wax-o-cure-" .. colour)
end

-- `requires` replaces the prerequisites, `unlocks` the recipes (the retired
-- ones go in any case); act3 = the research waits for the return after Lumen.
-- A line whose machines take Magneta's parts requires the research that makes
-- these parts: the two planets advance together.
-- (Which research unlocked each retired recipe, before the lists below.)
local retired_unlocks = {}
for name, tech in pairs(data.raw.technology) do
  for _, effect in pairs(tech.effects or {}) do
    if effect.type == "unlock-recipe" and retired_recipe[effect.recipe] then
      table.insert(retired_unlocks, {tech = name, recipe = effect.recipe})
    end
  end
  if retired_tech[name] then tech.effects = {} end
end

local PATH = {
  ["wax-o-fields"] = {requires = {"automation", "steel-processing", "magneta-magnetism"}},
  ["wax-o-oil-refining"] = {requires = {"wax-o-pressing", "electronics", "magneta-motors"},
                            unlocks = {"wax-o-oil-refinery", "wax-o-bleaching-earth", "wax-o-refine-soy-oil",
                                       "wax-o-refine-rapeseed-oil", "wax-o-electrolyser", "wax-o-electrolysis"}},
  ["wax-o-hydrogenation"] = {unlocks = {"wax-o-copper-catalyst", "wax-o-hydrogenator", "wax-o-hydrogenate-soy-oil",
                                        "wax-o-melt-soy-wax", "wax-o-soy-jar-candle", "wax-o-candle-pack-soy"}},
  ["wax-o-wicks"] = {unlocks = {"wax-o-gin-cotton", "wax-o-spinning-mill", "wax-o-cotton-thread", "wax-o-braided-wick"}},
  ["wax-o-fragrance"] = {unlocks = {"wax-o-still", "wax-o-distil-lavender", "wax-o-cohobation", "wax-o-blending-kettle",
                                    "wax-o-lavender-fragrance-oil", "wax-o-scent-soy-wax"}},
  ["wax-o-curing"] = {requires = {"wax-o-fragrance", "wax-o-colours"}, unlocks = cure},
  ["wax-o-honey-extraction"] = {requires = {"wax-o-beekeeping", "magneta-motors"},
                                unlocks = {"wax-o-honey-house", "wax-o-extract-honey", "wax-o-solar-wax-melter",
                                           "wax-o-render-cappings", "wax-o-filter-beeswax"}},
  ["wax-o-biofuels"] = {requires = {"wax-o-fermentation", "wax-o-oil-refining"},
                        unlocks = {"wax-o-biodiesel-reactor", "wax-o-biodiesel-from-rapeseed", "wax-o-coir-composite"}},
  ["wax-o-shuttle"] = {requires = {"wax-o-workshop-science", "wax-o-biofuels"}},
  -- back on Waxo: the foundry wax takes carnauba, the sculpted candle a dipped wick
  ["wax-o-carnauba"] = {act3 = true, count = 150, requires = {"planet-discovery-wax-o", "wax-o-fields"},
                        unlocks = {"wax-o-copra-dryer", "wax-o-dry-carnauba-leaves", "wax-o-thresh-carnauba-leaves",
                                   "wax-o-melt-carnauba-powder", "wax-o-cast-carnauba-wax", "wax-o-enriched-soil"}},
  ["wax-o-dipping"] = {act3 = true, count = 150, requires = {"planet-discovery-wax-o", "wax-o-wicks"},
                       unlocks = {"wax-o-dipping-carousel", "wax-o-wick-tab", "wax-o-calibrated-wick-large"}},
  ["wax-o-foundry-wax"] = {requires = {"wax-o-paraffin-refining", "wax-o-carnauba", "wax-o-honey-extraction"}},
}

-- A second way to the candle pack: the reward of the first plant wax.
data:extend({{
  type = "recipe", name = "wax-o-candle-pack-soy", enabled = false, energy_required = 6,
  subgroup = data.raw.item["wax-o-candle-pack"] and data.raw.item["wax-o-candle-pack"].subgroup or "science-pack",
  order = "b[logistic-science-pack]-y[wax-o-candle]-b",
  ingredients = {item("wax-o-wax-inserter", 1), item("wax-o-soy-jar-candle", 2)},
  results = {item("wax-o-candle-pack", 2)},
}})

for name, step in pairs(PATH) do
  local tech = data.raw.technology[name]
  if tech then
    if step.requires then tech.prerequisites = only_known("technology", step.requires) end
    if step.unlocks then
      local effects = {}
      for _, recipe in pairs(only_known("recipe", step.unlocks)) do
        table.insert(effects, {type = "unlock-recipe", recipe = recipe})
      end
      tech.effects = effects
    end
    if step.act3 then tech.unit = {count = step.count, time = 30, ingredients = table.deepcopy(act3_packs)} end
  end
end
-- no research shows a retired recipe, nothing waits for a retired research
for _, tech in pairs(data.raw.technology) do
  local effects = tech.effects or {}
  for i = #effects, 1, -1 do
    if effects[i].type == "unlock-recipe" and retired_recipe[effects[i].recipe] then table.remove(effects, i) end
  end
  local prerequisites = tech.prerequisites or {}
  for i = #prerequisites, 1, -1 do
    if retired_tech[prerequisites[i]] then table.remove(prerequisites, i) end
  end
end

-- A machine stops when its recipe is locked: a retired recipe stays unlocked,
-- out of sight, by the research that gave it, so machines in saves keep working.
for _, unlock in pairs(retired_unlocks) do
  local tech = data.raw.technology[unlock.tech]
  tech.effects = tech.effects or {}
  table.insert(tech.effects, {type = "unlock-recipe", recipe = unlock.recipe, hidden = true})
end

---------------------------------------------------------------- 3. Waxo's machines, with Magneta's parts

-- Magneta makes the moving, heating and electric parts, in place of most of
-- the steel, gears and circuits: this work belongs to Magneta's player.
local MOTOR, MAGNET, THERMOSTAT, COIL, CAPACITOR =
  "magneta-electric-motor", "magneta-ferrite-magnet", "magneta-thermostat", "magneta-coil", "magneta-capacitor"
local WAX = "wax-o-ozokerite"
local MACHINES = {
  -- a magnet across the seed chute catches stray iron
  ["wax-o-huller"] = {{"iron-gear-wheel", 6}, {"iron-plate", 10}, {WAX, 10}, {MAGNET, 2}},
  ["wax-o-oil-refinery"] = {{"steel-plate", 6}, {"pipe", 15}, {WAX, 20}, {THERMOSTAT, 2}, {MOTOR, 1}},
  -- transformer and smoothing capacitors: electrolysis runs on steady current
  ["wax-o-electrolyser"] = {{"copper-plate", 15}, {WAX, 10}, {COIL, 2}, {CAPACITOR, 2}},
  -- hydrogenation is stirred hard, at a held temperature
  ["wax-o-hydrogenator"] = {{"steel-plate", 8}, {"pipe", 10}, {WAX, 15}, {MOTOR, 1}, {THERMOSTAT, 1}},
  ["wax-o-spinning-mill"] = {{"iron-gear-wheel", 5}, {"iron-plate", 10}, {WAX, 10}, {MOTOR, 1}},
  ["wax-o-pigment-mill"] = {{"stone-brick", 10}, {"iron-gear-wheel", 4}, {WAX, 5}, {MOTOR, 1}},
  ["wax-o-still"] = {{"copper-plate", 25}, {"pipe", 10}, {THERMOSTAT, 1}},
  -- a magnetic stirrer folds the fragrance into the wax
  ["wax-o-blending-kettle"] = {{"copper-plate", 15}, {"pipe", 5}, {MAGNET, 2}},
  -- candles cure best at a steady temperature
  ["wax-o-curing-cabinet"] = {{"iron-plate", 15}, {"stone-brick", 10}, {THERMOSTAT, 1}},
  -- the centrifugal extractor turns on a motor
  ["wax-o-honey-house"] = {{"iron-plate", 20}, {"iron-gear-wheel", 4}, {"pipe", 6}, {MOTOR, 1}},
  ["wax-o-fermenter"] = {{"iron-plate", 10}, {"copper-plate", 15}, {"pipe", 10}, {THERMOSTAT, 1}},
  ["wax-o-biodiesel-reactor"] = {{"steel-plate", 5}, {"pipe", 15}, {WAX, 10}, {MOTOR, 1}, {THERMOSTAT, 1}},
  ["wax-o-dipping-carousel"] = {{"steel-plate", 10}, {"iron-gear-wheel", 10}, {"pipe", 10}, {WAX, 20}, {MOTOR, 2}},
}

--- Replaces a recipe's ingredients when all of them exist (tests of a single module).
local function set_ingredients(name, list)
  local recipe = data.raw.recipe[name]
  if not recipe then return false end
  local ingredients = {}
  for _, stack in pairs(list) do
    if stack.type == "fluid" then
      if not data.raw.fluid[stack.name] then return false end
      table.insert(ingredients, stack)
    else
      if not find({"item", "tool", "capsule"}, stack[1]) then return false end
      table.insert(ingredients, item(stack[1], stack[2]))
    end
  end
  recipe.ingredients = ingredients
  return true
end
for name, list in pairs(MACHINES) do set_ingredients(name, list) end

---------------------------------------------------------------- 4. where the products go

-- Composite panels: seed hulls (left over by the soy line) and glycerine (left
-- over by the biodiesel). The name keeps "coir" for saves.
set_ingredients("wax-o-coir-composite", {{"wax-o-hulls", 4}, {"wax-o-glycerine", 1}})
-- The hull is sheathed in beeswax, the other product of the hives.
set_ingredients("wax-o-shuttle-hull", {{"wax-o-coir-composite", 8}, {"steel-plate", 10}, {"wax-o-beeswax", 3}})
-- The fuel is bottled in the biodiesel reactor: no assembling machine of act I takes fluids.
local fuel = data.raw.recipe["wax-o-shuttle-fuel"]
if fuel and data.raw["recipe-category"]["wax-o-transesterification"] then fuel.categories = {"wax-o-transesterification"} end

-- One melting temperature for soy wax: fragrance is stirred in at 65 °C and
-- the scented wax is poured as it is.
local scent = data.raw.recipe["wax-o-scent-soy-wax"]
if scent then
  scent.ingredients = {fluid("wax-o-molten-soy-wax", 45, {minimum_temperature = 55, maximum_temperature = 90}),
                       fluid("wax-o-fragrance-oil", 5)}
  scent.results = {fluid("wax-o-scented-soy-wax", 50, {temperature = 60})}
end
-- Fine candles: a braided wick, and every pour is good.
for _, colour in pairs({"rose", "blue", "yellow", "green"}) do
  local name = "wax-o-fresh-candle-" .. colour
  local recipe = data.raw.recipe[name]
  if recipe then
    recipe.ingredients = {fluid("wax-o-scented-soy-wax", 20, {minimum_temperature = 55, maximum_temperature = 90}),
                          item("wax-o-braided-wick", 1), item("wax-o-stoneware-pot", 1), item("wax-o-dye-chips-" .. colour, 1)}
    recipe.results = {item(name, 1)}
    recipe.main_product = nil
  end
end

-- Hives give no propolis (nothing used it, and it filled them up).
local function without(results, name)
  for i = #(results or {}), 1, -1 do
    if results[i].name == name then table.remove(results, i) end
  end
end
for _, name in pairs({"wax-o-hive-season", "wax-o-hive-season-bee-bread"}) do
  if data.raw.recipe[name] then without(data.raw.recipe[name].results, "wax-o-propolis") end
end
local wild_hive = data.raw["simple-entity"]["wax-o-wild-hive"]
if wild_hive then without(wild_hive.minable.results, "wax-o-propolis") end

-- Spare seeds burn, like straw: they never block a machine.
for _, name in pairs({"wax-o-cottonseed", "wax-o-indigo-seed"}) do
  local seed = data.raw.item[name]
  if seed then seed.fuel_categories, seed.fuel_value = {"chemical"}, "1MJ" end
end

-- Magneta's shuttle takes something from every line of Magneta: the
-- magnetometer steers it, and its gyroscope is floated in the ferrofluid basin;
-- flywheels give the launch coils their burst of power (transformers:
-- prototypes/magneta_grid_updates.lua).
if data.raw["recipe-category"]["magneta-ferrofluid-processing"]
   and set_ingredients("wax-o-shuttle-guidance-magneta", {
     {"electronic-circuit", 10}, {"magneta-insulated-wire", 10}, {"magneta-compass", 1}, {"magneta-magnetometer", 1},
     {"wax-o-wax-grease", 2}, {"magneta-compass-pack", 2}, fluid("magneta-ferrofluid", 50)}) then
  data.raw.recipe["wax-o-shuttle-guidance-magneta"].categories = {"magneta-ferrofluid-processing"}
end
local silo = data.raw.recipe["wax-o-shuttle-silo-magneta"]
if silo and data.raw.item["magneta-flywheel"] then table.insert(silo.ingredients, item("magneta-flywheel", 2)) end
