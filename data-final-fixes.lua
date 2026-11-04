-- Waxo & Magneta, data-final-fixes: every technology of a planet carries that
-- planet's badge in a corner of its icon, so a "research completed" popup or
-- the tech tree says at once whose research it is. Duo milestones (wax-o-twin-*)
-- carry both badges.
local G = "__wax-o__/graphics/planets/"
local BADGE = {["wax-o"] = G .. "wax-o.png", magneta = G .. "magneta.png"}

local function planets_of(name)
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
      -- one badge: bottom right; two badges: bottom left (Waxo) and bottom right (Magneta)
      local x = (#planets == 2 and i == 1) and -CORNER or CORNER
      table.insert(icons, {icon = BADGE[planet], icon_size = 64, scale = BADGE_SCALE, shift = {x, CORNER},
                           floating = true})
    end
    tech.icons = icons
    tech.icon = nil
    tech.icon_size = nil
  end
end
