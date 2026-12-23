-- Departure module, runtime: Wax-O's enemies, and who has left the twin planets
-- (the shuttles themselves: scripts/shuttle.lua).
--  * hornet raids: now and then a group of hornets leaves the nearest nest
--    to attack a beehive (bees module), as Asian hornets hunt at the hive.
--  * night moths: at night, moths gather around working Wax-O machines and
--    lamps, and are gone at dawn.
-- All enemy activity follows the map: none with enemy bases turned off or in
-- peaceful mode.

local M = {}

local MOTH_CAP = 40
local MOTH_NIGHT = 0.55        -- surface darkness above which moths come out
local MOTH_DAWN = 0.3
local RAID_EVERY = {3 * 3600, 6 * 3600}

local function state()
  storage.departure = storage.departure or {moths = {}, next_raid = nil}
  return storage.departure
end

local function wax_o()
  return game.surfaces["wax-o"]
end

local function enemies_allowed(surface)
  if not surface or surface.peaceful_mode then return false end
  local control = surface.map_gen_settings.autoplace_controls and surface.map_gen_settings.autoplace_controls["wax-o-hornet-nest"]
  return not control or (control.size or 1) > 0
end

local function command(unit, cmd)
  local commandable = unit.commandable or unit
  if commandable and commandable.set_command then commandable.set_command(cmd) end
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

-- Up to 0.6.7 the nests used the game's "enemy-base" map control, shared with
-- Nauvis: hornets grew there too. On older saves, Wax-O takes the hornets' own
-- control (with the settings chosen at the start) and the others lose theirs.
local function hornets_only_on_wax_o()
  for _, surface in pairs(game.surfaces) do
    if surface.name == "wax-o" then
      local settings = surface.map_gen_settings
      local controls = settings.autoplace_controls
      if controls and controls["enemy-base"] then
        controls["wax-o-hornet-nest"] = controls["enemy-base"]
        controls["enemy-base"] = nil
        surface.map_gen_settings = settings
      end
    else
      for _, entity in pairs(surface.find_entities_filtered{name = {"wax-o-hornet-nest", "wax-o-hornet"}}) do
        entity.destroy()
      end
    end
  end
end

-- An expansion party may build any spawner: elsewhere, a hornet nest becomes
-- one of the biters' own.
local function keep_hornets_home(entity)
  if not (entity and entity.valid) or entity.name ~= "wax-o-hornet-nest" or entity.surface.name == "wax-o" then return end
  local surface, position = entity.surface, entity.position
  entity.destroy()
  if surface.name == "nauvis" then
    surface.create_entity{name = "biter-spawner", position = position, force = "enemy"}
  end
end

-- Nauvis exists from the start, and expansion parties settle there during all
-- of act I (13 hours in a real game) with no player to hold them back: they
-- reached 32 tiles from the landing site. Until a shuttle has left, what they
-- build there is removed; the nests of the map itself stay.
local function keep_nauvis_waiting(entity)
  if storage.left_wax_o or storage.left_magneta then return end
  if entity and entity.valid and entity.surface.name == "nauvis" then entity.destroy() end
end

-- ---------------------------------------------------------------- module

M.on_init = function() state() end
M.on_configuration_changed = function()
  state()
  lit_names = nil
  hornets_only_on_wax_o()
  sweep_wax_o()
end

M.events = {
  [defines.events.on_biter_base_built] = function(event)
    keep_nauvis_waiting(event.entity)
    keep_hornets_home(event.entity)
    keep_wax_o_wild(event.entity)
  end,
  [defines.events.on_chunk_generated] = function(event)
    if event.surface.name ~= "wax-o" then return end
    for _, entity in pairs(event.surface.find_entities_filtered{area = event.area, force = "enemy",
                                                                type = {"unit-spawner", "turret", "unit"}}) do
      keep_wax_o_wild(entity)
    end
  end,
}

M.on_nth_tick = {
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
}

return M
