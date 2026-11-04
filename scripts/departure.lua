-- Departure module, runtime:
--  * the wax shuttle: opening the shuttle silo shows a launch button; after a
--    countdown, every player standing by the silo flies to Nauvis with the
--    silo's cargo, which lands in a capsule near Nauvis' spawn. The silo is
--    used up. Each rider is marked as gone in storage.twin (no more respawns
--    on their planet, scripts/twin.lua); storage.left_wax_o (a shuttle left
--    Wax-O) is kept for compatibility, storage.left_magneta is its twin.
--    Each planet has its own silo: wax-o-shuttle-silo on Wax-O,
--    magneta-shuttle-silo on Magneta (prototypes/exchange.lua).
--  * hornet raids: now and then a group of hornets leaves the nearest nest
--    to attack a beehive (bees module), as Asian hornets hunt at the hive.
--  * night moths: at night, moths gather around working Wax-O machines and
--    lamps, and are gone at dawn.
-- All enemy activity follows the map: none with enemy bases turned off or in
-- peaceful mode.

local M = {}

local COUNTDOWN = 10 * 60      -- ticks
local BOARDING_RADIUS = 8      -- tiles around the silo centre
local MOTH_CAP = 40
local MOTH_NIGHT = 0.55        -- surface darkness above which moths come out
local MOTH_DAWN = 0.3
local RAID_EVERY = {3 * 3600, 6 * 3600}

-- the shuttle silos, by entity name: the planet each one leaves
local SILOS = {["wax-o-shuttle-silo"] = "wax-o", ["magneta-shuttle-silo"] = "magneta"}

local function is_silo(entity)
  return entity and entity.valid and SILOS[entity.name] ~= nil
end

local function state()
  storage.departure = storage.departure or {launches = {}, moths = {}, next_raid = nil}
  return storage.departure
end

local function wax_o()
  return game.surfaces["wax-o"]
end

local function enemies_allowed(surface)
  if not surface or surface.peaceful_mode then return false end
  local control = surface.map_gen_settings.autoplace_controls and surface.map_gen_settings.autoplace_controls["enemy-base"]
  return not control or (control.size or 1) > 0
end

local function command(unit, cmd)
  local commandable = unit.commandable or unit
  if commandable and commandable.set_command then commandable.set_command(cmd) end
end

-- ---------------------------------------------------------------- shuttle

local function passengers(silo)
  local list = {}
  for _, player in pairs(silo.force.players) do
    local character = player.character
    if character and character.valid and character.surface == silo.surface then
      local dx, dy = character.position.x - silo.position.x, character.position.y - silo.position.y
      if dx * dx + dy * dy <= BOARDING_RADIUS * BOARDING_RADIUS then table.insert(list, player) end
    end
  end
  return list
end

local function nauvis()
  local surface = game.surfaces.nauvis
  if not surface and game.planets.nauvis then surface = game.planets.nauvis.create_surface() end
  return surface
end

--- Launches the shuttle at once: passengers and cargo land on Nauvis.
local function launch(silo)
  if not (silo and silo.valid) then return false end
  local force, from = silo.force, silo.surface
  local target = nauvis()
  if not target then return false end
  local riders = passengers(silo)

  -- cargo: everything loaded in the silo
  local cargo = {}
  local inventory = silo.get_inventory(defines.inventory.chest)
  if inventory then
    for i = 1, #inventory do
      local stack = inventory[i]
      if stack.valid_for_read then table.insert(cargo, {name = stack.name, count = stack.count, quality = stack.quality}) end
    end
  end

  -- landing: a capsule near Nauvis' spawn
  local spawn = force.get_spawn_position(target)
  target.request_to_generate_chunks(spawn, 3)
  target.force_generate_chunk_requests()
  local landing = target.find_non_colliding_position("wax-o-shuttle-capsule", {spawn.x + 6, spawn.y + 6}, 40, 1) or spawn
  local capsule = target.create_entity{name = "wax-o-shuttle-capsule", position = landing, force = force}
  for _, stack in pairs(cargo) do
    local inserted = capsule and capsule.insert(stack) or 0
    if inserted < stack.count then
      target.spill_item_stack{position = landing, stack = {name = stack.name, count = stack.count - inserted, quality = stack.quality},
                              enable_looted = true, allow_belts = false}
    end
  end

  -- the silo goes up in flame and smoke
  local position = silo.position
  silo.destroy()
  for _, name in pairs({"massive-explosion", "big-explosion"}) do
    if prototypes.entity[name] then from.create_entity{name = name, position = position} break end
  end

  for _, player in pairs(riders) do
    if player.vehicle then player.driving = false end
    local spot = target.find_non_colliding_position("character", landing, 20, 0.5) or landing
    player.teleport(spot, target)
    -- this rider has left their planet: no more respawns there (scripts/twin.lua)
    local twin = storage.twin
    if twin and twin.players then
      twin.players[player.index] = twin.players[player.index] or {kits = {}}
      twin.players[player.index].left = true
    end
  end
  force.chart(target, {{landing.x - 96, landing.y - 96}, {landing.x + 96, landing.y + 96}})
  if game.planets.nauvis and not force.is_space_location_unlocked("nauvis") then force.unlock_space_location("nauvis") end
  local gps = string.format("[gps=%d,%d,%s]", landing.x, landing.y, target.name)
  if from.name == "magneta" then
    storage.left_magneta = true
    force.print({"wax-o-exchange.launched-magneta", #riders, #cargo, gps})
  else
    storage.left_wax_o = true
    force.print({"wax-o-departure.launched", #riders, #cargo, gps})
  end
  return true
end

local function close_gui(player)
  local frame = player.gui.relative["wax-o-shuttle"]
  if frame then frame.destroy() end
end

local function open_gui(player, silo)
  close_gui(player)
  local frame = player.gui.relative.add{
    type = "frame", name = "wax-o-shuttle", direction = "vertical", caption = {"wax-o-departure.title"},
    anchor = {gui = defines.relative_gui_type.container_gui, position = defines.relative_gui_position.right,
              name = silo.name},
  }
  frame.style.maximal_width = 320
  local text = frame.add{type = "label", caption = {"wax-o-departure.explain", BOARDING_RADIUS}}
  text.style.single_line = false
  frame.add{type = "label", name = "riders", caption = {"wax-o-departure.riders", #passengers(silo)}}
  local pending = state().launches[silo.unit_number]
  frame.add{
    type = "button", name = "wax-o-launch", style = "confirm_button",
    caption = pending and {"wax-o-departure.cancel"} or {"wax-o-departure.launch"},
    tags = {silo = silo.unit_number},
  }
end

local function start_countdown(silo, player)
  local launches = state().launches
  if launches[silo.unit_number] then
    launches[silo.unit_number] = nil
    silo.force.print({"wax-o-departure.cancelled", player.name})
    return
  end
  launches[silo.unit_number] = {silo = silo, at = game.tick + COUNTDOWN}
  silo.force.print({"wax-o-departure.countdown", player.name, COUNTDOWN / 60,
                    string.format("[gps=%d,%d,%s]", silo.position.x, silo.position.y, silo.surface.name)})
end

local function tick_launches()
  local launches = state().launches
  for id, launch_state in pairs(launches) do
    local silo = launch_state.silo
    if not (silo and silo.valid) then
      launches[id] = nil
    else
      local left = launch_state.at - game.tick
      for _, player in pairs(passengers(silo)) do
        player.create_local_flying_text{text = {"wax-o-departure.seconds", math.ceil(left / 60)}, position = silo.position}
      end
      if prototypes.trivial_smoke["smoke-fast"] then
        silo.surface.create_trivial_smoke{name = "smoke-fast", position = {silo.position.x + math.random() - 0.5, silo.position.y + 1.5}}
      end
      if left <= 0 then
        launches[id] = nil
        launch(silo)
      end
    end
  end
end

-- ---------------------------------------------------------------- hornets

local function hornet_raid(surface)
  if not prototypes.entity["wax-o-beehive"] then return end
  local hives = surface.find_entities_filtered{name = "wax-o-beehive", limit = 200}
  if #hives == 0 then return end
  local hive = hives[math.random(#hives)]
  local nests = surface.find_entities_filtered{name = "wax-o-hornet-nest", position = hive.position, radius = 300}
  if #nests == 0 then return end
  local nearest, best = nil, math.huge
  for _, nest in pairs(nests) do
    local dx, dy = nest.position.x - hive.position.x, nest.position.y - hive.position.y
    if dx * dx + dy * dy < best then nearest, best = nest, dx * dx + dy * dy end
  end
  local evolution = game.forces.enemy.get_evolution_factor(surface)
  local count = 3 + math.floor(evolution * 12)
  for _ = 1, count do
    local spot = surface.find_non_colliding_position("wax-o-hornet", nearest.position, 8, 0.5)
    if spot then
      local hornet = surface.create_entity{name = "wax-o-hornet", position = spot, force = "enemy"}
      if hornet then
        command(hornet, {type = defines.command.attack, target = hive, distraction = defines.distraction.by_damage})
      end
    end
  end
end

local function tick_hornets()
  local surface = wax_o()
  if not enemies_allowed(surface) then return end
  local root = state()
  if not root.next_raid then root.next_raid = game.tick + math.random(RAID_EVERY[1], RAID_EVERY[2]) return end
  if game.tick < root.next_raid then return end
  root.next_raid = game.tick + math.random(RAID_EVERY[1], RAID_EVERY[2])
  hornet_raid(surface)
end

-- ---------------------------------------------------------------- moths

local lit_names
local function lit_entity_names()
  if lit_names then return lit_names end
  lit_names = {}
  for name, proto in pairs(prototypes.entity) do
    if (proto.type == "assembling-machine" and string.find(name, "^wax%-o%-")) or proto.type == "lamp" then
      table.insert(lit_names, name)
    end
  end
  return lit_names
end

local function is_lit(entity)
  if entity.type == "lamp" then return entity.status == defines.entity_status.working end
  return entity.status == defines.entity_status.working
end

local function tick_moths()
  local surface = wax_o()
  local root = state()
  local alive = {}
  for _, moth in pairs(root.moths) do
    if moth.valid then table.insert(alive, moth) end
  end
  root.moths = alive
  if not surface then return end
  local darkness = surface.darkness
  if darkness < MOTH_DAWN then  -- dawn: moths hide away
    for _, moth in pairs(root.moths) do moth.destroy() end
    root.moths = {}
    return
  end
  if darkness < MOTH_NIGHT or not enemies_allowed(surface) or #root.moths >= MOTH_CAP then return end
  local names = lit_entity_names()
  if #names == 0 then return end
  local candidates = surface.find_entities_filtered{name = names, force = "player", limit = 300}
  local lit = {}
  for _, entity in pairs(candidates) do
    if is_lit(entity) then table.insert(lit, entity) end
  end
  if #lit == 0 then return end
  for _ = 1, math.min(2, #lit) do
    local target = lit[math.random(#lit)]
    for _ = 1, math.random(2, 4) do
      if #root.moths >= MOTH_CAP then return end
      local a = math.random() * 2 * math.pi
      local d = 25 + math.random() * 10
      local spot = surface.find_non_colliding_position("wax-o-moth",
        {target.position.x + d * math.cos(a), target.position.y + d * math.sin(a)}, 8, 0.5)
      if spot then
        local moth = surface.create_entity{name = "wax-o-moth", position = spot, force = "enemy"}
        if moth then
          table.insert(root.moths, moth)
          command(moth, {type = defines.command.attack, target = target, distraction = defines.distraction.none})
        end
      end
    end
  end
end

-- ---------------------------------------------------------------- only hornets and moths on Wax-O

-- Hornet nests are copies of the biter spawner, so when hornets settle a new
-- colony Factorio may build any spawner or worm of the game there. On Wax-O,
-- a biter or spitter spawner becomes a hornet nest; worms and stray biters go.
local function is_wax_o_enemy(entity)
  return string.find(entity.name, "^wax%-o%-") ~= nil
end

local function keep_wax_o_wild(entity)
  if not (entity and entity.valid) or entity.surface.name ~= "wax-o" or is_wax_o_enemy(entity) then return end
  if entity.force.name ~= "enemy" then return end
  local surface, position, kind = entity.surface, entity.position, entity.type
  entity.destroy()
  if kind == "unit-spawner" then
    surface.create_entity{name = "wax-o-hornet-nest", position = position, force = "enemy"}
  end
end

local function sweep_wax_o()
  local surface = wax_o()
  if not surface then return end
  for _, entity in pairs(surface.find_entities_filtered{force = "enemy", type = {"unit-spawner", "turret", "unit"}}) do
    keep_wax_o_wild(entity)
  end
end

-- ---------------------------------------------------------------- module

M.on_init = function() state() end
M.on_configuration_changed = function() state() lit_names = nil sweep_wax_o() end

M.events = {
  [defines.events.on_biter_base_built] = function(event) keep_wax_o_wild(event.entity) end,
  [defines.events.on_chunk_generated] = function(event)
    if event.surface.name ~= "wax-o" then return end
    for _, entity in pairs(event.surface.find_entities_filtered{area = event.area, force = "enemy",
                                                                type = {"unit-spawner", "turret", "unit"}}) do
      keep_wax_o_wild(entity)
    end
  end,
  [defines.events.on_gui_opened] = function(event)
    local entity = event.entity
    if is_silo(entity) then
      open_gui(game.get_player(event.player_index), entity)
    end
  end,
  [defines.events.on_gui_closed] = function(event)
    if is_silo(event.entity) then
      close_gui(game.get_player(event.player_index))
    end
  end,
  [defines.events.on_gui_click] = function(event)
    local element = event.element
    if not (element and element.valid and element.name == "wax-o-launch") then return end
    local player = game.get_player(event.player_index)
    local id = element.tags and element.tags.silo
    local silo = player.opened
    if not (silo and silo.object_name == "LuaEntity" and is_silo(silo) and silo.unit_number == id) then return end
    start_countdown(silo, player)
    open_gui(player, silo)
  end,
}

M.on_nth_tick = {
  [30] = tick_launches,
  [600] = function()
    tick_hornets()
    tick_moths()
  end,
}

M.remote = {
  -- true once a shuttle has left Wax-O
  left_wax_o = function() return storage.left_wax_o == true end,
  -- true once a shuttle has left Magneta
  left_magneta = function() return storage.left_magneta == true end,
  -- the players' home surface: their planet ("wax-o" or "magneta", see
  -- scripts/twin.lua) until they leave by shuttle, then "nauvis". Without a
  -- player index: "wax-o" until a shuttle has left.
  home_surface = function(player_index)
    local twin = storage.twin
    local rec = player_index and twin and twin.players and twin.players[player_index]
    if rec then
      if rec.left then return "nauvis" end
      if rec.home then return rec.home end
    end
    return storage.left_wax_o and "nauvis" or "wax-o"
  end,
  -- tests: launch a shuttle silo now (by unit number), on Wax-O or Magneta
  launch_shuttle = function(unit_number)
    local names = {}
    for name in pairs(SILOS) do
      if prototypes.entity[name] then table.insert(names, name) end
    end
    for _, planet in pairs({"wax-o", "magneta"}) do
      local surface = game.surfaces[planet]
      if surface then
        for _, silo in pairs(surface.find_entities_filtered{name = names}) do
          if silo.unit_number == unit_number then return launch(silo) end
        end
      end
    end
    return false
  end,
}

return M
