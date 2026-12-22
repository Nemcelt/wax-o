-- Waxo & Magneta, data-final-fixes: every technology of a planet carries that
-- planet's badge in a corner of its icon, so a "research completed" popup or
-- the tech tree says at once whose research it is. Duo milestones (wax-o-twin-*)
-- carry both badges. The tier technologies that Duo Stars makes for this mod's
-- buildings (duo-stars-tier-<N>-<group>) carry their planet's badge too.
local G = "__wax-o__/graphics/planets/"
local BADGE = {["wax-o"] = G .. "wax-o.png", magneta = G .. "magneta.png"}

local function planets_of(name)
  -- building tiers that Duo Stars makes from this mod's declaration
  name = string.gsub(name, "^duo%-stars%-tier%-%d+%-", "")
  if string.find(name, "^wax%-o%-twin%-") then return {"wax-o", "magneta"} end
  if string.find(name, "^magneta%-") or name == "planet-discovery-magneta" then return {"magneta"} end
  if string.find(name, "^wax%-o%-") or name == "planet-discovery-wax-o" then return {"wax-o"} end
  return nil
end

-- Technology icons are drawn on a 256 px base: a 256 px layer at its default
-- scale covers +-64 units. A 64 px badge at scale 0.75 is 48 units wide.
local BADGE_SCALE, CORNER = 0.75, 38

for name, tech in pairs(data.raw.technology) do
  local planets = planets_of(name)
  if planets and data.raw.planet[planets[#planets]] then
    local icons = tech.icons and table.deepcopy(tech.icons)
                  or {{icon = tech.icon, icon_size = tech.icon_size or 64}}
    for i, planet in pairs(planets) do
      -- one badge: bottom right; two badges: bottom left (Waxo) and bottom right (Magneta);
      -- Duo's building tiers have their tier number bottom right: the badge goes left
      local x = (#planets == 2 and i == 1) and -CORNER or CORNER
      if string.find(name, "^duo%-stars%-tier%-") then x = -CORNER end
      table.insert(icons, {icon = BADGE[planet], icon_size = 64, scale = BADGE_SCALE, shift = {x, CORNER},
                           floating = true})
    end
    tech.icons = icons
    tech.icon = nil
    tech.icon_size = nil
  end
end

-- Selection lists (inserter conditions, filters, requests) hide an item until a
-- recipe that makes it is unlocked; only the results of ore patches are always
-- listed. What is picked from a plant or a rock (seeds, flowers, rushes, mica...)
-- stayed out of the lists, so it is always shown.
local function is_ours(name)
  return string.find(name, "^wax%-o%-") ~= nil or string.find(name, "^magneta%-") ~= nil
end

local gathered = {}
for _, kind in pairs({"plant", "tree", "simple-entity", "resource"}) do
  for _, source in pairs(data.raw[kind] or {}) do
    local minable = source.minable
    if minable and not source.hidden then
      if minable.result then gathered[minable.result] = true end
      for _, result in pairs(minable.results or {}) do gathered[result.name] = true end
    end
  end
end
for kind in pairs(defines.prototypes.item) do
  for name, item in pairs(data.raw[kind] or {}) do
    if gathered[name] and is_ours(name) and not item.hidden then
      item.flags = item.flags or {}
      table.insert(item.flags, "always-show")
    end
  end
end
