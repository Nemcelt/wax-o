-- Start on Wax-O: the players land on Wax-O instead of Nauvis.
-- Freeplay's crash site and intro (both on Nauvis) are turned off.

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

script.on_init(function()
  if remote.interfaces["freeplay"] then
    remote.call("freeplay", "set_disable_crashsite", true)
    remote.call("freeplay", "set_skip_intro", true)
  end
  local surface = wax_o_surface()
  setup_force(game.forces.player, surface)
  storage.started = true
end)

script.on_event(defines.events.on_player_created, function(event)
  local player = game.get_player(event.player_index)
  if player then move_to_wax_o(player) end
end)

-- Until the shuttle to Nauvis exists, a player who respawns lands on Wax-O again.
script.on_event(defines.events.on_player_respawned, function(event)
  local player = game.get_player(event.player_index)
  if player and player.surface.name == "nauvis" and not storage.left_wax_o then move_to_wax_o(player) end
end)

remote.add_interface("wax-o", {
  -- for tests and other mods: the Wax-O surface (created if needed)
  surface = function() return wax_o_surface() end,
})
