-- First workshop: melt ozokerite, make rush wicks, pour candles.
-- Molten wax has a temperature: the melter makes it at 75 °C and a candle
-- pours between 60 and 85 °C.

local function recipe(params)
  params.type = "recipe"
  if params.enabled == nil then params.enabled = true end
  return params
end

local function item(name, amount) return {type = "item", name = name, amount = amount} end

data:extend({
  recipe{
    name = "wax-o-melter",
    energy_required = 2,
    ingredients = {item("wax-o-ozokerite", 10), item("copper-plate", 8), item("stone-brick", 6), item("iron-gear-wheel", 4)},
    results = {item("wax-o-melter", 1)},
  },
  recipe{
    name = "wax-o-pouring-line",
    energy_required = 2,
    ingredients = {item("wax-o-ozokerite", 10), item("iron-plate", 10), item("iron-gear-wheel", 5), item("pipe", 4)},
    results = {item("wax-o-pouring-line", 1)},
  },
  recipe{
    name = "wax-o-rush-wick",
    energy_required = 1,
    ingredients = {item("wax-o-rush", 1)},
    results = {item("wax-o-rush-wick", 2)},
  },
  recipe{
    name = "wax-o-melt-ozokerite",
    icon = "__wax-o__/graphics/icons/wax-o-molten-ozokerite.png",
    icon_size = 64,
    subgroup = "wax-o-wax",
    order = "a",
    categories = {"wax-o-melting"},
    energy_required = 3.2,
    ingredients = {item("wax-o-ozokerite", 4)},
    results = {{type = "fluid", name = "wax-o-molten-ozokerite", amount = 40, temperature = 75}},
    allow_productivity = true,
  },
  recipe{
    name = "wax-o-ozokerite-candle",
    categories = {"wax-o-pouring"},
    energy_required = 4,
    ingredients = {
      {type = "fluid", name = "wax-o-molten-ozokerite", amount = 20, minimum_temperature = 60, maximum_temperature = 85},
      item("wax-o-rush-wick", 1),
    },
    results = {item("wax-o-ozokerite-candle", 1)},
    allow_productivity = true,
  },
  -- No trees on Wax-O: small poles are made with rushes instead of wood.
  recipe{
    name = "wax-o-rush-pole",
    icon = "__base__/graphics/icons/small-electric-pole.png",
    icon_size = 64,
    subgroup = "energy-pipe-distribution",
    order = "a[energy]-a[small-electric-pole]-w",
    energy_required = 0.5,
    ingredients = {item("wax-o-rush", 2), item("copper-cable", 2), item("iron-stick", 1)},
    results = {item("small-electric-pole", 2)},
  },
})
