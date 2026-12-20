-- Magneta, act III: the mastery of the field (docs/MAGNETA.md, "Acte III").
-- Back on Magneta after Lumen, the field does the finest work:
--   Sintering furnace (4x4): NdFeB powder pressed in an aligning field, then
--     sintered under vacuum -> sintered magnets (the real neodymium magnet
--     process); soft ferrite pressed and sintered -> ferrite cores.
--   Levitation melter (5x5): cold-crucible levitation melting. Lumen's titanium
--     floats in the field of a water-cooled, slotted copper crucible and melts
--     without touching it -> pure titanium (the real way to melt reactive metals).
--   Precision inductor: a sintered ferrite core, a winding, and an impregnation
--     (here a mineral mica varnish; prototypes/exchange_updates.lua adds the
--     noble variant with Waxo's microcrystalline wax). The key that goes into
--     Duo Stars' tier-5 control boards.
--   Levitation pack: a levitron, a spinning top floating over a magnet base.
-- Both machines draw megawatts: Magneta must plan its grid (a field coil gives
-- at most 600 kW).
-- The gate magneta-field-mastery (prototypes/world.lua) is reworked in
-- prototypes/magneta_field_updates.lua.
local lib = require("prototypes.lib")
local item = lib.item

local RED, GREEN, BLUE, SPACE = "automation-science-pack", "logistic-science-pack", "chemical-science-pack",
                                "space-science-pack"
local COMPASS, LEVITATION = "magneta-compass-pack", "magneta-levitation-pack"

local function exists(name)
  return data.raw.item[name] ~= nil or (data.raw.tool and data.raw.tool[name] ~= nil)
end
--- The first of the given items that exists (Duo Stars and Magneta are required,
--- but a missing item never breaks the load).
local function first(...)
  for _, name in ipairs({...}) do
    if exists(name) then return name end
  end
  return "iron-plate"
end
local TITANIUM = first("duo-stars-titanium-plate", "steel-plate")

---------------------------------------------------------------- categories

for _, category in pairs({"magneta-sintering", "magneta-levitation-melting"}) do
  if not data.raw["recipe-category"][category] then data:extend({{type = "recipe-category", name = category}}) end
end

---------------------------------------------------------------- items

lib.simple_item("magneta-ndfeb-powder", "magneta-magnets", "d[ndfeb-powder]", {stack_size = 200})
lib.simple_item("magneta-sintered-magnet", "magneta-magnets", "e[sintered-magnet]")
-- no icon of its own: the ferrite magnet's (a black sintered ferrite part)
lib.simple_item("magneta-ferrite-core", "magneta-magnets", "f[ferrite-core]", {icon = lib.icon("magneta-ferrite-magnet")})
lib.simple_item("magneta-pure-titanium", "magneta-metallurgy", "c[pure-titanium]")
lib.simple_item("magneta-precision-inductor", "magneta-parts", "e[precision-inductor]", {stack_size = 50})
lib.simple_item("magneta-levitron", "magneta-science", "c[levitron]", {stack_size = 50})

-- the Levitation pack, a science pack like the compass pack
local base_pack = (data.raw.tool and data.raw.tool[RED]) or data.raw.item[RED]
local pack = table.deepcopy(base_pack)
pack.name = LEVITATION
pack.icon = lib.icon(LEVITATION)
pack.icon_size = 64
pack.icons = nil
pack.pictures = nil
pack.subgroup = "science-pack"
pack.order = "b[logistic-science-pack]-z[wax-o-workshop]-c[magneta-levitation]"
pack.localised_name = nil
pack.localised_description = nil
data:extend({pack})

--- Every lab that takes red science takes the Levitation pack (again in
--- data-updates, for labs added by later mods).
local function labs_accept()
  for _, lab in pairs(data.raw.lab) do
    local accepts, has = false, false
    for _, input in pairs(lab.inputs or {}) do
      if input == RED then accepts = true end
      if input == LEVITATION then has = true end
    end
    if accepts and not has then table.insert(lab.inputs, LEVITATION) end
  end
end
labs_accept()

---------------------------------------------------------------- graphics

--- Multiplies every scale and shift of a (copied) sprite definition.
local function rescale(sprite, factor)
  if type(sprite) ~= "table" then return end
  if sprite.filename or sprite.filenames or sprite.stripes then
    sprite.scale = (sprite.scale or 1) * factor
    if sprite.shift then sprite.shift = {sprite.shift[1] * factor, sprite.shift[2] * factor} end
  end
  for key, value in pairs(sprite) do
    if type(value) == "table" and key ~= "shift" then rescale(value, factor) end
  end
end

local FRAMES = 16

local function sheet(key, folder, extra)
  local spec = lib.sprites[key]
  local e = {frame_count = spec.frame_count or FRAMES, line_length = spec.line_length or 8, animation_speed = 0.5}
  for k, v in pairs(extra or {}) do e[k] = v end
  return lib.layer(key, "", e, folder)
end

--- The rendered sprites (prototypes/sprites_magneta_field.lua) when present:
--- body (or its 16-frame `-animation` sheet), shadow, and a glow (or its
--- `-glow-animation` sheet) shown while working; else a vanilla picture.
---   look: {speed, light = {shift, color}}; fallback: {source, furnace, scale}
local function machine_graphics(name, look, fallback)
  if lib.sprites[name] then
    local moving = lib.sprites[name .. "-animation"] ~= nil
    local glow_anim = lib.sprites[name .. "-glow-animation"] ~= nil
    local repeat_count = (moving or glow_anim) and FRAMES or nil
    local base = moving and sheet(name .. "-animation", name, {animation_speed = look.speed})
                 or lib.layer(name, "", repeat_count and {repeat_count = repeat_count} or nil)
    local shadow = lib.layer(name, "-shadow", {draw_as_shadow = true, repeat_count = repeat_count})
    local glow = glow_anim and sheet(name .. "-glow-animation", name,
                                     {draw_as_glow = true, blend_mode = "additive", animation_speed = look.speed})
                 or lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive", repeat_count = repeat_count})
    return {
      animation = {layers = {base, shadow}},
      working_visualisations = {{
        fadeout = true,
        animation = glow,
        light = {intensity = 0.7, size = look.light_size, shift = look.light[1], color = look.light[2]},
      }},
    }
  end
  local source = (fallback.furnace and data.raw.furnace[fallback.source])
                 or data.raw["assembling-machine"][fallback.source]
                 or data.raw.furnace["electric-furnace"]
  local set = table.deepcopy(source.graphics_set)
  local scale = fallback.scale
  if source.name == "electric-furnace" and fallback.source ~= "electric-furnace" then scale = fallback.size / 3 end
  if scale and scale ~= 1 then rescale(set, scale) end
  return set
end

---------------------------------------------------------------- machines

local assembler = data.raw["assembling-machine"]["assembling-machine-3"]
local furnace = data.raw.furnace["electric-furnace"]

local function machine(params)
  local name = params.name
  local half = params.size / 2
  local sounds = params.sounds or assembler
  data:extend({
    {
      type = "assembling-machine",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      flags = {"placeable-neutral", "placeable-player", "player-creation"},
      minable = {mining_time = 0.5, result = name},
      max_health = 200 * params.size,
      corpse = "big-remnants",
      dying_explosion = "assembling-machine-3-explosion",
      collision_box = {{-half + 0.3, -half + 0.3}, {half - 0.3, half - 0.3}},
      selection_box = {{-half, -half}, {half, half}},
      icon_draw_specification = {shift = {0, -0.3}, scale = 1.25},
      crafting_categories = params.categories,
      crafting_speed = params.speed or 1,
      energy_usage = params.energy,
      energy_source = {type = "electric", usage_priority = "secondary-input", drain = params.drain,
                       emissions_per_minute = {pollution = 1}},
      module_slots = 4,
      allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"},
      graphics_set = machine_graphics(name, params.look, params.fallback),
      working_sound = table.deepcopy(sounds.working_sound),
      open_sound = table.deepcopy(sounds.open_sound),
      close_sound = table.deepcopy(sounds.close_sound),
      impact_category = "metal",
    },
    {
      type = "item",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      subgroup = "magneta-machines",
      order = params.order,
      place_result = name,
      stack_size = 10,
    },
  })
end

-- Press with an electromagnet around the die, then a vacuum furnace at ~1080 °C.
machine{name = "magneta-sintering-furnace", size = 4, order = "g[sintering-furnace]", energy = "1.5MW", drain = "50kW",
        categories = {"magneta-sintering"}, sounds = furnace,
        look = {speed = 0.4, light_size = 10, light = {{0, -0.8}, {1, 0.55, 0.2}}},
        fallback = {furnace = true, source = "electric-furnace", scale = 4 / 3, size = 4}}
-- A radio-frequency generator drives the crucible coil: several megawatts.
machine{name = "magneta-levitation-melter", size = 5, order = "h[levitation-melter]", energy = "4MW", drain = "100kW",
        categories = {"magneta-levitation-melting"},
        look = {speed = 0.5, light_size = 12, light = {{0, -1.2}, {0.7, 0.5, 1}}},
        fallback = {source = "foundry", scale = 1, size = 5}}

---------------------------------------------------------------- recipes

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  return params
end

data:extend({
  recipe{name = "magneta-sintering-furnace", energy_required = 10,
         ingredients = {item("steel-plate", 40), item("magneta-electromagnet", 8), item("magneta-electric-motor", 4),
                        item("magneta-induction-furnace", 1), item("advanced-circuit", 10)},
         results = {item("magneta-sintering-furnace", 1)}},
  recipe{name = "magneta-levitation-melter", energy_required = 15,
         ingredients = {item("copper-plate", 100), item("steel-plate", 50), item("magneta-coil", 20),
                        item("magneta-capacitor", 20), item("magneta-electric-motor", 4), item("processing-unit", 10)},
         results = {item("magneta-levitation-melter", 1)}},

  -- Nd2Fe14B (boron is about 1 % of the mass, left out of the recipe): melted
  -- in the induction furnace, strip-cast, cracked with hydrogen and jet-milled
  -- to a few microns
  recipe{name = "magneta-ndfeb-powder", categories = {"magneta-induction-smelting"}, energy_required = 8,
         allow_productivity = true,
         ingredients = {item("magneta-rare-earth-oxide", 1), item("iron-plate", 3)},
         results = {item("magneta-ndfeb-powder", 4)}},
  -- pressed in an aligning field, sintered under vacuum, then magnetised
  recipe{name = "magneta-sintered-magnet", categories = {"magneta-sintering"}, energy_required = 8,
         allow_productivity = true,
         ingredients = {item("magneta-ndfeb-powder", 4)},
         results = {item("magneta-sintered-magnet", 2)}},
  -- soft ferrite: pressed and sintered, never magnetised, its air gap ground true
  recipe{name = "magneta-ferrite-core", categories = {"magneta-sintering"}, energy_required = 4,
         allow_productivity = true,
         ingredients = {item("magneta-ferrite-powder", 4)},
         results = {item("magneta-ferrite-core", 2)}},
  -- cold crucible: what made the titanium dirty (oxygen, a crucible to dissolve) is gone
  recipe{name = "magneta-pure-titanium", categories = {"magneta-levitation-melting"}, energy_required = 8,
         allow_productivity = true,
         ingredients = {item(TITANIUM, 5)},
         results = {item("magneta-pure-titanium", 4)}},
  -- wound on the core, then impregnated under vacuum with a mineral mica varnish:
  -- slow to cure (Waxo's microcrystalline wax does it four times faster)
  recipe{name = "magneta-precision-inductor", categories = {"magneta-winding"}, energy_required = 20,
         ingredients = {item("magneta-ferrite-core", 1), item("magneta-insulated-wire", 8), item("magneta-mica", 2)},
         results = {item("magneta-precision-inductor", 1)}},
  -- a ring of sintered magnets for the base, a titanium top with its own magnet
  recipe{name = "magneta-levitron", energy_required = 6,
         ingredients = {item("magneta-sintered-magnet", 2), item("magneta-pure-titanium", 1)},
         results = {item("magneta-levitron", 1)}},
  recipe{name = LEVITATION, energy_required = 10,
         ingredients = {item("magneta-levitron", 1), item("magneta-capacitor", 2)},
         results = {item(LEVITATION, 1)}},
})

---------------------------------------------------------------- technologies

local function unlocks(recipes)
  local effects = {}
  for _, name in pairs(recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  return effects
end

local function prerequisites(list)
  local result = {}
  for _, name in pairs(list) do
    if data.raw.technology[name] then table.insert(result, name) end
  end
  return result
end

local function packs(levitation)
  local ingredients = {{RED, 1}, {GREEN, 1}, {BLUE, 1}, {SPACE, 1}}
  if exists(COMPASS) then table.insert(ingredients, {COMPASS, 1}) end
  if levitation then table.insert(ingredients, {LEVITATION, 1}) end
  return ingredients
end

local function tech(name, prereqs, recipes, count, levitation)
  data:extend({{
    type = "technology",
    name = name,
    icon = lib.G .. "technology/" .. name .. ".png",
    icon_size = 256,
    essential = levitation or nil,
    prerequisites = prerequisites(prereqs),
    effects = unlocks(recipes),
    unit = {count = count, time = 30, ingredients = packs(levitation)},
    order = "z[magneta]-x-" .. name,
  }})
end

-- planet-discovery-magneta is created by prototypes/world.lua (after the
-- modules): it is added to the first step in magneta_field_updates.lua.
tech("magneta-sintering", {"magneta-rare-earths"},
  {"magneta-sintering-furnace", "magneta-ndfeb-powder", "magneta-sintered-magnet", "magneta-ferrite-core"}, 300)
tech("magneta-levitation-melting", {"magneta-sintering"},
  {"magneta-levitation-melter", "magneta-pure-titanium"}, 400)
tech("magneta-levitation-science", {"magneta-levitation-melting"},
  {"magneta-levitron", LEVITATION}, 400)
tech("magneta-precision-inductors", {"magneta-levitation-science", "magneta-sintering"},
  {"magneta-precision-inductor"}, 500, true)
data.raw.technology["magneta-levitation-science"].essential = true
