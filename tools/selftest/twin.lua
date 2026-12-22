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
  check(prototypes.technology["wax-o-twin-relay-link-1"] ~= nil, "technology wax-o-twin-relay-link-1")
  check(prototypes.technology["wax-o-twin-relay-link-2"] == nil, "a single Relay link research")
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
        -- a real producer, like the field coils (the vanilla interface is an
        -- accumulator, and the Relay only takes a producer's surplus)
        interface.electric_interface_mode = defines.electric_interface_mode.primary_output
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

-- Steady power: from tick 200 to 400 the Relay is held at 2 MW received and
-- Waxo asks for far more. Waxo must then get about 2 MW every tick, never
-- nothing (the blinking of 0.5.1: a burst every 10 ticks, then nothing).
local STEADY_FROM, STEADY_TO, STEADY_CAP = 200, 400, 2e6 / 0.8
T.every_tick = function(tick)
  local test = storage.twin_test
  local sink = test and test["wax-o"]
  if not (sink and sink.valid and remote.interfaces["wax-o"]) then return end
  if tick == STEADY_FROM then
    remote.call("wax-o", "twin_set_power_cap", STEADY_CAP)
    sink.electric_interface_mode = defines.electric_interface_mode.primary_input
    sink.energy = 0
    test.steady = {ticks = 0, empty = 0, total = 0, last = 0}
  elseif test.steady and tick > STEADY_FROM and tick <= STEADY_TO then
    local got = sink.energy - test.steady.last
    test.steady.last = sink.energy
    if tick > STEADY_FROM + 30 then  -- let the buffers settle
      test.steady.ticks = test.steady.ticks + 1
      test.steady.total = test.steady.total + got
      if got < STEADY_CAP * 0.8 / 60 * 0.5 then test.steady.empty = test.steady.empty + 1 end
    end
    if tick == STEADY_TO then
      remote.call("wax-o", "twin_set_power_cap", nil)
      sink.electric_interface_mode = defines.electric_interface_mode.tertiary_input_output
    end
  end
end

-- Stored power: from tick 410 to 540 Magneta makes nothing and has two full
-- flywheels (400 kW each) by its Relay. Waxo must get their 800 kW, less the loss.
-- They are built well before: the Relay looks for new ones every 300 ticks.
local BUILT, STORED_FROM, STORED_TO, FLYWHEELS_W = 100, 410, 540, 800e3
local steady_tick = T.every_tick
T.every_tick = function(tick)
  steady_tick(tick)
  local test = storage.twin_test
  local sink, source = test and test["wax-o"], test and test["magneta"]
  if not (sink and sink.valid and source and source.valid and remote.interfaces["wax-o"]) then return end
  if tick == BUILT then
    test.flywheels = {}
    local p = remote.call("wax-o", "twin_relays").magneta.position
    for _, dy in pairs({-2.5, 2.5}) do
      table.insert(test.flywheels, source.surface.create_entity{
        name = "magneta-flywheel", position = {p.x + 3.5, p.y + dy}, force = "player"})
    end
  elseif tick == STORED_FROM then
    remote.call("wax-o", "twin_set_power_cap", STEADY_CAP)
    test.production = source.power_production
    source.power_production, source.energy = 0, 0
    sink.electric_interface_mode = defines.electric_interface_mode.primary_input
    for _, flywheel in pairs(test.flywheels) do flywheel.energy = 8e6 end
  elseif test.flywheels and tick == STORED_FROM + 30 then  -- let the buffers settle
    test.stored = {ticks = 0, empty = 0, start = sink.energy, last = sink.energy, before = 0}
    for _, flywheel in pairs(test.flywheels) do test.stored.before = test.stored.before + flywheel.energy end
  elseif test.flywheels and test.stored and tick > STORED_FROM + 30 and tick <= STORED_TO then
    local stored = test.stored
    stored.ticks = stored.ticks + 1
    if sink.energy - stored.last < FLYWHEELS_W * 0.8 / 60 * 0.5 then stored.empty = stored.empty + 1 end
    stored.last = sink.energy
    if tick == STORED_TO then
      stored.received = (sink.energy - stored.start) / stored.ticks * 60
      stored.after = 0
      for _, flywheel in pairs(test.flywheels) do
        stored.after = stored.after + flywheel.energy
        flywheel.destroy()
      end
      test.flywheels = nil
      source.power_production = test.production
      remote.call("wax-o", "twin_set_power_cap", nil)
      sink.electric_interface_mode = defines.electric_interface_mode.tertiary_input_output
    end
  end
end

T.on_tick = function(check)
  if not game.planets["magneta"] then return end
  local stored = storage.twin_test and storage.twin_test.stored
  check(stored and stored.received and math.abs(stored.received - FLYWHEELS_W * 0.8) < 0.03e6 and stored.empty == 0,
        "Magneta's flywheels feed Waxo when there is no surplus",
        stored and stored.received and string.format("%.0f kW, %d empty ticks", stored.received / 1e3, stored.empty) or "-")
  local spent = stored and stored.after and (stored.before - stored.after) / stored.ticks * 60 or 0
  check(math.abs(spent - FLYWHEELS_W) < 0.03e6, "and give no more than their own limit", string.format("%.0f kW", spent / 1e3))
  local steady = storage.twin_test and storage.twin_test.steady
  check(steady and steady.ticks > 100 and steady.empty == 0, "Waxo's power is steady, never 0 between two ticks",
        steady and string.format("%d of %d ticks without power", steady.empty, steady.ticks) or "-")
  local average = steady and steady.ticks > 0 and steady.total / steady.ticks * 60 or 0
  check(math.abs(average - 2e6) < 0.1e6, "and Waxo gets the 2 MW it is promised", string.format("%.2f MW", average / 1e6))
  local power = remote.call("wax-o", "twin_power")
  check(power.cap * 0.8 >= 1e9, "Relay link: no limit", tostring(power.cap))
  check(power.drawn > 0, "the Relay draws power on Magneta", string.format("%.0f W", power.drawn))
  check(power.flow > 0 and power.flow <= power.drawn * 0.8 + 1, "Wax-O receives it, 20 % lost", string.format("%.0f W", power.flow))
  local sink = storage.twin_test and storage.twin_test["wax-o"]
  check(sink and sink.valid and sink.energy > 0, "Wax-O's grid got the energy", sink and sink.valid and string.format("%.0f J", sink.energy) or "-")
end

return T
