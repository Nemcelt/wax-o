-- Milestone 2 recipes: from the fields to vegetable wax candles, following
-- the real process: hulling, pressing, refining (degumming, bleaching with
-- bleaching earth), winterisation for sunflower, hydrogenation of soy and
-- rapeseed oil with hydrogen and a copper catalyst, melting and pouring.
-- Each wax pours in its own temperature range.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  return params
end

local function icon_of(name) return {icon = lib.icon(name), icon_size = 64} end

local recipes = {
  -- tools of the trade
  recipe{name = "wax-o-agricultural-tower", energy_required = 10,
         subgroup = "wax-o-machines", order = "c0",
         ingredients = {item("steel-plate", 10), item("electronic-circuit", 3), item("wax-o-oilcake", 20), item("stone-brick", 10)},
         results = {item("agricultural-tower", 1)}},
  recipe{name = "wax-o-huller", energy_required = 3, ingredients = {item("iron-gear-wheel", 10), item("iron-plate", 10), item("wax-o-ozokerite", 10)}, results = {item("wax-o-huller", 1)}},
  recipe{name = "wax-o-screw-press", energy_required = 4, ingredients = {item("steel-plate", 6), item("iron-gear-wheel", 15), item("copper-plate", 10), item("wax-o-ozokerite", 15)}, results = {item("wax-o-screw-press", 1)}},
  recipe{name = "wax-o-oil-refinery", energy_required = 6, ingredients = {item("steel-plate", 15), item("pipe", 20), item("electronic-circuit", 10), item("wax-o-ozokerite", 20)}, results = {item("wax-o-oil-refinery", 1)}},
  recipe{name = "wax-o-winterisation-tank", energy_required = 5, ingredients = {item("steel-plate", 10), item("pipe", 10), item("copper-plate", 20), item("electronic-circuit", 5)}, results = {item("wax-o-winterisation-tank", 1)}},
  recipe{name = "wax-o-electrolyser", energy_required = 5, ingredients = {item("copper-plate", 20), item("copper-cable", 20), item("electronic-circuit", 5), item("wax-o-ozokerite", 10)}, results = {item("wax-o-electrolyser", 1)}},
  recipe{name = "wax-o-hydrogenator", energy_required = 6, ingredients = {item("steel-plate", 20), item("pipe", 10), item("electronic-circuit", 10), item("wax-o-ozokerite", 15)}, results = {item("wax-o-hydrogenator", 1)}},

  -- simple materials
  -- from a brick, not from stone: a furnace picks its recipe by what goes in,
  -- and stone always becomes bricks
  recipe{name = "wax-o-stoneware-pot", categories = {"smelting"}, energy_required = 3.2, ingredients = {item("stone-brick", 1)}, results = {item("wax-o-stoneware-pot", 1)}},
  recipe{name = "wax-o-bleaching-earth", energy_required = 1, ingredients = {item("stone", 2)}, results = {item("wax-o-bleaching-earth", 3)}},
  recipe{name = "wax-o-copper-catalyst", energy_required = 2, ingredients = {item("copper-plate", 2), item("stone", 1)}, results = {item("wax-o-copper-catalyst", 2)}},

  -- hulling and pressing
  recipe{name = "wax-o-dehull-soybean", categories = {"wax-o-hulling"}, energy_required = 2, subgroup = "wax-o-crops", order = "d",
         ingredients = {item("wax-o-soybean", 10)}, results = {item("wax-o-dehulled-soybean", 8), item("wax-o-hulls", 2)}},
  recipe{name = "wax-o-dehull-sunflower", categories = {"wax-o-hulling"}, energy_required = 2, subgroup = "wax-o-crops", order = "e",
         ingredients = {item("wax-o-sunflower-seed", 10)}, results = {item("wax-o-sunflower-kernel", 6), item("wax-o-hulls", 4)}},
  recipe{name = "wax-o-press-soybean", categories = {"wax-o-pressing"}, energy_required = 4, subgroup = "wax-o-oils", order = "a1",
         ingredients = {item("wax-o-dehulled-soybean", 10)}, results = {fluid("wax-o-crude-soy-oil", 20), item("wax-o-oilcake", 7)}},
  recipe{name = "wax-o-press-rapeseed", categories = {"wax-o-pressing"}, energy_required = 4, subgroup = "wax-o-oils", order = "b1",
         ingredients = {item("wax-o-rapeseed", 10)}, results = {fluid("wax-o-crude-rapeseed-oil", 40), item("wax-o-oilcake", 6)}},
  recipe{name = "wax-o-press-sunflower", categories = {"wax-o-pressing"}, energy_required = 4, subgroup = "wax-o-oils", order = "c1",
         ingredients = {item("wax-o-sunflower-kernel", 10)}, results = {fluid("wax-o-crude-sunflower-oil", 40), item("wax-o-oilcake", 5)}},

  -- refining: water for degumming, bleaching earth for colour
  recipe{name = "wax-o-refine-soy-oil", categories = {"wax-o-oil-refining"}, energy_required = 4, subgroup = "wax-o-oils", order = "a2",
         ingredients = {fluid("wax-o-crude-soy-oil", 50), fluid("water", 20), item("wax-o-bleaching-earth", 1)},
         results = {fluid("wax-o-soy-oil", 45)}},
  recipe{name = "wax-o-refine-rapeseed-oil", categories = {"wax-o-oil-refining"}, energy_required = 4, subgroup = "wax-o-oils", order = "b2",
         ingredients = {fluid("wax-o-crude-rapeseed-oil", 50), fluid("water", 20), item("wax-o-bleaching-earth", 1)},
         results = {fluid("wax-o-rapeseed-oil", 45)}},
  -- sunflower oil is dewaxed by cooling: its wax crystals are a hardener
  recipe{name = "wax-o-winterise-sunflower-oil", categories = {"wax-o-winterisation"}, energy_required = 6, subgroup = "wax-o-oils", order = "c2",
         ingredients = {fluid("wax-o-crude-sunflower-oil", 50)},
         results = {fluid("wax-o-sunflower-oil", 45), item("wax-o-sunflower-wax", 1)}, main_product = "wax-o-sunflower-oil"},

  -- hydrogenation: oil + hydrogen on a copper catalyst, mostly recovered
  recipe{name = "wax-o-electrolysis", categories = {"wax-o-electrolysis"}, energy_required = 2, subgroup = "wax-o-chemistry", order = "d",
         ingredients = {fluid("water", 30)}, results = {fluid("wax-o-hydrogen", 20)}},
  recipe{name = "wax-o-hydrogenate-soy-oil", categories = {"wax-o-hydrogenation"}, energy_required = 5, subgroup = "wax-o-wax", order = "b1",
         ingredients = {fluid("wax-o-soy-oil", 40), fluid("wax-o-hydrogen", 20), item("wax-o-copper-catalyst", 1)},
         results = {item("wax-o-soy-wax", 4), {type = "item", name = "wax-o-copper-catalyst", amount = 1, independent_probability = 0.8, ignored_by_productivity = 1}},
         main_product = "wax-o-soy-wax"},
  recipe{name = "wax-o-hydrogenate-rapeseed-oil", categories = {"wax-o-hydrogenation"}, energy_required = 5, subgroup = "wax-o-wax", order = "c1",
         ingredients = {fluid("wax-o-rapeseed-oil", 40), fluid("wax-o-hydrogen", 20), item("wax-o-copper-catalyst", 1)},
         results = {item("wax-o-rapeseed-wax", 4), {type = "item", name = "wax-o-copper-catalyst", amount = 1, independent_probability = 0.8, ignored_by_productivity = 1}},
         main_product = "wax-o-rapeseed-wax"},

  -- melting: each wax leaves the melter at its own temperature
  recipe{name = "wax-o-melt-soy-wax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-wax", order = "b2",
         ingredients = {item("wax-o-soy-wax", 4)}, results = {fluid("wax-o-molten-soy-wax", 40, {temperature = 65})}},
  recipe{name = "wax-o-melt-rapeseed-wax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-wax", order = "c2",
         ingredients = {item("wax-o-rapeseed-wax", 4)}, results = {fluid("wax-o-molten-rapeseed-wax", 40, {temperature = 70})}},

  -- pouring
  recipe{name = "wax-o-soy-jar-candle", categories = {"wax-o-pouring"}, energy_required = 5,
         ingredients = {fluid("wax-o-molten-soy-wax", 20, {minimum_temperature = 55, maximum_temperature = 80}),
                        item("wax-o-rush-wick", 1), item("wax-o-stoneware-pot", 1)},
         results = {item("wax-o-soy-jar-candle", 1)}},
  -- rapeseed wax is too soft for a pillar on its own: sunflower wax hardens it
  recipe{name = "wax-o-rapeseed-pillar-candle", categories = {"wax-o-pouring"}, energy_required = 6,
         ingredients = {fluid("wax-o-molten-rapeseed-wax", 25, {minimum_temperature = 60, maximum_temperature = 85}),
                        item("wax-o-rush-wick", 1), item("wax-o-sunflower-wax", 1)},
         results = {item("wax-o-rapeseed-pillar-candle", 1)}},
  -- soy wax and sunflower oil: a candle whose pool is poured on the skin, lukewarm
  recipe{name = "wax-o-massage-candle", categories = {"wax-o-pouring"}, energy_required = 6,
         ingredients = {fluid("wax-o-molten-soy-wax", 15, {minimum_temperature = 55, maximum_temperature = 80}),
                        fluid("wax-o-sunflower-oil", 5),
                        item("wax-o-rush-wick", 1), item("wax-o-stoneware-pot", 1)},
         results = {item("wax-o-massage-candle", 1)}},
}

-- Recipes named after a fluid get its icon (pressing, refining...)
for _, r in pairs(recipes) do
  if not r.icons and not data.raw.item[r.name] and r.main_product then
    local icon = icon_of(r.main_product)
    r.icon, r.icon_size = icon.icon, icon.icon_size
  end
end
data:extend(recipes)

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
    unit = {count = params.count, time = params.time or 15, ingredients = ingredients},
    order = "z[wax-o]-" .. params.name,
  }
end

data:extend({
  tech{
    name = "wax-o-fields", count = 25, packs = {"automation-science-pack"},
    prerequisites = {"automation", "steel-processing"},
    recipes = {"wax-o-agricultural-tower", "wax-o-huller", "wax-o-dehull-soybean", "wax-o-dehull-sunflower"},
  },
  tech{
    name = "wax-o-pressing", icon = "wax-o-fields", count = 25, packs = {"automation-science-pack"},
    prerequisites = {"wax-o-fields"},
    recipes = {"wax-o-screw-press", "wax-o-press-soybean", "wax-o-press-rapeseed", "wax-o-press-sunflower",
               "wax-o-stoneware-pot"},
  },
  tech{
    name = "wax-o-oil-refining", count = 40, packs = {"automation-science-pack"},
    prerequisites = {"wax-o-pressing", "electronics"},
    recipes = {"wax-o-oil-refinery", "wax-o-bleaching-earth", "wax-o-refine-soy-oil", "wax-o-refine-rapeseed-oil",
               "wax-o-winterisation-tank", "wax-o-winterise-sunflower-oil"},
  },
  tech{
    name = "wax-o-hydrogenation", count = 50, time = 20, packs = {"automation-science-pack", "wax-o-candle-pack"},
    prerequisites = {"wax-o-oil-refining", "wax-o-candle-science"},
    recipes = {"wax-o-electrolyser", "wax-o-electrolysis", "wax-o-copper-catalyst", "wax-o-hydrogenator",
               "wax-o-hydrogenate-soy-oil", "wax-o-melt-soy-wax", "wax-o-soy-jar-candle"},
  },
  tech{
    name = "wax-o-rapeseed-wax", icon = "wax-o-hydrogenation", count = 50, time = 20,
    packs = {"automation-science-pack", "wax-o-candle-pack"}, prerequisites = {"wax-o-hydrogenation"},
    recipes = {"wax-o-hydrogenate-rapeseed-oil", "wax-o-melt-rapeseed-wax", "wax-o-rapeseed-pillar-candle",
               "wax-o-massage-candle"},
  },
})
