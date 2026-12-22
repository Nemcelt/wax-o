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

-- Flywheels go on Magneta and Nauvis only (a hidden surface property): loaded
-- in the shuttle, they carry the first solar panels of Nauvis through the
-- night. Every other planet uses accumulators.
local flywheel = data.raw.accumulator["magneta-flywheel"]
if flywheel then
  data:extend({{type = "surface-property", name = "wax-o-flywheel-site", default_value = 0, hidden = true}})
  for _, name in pairs({"magneta", "nauvis"}) do
    local planet = data.raw.planet[name]
    if planet then
      planet.surface_properties = planet.surface_properties or {}
      planet.surface_properties["wax-o-flywheel-site"] = 1
    end
  end
  flywheel.surface_conditions = {{property = "wax-o-flywheel-site", min = 1}}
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
