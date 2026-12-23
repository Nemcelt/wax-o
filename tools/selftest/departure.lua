-- Self-test of the departure module (wired by the integrator into
-- tools/selftest/control.lua): prototypes exist, a loaded shuttle silo
-- launches its cargo to Nauvis, and hornet nests are placed on Wax-O.
local T = {}

T.on_init = function(check, surface)
  for _, name in pairs({"wax-o-hornet", "wax-o-moth", "wax-o-hornet-nest", "wax-o-shuttle-silo", "wax-o-shuttle-capsule"}) do
    check(prototypes.entity[name] ~= nil, "departure prototype: " .. name)
  end
  check(prototypes.technology["wax-o-shuttle"] ~= nil, "technology wax-o-shuttle")
  local nests = surface.count_entities_filtered{name = "wax-o-hornet-nest"}
  check(true, "hornet nests generated so far", tostring(nests))
  -- hornets live on Wax-O only: a far corner of each planet
  local function far_nests(planet)
    planet.request_to_generate_chunks({900, 900}, 6)
    planet.force_generate_chunk_requests()
    return planet.count_entities_filtered{name = "wax-o-hornet-nest", area = {{700, 700}, {1100, 1100}}}
  end
  check(far_nests(surface) > 0, "hornet nests on Wax-O")
  if game.surfaces.nauvis then
    local strays = far_nests(game.surfaces.nauvis)
    check(strays == 0, "no hornet nest on Nauvis", tostring(strays))
  end

  -- nothing new settles on Nauvis before a shuttle has left
  local function settles()
    local nauvis = game.surfaces.nauvis
    local spot = nauvis.find_non_colliding_position("biter-spawner", {900, 900}, 100, 2)
    local nest = nauvis.create_entity{name = "biter-spawner", position = spot, force = "enemy"}
    script.raise_biter_base_built{entity = nest}
    return nest.valid
  end
  check(not settles(), "no expansion on Nauvis during act I")

  local position = surface.find_non_colliding_position("wax-o-shuttle-silo", {-30, -30}, 80, 1)
  local silo = position and surface.create_entity{name = "wax-o-shuttle-silo", position = position, force = "player"}
  check(silo ~= nil, "shuttle silo placed on Wax-O")
  if not silo then return end
  silo.insert{name = "iron-plate", count = 50}
  local ok = remote.call("wax-o", "launch_shuttle", silo.unit_number)
  check(ok, "shuttle launched")
  check(surface.count_entities_filtered{name = "wax-o-launch-pad"} == 1, "launch pad left behind")
  check(remote.call("wax-o", "finish_flights"), "shuttle landed")
  check(not silo.valid, "silo used up")
  local nauvis = game.surfaces.nauvis
  local capsules = nauvis and nauvis.find_entities_filtered{name = "wax-o-shuttle-capsule"} or {}
  check(#capsules == 1, "capsule landed on Nauvis", tostring(#capsules))
  if capsules[1] then
    check(capsules[1].get_item_count("iron-plate") == 50, "cargo in the capsule", tostring(capsules[1].get_item_count("iron-plate")))
  end
  check(remote.call("wax-o", "left_wax_o"), "players have left Wax-O")
  check(settles(), "expansion on Nauvis once players have left")
end

return T
