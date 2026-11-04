-- Wax-O ground: poured and set wax. Each tile is a single large seamless
-- texture (32 x 28 tiles) made by tools/make_graphics.py, with Nauvis sand
-- transitions so shores blend into water.
local G = "__wax-o__/graphics/"

local fulgora_sand = data.raw.tile["fulgoran-sand"]
local sand = data.raw.tile["sand-1"]

local function wax_tile(name, order, map_color, probability, layer)
  local tile = table.deepcopy(fulgora_sand)
  tile.name = name
  tile.order = "z[wax-o]-" .. order
  tile.subgroup = "wax-o-tiles"
  tile.factoriopedia_alternative = nil
  tile.sprite_usage_surface = nil
  tile.map_color = map_color
  -- each ground on its own layer: the higher one blends over the lower with soft
  -- edges; on the same layer they would meet in hard squares
  tile.layer = layer
  tile.autoplace = {probability_expression = probability}
  -- one picture of 32 x 28 tiles, seamless over the whole picture
  -- (tools/make_graphics.py). Declared as 16 frames of 10 x 7, Factorio would
  -- pick a frame per block and their edges would show as rectangles.
  tile.variants.material_background = {
    picture = G .. "terrain/" .. name .. ".png",
    count = 1,
    line_length = 1,
    scale = 0.5,
  }
  tile.variants.material_texture_width_in_tiles = 32
  tile.variants.material_texture_height_in_tiles = 28
  tile.transitions = table.deepcopy(sand.transitions)
  tile.transitions_between_transitions = table.deepcopy(sand.transitions_between_transitions)
  tile.walking_sound = table.deepcopy(sand.walking_sound)
  tile.driving_sound = table.deepcopy(sand.driving_sound)
  tile.vehicle_friction_modifier = 1.4
  return tile
end

data:extend({
  -- Plains: large patches of fertile land, one close to the landing site.
  {
    type = "noise-expression",
    name = "wax_o_plains",
    expression = "max(multioctave_noise{x = x, y = y, persistence = 0.6, seed0 = map_seed, seed1 = 7701, octaves = 3,\z
                                         input_scale = 1/90} + 0.1,\z
                      0.5 - abs(distance - 50) / 30)",
  },
})

data:extend({
  -- swirled pastel wax, most of the land
  wax_tile("wax-o-marbled-wax", "a", {196, 164, 150}, "0.45 + noise_layer_noise(71) * 0.6", 5),
  -- smooth cream wax, freshly poured
  wax_tile("wax-o-poured-wax", "b", {214, 190, 156}, "0.25 + noise_layer_noise(72) * 0.7", 4),
  -- darker ozokerite-stained ground
  wax_tile("wax-o-waxy-rock", "c", {140, 104, 72}, "-0.1 + noise_layer_noise(73) * 0.9", 7),
  -- the plains: dark loam where crops grow (and wild soy, rapeseed and sunflowers)
  wax_tile("wax-o-fertile-soil", "d", {92, 74, 52}, "wax_o_plains * 2 - 0.4", 9),
})
