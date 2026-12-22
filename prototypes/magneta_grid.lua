-- Module "magneta_grid": Magneta's power grid, act I (docs/MAGNETA.md).
-- Magneta feeds two bases from field coils whose output follows the storms.
-- Three steps of real magnetic engineering, each with its own building:
--   Flywheel storage (magneta-flywheel, accumulator 2x2): a steel rotor spins
--     in a vacuum housing on active magnetic bearings (electromagnets hold the
--     shaft, a permanent magnet carries its weight); a motor-generator spins it
--     up with the storms' surplus and gives the energy back at noon.
--   Magnetometry (magneta-magnetometer, radar 3x3): a rotating gradiometer boom
--     with two fluxgate sensors, far from any iron, maps the field as aerial
--     surveys do; scripts/magneta_grid.lua marks the rich magnetite and monazite
--     fields it finds on the map.
--   High voltage (magneta-transformer: a laminated iron core with mica between
--     the sheets and two windings; magneta-transformer-station, a 2x2 dry-type
--     substation, no oil on Magneta): higher voltage, smaller losses, longer lines.
-- The three technologies lead to "magneta-shuttle" (prototypes/magneta_grid_updates.lua),
-- whose silo gets transformers for its launch coils.
-- Graphics: tools/render_magneta_grid.py + tools/make_magneta_grid.py
-- (prototypes/sprites_magneta_grid.lua). Without them a building keeps the
-- vanilla picture, so the module loads either way.

if not (data.raw.item["magneta-coil"] and data.raw.technology["magneta-motors"]) then return end

local lib = require("prototypes.lib")
local item = lib.item
local sprites = lib.sprites

local RED, COMPASS = "automation-science-pack", "magneta-compass-pack"
local FLYWHEEL, MAGNETOMETER, STATION = "magneta-flywheel", "magneta-magnetometer", "magneta-transformer-station"
local BIG_COIL = "magneta-big-field-coil"  -- the building is in magneta.lua, beside the field coil

local function exists(name)
  return data.raw.item[name] ~= nil
end
--- The first of the given items that exists, so a missing one never breaks the load.
local function first(...)
  for _, name in ipairs({...}) do
    if exists(name) then return name end
  end
  return "iron-plate"
end
local STEEL = first("steel-plate", "iron-plate")

--- One layer of a rendered building (graphics/entity/<name>/).
local function layer(key, file, extra)
  local spec = sprites[key]
  local s = {filename = lib.G .. "entity/" .. extra.folder .. "/" .. file .. ".png", priority = "high",
             width = spec.width, height = spec.height, shift = spec.shift, scale = 0.5}
  for k, v in pairs(extra) do
    if k ~= "folder" then s[k] = v end
  end
  return s
end

--- A vanilla entity copied under a Magneta name, its graphics kept until replaced.
local function reskin(kind, source, name, extra)
  local entity = table.deepcopy(data.raw[kind][source])
  entity.name = name
  entity.icon = lib.icon(name)
  entity.icon_size = 64
  entity.icons = nil
  entity.minable = {mining_time = 0.3, result = name}
  entity.next_upgrade = nil
  entity.fast_replaceable_group = nil
  entity.factoriopedia_simulation = nil
  entity.localised_name = nil
  entity.localised_description = nil
  entity.placeable_by = nil
  for key, value in pairs(extra or {}) do entity[key] = value end
  return entity
end

---------------------------------------------------------------- flywheel storage

local flywheel = reskin("accumulator", "accumulator", FLYWHEEL, {
  max_health = 300,
  -- a vacuum housing and magnetic bearings: the rotor coasts for hours, so it
  -- holds more than a battery of the same size, and gives it back as fast
  energy_source = {
    type = "electric",
    buffer_capacity = "32MJ",
    usage_priority = "tertiary",
    input_flow_limit = "400kW",
    output_flow_limit = "400kW",
  },
})
if sprites[FLYWHEEL] and sprites[FLYWHEEL .. "-animation"] then
  local frames = sprites[FLYWHEEL .. "-animation"].frame_count
  local function body(repeat_count)
    return {
      layer(FLYWHEEL, FLYWHEEL, {folder = FLYWHEEL, repeat_count = repeat_count}),
      layer(FLYWHEEL, FLYWHEEL .. "-shadow", {folder = FLYWHEEL, draw_as_shadow = true, repeat_count = repeat_count}),
    }
  end
  -- the rotor spins and the bearing gap glows: violet while it stores, green while it gives
  local function spinning(tint, speed)
    local key = FLYWHEEL .. "-animation"
    local glow = FLYWHEEL .. "-glow-animation"
    local layers = {
      layer(key, key, {folder = FLYWHEEL, frame_count = frames, line_length = sprites[key].line_length,
                       animation_speed = speed}),
      layer(FLYWHEEL, FLYWHEEL .. "-shadow", {folder = FLYWHEEL, draw_as_shadow = true, repeat_count = frames}),
    }
    if sprites[glow] then
      table.insert(layers, layer(glow, glow, {folder = FLYWHEEL, frame_count = frames,
                                              line_length = sprites[glow].line_length, animation_speed = speed,
                                              draw_as_glow = true, blend_mode = "additive", tint = tint}))
    end
    return {layers = layers}
  end
  flywheel.water_reflection = nil
  flywheel.chargable_graphics = {
    picture = {layers = body()},
    charge_animation = spinning({0.70, 0.40, 1.0, 1}, 0.5),
    charge_cooldown = 30,
    charge_light = {intensity = 0.4, size = 5, shift = {0, -0.6}, color = {0.62, 0.30, 1.0}},
    discharge_animation = spinning({0.35, 1.0, 0.6, 1}, 0.5),
    discharge_cooldown = 60,
    discharge_light = {intensity = 0.4, size = 5, shift = {0, -0.6}, color = {0.25, 1.0, 0.55}},
  }
end

---------------------------------------------------------------- magnetometer

local magnetometer = reskin("radar", "radar", MAGNETOMETER, {
  max_health = 300,
  -- the boom turns slowly: a survey is a patient thing
  rotation_speed = 0.004,
  -- the field of a buried ore body reaches further than sight
  max_distance_of_sector_revealed = 18,
  max_distance_of_nearby_sector_revealed = 3,
  energy_per_sector = "10MJ",
  energy_per_nearby_scan = "250kJ",
  energy_usage = "300kW",
})
if sprites[MAGNETOMETER] then
  local spec = sprites[MAGNETOMETER]
  local function directions(file, extra)
    local s = layer(MAGNETOMETER, file, {folder = MAGNETOMETER, direction_count = spec.frame_count,
                                         line_length = spec.line_length, apply_projection = false})
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
  end
  -- the plinth is part of every frame: no separate ground patch, no vanilla reflection
  magnetometer.integration_patch = nil
  magnetometer.water_reflection = nil
  magnetometer.pictures = {layers = {
    directions(MAGNETOMETER),
    directions(MAGNETOMETER .. "-shadow", {draw_as_shadow = true}),
    directions(MAGNETOMETER .. "-glow", {draw_as_glow = true, blend_mode = "additive"}),
  }}
end

---------------------------------------------------------------- transformer station

local station = reskin("electric-pole", "substation", STATION, {
  max_health = 300,
  -- dry-type transformers step the line up: the wires reach further
  maximum_wire_distance = 24,
  supply_area_distance = 8,
})
if sprites[STATION] and sprites[STATION].wires then
  local spec = sprites[STATION]
  local function rotated(file, extra)
    local s = layer(STATION, file, {folder = STATION, direction_count = spec.frame_count,
                                    line_length = spec.line_length, priority = "extra-high"})
    for k, v in pairs(extra or {}) do s[k] = v end
    return s
  end
  station.water_reflection = nil
  station.pictures = {layers = {
    rotated(STATION),
    rotated(STATION .. "-shadow", {draw_as_shadow = true}),
    rotated(STATION .. "-glow", {draw_as_glow = true, blend_mode = "additive"}),
  }}
  local points = {}
  for i = 1, spec.frame_count do points[i] = table.deepcopy(spec.wires) end
  station.connection_points = points
  station.drawing_box_vertical_extension = math.max(station.drawing_box_vertical_extension or 0, 2.5)
end

data:extend({flywheel, magnetometer, station})

---------------------------------------------------------------- items

lib.simple_item("magneta-magnetic-bearing", "magneta-parts", "f[magnetic-bearing]", {stack_size = 50})
lib.simple_item("magneta-transformer", "magneta-parts", "g[transformer]", {stack_size = 50})

local function placed_item(name, order, stack)
  data:extend({{
    type = "item",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = "magneta-machines",
    order = order,
    place_result = name,
    stack_size = stack,
  }})
end
placed_item(FLYWHEEL, "a[field-coil]-b[flywheel]", 50)
placed_item(STATION, "a[field-coil]-c[transformer-station]", 50)
placed_item(MAGNETOMETER, "a[field-coil]-d[magnetometer]", 20)

---------------------------------------------------------------- recipes

local function recipe(name, ingredients, energy, extra)
  local r = {type = "recipe", name = name, enabled = false, energy_required = energy,
             ingredients = ingredients, results = {item(name, 1)}}
  for k, v in pairs(extra or {}) do r[k] = v end
  return r
end

data:extend({
  -- active magnetic bearing: two electromagnets hold the shaft in place, a
  -- ferrite magnet carries its weight, a small circuit keeps the gap even
  recipe("magneta-magnetic-bearing", {item("magneta-electromagnet", 2), item("magneta-ferrite-magnet", 2),
                                      item("electronic-circuit", 1)}, 4),
  -- a steel rotor, two bearings, a motor that is also the generator, a vacuum
  -- housing, and capacitors to smooth what it gives back
  recipe(FLYWHEEL, {item(STEEL, 10), item("magneta-magnetic-bearing", 2), item("magneta-electric-motor", 1),
                    item("magneta-capacitor", 4), item("iron-plate", 10)}, 6),
  -- no iron near the sensors: a copper body, compasses to set it on north,
  -- fluxgate coils on the boom
  recipe(MAGNETOMETER, {item("copper-plate", 10), item("magneta-compass", 2), item("magneta-coil", 2),
                        item("electronic-circuit", 5)}, 6),
  -- laminated core: thin iron sheets with mica between them (no eddy currents),
  -- a primary and a secondary winding
  recipe("magneta-transformer", {item("iron-plate", 5), item("magneta-mica-tape", 2), item("magneta-coil", 2)}, 6,
         {categories = {"magneta-winding"}}),
  -- a dry transformer, air-cooled: Magneta has no oil to fill a tank with
  recipe(STATION, {item("magneta-transformer", 2), item(STEEL, 6), item("copper-plate", 6), item("magneta-mica", 4)}, 4),
  -- field coils already built are used again; the transformers join their windings
  recipe(BIG_COIL, {item("magneta-field-coil", 2), item("magneta-transformer", 2), item(STEEL, 10)}, 6),
})

---------------------------------------------------------------- technologies

local function unlocks(recipes)
  local effects = {}
  for _, name in pairs(recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  return effects
end

--- A red + compass technology. Prerequisites that do not exist are dropped by
--- data.lua once every module is loaded.
local function tech(name, prerequisites, recipes, count, time)
  data:extend({{
    type = "technology",
    name = name,
    icon = lib.G .. "technology/" .. name .. ".png",
    icon_size = 256,
    prerequisites = prerequisites,
    effects = unlocks(recipes),
    unit = {count = count, time = time, ingredients = {{RED, 1}, {COMPASS, 1}}},
    order = "a[magneta]-z-grid-" .. name,
  }})
end

-- 100 x 20 + 80 x 25 + 80 x 25 = 6,000 lab-seconds on the way to the shuttle
tech("magneta-flywheels", {"magneta-motors", "steel-processing"}, {"magneta-magnetic-bearing", FLYWHEEL}, 100, 20)
tech("magneta-magnetometry", {"magneta-motors"}, {MAGNETOMETER}, 80, 25)
tech("magneta-high-voltage", {"magneta-flywheels"}, {"magneta-transformer", STATION}, 80, 25)
-- beside the way to the shuttle: more power for the two bases
tech("magneta-big-field-coil", {"magneta-high-voltage"}, {BIG_COIL}, 60, 25)
