-- Magneta module checks (wired into tools/selftest/control.lua by the integrator).
-- on_init(check, surface): prototypes, labs, technologies; places one field coil on
-- Magneta and one on the given (Wax-O) surface.
-- on_tick(check, tick): after the first storm updates, the coil on Magneta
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
  end
  local position = surface.find_non_colliding_position("magneta-field-coil", {20, 20}, 64, 1)
  if position then
    coils.elsewhere = surface.create_entity{name = "magneta-field-coil", position = position, force = "player", raise_built = true}
  end
end

function M.on_tick(check, tick)
  if tick ~= 150 then return end
  local level = remote.call("wax-o", "magneta_storm_level")
  check(type(level) == "number" and level > 0 and level <= 1.5, "storm level in range", tostring(level))
  if coils.magneta and coils.magneta.valid then
    check(coils.magneta.power_production > 0, "field coil produces on Magneta", tostring(coils.magneta.power_production * 60) .. " W")
  end
  if coils.elsewhere and coils.elsewhere.valid then
    check(coils.elsewhere.power_production == 0, "field coil produces nothing off Magneta",
          tostring(coils.elsewhere.power_production * 60) .. " W")
  end
end

return M
