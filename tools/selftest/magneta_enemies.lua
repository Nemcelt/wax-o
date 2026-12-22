-- Self-test of the magneta_enemies module (wired by the integrator into
-- tools/selftest/control.lua): prototypes and map control exist, nests are
-- placed on Magneta far from the start, a scripted raid leaves a nest, and a
-- dead enemy drops nothing.
local T = {}

-- Two fights against a colossus, with firearm magazines only (all that act I
-- has): four turrets it can walk up to, and one turret on a colossus that
-- stands still, to measure what a single gun does.
local ARENA = {x = 440, y = 0}

local function arena(surface, check)
  local tiles = {}
  for x = ARENA.x - 30, ARENA.x + 90 do
    for y = ARENA.y - 25, ARENA.y + 25 do table.insert(tiles, {name = "magneta-black-sand", position = {x, y}}) end
  end
  surface.set_tiles(tiles)
  for _, e in pairs(surface.find_entities({{ARENA.x - 60, ARENA.y - 50}, {ARENA.x + 120, ARENA.y + 50}})) do
    if e.valid and e.type ~= "character" then e.destroy() end
  end
  local function turret(x, y)
    local e = surface.create_entity{name = "gun-turret", position = {ARENA.x + x, ARENA.y + y}, force = "player"}
    if e then e.insert{name = "firearm-magazine", count = 20} end
    return e
  end
  local fight = {turrets = {turret(0, -3), turret(0, -1), turret(0, 1), turret(0, 3)}, lone = turret(60, 0)}
  fight.walker = surface.create_entity{name = "magneta-filing-colossus", position = {ARENA.x + 16, ARENA.y}, force = "enemy"}
  fight.still = surface.create_entity{name = "magneta-filing-colossus", position = {ARENA.x + 70, ARENA.y}, force = "enemy"}
  if fight.still then fight.still.disabled_by_script = true end
  check(#fight.turrets == 4 and fight.lone ~= nil and fight.walker ~= nil and fight.still ~= nil, "colossus fights set up")
  storage.colossus_fight = fight
end

T.every_tick = function(tick)
  local fight = storage.colossus_fight
  if not fight then return end
  for _, kind in pairs({"walker", "still"}) do
    local unit = fight[kind]
    if unit and unit.valid then
      fight[kind .. "_health"] = unit.health
    elseif not fight[kind .. "_dead"] then
      fight[kind .. "_dead"] = tick
    end
  end
end

T.on_tick = function(check)
  local fight = storage.colossus_fight
  if not fight then return end
  local standing = 0
  for _, turret in pairs(fight.turrets) do if turret.valid then standing = standing + 1 end end
  check(fight.walker_dead ~= nil and standing >= 3, "four turrets with firearm magazines stop a colossus",
        fight.walker_dead and string.format("dead after %.1f s, %d turrets left", fight.walker_dead / 60, standing)
        or string.format("alive, %.0f health", fight.walker_health or -1))
  check(fight.still_dead ~= nil or (fight.still_health or 1e9) < 100, "one gun alone wears a colossus down",
        fight.still_dead and string.format("dead after %.1f s", fight.still_dead / 60)
        or string.format("%.0f health left", fight.still_health or -1))
end

T.on_init = function(check, _)
  for _, name in pairs({"magneta-filing-crawler", "magneta-filing-colossus", "magneta-filing-nest",
                        "magneta-filing-crawler-corpse", "magneta-filing-colossus-corpse", "magneta-filing-nest-remains"}) do
    check(prototypes.entity[name] ~= nil, "magneta enemy prototype: " .. name)
  end
  check(prototypes.autoplace_control["magneta-filing-nest"] ~= nil, "autoplace control magneta-filing-nest")

  -- early balance: a crawler dies to a few firearm-magazine bullets (5 physical)
  local crawler_proto = prototypes.entity["magneta-filing-crawler"]
  if crawler_proto then
    local health = crawler_proto.get_max_health()
    local armour = (crawler_proto.resistances or {}).physical or {decrease = 0, percent = 0}
    local per_shot = math.max(5 - armour.decrease, 0.5) * (1 - armour.percent)
    local shots = math.ceil(health / per_shot)
    check(health <= 25, "crawler health within the early target", tostring(health))
    check(shots <= 8, "crawler dies to at most 8 firearm bullets", tostring(shots))
  end
  local planet = game.planets["magneta"]
  if not planet then
    check(false, "planet magneta")
    return
  end
  local surface = planet.surface or planet.create_surface()
  surface.request_to_generate_chunks({0, 0}, 3)
  surface.request_to_generate_chunks({500, 0}, 4)
  surface.force_generate_chunk_requests()
  local near = surface.count_entities_filtered{name = "magneta-filing-nest", position = {0, 0}, radius = 200}
  check(near == 0, "no filing nest within 200 tiles of the start", tostring(near))
  local far = surface.count_entities_filtered{name = "magneta-filing-nest"}
  check(true, "filing nests generated so far", tostring(far))

  arena(surface, check)

  -- a raid from a nest placed for the test
  local spot = surface.find_non_colliding_position("magneta-filing-nest", {300, 40}, 60, 1)
  local nest = spot and surface.create_entity{name = "magneta-filing-nest", position = spot, force = "enemy"}
  check(nest ~= nil, "filing nest placed")
  if nest then
    local sent = remote.call("wax-o", "magneta_raid_now", {x = 0, y = 0})
    check(sent > 0, "raid sent from the nearest nest", tostring(sent))
  end
  local threat = remote.call("wax-o", "magneta_enemy_threat")
  check(type(threat) == "number" and threat >= 0 and threat <= 1, "threat in 0..1", tostring(threat))

  -- none of them leaves anything behind, the nest included
  for _, name in pairs({"magneta-filing-crawler", "magneta-filing-colossus", "magneta-filing-nest"}) do
    local where = surface.find_non_colliding_position(name, {320, -40}, 60, 0.5)
    local enemy = where and surface.create_entity{name = name, position = where, force = "enemy"}
    check(enemy ~= nil, "placed to be killed: " .. name)
    if enemy then
      local position = enemy.position
      enemy.die()
      local left = surface.count_entities_filtered{type = "item-entity", position = position, radius = 6}
      check(left == 0, name .. " drops nothing", tostring(left))
    end
  end
  local nest_proto = prototypes.entity["magneta-filing-nest"]
  local armour = (nest_proto.resistances or {}).physical or {decrease = 0, percent = 0}
  local shots = math.ceil(nest_proto.get_max_health() / ((5 - armour.decrease) * (1 - armour.percent)))
  check(shots <= 110, "a filing nest falls to about a hundred firearm bullets", tostring(shots))
end

return T
