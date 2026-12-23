-- Shuttle module, runtime: the departure to Nauvis.
--  * Boarding: opening a shuttle silo shows a "Board" button; the player takes a
--    hidden seat in the shuttle. Everybody leaves or nobody does: the
--    countdown starts when every player still on the twin planets is aboard,
--    and stops as soon as one gets off (or disconnects). In solo mode,
--    disconnected players are not waited for.
--  * Launch: every shuttle standing on the two planets takes off with its
--    cargo and its passengers, in a cargo pod filmed by the processions of
--    prototypes/shuttle.lua. Players only keep the armor they wear: the rest
--    waits in the launch pad, which becomes a chest.
--  * Landing: the cargo is found in the capsule. Each rider is marked as gone in
--    storage.twin (no more respawns on their planet, scripts/twin.lua);
--    storage.left_wax_o / left_magneta: a shuttle has left that planet.
-- State: storage.shuttle.

local M = {}

local COUNTDOWN = 10 * 60          -- ticks
local PERIOD = 10                  -- ticks between two checks of the boarding
local PRE_SMOKE = 3 * 60           -- the first smoke, before the launch
local SMOKE = 330                  -- and after it
local BOARD = "wax-o-boarding"     -- the window everybody sees while someone is aboard
local PANEL = "wax-o-shuttle"      -- beside a silo's inventory

-- the shuttle silos: planet left, and the prototypes of the flight
local SILOS = {
  ["wax-o-shuttle-silo"] = {planet = "wax-o", pod = "wax-o-shuttle-pod", pad = "wax-o-launch-pad",
                            capsule = "wax-o-shuttle-capsule", smoke = "wax-o-shuttle-smoke"},
  ["magneta-shuttle-silo"] = {planet = "magneta", pod = "magneta-shuttle-pod", pad = "magneta-launch-pad",
                              capsule = "magneta-shuttle-capsule", smoke = "magneta-shuttle-smoke"},
}
local PLANETS = {"wax-o", "magneta"}

local function kind_of(entity)
  return entity and entity.valid and SILOS[entity.name] or nil
end

--- storage.shuttle: aboard = {player index = {silo, seat}}, launch_at = tick or
--- nil, flights = {pod unit number = {...}}, smoke = {{surface, position, name, from}}
local function state()
  storage.shuttle = storage.shuttle or {aboard = {}, flights = {}, smoke = {}}
  return storage.shuttle
end

local function solo()
  local setting = settings.global["wax-o-solo-mode"]
  return setting ~= nil and setting.value == true
end

local function gps(surface, position)
  return string.format("[gps=%d,%d,%s]", position.x, position.y, surface.name)
end

-- ---------------------------------------------------------------- who leaves

--- The players who leave together: everyone who has not left the twin planets.
local function travellers(force)
  local list, twin = {}, storage.twin
  for _, player in pairs(force.players) do
    local rec = twin and twin.players and twin.players[player.index]
    local here = rec and rec.state == "landed" or player.connected
    if here and not (rec and rec.left) and (player.connected or not solo()) then table.insert(list, player) end
  end
  return list
end

local function is_aboard(player)
  local seat = state().aboard[player.index]
  return seat ~= nil and seat.seat.valid and seat.silo.valid and player.connected and player.vehicle == seat.seat
end

local function everyone_aboard(force)
  local list = travellers(force)
  for _, player in pairs(list) do
    if not is_aboard(player) then return false end
  end
  return #list > 0
end

-- ---------------------------------------------------------------- windows

local function close_panel(player)
  local frame = player.gui.relative[PANEL]
  if frame then frame.destroy() end
end

local function open_panel(player, silo)
  close_panel(player)
  local frame = player.gui.relative.add{
    type = "frame", name = PANEL, direction = "vertical", caption = {"wax-o-shuttle.title"},
    anchor = {gui = defines.relative_gui_type.container_gui, position = defines.relative_gui_position.right, name = silo.name},
  }
  frame.style.maximal_width = 320
  for _, key in pairs({"explain", "luggage"}) do
    frame.add{type = "label", caption = {"wax-o-shuttle." .. key}}.style.single_line = false
  end
  local aboard = is_aboard(player)
  frame.add{type = "button", name = aboard and "wax-o-alight" or "wax-o-board",
            style = aboard and "red_button" or "confirm_button",
            caption = {aboard and "wax-o-shuttle.alight" or "wax-o-shuttle.board"}, tags = {silo = silo.unit_number}}
end

local function close_board(player)
  local frame = player.gui.screen[BOARD]
  if frame then frame.destroy() end
end

--- The boarding window, for every traveller while someone is aboard: who is
--- aboard, who is missing, the countdown.
local function draw_board(player, list)
  close_board(player)
  local frame = player.gui.screen.add{type = "frame", name = BOARD, direction = "vertical", caption = {"wax-o-shuttle.board-title"}}
  frame.style.width = 380
  frame.location = {x = math.max(0, math.floor((player.display_resolution.width - 380 * player.display_scale) / 2)),
                    y = math.floor(70 * player.display_scale)}
  local inner = frame.add{type = "frame", name = "inner", style = "inside_shallow_frame_with_padding", direction = "vertical"}
  inner.style.horizontally_stretchable = true
  local rows = inner.add{type = "table", name = "rows", column_count = 3}
  rows.style.horizontal_spacing = 10
  for _, other in pairs(list) do
    local aboard = is_aboard(other)
    local rec = storage.twin and storage.twin.players and storage.twin.players[other.index]
    local planet = rec and rec.home or other.physical_surface.name
    rows.add{type = "sprite", sprite = game.planets[planet] and "space-location/" .. planet or "entity/character",
             resize_to_sprite = false}.style.size = 28
    local name = rows.add{type = "label", caption = other.name}
    name.style.font = "default-semibold"
    name.style.minimal_width = 120
    local status = rows.add{type = "label", caption = {"wax-o-shuttle." .. (aboard and "aboard"
                                                                             or other.connected and "missing" or "offline")}}
    status.style.font_color = aboard and {0.45, 0.9, 0.45} or {1, 0.75, 0.3}
  end
  if state().launch_at then
    local flow = inner.add{type = "flow", name = "count", direction = "horizontal"}
    flow.style.horizontally_stretchable = true
    flow.style.horizontal_align = "center"
    flow.style.top_margin = 8
    flow.add{type = "label", name = "seconds", caption = ""}.style.font = "wax-o-countdown"
  end
  local mine = is_aboard(player)
  if mine then
    local button = frame.add{type = "button", name = "wax-o-alight", style = "red_button", caption = {"wax-o-shuttle.alight"}}
    button.style.top_margin = 8
    button.style.horizontally_stretchable = true
  else
    local hint = frame.add{type = "label", caption = {"wax-o-shuttle.hint"}}
    hint.style.single_line = false
    hint.style.top_margin = 8
  end
end

local function draw_boards(force)
  local someone = next(state().aboard) ~= nil
  local list = travellers(force)
  for _, player in pairs(force.connected_players) do close_board(player) end
  if not someone then return end
  for _, player in pairs(list) do
    if player.connected then draw_board(player, list) end
  end
end

local function draw_seconds(force, left)
  for _, player in pairs(force.connected_players) do
    local frame = player.gui.screen[BOARD]
    local flow = frame and frame.inner.count
    if flow then flow.seconds.caption = tostring(math.max(0, math.ceil(left / 60))) end
  end
end

-- ---------------------------------------------------------------- boarding

local function stop_countdown(force, player)
  local root = state()
  if not root.launch_at then return end
  root.launch_at, root.smoke = nil, {}
  force.print({"wax-o-shuttle.stopped", player.name}, {color = {1, 0.75, 0.3}})
end

--- A player leaves the shuttle, whatever the reason.
local function alight(player)
  local root = state()
  local place = root.aboard[player.index]
  if not place then return end
  root.aboard[player.index] = nil
  if place.seat.valid then
    if player.vehicle == place.seat then player.driving = false end
    place.seat.destroy()
  end
  stop_countdown(player.force, player)
  draw_boards(player.force)
end

local function board(player, silo)
  if is_aboard(player) or not player.character then return false end
  local root = state()
  root.aboard[player.index] = nil
  if player.vehicle then player.driving = false end
  local seat = silo.surface.create_entity{name = "wax-o-shuttle-seat", position = silo.position, force = silo.force}
  if not seat then return false end
  seat.destructible = false
  seat.set_driver(player)
  if player.vehicle ~= seat then seat.destroy() return false end
  root.aboard[player.index] = {silo = silo, seat = seat}
  player.opened = nil
  player.force.print({"wax-o-shuttle.boarded", player.name})
  if everyone_aboard(player.force) then
    root.launch_at = game.tick + COUNTDOWN
    -- the landing site, so that nothing waits for it later
    local nauvis = game.planets.nauvis.surface or game.planets.nauvis.create_surface()
    nauvis.request_to_generate_chunks(player.force.get_spawn_position(nauvis), 3)
  end
  draw_boards(player.force)
  if root.launch_at then draw_seconds(player.force, COUNTDOWN) end
  return true
end

-- ---------------------------------------------------------------- launch

local BELONGINGS = {"character_main", "character_guns", "character_ammo", "character_trash"}

--- Everything the player carries, but the armor they wear, goes in the pad.
local function leave_belongings(player, pad)
  for _ = 1, 1000 do
    local queue = player.crafting_queue
    if not (queue and queue[1]) then break end
    player.cancel_crafting{index = queue[1].index, count = queue[1].count}
  end
  player.clear_cursor()
  local chest = pad.get_inventory(defines.inventory.chest)
  for _, key in pairs(BELONGINGS) do
    local inventory = player.character.get_inventory(defines.inventory[key])
    for i = 1, inventory and #inventory or 0 do
      local stack = inventory[i]
      if stack.valid_for_read then
        local slot = chest.find_empty_stack(stack.name)
        if slot then
          slot.transfer_stack(stack)
        else
          pad.surface.spill_item_stack{position = pad.position, stack = stack, allow_belts = false}
          stack.clear()
        end
      end
    end
  end
  chest.sort_and_merge()
end

--- One shuttle takes off for `landing`, with `riders` and its cargo.
local function launch(silo, riders, landing)
  local kind, root = kind_of(silo), state()
  local force, surface, position = silo.force, silo.surface, silo.position
  local nauvis = game.surfaces.nauvis

  local hold = silo.get_inventory(defines.inventory.chest)
  local cargo, stacks = game.create_inventory(#hold), 0
  for i = 1, #hold do
    if hold[i].valid_for_read then
      stacks = stacks + 1
      cargo[stacks].transfer_stack(hold[i])
    end
  end
  silo.destroy()
  local pad = surface.create_entity{name = kind.pad, position = position, force = force}

  -- one pod per rider (a pod seats one player), all alike; the first one
  -- carries the cargo, and leaves even when nobody is aboard
  for i = 1, math.max(1, #riders) do
    local player = riders[i]
    local pod = surface.create_entity{name = kind.pod, position = position, force = force}
    if player then
      local place = root.aboard[player.index]
      root.aboard[player.index] = nil
      close_board(player)
      close_panel(player)
      if place and place.seat.valid then
        player.driving = false
        place.seat.destroy()
      end
      leave_belongings(player, pad)
      pod.set_passenger(player)
      local twin = storage.twin
      if twin and twin.players then
        twin.players[player.index] = twin.players[player.index] or {kits = {}}
        twin.players[player.index].left = true
      end
    end
    pod.cargo_pod_destination = {type = defines.cargo_destination.surface, surface = nauvis,
                                 position = {landing.x + (i - 1) * 3, landing.y}, land_at_exact_position = true}
    root.flights[pod.unit_number] = {pod = pod, lead = i == 1, cargo = i == 1 and cargo or nil, stacks = stacks, riders = #riders,
                                     landing = landing, capsule = kind.capsule, planet = kind.planet, force = force}
  end
  table.insert(root.smoke, {surface = surface, position = position, name = kind.smoke, from = game.tick})
  if kind.planet == "magneta" then storage.left_magneta = true else storage.left_wax_o = true end
  if not force.is_space_location_unlocked("nauvis") then force.unlock_space_location("nauvis") end
end

local function silos()
  local list, names = {}, {}
  for name in pairs(SILOS) do if prototypes.entity[name] then table.insert(names, name) end end
  for _, planet in pairs(PLANETS) do
    local surface = game.surfaces[planet]
    for _, silo in pairs(surface and surface.find_entities_filtered{name = names} or {}) do table.insert(list, silo) end
  end
  return list
end

--- Places for `count` capsules near Nauvis' spawn, side by side.
local function landings(force, count)
  local nauvis = game.planets.nauvis.surface or game.planets.nauvis.create_surface()
  local spawn = force.get_spawn_position(nauvis)
  nauvis.request_to_generate_chunks(spawn, 3)
  nauvis.force_generate_chunk_requests()
  force.chart(nauvis, {{spawn.x - 96, spawn.y - 96}, {spawn.x + 96, spawn.y + 96}})
  local list = {}
  for i = 1, count do
    -- side by side, but never on the place another shuttle takes (a lake or a
    -- cliff near spawn may push two of them to the same spot)
    local x = spawn.x + (i - (count + 1) / 2) * 9
    for step = 0, 5 do
      local wanted = {x + step * 9, spawn.y + 5}
      local place = nauvis.find_non_colliding_position("wax-o-shuttle-capsule", wanted, 60, 1) or {x = wanted[1], y = wanted[2]}
      local free = true
      for j = 1, i - 1 do
        if math.abs(list[j].x - place.x) < 6 and math.abs(list[j].y - place.y) < 6 then free = false end
      end
      list[i] = place
      if free then break end
    end
  end
  return list
end

--- Everybody is aboard: every shuttle with a passenger or a cargo takes off.
local function launch_all(force)
  local root = state()
  root.launch_at, root.smoke = nil, {}
  local leaving = {}
  for _, silo in pairs(silos()) do
    local riders = {}
    for _, player in pairs(travellers(force)) do
      local place = root.aboard[player.index]
      if place and place.silo == silo then table.insert(riders, player) end
    end
    if silo.force == force and (#riders > 0 or not silo.get_inventory(defines.inventory.chest).is_empty()) then
      table.insert(leaving, {silo = silo, riders = riders})
    end
  end
  local places = landings(force, #leaving)
  for i, shuttle in pairs(leaving) do launch(shuttle.silo, shuttle.riders, places[i]) end
  force.print({"wax-o-shuttle.launched"})
end

-- ---------------------------------------------------------------- landing

--- The cargo of a flight goes in its capsule.
local function deliver(id, capsule)
  local root = state()
  local flight = root.flights[id]
  if not flight then return end
  root.flights[id] = nil
  if not flight.lead then
    -- the other riders of a shuttle: their pod left an empty capsule
    if capsule and capsule.valid then capsule.destroy() end
    return
  end
  local nauvis = game.surfaces.nauvis
  if not (capsule and capsule.valid) then
    capsule = nauvis.create_entity{name = flight.capsule, position = flight.landing, force = flight.force}
  end
  local inventory = capsule.get_inventory(defines.inventory.chest)
  for i = 1, #flight.cargo do
    local stack = flight.cargo[i]
    if stack.valid_for_read then
      local slot = inventory.find_empty_stack(stack.name)
      if slot then
        slot.transfer_stack(stack)
      else
        nauvis.spill_item_stack{position = capsule.position, stack = stack, allow_belts = false}
      end
    end
  end
  flight.cargo.destroy()
  for _ = 1, 14 do
    local a, d = math.random() * 2 * math.pi, 0.6 + math.random() * 1.6
    nauvis.create_trivial_smoke{name = "wax-o-shuttle-smoke",
                                position = {capsule.position.x + d * math.cos(a), capsule.position.y + d * 0.6 * math.sin(a)}}
  end
  flight.force.print({"wax-o-shuttle.landed-" .. flight.planet, flight.riders, flight.stacks, gps(nauvis, capsule.position)})
end

-- ---------------------------------------------------------------- module

local function tick_boarding()
  local root = state()
  if next(root.aboard) then
    for index, place in pairs(root.aboard) do
      local player = game.get_player(index)
      if not player then
        if place.seat.valid then place.seat.destroy() end
        root.aboard[index] = nil
      elseif not is_aboard(player) then
        alight(player)
      end
    end
  end
  if root.launch_at then
    local _, place = next(root.aboard)
    local force = place and place.silo.force
    if not force then root.launch_at = nil return end
    -- someone may have joined the game meanwhile
    if not everyone_aboard(force) then
      root.launch_at, root.smoke = nil, {}
      force.print({"wax-o-shuttle.stopped-missing"}, {color = {1, 0.75, 0.3}})
      draw_boards(force)
      return
    end
    local left = root.launch_at - game.tick
    draw_seconds(force, left)
    if left <= PRE_SMOKE and #root.smoke == 0 then
      for _, silo in pairs(silos()) do
        table.insert(root.smoke, {surface = silo.surface, position = silo.position, name = kind_of(silo).smoke, from = root.launch_at})
      end
    end
    if left <= 0 then launch_all(force) end
  end
  -- a pod lost on the way (another mod): its cargo still lands
  for id, flight in pairs(root.flights) do
    if not flight.pod.valid then deliver(id, nil) end
  end
end

--- Smoke rolls out from under the engine, further and thicker as it pushes.
local function tick_smoke()
  local list = state().smoke
  for i = #list, 1, -1 do
    local plume = list[i]
    local t = game.tick - plume.from
    if t > SMOKE or not plume.surface.valid then
      table.remove(list, i)
    else
      local push = t < 0 and 0.15 or math.min(1, 0.25 + t / 170) * (t > 230 and math.max(0, (SMOKE - t) / 100) or 1)
      for _ = 1, math.max(1, math.floor(5 * push + 0.5)) do
        local a = math.random() * 2 * math.pi
        local d = (0.7 + math.random()) * (0.8 + 2.4 * push)
        plume.surface.create_trivial_smoke{name = plume.name,
          position = {plume.position.x + d * math.cos(a), plume.position.y + 0.2 + d * 0.65 * math.sin(a)}}
      end
    end
  end
end

M.on_init = function() state() end
M.on_configuration_changed = function()
  state()
  for _, player in pairs(game.players) do close_panel(player) close_board(player) end
  storage.departure = storage.departure or {}
  storage.departure.launches = nil   -- the countdowns of 0.6.7
end

M.events = {
  [defines.events.on_gui_opened] = function(event)
    if kind_of(event.entity) then open_panel(game.get_player(event.player_index), event.entity) end
  end,
  [defines.events.on_gui_closed] = function(event)
    if kind_of(event.entity) then close_panel(game.get_player(event.player_index)) end
  end,
  [defines.events.on_gui_click] = function(event)
    local element = event.element
    if not (element and element.valid) then return end
    local player = game.get_player(event.player_index)
    if element.name == "wax-o-alight" then
      alight(player)
    elseif element.name == "wax-o-board" then
      local silo = player.opened
      if silo and silo.object_name == "LuaEntity" and kind_of(silo) and silo.unit_number == element.tags.silo then board(player, silo) end
    end
  end,
  [defines.events.on_player_driving_changed_state] = function(event)
    local player = game.get_player(event.player_index)
    local place = state().aboard[event.player_index]
    if place and not is_aboard(player) then alight(player) end
  end,
  [defines.events.on_pre_player_left_game] = function(event) alight(game.get_player(event.player_index)) end,
  [defines.events.on_player_joined_game] = function(event)
    if next(state().aboard) then draw_boards(game.get_player(event.player_index).force) end
  end,
  [defines.events.on_cargo_pod_delivered_cargo] = function(event)
    local pod = event.cargo_pod
    if pod and pod.valid and pod.unit_number then deliver(pod.unit_number, event.spawned_container) end
  end,
}

M.on_nth_tick = {[PERIOD] = tick_boarding, [4] = tick_smoke}

local function silo_numbered(unit_number)
  for _, silo in pairs(silos()) do
    if silo.unit_number == unit_number then return silo end
  end
end

M.remote = {
  -- tests: a player boards a silo, or gets off
  board_shuttle = function(player_index, unit_number)
    local silo = silo_numbered(unit_number)
    return silo ~= nil and board(game.get_player(player_index), silo)
  end,
  leave_shuttle = function(player_index) alight(game.get_player(player_index)) end,
  -- tests: launch one silo now, without passengers
  launch_shuttle = function(unit_number)
    local silo = silo_numbered(unit_number)
    if not silo then return false end
    launch(silo, {}, landings(silo.force, 1)[1])
    return true
  end,
  -- tests: bring every flight to its landing at once
  finish_flights = function()
    for _, step in pairs({"force_finish_ascending", "force_finish_descending"}) do
      for _, flight in pairs(state().flights) do
        if flight.pod.valid then flight.pod[step]() end
      end
    end
    return next(state().flights) == nil
  end,
}

-- The flight needs both planets' prototypes (prototypes/shuttle.lua).
if not prototypes.entity["wax-o-shuttle-seat"] then return {} end
return M
