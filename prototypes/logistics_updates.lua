-- Module "logistics", data-updates stage: without Duo Stars, Wax-O's wax belts
-- REPLACE Factorio's belts (the game always starts on Wax-O).
--   transport-belt -> ceresin, fast -> soy, express -> beeswax, turbo -> carnauba
-- (paraffin, 75/s, is Wax-O's own fifth tier). Every recipe of any mod that
-- used a vanilla belt now uses the wax one; the vanilla belts, their recipes
-- and the turbo technology are hidden; the vanilla logistics technologies
-- unlock the wax tiers:
--   logistics   -> ceresin underground and splitter (ceresin belt: from the start)
--   logistics-2 -> soy tier (after hydrogenation: soy wax)
--   logistics-3 -> beeswax tier, red + green (after beekeeping), so Wax-O keeps 45/s before Nauvis
-- Runs in data-updates so recipes added by other mods' data.lua are covered.
-- With Duo Stars nothing changes here (Duo has its own belt tiers).

if mods["duo-stars"] then return end
if not data.raw["transport-belt"]["wax-o-ceresin-belt"] then return end

local MAP = {}
local VANILLA = {
  {"transport-belt", "underground-belt", "splitter", "ceresin"},
  {"fast-transport-belt", "fast-underground-belt", "fast-splitter", "soy"},
  {"express-transport-belt", "express-underground-belt", "express-splitter", "beeswax"},
  {"turbo-transport-belt", "turbo-underground-belt", "turbo-splitter", "carnauba"},
}
for _, tier in pairs(VANILLA) do
  local wax = "wax-o-" .. tier[4] .. "-belt"
  if data.raw["transport-belt"][wax] then
    MAP[tier[1]] = wax
    MAP[tier[2]] = wax .. "-underground"
    MAP[tier[3]] = wax .. "-splitter"
  end
end

-- 1. Recipes: vanilla belts become wax belts, as ingredients and as products.
local function swap(list)
  if not list then return end
  local merged, index = {}, {}
  for _, stack in pairs(list) do
    if (stack.type or "item") == "item" and MAP[stack.name] then stack.name = MAP[stack.name] end
    local key = (stack.type or "item") .. ":" .. stack.name
    if index[key] and stack.amount and index[key].amount then
      index[key].amount = index[key].amount + stack.amount
    else
      index[key] = stack
      table.insert(merged, stack)
    end
  end
  return merged
end
for name, recipe in pairs(data.raw.recipe) do
  if MAP[name] then
    recipe.hidden = true
    recipe.enabled = false
    recipe.hidden_in_factoriopedia = true
  else
    recipe.ingredients = swap(recipe.ingredients)
  end
end

-- 2. The vanilla belts disappear from menus (entities stay, for old blueprints).
for vanilla in pairs(MAP) do
  local item = data.raw.item[vanilla]
  if item then
    item.hidden = true
    item.hidden_in_factoriopedia = true
  end
  for _, kind in pairs({"transport-belt", "underground-belt", "splitter"}) do
    local entity = data.raw[kind][vanilla]
    if entity then
      entity.hidden_in_factoriopedia = true
      entity.next_upgrade = nil
    end
  end
end

-- 3. Technologies: vanilla logistics unlock the wax tiers.
local function unlocks(names)
  local effects = {}
  for _, name in pairs(names) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  return effects
end
local function tier(key) local b = "wax-o-" .. key .. "-belt" return {b, b .. "-underground", b .. "-splitter"} end
local function with(list, extra) for _, v in pairs(extra) do table.insert(list, v) end return list end
local tech = data.raw.technology

local function retire(name, replacement)
  -- a Wax-O logistics technology folded into a vanilla one
  if not tech[name] then return end
  for _, other in pairs(tech) do
    if other.prerequisites then
      for i, p in pairs(other.prerequisites) do if p == name then other.prerequisites[i] = replacement end end
    end
  end
  tech[name] = nil
end

if tech["logistics"] then
  local effects = unlocks({"wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter",
                           "wax-o-candle-lantern", "wax-o-wax-brick-wall"})
  tech["logistics"].effects = effects
  retire("wax-o-wax-logistics", "logistics")
end
if tech["logistics-2"] then
  tech["logistics-2"].effects = unlocks(with(tier("soy"), {"wax-o-great-candelabra"}))
  if tech["wax-o-hydrogenation"] then table.insert(tech["logistics-2"].prerequisites, "wax-o-hydrogenation") end
  retire("wax-o-wax-logistics-2", "logistics-2")
end
if tech["logistics-3"] then
  local t = tech["logistics-3"]
  t.effects = unlocks(tier("beeswax"))
  t.prerequisites = {"logistics-2"}
  if tech["wax-o-beekeeping"] then table.insert(t.prerequisites, "wax-o-beekeeping") end
  t.unit = {count = 150, time = 15, ingredients = {{"automation-science-pack", 1}, {"logistic-science-pack", 1}}}
  retire("wax-o-wax-logistics-3", "logistics-3")
end
-- remove duplicates in prerequisite lists left by the folding
for _, t in pairs(tech) do
  if t.prerequisites then
    local seen, list = {}, {}
    for _, p in pairs(t.prerequisites) do
      if not seen[p] and p ~= t.name then seen[p] = true table.insert(list, p) end
    end
    t.prerequisites = list
  end
end
-- turbo belts are replaced by carnauba (Wax-O's own technology): hide turbo's
if tech["turbo-transport-belt"] and MAP["turbo-transport-belt"] then
  local turbo = tech["turbo-transport-belt"]
  for _, other in pairs(tech) do
    if other.prerequisites then
      for i, p in pairs(other.prerequisites) do
        if p == "turbo-transport-belt" then other.prerequisites[i] = "wax-o-wax-logistics-4" end
      end
    end
  end
  turbo.hidden = true
  turbo.effects = {}
  turbo.enabled = false
end
