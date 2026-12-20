-- Raw materials, molten wax, wicks and candles of the first workshop.
local G = "__wax-o__/graphics/"

local function icon(name)
  return G .. "icons/" .. name .. ".png"
end

local ozokerite = table.deepcopy(data.raw.item["iron-ore"])
ozokerite.name = "wax-o-ozokerite"
ozokerite.icon = icon("wax-o-ozokerite")
ozokerite.icon_size = 64
ozokerite.icons = nil
ozokerite.pictures = nil
ozokerite.subgroup = "wax-o-raw"
ozokerite.order = "a[ozokerite]"
-- mineral wax burns: the planet's first fuel, since it has no coal
ozokerite.fuel_categories = {"chemical"}
ozokerite.fuel_value = "3MJ"
ozokerite.stack_size = 50

data:extend({
  ozokerite,
  {
    type = "item",
    name = "wax-o-rush",
    icon = icon("wax-o-rush"),
    icon_size = 64,
    subgroup = "wax-o-raw",
    order = "b[rush]",
    plant_result = "wax-o-rush-plant",
    place_result = "wax-o-rush-plant",
    fuel_categories = {"chemical"},
    fuel_value = "1MJ",
    stack_size = 100,
  },
  {
    type = "fluid",
    name = "wax-o-molten-ozokerite",
    icon = icon("wax-o-molten-ozokerite"),
    icon_size = 64,
    subgroup = "wax-o-wax",
    order = "a[ozokerite]",
    default_temperature = 20,
    max_temperature = 120,
    heat_capacity = "1kJ",
    base_color = {0.70, 0.42, 0.14},
    flow_color = {1.00, 0.74, 0.36},
  },
  {
    type = "item",
    name = "wax-o-rush-wick",
    icon = icon("wax-o-rush-wick"),
    icon_size = 64,
    subgroup = "wax-o-wicks",
    order = "a[rush]",
    stack_size = 200,
  },
  {
    type = "item",
    name = "wax-o-ozokerite-candle",
    icon = icon("wax-o-ozokerite-candle"),
    icon_size = 64,
    subgroup = "wax-o-candles",
    order = "a[ozokerite]",
    -- a candle is fuel too, if an expensive one
    fuel_categories = {"chemical"},
    fuel_value = "4MJ",
    stack_size = 50,
  },
})
