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

-- Building tiers (docs/MAGNETA.md, "Niveaux des bâtiments"): Duo Stars makes
-- tiers 2 to 6 of each chain from Duo's frames and control boards, with its
-- science (green from tier 2, so never in act I). A chain lists the buildings
-- this mod makes itself, lowest first; Duo Stars stops on an unknown building,
-- so a chain ends at its first missing one (the twin machines only exist with
-- Magneta). Buildings run by a script (beehive, solar melter, field coil) and
-- one-off buildings (Relay, silos) have no tiers.
local function machine(name)
  return data.raw["assembling-machine"][name] or data.raw.furnace[name]
end

-- Science tier of each building tier for act-III buildings, which only exist
-- once Lumen is surveyed: tiers 2 and 3 with Lumen's data, like Duo's Space
-- Age lines.
local ACT_III = {1, 4, 4, 5, 5, 6}

-- A chain is {name, ..., trade = "..."}: `trade` is the Duo trade part each
-- tier also takes (mechanics, fluids, electric, heat; ADDONS.md), nil for none.
local function tiers(group, chains, science)
  local list = {}
  for _, chain in pairs(chains) do
    local present = {}
    for _, name in ipairs(chain) do
      if not machine(name) then break end
      table.insert(present, name)
    end
    if #present > 0 then
      table.insert(list, {chain = present, group = group, science = science, trade = chain.trade})
    end
  end
  return list
end

local function concat(...)
  local all = {}
  for _, list in pairs({...}) do
    for _, value in pairs(list) do table.insert(all, value) end
  end
  return all
end

local waxo_tiers = concat(
  -- the candle workshop; the melter and the pouring line go on from their
  -- electric twins (induction melter, thermostat pouring line)
  tiers("wax-o-candle-making", {
    {"wax-o-melter", "wax-o-induction-melter", trade = "heat"},
    {"wax-o-pouring-line", "wax-o-precision-pouring-line", trade = "mechanics"},
    {"wax-o-dipping-carousel", trade = "mechanics"}, {"wax-o-blending-kettle", trade = "fluids"},
    {"wax-o-wax-cooler", trade = "fluids"}, {"wax-o-curing-cabinet", trade = "heat"},
    {"wax-o-spinning-mill", trade = "mechanics"}, {"wax-o-candle-recycler", trade = "mechanics"},
  }),
  -- seeds, oils and plant waxes; the copra dryer and the charcoal kiln stay burners
  tiers("wax-o-oils", {
    {"wax-o-huller", trade = "mechanics"}, {"wax-o-screw-press", trade = "mechanics"},
    {"wax-o-oil-refinery", trade = "fluids"}, {"wax-o-hydrogenator", trade = "fluids"},
    {"wax-o-winterisation-tank", trade = "fluids"}, {"wax-o-electrolyser", trade = "fluids"},
    {"wax-o-biodiesel-reactor", trade = "fluids"}, {"wax-o-honey-house", trade = "mechanics"},
    {"wax-o-fermenter", trade = "fluids"}, {"wax-o-still", trade = "fluids"},
    {"wax-o-copra-dryer", trade = "heat"}, {"wax-o-charcoal-kiln", trade = "heat"},
  }),
  -- act III: paraffin refining and the lost-wax foundry (Waxo only, like their tier 1)
  tiers("wax-o-lost-wax", {
    {"wax-o-vacuum-column", trade = "fluids"}, {"wax-o-dewaxer", trade = "fluids"},
    {"wax-o-lost-wax-foundry", trade = "heat"},
  }, ACT_III)
)

-- Local variants of Duo's trade parts (docs/MAGNETA.md, "Pièces métier"):
-- each planet makes the part of its own trade more cheaply, on the planet only,
-- unlocked with Duo's original (Duo Stars applies `variants`). A variant is
-- made only when Duo's part and every ingredient exist.
local function variants(list)
  local declared = {}
  for _, v in pairs(list) do
    local ok = data.raw.recipe[v.of] ~= nil
    for _, ingredient in pairs(v.ingredients) do
      ok = ok and data.raw.item[ingredient[1]] ~= nil
    end
    if ok then
      local ingredients = {}
      for _, ingredient in pairs(v.ingredients) do table.insert(ingredients, lib.item(ingredient[1], ingredient[2])) end
      local original = data.raw.recipe[v.of]
      data:extend({{
        type = "recipe", name = v.recipe, enabled = false, allow_productivity = true,
        energy_required = v.time, ingredients = ingredients,
        results = {lib.item(v.of, v.count)},
        subgroup = original.subgroup, order = (original.order or v.of) .. "-z",
      }})
      table.insert(declared, {of = v.of, recipe = v.recipe})
    end
  end
  return declared
end

-- Waxo: a bronze bush packed with wax grease runs without a steel race or an
-- oil bath: less bronze and steel, and no lubricant at tier 3.
local GREASE = "wax-o-wax-grease"
local waxo_variants = variants({
  {recipe = "wax-o-greased-bearing-2", of = "duo-stars-bearing-2", count = 2, time = 4,
   ingredients = {{"duo-stars-bronze", 3}, {"steel-plate", 1}, {GREASE, 1}}},
  {recipe = "wax-o-greased-bearing-3", of = "duo-stars-bearing-3", count = 2, time = 6,
   ingredients = {{"duo-stars-bronze", 5}, {"steel-plate", 1}, {GREASE, 2}}},
})

DuoStars.register_world{
  name = "wax-o",
  tiers = waxo_tiers,
  variants = waxo_variants,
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

  -- What Magneta makes stays on Magneta, except what it ships through the Relay
-- (docs/MAGNETA.md): its machines, and every recipe that makes one of its
-- parts, are Magneta-only, so Waxo cannot make them for itself.
local MAGNETA_PARTS = {
  "magneta-electric-motor", "magneta-ferrite-magnet", "magneta-thermostat", "magneta-coil", "magneta-capacitor",
  "magneta-compass", "magneta-compass-pack", "magneta-electromagnet", "magneta-neodymium-magnet",
  "magneta-insulated-wire", "magneta-sintered-magnet", "magneta-pure-titanium", "magneta-precision-inductor",
  "magneta-levitation-pack", "magneta-levitron", "magneta-magnetic-bearing", "magneta-transformer",
}
local MAGNETA_MACHINES = {
  "magneta-field-coil", "magneta-induction-furnace", "magneta-magnetic-separator", "magneta-coil-winder",
  "magneta-magnetizer", "magneta-ferrofluid-basin", "magneta-sintering-furnace", "magneta-levitation-melter",
  "magneta-flywheel", "magneta-magnetometer", "magneta-transformer-station",
}
local function magneta_only()
  local parts, recipes, entities = {}, {}, {}
  for _, name in pairs(MAGNETA_PARTS) do parts[name] = true end
  for name, recipe in pairs(data.raw.recipe) do
    for _, result in pairs(recipe.results or {}) do
      if parts[result.name] then table.insert(recipes, name) break end
    end
  end
  for _, name in pairs(MAGNETA_MACHINES) do
    for _, kind in pairs({"assembling-machine", "furnace", "electric-energy-interface",
                          "accumulator", "radar", "electric-pole"}) do
      if data.raw[kind][name] then table.insert(entities, name) break end
    end
  end
  table.sort(recipes)
  return {recipes = recipes, entities = entities}
end

  -- Magneta: stators wound from its own coils, insulated with mica tape
  -- instead of tin wire and a PVC sheath (mica is the class-H insulation of
  -- hot windings).
  local magneta_variants = variants({
    {recipe = "magneta-wound-stator-2", of = "duo-stars-stator-2", count = 2, time = 4,
     ingredients = {{"magneta-coil", 2}, {"iron-plate", 3}}},
    {recipe = "magneta-wound-stator-3", of = "duo-stars-stator-3", count = 2, time = 6,
     ingredients = {{"magneta-coil", 3}, {"magneta-mica-tape", 2}, {"steel-plate", 2}}},
  })

DuoStars.register_world{
    name = "magneta",
    variants = magneta_variants,
    start = true,
    visits = {
      {after = "lumen", discovery = "planet-discovery-magneta", gate = "magneta-field-mastery", opens = "inner-planets"},
    },
    keys = keys("magneta-precision-inductor", "duo-stars-board-5", 2),
    local_only = magneta_only(),
    tiers = concat(
      tiers("magneta-magnetics", {
        {"magneta-induction-furnace", trade = "heat"}, {"magneta-magnetic-separator", trade = "mechanics"},
        {"magneta-coil-winder", trade = "electric"}, {"magneta-magnetizer", trade = "electric"},
        {"magneta-ferrofluid-basin", trade = "fluids"},
      }),
      -- act III: sintered magnets and levitation melting
      tiers("magneta-field", {{"magneta-sintering-furnace", trade = "heat"},
                              {"magneta-levitation-melter", trade = "heat"}}, ACT_III)
    ),
  }
end
