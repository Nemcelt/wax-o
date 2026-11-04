-- Wax-O's declaration to Duo Stars (..\duo-stars\docs\ADDONS.md): Duo Stars
-- applies it in its data-final-fixes.
--   * Wax-O is the starting planet; it opens again to platforms once Lumen is
--     surveyed (act III), and its lost-wax casting research is required to
--     discover the inner planets and their satellites.
--   * The Logicire is made and placed on Wax-O only; no other belt, underground,
--     splitter or loader can be made there.
local lib = require("prototypes.lib")

local auto, logistic, chemical, space =
  "automation-science-pack", "logistic-science-pack", "chemical-science-pack", "space-science-pack"

data:extend({
  {
    -- travel back to Wax-O by space platform (prerequisites: from Duo Stars)
    type = "technology",
    name = "planet-discovery-wax-o",
    icons = {{icon = lib.G .. "planets/wax-o.png", icon_size = 64}},
    essential = true,
    effects = {{type = "unlock-space-location", space_location = "wax-o", use_icon_overlay_constant = true}},
    prerequisites = {"space-platform-thruster"},
    unit = {count = 300, time = 30, ingredients = {{auto, 1}, {logistic, 1}, {chemical, 1}, {space, 1}}},
    order = "z[wax-o]-y[discovery]",
  },
  {
    -- Act III. Milestone 8 brings the foundry and the Cirière pack; until then
    -- the gate is researched with what Wax-O already makes.
    type = "technology",
    name = "wax-o-lost-wax-casting",
    icon = lib.G .. "technology/wax-o-workshop-science.png",
    icon_size = 256,
    essential = true,
    effects = {{type = "nothing", effect_description = {"wax-o-world.lost-wax-casting-effect"}}},
    prerequisites = {"planet-discovery-wax-o", "wax-o-workshop-science"},
    unit = {count = 500, time = 30, ingredients = {{auto, 1}, {logistic, 1}, {chemical, 1}, {space, 1},
                                                   {"wax-o-workshop-pack", 1}}},
    order = "z[wax-o]-z[lost-wax-casting]",
  },
})

local logicire = {"wax-o-ceresin-belt", "wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter"}

DuoStars.register_world{
  name = "wax-o",
  start = true,
  visits = {
    {after = "lumen", discovery = "planet-discovery-wax-o", gate = "wax-o-lost-wax-casting", opens = "inner-planets"},
  },
  local_only = {recipes = logicire, entities = logicire},
  forbidden = {entity_types = {"transport-belt", "underground-belt", "splitter", "loader", "loader-1x1",
                               "lane-splitter", "linked-belt"}},
}
