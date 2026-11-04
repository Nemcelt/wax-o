-- Self-test of the twin module (wired by the integrator into
-- tools/selftest/control.lua): both starting planets exist, a Relay stands
-- near each landing site, the two Relays share one inventory, cannot be
-- mined or destroyed, and carry power from Magneta to Wax-O.
-- The self-test researches every wax-o-* technology first, so the Relay is at
-- its last "Relay link" level here.
local T = {}

local function near(entity, surface)
  local spawn = game.forces.player.get_spawn_position(surface)
  local dx, dy = entity.position.x - spawn.x, entity.position.y - spawn.y
  return math.sqrt(dx * dx + dy * dy)
end

T.on_init = function(check)
  local solo = settings.global["wax-o-solo-mode"]
  check(solo ~= nil and solo.value == false, "solo mode is a map setting, off by default")
  for _, name in pairs({"wax-o-twin-relay", "wax-o-twin-relay-wax-o", "wax-o-twin-relay-magneta",
                        "wax-o-twin-relay-power-in", "wax-o-twin-relay-power-out"}) do
    check(prototypes.entity[name] ~= nil, "twin prototype: " .. name)
  end
  for i = 1, 3 do
    check(prototypes.technology["wax-o-twin-relay-link-" .. i] ~= nil, "technology wax-o-twin-relay-link-" .. i)
  end
  local relay = prototypes.entity["wax-o-twin-relay"]
  check(relay and not relay.mineable_properties.minable, "the Relay cannot be mined")
  check(relay and relay.get_inventory_size(defines.inventory.chest) == 100, "the Relay has 100 slots")

  check(game.planets["magneta"] ~= nil, "planet magneta exists")
  if not game.planets["magneta"] then return end
  for _, name in pairs({"planet-discovery-magneta", "magneta-field-mastery"}) do
    check(prototypes.technology[name] ~= nil, "technology " .. name)
  end
  local gate = prototypes.technology["planet-discovery-vulcanus"]
  check(gate and gate.prerequisites["magneta-field-mastery"] ~= nil, "Vulcanus needs Magneta's field mastery")
  local discovery = prototypes.technology["planet-discovery-magneta"]
  check(discovery and discovery.prerequisites["duo-stars-lumen-survey"] ~= nil, "back to Magneta after Lumen")

  local magneta = game.surfaces["magneta"]
  check(magneta ~= nil, "Magneta surface created at the start")
  if magneta then
    check(magneta.is_chunk_generated({0, 0}), "Magneta's landing site is generated (charting follows)")
    check(magneta.get_property("duo-stars-world-magneta") == 1, "Magneta has its world property")
  end

  local relays = remote.call("wax-o", "twin_relays")
  local a, b = relays["wax-o"], relays["magneta"]
  check(a and a.valid and a.surface.name == "wax-o", "Relay on Wax-O")
  check(b and b.valid and b.surface.name == "magneta", "Relay on Magneta")
  if not (a and a.valid and b and b.valid) then return end
  for _, entity in pairs({a, b}) do
    local distance = near(entity, entity.surface)
    check(distance >= 6 and distance <= 40, "Relay near the landing site on " .. entity.surface.name, string.format("%.1f", distance))
    check(not entity.destructible, "Relay indestructible on " .. entity.surface.name)
    local skin = "wax-o-twin-relay-" .. entity.surface.name
    check(entity.surface.count_entities_filtered{name = skin, position = entity.position, radius = 0.5} == 1,
          "Relay look on " .. entity.surface.name)
  end
  check(a.link_id == b.link_id, "both Relays share a link", a.link_id .. " / " .. b.link_id)

  -- one inventory for both
  local inserted = a.insert{name = "iron-plate", count = 37}
  check(inserted == 37 and b.get_item_count("iron-plate") == 37, "what goes into Wax-O's Relay comes out of Magneta's",
        tostring(b.get_item_count("iron-plate")))
  b.remove_item{name = "iron-plate", count = 37}
  check(a.get_item_count("iron-plate") == 0, "and what Magneta takes is gone from Wax-O")

  -- power: a source on Magneta, a sink on Wax-O, one pole next to each Relay
  storage.twin_test = {}
  for _, entity in pairs({b, a}) do
    local surface, p = entity.surface, entity.position
    surface.create_entity{name = "medium-electric-pole", position = {p.x + 3, p.y}, force = "player"}
    local interface = surface.create_entity{name = "electric-energy-interface", position = {p.x + 5.5, p.y + 0.5}, force = "player"}
    check(interface ~= nil, "test power interface next to the Relay on " .. surface.name)
    if interface then
      interface.electric_buffer_size = 1e9
      interface.power_usage = 0
      if surface.name == "magneta" then
        interface.power_production = 50e6 / 60
        interface.energy = 1e9
      else
        interface.power_production = 0
        interface.energy = 0
      end
      storage.twin_test[surface.name] = interface
    end
  end
end

T.on_tick = function(check)
  if not game.planets["magneta"] then return end
  local power = remote.call("wax-o", "twin_power")
  check(power.cap == 20e6, "Relay link 3: 20 MW", tostring(power.cap))
  check(power.drawn > 0, "the Relay draws power on Magneta", string.format("%.0f W", power.drawn))
  check(power.flow > 0 and power.flow <= power.drawn * 0.8 + 1, "Wax-O receives it, 20 % lost", string.format("%.0f W", power.flow))
  local sink = storage.twin_test and storage.twin_test["wax-o"]
  check(sink and sink.valid and sink.energy > 0, "Wax-O's grid got the energy", sink and sink.valid and string.format("%.0f J", sink.energy) or "-")
end

return T
