-- Module "exchange", data-updates stage: once every mod has made its own
-- prototypes, nothing that makes electricity can be placed on Wax-O. Wax-O's
-- power comes from Magneta, through the Relay.
-- The condition uses Duo Stars' world property (duo-stars-world-wax-o, created
-- by Duo Stars from Wax-O's declaration, 1 on Wax-O and 0 elsewhere).

local property = "duo-stars-world-wax-o"
local power_types = {"generator", "burner-generator", "solar-panel", "fusion-generator"}

if DuoStars then
  for _, kind in pairs(power_types) do
    for name, entity in pairs(data.raw[kind] or {}) do
      -- the Relay (twin module) gives Magneta's power back on Wax-O
      if not string.find(name, "^wax%-o%-twin%-") then
        entity.surface_conditions = entity.surface_conditions or {}
        table.insert(entity.surface_conditions, {property = property, max = 0})
      end
    end
  end
end

-- The power tip: no steam engine on Wax-O any more.
local tip = data.raw["tips-and-tricks-item"] and data.raw["tips-and-tricks-item"]["wax-o-power-tip"]
if tip then
  tip.localised_name = {"wax-o-exchange.power-tip-name"}
  tip.localised_description = {"wax-o-exchange.power-tip-description"}
  tip.tag = "[item=small-electric-pole]"
  if data.raw.technology["wax-o-twin-first-contact"] then
    tip.trigger = {type = "research", technology = "wax-o-twin-first-contact"}
  end
end
