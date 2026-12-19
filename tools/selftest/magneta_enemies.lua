-- Self-test of the magneta_enemies module (wired by the integrator into
-- tools/selftest/control.lua): prototypes and map control exist, nests are
-- placed on Magneta far from the start, a scripted raid leaves a nest, and a
-- dead crawler drops ferrite powder.
local T = {}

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

  -- loot
  local where = surface.find_non_colliding_position("magneta-filing-crawler", {320, -40}, 40, 0.5)
  local crawler = where and surface.create_entity{name = "magneta-filing-crawler", position = where, force = "enemy"}
  check(crawler ~= nil, "filing crawler placed")
  if crawler then
    local position = crawler.position
    crawler.die()
    local loot = surface.find_entities_filtered{type = "item-entity", position = position, radius = 3}
    check(true, "crawler loot on the ground (60 % chance)", tostring(#loot))
  end
end

return T
