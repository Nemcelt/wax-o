-- Magneta, act III (data-updates stage): after every mod's data.lua.
--   * planet-discovery-magneta (made by prototypes/world.lua, after the modules)
--     opens the first act III step.
--   * The gate magneta-field-mastery is researched with the Levitation pack and
--     needs the precision inductors.
--   * Labs added by other mods that take red take the Levitation pack too.
local LEVITATION = "magneta-levitation-pack"
local technologies = data.raw.technology

local function add_prerequisite(tech, name)
  if not (tech and technologies[name]) then return end
  tech.prerequisites = tech.prerequisites or {}
  for _, prerequisite in pairs(tech.prerequisites) do
    if prerequisite == name then return end
  end
  table.insert(tech.prerequisites, name)
end

local function add_pack(tech, name)
  if not (tech and tech.unit and ((data.raw.tool and data.raw.tool[name]) or data.raw.item[name])) then return end
  for _, ingredient in pairs(tech.unit.ingredients) do
    if (ingredient.name or ingredient[1]) == name then return end
  end
  table.insert(tech.unit.ingredients, {name, 1})
end

add_prerequisite(technologies["magneta-sintering"], "planet-discovery-magneta")

local gate = technologies["magneta-field-mastery"]
if gate and technologies["magneta-precision-inductors"] then
  add_prerequisite(gate, "magneta-precision-inductors")
  add_pack(gate, "magneta-compass-pack")
  add_pack(gate, LEVITATION)
end

for _, lab in pairs(data.raw.lab) do
  local accepts, has = false, false
  for _, input in pairs(lab.inputs or {}) do
    if input == "automation-science-pack" then accepts = true end
    if input == LEVITATION then has = true end
  end
  if accepts and not has and ((data.raw.tool and data.raw.tool[LEVITATION]) or data.raw.item[LEVITATION]) then
    table.insert(lab.inputs, LEVITATION)
  end
end
