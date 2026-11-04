-- Playtest module, runtime: admin-only cheat commands to try the content
-- quickly in a real game. Every use is announced to everyone.
--   /twin-act 1|2|3   research everything up to the end of act I, the end of
--                     act II, or the start of act III, and give a few items
--   /twin-power <MW>  set the power the Relay carries (or "off")
--   /twin-raid        send a filing raid on Magneta now
-- No /twin-storm: Magneta's great storms follow the tick (scripts/magneta.lua)
-- and cannot be triggered.
-- State: storage.playtest (the acts already given, to log them).

local M = {}

local RETURNS = {"planet-discovery-wax-o", "planet-discovery-magneta"}
local DEPARTURE = "wax-o-twin-departure"
local FIRST_CONTACT = "wax-o-twin-first-contact"
local LINKS = {"wax-o-twin-relay-link-1", "wax-o-twin-relay-link-2", "wax-o-twin-relay-link-3"}
local LINK_CAPS = {1e6, 3e6, 8e6, 20e6}   -- same as scripts/twin.lua

-- A few useful items per act and home planet (only those that exist).
local GIFTS = {
  [1] = {
    ["wax-o"] = {["wax-o-ozokerite"] = 200, ["wax-o-ceresin-belt"] = 100, ["iron-plate"] = 200, ["copper-plate"] = 200},
    magneta = {["magneta-field-coil"] = 10, ["small-electric-pole"] = 50, ["iron-plate"] = 200, ["copper-plate"] = 200},
  },
  [2] = {
    any = {["steel-plate"] = 200, ["electronic-circuit"] = 200, ["advanced-circuit"] = 100,
           ["medium-electric-pole"] = 50, ["solar-panel"] = 20, ["accumulator"] = 20},
  },
  [3] = {
    any = {["space-platform-starter-pack"] = 1, ["space-platform-foundation"] = 200, ["asteroid-collector"] = 2,
           ["thruster"] = 2, ["cargo-bay"] = 2, ["low-density-structure"] = 100, ["processing-unit"] = 100,
           ["rocket-fuel"] = 50},
  },
}

local function state()
  storage.playtest = storage.playtest or {log = {}}
  return storage.playtest
end

-- ---------------------------------------------------------------- helpers

--- The player who typed the command, or nil for the server console; false
--- (and a message) when that player is not an admin.
local function caller(command)
  if not command.player_index then return nil end
  local player = game.get_player(command.player_index)
  if not (player and player.admin) then
    if player then player.print({"wax-o-playtest.admin-only"}) end
    return false
  end
  return player
end

local function reply(player, message)
  if player then player.print(message) else localised_print(message) end
end

local function announce(player, line)
  local name = player and player.name or "server"
  game.print({"wax-o-playtest.cheat-used", name, line}, {color = {1, 0.55, 0.2}})
  table.insert(state().log, {tick = game.tick, by = name, line = line})
end

local function home(player)
  local interface = remote.interfaces["wax-o"]
  if player and interface and interface.twin_home then
    local ok, planet = pcall(remote.call, "wax-o", "twin_home", player.index)
    if ok and planet then return planet end
  end
  return player and player.physical_surface.name or "wax-o"
end

local function give(player, list)
  if not (player and player.character and list) then return end
  for name, count in pairs(list) do
    local item = prototypes.item[name]
    if item and not item.hidden then
      local inserted = player.insert{name = name, count = count}
      if inserted < count then
        player.physical_surface.spill_item_stack{position = player.physical_position,
                                                 stack = {name = name, count = count - inserted},
                                                 enable_looted = true, allow_belts = false}
      end
    end
  end
end

-- ---------------------------------------------------------------- acts

local function usable(tech)
  return tech and tech.valid and tech.enabled and tech.research_unit_count_formula == nil
end

--- Every technology that leads to the targets, the targets included.
local function closure(force, targets)
  local set, stack = {}, {}
  for _, name in pairs(targets) do
    if force.technologies[name] then table.insert(stack, force.technologies[name]) end
  end
  while #stack > 0 do
    local tech = table.remove(stack)
    if not set[tech.name] then
      set[tech.name] = tech
      for _, prerequisite in pairs(tech.prerequisites) do table.insert(stack, prerequisite) end
    end
  end
  return set
end

--- The technologies of an act: what leads to its targets, plus every other
--- technology researched with the same packs whose prerequisites are in the
--- act too. `blocked` technologies (and what needs them) are left out.
local function act_technologies(force, targets, extra_packs, blocked)
  local set = closure(force, targets)
  local packs = {}
  for _, tech in pairs(set) do
    for _, ingredient in pairs(tech.research_unit_ingredients) do packs[ingredient.name] = true end
  end
  for _, pack in pairs(extra_packs) do packs[pack] = true end
  for name in pairs(blocked) do set[name] = nil end

  local function fits(tech)
    if blocked[tech.name] or not usable(tech) then return false end
    for _, ingredient in pairs(tech.research_unit_ingredients) do
      if not packs[ingredient.name] then return false end
    end
    for name in pairs(tech.prerequisites) do
      if not set[name] then return false end
    end
    return true
  end

  local grown = true
  while grown do
    grown = false
    for name, tech in pairs(force.technologies) do
      if not set[name] and fits(tech) then
        set[name] = tech
        grown = true
      end
    end
  end
  return set
end

--- Act 1: up to the great departure; act 2: up to the Lumen survey, before
--- the way back; act 3: the way back to Waxo and Magneta is open.
local function act_set(force, act)
  local blocked = {}
  local targets = {DEPARTURE}
  local extra = {}
  if act >= 2 then
    for _, name in pairs(RETURNS) do
      local tech = force.technologies[name]
      if tech then
        for prerequisite in pairs(tech.prerequisites) do table.insert(targets, prerequisite) end
      end
    end
    extra = {"military-science-pack"}
  end
  if act >= 3 then
    for _, name in pairs(RETURNS) do table.insert(targets, name) end
    -- what comes after the way back is act III itself: left to play
    for name, tech in pairs(force.technologies) do
      for _, ret in pairs(RETURNS) do
        if tech.prerequisites[ret] then blocked[name] = true end
      end
    end
  else
    for _, name in pairs(RETURNS) do blocked[name] = true end
  end
  return act_technologies(force, targets, extra, blocked)
end

local function research_act(force, act)
  local count = 0
  for _, tech in pairs(act_set(force, act)) do
    if usable(tech) and not tech.researched then
      tech.researched = true
      count = count + 1
    end
  end
  return count
end

-- ---------------------------------------------------------------- Relay power

--- Sets the Relay's cap (W, nil to go back to research). Uses the twin
--- module's override when it has one; otherwise researches the Relay links
--- up to the first level that carries at least `watts`.
local function set_power(force, watts)
  local interface = remote.interfaces["wax-o"]
  if interface and interface.twin_set_power_cap then
    remote.call("wax-o", "twin_set_power_cap", watts)
    return watts, true
  end
  if not watts then return nil, false end
  local first = force.technologies[FIRST_CONTACT]
  if first then first.researched = true end
  local level = 0
  while level < #LINKS and LINK_CAPS[level + 1] < watts do
    level = level + 1
    local tech = force.technologies[LINKS[level]]
    if tech then tech.researched = true end
  end
  return LINK_CAPS[level + 1], false
end

local function megawatts(w) return string.format("%.1f MW", w / 1e6) end

-- ---------------------------------------------------------------- commands

local function command_act(command)
  local player = caller(command)
  if player == false then return end
  local act = tonumber(command.parameter)
  if not (act == 1 or act == 2 or act == 3) then reply(player, {"wax-o-playtest.act-usage"}) return end
  local force = player and player.force or game.forces.player
  announce(player, "/twin-act " .. act)
  local count = research_act(force, act)
  for _, other in pairs(force.players) do
    if other.connected then
      give(other, GIFTS[act][home(other)])
      give(other, GIFTS[act].any)
    end
  end
  force.print({"wax-o-playtest.act-done", act, count})
end

local function command_power(command)
  local player = caller(command)
  if player == false then return end
  local force = player and player.force or game.forces.player
  local parameter = command.parameter and string.lower(command.parameter) or ""
  if parameter == "off" then
    announce(player, "/twin-power off")
    local _, exact = set_power(force, nil)
    reply(player, {exact and "wax-o-playtest.power-reset" or "wax-o-playtest.power-reset-unavailable"})
    return
  end
  local mw = tonumber(parameter)
  if not (mw and mw >= 0) then reply(player, {"wax-o-playtest.power-usage"}) return end
  announce(player, "/twin-power " .. parameter)
  local cap, exact = set_power(force, mw * 1e6)
  if exact then
    force.print({"wax-o-playtest.power-set", megawatts(cap)})
  else
    force.print({"wax-o-playtest.power-set-links", megawatts(cap)})
  end
end

local function command_raid(command)
  local player = caller(command)
  if player == false then return end
  local interface = remote.interfaces["wax-o"]
  if not (interface and interface.magneta_raid_now) then reply(player, {"wax-o-playtest.raid-unavailable"}) return end
  announce(player, "/twin-raid")
  local sent = remote.call("wax-o", "magneta_raid_now")
  if sent and sent > 0 then
    game.print({"wax-o-playtest.raid-sent", sent})
  else
    reply(player, {"wax-o-playtest.raid-none"})
  end
end

commands.add_command("twin-act", {"wax-o-playtest.help-act"}, command_act)
commands.add_command("twin-power", {"wax-o-playtest.help-power"}, command_power)
commands.add_command("twin-raid", {"wax-o-playtest.help-raid"}, command_raid)

M.on_init = function() state() end
M.on_configuration_changed = function() state() end

M.remote = {
  -- tests: research an act for a force (default "player"); returns the count
  playtest_act = function(act, force_name)
    return research_act(game.forces[force_name or "player"], act)
  end,
  -- tests: the names an act would research, sorted
  playtest_act_names = function(act, force_name)
    local names = {}
    for name in pairs(act_set(game.forces[force_name or "player"], act)) do table.insert(names, name) end
    table.sort(names)
    return names
  end,
}

return M
