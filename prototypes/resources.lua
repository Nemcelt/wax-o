-- Ozokerite (a real fossil mineral wax, once mined in Galicia) and the rushes
-- of the lakeshores, whose pith made the first wicks (rushlights).
local resource_autoplace = require("resource-autoplace")
local sprites = require("prototypes.sprites")
local G = "__wax-o__/graphics/"

resource_autoplace.initialize_patch_set("wax-o-ozokerite", true)

local ozokerite = table.deepcopy(data.raw.resource["iron-ore"])
ozokerite.name = "wax-o-ozokerite"
ozokerite.icon = G .. "icons/wax-o-ozokerite.png"
ozokerite.icon_size = 64
ozokerite.icons = nil
ozokerite.map_color = {0.86, 0.56, 0.20}
ozokerite.mining_visualisation_tint = {0.95, 0.65, 0.30}
ozokerite.minable = {mining_particle = "stone-particle", mining_time = 1, result = "wax-o-ozokerite"}
ozokerite.factoriopedia_simulation = nil
ozokerite.stages.sheet.filename = G .. "entity/wax-o-ozokerite/wax-o-ozokerite.png"
ozokerite.autoplace = resource_autoplace.resource_autoplace_settings{
  name = "wax-o-ozokerite",
  order = "a",
  base_density = 9,
  base_spots_per_km2 = 3,
  has_starting_area_placement = true,
  regular_rq_factor_multiplier = 1,
  starting_rq_factor_multiplier = 1.3,
}

-- Rushes: small clumps on the shores, mined by hand like rocks.
local rush_pictures = {}
for i = 1, 4 do
  local spec = sprites["wax-o-rushes-" .. i]
  table.insert(rush_pictures, {layers = {
    {filename = G .. "entity/wax-o-rushes/wax-o-rushes-" .. i .. ".png", width = spec.width, height = spec.height,
     shift = spec.shift, scale = 0.5},
    {filename = G .. "entity/wax-o-rushes/wax-o-rushes-" .. i .. "-shadow.png", width = spec.width, height = spec.height,
     shift = spec.shift, scale = 0.5, draw_as_shadow = true},
  }})
end

data:extend({
  ozokerite,
  {
    type = "autoplace-control",
    name = "wax-o-ozokerite",
    localised_name = {"", "[entity=wax-o-ozokerite] ", {"entity-name.wax-o-ozokerite"}},
    richness = true,
    order = "a-wax-o-a",
    category = "resource",
  },
  {
    type = "autoplace-control",
    name = "wax-o-rushes",
    localised_name = {"", "[entity=wax-o-rushes] ", {"entity-name.wax-o-rushes"}},
    richness = false,
    order = "b-wax-o-b",
    category = "terrain",
  },
  {
    type = "simple-entity",
    name = "wax-o-rushes",
    icon = G .. "icons/wax-o-rush.png",
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid"},
    subgroup = "grass",
    order = "z[wax-o]-a",
    collision_box = {{-0.35, -0.35}, {0.35, 0.35}},
    selection_box = {{-0.6, -1.0}, {0.6, 0.4}},
    collision_mask = {layers = {item = true, object = true, player = true, water_tile = true}},
    map_color = {0.45, 0.55, 0.25},
    count_as_rock_for_filtered_deconstruction = true,
    minable = {
      mining_particle = "wooden-particle",
      mining_time = 0.6,
      results = {{type = "item", name = "wax-o-rush", amount_min = 3, amount_max = 6}},
    },
    max_health = 20,
    render_layer = "object",
    pictures = rush_pictures,
    autoplace = {
      control = "wax-o-rushes",
      order = "a[wax-o-rushes]",
      -- on the lakeshores, thinning out inland
      probability_expression = "0.35 * (elevation > 0) * clamp(1 - elevation / 2.5, 0, 1) + 0.002",
    },
  },
})

-- Cultivated rushes: the rush itself is planted (real rushes are grown from
-- divided clumps), so agricultural towers keep the wicks and the candle pack
-- coming once the wild clumps run out. Never generated on the map.
local tree = data.raw.tree["tree-01"]
data:extend({
  {
    type = "plant",
    name = "wax-o-rush-plant",
    icon = G .. "icons/wax-o-rush.png",
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid", "breaths-air"},
    minable = {mining_particle = "wooden-particle", mining_time = 0.5,
               results = {{type = "item", name = "wax-o-rush", amount = 8}}},
    growth_ticks = 4 * 60 * 60,
    emissions_per_second = {pollution = -0.001},
    max_health = 50,
    collision_box = {{-0.8, -0.8}, {0.8, 0.8}},
    selection_box = {{-1, -2}, {1, 0.8}},
    drawing_box_vertical_extension = 1.2,
    subgroup = "trees",
    order = "z[wax-o]-0[rush]",
    impact_category = "tree",
    autoplace = {probability_expression = 0, tile_restriction = {"wax-o-fertile-soil"}},
    pictures = table.deepcopy(rush_pictures),
    agricultural_tower_tint = {primary = {r = 0.45, g = 0.55, b = 0.25, a = 1}, secondary = {r = 0.56, g = 0.61, b = 0.31, a = 1}},
    map_color = {0.45, 0.55, 0.25},
    mining_sound = tree and table.deepcopy(tree.mining_sound) or nil,
    mined_sound = tree and table.deepcopy(tree.mined_sound) or nil,
  },
})
