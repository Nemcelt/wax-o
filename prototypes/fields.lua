-- Milestone 2, the fields: soy, rapeseed and sunflowers grow wild on the
-- plains' fertile soil; their seeds are planted by agricultural towers.
-- Items and fluids of the vegetable wax chain.
local lib = require("prototypes.lib")
local sprites = lib.sprites

local function plant(params)
  local name = params.name
  local pictures = {}
  for i = 1, 4 do
    local key = name .. "-" .. i
    if sprites[key] then
      table.insert(pictures, {layers = {
        lib.layer(key, "", nil, name),
        lib.layer(key, "-shadow", {draw_as_shadow = true}, name),
      }})
    end
  end
  local tree = data.raw.tree["tree-01"]
  return {
    type = "plant",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid", "breaths-air"},
    minable = {mining_particle = "wooden-particle", mining_time = 0.5, results = params.harvest},
    growth_ticks = params.growth_minutes * 60 * 60,
    emissions_per_second = {pollution = -0.001},
    max_health = 50,
    collision_box = {{-0.8, -0.8}, {0.8, 0.8}},
    selection_box = {{-1, -2}, {1, 0.8}},
    drawing_box_vertical_extension = 1.2,
    subgroup = "trees",
    order = "z[wax-o]-" .. params.order,
    impact_category = "tree",
    autoplace = {
      control = "wax-o-wild-crops",
      order = "a[wax-o-crop]-" .. params.order,
      probability_expression = params.wild,
      tile_restriction = {"wax-o-fertile-soil"},
    },
    pictures = pictures,
    agricultural_tower_tint = {primary = params.tint, secondary = {r = 0.56, g = 0.61, b = 0.31, a = 1}},
    map_color = params.map_color,
    mining_sound = tree and table.deepcopy(tree.mining_sound) or nil,
    mined_sound = tree and table.deepcopy(tree.mined_sound) or nil,
  }
end

local item, raw = lib.item, lib.simple_item

data:extend({
  {
    type = "autoplace-control",
    name = "wax-o-wild-crops",
    richness = false,
    order = "c-wax-o-c",
    category = "terrain",
  },
  plant{
    name = "wax-o-soy-plant", order = "a", growth_minutes = 4, map_color = {0.36, 0.52, 0.20},
    tint = {r = 0.55, g = 0.75, b = 0.30, a = 1},
    harvest = {item("wax-o-soybean", 25)},
    wild = "0.035 * (wax_o_plains > 0.25)",
  },
  plant{
    name = "wax-o-rapeseed-plant", order = "b", growth_minutes = 4, map_color = {0.86, 0.80, 0.18},
    tint = {r = 0.95, g = 0.88, b = 0.20, a = 1},
    harvest = {item("wax-o-rapeseed", 20), item("wax-o-straw", 8)},
    wild = "0.03 * (wax_o_plains > 0.35)",
  },
  plant{
    name = "wax-o-sunflower-plant", order = "c", growth_minutes = 5, map_color = {0.95, 0.70, 0.10},
    tint = {r = 1.0, g = 0.75, b = 0.10, a = 1},
    harvest = {item("wax-o-sunflower-seed", 12), item("wax-o-straw", 10)},
    wild = "0.025 * (wax_o_plains > 0.45)",
  },
})

-- Seeds are the harvest too (beans and seeds are what the plant gives).
raw("wax-o-soybean", "wax-o-crops", "a[soy]", {plant_result = "wax-o-soy-plant", place_result = "wax-o-soy-plant"})
raw("wax-o-rapeseed", "wax-o-crops", "b[rapeseed]", {plant_result = "wax-o-rapeseed-plant", place_result = "wax-o-rapeseed-plant"})
raw("wax-o-sunflower-seed", "wax-o-crops", "c[sunflower]", {plant_result = "wax-o-sunflower-plant", place_result = "wax-o-sunflower-plant"})
raw("wax-o-dehulled-soybean", "wax-o-crops", "d[soy]")
raw("wax-o-sunflower-kernel", "wax-o-crops", "e[sunflower]")
-- biomass: the planet's fuel once the fields grow
raw("wax-o-straw", "wax-o-crops", "f[straw]", {fuel_categories = {"chemical"}, fuel_value = "1MJ"})
raw("wax-o-hulls", "wax-o-crops", "g[hulls]", {fuel_categories = {"chemical"}, fuel_value = "1MJ"})
raw("wax-o-oilcake", "wax-o-crops", "h[oilcake]", {fuel_categories = {"chemical"}, fuel_value = "2MJ"})

raw("wax-o-bleaching-earth", "wax-o-chemistry", "a[bleaching-earth]")
raw("wax-o-copper-catalyst", "wax-o-chemistry", "b[catalyst]", {stack_size = 50})
raw("wax-o-stoneware-pot", "wax-o-chemistry", "c[pot]", {stack_size = 50})

raw("wax-o-soy-wax", "wax-o-wax", "b[soy]")
raw("wax-o-rapeseed-wax", "wax-o-wax", "c[rapeseed]")
raw("wax-o-sunflower-wax", "wax-o-wax", "d[sunflower]")

local candle = {stack_size = 50, fuel_categories = {"chemical"}, fuel_value = "4MJ"}
raw("wax-o-soy-jar-candle", "wax-o-candles", "b[soy-jar]", candle)
raw("wax-o-rapeseed-pillar-candle", "wax-o-candles", "c[rapeseed-pillar]", candle)
raw("wax-o-massage-candle", "wax-o-candles", "d[massage]", candle)

local fluid = lib.simple_fluid
fluid("wax-o-crude-soy-oil", "wax-o-oils", "a[soy]-a", {0.55, 0.40, 0.12}, {0.80, 0.62, 0.25})
fluid("wax-o-crude-rapeseed-oil", "wax-o-oils", "b[rapeseed]-a", {0.50, 0.45, 0.10}, {0.75, 0.70, 0.22})
fluid("wax-o-crude-sunflower-oil", "wax-o-oils", "c[sunflower]-a", {0.62, 0.48, 0.10}, {0.88, 0.72, 0.22})
fluid("wax-o-soy-oil", "wax-o-oils", "a[soy]-b", {0.85, 0.72, 0.30}, {1.0, 0.90, 0.55})
fluid("wax-o-rapeseed-oil", "wax-o-oils", "b[rapeseed]-b", {0.85, 0.70, 0.15}, {1.0, 0.88, 0.40})
fluid("wax-o-sunflower-oil", "wax-o-oils", "c[sunflower]-b", {0.95, 0.85, 0.35}, {1.0, 0.95, 0.60})
fluid("wax-o-hydrogen", "wax-o-chemistry", "d[hydrogen]", {0.70, 0.80, 0.95}, {0.90, 0.95, 1.0})
fluid("wax-o-molten-soy-wax", "wax-o-wax", "b[soy]-m", {0.85, 0.78, 0.62}, {1.0, 0.95, 0.82})
fluid("wax-o-molten-rapeseed-wax", "wax-o-wax", "c[rapeseed]-m", {0.88, 0.80, 0.45}, {1.0, 0.95, 0.70})
