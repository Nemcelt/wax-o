-- Module "coast" (milestone 4): the beaches around the lakes.
-- Coconut palms give coir, shells and copra (pressed into coconut oil and
-- hydrogenated into a very soft coconut wax, blended with rapeseed wax);
-- shells become charcoal, then activated carbon for bleaching oils.
-- Carnauba palms give leaves whose powdery wax coating is beaten off, melted
-- and filtered: carnauba, the hardest natural wax. Biodiesel and
-- bio-lubricant from vegetable oils, a biomass boiler and a biodiesel
-- generator give the planet power without any fossil fuel.
local lib = require("prototypes.lib")
local sprites = lib.sprites
local item, fluid = lib.item, lib.fluid
local G = lib.G
local N, E, S, W = defines.direction.north, defines.direction.east, defines.direction.south, defines.direction.west
local has_ethanol = data.raw.fluid["wax-o-ethanol"] ~= nil

---------------------------------------------------------------- groups

data:extend({
  {type = "item-subgroup", name = "wax-o-coast", group = "wax-o", order = "a5"},
  {type = "item-subgroup", name = "wax-o-energy", group = "wax-o", order = "e2"},
  {type = "recipe-category", name = "wax-o-drying"},
  {type = "recipe-category", name = "wax-o-charcoal"},
  {type = "recipe-category", name = "wax-o-transesterification"},
  {type = "autoplace-control", name = "wax-o-palms", richness = false, order = "c-wax-o-d", category = "terrain"},
})

---------------------------------------------------------------- the beach

local beach = table.deepcopy(data.raw.tile["wax-o-marbled-wax"] or data.raw.tile["fulgoran-sand"])
beach.name = "wax-o-coast-sand"
beach.layer = 11 -- above the wax grounds (see prototypes/tiles.lua)
beach.order = "z[wax-o]-e"
beach.subgroup = "wax-o-tiles"
beach.map_color = {226, 204, 160}
-- a strip of land just above the water line
beach.autoplace = {probability_expression = "3 * (elevation > 0) * (elevation < 1.6)"}
beach.variants.material_background.picture = G .. "terrain/wax-o-coast-sand.png"
data:extend({beach})

---------------------------------------------------------------- palms

local function palm(params)
  local name = params.name
  local pictures = {}
  for i = 1, 4 do
    local key = name .. "-" .. i
    if sprites[key] then
      table.insert(pictures, {layers = {
        lib.layer(key, "", nil, name),
        lib.layer(key, "-shadow", {draw_as_shadow = true}, name),
      }})
    end
  end
  local tree = data.raw.tree["tree-01"]
  return {
    type = "plant",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid", "breaths-air"},
    minable = {mining_particle = "wooden-particle", mining_time = 0.8, results = params.harvest},
    growth_ticks = params.growth_minutes * 60 * 60,
    emissions_per_second = {pollution = -0.002},
    max_health = 80,
    collision_box = {{-0.8, -0.8}, {0.8, 0.8}},
    selection_box = {{-1, -3.5}, {1, 0.8}},
    drawing_box_vertical_extension = 3,
    subgroup = "trees",
    order = "z[wax-o]-" .. params.order,
    impact_category = "tree",
    autoplace = {
      control = "wax-o-palms",
      order = "a[wax-o-palm]-" .. params.order,
      probability_expression = params.wild,
      tile_restriction = {"wax-o-coast-sand"},
    },
    pictures = pictures,
    agricultural_tower_tint = {primary = params.tint, secondary = {r = 0.56, g = 0.61, b = 0.31, a = 1}},
    map_color = params.map_color,
    mining_sound = tree and table.deepcopy(tree.mining_sound) or nil,
    mined_sound = tree and table.deepcopy(tree.mined_sound) or nil,
  }
end

data:extend({
  palm{
    name = "wax-o-coconut-palm", order = "d", growth_minutes = 8, map_color = {0.30, 0.55, 0.25},
    tint = {r = 0.45, g = 0.70, b = 0.25, a = 1},
    -- a coconut is the palm's seed: it sprouts where it falls
    harvest = {item("wax-o-coconut", 8)},
    wild = "0.06",
  },
  palm{
    name = "wax-o-carnauba-palm", order = "e", growth_minutes = 6, map_color = {0.42, 0.58, 0.48},
    tint = {r = 0.50, g = 0.70, b = 0.60, a = 1},
    harvest = {item("wax-o-carnauba-leaves", 20), item("wax-o-carnauba-seed", 2)},
    wild = "0.035",
  },
})

-- On the map: the beach and its palms.
local map = data.raw.planet["wax-o"].map_gen_settings
map.autoplace_controls["wax-o-palms"] = {}
map.autoplace_settings.tile.settings["wax-o-coast-sand"] = {}
map.autoplace_settings.entity.settings["wax-o-coconut-palm"] = {}
map.autoplace_settings.entity.settings["wax-o-carnauba-palm"] = {}

---------------------------------------------------------------- items and fluids

local raw = lib.simple_item
raw("wax-o-coconut", "wax-o-coast", "a[coconut]", {stack_size = 50, plant_result = "wax-o-coconut-palm", place_result = "wax-o-coconut-palm"})
raw("wax-o-coir", "wax-o-coast", "b[coir]", {fuel_categories = {"chemical"}, fuel_value = "1MJ"})
raw("wax-o-coconut-shell", "wax-o-coast", "c[shell]", {fuel_categories = {"chemical"}, fuel_value = "2MJ"})
raw("wax-o-coconut-meat", "wax-o-coast", "d[meat]", {spoil_ticks = 30 * 60 * 60, spoil_result = "spoilage"})
raw("wax-o-copra", "wax-o-coast", "e[copra]")
raw("wax-o-shell-charcoal", "wax-o-coast", "f[charcoal]", {fuel_categories = {"chemical"}, fuel_value = "5MJ"})
raw("wax-o-activated-carbon", "wax-o-chemistry", "a2[activated-carbon]")
raw("wax-o-carnauba-seed", "wax-o-coast", "g[carnauba-seed]", {plant_result = "wax-o-carnauba-palm", place_result = "wax-o-carnauba-palm"})
raw("wax-o-carnauba-leaves", "wax-o-coast", "h[carnauba-leaves]", {stack_size = 50})
raw("wax-o-dried-carnauba-leaves", "wax-o-coast", "i[dried-carnauba-leaves]", {stack_size = 50})
raw("wax-o-carnauba-powder", "wax-o-coast", "j[carnauba-powder]")
raw("wax-o-carnauba-wax", "wax-o-wax", "e[carnauba]")
raw("wax-o-coconut-wax", "wax-o-wax", "f[coconut]")
raw("wax-o-glycerine", "wax-o-chemistry", "e[glycerine]", {fuel_categories = {"chemical"}, fuel_value = "2MJ"})
raw("wax-o-coir-composite", "wax-o-chemistry", "f[coir-composite]", {stack_size = 50})
raw("wax-o-coconut-container-candle", "wax-o-candles", "e[coconut]", {stack_size = 50, fuel_categories = {"chemical"}, fuel_value = "4MJ"})

local liquid = lib.simple_fluid
liquid("wax-o-coconut-oil", "wax-o-oils", "d[coconut]", {0.92, 0.88, 0.70}, {1.0, 0.98, 0.88})
liquid("wax-o-molten-coconut-rapeseed-wax", "wax-o-wax", "f[coconut]-m", {0.92, 0.86, 0.70}, {1.0, 0.97, 0.86})
liquid("wax-o-molten-carnauba-wax", "wax-o-wax", "e[carnauba]-m", {0.75, 0.70, 0.35}, {0.95, 0.90, 0.55})
liquid("wax-o-biodiesel", "wax-o-oils", "e[biodiesel]", {0.80, 0.62, 0.15}, {1.0, 0.82, 0.35}, {fuel_value = "1MJ"})
liquid("wax-o-bio-lubricant", "wax-o-oils", "f[bio-lubricant]", {0.45, 0.55, 0.15}, {0.70, 0.80, 0.30})

---------------------------------------------------------------- machines

local box = lib.fluid_box
lib.machine{
  name = "wax-o-copra-dryer", size = 3, order = "i[copra-dryer]", burner = true, energy = "120kW",
  categories = {"wax-o-drying"}, light_shift = {0, -0.4},
}
lib.machine{
  name = "wax-o-charcoal-kiln", size = 3, order = "j[charcoal-kiln]", burner = true, energy = "200kW",
  categories = {"wax-o-charcoal"}, light_shift = {0, -0.6},
  -- steam activation needs water
  fluid_boxes = {box(W, "input", {-1, 0})},
}
lib.machine{
  name = "wax-o-biodiesel-reactor", size = 3, order = "k[biodiesel-reactor]", energy = "150kW",
  categories = {"wax-o-transesterification"}, light_shift = {1.0, -1.6},
  fluid_boxes = {box(W, "input", {-1, 0}), box(N, "input", {0, -1}), box(E, "output", {1, 0})},
}

-- Biomass boiler (3x3): burns straw, hulls, oilcake, shells and charcoal.
local function sprite4(name)
  local layers = {lib.layer(name, ""), lib.layer(name, "-shadow", {draw_as_shadow = true})}
  return layers
end

local boiler = table.deepcopy(data.raw.boiler["boiler"])
boiler.name = "wax-o-biomass-boiler"
boiler.icon = lib.icon("wax-o-biomass-boiler")
boiler.icon_size = 64
boiler.icons = nil
boiler.minable = {mining_time = 0.3, result = "wax-o-biomass-boiler"}
boiler.fast_replaceable_group = nil
boiler.next_upgrade = nil
boiler.collision_box = {{-1.2, -1.2}, {1.2, 1.2}}
boiler.selection_box = {{-1.5, -1.5}, {1.5, 1.5}}
boiler.fluid_box.pipe_connections = {
  {flow_direction = "input-output", direction = W, position = {-1, 0}},
  {flow_direction = "input-output", direction = E, position = {1, 0}},
}
boiler.output_fluid_box.pipe_connections = {{flow_direction = "output", direction = N, position = {0, -1}}}
boiler.energy_source.smoke = nil
boiler.circuit_connector = nil
boiler.water_reflection = nil
local boiler_picture = {
  structure = {layers = sprite4("wax-o-biomass-boiler")},
  fire_glow = lib.layer("wax-o-biomass-boiler", "-glow", {draw_as_glow = true, blend_mode = "additive"}),
}
boiler.pictures = {north = boiler_picture, east = boiler_picture, south = boiler_picture, west = boiler_picture}

-- Biodiesel generator (3x3): an engine running on biodiesel.
local generator = {
  type = "generator",
  name = "wax-o-biodiesel-generator",
  icon = lib.icon("wax-o-biodiesel-generator"),
  icon_size = 64,
  flags = {"placeable-neutral", "player-creation"},
  minable = {mining_time = 0.3, result = "wax-o-biodiesel-generator"},
  max_health = 400,
  corpse = "medium-remnants",
  dying_explosion = "steam-engine-explosion",
  collision_box = {{-1.2, -1.2}, {1.2, 1.2}},
  selection_box = {{-1.5, -1.5}, {1.5, 1.5}},
  effectivity = 0.9,
  fluid_usage_per_tick = 1,
  maximum_temperature = 100,
  burns_fluid = true,
  scale_fluid_usage = true,
  max_power_output = "1MW",
  fluid_box = {
    volume = 200,
    pipe_covers = pipecoverspictures(),
    pipe_connections = {
      {flow_direction = "input-output", direction = W, position = {-1, 0}},
      {flow_direction = "input-output", direction = E, position = {1, 0}},
    },
    production_type = "input",
    filter = "wax-o-biodiesel",
  },
  energy_source = {type = "electric", usage_priority = "secondary-output"},
  pictures = (function()
    local anim = {animation = {layers = sprite4("wax-o-biodiesel-generator")}}
    return {north = anim, east = anim, south = anim, west = anim}
  end)(),
  working_sound = table.deepcopy(data.raw.generator["steam-engine"].working_sound),
  impact_category = "metal-large",
}

data:extend({
  boiler, generator,
  {type = "item", name = "wax-o-biomass-boiler", icon = lib.icon("wax-o-biomass-boiler"), icon_size = 64,
   subgroup = "wax-o-energy", order = "a", place_result = "wax-o-biomass-boiler", stack_size = 20},
  {type = "item", name = "wax-o-biodiesel-generator", icon = lib.icon("wax-o-biodiesel-generator"), icon_size = 64,
   subgroup = "wax-o-energy", order = "b", place_result = "wax-o-biodiesel-generator", stack_size = 20},
})

---------------------------------------------------------------- recipes

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  if params.main_product and not params.icon and not params.icons and not data.raw.item[params.name] then
    params.icon, params.icon_size = lib.icon(params.main_product), 64
  end
  return params
end

local catalyst = {type = "item", name = "wax-o-copper-catalyst", amount = 1, independent_probability = 0.8, ignored_by_productivity = 1}

local recipes = {
  -- machines
  recipe{name = "wax-o-copra-dryer", energy_required = 3, ingredients = {item("wax-o-ozokerite", 10), item("iron-plate", 10), item("stone-brick", 10), item("wax-o-straw", 10)}, results = {item("wax-o-copra-dryer", 1)}},
  recipe{name = "wax-o-charcoal-kiln", energy_required = 4, ingredients = {item("stone-brick", 30), item("iron-plate", 10), item("pipe", 5)}, results = {item("wax-o-charcoal-kiln", 1)}},
  recipe{name = "wax-o-biomass-boiler", energy_required = 3, ingredients = {item("boiler", 1), item("wax-o-ozokerite", 10), item("copper-plate", 10)}, results = {item("wax-o-biomass-boiler", 1)}},
  recipe{name = "wax-o-biodiesel-reactor", energy_required = 5, ingredients = {item("steel-plate", 10), item("pipe", 15), item("electronic-circuit", 10), item("wax-o-ozokerite", 10)}, results = {item("wax-o-biodiesel-reactor", 1)}},
  recipe{name = "wax-o-biodiesel-generator", energy_required = 5, ingredients = {item("steam-engine", 1), item("steel-plate", 10), item("electronic-circuit", 5), item("wax-o-coir-composite", 5)}, results = {item("wax-o-biodiesel-generator", 1)}},

  -- coconut: husk and shell off, the meat dried into copra, pressed into oil
  recipe{name = "wax-o-crack-coconut", categories = {"wax-o-hulling"}, energy_required = 2, subgroup = "wax-o-coast", order = "a1",
         ingredients = {item("wax-o-coconut", 2)},
         results = {item("wax-o-coconut-meat", 4), item("wax-o-coir", 2), item("wax-o-coconut-shell", 2)}},
  recipe{name = "wax-o-dry-copra", categories = {"wax-o-drying"}, energy_required = 6, subgroup = "wax-o-coast", order = "e1",
         ingredients = {item("wax-o-coconut-meat", 4)}, results = {item("wax-o-copra", 2)}},
  recipe{name = "wax-o-press-copra", categories = {"wax-o-pressing"}, energy_required = 4, subgroup = "wax-o-oils", order = "d1",
         ingredients = {item("wax-o-copra", 10)}, results = {fluid("wax-o-coconut-oil", 60), item("wax-o-oilcake", 4)}},
  recipe{name = "wax-o-hydrogenate-coconut-oil", categories = {"wax-o-hydrogenation"}, energy_required = 5, subgroup = "wax-o-wax", order = "f1",
         ingredients = {fluid("wax-o-coconut-oil", 40), fluid("wax-o-hydrogen", 15), item("wax-o-copper-catalyst", 1)},
         results = {item("wax-o-coconut-wax", 4), catalyst}, main_product = "wax-o-coconut-wax"},
  -- coconut wax is too soft alone: the classic blend with rapeseed wax
  recipe{name = "wax-o-melt-coconut-rapeseed-wax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-wax", order = "f2",
         ingredients = {item("wax-o-coconut-wax", 2), item("wax-o-rapeseed-wax", 2)},
         results = {fluid("wax-o-molten-coconut-rapeseed-wax", 40, {temperature = 60})}},
  recipe{name = "wax-o-coconut-container-candle", categories = {"wax-o-pouring"}, energy_required = 5,
         ingredients = {fluid("wax-o-molten-coconut-rapeseed-wax", 15, {minimum_temperature = 50, maximum_temperature = 75}),
                        item("wax-o-rush-wick", 1), item("wax-o-coconut-shell", 1)},
         results = {item("wax-o-coconut-container-candle", 1)}},

  -- shells: charcoal, then steam-activated carbon, a better bleaching agent
  recipe{name = "wax-o-shell-charcoal", categories = {"wax-o-charcoal"}, energy_required = 8, subgroup = "wax-o-coast", order = "f1",
         ingredients = {item("wax-o-coconut-shell", 5)}, results = {item("wax-o-shell-charcoal", 2)}},
  recipe{name = "wax-o-activated-carbon", categories = {"wax-o-charcoal"}, energy_required = 6, subgroup = "wax-o-chemistry", order = "a2",
         ingredients = {item("wax-o-shell-charcoal", 2), fluid("water", 20)}, results = {item("wax-o-activated-carbon", 1)}},
  recipe{name = "wax-o-refine-soy-oil-carbon", categories = {"wax-o-oil-refining"}, energy_required = 4, subgroup = "wax-o-oils", order = "a2b",
         icon = lib.icon("wax-o-soy-oil"), icon_size = 64,
         ingredients = {fluid("wax-o-crude-soy-oil", 50), fluid("water", 20), item("wax-o-activated-carbon", 1)},
         results = {fluid("wax-o-soy-oil", 49)}},
  recipe{name = "wax-o-refine-rapeseed-oil-carbon", categories = {"wax-o-oil-refining"}, energy_required = 4, subgroup = "wax-o-oils", order = "b2b",
         icon = lib.icon("wax-o-rapeseed-oil"), icon_size = 64,
         ingredients = {fluid("wax-o-crude-rapeseed-oil", 50), fluid("water", 20), item("wax-o-activated-carbon", 1)},
         results = {fluid("wax-o-rapeseed-oil", 49)}},

  -- carnauba: leaves dried in the sun, beaten for their wax powder, melted and filtered, cast
  recipe{name = "wax-o-dry-carnauba-leaves", categories = {"wax-o-drying"}, energy_required = 5, subgroup = "wax-o-coast", order = "i1",
         ingredients = {item("wax-o-carnauba-leaves", 10)}, results = {item("wax-o-dried-carnauba-leaves", 10)}},
  recipe{name = "wax-o-thresh-carnauba-leaves", categories = {"wax-o-hulling"}, energy_required = 3, subgroup = "wax-o-coast", order = "j1",
         ingredients = {item("wax-o-dried-carnauba-leaves", 10)}, results = {item("wax-o-carnauba-powder", 3), item("wax-o-straw", 4)}},
  recipe{name = "wax-o-melt-carnauba-powder", categories = {"wax-o-melting"}, energy_required = 4, subgroup = "wax-o-wax", order = "e1",
         ingredients = {item("wax-o-carnauba-powder", 4)}, results = {fluid("wax-o-molten-carnauba-wax", 30, {temperature = 92})}},
  recipe{name = "wax-o-cast-carnauba-wax", categories = {"wax-o-pouring"}, energy_required = 3, subgroup = "wax-o-wax", order = "e2",
         ingredients = {fluid("wax-o-molten-carnauba-wax", 20, {minimum_temperature = 85, maximum_temperature = 100})},
         results = {item("wax-o-carnauba-wax", 2)}},
  -- a pinch of carnauba hardens three pillars and makes them shine
  recipe{name = "wax-o-rapeseed-pillar-candle-carnauba", categories = {"wax-o-pouring"}, energy_required = 12,
         icon = lib.icon("wax-o-rapeseed-pillar-candle"), icon_size = 64, subgroup = "wax-o-candles", order = "c2",
         ingredients = {fluid("wax-o-molten-rapeseed-wax", 75, {minimum_temperature = 60, maximum_temperature = 85}),
                        item("wax-o-rush-wick", 3), item("wax-o-carnauba-wax", 1)},
         results = {item("wax-o-rapeseed-pillar-candle", 3)}},

  -- energy and materials
  recipe{name = "wax-o-coir-composite", energy_required = 2, ingredients = {item("wax-o-coir", 4), item("wax-o-glycerine", 1)}, results = {item("wax-o-coir-composite", 2)}},
  -- partial hydrogenation keeps rapeseed oil from going rancid in a gearbox
  recipe{name = "wax-o-bio-lubricant", categories = {"wax-o-transesterification"}, energy_required = 4, subgroup = "wax-o-oils", order = "f1",
         ingredients = {fluid("wax-o-rapeseed-oil", 40), fluid("wax-o-hydrogen", 10)}, results = {fluid("wax-o-bio-lubricant", 30)}},
  recipe{name = "wax-o-lubricant-from-bio", categories = {"wax-o-transesterification"}, energy_required = 2, subgroup = "wax-o-oils", order = "f2",
         icon = "__base__/graphics/icons/fluid/lubricant.png", icon_size = 64,
         ingredients = {fluid("wax-o-bio-lubricant", 20)}, results = {fluid("lubricant", 20)}},
}

local biofuel_recipes = {"wax-o-biodiesel-reactor", "wax-o-bio-lubricant", "wax-o-lubricant-from-bio",
                         "wax-o-biodiesel-generator", "wax-o-coir-composite"}
if has_ethanol then
  -- transesterification: oil + ethanol gives biodiesel, glycerine settles out
  table.insert(recipes, recipe{name = "wax-o-biodiesel-from-rapeseed", categories = {"wax-o-transesterification"}, energy_required = 4,
    subgroup = "wax-o-oils", order = "e1", ingredients = {fluid("wax-o-rapeseed-oil", 50), fluid("wax-o-ethanol", 10)},
    results = {fluid("wax-o-biodiesel", 45), item("wax-o-glycerine", 1)}, main_product = "wax-o-biodiesel"})
  table.insert(recipes, recipe{name = "wax-o-biodiesel-from-coconut", categories = {"wax-o-transesterification"}, energy_required = 4,
    subgroup = "wax-o-oils", order = "e2", ingredients = {fluid("wax-o-coconut-oil", 50), fluid("wax-o-ethanol", 10)},
    results = {fluid("wax-o-biodiesel", 45), item("wax-o-glycerine", 1)}, main_product = "wax-o-biodiesel"})
  table.insert(biofuel_recipes, "wax-o-biodiesel-from-rapeseed")
  table.insert(biofuel_recipes, "wax-o-biodiesel-from-coconut")
else
  -- without ethanol (bees module absent): fat splitting, oil + hot water gives glycerine
  table.insert(recipes, recipe{name = "wax-o-glycerine-from-oil", categories = {"wax-o-transesterification"}, energy_required = 4,
    subgroup = "wax-o-chemistry", order = "e1", ingredients = {fluid("wax-o-coconut-oil", 30), fluid("water", 20)},
    results = {item("wax-o-glycerine", 1)}})
  table.insert(biofuel_recipes, "wax-o-glycerine-from-oil")
end
data:extend(recipes)

---------------------------------------------------------------- technologies

local function tech(params)
  local effects = {}
  for _, name in pairs(params.recipes) do table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  local prerequisites = {}
  for _, name in pairs(params.prerequisites) do
    -- kept even if defined later in this batch; data.lua drops the missing ones
    table.insert(prerequisites, name)
  end
  return {
    type = "technology",
    name = params.name,
    icon = G .. "technology/" .. (params.icon or params.name) .. ".png",
    icon_size = 256,
    effects = effects,
    prerequisites = prerequisites,
    unit = {count = params.count, time = 20, ingredients = {{"automation-science-pack", 1}, {"wax-o-candle-pack", 1}}},
    order = "z[wax-o]-" .. params.name,
  }
end

data:extend({
  tech{
    name = "wax-o-coconut", count = 50, prerequisites = {"wax-o-hydrogenation", "wax-o-rapeseed-wax"},
    recipes = {"wax-o-crack-coconut", "wax-o-copra-dryer", "wax-o-dry-copra", "wax-o-press-copra",
               "wax-o-hydrogenate-coconut-oil", "wax-o-melt-coconut-rapeseed-wax", "wax-o-coconut-container-candle"},
  },
  tech{
    name = "wax-o-shell-charcoal", icon = "wax-o-coconut", count = 50, prerequisites = {"wax-o-coconut"},
    recipes = {"wax-o-charcoal-kiln", "wax-o-shell-charcoal", "wax-o-activated-carbon",
               "wax-o-refine-soy-oil-carbon", "wax-o-refine-rapeseed-oil-carbon", "wax-o-biomass-boiler"},
  },
  tech{
    name = "wax-o-carnauba", count = 60, prerequisites = {"wax-o-coconut"},
    recipes = {"wax-o-dry-carnauba-leaves", "wax-o-thresh-carnauba-leaves", "wax-o-melt-carnauba-powder",
               "wax-o-cast-carnauba-wax", "wax-o-rapeseed-pillar-candle-carnauba"},
  },
  tech{
    name = "wax-o-biofuels", count = 100, prerequisites = {"wax-o-coconut", "wax-o-fermentation"},
    recipes = biofuel_recipes,
  },
})
