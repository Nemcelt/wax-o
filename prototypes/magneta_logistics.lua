-- Module "magneta_logistics": Magneta's own look for basic logistics, made
-- from what Magneta has (magnetite iron, copper, mica, windings, ferrite).
-- Magneta has no wood, no stone and no wax. Every piece sits beside its
-- vanilla equivalent: nothing vanilla is hidden or forbidden.
--   magneta-coil-pylon        small pole: an iron mast wound with copper
--   magneta-great-pylon       medium pole: a tapered mast, two copper toroids
--   magneta-aurora-lamp       lamp: a glass globe with an aurora inside
--   magneta-shielded-crate    wooden-chest size: a mu-metal box
--   magneta-shielded-chest    iron-chest size: mu-metal panels in an iron frame
--   magneta-electromagnetic-inserter   inserter whose hand is a pot magnet
--   magneta-basalt-wall       wall: black sand cast into basalt-like columns
-- Graphics: tools/render_magneta_logistics.py + tools/make_magneta_logistics.py
-- (prototypes/sprites_magneta_logistics.lua, with the poles' wire points).
-- Without the generated sprites an entity keeps its vanilla picture.

if not (data.raw.item["magneta-mica"] and data.raw.technology["magneta-first-spark"]) then return end

local lib = require("prototypes.lib")
local G = lib.G .. "entity/magneta-logistics/"
local sprites = lib.sprites
local item = lib.item

data:extend({
  {type = "item-subgroup", name = "magneta-logistics", group = "magneta", order = "m7"},
  {type = "item-subgroup", name = "magneta-defense", group = "magneta", order = "m9"},
})

---------------------------------------------------------------- helpers

local function reskin(kind, source, name, extra)
  local entity = table.deepcopy(data.raw[kind][source])
  entity.name = name
  entity.icon = lib.icon(name)
  entity.icon_size = 64
  entity.icons = nil
  entity.minable = {mining_time = entity.minable and entity.minable.mining_time or 0.2, result = name}
  entity.next_upgrade = nil
  entity.factoriopedia_simulation = nil
  entity.localised_name = nil
  entity.localised_description = nil
  for key, value in pairs(extra or {}) do entity[key] = value end
  return entity
end

local function layer(file, spec, extra)
  local s = {filename = G .. file, priority = "high", width = spec.width, height = spec.height,
             shift = spec.shift, scale = 0.5}
  for k, v in pairs(extra or {}) do s[k] = v end
  return s
end

---------------------------------------------------------------- poles

local function pylon(name, source)
  local pole = reskin("electric-pole", source, name)
  local spec = sprites[name]
  if spec then
    pole.pictures = {layers = {
      layer("poles/" .. name .. ".png", spec, {direction_count = 4, priority = "extra-high"}),
      layer("poles/" .. name .. "-shadow.png", spec, {direction_count = 4, priority = "extra-high", draw_as_shadow = true}),
    }}
    pole.connection_points = table.deepcopy(spec.wires)
    -- the reflection in Factorio's water is the vanilla pole's: drop it
    pole.water_reflection = nil
  end
  return pole
end
local coil_pylon = pylon("magneta-coil-pylon", "small-electric-pole")
local great_pylon = pylon("magneta-great-pylon", "medium-electric-pole")
great_pylon.drawing_box_vertical_extension = math.max(great_pylon.drawing_box_vertical_extension or 0, 3)

---------------------------------------------------------------- lamp

local lamp = reskin("lamp", "small-lamp", "magneta-aurora-lamp")
if sprites["magneta-aurora-lamp"] then
  local spec = sprites["magneta-aurora-lamp"]
  lamp.picture_off = {layers = {layer("lamp/off.png", spec), layer("lamp/shadow.png", spec, {draw_as_shadow = true})}}
  lamp.picture_on = layer("lamp/light.png", spec, {draw_as_light = true, blend_mode = "additive"})
end
-- the aurora's violet, a little towards the green
lamp.light = {intensity = 0.9, size = 40, color = {0.66, 0.62, 1.0}}

---------------------------------------------------------------- crates

local function crate(name, inventory, health)
  local box = reskin("container", "iron-chest", name)
  box.inventory_size = inventory
  box.max_health = health
  local spec = sprites[name]
  if spec then
    box.picture = {layers = {layer("crates/" .. name .. ".png", spec),
                             layer("crates/" .. name .. "-shadow.png", spec, {draw_as_shadow = true})}}
  end
  return box
end
local shielded_crate = crate("magneta-shielded-crate", data.raw.container["wooden-chest"].inventory_size,
                             data.raw.container["wooden-chest"].max_health)
local shielded_chest = crate("magneta-shielded-chest", data.raw.container["iron-chest"].inventory_size,
                             data.raw.container["iron-chest"].max_health)

---------------------------------------------------------------- inserter

local inserter = reskin("inserter", "inserter", "magneta-electromagnetic-inserter")
-- the magnet grips without fingers to close: a little quicker than the yellow arm
inserter.rotation_speed = inserter.rotation_speed * 1.15
inserter.extension_speed = inserter.extension_speed * 1.15
local key = "magneta-electromagnetic-inserter"
if sprites[key .. "-platform"] then
  local function part(file)
    local spec = sprites[key .. "-" .. file]
    return {filename = G .. "inserter/" .. file .. ".png", priority = "extra-high",
            width = spec.width, height = spec.height, scale = 0.5}
  end
  local function shadow(file)
    local spec = sprites[key .. "-" .. file]
    return {filename = G .. "inserter/" .. file .. "-shadow.png", priority = "extra-high",
            width = spec.width, height = spec.height, scale = 0.5}
  end
  local plat = sprites[key .. "-platform"]
  inserter.platform_picture = {sheet = {filename = G .. "inserter/platform.png", priority = "extra-high",
                                        width = plat.width, height = plat.height, shift = plat.shift, scale = 0.5}}
  inserter.hand_base_picture = part("hand-base")
  inserter.hand_open_picture = part("hand-open")
  inserter.hand_closed_picture = part("hand-closed")
  inserter.hand_base_shadow = shadow("hand-base")
  inserter.hand_open_shadow = shadow("hand-open")
  inserter.hand_closed_shadow = shadow("hand-closed")
end

---------------------------------------------------------------- wall: Duo Stars' stone wall, tinted to basalt

local wall = reskin("wall", "stone-wall", "magneta-basalt-wall")
lib.tint_sprites(wall.pictures, {r = 0.45, g = 0.43, b = 0.52}, {"diode", "frost"})

data:extend({coil_pylon, great_pylon, lamp, shielded_crate, shielded_chest, inserter, wall})

---------------------------------------------------------------- items

local function placed_item(name, order, source, subgroup)
  local base = data.raw.item[source]
  data:extend({{
    type = "item",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = subgroup or "magneta-logistics",
    order = order,
    place_result = name,
    stack_size = (base and base.stack_size) or 50,
  }})
end
placed_item("magneta-shielded-crate", "a", "wooden-chest")
placed_item("magneta-shielded-chest", "b", "iron-chest")
placed_item("magneta-electromagnetic-inserter", "c", "inserter")
placed_item("magneta-coil-pylon", "d", "small-electric-pole", "magneta-energy")
placed_item("magneta-great-pylon", "e", "medium-electric-pole", "magneta-energy")
placed_item("magneta-aurora-lamp", "f", "small-lamp", "magneta-energy")
placed_item("magneta-basalt-wall", "g", "stone-wall", "magneta-defense")

---------------------------------------------------------------- recipes

local function recipe(name, ingredients, count, energy)
  return {type = "recipe", name = name, enabled = false, energy_required = energy or 0.5,
          ingredients = ingredients, results = {item(name, count or 1)}}
end

data:extend({
  -- no wood on Magneta: an iron mast, copper turns and a mica insulator
  recipe("magneta-coil-pylon", {item("iron-plate", 1), item("copper-cable", 2), item("magneta-mica", 1)}, 2),
  -- soft iron sheet lined with mica: what a magnetic shield is made of
  recipe("magneta-shielded-crate", {item("iron-plate", 2), item("magneta-mica", 1)}),
  recipe("magneta-shielded-chest", {item("iron-plate", 8), item("magneta-ferrite-powder", 2)}),
  -- the hand is an iron core wound with insulated wire
  recipe("magneta-electromagnetic-inserter",
         {item("electronic-circuit", 1), item("iron-gear-wheel", 1), item("magneta-insulated-wire", 2)}),
  -- a discharge lamp: the glow of excited gas, like the aurora
  recipe("magneta-aurora-lamp", {item("electronic-circuit", 1), item("magneta-insulated-wire", 2), item("magneta-mica", 1)}),
  -- black sand cast into columns: cast basalt
  recipe("magneta-basalt-wall", {item("magneta-magnetite", 8), item("iron-plate", 1)}),
  recipe("magneta-great-pylon", {item("iron-plate", 4), item("copper-plate", 2), item("magneta-coil", 1)}),
})

---------------------------------------------------------------- technologies

local function unlock(tech, recipes)
  local t = data.raw.technology[tech]
  if not t then return false end
  t.effects = t.effects or {}
  for _, r in pairs(recipes) do
    if data.raw.recipe[r] then table.insert(t.effects, {type = "unlock-recipe", recipe = r}) end
  end
  return true
end

-- the first things a Magneta base needs, with the field coil
unlock("magneta-first-spark", {"magneta-coil-pylon", "magneta-shielded-crate"})
-- the further pole with the motors (Magneta's own "green" step)
if not unlock("magneta-motors", {"magneta-great-pylon"}) then unlock("magneta-magnetism", {"magneta-great-pylon"}) end

-- Magnetic logistics: a trigger technology once the winding works.
local own = {"magneta-electromagnetic-inserter", "magneta-aurora-lamp", "magneta-shielded-chest", "magneta-basalt-wall"}
local effects = {}
for _, r in pairs(own) do table.insert(effects, {type = "unlock-recipe", recipe = r}) end
data:extend({{
  type = "technology",
  name = "magneta-logistics",
  icon = lib.G .. "technology/magneta-logistics.png",
  icon_size = 256,
  prerequisites = {data.raw.technology["magneta-winding"] and "magneta-winding" or "magneta-first-spark"},
  effects = effects,
  research_trigger = {type = "craft-item", item = "magneta-insulated-wire", count = 20},
  order = "a[magneta]-magneta-logistics",
}})
