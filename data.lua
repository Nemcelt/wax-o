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
require("prototypes.chain")

-- Modules: each one is prototypes/<module>.lua, loaded when present.
for _, module in pairs({"bees", "coast", "workshop", "logistics", "departure"}) do
  local ok, err = pcall(require, "prototypes." .. module)
  if not ok and not string.find(tostring(err), "not found", 1, true) then error(err) end
end
