-- Start on Wax-O: the players land on Wax-O instead of Nauvis.
-- Freeplay's crash site and intro (both on Nauvis) are turned off.
-- Modules (scripts/<module>.lua, see tools/CONTRACT.md) add their own
-- handlers; several modules can listen to the same event.

local START = {x = 0, y = 0}

local function wax_o_surface()
  local planet = game.planets["wax-o"]
  local surface = planet.surface or planet.create_surface()
  surface.request_to_generate_chunks(START, 4)
  surface.force_generate_chunk_requests()
  return surface
end

local function landing_position(surface)
  return surface.find_non_colliding_position("character", START, 64, 0.5) or START
end

local function setup_force(force, surface)
  force.set_spawn_position(landing_position(surface), surface)
  force.chart(surface, {{-160, -160}, {160, 160}})
end

local function move_to_wax_o(player)
  local surface = wax_o_surface()
  if player.surface == surface then return end
  player.teleport(landing_position(surface), surface)
end

-- A small starter kit for Wax-O, added to what freeplay gives each new player:
-- enough to set up the first melter and pouring line gently.
local STARTER_KIT = {
  ["wax-o-ceresin-belt"] = 10,
  ["wax-o-melter"] = 1,
  ["wax-o-pouring-line"] = 1,
  ["wax-o-wax-pipe"] = 5,
  ["wax-o-ozokerite"] = 20,
  ["wax-o-rush-wick"] = 10,
  ["burner-mining-drill"] = 1,
  ["stone-furnace"] = 1,
  ["burner-inserter"] = 4,
  ["wax-o-sealed-crate"] = 2,
}

local function add_starter_kit()
  if not (remote.interfaces["freeplay"] and remote.interfaces["freeplay"]["get_created_items"]) then return end
  local items = remote.call("freeplay", "get_created_items")
  for name, count in pairs(STARTER_KIT) do
    if prototypes.item[name] then items[name] = (items[name] or 0) + count end
  end
  remote.call("freeplay", "set_created_items", items)
end

local core = {
  on_init = function()
    if remote.interfaces["freeplay"] then
      remote.call("freeplay", "set_disable_crashsite", true)
      remote.call("freeplay", "set_skip_intro", true)
    end
    add_starter_kit()
    local surface = wax_o_surface()
    setup_force(game.forces.player, surface)
    storage.started = true
  end,
  events = {
    [defines.events.on_player_created] = function(event)
      local player = game.get_player(event.player_index)
      if player then move_to_wax_o(player) end
    end,
    -- until the shuttle to Nauvis has left, a player who respawns lands on Wax-O again
    [defines.events.on_player_respawned] = function(event)
      local player = game.get_player(event.player_index)
      if player and player.surface.name == "nauvis" and not storage.left_wax_o then move_to_wax_o(player) end
    end,
  },
}

-- Gather the core and the modules present.
local modules = {core}
for _, name in pairs({"bees", "coast", "workshop", "logistics", "departure"}) do
  local ok, module = pcall(require, "scripts." .. name)
  if ok and type(module) == "table" then
    table.insert(modules, module)
  elseif not ok and not string.find(tostring(module), "not found", 1, true) then
    error(module)
  end
end

local handlers, nth_tick = {}, {}
for _, module in pairs(modules) do
  for event, handler in pairs(module.events or {}) do
    handlers[event] = handlers[event] or {}
    table.insert(handlers[event], handler)
  end
  for ticks, handler in pairs(module.on_nth_tick or {}) do
    nth_tick[ticks] = nth_tick[ticks] or {}
    table.insert(nth_tick[ticks], handler)
  end
end
for event, list in pairs(handlers) do
  script.on_event(event, function(e) for _, handler in pairs(list) do handler(e) end end)
end
for ticks, list in pairs(nth_tick) do
  script.on_nth_tick(ticks, function(e) for _, handler in pairs(list) do handler(e) end end)
end

script.on_init(function()
  for _, module in pairs(modules) do if module.on_init then module.on_init() end end
end)
script.on_configuration_changed(function(data)
  for _, module in pairs(modules) do if module.on_configuration_changed then module.on_configuration_changed(data) end end
end)
script.on_load(function()
  for _, module in pairs(modules) do if module.on_load then module.on_load() end end
end)

local interface = {
  -- for tests and other mods: the Wax-O surface (created if needed)
  surface = function() return wax_o_surface() end,
}
for _, module in pairs(modules) do
  for name, fn in pairs(module.remote or {}) do interface[name] = fn end
end
remote.add_interface("wax-o", interface)
