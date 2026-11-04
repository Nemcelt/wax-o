-- Magneta enemies, runtime: the filing crawlers' raids.
--  * The clock starts when a player first stands on Magneta. Nothing attacks
--    during the first SAFE ticks (35 min); a warning comes WARN ticks before.
--  * Then, now and then, a raid leaves the nest nearest to a powered machine
--    (working electric buildings: the swarms follow the current) and attacks
--    it. Raids grow with a threat that rises slowly over RAMP ticks of play
--    (or with the enemy evolution on Magneta, whichever is higher): first a
--    handful of crawlers, later colossi.
--  * The aurora stirs them: raids come more often at night, and a great
--    magnetic storm (remote "magneta_storm_level" > 1) brings a bigger raid
--    at once.
--  * Only filing enemies on Magneta: a foreign spawner becomes a filing nest,
--    other foreign enemies go. No new nest near the landing site early on.
--  * Loot: crawlers, colossi and nests drop ferrite powder (and magnetite).
-- No raids with the nests turned off in the map settings, in peaceful mode,
-- or when no nest is left within RAID_RADIUS.

local M = {}

local SURFACE = "magneta"
local CRAWLER, COLOSSUS, NEST = "magneta-filing-crawler", "magneta-filing-colossus", "magneta-filing-nest"
local SAFE = 35 * 3600           -- ticks of peace after the first landing
local WARN = 5 * 3600            -- warning this long before the peace ends
local RAMP = 10 * 60 * 3600      -- ticks for the threat to grow from 0 to 1
local INTERVAL = {12 * 3600, 4 * 3600}  -- ticks between raids at threat 0 and 1 (calm sky)
local RAID_RADIUS = 700          -- tiles: nests further away from the target do not raid
local NEAR_START = 160           -- tiles: no new nest this close to the landing site...
local NEAR_GRACE = 60 * 3600     -- ...until this long after the peace ends
local RAIDER_CAP = 150
local MACHINE_TYPES = {"assembling-machine", "furnace", "mining-drill", "lab", "radar", "beacon", "roboport",
                       "electric-energy-interface", "pump", "accumulator", "rocket-silo"}

local function state()
  storage.magneta_enemies = storage.magneta_enemies or {landed = nil, next_raid = nil, raiders = {}, storm = false,
                                                        warned = false, woke = false}
  storage.magneta_enemies.raiders = storage.magneta_enemies.raiders or {}
  return storage.magneta_enemies
end

local function magneta()
  return game.surfaces[SURFACE]
end

local function enemies_allowed(surface)
  if not surface or surface.peaceful_mode then return false end
  local controls = surface.map_gen_settings.autoplace_controls
  local control = controls and controls[NEST]
  return not control or (control.size or 1) > 0
end

local function command(unit, cmd)
  local commandable = unit.commandable or unit
  if commandable and commandable.set_command then commandable.set_command(cmd) end
end

local function print_magneta(message)
  for _, player in pairs(game.connected_players) do
    if player.surface.name == SURFACE then player.print(message) end
  end
end

local function gps(position)
  return string.format("[gps=%d,%d,%s]", position.x, position.y, SURFACE)
end

--- Aurora level: 0.35 at noon, 1 at midnight, up to 1.5 in a great storm.
local function storm_level()
  local interface = remote.interfaces["wax-o"]
  if interface and interface.magneta_storm_level then
    local ok, level = pcall(remote.call, "wax-o", "magneta_storm_level")
    if ok and type(level) == "number" then return level end
  end
  return 0.6
end

--- 0..1: how hard the swarms push.
local function threat(surface)
  local root = state()
  if not root.landed then return 0 end
  local age = game.tick - root.landed - SAFE
  local pressure = math.max(0, math.min(1, age / RAMP))
  local evolution = game.forces.enemy.get_evolution_factor(surface)
  return math.max(pressure, evolution)
end

-- ---------------------------------------------------------------- targets

local electric_names
local function machine_names()
  if electric_names then return electric_names end
  electric_names = {}
  local wanted = {}
  for _, kind in pairs(MACHINE_TYPES) do wanted[kind] = true end
  for name, proto in pairs(prototypes.entity) do
    if wanted[proto.type] and proto.electric_energy_source_prototype then table.insert(electric_names, name) end
  end
  return electric_names
end

local POWERED = {}
for _, key in pairs({"working", "low_power", "charging", "discharging", "fully_charged"}) do
  if defines.entity_status[key] then POWERED[defines.entity_status[key]] = true end
end

--- A random working electric machine of the players on Magneta, or nil.
local function pick_target(surface)
  local names = machine_names()
  if #names == 0 then return nil end
  local machines = surface.find_entities_filtered{name = names, force = "player"}
  if #machines == 0 then return nil end
  for _ = 1, 30 do
    local machine = machines[math.random(#machines)]
    if machine.valid and POWERED[machine.status] then return machine end
  end
  return nil
end

local function nearest_nest(surface, position)
  local nests = surface.find_entities_filtered{name = NEST, position = position, radius = RAID_RADIUS}
  local nearest, best = nil, math.huge
  for _, nest in pairs(nests) do
    local dx, dy = nest.position.x - position.x, nest.position.y - position.y
    if dx * dx + dy * dy < best then nearest, best = nest, dx * dx + dy * dy end
  end
  return nearest
end

-- ---------------------------------------------------------------- raids

local function raiders_alive()
  local root = state()
  local alive = {}
  for _, unit in pairs(root.raiders) do
    if unit.valid then table.insert(alive, unit) end
  end
  root.raiders = alive
  return #alive
end

--- Sends a raid from the nest nearest to `position`; returns the number of units sent.
local function raid(surface, position, size_boost)
  local nest = nearest_nest(surface, position)
  if not nest then return 0 end
  local level = threat(surface)
  local storm = math.max(0, math.min(1, (storm_level() - 1) / 0.5))
  local boost = (1 + 0.6 * storm) * (size_boost or 1)
  local crawlers = math.floor((3 + level * 12) * boost)
  local colossi = level > 0.45 and math.floor((level - 0.45) * 8 * boost) or 0
  local room = RAIDER_CAP - raiders_alive()
  local root = state()
  local sent = 0
  local cmd = {type = defines.command.attack_area, destination = {x = position.x, y = position.y}, radius = 14,
               distraction = defines.distraction.by_enemy}
  for i = 1, math.min(crawlers + colossi, 40) do
    if sent >= room then break end
    local name = i <= colossi and COLOSSUS or CRAWLER
    local spot = surface.find_non_colliding_position(name, nest.position, 12, 0.5)
    if spot then
      local unit = surface.create_entity{name = name, position = spot, force = "enemy"}
      if unit then
        command(unit, cmd)
        table.insert(root.raiders, unit)
        sent = sent + 1
      end
    end
  end
  return sent
end

local function schedule(surface)
  local root = state()
  local level = threat(surface)
  local interval = INTERVAL[1] + (INTERVAL[2] - INTERVAL[1]) * level
  -- the aurora stirs them: shorter waits at night and in storms
  interval = interval / (0.6 + 0.6 * storm_level())
  root.next_raid = game.tick + math.floor(interval * (0.75 + 0.5 * math.random()))
end

local function try_raid(surface, size_boost)
  local target = pick_target(surface)
  if not target then return 0 end
  local sent = raid(surface, target.position, size_boost)
  local root = state()
  if sent > 0 and not root.woke then
    root.woke = true
    print_magneta({"magneta-enemies.first-raid", gps(target.position)})
  end
  return sent
end

local function tick_raids()
  local surface = magneta()
  if not surface then return end
  local root = state()
  if not root.landed then
    for _, player in pairs(game.connected_players) do
      if player.surface == surface and player.character then
        root.landed = game.tick
        break
      end
    end
    if not root.landed then return end
  end
  if not enemies_allowed(surface) then return end
  local age = game.tick - root.landed
  if age < SAFE then
    if not root.warned and age >= SAFE - WARN then
      root.warned = true
      print_magneta({"magneta-enemies.warning"})
    end
    return
  end
  -- a great storm rising: the swarms rise with it
  local storming = storm_level() > 1.05
  if storming and not root.storm then
    root.storm = true
    if try_raid(surface, 1.5) > 0 then print_magneta({"magneta-enemies.storm-raid"}) end
    schedule(surface)
    return
  end
  if not storming then root.storm = false end
  if not root.next_raid then schedule(surface) return end
  if game.tick < root.next_raid then return end
  try_raid(surface)
  schedule(surface)
end

-- ---------------------------------------------------------------- only filings on Magneta

local function is_filing(name)
  return name == CRAWLER or name == COLOSSUS or name == NEST
end

local function keep_magneta_wild(entity)
  if not (entity and entity.valid) or entity.surface.name ~= SURFACE or entity.force.name ~= "enemy" then return end
  local surface, position = entity.surface, entity.position
  if entity.name == NEST then
    -- early on, no new nest near the landing site
    local root = state()
    local spawn = game.forces.player.get_spawn_position(surface)
    local dx, dy = position.x - spawn.x, position.y - spawn.y
    local early = not root.landed or game.tick - root.landed < SAFE + NEAR_GRACE
    if early and dx * dx + dy * dy < NEAR_START * NEAR_START then entity.destroy() end
    return
  end
  if is_filing(entity.name) then return end
  local kind = entity.type
  entity.destroy()
  if kind == "unit-spawner" then
    surface.create_entity{name = NEST, position = position, force = "enemy"}
  end
end

-- ---------------------------------------------------------------- loot

local LOOT = {
  [CRAWLER] = {{"magneta-ferrite-powder", 1, 2, 0.6}},
  [COLOSSUS] = {{"magneta-ferrite-powder", 8, 14, 1}, {"magneta-magnetite", 2, 5, 1}},
  [NEST] = {{"magneta-ferrite-powder", 15, 25, 1}, {"magneta-magnetite", 10, 20, 1}},
}

local function drop_loot(entity)
  local loot = LOOT[entity.name]
  if not loot or entity.surface.name ~= SURFACE then return end
  for _, drop in pairs(loot) do
    local name, low, high, chance = drop[1], drop[2], drop[3], drop[4]
    if prototypes.item[name] and math.random() < chance then
      entity.surface.spill_item_stack{position = entity.position, stack = {name = name, count = math.random(low, high)},
                                      enable_looted = true, allow_belts = false}
    end
  end
end

-- ---------------------------------------------------------------- module

M.on_init = function() state() end
M.on_configuration_changed = function() state() electric_names = nil end

M.events = {
  [defines.events.on_biter_base_built] = function(event) keep_magneta_wild(event.entity) end,
  [defines.events.on_chunk_generated] = function(event)
    if event.surface.name ~= SURFACE then return end
    for _, entity in pairs(event.surface.find_entities_filtered{area = event.area, force = "enemy",
                                                                type = {"unit-spawner", "turret", "unit"}}) do
      if not is_filing(entity.name) then keep_magneta_wild(entity) end
    end
  end,
  [defines.events.on_entity_died] = function(event)
    local entity = event.entity
    if entity and entity.valid and LOOT[entity.name] then drop_loot(entity) end
  end,
}

M.on_nth_tick = {[600] = tick_raids}

M.remote = {
  -- 0..1: how hard the filing swarms push on Magneta now
  magneta_enemy_threat = function()
    local surface = magneta()
    return surface and threat(surface) or 0
  end,
  -- tests: a raid now from the nest nearest to `position` (default: a powered
  -- machine); returns the number of units sent
  magneta_raid_now = function(position)
    local surface = magneta()
    if not surface then return 0 end
    if position then return raid(surface, position) end
    return try_raid(surface)
  end,
}

return M
