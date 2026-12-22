-- Module "bees" (milestone 3): the apiaries, heart of the fields.
--
-- Real beekeeping, step by step:
--   wild hives (straw skeps on the plains) give the first bee colonies;
--   a beehive fills empty frames with honeycomb, faster when rapeseed and
--   sunflowers flower nearby (scripts/bees.lua), and pollinates the crops
--   around it so they grow faster;
--   the honey house uncaps the frames and spins the honey out (centrifuge):
--   honey, wax cappings, and the frames come back empty;
--   the solar wax melter (cérificateur solaire) melts cappings into raw
--   beeswax, and bleaches yellow beeswax white in the sun, by day only;
--   raw beeswax is washed and filtered into yellow beeswax;
--   the fermenter turns honey into mead, and mead into ethanol;
--   propolis and pollen are byproducts: propolis tincture heals, pollen
--   (as bee bread) feeds a stronger hive season.
-- Honey never spoils, as in real life.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local E, N, W = defines.direction.east, defines.direction.north, defines.direction.west
local box = lib.fluid_box

data:extend({
  {type = "item-subgroup", name = "wax-o-bees", group = "wax-o", order = "a5"},
  {type = "recipe-category", name = "wax-o-beekeeping"},
  {type = "recipe-category", name = "wax-o-honey-extraction"},
  {type = "recipe-category", name = "wax-o-solar"},
  {type = "recipe-category", name = "wax-o-fermentation"},
})

---------------------------------------------------------------- machines

-- Beehive: no power, the bees work; the script speeds it up with flowers
-- and stops it when no flower is in reach.
lib.machine{
  name = "wax-o-beehive", size = 2, order = "i[beehive]", energy = "1kW",
  categories = {"wax-o-beekeeping"}, light_shift = {0.6, -1.0}, speed = 0.5,
  subgroup = "wax-o-bees",
}
lib.machine{
  name = "wax-o-honey-house", size = 3, order = "j[honey-house]", energy = "90kW",
  categories = {"wax-o-honey-extraction"}, light_shift = {-1.0, -1.2},
  subgroup = "wax-o-bees",
  fluid_boxes = {box(W, "input", {-1, 0}), box(E, "output", {1, 0})},
}
-- The sun melts the wax: no power, the script stops it at night.
lib.machine{
  name = "wax-o-solar-wax-melter", size = 2, order = "k[solar-wax-melter]", energy = "1kW",
  categories = {"wax-o-solar"}, light_shift = {0, -0.6},
  subgroup = "wax-o-bees",
}
lib.machine{
  name = "wax-o-fermenter", size = 3, order = "l[fermenter]", energy = "60kW",
  categories = {"wax-o-fermentation"}, light_shift = {1.0, -1.4},
  subgroup = "wax-o-bees",
  -- both inputs on the same side, one tile apart
  fluid_boxes = {box(W, "input", {-1, -1}), box(W, "input", {-1, 1}), box(E, "output", {1, 0})},
}
for _, name in pairs({"wax-o-beehive", "wax-o-solar-wax-melter"}) do
  local machine = data.raw["assembling-machine"][name]
  machine.energy_source = {type = "void"}
  machine.allowed_effects = {"speed", "productivity", "quality"}
end
-- no machine noise for the hives and the solar melter (a buzzing sound is still to make)
data.raw["assembling-machine"]["wax-o-beehive"].working_sound = nil
data.raw["assembling-machine"]["wax-o-solar-wax-melter"].working_sound = nil

---------------------------------------------------------------- wild hives

-- Straw skeps on the plains: the first colonies are caught here.
local skep_pictures = {}
for i = 1, 2 do
  local key = "wax-o-wild-hive-" .. i
  if lib.sprites[key] then
    table.insert(skep_pictures, {layers = {
      lib.layer(key, "", nil, "wax-o-wild-hive"),
      lib.layer(key, "-shadow", {draw_as_shadow = true}, "wax-o-wild-hive"),
    }})
  end
end
data:extend({
  {
    type = "simple-entity",
    name = "wax-o-wild-hive",
    icon = lib.icon("wax-o-wild-hive"),
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid"},
    subgroup = "grass",
    order = "z[wax-o]-b",
    collision_box = {{-0.4, -0.4}, {0.4, 0.4}},
    selection_box = {{-0.6, -0.9}, {0.6, 0.5}},
    map_color = {0.85, 0.65, 0.20},
    minable = {
      mining_particle = "wooden-particle",
      mining_time = 2,
      results = {
        item("wax-o-bee-colony", 1),
        {type = "item", name = "wax-o-cappings", amount_min = 2, amount_max = 5},
        {type = "item", name = "wax-o-propolis", amount = 1, independent_probability = 0.5},
      },
    },
    max_health = 30,
    render_layer = "object",
    pictures = skep_pictures,
    autoplace = {
      control = "wax-o-wild-crops",
      order = "b[wax-o-wild-hive]",
      probability_expression = "0.006 * (wax_o_plains > 0.3)",
      tile_restriction = {"wax-o-fertile-soil"},
    },
  },
})
local settings = data.raw.planet["wax-o"].map_gen_settings.autoplace_settings
settings.entity.settings["wax-o-wild-hive"] = {}

---------------------------------------------------------------- items and fluids

local raw = lib.simple_item
raw("wax-o-bee-colony", "wax-o-bees", "a[colony]", {stack_size = 10})
raw("wax-o-empty-frame", "wax-o-bees", "b[frame]-a", {stack_size = 50})
raw("wax-o-honeycomb-frame", "wax-o-bees", "b[frame]-b", {stack_size = 50})
raw("wax-o-foundation-sheet", "wax-o-bees", "b[frame]-c")
raw("wax-o-cappings", "wax-o-bees", "c[cappings]")
raw("wax-o-raw-beeswax", "wax-o-bees", "d[beeswax]-a")
raw("wax-o-beeswax", "wax-o-wax", "e[beeswax]-a")
raw("wax-o-white-beeswax", "wax-o-wax", "e[beeswax]-b")
raw("wax-o-propolis", "wax-o-bees", "f[propolis]")
raw("wax-o-pollen", "wax-o-bees", "g[pollen]")

local candle = {stack_size = 50, fuel_categories = {"chemical"}, fuel_value = "4MJ"}
raw("wax-o-beeswax-taper", "wax-o-candles", "e[beeswax]-a", candle)
raw("wax-o-beeswax-pillar-candle", "wax-o-candles", "e[beeswax]-b", candle)
raw("wax-o-rolled-beeswax-candle", "wax-o-candles", "e[beeswax]-c", candle)

lib.simple_fluid("wax-o-honey", "wax-o-bees", "h[honey]", {0.85, 0.52, 0.06}, {1.0, 0.75, 0.20})
lib.simple_fluid("wax-o-mead", "wax-o-bees", "i[mead]", {0.75, 0.50, 0.15}, {0.95, 0.75, 0.35})
lib.simple_fluid("wax-o-ethanol", "wax-o-chemistry", "e[ethanol]", {0.75, 0.82, 0.85}, {0.95, 0.98, 1.0})
lib.simple_fluid("wax-o-molten-beeswax", "wax-o-wax", "e[beeswax]-m", {0.90, 0.68, 0.18}, {1.0, 0.86, 0.45})

-- Capsules: honey and propolis tincture heal, like raw fish.
local fish = data.raw.capsule["raw-fish"]
local function healing(name, order, heal, cooldown)
  local capsule = {
    type = "capsule",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = "wax-o-bees",
    order = order,
    stack_size = 50,
    capsule_action = table.deepcopy(fish.capsule_action),
  }
  local action = capsule.capsule_action.attack_parameters
  action.cooldown = cooldown
  for _, effect in pairs(action.ammo_type.action.action_delivery.target_effects) do
    if effect.type == "damage" then effect.damage = {type = "physical", amount = -heal} end
  end
  data:extend({capsule})
end
healing("wax-o-honey-pot", "j[honey-pot]", 80, 30)
healing("wax-o-propolis-tincture", "k[tincture]", 150, 45)

---------------------------------------------------------------- recipes

local function recipe(params)
  params.type = "recipe"
  if params.enabled == nil then params.enabled = false end
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  if params.main_product and not params.icon and not params.icons and not data.raw.item[params.name] then
    params.icon, params.icon_size = lib.icon(params.main_product), 64
  end
  return params
end

local pour = function(amount) return {minimum_temperature = 70, maximum_temperature = 80} end

data:extend({
  -- equipment
  recipe{name = "wax-o-beehive", energy_required = 4,
         ingredients = {item("wax-o-bee-colony", 1), item("iron-plate", 6), item("wax-o-straw", 10), item("wax-o-ozokerite", 5)},
         results = {item("wax-o-beehive", 1)}},
  recipe{name = "wax-o-honey-house", energy_required = 5,
         ingredients = {item("iron-plate", 20), item("iron-gear-wheel", 10), item("pipe", 6), item("electronic-circuit", 5)},
         results = {item("wax-o-honey-house", 1)}},
  recipe{name = "wax-o-solar-wax-melter", energy_required = 3,
         ingredients = {item("iron-plate", 6), item("wax-o-straw", 6), item("stone-brick", 4), item("copper-plate", 4)},
         results = {item("wax-o-solar-wax-melter", 1)}},
  recipe{name = "wax-o-fermenter", energy_required = 5,
         ingredients = {item("iron-plate", 15), item("copper-plate", 15), item("pipe", 10), item("electronic-circuit", 5)},
         results = {item("wax-o-fermenter", 1)}},
  -- frames: no wood on Wax-O, iron and dried rushes instead
  recipe{name = "wax-o-empty-frame", energy_required = 1,
         ingredients = {item("iron-stick", 2), item("wax-o-rush", 2)},
         results = {item("wax-o-empty-frame", 2)}},

  -- the hive: a season fills a frame; bee bread (pollen) makes a stronger one
  recipe{name = "wax-o-hive-season", categories = {"wax-o-beekeeping"}, energy_required = 40, subgroup = "wax-o-bees", order = "b",
         ingredients = {item("wax-o-empty-frame", 1)},
         results = {item("wax-o-honeycomb-frame", 1),
                    {type = "item", name = "wax-o-pollen", amount = 1, independent_probability = 0.3},
                    {type = "item", name = "wax-o-propolis", amount = 1, independent_probability = 0.1}},
         main_product = "wax-o-honeycomb-frame", allow_productivity = true},
  recipe{name = "wax-o-hive-season-bee-bread", categories = {"wax-o-beekeeping"}, energy_required = 25, subgroup = "wax-o-bees", order = "b2",
         ingredients = {item("wax-o-empty-frame", 1), item("wax-o-pollen", 1)},
         results = {item("wax-o-honeycomb-frame", 1),
                    {type = "item", name = "wax-o-propolis", amount = 1, independent_probability = 0.15}},
         main_product = "wax-o-honeycomb-frame", allow_productivity = true},

  -- honey house: uncap and spin; the frames go back to the hives
  recipe{name = "wax-o-extract-honey", categories = {"wax-o-honey-extraction"}, energy_required = 6, subgroup = "wax-o-bees", order = "h",
         ingredients = {item("wax-o-honeycomb-frame", 4)},
         results = {fluid("wax-o-honey", 40), item("wax-o-cappings", 3), item("wax-o-empty-frame", 4)},
         main_product = "wax-o-honey"},
  -- washing and filtering the raw wax: water carries away honey and debris
  recipe{name = "wax-o-filter-beeswax", categories = {"wax-o-honey-extraction"}, energy_required = 4, subgroup = "wax-o-wax", order = "e1",
         ingredients = {item("wax-o-raw-beeswax", 4), fluid("water", 20)},
         results = {item("wax-o-beeswax", 3)}},

  -- the sun's work, by day
  recipe{name = "wax-o-render-cappings", categories = {"wax-o-solar"}, energy_required = 10, subgroup = "wax-o-bees", order = "d",
         ingredients = {item("wax-o-cappings", 4)},
         results = {item("wax-o-raw-beeswax", 3)}},
  recipe{name = "wax-o-bleach-beeswax", categories = {"wax-o-solar"}, energy_required = 30, subgroup = "wax-o-wax", order = "e2",
         ingredients = {item("wax-o-beeswax", 2)},
         results = {item("wax-o-white-beeswax", 2)}},

  -- melting and pouring
  recipe{name = "wax-o-melt-beeswax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-wax", order = "e3",
         ingredients = {item("wax-o-beeswax", 4)}, results = {fluid("wax-o-molten-beeswax", 40, {temperature = 75})}},
  recipe{name = "wax-o-melt-white-beeswax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-wax", order = "e4",
         ingredients = {item("wax-o-white-beeswax", 4)}, results = {fluid("wax-o-molten-beeswax", 40, {temperature = 75})},
         icon = lib.icon("wax-o-white-beeswax"), icon_size = 64},
  recipe{name = "wax-o-beeswax-taper", categories = {"wax-o-pouring"}, energy_required = 3,
         ingredients = {fluid("wax-o-molten-beeswax", 10, pour()), item("wax-o-rush-wick", 1)},
         results = {item("wax-o-beeswax-taper", 1)}},
  recipe{name = "wax-o-beeswax-pillar-candle", categories = {"wax-o-pouring"}, energy_required = 6,
         ingredients = {fluid("wax-o-molten-beeswax", 25, pour()), item("wax-o-rush-wick", 1)},
         results = {item("wax-o-beeswax-pillar-candle", 1)}},
  -- foundation sheets, rolled by hand around a wick: no melting needed
  recipe{name = "wax-o-foundation-sheet", energy_required = 2,
         ingredients = {item("wax-o-beeswax", 1)}, results = {item("wax-o-foundation-sheet", 2)}},
  recipe{name = "wax-o-rolled-beeswax-candle", energy_required = 2,
         ingredients = {item("wax-o-foundation-sheet", 2), item("wax-o-rush-wick", 1)},
         results = {item("wax-o-rolled-beeswax-candle", 1)}},

  -- honey and propolis remedies
  recipe{name = "wax-o-honey-pot", categories = {"wax-o-pouring"}, energy_required = 2,
         ingredients = {fluid("wax-o-honey", 10), item("wax-o-stoneware-pot", 1)},
         results = {item("wax-o-honey-pot", 1)}},
  recipe{name = "wax-o-propolis-tincture", categories = {"wax-o-fermentation"}, energy_required = 10,
         ingredients = {item("wax-o-propolis", 2), fluid("wax-o-ethanol", 10)},
         results = {item("wax-o-propolis-tincture", 1)}},

  -- fermentation: honey and water (mead), then distilled into ethanol
  recipe{name = "wax-o-ferment-mead", categories = {"wax-o-fermentation"}, energy_required = 20, subgroup = "wax-o-bees", order = "i",
         ingredients = {fluid("wax-o-honey", 20), fluid("water", 30)},
         results = {fluid("wax-o-mead", 50)}},
  recipe{name = "wax-o-distil-ethanol", categories = {"wax-o-fermentation"}, energy_required = 8, subgroup = "wax-o-chemistry", order = "e",
         ingredients = {fluid("wax-o-mead", 50)},
         results = {fluid("wax-o-ethanol", 12)}},
})

---------------------------------------------------------------- technologies

local function tech(params)
  local effects = {}
  for _, name in pairs(params.recipes) do table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  local ingredients = {}
  for _, pack in pairs(params.packs) do table.insert(ingredients, {pack, 1}) end
  return {
    type = "technology",
    name = params.name,
    icon = lib.G .. "technology/" .. (params.icon or params.name) .. ".png",
    icon_size = 256,
    effects = effects,
    prerequisites = params.prerequisites,
    unit = {count = params.count, time = params.time or 20, ingredients = ingredients},
    order = "z[wax-o]-" .. params.name,
  }
end

data:extend({
  tech{
    name = "wax-o-beekeeping", count = 40, packs = {"automation-science-pack", "wax-o-candle-pack"},
    prerequisites = {"wax-o-fields", "wax-o-candle-science", "electronics"},
    recipes = {"wax-o-beehive", "wax-o-empty-frame", "wax-o-hive-season", "wax-o-hive-season-bee-bread"},
  },
  tech{
    name = "wax-o-honey-extraction", icon = "wax-o-beekeeping", count = 40,
    packs = {"automation-science-pack", "wax-o-candle-pack"}, prerequisites = {"wax-o-beekeeping"},
    recipes = {"wax-o-honey-house", "wax-o-extract-honey", "wax-o-honey-pot", "wax-o-solar-wax-melter",
               "wax-o-render-cappings"},
  },
  tech{
    name = "wax-o-beeswax-candles", icon = "wax-o-beekeeping", count = 40,
    packs = {"automation-science-pack", "wax-o-candle-pack"}, prerequisites = {"wax-o-honey-extraction"},
    recipes = {"wax-o-filter-beeswax", "wax-o-melt-beeswax", "wax-o-beeswax-taper", "wax-o-beeswax-pillar-candle"},
  },
  tech{
    name = "wax-o-white-beeswax", icon = "wax-o-beekeeping", count = 50,
    packs = {"automation-science-pack", "wax-o-candle-pack"}, prerequisites = {"wax-o-beeswax-candles"},
    recipes = {"wax-o-bleach-beeswax", "wax-o-melt-white-beeswax", "wax-o-foundation-sheet",
               "wax-o-rolled-beeswax-candle"},
  },
  tech{
    name = "wax-o-fermentation", count = 50, packs = {"automation-science-pack", "wax-o-candle-pack"},
    prerequisites = {"wax-o-honey-extraction"},
    recipes = {"wax-o-fermenter", "wax-o-ferment-mead", "wax-o-distil-ethanol", "wax-o-propolis-tincture"},
  },
})
