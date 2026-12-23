-- Shuttle module: the flight of the two shuttles to Nauvis (scripts/shuttle.lua).
--  * a cargo pod per planet that looks like its shuttle, and comes down as a
--    capsule under a parachute;
--  * two processions (Factorio's word for the filmed part of a flight), with a
--    style of their own so that only these flights use them: ignition, climb,
--    clouds, stars; then re-entry, clouds, parachute;
--  * the launch pad that stays behind and keeps the travellers' belongings;
--  * the seat players take while they wait for the launch.
-- Pictures: tools/make_shuttle.py. Clouds, stars and re-entry flames are the game's.
if not (data.raw.container["wax-o-shuttle-silo"] and data.raw.container["magneta-shuttle-silo"]) then return end

local lib = require("prototypes.lib")
local specs = require("prototypes.sprites_shuttle")
local catalogue = require("__base__/prototypes/planet/procession-graphic-catalogue-types")
local functions = require("__space-age__/prototypes/planet/general/general-functions")
local climb_clouds = require("__space-age__/prototypes/planet/general/planet-to-platform/cloud-layers")
local climb_stars = require("__space-age__/prototypes/planet/general/planet-to-platform/space-layers").departure
local between_stars = require("__space-age__/prototypes/planet/general/planet-to-platform/space-layers").intermezzo
local climb_pod = require("__space-age__/prototypes/planet/general/planet-to-platform/pod-layers-a")
local fall_clouds = require("__space-age__/prototypes/planet/general/platform-to-planet/cloud-layers")
local fall_stars = require("__space-age__/prototypes/planet/general/platform-to-planet/space-layers").arrival
local fall_pod = require("__space-age__/prototypes/planet/general/platform-to-planet/pod-layers-b").shared

local STYLE = 7310                -- procession style: these flights only
-- pictures of the pod's catalogue
local SHIP, CAPSULE, CHUTE, FLAME, TRAIL, GLARE, SHADOW, FRONT = 7311, 7312, 7313, 7314, 7315, 7316, 7317, 7318

-- ---------------------------------------------------------------- pictures

local function picture(planet, part, extra)
  local spec = specs[planet][part]
  local sprite = {filename = lib.G .. "entity/shuttle/" .. planet .. "-" .. part .. ".png", priority = "medium", scale = 0.5,
                  width = spec.width, height = spec.height, shift = spec.shift,
                  frame_count = spec.frame_count, line_length = spec.line_length}
  for key, value in pairs(extra or {}) do sprite[key] = value end
  return sprite
end

local GLOW = {draw_as_glow = true, blend_mode = "additive"}

local function pod_catalogue(planet)
  local list = table.deepcopy(data.raw["cargo-pod"]["cargo-pod"].procession_graphic_catalogue)
  local function add(index, part, extra, moving)
    local sprite = specs[planet][part] and picture(planet, part, extra) or util.empty_sprite()
    if moving then sprite.frame_count = sprite.frame_count or 1 end
    table.insert(list, {index = index, [moving and "animation" or "sprite"] = sprite})
  end
  add(SHIP, "ship")
  add(CAPSULE, "capsule-down", nil, true)
  add(CHUTE, "parachute")
  add(FLAME, "flame", {draw_as_glow = true, blend_mode = "additive", animation_speed = 0.5}, true)
  add(TRAIL, "trail", {animation_speed = 0.35}, true)
  add(GLARE, "glare", GLOW)
  add(SHADOW, "ship-shadow", {draw_as_shadow = true})
  add(FRONT, "pad-front")
  return list
end

-- ---------------------------------------------------------------- the climb

-- ticks: the engine lights, the shuttle leaves the pad, enters the clouds,
-- cuts its engine among the stars, and the flight changes planet
local IGNITION, LIFTOFF, CUTOFF, CLIMB_END = 40, 170, 700, 880
local CLOUDS = -30                -- the game's clouds come this much sooner

--- The same layers, `by` ticks later.
local function later(layers, by)
  local function walk(value)
    if type(value) ~= "table" then return end
    for _, key in pairs({"timestamp", "start_time", "end_time"}) do
      if type(value[key]) == "number" and value[key] > 0 then value[key] = value[key] + by end
    end
    for _, child in pairs(value) do walk(child) end
  end
  layers = table.deepcopy(layers)
  walk(layers)
  return layers
end

local function of_type(layers, kind)
  local list = {}
  for _, layer in pairs(layers) do
    if layer.type == kind then table.insert(list, table.deepcopy(layer)) end
  end
  return list
end

local function overlay(params)
  return {
    type = "single-graphic",
    render_layer = "air-object",
    secondary_draw_order = params.order,
    relative_to = params.relative_to or "pod",
    rotates_with_pod = params.relative_to == nil,
    shift_rotates_with_pod = params.relative_to == nil,
    is_passenger_only = false,
    clip_with_hatches = false,
    start_time = params.from,
    end_time = params.to,
    graphic = {type = "pod-catalogue", catalogue_id = params.graphic},
    frames = params.frames,
  }
end

--- The way a pod goes along its path: Factorio reads `offset` as a path only,
--- and `offset_rate` as how much of it is done (0 to 1; without it the pod runs
--- the whole path at one speed). `speed(tick)` is in any unit.
local function add_rates(frames, duration, speed)
  local STEP = 20
  local done, total = {[0] = 0}, 0
  for t = 1, duration do
    total = total + speed(t - 0.5)
    done[t] = total
  end
  for t = 0, duration, STEP do
    table.insert(frames, {timestamp = t, offset_rate = done[t] / total, offset_rate_t = speed(t) * STEP / 3 / total})
  end
end

local function climb_movement()
  local frames = {
    {timestamp = 0, offset = {0, 0}, offset_t = {0, -60}},
    {timestamp = CLIMB_END, offset = {4, -190}, offset_t = {2, -60}},
  }
  -- still on the ground until lift-off, then faster and faster for 4 seconds
  add_rates(frames, CLIMB_END, function(t)
    return math.min(1, math.max(0, (t - LIFTOFF) / 260)) ^ 1.6
  end)
  -- the hull shakes while the engine pushes, and settles once it climbs
  for t = IGNITION + 20, LIFTOFF + 130, 5 do
    local force = t < LIFTOFF and (t - IGNITION) / (LIFTOFF - IGNITION) or 1 - (t - LIFTOFF) / 130
    table.insert(frames, {timestamp = t, tilt = (t % 10 == 0 and 1 or -1) * 0.0016 * force, tilt_t = 0})
  end
  table.insert(frames, {timestamp = LIFTOFF + 140, tilt = 0, tilt_t = 0})
  table.insert(frames, {timestamp = CUTOFF, tilt = 0.012, tilt_t = 0})
  table.insert(frames, {timestamp = CLIMB_END, tilt = 0.03, tilt_t = 0})
  table.sort(frames, function(a, b) return a.timestamp < b.timestamp end)
  return {type = "pod-movement", contribute_to_distance_traveled = true, distance_traveled_contribution = 1.0, frames = frames}
end

local function sound(tick, filename, volume)
  return {timestamp = tick, type = "play-sound", usage = "both",
          audio = {type = "sound", sound = {filename = filename, volume = volume}}}
end

local climb = functions.concN(
  {
    climb_movement(),
    overlay{graphic = GLARE, relative_to = "ground-origin", order = -5, from = IGNITION, to = LIFTOFF + 200, frames = {
      {timestamp = IGNITION, opacity = 0, scale = 0.5},
      {timestamp = LIFTOFF - 40, opacity = 0.55, scale = 1.0},
      {timestamp = LIFTOFF + 40, opacity = 0.95, scale = 1.5},
      {timestamp = LIFTOFF + 200, opacity = 0, scale = 2.0}}},
    -- the shadow slides away from the pad as the shuttle climbs (sun: north-west)
    overlay{graphic = SHADOW, relative_to = "ground-origin", order = -6, from = 0, to = LIFTOFF + 170, frames = {
      {timestamp = 0, opacity = 1, shift = {0, 0}, shift_t = {5, 1.8}, shift_rate = 0, shift_rate_t = 0},
      {timestamp = LIFTOFF, opacity = 1, shift_rate = 0, shift_rate_t = 0},
      {timestamp = LIFTOFF + 170, opacity = 0, shift = {15, 5.4}, shift_t = {5, 1.8}, shift_rate = 1, shift_rate_t = 0.8}}},
    overlay{graphic = TRAIL, order = -3, from = LIFTOFF - 30, to = CUTOFF + 60, frames = {
      {timestamp = LIFTOFF - 30, opacity = 0, scale = 0.4},
      {timestamp = LIFTOFF + 60, opacity = 1, scale = 1.0},
      {timestamp = CUTOFF - 20, opacity = 1, scale = 1.0},
      {timestamp = CUTOFF + 60, opacity = 0, scale = 0.7}}},
    overlay{graphic = FLAME, order = -2, from = IGNITION, to = CUTOFF, frames = {
      {timestamp = IGNITION, opacity = 0, scale = 0.12},
      {timestamp = IGNITION + 15, opacity = 1, scale = 0.25},
      {timestamp = LIFTOFF - 30, opacity = 1, scale = 0.38},
      {timestamp = LIFTOFF + 50, opacity = 1, scale = 1.0},
      {timestamp = CUTOFF - 60, opacity = 1, scale = 1.0},
      {timestamp = CUTOFF, opacity = 0, scale = 0.2}}},
    -- what stands in front of the shuttle until it has cleared its rail
    overlay{graphic = FRONT, relative_to = "ground-origin", order = 5, from = 0, to = LIFTOFF + 190, frames = {}},
  },
  later(of_type(climb_pod, "pod-opacity"), CLOUDS), later(climb_stars, CLOUDS), later(climb_clouds, CLOUDS))

-- ---------------------------------------------------------------- the landing

local CHUTE_OPENS, FALL_END = 380, 780

local function fall_movement()
  local movement = {
    type = "pod-movement", contribute_to_distance_traveled = true, distance_traveled_contribution = -1.0,
    frames = {
      {timestamp = 0, offset = {60, -190}, offset_t = {-30, 60}},
      {timestamp = FALL_END, offset = {0, 0}, offset_t = {0, 70}},
      -- it falls leaning, then swings under its parachute, less and less
      {timestamp = 0, tilt = 0.08, tilt_t = 0},
      {timestamp = 200, tilt = 0.055, tilt_t = 0},
      {timestamp = CHUTE_OPENS, tilt = 0.015, tilt_t = 0},
      {timestamp = CHUTE_OPENS + 60, tilt = -0.028, tilt_t = 0},
      {timestamp = CHUTE_OPENS + 135, tilt = 0.020, tilt_t = 0},
      {timestamp = CHUTE_OPENS + 210, tilt = -0.013, tilt_t = 0},
      {timestamp = CHUTE_OPENS + 285, tilt = 0.007, tilt_t = 0},
      {timestamp = FALL_END - 40, tilt = 0, tilt_t = 0},
      {timestamp = FALL_END, tilt = 0, tilt_t = 0},
    },
  }
  -- fast until the parachute opens, then six times slower, and softly down
  add_rates(movement.frames, FALL_END, function(t)
    if t < CHUTE_OPENS then return 1 end
    local slow = 0.16 + 0.84 * math.exp(-(t - CHUTE_OPENS) / 18)
    return slow * math.min(1, 0.35 + (FALL_END - t) / 60)
  end)
  return movement
end

local fall = functions.concN(
  {
    fall_movement(),
    {type = "pod-animation", graphic = {type = "pod-catalogue", catalogue_id = CAPSULE},
     frames = {{timestamp = 0, frame = 0}, {timestamp = FALL_END, frame = 0}}},
    functions.make_pod_overlay("reentry", catalogue.reentry_flames, 2, 30, 200, false, {
      {timestamp = 30, opacity = 0}, {timestamp = 50, opacity = 1}, {timestamp = 175, opacity = 1}, {timestamp = 200, opacity = 0}}),
    overlay{graphic = CHUTE, order = 3, from = CHUTE_OPENS, to = FALL_END, frames = {
      {timestamp = CHUTE_OPENS, opacity = 0.6, scale = 0.15},
      {timestamp = CHUTE_OPENS + 22, opacity = 1, scale = 1.12},
      {timestamp = CHUTE_OPENS + 40, opacity = 1, scale = 0.96},
      {timestamp = CHUTE_OPENS + 55, opacity = 1, scale = 1.0},
      {timestamp = FALL_END - 22, opacity = 1, scale = 1.0},
      {timestamp = FALL_END, opacity = 0, scale = 0.75}}},
  },
  of_type(fall_pod, "pod-opacity"), fall_stars, fall_clouds)

local fall_timeline = {
  duration = FALL_END,
  special_action_tick = CHUTE_OPENS,
  layers = fall,
  audio_events = {
    sound(30, "__base__/sound/procession/cargo-pod-reentry-flame.ogg", 0.5),
    sound(CHUTE_OPENS, "__base__/sound/procession/cargo-pod-wings-1.ogg", 0.45),
    sound(FALL_END - 6, "__base__/sound/procession/cargo-pod-ground-land-2.ogg", 0.5),
  },
}

data:extend({
  {
    type = "procession", name = "wax-o-shuttle-climb", hidden = true, hidden_in_factoriopedia = true, usage = "departure", procession_style = STYLE,
    timeline = {
      duration = CLIMB_END,
      special_action_tick = CLIMB_END - 1,
      draw_switch_tick = 370 + CLOUDS,
      layers = climb,
      audio_events = {
        sound(IGNITION, "__base__/sound/procession/cargo-pod-thruster-burst-1.ogg", 0.5),
        sound(LIFTOFF - 60, "__base__/sound/silo-rocket.ogg", 0.55),
      },
    },
  },
  -- among the stars, while the flight changes planet: a few ticks at least
  {
    type = "procession", name = "wax-o-shuttle-drift", hidden = true, hidden_in_factoriopedia = true, usage = "intermezzo", procession_style = STYLE,
    timeline = {
      duration = 100,
      intermezzo_min_duration = 10,
      intermezzo_max_duration = 35,
      layers = functions.concN({{type = "pod-movement", frames = {{timestamp = 0, tilt = 0.03, tilt_t = 0, offset = {0, 0}}, {timestamp = 100, tilt = 0.03, tilt_t = 0, offset = {0, 0}}}}},
                               between_stars),
    },
  },
  {
    type = "procession", name = "wax-o-shuttle-fall", hidden = true, hidden_in_factoriopedia = true, usage = "arrival", procession_style = STYLE,
    timeline = fall_timeline, ground_timeline = table.deepcopy(fall_timeline),
  },
})

-- A flight takes the departure and the arrival that share a style.
for planet, leg in pairs({["wax-o"] = "departure", magneta = "departure", nauvis = "arrival"}) do
  local set = data.raw.planet[planet].planet_procession_set
  local name = leg == "departure" and "wax-o-shuttle-climb" or "wax-o-shuttle-fall"
  table.insert(set[leg], name)
end

-- ---------------------------------------------------------------- pods, pads, capsule, seat

local waxo_silo = data.raw.container["wax-o-shuttle-silo"]
local waxo_capsule = data.raw.container["wax-o-shuttle-capsule"]
local magneta_capsule = table.deepcopy(waxo_capsule)
magneta_capsule.name = "magneta-shuttle-capsule"
magneta_capsule.icon = lib.icon("magneta-shuttle-capsule")
magneta_capsule.localised_description = {"entity-description.wax-o-shuttle-capsule"}
magneta_capsule.picture = {layers = {picture("magneta", "capsule"), picture("magneta", "capsule-shadow", {draw_as_shadow = true})}}
data:extend({magneta_capsule})

for planet, prefix in pairs({["wax-o"] = "wax-o", magneta = "magneta"}) do
  local silo = data.raw.container[prefix .. "-shuttle-silo"]

  local pod = table.deepcopy(data.raw["cargo-pod"]["cargo-pod"])
  pod.name = prefix .. "-shuttle-pod"
  pod.icon, pod.icon_size, pod.icons = silo.icon, silo.icon_size, table.deepcopy(silo.icons)
  pod.localised_name = {"entity-name." .. silo.name}
  pod.factoriopedia_simulation = nil
  -- exactly on its pad, which stands on half tiles: the game would snap it to whole ones
  pod.flags = pod.flags or {}
  table.insert(pod.flags, "placeable-off-grid")
  pod.hidden = true
  pod.hidden_in_factoriopedia = true
  pod.impact_trigger = nil
  pod.shadow_slave_entity = nil
  pod.spawned_container = prefix .. "-shuttle-capsule"
  pod.procession_graphic_catalogue = pod_catalogue(planet)
  pod.default_graphic = {type = "pod-catalogue", catalogue_id = SHIP}
  pod.default_shadow_graphic = {type = "none"}

  local pad = table.deepcopy(silo)
  pad.name = prefix .. "-launch-pad"
  pad.localised_description = {"entity-description.wax-o-launch-pad"}
  pad.flags = {"placeable-neutral", "player-creation", "not-blueprintable", "not-deconstructable"}
  pad.minable = {mining_time = 2, results = {lib.item("steel-plate", 20)}}
  pad.surface_conditions = nil
  pad.placeable_by = nil
  pad.inventory_size = 300
  pad.picture = {layers = {picture(planet, "pad"), picture(planet, "pad-shadow", {draw_as_shadow = true})}}
  data:extend({pod, pad})
end

-- The seat: an unseen vehicle without an engine, so a waiting player is out of
-- sight inside the shuttle and leaves with the usual key.
local seat = table.deepcopy(data.raw.car["car"])
for _, key in pairs({"light", "light_animation", "turret_animation", "turret_rotation_speed", "guns", "minable", "corpse",
                     "dying_explosion", "track_particle_triggers", "working_sound", "stop_trigger", "crash_trigger",
                     "sound_no_fuel", "open_sound", "close_sound", "equipment_grid", "water_reflection", "minimap_representation",
                     "selected_minimap_representation", "next_upgrade", "fast_replaceable_group", "factoriopedia_simulation",
                     "damaged_trigger_effect", "dying_trigger_effect", "tank_driving", "localised_description"}) do
  seat[key] = nil
end
seat.name = "wax-o-shuttle-seat"
seat.icon, seat.icon_size, seat.icons = waxo_silo.icon, waxo_silo.icon_size, table.deepcopy(waxo_silo.icons)
seat.localised_name = {"wax-o-shuttle.seat"}
seat.hidden = true
seat.hidden_in_factoriopedia = true
seat.flags = {"placeable-off-grid", "not-on-map", "not-blueprintable", "not-deconstructable", "not-selectable-in-game", "not-flammable"}
seat.selectable_in_game = false
seat.allow_remote_driving = false
seat.collision_mask = {layers = {}}
seat.animation = util.empty_animation and util.empty_animation() or {filename = "__core__/graphics/empty.png", size = 1, direction_count = 1}
seat.energy_source = {type = "void"}
seat.consumption = "1W"
seat.effectivity = 0.01
seat.friction = nil
seat.friction_force = 1
seat.braking_power = nil
seat.braking_force = 1000
seat.rotation_speed = 0
seat.inventory_size = 0
seat.trash_inventory_size = nil
data:extend({seat})

-- Smoke rolling out from under the engine: the game's puffs, in each planet's colours.
for prefix, colour in pairs({["wax-o"] = {1, 0.96, 0.88, 0.5}, magneta = {0.46, 0.43, 0.56, 0.62}}) do
  data:extend({{
    type = "trivial-smoke",
    name = prefix .. "-shuttle-smoke",
    animation = {filename = "__base__/graphics/entity/smoke/smoke.png", width = 152, height = 120, line_length = 5, frame_count = 60,
                 shift = {-0.53125, -0.4375}, priority = "high", animation_speed = 0.25, flags = {"smoke"}},
    duration = 260, fade_in_duration = 12, fade_away_duration = 170, spread_duration = 240,
    start_scale = 0.35, end_scale = 1.7, cyclic = true, affected_by_wind = false, color = colour,
  }})
end

data:extend({{type = "font", name = "wax-o-countdown", from = "default-bold", size = 44}})
