-- Magneta module, runtime: the field coils follow the magnetic storms.
--   The aurora follows Magneta's day and night: calm at noon, strongest at
--   midnight. Now and then a great storm rises and lasts a few minutes.
--   Every UPDATE ticks, each field coil on Magneta gets
--     PEAK * level,   level = (CALM + (1 - CALM) * aurora) * (1 + STORM_BOOST * storm)
--   A field coil anywhere else produces nothing (the prototype makes 0 by itself).
-- The level is the same for every coil and is computed from the tick and the
-- surface's daytime only, so it is deterministic in multiplayer.
-- remote: remote.call("wax-o", "magneta_storm_level") -> current level (0..1.5).

local M = {}

local COIL = "magneta-field-coil"
local PEAK = 400000          -- W at full aurora, without a great storm (1.5x in a great storm: 600 kW)
local CALM = 0.5             -- share of PEAK at noon
local STORM_BOOST = 0.5
local STORM_WINDOW = 5 * 3600  -- ticks: one chance of a great storm per window
local STORM_ODDS = 4           -- 1 window in 4
local UPDATE = 60

local function state()
  storage.magneta = storage.magneta or {coils = {}, storm = false}
  storage.magneta.coils = storage.magneta.coils or {}
  return storage.magneta
end

local function magneta_surface()
  return game.surfaces["magneta"]
end

--- Great storm envelope for a tick: 0 outside a storm, rising to 1 and back.
local function storm_at(tick)
  local window = math.floor(tick / STORM_WINDOW)
  local hash = (window * 1103515245 + 12345) % 2147483648
  if math.floor(hash / 65536) % STORM_ODDS ~= 0 then return 0 end
  local t = (tick % STORM_WINDOW) / STORM_WINDOW
  return math.sin(math.pi * t)
end

local function level_now()
  local surface = magneta_surface()
  local daytime = surface and surface.daytime or 0.5
  local aurora = 0.5 - 0.5 * math.cos(2 * math.pi * daytime)  -- 0 at noon, 1 at midnight
  return (CALM + (1 - CALM) * aurora) * (1 + STORM_BOOST * storm_at(game.tick))
end

local function add(entity)
  if entity and entity.valid and entity.name == COIL then
    state().coils[entity.unit_number] = entity
    entity.power_production = 0
  end
end

local function rescan()
  local coils = {}
  state().coils = coils
  for _, surface in pairs(game.surfaces) do
    for _, entity in pairs(surface.find_entities_filtered{name = COIL}) do coils[entity.unit_number] = entity end
  end
end

local function update()
  local s = state()
  local level = level_now()
  local production = PEAK * level / 60  -- J per tick
  for id, entity in pairs(s.coils) do
    if entity.valid then
      entity.power_production = entity.surface.name == "magneta" and production or 0
    else
      s.coils[id] = nil
    end
  end
  -- tell the players on Magneta when a great storm rises
  local storm = storm_at(game.tick) > 0
  if storm and not s.storm then
    local surface = magneta_surface()
    if surface then
      for _, player in pairs(game.connected_players) do
        if player.surface == surface then player.print({"magneta.storm-rising"}) end
      end
    end
  end
  s.storm = storm
end

local function on_built(event)
  add(event.entity or event.destination)
end

M.on_init = function() rescan() end
M.on_configuration_changed = function() rescan() end
M.events = {
  [defines.events.on_built_entity] = on_built,
  [defines.events.on_robot_built_entity] = on_built,
  [defines.events.on_space_platform_built_entity] = on_built,
  [defines.events.script_raised_built] = on_built,
  [defines.events.script_raised_revive] = on_built,
  [defines.events.on_entity_cloned] = on_built,
}
M.on_nth_tick = {[UPDATE] = function() update() end}
M.remote = {
  magneta_storm_level = function() return level_now() end,
}

return M
