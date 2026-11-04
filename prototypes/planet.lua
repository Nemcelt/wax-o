-- Wax-O, the starting planet: warm, sunny, long days. No coal and no oil.
local G = "__wax-o__/graphics/"

local nauvis = data.raw.planet.nauvis

local planet = table.deepcopy(nauvis)
planet.name = "wax-o"
planet.icon = G .. "planets/wax-o.png"
planet.icon_size = 64
planet.icons = nil
planet.starmap_icon = G .. "planets/starmap-wax-o.png"
planet.starmap_icon_size = 512
planet.starmap_icons = nil
-- Between Nauvis and Fulgora, to the left of Fulgora on the star map.
planet.distance = 19
planet.orientation = 0.35
planet.label_orientation = 0.3
planet.magnitude = 0.9
planet.order = "a[nauvis]-b[wax-o]"
planet.map_seed_offset = 7700
planet.surface_properties = {
  ["day-night-cycle"] = 8 * 60 * 60, -- 8 minutes: long warm days
  ["solar-power"] = 140,
  pressure = 1100,
  gravity = 9,
}
planet.solar_power_in_space = 220

-- Map: Nauvis' landforms and lakes, wax ground, Nauvis ores without coal or
-- oil, ozokerite, rushes on the lakeshores. No trees, rocks, cliffs or enemies yet.
local map = planet.map_gen_settings
map.cliff_settings = nil
map.territory_settings = nil
map.autoplace_controls = {
  ["iron-ore"] = {},
  ["copper-ore"] = {},
  ["stone"] = {},
  ["water"] = {},
  ["wax-o-ozokerite"] = {},
  ["wax-o-rushes"] = {},
}
map.autoplace_settings = {
  tile = {settings = {
    ["wax-o-marbled-wax"] = {},
    ["wax-o-poured-wax"] = {},
    ["wax-o-waxy-rock"] = {},
    ["wax-o-fertile-soil"] = {},
    ["water"] = {},
    ["deepwater"] = {},
  }},
  decorative = {settings = {}},
  entity = {settings = {
    ["iron-ore"] = {},
    ["copper-ore"] = {},
    ["stone"] = {},
    ["wax-o-ozokerite"] = {},
    ["wax-o-rushes"] = {},
    ["wax-o-soy-plant"] = {},
    ["wax-o-rapeseed-plant"] = {},
    ["wax-o-sunflower-plant"] = {},
  }},
}
map.autoplace_controls["wax-o-wild-crops"] = {}

-- With Duo Stars, its early recipes need tin (circuits, bronze), lead and
-- quartz (glass): Wax-O has them too.
if mods["duo-stars"] then
  for _, ore in pairs({"duo-stars-tin-ore", "duo-stars-lead-ore", "duo-stars-quartz"}) do
    if data.raw.resource[ore] then
      map.autoplace_controls[ore] = {}
      map.autoplace_settings.entity.settings[ore] = {}
    end
  end
end

data:extend({
  planet,
  {
    type = "space-connection",
    name = "nauvis-wax-o",
    subgroup = "planet-connections",
    from = "nauvis",
    to = "wax-o",
    order = "a-wax-o",
    length = 12000,
    asteroid_spawn_definitions = table.deepcopy(data.raw["space-connection"]["nauvis-fulgora"].asteroid_spawn_definitions),
  },
})
