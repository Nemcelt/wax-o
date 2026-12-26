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

  -- harvests are listed in conditions and filters, whatever is researched
  local shown, missing = 0, {}
  for _, entity in pairs(prototypes.entity) do
    if entity.type == "plant" or entity.type == "simple-entity" then
      for _, product in pairs(not entity.hidden and entity.mineable_properties.products or {}) do
        local item = product.type == "item" and prototypes.item[product.name]
        if item and not item.hidden and (string.find(item.name, "^wax%-o%-") or string.find(item.name, "^magneta%-")) then
          if item.has_flag("always-show") then shown = shown + 1 else table.insert(missing, item.name) end
        end
      end
    end
  end
  check(shown > 10 and #missing == 0, "exchange: harvests always show in selection lists", shown .. " shown, missing: " .. table.concat(missing, ", "))
  check(prototypes.item["wax-o-rapeseed"].has_flag("always-show"), "exchange: rapeseed can be picked in a condition")

  -- the first repair turret (Quality of Life mod), on the two planets, with nothing from Nauvis
  if prototypes.entity["duo-stars-repair-turret-1"] then
    local field = prototypes.recipe["wax-o-twin-repair-turret"]
    check(field ~= nil and not needs("wax-o-twin-repair-turret", "advanced-circuit"), "exchange: field repair turret recipe")
    local repair = prototypes.technology["wax-o-twin-field-repair"]
    local imported, open, seen = {}, {repair}, {}
    while #open > 0 do
      local tech = table.remove(open)
      if not seen[tech.name] then
        seen[tech.name] = true
        for _, pack in pairs(tech.research_unit_ingredients) do
          if pack.name == "logistic-science-pack" or pack.name == "chemical-science-pack" then table.insert(imported, tech.name) end
        end
        for _, before in pairs(tech.prerequisites) do table.insert(open, before) end
      end
    end
    check(repair ~= nil and #imported == 0, "exchange: field repair needs no green or blue science", table.concat(imported, ", "))
    for _, name in pairs({"wax-o", "magneta"}) do
      local place, fits = prototypes.space_location[name], field ~= nil
      for _, condition in pairs(field and field.surface_conditions or {}) do
        local value = (place.surface_properties or {})[condition.property] or 0
        if value < condition.min or value > condition.max then fits = false end
      end
      check(fits, "exchange: the repair turret can be made on " .. name)
    end
  else
    check(prototypes.technology["wax-o-twin-field-repair"] == nil, "exchange: no field repair without the repair turret")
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
