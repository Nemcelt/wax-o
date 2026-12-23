-- Wax-O: a candle-making starting planet (see the design document linked in README.md).
-- Core (milestones 1-2), then the self-contained modules (see tools/CONTRACT.md).
require("prototypes.groups")
require("prototypes.tiles")
require("prototypes.planet")
require("prototypes.resources")
require("prototypes.items")
require("prototypes.fields")
require("prototypes.machines")
require("prototypes.recipes")
require("prototypes.science")
require("prototypes.chain")

-- Modules: each one is prototypes/<module>.lua, loaded when present.
for _, module in pairs({"bees", "coast", "workshop", "logistics", "departure", "magneta", "magneta_enemies", "magneta_logistics", "magneta_grid", "lostwax", "magneta_field", "twin", "exchange", "shuttle"}) do
  local ok, err = pcall(require, "prototypes." .. module)
  if not ok and not string.find(tostring(err), "not found", 1, true) then error(err) end
end

-- Modules list prerequisites that may be defined later in the same batch, or
-- by a module that is missing: once every module is loaded, drop the missing
-- ones (planet discoveries come later, from prototypes/world.lua).
for _, tech in pairs(data.raw.technology) do
  if tech.prerequisites then
    local kept = {}
    for _, name in pairs(tech.prerequisites) do
      if data.raw.technology[name] or string.find(name, "^planet%-discovery%-") then table.insert(kept, name) end
    end
    tech.prerequisites = kept
  end
end

-- The first steps: trigger technologies over the starting recipes of the core and modules.
require("prototypes.progression")
-- What every research and line is for: retired lines, order of the path, parts
-- from the other planet.
require("prototypes.path")
require("prototypes.tips")
-- tips for the twin planets (Magneta, the Relay, solo mode), when present
do
  local ok, err = pcall(require, "prototypes.tips_twin")
  if not ok and not string.find(tostring(err), "not found", 1, true) then error(err) end
end

-- Modules swap ingredients when another module or Duo Stars is missing (glass
-- becomes iron...): merge the duplicates this can create.
for name, recipe in pairs(data.raw.recipe) do
  if string.find(name, "^wax%-o%-") and recipe.ingredients then
    local merged, index = {}, {}
    for _, ingredient in pairs(recipe.ingredients) do
      local key = (ingredient.type or "item") .. ":" .. ingredient.name
      if index[key] then
        index[key].amount = index[key].amount + ingredient.amount
      else
        local copy = table.deepcopy(ingredient)
        index[key] = copy
        table.insert(merged, copy)
      end
    end
    recipe.ingredients = merged
  end
end

-- Declaration to Duo Stars: gate, Logicire, belts forbidden on Wax-O.
require("prototypes.world")
