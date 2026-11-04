-- Wax-O's declaration to Duo Stars (..\duo-stars\docs\ADDONS.md): Duo Stars
-- applies it in its data-final-fixes.
--   * Wax-O is the starting planet; it opens again to platforms once Lumen is
--     surveyed (act III), and its lost-wax casting research is required to
--     discover the inner planets and their satellites.
--   * Its key: titanium castings go into Duo's tier-5 frame (Magneta's
--     precision inductors into the tier-5 board).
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

-- Keys (act III, docs/MAGNETA.md): every tier-5 building of Duo Stars is a
-- frame and a control board; the frame needs Waxo's titanium casting, the board
-- Magneta's precision inductor. Duo Stars stops on an unknown item, so a key is
-- declared only once its item and Duo's recipe exist.
local function keys(item, into, amount)
  if not (data.raw.item[item] and data.raw.recipe[into]) then return nil end
  return {{item = item, into = into, amount = amount}}
end

DuoStars.register_world{
  name = "wax-o",
  start = true,
  visits = {
    {after = "lumen", discovery = "planet-discovery-wax-o", gate = "wax-o-lost-wax-casting", opens = "inner-planets"},
  },
  keys = keys("wax-o-titanium-casting", "duo-stars-frame-5", 2),
  local_only = {recipes = logicire, entities = logicire},
  forbidden = {entity_types = {"transport-belt", "underground-belt", "splitter", "loader", "loader-1x1",
                               "lane-splitter", "linked-belt"}},
}

-- Magneta, Wax-O's twin (docs/MAGNETA.md): the other starting planet. Like
-- Wax-O, it opens again after Lumen (act III), and its field mastery research
-- is the second gate of the inner planets.
if data.raw.planet["magneta"] then
  local compass = "magneta-compass-pack"
  local gate_packs = {{auto, 1}, {logistic, 1}, {chemical, 1}, {space, 1}}
  if (data.raw.tool and data.raw.tool[compass]) or data.raw.item[compass] then table.insert(gate_packs, {compass, 1}) end
  local gate_prerequisites = {"planet-discovery-magneta"}
  if data.raw.technology["magneta-rare-earths"] then table.insert(gate_prerequisites, "magneta-rare-earths") end

  data:extend({
    {
      type = "technology",
      name = "planet-discovery-magneta",
      icons = {{icon = lib.G .. "technology/planet-discovery-magneta.png", icon_size = 256}},
      essential = true,
      effects = {{type = "unlock-space-location", space_location = "magneta", use_icon_overlay_constant = true}},
      prerequisites = {"space-platform-thruster"},
      unit = {count = 300, time = 30, ingredients = {{auto, 1}, {logistic, 1}, {chemical, 1}, {space, 1}}},
      order = "z[magneta]-y[discovery]",
    },
    {
      type = "technology",
      name = "magneta-field-mastery",
      icon = lib.G .. "technology/magneta-field-mastery.png",
      icon_size = 256,
      essential = true,
      effects = {{type = "nothing", effect_description = {"wax-o-world.field-mastery-effect"}}},
      prerequisites = gate_prerequisites,
      unit = {count = 500, time = 30, ingredients = gate_packs},
      order = "z[magneta]-z[field-mastery]",
    },
  })

  DuoStars.register_world{
    name = "magneta",
    start = true,
    visits = {
      {after = "lumen", discovery = "planet-discovery-magneta", gate = "magneta-field-mastery", opens = "inner-planets"},
    },
    keys = keys("magneta-precision-inductor", "duo-stars-board-5", 2),
  }
end
