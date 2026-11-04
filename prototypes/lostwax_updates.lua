-- Module "lostwax", data-updates stage: the gate of the inner planets,
-- "wax-o-lost-wax-casting" (created by prototypes/world.lua with a stand-in
-- cost), is now researched with the Chandler pack and needs investment
-- casting: the player must have cast titanium on Waxo before going on.
local gate = data.raw.technology["wax-o-lost-wax-casting"]
local casting = data.raw.technology["wax-o-investment-casting"]
local pack = (data.raw.tool and data.raw.tool["wax-o-chandler-pack"]) or data.raw.item["wax-o-chandler-pack"]
if not (gate and casting and pack) then return end

gate.icon = "__wax-o__/graphics/technology/wax-o-lost-wax-casting.png"
gate.icon_size = 256
gate.icons = nil

local prerequisites = {}
for _, name in pairs(gate.prerequisites or {}) do
  if name ~= "wax-o-workshop-science" and name ~= "wax-o-investment-casting" then table.insert(prerequisites, name) end
end
table.insert(prerequisites, "wax-o-investment-casting")
gate.prerequisites = prerequisites

local ingredients = {}
for _, stack in pairs(gate.unit.ingredients or {}) do
  local name = stack[1] or stack.name
  if name ~= "wax-o-workshop-pack" and name ~= "wax-o-chandler-pack" then table.insert(ingredients, stack) end
end
table.insert(ingredients, {"wax-o-chandler-pack", 1})
gate.unit.ingredients = ingredients
