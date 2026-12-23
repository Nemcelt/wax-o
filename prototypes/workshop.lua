-- Workshop module (milestone 5): the craft of the candle maker.
--   Wicks: cotton -> ginning -> spinning -> braiding -> pre-waxing with a wick tab
--     -> calibrated wicks in three sizes (small for tapers, medium for jars,
--     large for pillars); wooden wicks that crackle.
--   Fragrance: lavender distilled with steam (essential oil + hydrosol, hydrosol
--     redistilled = cohobation); jasmine by enfleurage (flowers on vegetable fat),
--     washed with ethanol into an absolute (when the bees module is present).
--     Fragrance oil is stirred into soy wax at 80-90 °C (load about 10 %), the
--     scented wax is cooled to 55-65 °C and poured.
--   Colours: madder, indigo, ochre, verdigris -> pigment mill -> dye chips.
--   Curing: poured candles are fresh and cure by themselves (Space Age
--     spoilage) or faster in a curing cabinet; only cured candles make the
--     Workshop science pack.
--   Defects and recycling: a pour sometimes gives a second-choice candle;
--     the recycler gives back the wax and the pot.
--   Dipping carousel: wicks pre-waxed and tapers dipped layer by layer.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local N, E, S, W = defines.direction.north, defines.direction.east, defines.direction.south, defines.direction.west
local box = lib.fluid_box
local sprites = lib.sprites

local MINUTE = 60 * 60
local COLOURS = {"rose", "blue", "yellow", "green"}

data:extend({
  {type = "item-subgroup", name = "wax-o-wick-making", group = "wax-o", order = "c1"},
  {type = "item-subgroup", name = "wax-o-fragrance", group = "wax-o", order = "c2"},
  {type = "item-subgroup", name = "wax-o-dyes", group = "wax-o", order = "c3"},
  {type = "item-subgroup", name = "wax-o-fine-candles", group = "wax-o", order = "d2"},
  {type = "item-subgroup", name = "wax-o-recycling", group = "wax-o", order = "d3"},
  {type = "recipe-category", name = "wax-o-spinning"},
  {type = "recipe-category", name = "wax-o-dipping"},
  {type = "recipe-category", name = "wax-o-pigments"},
  {type = "recipe-category", name = "wax-o-distilling"},
  {type = "recipe-category", name = "wax-o-enfleurage"},
  {type = "recipe-category", name = "wax-o-blending"},
  {type = "recipe-category", name = "wax-o-cooling"},
  {type = "recipe-category", name = "wax-o-curing"},
  {type = "recipe-category", name = "wax-o-recycling"},
})

---------------------------------------------------------------- plants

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
    growth_ticks = params.growth_minutes * MINUTE,
    emissions_per_second = {pollution = -0.001},
    max_health = 50,
    collision_box = {{-0.8, -0.8}, {0.8, 0.8}},
    selection_box = {{-1, -2}, {1, 0.8}},
    drawing_box_vertical_extension = 1.2,
    subgroup = "trees",
    order = "z[wax-o]-w-" .. params.order,
    impact_category = "tree",
    autoplace = {
      control = "wax-o-wild-crops",
      order = "a[wax-o-crop]-w-" .. params.order,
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

data:extend({
  plant{name = "wax-o-cotton-plant", order = "a", growth_minutes = 5, map_color = {0.92, 0.90, 0.84},
        tint = {r = 0.95, g = 0.95, b = 0.90, a = 1}, harvest = {item("wax-o-cotton", 10)},
        wild = "0.02 * (wax_o_plains > 0.3) * (noise_layer_noise(81) > 0.2)"},
  plant{name = "wax-o-lavender-plant", order = "b", growth_minutes = 4, map_color = {0.58, 0.48, 0.80},
        tint = {r = 0.62, g = 0.50, b = 0.85, a = 1}, harvest = {item("wax-o-lavender", 20)},
        wild = "0.025 * (wax_o_plains > 0.3) * (noise_layer_noise(82) > 0.25)"},
  plant{name = "wax-o-jasmine-plant", order = "c", growth_minutes = 5, map_color = {0.85, 0.90, 0.78},
        tint = {r = 0.95, g = 0.97, b = 0.92, a = 1}, harvest = {item("wax-o-jasmine", 15)},
        wild = "0.015 * (wax_o_plains > 0.4) * (noise_layer_noise(83) > 0.3)"},
  plant{name = "wax-o-madder-plant", order = "d", growth_minutes = 6, map_color = {0.45, 0.55, 0.25},
        tint = {r = 0.75, g = 0.25, b = 0.25, a = 1}, harvest = {item("wax-o-madder-root", 10)},
        wild = "0.015 * (wax_o_plains > 0.3) * (noise_layer_noise(84) > 0.3)"},
  plant{name = "wax-o-indigo-plant", order = "e", growth_minutes = 4, map_color = {0.30, 0.48, 0.30},
        tint = {r = 0.25, g = 0.30, b = 0.75, a = 1}, harvest = {item("wax-o-indigo-leaves", 12), item("wax-o-indigo-seed", 3)},
        wild = "0.015 * (wax_o_plains > 0.3) * (noise_layer_noise(85) > 0.3)"},
})

-- Wild plants grow on Wax-O's plains.
local entity_settings = data.raw.planet["wax-o"].map_gen_settings.autoplace_settings.entity.settings
for _, name in pairs({"wax-o-cotton-plant", "wax-o-lavender-plant", "wax-o-jasmine-plant", "wax-o-madder-plant", "wax-o-indigo-plant"}) do
  entity_settings[name] = {}
end

---------------------------------------------------------------- items and fluids

local raw = lib.simple_item
-- harvests (the ones that are planted again say so with plant_result)
raw("wax-o-cotton", "wax-o-crops", "w1[cotton]")
raw("wax-o-cottonseed", "wax-o-crops", "w2[cottonseed]", {plant_result = "wax-o-cotton-plant", place_result = "wax-o-cotton-plant"})
raw("wax-o-lavender", "wax-o-crops", "w3[lavender]", {plant_result = "wax-o-lavender-plant", place_result = "wax-o-lavender-plant",
    spoil_ticks = 20 * MINUTE, spoil_result = "wax-o-straw"})
raw("wax-o-jasmine", "wax-o-crops", "w4[jasmine]", {plant_result = "wax-o-jasmine-plant", place_result = "wax-o-jasmine-plant",
    spoil_ticks = 10 * MINUTE, spoil_result = "wax-o-straw"})
raw("wax-o-madder-root", "wax-o-crops", "w5[madder]", {plant_result = "wax-o-madder-plant", place_result = "wax-o-madder-plant"})
raw("wax-o-indigo-leaves", "wax-o-crops", "w6[indigo]")
raw("wax-o-indigo-seed", "wax-o-crops", "w7[indigo-seed]", {plant_result = "wax-o-indigo-plant", place_result = "wax-o-indigo-plant"})

-- wicks
raw("wax-o-cotton-lint", "wax-o-wick-making", "a[lint]")
raw("wax-o-cotton-thread", "wax-o-wick-making", "b[thread]", {stack_size = 200})
raw("wax-o-braided-wick", "wax-o-wick-making", "c[braid]", {stack_size = 200})
raw("wax-o-wick-tab", "wax-o-wick-making", "d[tab]", {stack_size = 400})
raw("wax-o-calibrated-wick-small", "wax-o-wicks", "b[calibrated]-a", {stack_size = 200})
raw("wax-o-calibrated-wick", "wax-o-wicks", "b[calibrated]-b", {stack_size = 200})
raw("wax-o-calibrated-wick-large", "wax-o-wicks", "b[calibrated]-c", {stack_size = 200})
raw("wax-o-wooden-wick", "wax-o-wicks", "c[wooden]", {stack_size = 200})

-- fragrance and colour
raw("wax-o-enfleurage-pomade", "wax-o-fragrance", "c[pomade]", {stack_size = 50})
raw("wax-o-ochre", "wax-o-dyes", "a[ochre]")
raw("wax-o-verdigris", "wax-o-dyes", "b[verdigris]")
for i, colour in pairs(COLOURS) do
  raw("wax-o-dye-chips-" .. colour, "wax-o-dyes", "c[chips]-" .. i, {stack_size = 200})
end

-- candles: fresh ones cure into finished ones (Space Age spoilage)
local CURE = 8 * MINUTE
local candle = {stack_size = 50, fuel_categories = {"chemical"}, fuel_value = "4MJ"}
local function candle_pair(fresh, cured, order)
  local finished = table.deepcopy(candle)
  raw(cured, "wax-o-fine-candles", order .. "b", finished)
  local f = table.deepcopy(candle)
  f.spoil_ticks = CURE
  f.spoil_result = cured
  raw(fresh, "wax-o-fine-candles", order .. "a", f)
end
for i, colour in pairs(COLOURS) do
  candle_pair("wax-o-fresh-candle-" .. colour, "wax-o-scented-jar-candle-" .. colour, "a[jar]-" .. i)
end
candle_pair("wax-o-fresh-crackling-candle", "wax-o-crackling-candle", "b[crackling]-")
raw("wax-o-dipped-taper", "wax-o-fine-candles", "c[taper]", table.deepcopy(candle))

raw("wax-o-second-choice-candle", "wax-o-recycling", "a[second-choice]", {stack_size = 50})
raw("wax-o-candle-scraps", "wax-o-recycling", "b[scraps]", {fuel_categories = {"chemical"}, fuel_value = "1MJ"})
raw("wax-o-recovered-wax", "wax-o-recycling", "c[recovered]")

local fl = lib.simple_fluid
fl("wax-o-lavender-essential-oil", "wax-o-fragrance", "a[lavender]", {0.62, 0.55, 0.72}, {0.85, 0.80, 0.95})
fl("wax-o-hydrosol", "wax-o-fragrance", "b[hydrosol]", {0.70, 0.72, 0.85}, {0.92, 0.94, 1.0})
fl("wax-o-fragrance-oil", "wax-o-fragrance", "e[fragrance]", {0.80, 0.55, 0.65}, {1.0, 0.85, 0.90})
fl("wax-o-scented-soy-wax", "wax-o-wax", "b[soy]-s", {0.86, 0.52, 0.56}, {1.0, 0.74, 0.78})
local has_ethanol = data.raw.fluid["wax-o-ethanol"] ~= nil
if has_ethanol then
  fl("wax-o-absolute", "wax-o-fragrance", "d[absolute]", {0.75, 0.62, 0.30}, {0.95, 0.85, 0.55})
end

-- the Workshop science pack: a scented, coloured, cured soy jar candle
local pack = table.deepcopy(data.raw.item["automation-science-pack"] or data.raw.tool["automation-science-pack"])
pack.name = "wax-o-workshop-pack"
pack.icon = lib.icon("wax-o-workshop-pack")
pack.icon_size = 64
pack.icons = nil
pack.pictures = nil
pack.order = "b[logistic-science-pack]-z[wax-o-workshop]"
pack.localised_name = nil
pack.localised_description = nil
data:extend({pack})
for _, lab in pairs(data.raw.lab) do
  local accepts = false
  for _, input in pairs(lab.inputs or {}) do if input == "automation-science-pack" then accepts = true end end
  if accepts then table.insert(lab.inputs, "wax-o-workshop-pack") end
end

---------------------------------------------------------------- machines

lib.machine{name = "wax-o-spinning-mill", size = 3, order = "i[spinning]", energy = "90kW",
            categories = {"wax-o-spinning"}, light_shift = {1.0, -1.4}}
lib.machine{name = "wax-o-dipping-carousel", size = 4, order = "j[dipping]", energy = "150kW",
            categories = {"wax-o-dipping"}, light_shift = {-1.4, -2.0},
            fluid_boxes = {box(W, "input", {-1.5, 0.5})}}
lib.machine{name = "wax-o-pigment-mill", size = 2, order = "k[pigment]", energy = "60kW",
            categories = {"wax-o-pigments"}, light_shift = {0.5, -1.1},
            fluid_boxes = {box(W, "input", {-0.5, 0.5})}}
lib.machine{name = "wax-o-still", size = 3, order = "l[still]", energy = "180kW",
            categories = {"wax-o-distilling"}, light_shift = {-0.6, -0.4},
            fluid_boxes = {box(W, "input", {-1, 0}), box(E, "output", {1, 0}), box(S, "output", {0, 1})}}
lib.machine{name = "wax-o-enfleurage-frame", size = 2, order = "m[enfleurage]", energy = "30kW",
            categories = {"wax-o-enfleurage"}, light_shift = {0.6, -1.0},
            fluid_boxes = {box(W, "input", {-0.5, 0.5}), box(E, "output", {0.5, 0.5})}}
lib.machine{name = "wax-o-blending-kettle", size = 2, order = "n[blending]", energy = "90kW",
            categories = {"wax-o-blending"}, light_shift = {0, -0.4},
            fluid_boxes = {box(W, "input", {-0.5, 0.5}), box(N, "input", {-0.5, -0.5}), box(E, "output", {0.5, 0.5})}}
lib.machine{name = "wax-o-wax-cooler", size = 2, order = "o[cooler]", energy = "60kW",
            categories = {"wax-o-cooling"}, light_shift = {0.5, -1.0},
            fluid_boxes = {box(W, "input", {-0.5, 0.5}), box(E, "output", {0.5, 0.5})}}
lib.machine{name = "wax-o-curing-cabinet", size = 2, order = "p[curing]", energy = "40kW",
            categories = {"wax-o-curing"}, light_shift = {0, -0.8}}
lib.machine{name = "wax-o-candle-recycler", size = 3, order = "q[recycler]", energy = "120kW",
            categories = {"wax-o-recycling"}, light_shift = {-0.8, -1.2}}

---------------------------------------------------------------- recipes

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  return params
end
local function chance(name, amount, probability)
  return {type = "item", name = name, amount = amount, independent_probability = probability}
end

local tab_metal = data.raw.item["duo-stars-tin-plate"] and "duo-stars-tin-plate" or "iron-plate"
local glass_part = data.raw.item["duo-stars-glass"] and item("duo-stars-glass", 6) or item("iron-plate", 6)

local R = {
  -- machines
  recipe{name = "wax-o-spinning-mill", energy_required = 4, ingredients = {item("iron-gear-wheel", 15), item("iron-plate", 10), item("copper-cable", 10), item("wax-o-ozokerite", 10)}, results = {item("wax-o-spinning-mill", 1)}},
  recipe{name = "wax-o-dipping-carousel", energy_required = 6, ingredients = {item("steel-plate", 10), item("iron-gear-wheel", 20), item("pipe", 10), item("wax-o-ozokerite", 20)}, results = {item("wax-o-dipping-carousel", 1)}},
  recipe{name = "wax-o-pigment-mill", energy_required = 3, ingredients = {item("stone-brick", 10), item("iron-gear-wheel", 10), item("wax-o-ozokerite", 5)}, results = {item("wax-o-pigment-mill", 1)}},
  recipe{name = "wax-o-still", energy_required = 5, ingredients = {item("copper-plate", 30), item("pipe", 10), item("electronic-circuit", 5)}, results = {item("wax-o-still", 1)}},
  recipe{name = "wax-o-enfleurage-frame", energy_required = 3, ingredients = {item("iron-plate", 10), glass_part, item("wax-o-soy-wax", 10), item("stone-brick", 5)}, results = {item("wax-o-enfleurage-frame", 1)}},
  recipe{name = "wax-o-blending-kettle", energy_required = 3, ingredients = {item("copper-plate", 15), item("iron-gear-wheel", 5), item("pipe", 5)}, results = {item("wax-o-blending-kettle", 1)}},
  recipe{name = "wax-o-wax-cooler", energy_required = 3, ingredients = {item("copper-plate", 20), item("pipe", 10), item("iron-gear-wheel", 5)}, results = {item("wax-o-wax-cooler", 1)}},
  recipe{name = "wax-o-curing-cabinet", energy_required = 3, ingredients = {item("iron-plate", 15), item("electronic-circuit", 4), item("stone-brick", 10)}, results = {item("wax-o-curing-cabinet", 1)}},
  recipe{name = "wax-o-candle-recycler", energy_required = 5, ingredients = {item("steel-plate", 10), item("iron-gear-wheel", 10), item("electronic-circuit", 5), item("wax-o-ozokerite", 10)}, results = {item("wax-o-candle-recycler", 1)}},

  -- wicks: the gin separates fibre from seed (in the huller), then spin, braid, pre-wax
  recipe{name = "wax-o-gin-cotton", categories = {"wax-o-hulling"}, energy_required = 2, subgroup = "wax-o-wick-making", order = "a0",
         ingredients = {item("wax-o-cotton", 10)}, results = {item("wax-o-cotton-lint", 6), item("wax-o-cottonseed", 3)}},
  recipe{name = "wax-o-cotton-thread", categories = {"wax-o-spinning"}, energy_required = 2,
         ingredients = {item("wax-o-cotton-lint", 4)}, results = {item("wax-o-cotton-thread", 4)}},
  recipe{name = "wax-o-braided-wick", categories = {"wax-o-spinning"}, energy_required = 2,
         ingredients = {item("wax-o-cotton-thread", 3)}, results = {item("wax-o-braided-wick", 2)}},
  recipe{name = "wax-o-wick-tab", energy_required = 1, ingredients = {item(tab_metal, 1)}, results = {item("wax-o-wick-tab", 10)}},
  -- pre-waxing: wicks dipped in soy wax so they stand straight and light at once
  recipe{name = "wax-o-calibrated-wick-small", categories = {"wax-o-dipping"}, energy_required = 4,
         ingredients = {item("wax-o-braided-wick", 2), item("wax-o-wick-tab", 4), fluid("wax-o-molten-soy-wax", 10, {minimum_temperature = 60})},
         results = {item("wax-o-calibrated-wick-small", 4)}},
  recipe{name = "wax-o-calibrated-wick", categories = {"wax-o-dipping"}, energy_required = 4,
         ingredients = {item("wax-o-braided-wick", 4), item("wax-o-wick-tab", 4), fluid("wax-o-molten-soy-wax", 15, {minimum_temperature = 60})},
         results = {item("wax-o-calibrated-wick", 4)}},
  recipe{name = "wax-o-calibrated-wick-large", categories = {"wax-o-dipping"}, energy_required = 4,
         ingredients = {item("wax-o-braided-wick", 6), item("wax-o-wick-tab", 4), fluid("wax-o-molten-soy-wax", 20, {minimum_temperature = 60})},
         results = {item("wax-o-calibrated-wick-large", 4)}},
  recipe{name = "wax-o-wooden-wick", energy_required = 2, ingredients = {item("wood", 1), item("wax-o-wick-tab", 6)}, results = {item("wax-o-wooden-wick", 6)}},
  -- tapers: dipped again and again in rapeseed wax; the drips are trimmed off
  recipe{name = "wax-o-dipped-taper", categories = {"wax-o-dipping"}, energy_required = 10,
         ingredients = {fluid("wax-o-molten-rapeseed-wax", 30, {minimum_temperature = 60, maximum_temperature = 80}), item("wax-o-calibrated-wick-small", 2)},
         results = {item("wax-o-dipped-taper", 2), chance("wax-o-candle-scraps", 1, 0.3)}},

  -- fragrance
  recipe{name = "wax-o-distil-lavender", categories = {"wax-o-distilling"}, energy_required = 10, subgroup = "wax-o-fragrance", order = "a1",
         ingredients = {item("wax-o-lavender", 20), fluid("water", 100)},
         results = {fluid("wax-o-lavender-essential-oil", 4), fluid("wax-o-hydrosol", 60)}},
  -- cohobation: the hydrosol goes back into the still, and gives up the oil it still holds
  recipe{name = "wax-o-cohobation", categories = {"wax-o-distilling"}, energy_required = 10, subgroup = "wax-o-fragrance", order = "a2",
         ingredients = {item("wax-o-lavender", 20), fluid("wax-o-hydrosol", 60)},
         results = {fluid("wax-o-lavender-essential-oil", 6), fluid("wax-o-hydrosol", 40)}},
  recipe{name = "wax-o-enfleurage", categories = {"wax-o-enfleurage"}, energy_required = 20,
         ingredients = {item("wax-o-jasmine", 10), item("wax-o-soy-wax", 2)}, results = {item("wax-o-enfleurage-pomade", 1)}},
  recipe{name = "wax-o-lavender-fragrance-oil", categories = {"wax-o-blending"}, energy_required = 3, subgroup = "wax-o-fragrance", order = "e1",
         icon = lib.icon("wax-o-fragrance-oil"), icon_size = 64,
         ingredients = {fluid("wax-o-lavender-essential-oil", 4), fluid("wax-o-soy-oil", 16)}, results = {fluid("wax-o-fragrance-oil", 20)}},
  -- fragrance goes in hot: soy wax melted to 85 °C
  recipe{name = "wax-o-melt-soy-wax-hot", categories = {"wax-o-melting"}, energy_required = 4, subgroup = "wax-o-wax", order = "b2h",
         icon = lib.icon("wax-o-molten-soy-wax"), icon_size = 64,
         ingredients = {item("wax-o-soy-wax", 4)}, results = {fluid("wax-o-molten-soy-wax", 40, {temperature = 85})}},
  recipe{name = "wax-o-scent-soy-wax", categories = {"wax-o-blending"}, energy_required = 3, subgroup = "wax-o-wax", order = "b3",
         ingredients = {fluid("wax-o-molten-soy-wax", 45, {minimum_temperature = 80, maximum_temperature = 90}), fluid("wax-o-fragrance-oil", 5)},
         results = {fluid("wax-o-scented-soy-wax", 50, {temperature = 85})}},
  -- then cooled to its pouring window
  recipe{name = "wax-o-cool-scented-soy-wax", categories = {"wax-o-cooling"}, energy_required = 4, subgroup = "wax-o-wax", order = "b4",
         icon = lib.icon("wax-o-scented-soy-wax"), icon_size = 64,
         ingredients = {fluid("wax-o-scented-soy-wax", 50, {minimum_temperature = 70})},
         results = {fluid("wax-o-scented-soy-wax", 50, {temperature = 60})}},

  -- colours
  recipe{name = "wax-o-ochre", categories = {"wax-o-pigments"}, energy_required = 2, ingredients = {item("iron-ore", 2)}, results = {item("wax-o-ochre", 2)}},
  recipe{name = "wax-o-verdigris", categories = {"wax-o-pigments"}, energy_required = 4,
         ingredients = {item("copper-plate", 1), fluid("water", 20)}, results = {item("wax-o-verdigris", 2)}},
  recipe{name = "wax-o-dye-chips-rose", categories = {"wax-o-pigments"}, energy_required = 3,
         ingredients = {item("wax-o-madder-root", 4), item("wax-o-soy-wax", 2)}, results = {item("wax-o-dye-chips-rose", 10)}},
  -- indigo leaves steep and ferment in water before the blue appears
  recipe{name = "wax-o-dye-chips-blue", categories = {"wax-o-pigments"}, energy_required = 5,
         ingredients = {item("wax-o-indigo-leaves", 6), fluid("water", 20), item("wax-o-soy-wax", 2)}, results = {item("wax-o-dye-chips-blue", 10)}},
  recipe{name = "wax-o-dye-chips-yellow", categories = {"wax-o-pigments"}, energy_required = 3,
         ingredients = {item("wax-o-ochre", 2), item("wax-o-soy-wax", 2)}, results = {item("wax-o-dye-chips-yellow", 10)}},
  recipe{name = "wax-o-dye-chips-green", categories = {"wax-o-pigments"}, energy_required = 3,
         ingredients = {item("wax-o-verdigris", 2), item("wax-o-soy-wax", 2)}, results = {item("wax-o-dye-chips-green", 10)}},

  -- crackling candles: a wooden wick in scented soy
  recipe{name = "wax-o-fresh-crackling-candle", categories = {"wax-o-pouring"}, energy_required = 5,
         ingredients = {fluid("wax-o-scented-soy-wax", 25, {minimum_temperature = 55, maximum_temperature = 65}),
                        item("wax-o-wooden-wick", 1), item("wax-o-stoneware-pot", 1)},
         results = {chance("wax-o-fresh-crackling-candle", 1, 0.9), chance("wax-o-second-choice-candle", 1, 0.1)}},
  recipe{name = "wax-o-cure-crackling-candle", categories = {"wax-o-curing"}, energy_required = 30, subgroup = "wax-o-fine-candles", order = "b[crackling]-c",
         ingredients = {item("wax-o-fresh-crackling-candle", 4)}, results = {item("wax-o-crackling-candle", 4)}},

  -- core candles, made better with calibrated wicks (faster, steadier)
  recipe{name = "wax-o-soy-jar-candle-calibrated", categories = {"wax-o-pouring"}, energy_required = 3,
         icon = lib.icon("wax-o-soy-jar-candle"), icon_size = 64, subgroup = "wax-o-candles", order = "b[soy-jar]-2",
         ingredients = {fluid("wax-o-molten-soy-wax", 20, {minimum_temperature = 55, maximum_temperature = 80}),
                        item("wax-o-calibrated-wick", 1), item("wax-o-stoneware-pot", 1)},
         results = {item("wax-o-soy-jar-candle", 1)}},
  recipe{name = "wax-o-rapeseed-pillar-candle-calibrated", categories = {"wax-o-pouring"}, energy_required = 4,
         icon = lib.icon("wax-o-rapeseed-pillar-candle"), icon_size = 64, subgroup = "wax-o-candles", order = "c[rapeseed-pillar]-2",
         ingredients = {fluid("wax-o-molten-rapeseed-wax", 25, {minimum_temperature = 60, maximum_temperature = 85}),
                        item("wax-o-calibrated-wick-large", 1), item("wax-o-sunflower-wax", 1)},
         results = {item("wax-o-rapeseed-pillar-candle", 1)}},

  -- recycling: wax and pots come back, wicks and soot are removed
  recipe{name = "wax-o-recycle-second-choice", categories = {"wax-o-recycling"}, energy_required = 4, subgroup = "wax-o-recycling", order = "d1",
         icon = lib.icon("wax-o-second-choice-candle"), icon_size = 64,
         ingredients = {item("wax-o-second-choice-candle", 2)},
         results = {item("wax-o-recovered-wax", 3), chance("wax-o-stoneware-pot", 2, 0.9)}},
  recipe{name = "wax-o-recycle-scraps", categories = {"wax-o-recycling"}, energy_required = 3, subgroup = "wax-o-recycling", order = "d2",
         icon = lib.icon("wax-o-candle-scraps"), icon_size = 64,
         ingredients = {item("wax-o-candle-scraps", 5)}, results = {item("wax-o-recovered-wax", 2)}},
  recipe{name = "wax-o-melt-recovered-wax", categories = {"wax-o-melting"}, energy_required = 3.2, subgroup = "wax-o-recycling", order = "d3",
         icon = lib.icon("wax-o-recovered-wax"), icon_size = 64,
         ingredients = {item("wax-o-recovered-wax", 4)}, results = {fluid("wax-o-molten-soy-wax", 30, {temperature = 65})}},
}

for i, colour in pairs(COLOURS) do
  local fresh, cured = "wax-o-fresh-candle-" .. colour, "wax-o-scented-jar-candle-" .. colour
  table.insert(R, recipe{name = fresh, categories = {"wax-o-pouring"}, energy_required = 5,
    ingredients = {fluid("wax-o-scented-soy-wax", 20, {minimum_temperature = 55, maximum_temperature = 65}),
                   item("wax-o-calibrated-wick", 1), item("wax-o-stoneware-pot", 1), item("wax-o-dye-chips-" .. colour, 1)},
    -- a pour is not always perfect: sinkholes, frosting, wet spots
    results = {chance(fresh, 1, 0.9), chance("wax-o-second-choice-candle", 1, 0.1)}})
  table.insert(R, recipe{name = "wax-o-cure-" .. colour, categories = {"wax-o-curing"}, energy_required = 30,
    icon = lib.icon(cured), icon_size = 64, subgroup = "wax-o-fine-candles", order = "a[jar]-" .. i .. "c",
    ingredients = {item(fresh, 4)}, results = {item(cured, 4)}})
  table.insert(R, recipe{name = "wax-o-workshop-pack-" .. colour, energy_required = 5,
    icon = lib.icon("wax-o-workshop-pack"), icon_size = 64, subgroup = "science-pack", order = "b[logistic]-z" .. i,
    ingredients = {item(cured, 1)}, results = {item("wax-o-workshop-pack", 1)}})
end

-- jasmine absolute: the pomade washed with ethanol (needs the bees module)
if has_ethanol then
  table.insert(R, recipe{name = "wax-o-jasmine-absolute", categories = {"wax-o-enfleurage"}, energy_required = 10,
    subgroup = "wax-o-fragrance", order = "d1",
    ingredients = {item("wax-o-enfleurage-pomade", 2), fluid("wax-o-ethanol", 20)},
    results = {fluid("wax-o-absolute", 4), item("wax-o-recovered-wax", 1)}, main_product = "wax-o-absolute"})
  table.insert(R, recipe{name = "wax-o-jasmine-fragrance-oil", categories = {"wax-o-blending"}, energy_required = 3,
    subgroup = "wax-o-fragrance", order = "e2", icon = lib.icon("wax-o-absolute"), icon_size = 64,
    ingredients = {fluid("wax-o-absolute", 2), fluid("wax-o-soy-oil", 18)}, results = {fluid("wax-o-fragrance-oil", 20)}})
end
-- beeswax tapers, when the bees module gives molten beeswax
if data.raw.fluid["wax-o-molten-beeswax"] and data.raw.item["wax-o-beeswax-taper"] then
  table.insert(R, recipe{name = "wax-o-dipped-beeswax-taper", categories = {"wax-o-dipping"}, energy_required = 10,
    ingredients = {fluid("wax-o-molten-beeswax", 30, {minimum_temperature = 65, maximum_temperature = 85}), item("wax-o-calibrated-wick-small", 2)},
    results = {item("wax-o-beeswax-taper", 2), chance("wax-o-candle-scraps", 1, 0.3)}, main_product = "wax-o-beeswax-taper"})
end
data:extend(R)

---------------------------------------------------------------- technologies

local function tech(params)
  local effects = {}
  for _, name in pairs(params.recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  local ingredients = {}
  for _, p in pairs(params.packs) do table.insert(ingredients, {p, 1}) end
  local prerequisites = {}
  for _, p in pairs(params.prerequisites) do
    -- kept even if defined later in this batch; data.lua drops the missing ones
    table.insert(prerequisites, p)
  end
  return {
    type = "technology",
    name = params.name,
    icon = lib.G .. "technology/" .. (params.icon or params.name) .. ".png",
    icon_size = 256,
    effects = effects,
    prerequisites = prerequisites,
    unit = {count = params.count, time = params.time or 20, ingredients = ingredients},
    order = "z[wax-o]-w-" .. params.name,
  }
end

local RG = {"automation-science-pack", "wax-o-candle-pack"}
local colour_recipes, cure_recipes, pack_recipes = {}, {"wax-o-curing-cabinet", "wax-o-fresh-crackling-candle", "wax-o-cure-crackling-candle"}, {}
for _, colour in pairs(COLOURS) do
  table.insert(colour_recipes, "wax-o-dye-chips-" .. colour)
  table.insert(cure_recipes, "wax-o-fresh-candle-" .. colour)
  table.insert(cure_recipes, "wax-o-cure-" .. colour)
  table.insert(pack_recipes, "wax-o-workshop-pack-" .. colour)
end
table.insert(colour_recipes, 1, "wax-o-pigment-mill")
table.insert(colour_recipes, "wax-o-ochre")
table.insert(colour_recipes, "wax-o-verdigris")

data:extend({
  tech{name = "wax-o-wicks", count = 40, packs = RG, prerequisites = {"wax-o-hydrogenation"},
       recipes = {"wax-o-gin-cotton", "wax-o-spinning-mill", "wax-o-cotton-thread", "wax-o-braided-wick", "wax-o-wick-tab"}},
  tech{name = "wax-o-calibrated-wicks", icon = "wax-o-wicks", count = 40, packs = RG,
       prerequisites = {"wax-o-wicks", "wax-o-rapeseed-wax"},
       recipes = {"wax-o-calibrated-wick-small", "wax-o-calibrated-wick", "wax-o-calibrated-wick-large", "wax-o-wooden-wick",
                  "wax-o-soy-jar-candle-calibrated", "wax-o-rapeseed-pillar-candle-calibrated"}},
  tech{name = "wax-o-dipping", icon = "wax-o-wicks", count = 40, packs = RG,
       prerequisites = {"wax-o-wicks", "wax-o-beeswax-candles"},
       recipes = {"wax-o-dipping-carousel", "wax-o-dipped-taper", "wax-o-dipped-beeswax-taper"}},
  tech{name = "wax-o-fragrance", count = 40, packs = RG, prerequisites = {"wax-o-wicks"},
       recipes = {"wax-o-still", "wax-o-distil-lavender", "wax-o-cohobation", "wax-o-blending-kettle", "wax-o-lavender-fragrance-oil"}},
  tech{name = "wax-o-enfleurage", icon = "wax-o-fragrance", count = 50, packs = RG,
       prerequisites = {"wax-o-fragrance", "wax-o-coconut", "wax-o-fermentation"},
       recipes = {"wax-o-enfleurage-frame", "wax-o-enfleurage", "wax-o-jasmine-absolute", "wax-o-jasmine-fragrance-oil"}},
  tech{name = "wax-o-scented-wax", icon = "wax-o-fragrance", count = 40, packs = RG, prerequisites = {"wax-o-fragrance"},
       recipes = {"wax-o-melt-soy-wax-hot", "wax-o-scent-soy-wax", "wax-o-wax-cooler", "wax-o-cool-scented-soy-wax"}},
  tech{name = "wax-o-colours", count = 40, packs = RG, prerequisites = {"wax-o-wicks"}, recipes = colour_recipes},
  tech{name = "wax-o-curing", count = 50, packs = RG, prerequisites = {"wax-o-scented-wax", "wax-o-colours", "wax-o-calibrated-wicks"},
       recipes = cure_recipes},
  tech{name = "wax-o-recycling", count = 50, packs = RG, prerequisites = {"wax-o-curing"},
       recipes = {"wax-o-candle-recycler", "wax-o-recycle-second-choice", "wax-o-recycle-scraps", "wax-o-melt-recovered-wax"}},
  tech{name = "wax-o-workshop-science", count = 60, packs = RG, prerequisites = {"wax-o-curing"}, recipes = pack_recipes},
})
