-- Magneta's world (docs/MAGNETA.md): the planet, its ground and lakes, its ores
-- and lodestones. Required first by prototypes/magneta.lua.
--
-- A planet with an outsized magnetic field: a permanent green and violet
-- aurora, dunes of black magnetite sand, dark red hematite plateaus, basalt
-- organs, and lakes of ferrofluid. No water, coal, oil, wood or enemies.
-- Graphics: tools/make_magneta_world.py (tiles, colour grading, cutting) and
-- tools/render_magneta_world.py (icons, lodestones, planet, ores, decoratives).
local resource_autoplace = require("resource-autoplace")
local lib = require("prototypes.lib")
local G = lib.G
local T = G .. "terrain/magneta/"

local function extend_once(prototype)
  if not (data.raw[prototype.type] and data.raw[prototype.type][prototype.name]) then data:extend({prototype}) end
end

---------------------------------------------------------------- groups

-- the same group prototypes/magneta.lua declares (whichever comes first)
extend_once{type = "item-group", name = "magneta", order = "c-magneta", icon = lib.icon("magneta-compass"), icon_size = 64}
extend_once{type = "item-subgroup", name = "magneta-raw", group = "magneta", order = "m0"}
extend_once{type = "item-subgroup", name = "magneta-tiles", group = "tiles", order = "z-magneta"}

---------------------------------------------------------------- raw materials

lib.simple_item("magneta-magnetite", "magneta-raw", "a[magnetite]", {stack_size = 50})
lib.simple_item("magneta-monazite", "magneta-raw", "b[monazite]", {stack_size = 50})
lib.simple_item("magneta-mica", "magneta-raw", "c[mica]", {stack_size = 100})
lib.simple_fluid("magneta-ferrofluid", "magneta-raw", "d[ferrofluid]", {0.05, 0.045, 0.09}, {0.42, 0.32, 0.85},
                 {default_temperature = 15, max_temperature = 15})

---------------------------------------------------------------- ground and lakes

-- The lakes are water tiles for the engine (shores, offshore pumps), so they
-- join the list the ground transitions look for before those are copied.
if water_tile_type_names then
  table.insert(water_tile_type_names, "magneta-ferrofluid-lake")
  table.insert(water_tile_type_names, "magneta-ferrofluid-deep")
end

--- Replaces every string `from` by `to` inside a (copied) prototype table.
local function swap_files(node, from, to)
  for key, value in pairs(node) do
    if type(value) == "table" then
      swap_files(value, from, to)
    elseif value == from then
      node[key] = to
    end
  end
end

local fulgora_sand = data.raw.tile["fulgoran-sand"]
local sand = data.raw.tile["sand-1"]

local function ground_tile(name, order, map_color, probability, layer, sounds)
  local tile = table.deepcopy(fulgora_sand)
  tile.name = name
  tile.order = "z[magneta]-" .. order
  tile.subgroup = "magneta-tiles"
  tile.factoriopedia_alternative = nil
  tile.sprite_usage_surface = nil
  tile.map_color = map_color
  tile.layer = layer
  tile.autoplace = {probability_expression = probability}
  -- one seamless picture of 32 x 28 tiles (see tools/make_graphics.py)
  tile.variants.material_background = {picture = T .. name .. ".png", count = 1, line_length = 1, scale = 0.5}
  tile.variants.material_texture_width_in_tiles = 32
  tile.variants.material_texture_height_in_tiles = 28
  -- Nauvis sand shores, recoloured to wet black sand
  tile.transitions = table.deepcopy(sand.transitions)
  tile.transitions_between_transitions = table.deepcopy(sand.transitions_between_transitions)
  swap_files(tile.transitions, "__base__/graphics/terrain/water-transitions/sand.png", T .. "magneta-shore.png")
  swap_files(tile.transitions_between_transitions, "__base__/graphics/terrain/water-transitions/sand-transition.png",
             T .. "magneta-shore-transition.png")
  tile.walking_sound = table.deepcopy((sounds or sand).walking_sound)
  tile.driving_sound = table.deepcopy((sounds or sand).driving_sound)
  tile.vehicle_friction_modifier = 1.3
  return tile
end

-- The lakes: copies of Fulgora's deep oil (its shader gives the black mirror),
-- re-coloured, with water's collision (nothing walks or builds on them) and
-- the ferrofluid an offshore pump draws.
local oil_effect = table.deepcopy(data.raw["tile-effect"]["oil-deep"])
oil_effect.name = "magneta-ferrofluid"
swap_files(oil_effect, "__space-age__/graphics/terrain/oilGradient.png", T .. "magneta-ferrofluid-gradient.png")
oil_effect.water.foam_color = {110, 70, 200}
oil_effect.water.foam_color_multiplier = 0.15
oil_effect.water.specular_lightness = {2.2, 2.4, 3.2}

local water_mask = table.deepcopy(data.raw.tile["water"].collision_mask)

local function lake_tile(name, order, layer, probability, map_color, effect_color, secondary)
  local tile = table.deepcopy(data.raw.tile["oil-ocean-deep"])
  tile.name = name
  tile.order = "z[magneta]-" .. order
  tile.subgroup = "magneta-tiles"
  tile.factoriopedia_alternative = nil
  tile.sprite_usage_surface = nil
  tile.collision_mask = table.deepcopy(water_mask)
  tile.fluid = "magneta-ferrofluid"
  tile.effect = "magneta-ferrofluid"
  tile.effect_color = effect_color
  tile.effect_color_secondary = secondary
  tile.map_color = map_color
  tile.layer = layer
  tile.layer_group = "water"
  tile.default_cover_tile = "landfill"
  tile.autoplace = {probability_expression = probability}
  swap_files(tile.variants, "__space-age__/graphics/terrain/oil-ocean-deep.png", T .. name .. ".png")
  swap_files(tile.transitions, "__space-age__/graphics/terrain/water-transitions/fulgora-oil-sand.png",
             T .. "magneta-ferrofluid-shore.png")
  return tile
end

data:extend({
  oil_effect,
  -- plateaus of hematite: wide patches away from the landing site
  {
    type = "noise-expression",
    name = "magneta_plateaus",
    expression = "multioctave_noise{x = x, y = y, persistence = 0.55, seed0 = map_seed, seed1 = 8801, octaves = 4,\z
                                    input_scale = 1/110} - 0.25 + min(0, distance - 45) / 80",
  },
  -- basalt organs: smaller fields, often next to the plateaus
  {
    type = "noise-expression",
    name = "magneta_basalt",
    expression = "multioctave_noise{x = x, y = y, persistence = 0.6, seed0 = map_seed, seed1 = 8802, octaves = 3,\z
                                    input_scale = 1/55} - 0.35 + magneta_plateaus * 0.25",
  },
  -- lake shores (for monazite sand and the first lodestones)
  {
    type = "noise-expression",
    name = "magneta_shore",
    expression = "clamp(1 - abs(elevation - 1.5) / 3.5, 0, 1)",
  },
  -- black magnetite sand: the dunes, everywhere else
  ground_tile("magneta-black-sand", "a", {40, 38, 48}, "0.5 + noise_layer_noise(81) * 0.4", 5),
  ground_tile("magneta-basalt", "b", {56, 57, 66}, "magneta_basalt * 3", 7, data.raw.tile["volcanic-ash-soil"]),
  ground_tile("magneta-hematite-rock", "c", {96, 32, 24}, "magneta_plateaus * 3", 9, data.raw.tile["volcanic-cracks"]),
  lake_tile("magneta-ferrofluid-lake", "d", 3, "water_base(0, 100)", {22, 20, 38}, {120, 105, 205}, {44, 38, 80}),
  lake_tile("magneta-ferrofluid-deep", "e", 2, "water_base(-2, 200)", {12, 11, 24}, {82, 70, 160}, {28, 24, 52}),
})

---------------------------------------------------------------- ores

local function ore(name, base, params)
  resource_autoplace.initialize_patch_set(name, true)
  local resource = table.deepcopy(data.raw.resource[base])
  resource.name = name
  resource.icon = lib.icon(name)
  resource.icon_size = 64
  resource.icons = nil
  resource.map_color = params.map_color
  resource.mining_visualisation_tint = params.tint
  resource.minable = {mining_particle = params.particle or "stone-particle", mining_time = 1, result = name}
  resource.factoriopedia_simulation = nil
  resource.stages.sheet.filename = G .. "entity/" .. name .. "/" .. name .. ".png"
  resource.autoplace = resource_autoplace.resource_autoplace_settings{
    name = name,
    order = params.order,
    base_density = params.density,
    base_spots_per_km2 = params.spots,
    has_starting_area_placement = true,
    regular_rq_factor_multiplier = 1,
    starting_rq_factor_multiplier = params.starting or 1.2,
  }
  data:extend({
    resource,
    {
      type = "autoplace-control",
      name = name,
      localised_name = {"", "[entity=" .. name .. "] ", {"entity-name." .. name}},
      richness = true,
      order = "a-magneta-" .. params.order,
      category = "resource",
    },
  })
  return resource
end

-- magnetite: the black iron ore of Magneta; its facets glint in the aurora at night
local magnetite = ore("magneta-magnetite", "iron-ore",
                      {map_color = {0.30, 0.32, 0.42}, tint = {0.55, 0.58, 0.75}, order = "a", density = 10, spots = 3.2,
                       starting = 1.5, particle = "iron-ore-particle"})
magnetite.stages_effect = {sheet = {
  filename = G .. "entity/magneta-magnetite/magneta-magnetite-glow.png",
  priority = "extra-high", width = 128, height = 128, frame_count = 8, variation_count = 8, scale = 0.5,
  blend_mode = "additive", flags = {"light"},
}}
magnetite.effect_animation_period = 6
magnetite.effect_animation_period_deviation = 2
magnetite.effect_darkness_multiplier = 3
magnetite.min_effect_alpha = 0.1
magnetite.max_effect_alpha = 0.35

-- monazite: honey-brown sand of rare earths, mostly on the lake shores
local monazite = ore("magneta-monazite", "copper-ore",
                     {map_color = {0.78, 0.48, 0.20}, tint = {0.95, 0.65, 0.35}, order = "b", density = 6, spots = 2,
                      starting = 0.8, particle = "copper-ore-particle"})
monazite.autoplace.probability_expression = "(" .. monazite.autoplace.probability_expression
                                            .. ") * max(magneta_shore, distance < 150)"

-- mica: silvery books of sheets, the slow insulator
ore("magneta-mica", "stone", {map_color = {0.72, 0.68, 0.58}, tint = {0.85, 0.82, 0.72}, order = "c", density = 6,
                              spots = 2.5, starting = 1.0})

---------------------------------------------------------------- lodestones

-- Natural magnets, iron filings bristling on their crowns. Mined by hand:
-- magnetite and mica, and the very first spark of Magneta (magneta-first-spark).
local pictures = {}
for i = 1, 4 do
  local name = "magneta-lodestone-" .. i
  table.insert(pictures, {layers = {
    lib.layer(name, "", nil, "magneta-lodestone"),
    lib.layer(name, "-shadow", {draw_as_shadow = true}, "magneta-lodestone"),
  }})
end

local huge_rock = data.raw["simple-entity"]["huge-rock"]
data:extend({
  {
    type = "autoplace-control",
    name = "magneta-lodestone",
    localised_name = {"", "[entity=magneta-lodestone] ", {"entity-name.magneta-lodestone"}},
    richness = false,
    order = "b-magneta-a",
    category = "terrain",
  },
  {
    type = "simple-entity",
    name = "magneta-lodestone",
    icon = lib.icon("magneta-lodestone"),
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid"},
    subgroup = "grass",
    order = "z[magneta]-a",
    collision_box = {{-0.7, -0.55}, {0.7, 0.55}},
    selection_box = {{-1.0, -1.1}, {1.0, 0.8}},
    map_color = {0.36, 0.30, 0.34},
    count_as_rock_for_filtered_deconstruction = true,
    minable = {
      mining_particle = "stone-particle",
      mining_time = 1.5,
      results = {
        {type = "item", name = "magneta-magnetite", amount_min = 12, amount_max = 20},
        {type = "item", name = "magneta-mica", amount_min = 3, amount_max = 6},
      },
    },
    max_health = 500,
    resistances = huge_rock and table.deepcopy(huge_rock.resistances) or nil,
    render_layer = "object",
    pictures = pictures,
    mined_sound = huge_rock and table.deepcopy(huge_rock.mined_sound) or nil,
    impact_category = "stone",
    dying_trigger_effect = huge_rock and table.deepcopy(huge_rock.dying_trigger_effect) or nil,
    autoplace = {
      control = "magneta-lodestone",
      order = "a[magneta-lodestone]",
      -- scattered over the sand and the shores, a ring of them around the landing site
      probability_expression = "0.0035 + 0.004 * magneta_shore + 0.03 * (distance > 10) * (distance < 45)\z
                                * (multioctave_noise{x = x, y = y, persistence = 0.5, seed0 = map_seed, seed1 = 8803,\z
                                                     octaves = 2, input_scale = 1/12} > 0.4)",
    },
  },
})

---------------------------------------------------------------- decoratives

-- Rendered by tools/render_magneta_world.py (job decor), cut by
-- tools/make_magneta_world.py: 8 variations each, shadows baked in. Like every
-- decorative they never block building; the lakes refuse them (water's mask).
local specs = require("prototypes.sprites_magneta_world")
local pebble_rock = data.raw["optimized-decorative"]["small-sand-rock"]
local walking = pebble_rock and pebble_rock.walking_sound and table.deepcopy(pebble_rock.walking_sound) or nil

--- Patchy noise for one decorative (about -1..1, blobs `scale` tiles wide).
local function patches(seed, scale)
  return "multioctave_noise{x = x, y = y, persistence = 0.6, seed0 = map_seed, seed1 = " .. seed
         .. ", octaves = 3, input_scale = 1/" .. scale .. "}"
end

local function decorative(name, order, layer, tiles, probability, box)
  local pictures = {}
  for i = 1, 8 do
    local key = string.format("%s-%02d", name, i)
    local spec = specs[key]
    if spec then
      table.insert(pictures, {filename = G .. "decorative/" .. name .. "/" .. key .. ".png", priority = "extra-high",
                              width = spec.width, height = spec.height, shift = spec.shift, scale = 0.5})
    end
  end
  return {
    type = "optimized-decorative",
    name = name,
    localised_name = {"decorative-name." .. name},
    order = "z[magneta]-" .. order,
    collision_box = box or {{-0.3, -0.3}, {0.3, 0.3}},
    render_layer = layer,
    walking_sound = walking,
    autoplace = {order = "z[magneta]-" .. order, probability_expression = probability, tile_restriction = tiles},
    pictures = pictures,
  }
end

data:extend({
  -- iron filings standing in tufts and arches over buried bits of magnetite
  decorative("magneta-iron-filings", "a", "decorative", {"magneta-black-sand", "magneta-basalt"},
             "clamp(0.05 * " .. patches(8811, 14) .. " - 0.005, 0, 0.035)", {{-0.5, -0.5}, {0.5, 0.5}}),
  -- glossy black pebbles, in loose patches over the dunes
  decorative("magneta-magnetite-pebbles", "b", "decorative", {"magneta-black-sand"},
             "clamp(0.12 * " .. patches(8812, 9) .. " - 0.02, 0, 0.08)"),
  -- the basalt organs crumble: shards over the columns and just around them
  decorative("magneta-basalt-shards", "c", "decorative", {"magneta-basalt", "magneta-black-sand"},
             "clamp((magneta_basalt + 0.1) * 0.4, 0, 0.12) * (0.6 + 0.4 * " .. patches(8813, 7) .. ")"),
  -- a few short columns standing up out of the field
  decorative("magneta-basalt-columns", "d", "object", {"magneta-basalt"},
             "clamp(magneta_basalt * 0.06, 0, 0.03) * (" .. patches(8814, 6) .. " > 0)", {{-0.4, -0.4}, {0.4, 0.4}}),
  -- flakes of mica glittering on the plateaus and the sand
  decorative("magneta-mica-flakes", "e", "decorative", {"magneta-hematite-rock", "magneta-black-sand"},
             "clamp(0.08 * " .. patches(8815, 11) .. " - 0.015, 0, 0.045)"),
  -- little pools of ferrofluid bristling with spikes, near the lake shores
  decorative("magneta-ferrofluid-puddle", "f", "decorative", {"magneta-black-sand"},
             "0.025 * clamp((magneta_shore - 0.6) * 2.5, 0, 1) * (" .. patches(8816, 8) .. " > -0.1)",
             {{-0.5, -0.5}, {0.5, 0.5}}),
  -- broken bits of lodestone, their own filings on their crowns
  decorative("magneta-lodestone-chips", "g", "object", {"magneta-black-sand"},
             "0.004 + 0.008 * magneta_shore"),
  -- dark red rubble over the hematite plateaus
  decorative("magneta-hematite-rubble", "h", "decorative", {"magneta-hematite-rock"},
             "clamp(0.06 + 0.08 * " .. patches(8817, 8) .. ", 0, 0.12)"),
})

---------------------------------------------------------------- the planet

local nauvis = data.raw.planet.nauvis
local fulgora = data.raw.planet.fulgora
local aquilo = data.raw.planet.aquilo

local planet = table.deepcopy(nauvis)
planet.name = "magneta"
planet.icon = G .. "planets/magneta.png"
planet.icon_size = 64
planet.icons = nil
planet.starmap_icon = G .. "planets/starmap-magneta.png"
planet.starmap_icon_size = 512
planet.starmap_icons = nil
-- Out past Nauvis, alone in the gap between Gleba, Aquilo and Fulgora: Wax-O
-- sits on the other side of Nauvis' orbit.
planet.distance = 23
planet.orientation = 0.245
planet.label_orientation = 0.2
planet.magnitude = 0.95
planet.order = "a[nauvis]-c[magneta]"
planet.map_seed_offset = 8800
planet.surface_properties = {
  ["day-night-cycle"] = 16 * 60 * 60, -- 16 minutes: the aurora brightens through a long night
  ["solar-power"] = 30,                -- a pale, far sun
  pressure = 900,
  gravity = 12,
}
if data.raw["surface-property"]["magnetic-field"] then
  planet.surface_properties["magnetic-field"] = 300 -- Fulgora has 99
end
planet.solar_power_in_space = 120
planet.pollutant_type = nil

-- The light: aurora-tinted colour grading (day = a bright aurora, dim and
-- cool; night = deep green and violet), a green-violet haze drifting over the
-- ground, and Fulgora's large-scale tint so the black ground is not flat.
planet.surface_render_parameters = {
  day_night_cycle_color_lookup = {
    {0.00, T .. "magneta-lut-day.png"},
    {0.20, T .. "magneta-lut-day.png"},
    {0.35, T .. "magneta-lut-dusk.png"},
    {0.45, T .. "magneta-lut-night.png"},
    {0.55, T .. "magneta-lut-night.png"},
    {0.65, T .. "magneta-lut-dusk.png"},
    {0.80, T .. "magneta-lut-day.png"},
  },
  fog = {
    shape_noise_texture = {filename = "__core__/graphics/clouds-noise.png", color_channels = 3, size = 2048},
    detail_noise_texture = {filename = "__core__/graphics/clouds-detail-noise.png", color_channels = 1, size = 2048},
    color1 = {0.30, 1.0, 0.60},
    color2 = {0.62, 0.38, 1.0},
    tick_factor = 0.000004,
  },
  terrain_tint_effect = fulgora and fulgora.surface_render_parameters
                        and table.deepcopy(fulgora.surface_render_parameters.terrain_tint_effect) or nil,
  shadow_opacity = 0.6,
}
if aquilo and aquilo.persistent_ambient_sounds then
  planet.persistent_ambient_sounds = table.deepcopy(aquilo.persistent_ambient_sounds)
  -- the crackle of the storms far away
  if fulgora and fulgora.persistent_ambient_sounds and fulgora.persistent_ambient_sounds.semi_persistent then
    planet.persistent_ambient_sounds.semi_persistent = {table.deepcopy(fulgora.persistent_ambient_sounds.semi_persistent[1])}
    planet.persistent_ambient_sounds.semi_persistent[1].delay_mean_seconds = 45
  end
end

-- Map: Nauvis' landforms (its lakes become ferrofluid), Magneta's ground,
-- ores, lodestones and decoratives. No trees or cliffs.
local map = planet.map_gen_settings
map.cliff_settings = nil
map.territory_settings = nil
map.autoplace_controls = {
  ["water"] = {},
  ["copper-ore"] = {},
  ["magneta-magnetite"] = {},
  ["magneta-monazite"] = {},
  ["magneta-mica"] = {},
  ["magneta-lodestone"] = {},
}
map.autoplace_settings = {
  tile = {settings = {
    ["magneta-black-sand"] = {},
    ["magneta-basalt"] = {},
    ["magneta-hematite-rock"] = {},
    ["magneta-ferrofluid-lake"] = {},
    ["magneta-ferrofluid-deep"] = {},
  }},
  decorative = {settings = {
    ["magneta-iron-filings"] = {},
    ["magneta-magnetite-pebbles"] = {},
    ["magneta-basalt-shards"] = {},
    ["magneta-basalt-columns"] = {},
    ["magneta-mica-flakes"] = {},
    ["magneta-ferrofluid-puddle"] = {},
    ["magneta-lodestone-chips"] = {},
    ["magneta-hematite-rubble"] = {},
  }},
  entity = {settings = {
    ["copper-ore"] = {},
    ["magneta-magnetite"] = {},
    ["magneta-monazite"] = {},
    ["magneta-mica"] = {},
    ["magneta-lodestone"] = {},
  }},
}

-- With Duo Stars, its early recipes need tin, lead and quartz: Magneta has
-- them too, as Wax-O does.
if mods["duo-stars"] then
  for _, name in pairs({"duo-stars-tin-ore", "duo-stars-lead-ore", "duo-stars-quartz"}) do
    if data.raw.resource[name] then
      map.autoplace_controls[name] = {}
      map.autoplace_settings.entity.settings[name] = {}
    end
  end
end

data:extend({
  planet,
  {
    type = "space-connection",
    name = "nauvis-magneta",
    subgroup = "planet-connections",
    from = "nauvis",
    to = "magneta",
    order = "a-magneta",
    length = 12000,
    asteroid_spawn_definitions = table.deepcopy(data.raw["space-connection"]["nauvis-gleba"].asteroid_spawn_definitions),
  },
})
