-- Departure module (milestone 7): the wax shuttle that leaves Wax-O for
-- Nauvis, the landing capsule, and Wax-O's enemies: Asian hornets from their
-- nests in the plains, and night moths drawn to light (scripts/departure.lua).
-- Recipes use the other modules' products when they exist, core ones otherwise.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local G = lib.G
local S = lib.sprites

local function has_item(name) return data.raw.item[name] or (data.raw.tool and data.raw.tool[name]) end

-- ---------------------------------------------------------------- sprites

local function static_layers(name)
  if not S[name] then return {layers = {}} end
  return {layers = {
    lib.layer(name, ""),
    lib.layer(name, "-shadow", {draw_as_shadow = true}),
    lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
  }}
end

--- RotatedAnimation of one creature animation (color + shadow), or nil before rendering.
local function creature_animation(name, animation, extra)
  local model = S[name]
  if not (model and model[animation] and model[animation].color) then return nil end
  local layers = {}
  for _, pass in pairs({"color", "shadow"}) do
    local spec = model[animation][pass]
    if spec then
      local layer = {
        filename = G .. "entity/" .. name .. "/" .. animation .. (pass == "shadow" and "-shadow" or "") .. ".png",
        width = spec.width,
        height = spec.height,
        frame_count = spec.frame_count,
        line_length = spec.line_length,
        direction_count = spec.direction_count,
        shift = spec.shift,
        scale = 0.5,
        usage = "enemy",
        draw_as_shadow = pass == "shadow" or nil,
      }
      for key, value in pairs(extra or {}) do layer[key] = value end
      table.insert(layers, layer)
    end
  end
  return {layers = layers}
end

local function set_melee_damage(attack, amount)
  local function walk(node)
    if type(node) ~= "table" then return end
    if node.type == "damage" and node.damage then node.damage.amount = amount end
    for _, child in pairs(node) do walk(child) end
  end
  walk(attack.ammo_type)
end

-- ---------------------------------------------------------------- creatures

local function creature(params)
  local name = params.name
  local unit = table.deepcopy(data.raw.unit["small-biter"])
  unit.name = name
  unit.icon = lib.icon(name)
  unit.icon_size = 64
  unit.icons = nil
  unit.order = "z[wax-o]-" .. params.order
  unit.factoriopedia_simulation = nil
  unit.max_health = params.health
  unit.healing_per_tick = 0.01
  unit.resistances = params.resistances or {}
  unit.collision_box = {{-0.15, -0.15}, {0.15, 0.15}}
  unit.selection_box = {{-0.4, -1.2}, {0.4, -0.2}}
  unit.movement_speed = params.speed
  unit.distance_per_frame = params.distance_per_frame
  unit.vision_distance = params.vision
  unit.attack_parameters.range = params.range or 0.6
  unit.attack_parameters.cooldown = params.cooldown
  unit.attack_parameters.sound = nil
  set_melee_damage(unit.attack_parameters, params.damage)
  unit.absorptions_to_join_attack = params.absorptions
  unit.buildable_entities = params.buildable
  unit.corpse = name .. "-corpse"
  unit.dying_explosion = nil
  unit.working_sound = nil
  unit.walking_sound = nil
  unit.running_sound_animation_positions = nil
  unit.water_reflection = nil
  unit.alternative_attacking_frame_sequence = nil
  local fly = creature_animation(name, "fly")
  if fly then
    unit.run_animation = fly
    unit.attack_parameters.animation = creature_animation(name, "attack") or fly
  end

  local corpse = table.deepcopy(data.raw.corpse["small-biter-corpse"])
  corpse.name = name .. "-corpse"
  corpse.icon = lib.icon(name)
  corpse.icon_size = 64
  corpse.icons = nil
  local die = creature_animation(name, "die")
  if die then
    corpse.animation = die
    corpse.decay_animation = nil
    corpse.direction_shuffle = nil -- the biter's shuffle names 16 directions; ours have 8
    corpse.use_decay_layer = false
  end
  corpse.time_before_removed = params.corpse_time or 60 * 60
  corpse.ground_patch = nil -- no biter blood under a hornet or a moth
  return unit, corpse
end

local hornet, hornet_corpse = creature{
  name = "wax-o-hornet", order = "a", health = 40, speed = 0.32, distance_per_frame = 0.12, vision = 30,
  cooldown = 30, damage = 9, absorptions = {pollution = 6}, buildable = {"wax-o-hornet-nest"},
  resistances = {{type = "physical", decrease = 1, percent = 10}},
}
local moth, moth_corpse = creature{
  name = "wax-o-moth", order = "b", health = 12, speed = 0.16, distance_per_frame = 0.08, vision = 40,
  cooldown = 60, damage = 3, absorptions = {pollution = 1000}, buildable = {}, corpse_time = 20 * 60,
  resistances = {{type = "fire", percent = -50}},
}

-- ---------------------------------------------------------------- hornet nest

local nest = table.deepcopy(data.raw["unit-spawner"]["biter-spawner"])
nest.captured_spawner_entity = nil -- Space Age links biter spawners to its captive spawner
nest.name = "wax-o-hornet-nest"
nest.icon = lib.icon("wax-o-hornet-nest")
nest.icon_size = 64
nest.icons = nil
nest.order = "z[wax-o]-c"
nest.factoriopedia_simulation = nil
nest.max_health = 300
nest.collision_box = {{-1.2, -1.2}, {1.2, 1.2}}
nest.selection_box = {{-1.5, -2.5}, {1.5, 1.5}}
nest.map_generator_bounding_box = {{-2.5, -2.5}, {2.5, 2.5}}
nest.result_units = {{"wax-o-hornet", {{0.0, 1.0}, {1.0, 1.0}}}}
nest.max_count_of_owned_units = 6
nest.max_friends_around_to_spawn = 4
nest.spawning_cooldown = {600, 240}
nest.spawn_decoration = nil
nest.spawn_decorations_on_expansion = false
if S["wax-o-hornet-nest"] then
  local look = static_layers("wax-o-hornet-nest")
  nest.graphics_set = {animations = {look}}
end
-- Asian hornets nest in the plains and prairies, away from the landing site.
-- Their own map control: with the game's "enemy-base", which Nauvis uses too,
-- the nests also grew on Nauvis.
data:extend({{
  type = "autoplace-control",
  name = "wax-o-hornet-nest",
  localised_name = {"", "[entity=wax-o-hornet-nest] ", {"autoplace-control-names.wax-o-hornet-nest"}},
  category = "enemy",
  order = "c-z-wax-o",
  richness = false,
  can_be_disabled = true,
  related_to_fight_achievements = true,
}})
nest.autoplace = {
  control = "wax-o-hornet-nest",
  order = "b[enemy]-z[wax-o-hornet-nest]",
  force = "enemy",
  probability_expression = "0.005 * (distance > 200) * (wax_o_plains > 0.1) * var('control:wax-o-hornet-nest:frequency')",
  richness_expression = 1,
}

-- ---------------------------------------------------------------- shuttle

local wooden_chest = data.raw.container["wooden-chest"]
local silo = {
  type = "container",
  name = "wax-o-shuttle-silo",
  icon = lib.icon("wax-o-shuttle-silo"),
  icon_size = 64,
  flags = {"placeable-player", "player-creation"},
  minable = {mining_time = 2, result = "wax-o-shuttle-silo"},
  max_health = 1500,
  corpse = "big-remnants",
  dying_explosion = "massive-explosion",
  collision_box = {{-2.2, -2.2}, {2.2, 2.2}},
  selection_box = {{-2.5, -2.5}, {2.5, 2.5}},
  inventory_size = 80,
  inventory_type = "normal",
  -- the shuttle only flies from Wax-O
  surface_conditions = {{property = "pressure", min = 1100, max = 1100}},
  picture = static_layers("wax-o-shuttle-silo"),
  open_sound = table.deepcopy(wooden_chest.open_sound),
  close_sound = table.deepcopy(wooden_chest.close_sound),
  impact_category = "metal-large",
}
local capsule = {
  type = "container",
  name = "wax-o-shuttle-capsule",
  icon = lib.icon("wax-o-shuttle-capsule"),
  icon_size = 64,
  flags = {"placeable-neutral", "player-creation"},
  minable = {mining_time = 1, results = {item("steel-plate", 10), item("copper-plate", 10)}},
  max_health = 400,
  corpse = "medium-remnants",
  collision_box = {{-0.8, -0.8}, {0.8, 0.8}},
  selection_box = {{-1, -1}, {1, 1}},
  inventory_size = 80,
  inventory_type = "normal",
  picture = static_layers("wax-o-shuttle-capsule"),
  open_sound = table.deepcopy(wooden_chest.open_sound),
  close_sound = table.deepcopy(wooden_chest.close_sound),
  impact_category = "metal",
  hidden_in_factoriopedia = false,
}

data:extend({hornet, hornet_corpse, moth, moth_corpse, nest, silo, capsule})

lib.simple_item("wax-o-shuttle-silo", "wax-o-machines", "z[shuttle]-a", {place_result = "wax-o-shuttle-silo", stack_size = 1})
lib.simple_item("wax-o-shuttle-hull", "wax-o-machines", "z[shuttle]-b", {stack_size = 20})
lib.simple_item("wax-o-shuttle-fuel", "wax-o-machines", "z[shuttle]-c", {stack_size = 20})
lib.simple_item("wax-o-shuttle-guidance", "wax-o-machines", "z[shuttle]-d", {stack_size = 20})

-- Recipes: coast's coir composite and biodiesel, workshop's science pack,
-- when those modules are present; core materials otherwise.
local hull_ingredients = {item("steel-plate", 15), item("iron-gear-wheel", 10), item("wax-o-sunflower-wax", 4)}
if has_item("wax-o-coir-composite") then
  hull_ingredients = {item("wax-o-coir-composite", 8), item("steel-plate", 10)}
  if has_item("wax-o-carnauba-wax") then table.insert(hull_ingredients, item("wax-o-carnauba-wax", 4)) end
end
local fuel_fluid = data.raw.fluid["wax-o-biodiesel"] and "wax-o-biodiesel" or "wax-o-rapeseed-oil"
local guidance_ingredients = {item("electronic-circuit", 10), item("copper-cable", 20), item("wax-o-rush-wick", 4)}
if has_item("wax-o-workshop-pack") then table.insert(guidance_ingredients, item("wax-o-workshop-pack", 2)) end

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  return params
end

data:extend({
  recipe{name = "wax-o-shuttle-hull", energy_required = 8, ingredients = hull_ingredients, results = {item("wax-o-shuttle-hull", 1)}},
  recipe{name = "wax-o-shuttle-fuel", energy_required = 6, categories = {"crafting-with-fluid"},
         ingredients = {fluid(fuel_fluid, 100), item("iron-plate", 2)}, results = {item("wax-o-shuttle-fuel", 1)}},
  recipe{name = "wax-o-shuttle-guidance", energy_required = 10, ingredients = guidance_ingredients, results = {item("wax-o-shuttle-guidance", 1)}},
  recipe{name = "wax-o-shuttle-silo", energy_required = 30,
         ingredients = {item("wax-o-shuttle-hull", 10), item("wax-o-shuttle-fuel", 10), item("wax-o-shuttle-guidance", 4),
                        item("stone-brick", 50), item("steel-plate", 20), item("wax-o-ozokerite", 50)},
         results = {item("wax-o-shuttle-silo", 1)}},
})

local prerequisites = {"wax-o-hydrogenation"}
for _, tech in pairs({"wax-o-workshop-science", "wax-o-biofuels", "wax-o-coconut"}) do
  if data.raw.technology[tech] then table.insert(prerequisites, tech) end
end
local packs = {{"automation-science-pack", 1}, {"wax-o-candle-pack", 1}}
if has_item("wax-o-workshop-pack") then table.insert(packs, {"wax-o-workshop-pack", 1}) end

data:extend({{
  type = "technology",
  name = "wax-o-shuttle",
  icon = G .. "technology/wax-o-shuttle.png",
  icon_size = 256,
  effects = {
    {type = "unlock-recipe", recipe = "wax-o-shuttle-hull"},
    {type = "unlock-recipe", recipe = "wax-o-shuttle-fuel"},
    {type = "unlock-recipe", recipe = "wax-o-shuttle-guidance"},
    {type = "unlock-recipe", recipe = "wax-o-shuttle-silo"},
    {type = "nothing", effect_description = {"wax-o-departure.shuttle-effect"}},
  },
  prerequisites = prerequisites,
  unit = {count = 100, time = 30, ingredients = packs},
  order = "z[wax-o]-z[shuttle]",
}})

-- ---------------------------------------------------------------- the planet

local planet = data.raw.planet["wax-o"]
if planet then
  local map = planet.map_gen_settings
  map.autoplace_controls["wax-o-hornet-nest"] = {}
  map.autoplace_settings.entity.settings["wax-o-hornet-nest"] = {}
end

-- Back to Wax-O later: the discovery technology of prototypes/world.lua.
