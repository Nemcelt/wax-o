-- Self-test of the "exchange" module: Wax-O's exports and the duo milestones
-- exist, no generator can stand on Wax-O, the shuttle needs the other planet.
local M = {}

local function has_condition(proto, property)
  for _, c in pairs(proto.surface_conditions or {}) do
    if c.property == property then return true end
  end
  return false
end

local function needs(recipe_name, item_name)
  local recipe = prototypes.recipe[recipe_name]
  if not recipe then return false end
  for _, ingredient in pairs(recipe.ingredients) do
    if ingredient.name == item_name then return true end
  end
  return false
end

function M.on_init(check, surface)
  for _, name in pairs({"wax-o-paraffin-paper", "wax-o-wax-cartridge", "wax-o-wax-grease"}) do
    check(prototypes.item[name] ~= nil, "exchange: export " .. name)
  end
  for _, name in pairs({"wax-o-twin-first-contact", "wax-o-twin-exchange", "wax-o-twin-departure"}) do
    check(prototypes.technology[name] ~= nil, "exchange: milestone " .. name)
  end
  for _, name in pairs({"wax-o-biodiesel-generator", "wax-o-biomass-boiler"}) do
    local recipe = prototypes.recipe[name]
    check(recipe == nil or recipe.hidden, "exchange: " .. name .. " is gone")
  end

  for _, name in pairs({"steam-engine", "solar-panel"}) do
    local entity = prototypes.entity[name]
    if entity then
      check(has_condition(entity, "duo-stars-world-wax-o"), "exchange: " .. name .. " cannot be placed on Wax-O")
    end
  end
  if surface.name == "wax-o" and prototypes.entity["steam-engine"] then
    check(not surface.can_place_entity{name = "steam-engine", position = {40.5, 40.5}, force = "player"},
          "exchange: no steam engine on Wax-O")
  end

  check(has_condition(prototypes.entity["wax-o-shuttle-silo"], "duo-stars-world-wax-o"),
        "exchange: Waxo's shuttle silo stands on Waxo only")
  if prototypes.entity["magneta-shuttle-silo"] then
    check(has_condition(prototypes.entity["magneta-shuttle-silo"], "duo-stars-world-magneta"),
          "exchange: Magneta has its own shuttle silo")
  end
  if prototypes.item["magneta-compass"] then
    check(needs("wax-o-shuttle-guidance", "magneta-compass"), "exchange: Wax-O's guidance needs Magneta's compass")
  end
  if prototypes.recipe["wax-o-shuttle-silo-magneta"] then
    check(needs("wax-o-shuttle-silo-magneta", "wax-o-shuttle-fuel"), "exchange: Magneta's shuttle needs Wax-O's fuel")
  end
end

return M
