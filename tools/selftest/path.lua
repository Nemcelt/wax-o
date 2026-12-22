-- Self-test of prototypes/path.lua: the shuttle's researches unlock no retired
-- recipe, carnauba and dipping wait for the return after Lumen, and both
-- shuttles take the products of their planet's lines.
local M = {}

local function needs(recipe_name, item_name)
  local recipe = prototypes.recipe[recipe_name]
  for _, ingredient in pairs(recipe and recipe.ingredients or {}) do
    if ingredient.name == item_name then return true end
  end
  return false
end

function M.on_init(check, surface)
  -- every research on the way to the departure
  local path, open = {}, {"wax-o-twin-departure"}
  while #open > 0 do
    local tech = prototypes.technology[table.remove(open)]
    if tech and not path[tech.name] then
      path[tech.name] = tech
      for name in pairs(tech.prerequisites) do table.insert(open, name) end
    end
  end
  for name, tech in pairs(path) do
    if tech.hidden then check(false, "path: retired research on the way: " .. name) end
    for _, effect in pairs(tech.effects) do
      local recipe = effect.type == "unlock-recipe" and prototypes.recipe[effect.recipe]
      -- (retired recipes stay unlocked out of sight, for machines in saves)
      if recipe and recipe.hidden and not effect.hidden then
        check(false, "path: " .. name .. " unlocks the retired " .. recipe.name)
      end
    end
  end
  for _, name in pairs({"wax-o-workshop-science", "wax-o-honey-extraction", "wax-o-biofuels", "magneta-flywheels",
                        "magneta-magnetometry", "magneta-ferrofluid", "magneta-high-voltage"}) do
    check(path[name] ~= nil, "path: " .. name .. " leads to the departure")
  end
  for _, name in pairs({"wax-o-carnauba", "wax-o-dipping", "wax-o-coconut", "wax-o-rapeseed-wax"}) do
    check(path[name] == nil, "path: " .. name .. " is not needed to leave")
  end
  for _, name in pairs({"wax-o-carnauba", "wax-o-dipping"}) do
    check(prototypes.technology[name].prerequisites["planet-discovery-wax-o"] ~= nil, "path: " .. name .. " waits for the return")
  end
  for recipe, list in pairs({
    ["wax-o-shuttle-hull"] = {"wax-o-beeswax", "wax-o-coir-composite"},
    ["wax-o-coir-composite"] = {"wax-o-hulls", "wax-o-glycerine"},
    ["wax-o-fresh-candle-rose"] = {"wax-o-braided-wick", "wax-o-scented-soy-wax"},
    ["wax-o-hydrogenator"] = {"magneta-electric-motor", "magneta-thermostat"},
    ["wax-o-shuttle-guidance-magneta"] = {"magneta-magnetometer", "magneta-ferrofluid"},
    ["wax-o-shuttle-silo-magneta"] = {"magneta-flywheel", "magneta-transformer"},
  }) do
    for _, name in pairs(list) do check(needs(recipe, name), "path: " .. recipe .. " takes " .. name) end
  end
end

return M
