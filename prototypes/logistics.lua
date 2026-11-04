-- Module "logistics" (milestone 6): Wax-O's logistics, literally made of wax.
-- Belts are a ribbon of poured wax on waxed wooden rails, one wax per tier:
--   ceresin 15/s, soy 30/s, beeswax 45/s, carnauba 60/s, paraffin 75/s.
-- Each tier has its underground belt (a wax arch framed by two candle
-- holders) and splitter (a sculpted wax block with a candle on top).
-- Also: wax pipes (carnauba sheathed in copper), a wax inserter, candelabra
-- poles, sealed crates, candle lanterns and wax brick walls.
--
-- Alone (no Duo Stars): all five tiers. Factorio's belts stay as they are and
-- are still used by other recipes (science packs, labs...); Wax-O's are equal
-- in speed and cheaper, made with the planet's waxes.
-- With Duo Stars: ceresin, soy and beeswax only, as Wax-O's versions of Duo's
-- tiers 1-3 (same speeds); from tier 4 on, Duo's belts take over.
-- Graphics: tools/render_logistics.py + tools/make_logistics.py.

local lib = require("prototypes.lib")
local G = lib.G .. "entity/wax-o-logistics/"
local sprites = lib.sprites
local item = lib.item
local duo = mods["duo-stars"] ~= nil

local function exists(name) return data.raw.item[name] ~= nil end
--- First of the names that exists as an item (other modules may not be loaded).
local function pick(...)
  for _, name in pairs({...}) do if exists(name) then return name end end
end

data:extend({
  {type = "item-subgroup", name = "wax-o-belts", group = "logistics", order = "b-wax-o"},
  {type = "item-subgroup", name = "wax-o-logistics", group = "logistics", order = "c-wax-o"},
})

---------------------------------------------------------------- belts

local TIERS = {
  {key = "ceresin", speed = 0.03125, distance = 5, wax = function() return "wax-o-ozokerite" end},
  {key = "soy", speed = 0.0625, distance = 7, wax = function() return pick("wax-o-soy-wax", "wax-o-ozokerite") end},
  {key = "beeswax", speed = 0.09375, distance = 9, wax = function() return pick("wax-o-beeswax", "wax-o-rapeseed-wax", "wax-o-soy-wax") end},
  {key = "carnauba", speed = 0.125, distance = 11, wax = function() return pick("wax-o-carnauba-wax", "wax-o-sunflower-wax") end},
  {key = "paraffin", speed = 0.15625, distance = 13, wax = function() return pick("wax-o-paraffin", "wax-o-white-beeswax", "wax-o-sunflower-wax") end},
}
if duo then  -- Duo Stars' own belts continue from tier 4
  TIERS[5], TIERS[4] = nil, nil
end

local vanilla_belt = data.raw["transport-belt"]["transport-belt"]
local vanilla_underground = data.raw["underground-belt"]["underground-belt"]
local vanilla_splitter = data.raw.splitter["splitter"]

local function belt_set(key)
  local set = table.deepcopy(vanilla_belt.belt_animation_set)
  set.animation_set = {
    filename = G .. "belts/wax-o-" .. key .. "-belt.png",
    priority = "extra-high",
    size = 128,
    scale = 0.5,
    frame_count = 16,
    direction_count = 20,
  }
  return set
end

local function splitter_sprite(name, d)
  local spec = sprites[name .. "-" .. d]
  if not spec then return util.empty_sprite() end
  return {filename = G .. "splitters/" .. name .. "-" .. d .. ".png", width = spec.width, height = spec.height,
          shift = spec.shift, scale = 0.5, priority = "extra-high"}
end

for i, tier in ipairs(TIERS) do
  local key = tier.key
  local belt_name = "wax-o-" .. key .. "-belt"
  local ug_name = belt_name .. "-underground"
  local split_name = belt_name .. "-splitter"
  local next_tier = TIERS[i + 1]

  local belt = table.deepcopy(vanilla_belt)
  belt.name = belt_name
  belt.icon = lib.icon(belt_name)
  belt.icon_size = 64
  belt.icons = nil
  belt.minable.result = belt_name
  belt.speed = tier.speed
  belt.animation_speed_coefficient = 32
  belt.belt_animation_set = belt_set(key)
  belt.related_underground_belt = ug_name
  belt.next_upgrade = next_tier and ("wax-o-" .. next_tier.key .. "-belt") or nil
  belt.factoriopedia_simulation = nil

  local ug = table.deepcopy(vanilla_underground)
  ug.name = ug_name
  ug.icon = lib.icon(ug_name)
  ug.icon_size = 64
  ug.icons = nil
  ug.minable.result = ug_name
  ug.speed = tier.speed
  ug.max_distance = tier.distance
  ug.animation_speed_coefficient = 32
  ug.belt_animation_set = belt_set(key)
  ug.next_upgrade = next_tier and ("wax-o-" .. next_tier.key .. "-belt-underground") or nil
  ug.factoriopedia_simulation = nil
  local sheet = G .. "undergrounds/" .. ug_name .. ".png"
  local function structure(y) return {sheet = {filename = sheet, priority = "extra-high", width = 192, height = 192, y = y, scale = 0.5}} end
  ug.structure = {
    direction_out = structure(0),
    direction_in = structure(192),
    direction_out_side_loading = structure(384),
    direction_in_side_loading = structure(576),
  }

  local splitter = table.deepcopy(vanilla_splitter)
  splitter.name = split_name
  splitter.icon = lib.icon(split_name)
  splitter.icon_size = 64
  splitter.icons = nil
  splitter.minable.result = split_name
  splitter.speed = tier.speed
  splitter.animation_speed_coefficient = 32
  splitter.belt_animation_set = belt_set(key)
  splitter.related_transport_belt = belt_name
  splitter.next_upgrade = next_tier and ("wax-o-" .. next_tier.key .. "-belt-splitter") or nil
  splitter.factoriopedia_simulation = nil
  splitter.structure = {
    north = splitter_sprite(split_name, "N"), east = splitter_sprite(split_name, "E"),
    south = splitter_sprite(split_name, "S"), west = splitter_sprite(split_name, "W"),
  }
  splitter.structure_patch = {north = util.empty_sprite(), east = util.empty_sprite(),
                              south = util.empty_sprite(), west = util.empty_sprite()}

  data:extend({belt, ug, splitter})
  for j, name in ipairs({belt_name, ug_name, split_name}) do
    data:extend({{
      type = "item",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      subgroup = "wax-o-belts",
      order = string.format("%d-%d", i, j),
      place_result = name,
      stack_size = 100,
    }})
  end
end

---------------------------------------------------------------- recipes of the belts

local function recipe(name, ingredients, count, enabled, energy)
  return {type = "recipe", name = name, enabled = enabled or false, energy_required = energy or 0.5,
          ingredients = ingredients, results = {item(name, count or 1)}}
end

local belt_recipes = {}
local function add_tier_recipes(key, belt_ingredients, ug_ingredients, split_ingredients, belt_count, enabled)
  local belt = "wax-o-" .. key .. "-belt"
  if not data.raw["transport-belt"][belt] then return end
  data:extend({
    recipe(belt, belt_ingredients, belt_count or 1, enabled),
    recipe(belt .. "-underground", ug_ingredients, 2, false, 1),
    recipe(belt .. "-splitter", split_ingredients, 1, false, 1),
  })
  belt_recipes[key] = {belt, belt .. "-underground", belt .. "-splitter"}
end

local wax = {}
for _, tier in ipairs(TIERS) do wax[tier.key] = tier.wax() end

-- ceresin: iron and fossil wax, no gears (Factorio's yellow belt needs a gear)
add_tier_recipes("ceresin",
  {item("iron-plate", 1), item("wax-o-ozokerite", 1)},
  {item("iron-plate", 6), item("wax-o-ceresin-belt", 5), item("wax-o-ozokerite", 2)},
  {item("electronic-circuit", 4), item("iron-plate", 5), item("wax-o-ceresin-belt", 4), item("wax-o-ozokerite", 4)},
  2, true)
add_tier_recipes("soy",
  {item("wax-o-ceresin-belt", 1), item("iron-gear-wheel", 3), item(wax.soy, 1)},
  {item("wax-o-ceresin-belt-underground", 2), item("iron-gear-wheel", 15), item(wax.soy, 4)},
  {item("wax-o-ceresin-belt-splitter", 1), item("electronic-circuit", 8), item(wax.soy, 4)})
add_tier_recipes("beeswax",
  {item("wax-o-soy-belt", 1), item("iron-gear-wheel", 6), item(wax.beeswax, 2)},
  {item("wax-o-soy-belt-underground", 2), item("iron-gear-wheel", 25), item(wax.beeswax, 6)},
  {item("wax-o-soy-belt-splitter", 1), item("electronic-circuit", 10), item("steel-plate", 4), item(wax.beeswax, 4)})
if wax.carnauba then
  add_tier_recipes("carnauba",
    {item("wax-o-beeswax-belt", 1), item("steel-plate", 2), item(wax.carnauba, 2)},
    {item("wax-o-beeswax-belt-underground", 2), item("steel-plate", 20), item(wax.carnauba, 8)},
    {item("wax-o-beeswax-belt-splitter", 1), item("steel-plate", 5), item("electronic-circuit", 10), item(wax.carnauba, 6)})
end
if wax.paraffin then
  add_tier_recipes("paraffin",
    {item("wax-o-carnauba-belt", 1), item("advanced-circuit", 1), item(wax.paraffin, 2)},
    {item("wax-o-carnauba-belt-underground", 2), item("steel-plate", 20), item(wax.paraffin, 10)},
    {item("wax-o-carnauba-belt-splitter", 1), item("advanced-circuit", 10), item(wax.paraffin, 8)})
end

---------------------------------------------------------------- pipes, walls: recoloured paths

local KEEP = {"fluid", "visualization", "disabled-visualization", "steam", "diode"}
local RECOLOURED = {"pipe", "pipe-to-ground", "pipe-covers", "wall"}

--- Points Factorio's pipe and wall sprites to their wax versions (same names).
local function rewrite(value)
  if type(value) == "table" then
    for k, v in pairs(value) do value[k] = rewrite(v) end
    return value
  end
  if type(value) ~= "string" then return value end
  for _, folder in pairs(RECOLOURED) do
    local prefix = "__base__/graphics/entity/" .. folder .. "/"
    if value:sub(1, #prefix) == prefix then
      local file = value:sub(#prefix + 1)
      for _, keep in pairs(KEEP) do
        if file:find(keep, 1, true) then return value end
      end
      return G .. folder .. "/" .. file
    end
  end
  return value
end

local function reskin(kind, source, name, extra)
  local entity = table.deepcopy(data.raw[kind][source])
  entity.name = name
  entity.icon = lib.icon(name)
  entity.icon_size = 64
  entity.icons = nil
  entity.minable = {mining_time = entity.minable and entity.minable.mining_time or 0.2, result = name}
  entity.next_upgrade = nil
  entity.fast_replaceable_group = entity.fast_replaceable_group
  entity.factoriopedia_simulation = nil
  for key, value in pairs(extra or {}) do entity[key] = value end
  return entity
end

local pipe = rewrite(reskin("pipe", "pipe", "wax-o-wax-pipe"))
local pipe_to_ground = rewrite(reskin("pipe-to-ground", "pipe-to-ground", "wax-o-wax-pipe-to-ground"))
for _, connection in pairs(pipe_to_ground.fluid_box.pipe_connections) do
  if connection.connection_type == "underground" then connection.max_underground_distance = 11 end
end
local wall = rewrite(reskin("wall", "stone-wall", "wax-o-wax-brick-wall"))
wall.max_health = math.floor(data.raw.wall["stone-wall"].max_health * 1.1)

---------------------------------------------------------------- inserter

local function part(name, file, scale)
  local spec = sprites[name]
  return {filename = G .. "inserter/" .. file .. ".png", priority = "extra-high", width = spec.width, height = spec.height,
          scale = scale or 0.5}
end

local inserter = reskin("inserter", "inserter", "wax-o-wax-inserter")
if sprites["wax-o-wax-inserter-platform"] then
  local plat = sprites["wax-o-wax-inserter-platform"]
  inserter.platform_picture = {sheet = {filename = G .. "inserter/platform.png", priority = "extra-high",
                                        width = plat.width, height = plat.height, shift = plat.shift, scale = 0.5}}
  inserter.hand_base_picture = part("wax-o-wax-inserter-hand-base", "hand-base")
  inserter.hand_open_picture = part("wax-o-wax-inserter-hand-open", "hand-open")
  inserter.hand_closed_picture = part("wax-o-wax-inserter-hand-closed", "hand-closed")
  inserter.hand_base_shadow = part("wax-o-wax-inserter-hand-base", "hand-base-shadow")
  inserter.hand_open_shadow = part("wax-o-wax-inserter-hand-open", "hand-open-shadow")
  inserter.hand_closed_shadow = part("wax-o-wax-inserter-hand-closed", "hand-closed-shadow")
end

---------------------------------------------------------------- poles

local function candelabra(name, source)
  local pole = reskin("electric-pole", source, name)
  local spec = sprites[name]
  if spec then
    local function pole_layer(suffix, extra)
      local layer = {filename = G .. "poles/" .. name .. suffix .. ".png", priority = "extra-high", width = spec.width,
                     height = spec.height, direction_count = 4, shift = spec.shift, scale = 0.5}
      for k, v in pairs(extra or {}) do layer[k] = v end
      return layer
    end
    pole.pictures = {layers = {pole_layer(""), pole_layer("-shadow", {draw_as_shadow = true})}}
  end
  return pole
end
local small_pole = candelabra("wax-o-candelabra-pole", "small-electric-pole")
local great_pole = candelabra("wax-o-great-candelabra", "medium-electric-pole")

---------------------------------------------------------------- crate and lantern

local crate = reskin("container", "wooden-chest", "wax-o-sealed-crate")
if sprites["wax-o-sealed-crate"] then
  local spec = sprites["wax-o-sealed-crate"]
  crate.picture = {layers = {{filename = G .. "crate/wax-o-sealed-crate.png", priority = "extra-high", width = spec.width,
                              height = spec.height, shift = spec.shift, scale = 0.5}}}
end

local lantern = reskin("lamp", "small-lamp", "wax-o-candle-lantern")
if sprites["wax-o-candle-lantern"] then
  local spec = sprites["wax-o-candle-lantern"]
  local function lamp_layer(file, extra)
    local s = {filename = G .. "lantern/" .. file .. ".png", priority = "high", width = spec.width, height = spec.height,
               shift = spec.shift, scale = 0.5}
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
  end
  lantern.picture_off = {layers = {lamp_layer("off")}}
  lantern.picture_on = lamp_layer("light", {draw_as_light = true, blend_mode = "additive"})
  lantern.light = {intensity = 0.9, size = 36, color = {1.0, 0.72, 0.42}}
  lantern.light_when_colored = {intensity = 0, size = 6, color = {1.0, 0.72, 0.42}}
  lantern.glow_size = 6
end

data:extend({pipe, pipe_to_ground, wall, inserter, small_pole, great_pole, crate, lantern})

local function placed_item(name, order, source, stack)
  local base = data.raw.item[source]
  data:extend({{
    type = "item",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = "wax-o-logistics",
    order = order,
    place_result = name,
    stack_size = stack or (base and base.stack_size) or 50,
  }})
end
placed_item("wax-o-wax-pipe", "a", "pipe")
placed_item("wax-o-wax-pipe-to-ground", "b", "pipe-to-ground")
placed_item("wax-o-wax-inserter", "c", "inserter")
placed_item("wax-o-candelabra-pole", "d", "small-electric-pole")
placed_item("wax-o-great-candelabra", "e", "medium-electric-pole")
placed_item("wax-o-sealed-crate", "f", "wooden-chest")
placed_item("wax-o-candle-lantern", "g", "small-lamp")
placed_item("wax-o-wax-brick-wall", "h", "stone-wall")

local soy = wax.soy or "wax-o-ozokerite"
local candle = pick("wax-o-ozokerite-candle") or "wax-o-ozokerite"
data:extend({
  -- from the start: no wood on Wax-O, and copper sheathes the wax pipes
  recipe("wax-o-wax-pipe", {item("copper-plate", 1), item("wax-o-ozokerite", 1)}, 2, true),
  recipe("wax-o-wax-pipe-to-ground", {item("wax-o-wax-pipe", 10), item("copper-plate", 4), item("wax-o-ozokerite", 2)}, 2, true),
  recipe("wax-o-wax-inserter", {item("electronic-circuit", 1), item("iron-gear-wheel", 1), item("wax-o-ozokerite", 1)}, 1, true),
  recipe("wax-o-candelabra-pole", {item("copper-cable", 2), item("wax-o-ozokerite", 1)}, 1, true),
  recipe("wax-o-sealed-crate", {item("wax-o-rush", 2), item("wax-o-ozokerite", 1)}, 1, true),
  recipe("wax-o-candle-lantern", {item("electronic-circuit", 1), item("copper-cable", 2), item(candle, 1)}),
  recipe("wax-o-wax-brick-wall", {item("stone-brick", 4), item("wax-o-ozokerite", 1)}),
  recipe("wax-o-great-candelabra", {item("steel-plate", 2), item("copper-plate", 2), item(soy, 2)}),
})

---------------------------------------------------------------- technologies

local function tech(name, count, packs, prerequisites, recipes, icon)
  local effects = {}
  for _, r in pairs(recipes) do
    if data.raw.recipe[r] then table.insert(effects, {type = "unlock-recipe", recipe = r}) end
  end
  local prereqs = {}
  for _, p in pairs(prerequisites) do
    if data.raw.technology[p] then table.insert(prereqs, p) end
  end
  local ingredients = {}
  for _, p in pairs(packs) do
    if (data.raw.tool and data.raw.tool[p]) or data.raw.item[p] then table.insert(ingredients, {p, 1}) end
  end
  data:extend({{
    type = "technology",
    name = name,
    icon = lib.G .. "technology/" .. (icon or name) .. ".png",
    icon_size = 256,
    effects = effects,
    prerequisites = prereqs,
    unit = {count = count, time = 15, ingredients = ingredients},
    order = "z[wax-o]-l-" .. name,
  }})
end

local red, green = "automation-science-pack", "logistic-science-pack"
local function concat(a, b) local t = {} for _, v in pairs(a) do table.insert(t, v) end for _, v in pairs(b or {}) do table.insert(t, v) end return t end

tech("wax-o-wax-logistics", 30, {red}, {"logistics"},
  {"wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter", "wax-o-candle-lantern", "wax-o-wax-brick-wall"})
tech("wax-o-wax-logistics-2", 75, {red, green}, {"wax-o-wax-logistics", "logistics-2", "wax-o-hydrogenation"},
  concat(belt_recipes.soy, {"wax-o-great-candelabra"}))
tech("wax-o-wax-logistics-3", 150, {red, green}, {"wax-o-wax-logistics-2", "wax-o-beekeeping"}, belt_recipes.beeswax or {})
if belt_recipes.carnauba then
  tech("wax-o-wax-logistics-4", 250, {red, green, "wax-o-workshop-pack"}, {"wax-o-wax-logistics-3", "wax-o-carnauba"},
    belt_recipes.carnauba)
end
if belt_recipes.paraffin then
  tech("wax-o-wax-logistics-5", 400, {red, green, "chemical-science-pack"},
    {"wax-o-wax-logistics-4", "logistics-3", "wax-o-paraffin"}, belt_recipes.paraffin)
end
