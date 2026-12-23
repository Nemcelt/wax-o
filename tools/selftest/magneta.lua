-- Magneta module checks (wired into tools/selftest/control.lua by the integrator).
-- on_init(check, surface): prototypes, labs, technologies; places one field coil on
-- Magneta and one on the given (Wax-O) surface.
-- on_tick(check, tick): at the end of the run, the coil on Magneta
-- produces and the one elsewhere does not.

local M = {}
local coils = {}

function M.on_init(check, surface)
  local items = prototypes.item
  for _, name in pairs({"magneta-ferrite-powder", "magneta-mica-tape", "magneta-insulated-wire", "magneta-coil",
                        "magneta-ferrite-magnet", "magneta-rare-earth-oxide", "magneta-neodymium-magnet",
                        "magneta-electromagnet", "magneta-electric-motor", "magneta-capacitor", "magneta-thermostat",
                        "magneta-compass", "magneta-compass-pack"}) do
    check(items[name] ~= nil, "magneta item " .. name)
  end
  for _, name in pairs({"magneta-field-coil", "magneta-induction-furnace", "magneta-magnetic-separator",
                        "magneta-coil-winder", "magneta-magnetizer", "magneta-ferrofluid-basin"}) do
    check(prototypes.entity[name] ~= nil, "magneta building " .. name)
  end
  for _, name in pairs({"magneta-induction-smelting", "magneta-separating", "magneta-winding",
                        "magneta-magnetizing", "magneta-ferrofluid-processing"}) do
    check(prototypes.recipe_category[name] ~= nil, "recipe category " .. name)
  end
  local lab = prototypes.entity["lab"]
  local accepts = false
  for _, input in pairs(lab and lab.lab_inputs or {}) do if input == "magneta-compass-pack" then accepts = true end end
  check(accepts, "labs accept the compass pack")
  local techs = game.forces.player.technologies
  for _, tech in pairs({"magneta-first-spark", "magneta-induction", "magneta-winding", "magneta-magnetism",
                        "magneta-compass-science", "magneta-motors", "magneta-separation", "magneta-ferrofluid",
                        "magneta-rare-earths"}) do
    check(techs[tech] ~= nil, "technology " .. tech)
  end

  local basin = prototypes.entity["duo-stars-magneta-ferrofluid-basin-2"]
  check(basin ~= nil and math.abs(basin.get_crafting_speed() - 2) < 0.001, "the tier 2 ferrofluid basin runs at speed 2")

  local big = techs["magneta-big-field-coil"]
  check(big ~= nil and big.prerequisites["magneta-high-voltage"] ~= nil and prototypes.recipe["magneta-big-field-coil"] ~= nil,
        "the big field coil comes after High voltage")

  local planet = game.planets["magneta"]
  check(planet ~= nil, "planet magneta")
  if planet then
    local magneta = planet.surface or planet.create_surface()
    magneta.request_to_generate_chunks({0, 0}, 2)
    magneta.force_generate_chunk_requests()
    local position = magneta.find_non_colliding_position("magneta-field-coil", {0, 0}, 64, 1)
    if position then
      coils.magneta = magneta.create_entity{name = "magneta-field-coil", position = position, force = "player", raise_built = true}
    end
    check(coils.magneta ~= nil, "a field coil can be placed on Magneta")
    local spot = magneta.find_non_colliding_position("magneta-big-field-coil", {0, 0}, 64, 1)
    if spot then
      coils.big = magneta.create_entity{name = "magneta-big-field-coil", position = spot, force = "player", raise_built = true}
    end
    check(coils.big ~= nil, "a big field coil can be placed on Magneta")
  end
  local position = surface.find_non_colliding_position("magneta-field-coil", {20, 20}, 64, 1)
  if position then
    coils.elsewhere = surface.create_entity{name = "magneta-field-coil", position = position, force = "player", raise_built = true}
  end
end

function M.on_tick(check, tick)
  -- the map is saved after on_init and loaded again for the run: the module's
  -- locals are gone, so the coils are looked up again
  local magneta = game.surfaces["magneta"]
  coils.magneta = magneta and magneta.find_entities_filtered{name = "magneta-field-coil", limit = 1}[1]
  coils.big = magneta and magneta.find_entities_filtered{name = "magneta-big-field-coil", limit = 1}[1]
  for _, other in pairs(game.surfaces) do
    if other.name ~= "magneta" then
      coils.elsewhere = coils.elsewhere or other.find_entities_filtered{name = "magneta-field-coil", limit = 1}[1]
    end
  end
  check(coils.magneta ~= nil and coils.big ~= nil and coils.elsewhere ~= nil, "the three test coils are still there")
  local level = remote.call("wax-o", "magneta_storm_level")
  check(type(level) == "number" and level > 0 and level <= 1.5, "storm level in range", tostring(level))
  if coils.magneta and coils.magneta.valid then
    check(coils.magneta.power_production > 0, "field coil produces on Magneta", tostring(coils.magneta.power_production * 60) .. " W")
  end
  if coils.big and coils.big.valid and coils.magneta and coils.magneta.valid then
    -- four coils at midnight, six at noon
    local ratio = coils.big.power_production / coils.magneta.power_production
    check(ratio > 3.99 and ratio < 6.01, "a big field coil gives 4 to 6 times a field coil", string.format("%.2f", ratio))
  end
  if coils.elsewhere and coils.elsewhere.valid then
    check(coils.elsewhere.power_production == 0, "field coil produces nothing off Magneta",
          tostring(coils.elsewhere.power_production * 60) .. " W")
  end
end

return M
