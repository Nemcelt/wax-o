-- Wax-O's own early science. Factorio's green science needs a belt, and
-- Duo Stars' belts cannot be made on Wax-O, so Wax-O research uses red
-- science and the candle pack instead of green; green is discovered on Nauvis,
-- as in a normal game. The candle pack is Wax-O's take on green: an inserter
-- and the planet's first candles.
local lib = require("prototypes.lib")
local item = lib.item

local base = data.raw.item["automation-science-pack"] or (data.raw.tool and data.raw.tool["automation-science-pack"])
local pack = table.deepcopy(base)
pack.name = "wax-o-candle-pack"
pack.icon = nil
pack.icons = {{icon = lib.icon("wax-o-ozokerite-candle"), icon_size = 64}}
pack.pictures = nil
pack.order = "b[logistic-science-pack]-y[wax-o-candle]"
pack.localised_name = nil
pack.localised_description = nil
data:extend({pack})
for _, lab in pairs(data.raw.lab) do
  for _, input in pairs(lab.inputs or {}) do
    if input == "automation-science-pack" then table.insert(lab.inputs, "wax-o-candle-pack") break end
  end
end

data:extend({
  {
    type = "recipe",
    name = "wax-o-candle-pack",
    enabled = false,
    energy_required = 6,
    ingredients = {item("wax-o-wax-inserter", 1), item("wax-o-ozokerite-candle", 2)},
    results = {item("wax-o-candle-pack", 1)},
  },
  {
    type = "technology",
    name = "wax-o-candle-science",
    icons = {{icon = lib.icon("wax-o-ozokerite-candle"), icon_size = 64}},
    essential = true,
    effects = {{type = "unlock-recipe", recipe = "wax-o-candle-pack"}},
    prerequisites = {"automation-science-pack"},
    unit = {count = 30, time = 10, ingredients = {{"automation-science-pack", 1}}},
    order = "a[wax-o]-z[candle-science]",
  },
})
