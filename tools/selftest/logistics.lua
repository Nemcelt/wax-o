-- Self-test checks for the logistics module (wired by the integrator into
-- tools/selftest/control.lua): the wax belts exist with their speeds, can be
-- built on Wax-O, and a ceresin belt carries an item forward.
local checks = {}

local SPEEDS = {ceresin = 0.03125, soy = 0.0625, beeswax = 0.09375, carnauba = 0.125, paraffin = 0.15625}

function checks.on_init(check, surface)
  local tiers = script.active_mods["duo-stars"] and {"ceresin", "soy", "beeswax"} or {"ceresin", "soy", "beeswax", "carnauba", "paraffin"}
  for _, tier in pairs(tiers) do
    local belt = prototypes.entity["wax-o-" .. tier .. "-belt"]
    check(belt ~= nil and math.abs(belt.belt_speed - SPEEDS[tier]) < 1e-6, "wax belt " .. tier,
          belt and tostring(belt.belt_speed * 480) .. " items/s")
    check(prototypes.entity["wax-o-" .. tier .. "-belt-underground"] ~= nil, "underground " .. tier)
    check(prototypes.entity["wax-o-" .. tier .. "-belt-splitter"] ~= nil, "splitter " .. tier)
  end
  for _, name in pairs({"wax-o-wax-pipe", "wax-o-wax-pipe-to-ground", "wax-o-wax-inserter", "wax-o-candelabra-pole",
                        "wax-o-great-candelabra", "wax-o-sealed-crate", "wax-o-candle-lantern", "wax-o-wax-brick-wall"}) do
    check(prototypes.entity[name] ~= nil, "logistics entity " .. name)
  end
  for _, recipe in pairs({"wax-o-ceresin-belt", "wax-o-wax-pipe", "wax-o-sealed-crate", "wax-o-candelabra-pole"}) do
    check(game.forces.player.recipes[recipe] and game.forces.player.recipes[recipe].enabled,
          "logistics recipe from the start: " .. recipe)
  end
  -- a short ceresin belt with an item at its start
  local origin = surface.find_non_colliding_position("wax-o-sealed-crate", {x = -40, y = -40}, 60, 1)
  if not origin then check(false, "room for a test belt") return end
  local belts = {}
  for i = 0, 5 do
    local belt = surface.create_entity{name = "wax-o-ceresin-belt", position = {origin.x + i, origin.y},
                                       direction = defines.direction.east, force = "player"}
    if belt then table.insert(belts, belt) end
  end
  check(#belts == 6, "ceresin belt built on Wax-O", tostring(#belts))
  if #belts == 6 then
    belts[1].get_transport_line(1).insert_at_back({name = "wax-o-ozokerite", count = 1})
    storage.logistics_test = {last = belts[6], start = game.tick}
  end
end

function checks.on_tick(check, tick)
  local test = storage.logistics_test
  if not test or test.done then return end
  if test.last.valid and test.last.get_transport_line(1).get_item_count() > 0 then
    test.done = true
    check(true, "an item travelled along the ceresin belt", "tick " .. tick)
  elseif tick > test.start + 500 then
    test.done = true
    check(false, "an item travelled along the ceresin belt", "not arrived after 500 ticks")
  end
end

return checks
