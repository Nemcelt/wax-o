-- Magneta's grid (module magneta_grid), data-updates stage: after every mod's
-- data.lua, so "magneta-shuttle" and Magneta's shuttle recipes
-- (prototypes/exchange.lua) exist.
--   * Flywheels, magnetometry and high voltage are prerequisites of
--     "magneta-shuttle": they lie on Magneta's way to the departure.
--   * Magneta's shuttle silo takes transformers: its launch coils are fed at
--     high voltage, stepped up from the grid.
-- Everything is checked: nothing changes when a name is missing.
local technologies = data.raw.technology

local function add_prerequisite(tech, name)
  if not (tech and technologies[name]) then return end
  tech.prerequisites = tech.prerequisites or {}
  for _, prerequisite in pairs(tech.prerequisites) do
    if prerequisite == name then return end
  end
  table.insert(tech.prerequisites, name)
end

local shuttle = technologies["magneta-shuttle"]
for _, name in pairs({"magneta-flywheels", "magneta-magnetometry", "magneta-high-voltage"}) do
  add_prerequisite(shuttle, name)
end

local silo = data.raw.recipe["wax-o-shuttle-silo-magneta"]
if silo and silo.ingredients and data.raw.item["magneta-transformer"] then
  local present = false
  for _, ingredient in pairs(silo.ingredients) do
    if ingredient.name == "magneta-transformer" then present = true end
  end
  if not present then
    table.insert(silo.ingredients, {type = "item", name = "magneta-transformer", amount = 4})
  end
end
