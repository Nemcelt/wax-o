-- Magneta enemies: the filing crawlers (rampants de limaille), swarms of
-- living iron filings that hold together along field lines. The small
-- `magneta-filing-crawler` comes first, the big `magneta-filing-colossus`
-- later in the game (evolution); both hatch from `magneta-filing-nest`, a
-- bristling heap around a lodestone shard, far from the landing site.
-- Their raids on powered machines are scripted (scripts/magneta_enemies.lua):
-- the nests absorb no pollution, so nothing attacks before the script says so.
-- Graphics: tools/make_magneta_enemies.py (prototypes/sprites_magneta_enemies.lua).
local lib = require("prototypes.lib")
local G = lib.G
local S = lib.sprites

-- ---------------------------------------------------------------- balance

-- Health and armour of the filing enemies. Physical armour (flat decrease,
-- then percent) is what decides how many bullets they take, so it is tuned
-- with the health. Shots to kill at zero research, firearm (5) / piercing (8):
--   crawler   ~6 / 4    (vanilla small biter 3 / 2, medium 84 / 21)
--   colossus  ~93 / 47    (vanilla medium biter 84 / 21). Act I only has
--             firearm rounds: its armour must stay well under their 5 damage,
--             and its healing under what one gun does (27 a second).
--   nest      ~104 / 52 (a quarter less than the vanilla biter spawner)
-- Damage is set separately in each creature (not part of this table).
local BALANCE = {
  crawler = {health = 20, healing = 0.01, physical = {decrease = 1, percent = 10}},
  colossus = {health = 250, healing = 0.01, physical = {decrease = 2, percent = 10}},
  nest = {health = 280, healing = 0.03, physical = {decrease = 2, percent = 10}},
}

local function physical(kind)
  local armour = BALANCE[kind].physical
  return {type = "physical", decrease = armour.decrease, percent = armour.percent}
end

local hit_effects
do
  local ok, module = pcall(require, "__base__.prototypes.entity.hit-effects")
  if ok and type(module) == "table" then hit_effects = module end
end

local function metal_clatter(volume)
  local variations = {}
  for i = 1, 6 do
    table.insert(variations, {filename = "__base__/sound/car-metal-impact-" .. i .. ".ogg", volume = volume})
  end
  return {variations = variations, aggregation = {max_count = 3, remove = true, count_already_playing = true}}
end

-- ---------------------------------------------------------------- sprites

--- RotatedAnimation of one creature animation (color + shadow), or nil before rendering.
local function creature_animation(name, animation)
  local model = S[name]
  if not (model and model[animation] and model[animation].color) then return nil end
  local layers = {}
  for _, pass in pairs({"color", "shadow"}) do
    local spec = model[animation][pass]
    if spec then
      local base = G .. "entity/" .. name .. "/" .. animation .. (pass == "shadow" and "-shadow" or "")
      local filenames = {}
      for i = 1, spec.files or 1 do table.insert(filenames, base .. "-" .. i .. ".png") end
      table.insert(layers, {
        filenames = filenames,
        lines_per_file = spec.lines_per_file or spec.direction_count,
        width = spec.width,
        height = spec.height,
        frame_count = spec.frame_count,
        line_length = spec.line_length,
        direction_count = spec.direction_count,
        shift = spec.shift,
        scale = 0.5,
        usage = "enemy",
        draw_as_shadow = pass == "shadow" or nil,
      })
    end
  end
  return {layers = layers}
end

local function static_layers(name)
  local spec = S[name]
  if not spec then return nil end
  local folder = "magneta-filing-nest"
  local layers = {
    lib.layer(name, "", nil, folder),
    lib.layer(name, "-shadow", {draw_as_shadow = true}, folder),
  }
  if spec.glow then
    table.insert(layers, lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}, folder))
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
  unit.subgroup = "enemies"
  unit.order = "z[magneta]-" .. params.order
  unit.factoriopedia_simulation = nil
  unit.flags = {"placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable"} -- no air to breathe
  unit.max_health = params.health
  unit.healing_per_tick = params.healing
  unit.resistances = params.resistances
  unit.collision_box = params.collision_box
  unit.selection_box = params.selection_box
  unit.movement_speed = params.speed
  unit.distance_per_frame = params.distance_per_frame
  unit.vision_distance = params.vision
  unit.attack_parameters.range = params.range
  unit.attack_parameters.cooldown = params.cooldown
  unit.attack_parameters.sound = nil
  set_melee_damage(unit.attack_parameters, params.damage)
  -- Magneta has no pollution and its nests absorb none: raids are scripted
  unit.absorptions_to_join_attack = {}
  unit.buildable_entities = {"magneta-filing-nest"}
  unit.impact_category = "metal"
  unit.damaged_trigger_effect = hit_effects and hit_effects.entity() or nil
  unit.corpse = name .. "-corpse"
  unit.dying_explosion = nil
  unit.dying_sound = metal_clatter(params.sound_volume)
  unit.working_sound = nil
  unit.walking_sound = nil
  unit.running_sound_animation_positions = nil
  unit.water_reflection = nil
  unit.alternative_attacking_frame_sequence = nil
  local run = creature_animation(name, "run")
  if run then
    unit.run_animation = run
    unit.attack_parameters.animation = creature_animation(name, "attack") or run
  end

  local corpse = {
    type = "corpse",
    name = name .. "-corpse",
    icon = lib.icon(name),
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-off-grid", "not-on-map"},
    hidden_in_factoriopedia = true,
    subgroup = "corpses",
    order = "c[corpse]-z[magneta]-" .. params.order,
    selection_box = params.selection_box,
    selectable_in_game = false,
    dying_speed = 1 / 30,
    time_before_removed = params.corpse_time,
    final_render_layer = "lower-object-above-shadow",
    animation = creature_animation(name, "die"),
  }
  return unit, corpse
end

-- Iron filings: bullets ring off them, fire hardly bothers them, a strong
-- current scatters the field that holds them together.
local crawler, crawler_corpse = creature{
  name = "magneta-filing-crawler", order = "a", health = BALANCE.crawler.health, healing = BALANCE.crawler.healing,
  speed = 0.19, distance_per_frame = 0.09, vision = 30, range = 0.6, cooldown = 35, damage = 12,
  collision_box = {{-0.2, -0.2}, {0.2, 0.2}}, selection_box = {{-0.5, -0.6}, {0.5, 0.4}},
  resistances = {
    physical("crawler"),
    {type = "fire", percent = 50},
    {type = "explosion", percent = 10},
    {type = "electric", percent = -30},
  },
  sound_volume = 0.35, corpse_time = 10 * 60 * 60,
}
local colossus, colossus_corpse = creature{
  name = "magneta-filing-colossus", order = "b", health = BALANCE.colossus.health, healing = BALANCE.colossus.healing,
  speed = 0.13, distance_per_frame = 0.16, vision = 36, range = 1.4, cooldown = 50, damage = 40,
  collision_box = {{-0.6, -0.6}, {0.6, 0.6}}, selection_box = {{-1.1, -1.4}, {1.1, 0.9}},
  resistances = {
    physical("colossus"),
    {type = "fire", percent = 60},
    {type = "explosion", decrease = 5, percent = 20},
    {type = "laser", percent = 10},
    {type = "electric", percent = -20},
  },
  sound_volume = 0.6, corpse_time = 15 * 60 * 60,
}

-- ---------------------------------------------------------------- the nest

local nest = table.deepcopy(data.raw["unit-spawner"]["biter-spawner"])
nest.name = "magneta-filing-nest"
nest.icon = lib.icon("magneta-filing-nest")
nest.icon_size = 64
nest.icons = nil
nest.order = "z[magneta]-c"
nest.factoriopedia_simulation = nil
nest.max_health = BALANCE.nest.health
nest.healing_per_tick = BALANCE.nest.healing
nest.resistances = {
  physical("nest"),
  {type = "fire", percent = 60},
  {type = "explosion", decrease = 5},
  {type = "electric", percent = -20},
}
nest.collision_box = {{-1.4, -1.4}, {1.4, 1.4}}
nest.selection_box = {{-1.7, -1.9}, {1.7, 1.6}}
nest.map_generator_bounding_box = {{-3, -3}, {3, 3}}
nest.impact_category = "metal"
nest.damaged_trigger_effect = hit_effects and hit_effects.entity() or nil
-- no pollution-driven attacks: raids are scripted (scripts/magneta_enemies.lua)
nest.absorptions_per_second = {pollution = {absolute = 0, proportional = 0}}
nest.result_units = {
  {"magneta-filing-crawler", {{0.0, 1.0}, {0.6, 1.0}, {1.0, 0.5}}},
  {"magneta-filing-colossus", {{0.45, 0.0}, {0.7, 0.3}, {1.0, 0.5}}},
}
nest.max_count_of_owned_units = 8
nest.max_friends_around_to_spawn = 6
nest.spawning_cooldown = {540, 200}
nest.spawn_decoration = nil
nest.captured_spawner_entity = nil -- Space Age: no captive filing nest
nest.spawn_decorations_on_expansion = false
nest.water_reflection = nil
nest.working_sound = nil
nest.dying_sound = metal_clatter(0.7)
nest.dying_explosion = nil
nest.corpse = "magneta-filing-nest-remains"
local look = static_layers("magneta-filing-nest")
if look then nest.graphics_set = {animations = {look}} end

-- Far from the landing site (beyond 220 tiles, denser further out), in
-- clusters, on the dunes. Tuned by its own control in the map settings.
nest.autoplace = {
  control = "magneta-filing-nest",
  order = "b[enemy]-z[magneta-filing-nest]",
  force = "enemy",
  probability_expression = "magneta_filing_nests",
  richness_expression = 1,
}

local remains = {
  type = "corpse",
  name = "magneta-filing-nest-remains",
  icon = lib.icon("magneta-filing-nest"),
  icon_size = 64,
  flags = {"placeable-neutral", "placeable-off-grid", "not-on-map"},
  hidden_in_factoriopedia = true,
  subgroup = "corpses",
  order = "c[corpse]-z[magneta]-c",
  collision_box = {{-1.4, -1.4}, {1.4, 1.4}},
  selection_box = {{-1.4, -1.4}, {1.4, 1.4}},
  selectable_in_game = false,
  time_before_removed = 15 * 60 * 60,
  final_render_layer = "lower-object-above-shadow",
  animation = static_layers("magneta-filing-nest-remains"),
}

data:extend({
  {
    type = "autoplace-control",
    name = "magneta-filing-nest",
    localised_name = {"", "[entity=magneta-filing-nest] ", {"autoplace-control-names.magneta-filing-nest"}},
    category = "enemy",
    order = "c-z-magneta",
    richness = false,
    can_be_disabled = true,
    related_to_fight_achievements = true,
  },
  {
    type = "noise-expression",
    name = "magneta_filing_nests",
    -- clusters grow with the control's size, appear more often with its
    -- frequency; none within 220 tiles of the start
    expression = "(var('control:magneta-filing-nest:size') > 0)\z
                  * clamp((distance - 220) / 300, 0, 1) * (0.6 + 0.4 * clamp(distance / 1500, 0, 1))\z
                  * 0.02 * var('control:magneta-filing-nest:frequency')\z
                  * (multioctave_noise{x = x, y = y, persistence = 0.5, seed0 = map_seed, seed1 = 8851, octaves = 3,\z
                                       input_scale = 1/48} > 0.62 - 0.12 * min(2, var('control:magneta-filing-nest:size')))",
  },
  crawler, crawler_corpse, colossus, colossus_corpse, nest, remains,
})

-- ---------------------------------------------------------------- Magneta's map

local planet = data.raw.planet["magneta"]
if planet and planet.map_gen_settings then
  local map = planet.map_gen_settings
  map.autoplace_controls = map.autoplace_controls or {}
  map.autoplace_controls["magneta-filing-nest"] = {}
  map.autoplace_settings = map.autoplace_settings or {}
  map.autoplace_settings.entity = map.autoplace_settings.entity or {settings = {}}
  map.autoplace_settings.entity.settings = map.autoplace_settings.entity.settings or {}
  map.autoplace_settings.entity.settings["magneta-filing-nest"] = {}
end
