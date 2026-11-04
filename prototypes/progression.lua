-- The first steps on Wax-O are trigger technologies, as on Vulcanus or Duo
-- Stars' satellites: what the player does unlocks what comes next.
--   1. Fossil wax      mine ozokerite          -> melter, melting ozokerite
--   2. Rushlights      mine rushes             -> rush wicks, rush poles, sealed crates, iron sticks
--   3. First pour      build a melter          -> pouring line, ozokerite candle, wax pipes
--   4. Candle making   pour 10 ozokerite candles -> candelabra, wax inserter
--   5. Logicire        pour 30 ozokerite candles -> Logicire belt, underground, splitter
-- Factorio's red science (its own trigger: craft a lab) also needs candle making.
-- Loaded last: every module's starting recipe is known by then.
local lib = require("prototypes.lib")

local function stage(name, trigger, prerequisites, recipes, icon)
  local effects = {}
  for _, recipe in pairs(recipes) do
    local r = data.raw.recipe[recipe]
    if r then
      r.enabled = false
      table.insert(effects, {type = "unlock-recipe", recipe = recipe})
    end
  end
  data:extend({{
    type = "technology",
    name = name,
    icon = icon or (lib.G .. "technology/" .. name .. ".png"),
    icon_size = icon and 64 or 256,
    essential = true,
    prerequisites = prerequisites,
    effects = effects,
    research_trigger = trigger,
    order = "a[wax-o]-" .. name,
  }})
end

stage("wax-o-fossil-wax", {type = "mine-entity", entities = {"wax-o-ozokerite"}}, nil,
  {"wax-o-melter", "wax-o-melt-ozokerite"})
stage("wax-o-rushlights", {type = "mine-entity", entities = {"wax-o-rushes"}}, nil,
  {"wax-o-rush-wick", "wax-o-rush-pole", "wax-o-sealed-crate", "iron-stick"})
stage("wax-o-first-pour", {type = "build-entity", entity = "wax-o-melter"}, {"wax-o-fossil-wax", "wax-o-rushlights"},
  {"wax-o-pouring-line", "wax-o-ozokerite-candle", "wax-o-wax-pipe", "wax-o-wax-pipe-to-ground"})
stage("wax-o-candle-making", {type = "craft-item", item = "wax-o-ozokerite-candle", count = 10}, {"wax-o-first-pour"},
  {"wax-o-candelabra-pole", "wax-o-wax-inserter"})
stage("wax-o-logicire", {type = "craft-item", item = "wax-o-ozokerite-candle", count = 30}, {"wax-o-candle-making"},
  {"wax-o-ceresin-belt", "wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter"},
  lib.icon("wax-o-ceresin-belt"))

-- no science on Wax-O before the first candles
local red = data.raw.technology["automation-science-pack"]
if red then
  red.prerequisites = red.prerequisites or {}
  table.insert(red.prerequisites, "wax-o-candle-making")
end
