require("prototypes.magneta_world")
-- Magneta module: the magnetic twin of Wax-O (docs/MAGNETA.md).
-- Magneta has no fuel, no organics and no wax: everything runs on electricity
-- from the planet's own field.
--   Energy: the field coil, a generator with no fuel whose output follows the
--     magnetic storms (scripts/magneta.lua drives it).
--   Smelting: magnetite and copper in the induction furnace (iron plates, with
--     a little ferrite powder on the side).
--   Windings: mica tape, insulated wire (copper cable wrapped in mica tape: the
--     slow local substitute for cotton thread), coils.
--   Magnets: ferrite powder pressed and magnetised; compasses; later monazite
--     -> rare earth oxide -> neodymium magnets.
--   Parts: electromagnets, electric motors, mica capacitors, thermostats.
--   Ferrofluid, pumped from the lakes: magnetite fines back, sealed motors.
--   Science: the compass pack (red + compass pack, like Wax-O's red + candle pack).
-- Graphics: building sprites from prototypes/sprites_magneta_buildings.lua when
-- present, a vanilla picture otherwise, so the module loads either way.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local N, E, S, W = defines.direction.north, defines.direction.east, defines.direction.south, defines.direction.west

local MAGNETA_LIGHT = {0.62, 0.45, 1.0}  -- violet arcs of the aurora

---------------------------------------------------------------- groups and categories

local function extend_once(prototype)
  if not (data.raw[prototype.type] and data.raw[prototype.type][prototype.name]) then data:extend({prototype}) end
end

extend_once{type = "item-group", name = "magneta", order = "c-magneta", icon = lib.icon("magneta-compass"), icon_size = 64}
for i, subgroup in ipairs({"magneta-metallurgy", "magneta-windings", "magneta-magnets", "magneta-parts",
                           "magneta-science", "magneta-machines"}) do
  extend_once{type = "item-subgroup", name = subgroup, group = "magneta", order = "m" .. i}
end
extend_once{type = "item-subgroup", name = "magneta-energy", group = "magneta", order = "m8"}
for _, category in pairs({"magneta-induction-smelting", "magneta-separating", "magneta-winding",
                          "magneta-magnetizing", "magneta-ferrofluid-processing"}) do
  extend_once{type = "recipe-category", name = category}
end

---------------------------------------------------------------- items

local raw = lib.simple_item
raw("magneta-ferrite-powder", "magneta-metallurgy", "a[ferrite-powder]", {stack_size = 200})
raw("magneta-rare-earth-oxide", "magneta-metallurgy", "b[rare-earth-oxide]")
raw("magneta-mica-tape", "magneta-windings", "a[mica-tape]", {stack_size = 200})
raw("magneta-insulated-wire", "magneta-windings", "b[insulated-wire]", {stack_size = 200})
raw("magneta-coil", "magneta-windings", "c[coil]")
raw("magneta-ferrite-magnet", "magneta-magnets", "a[ferrite]")
raw("magneta-neodymium-magnet", "magneta-magnets", "b[neodymium]")
raw("magneta-compass", "magneta-magnets", "c[compass]", {stack_size = 50})
raw("magneta-electromagnet", "magneta-parts", "a[electromagnet]")
raw("magneta-electric-motor", "magneta-parts", "b[motor]", {stack_size = 50})
raw("magneta-capacitor", "magneta-parts", "c[capacitor]", {stack_size = 200})
raw("magneta-thermostat", "magneta-parts", "d[thermostat]")

-- the compass pack: Magneta's take on green, a magnetised needle on a pivot
local base_pack = data.raw.item["automation-science-pack"] or (data.raw.tool and data.raw.tool["automation-science-pack"])
local pack = table.deepcopy(base_pack)
pack.name = "magneta-compass-pack"
pack.icon = lib.icon("magneta-compass-pack")
pack.icon_size = 64
pack.icons = nil
pack.pictures = nil
pack.subgroup = "science-pack"
pack.order = "b[logistic-science-pack]-y[magneta-compass]"
pack.localised_name = nil
pack.localised_description = nil
data:extend({pack})
for _, lab in pairs(data.raw.lab) do
  local accepts, has = false, false
  for _, input in pairs(lab.inputs or {}) do
    if input == "automation-science-pack" then accepts = true end
    if input == "magneta-compass-pack" then has = true end
  end
  if accepts and not has then table.insert(lab.inputs, "magneta-compass-pack") end
end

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

--- Picture of a Magneta building: the rendered sprites when
--- prototypes/sprites_magneta_buildings.lua has them, else a vanilla picture.
---   fallback: {kind = "assembler"|"furnace"|"solar", source = <vanilla name>, scale = <factor>}
local function rendered(name)
  return lib.sprites[name] ~= nil
end

-- Rendered look of each building (tools/make_magneta_buildings.py): moving =
-- the colour layer is a 16-frame sheet; glow_anim = the glow is a sheet.
local LOOKS = {
  ["magneta-induction-furnace"] = {glow_anim = true, speed = 0.4, light = {{0.05, -1.4}, {1, 0.5, 0.15}}},
  ["magneta-magnetizer"] = {glow_anim = true, speed = 0.5, light = {{0.77, -1.5}, {0.62, 0.22, 1}}},
  ["magneta-magnetic-separator"] = {moving = true, glow_anim = true, speed = 0.5, light = {{0, -1.0}, {0.22, 1, 0.55}}},
  ["magneta-coil-winder"] = {moving = true, glow_anim = true, speed = 1, light = {{0, -0.8}, {1, 0.8, 0.6}}},
  ["magneta-ferrofluid-basin"] = {moving = true, glow_anim = true, speed = 0.25, light = {{0, -0.8}, {0.62, 0.22, 1}}},
}
local FRAMES = 16

local function sheet(key, folder, extra)
  local spec = lib.sprites[key]
  local e = {frame_count = spec.frame_count, line_length = spec.line_length, animation_speed = 0.5}
  for k, v in pairs(extra or {}) do e[k] = v end
  return lib.layer(key, "", e, folder)
end

local function machine_graphics(name, fallback)
  if rendered(name) then
    local look = LOOKS[name] or {light = {{0, -1}, MAGNETA_LIGHT}}
    local moving = look.moving and lib.sprites[name .. "-animation"]
    local glow_anim = look.glow_anim and lib.sprites[name .. "-glow-animation"]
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
        light = {intensity = 0.6, size = 9, shift = look.light[1], color = look.light[2]},
      }},
    }
  end
  local source = fallback.furnace and data.raw.furnace[fallback.source] or data.raw["assembling-machine"][fallback.source]
  local set = table.deepcopy(source.graphics_set)
  if fallback.scale and fallback.scale ~= 1 then rescale(set, fallback.scale) end
  return set
end

-- The field coil: static body, an aurora curtain and arcs that never stop.
local function field_coil_animation(name)
  if not (rendered(name) and lib.sprites[name .. "-glow-animation"]) then return nil end
  return {layers = {
    lib.layer(name, "", {repeat_count = FRAMES}),
    lib.layer(name, "-shadow", {draw_as_shadow = true, repeat_count = FRAMES}),
    sheet(name .. "-glow-animation", name, {draw_as_glow = true, blend_mode = "additive", animation_speed = 0.4}),
  }}
end

local function picture_layers(name)
  if rendered(name) then
    return {layers = {
      lib.layer(name, ""),
      lib.layer(name, "-shadow", {draw_as_shadow = true}),
      lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
    }}
  end
  return table.deepcopy(data.raw["solar-panel"]["solar-panel"].picture)
end

---------------------------------------------------------------- machines

local assembler = data.raw["assembling-machine"]["assembling-machine-2"]

--- An electric Magneta crafting machine (assembling-machine).
local function machine(params)
  local name = params.name
  local half = params.size / 2
  data:extend({
    {
      type = "assembling-machine",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      flags = {"placeable-neutral", "placeable-player", "player-creation"},
      minable = {mining_time = 0.3, result = name},
      max_health = 150 * params.size,
      corpse = params.size > 2 and "medium-remnants" or "small-remnants",
      dying_explosion = "assembling-machine-1-explosion",
      collision_box = {{-half + 0.3, -half + 0.3}, {half - 0.3, half - 0.3}},
      selection_box = {{-half, -half}, {half, half}},
      icon_draw_specification = {shift = {0, -0.2}},
      crafting_categories = params.categories,
      crafting_speed = params.speed or 1,
      energy_usage = params.energy,
      energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 1}},
      fluid_boxes = params.fluid_boxes,
      fluid_boxes_off_when_no_fluid_recipe = false,
      module_slots = params.modules or 2,
      allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"},
      graphics_set = machine_graphics(name, params.fallback),
      working_sound = table.deepcopy(assembler.working_sound),
      open_sound = table.deepcopy(assembler.open_sound),
      close_sound = table.deepcopy(assembler.close_sound),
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
      stack_size = params.size > 3 and 10 or 20,
    },
  })
end

-- Induction furnace: an alternating field heats the metal from the inside.
-- It is an assembler, so it also takes the vanilla smelting recipes (copper,
-- steel, Duo Stars' tin, lead and glass) and any later two-ingredient recipe.
machine{name = "magneta-induction-furnace", size = 3, order = "b[induction-furnace]", energy = "180kW", speed = 2,
        categories = {"magneta-induction-smelting", "smelting"},
        fallback = {furnace = true, source = "electric-furnace"}}
-- Drum separator, 4x4: a rotating drum with fixed magnets inside picks the
-- magnetic grains out of the sand.
machine{name = "magneta-magnetic-separator", size = 4, order = "c[magnetic-separator]", energy = "250kW",
        categories = {"magneta-separating"}, fallback = {source = "assembling-machine-3", scale = 4 / 3}}
machine{name = "magneta-coil-winder", size = 3, order = "d[coil-winder]", energy = "90kW",
        categories = {"magneta-winding"}, fallback = {source = "assembling-machine-1"}}
-- Magnetizer: a short, strong pulse through a coil aligns the grains of a magnet.
machine{name = "magneta-magnetizer", size = 3, order = "e[magnetizer]", energy = "200kW",
        categories = {"magneta-magnetizing"}, fallback = {source = "assembling-machine-2"}}
-- Ferrofluid basin: ferrofluid in from the north, out to the south (copper stubs).
-- Speed: Duo Stars' tiers multiply it, so tier 2 runs at 2.
machine{name = "magneta-ferrofluid-basin", size = 3, order = "f[ferrofluid-basin]", energy = "150kW", speed = 4 / 3,
        categories = {"magneta-ferrofluid-processing"}, fallback = {source = "chemical-plant"},
        fluid_boxes = {lib.fluid_box(N, "input", {0, -1}), lib.fluid_box(S, "output", {0, 1})}}

-- Field coil: no fuel. Its production is set by scripts/magneta.lua from the
-- magnetic storms (the aurora follows Magneta's day and night, with now and
-- then a great storm), and is zero anywhere but on Magneta. The prototype
-- produces nothing by itself, so a coil never works without the script.
-- `peak` is the output of a great storm (scripts/magneta.lua holds the balance).
local function field_coil(params)
  local name, half = params.name, params.size / 2
  local animation = field_coil_animation(name)
  data:extend({
    {
      type = "electric-energy-interface",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      flags = {"placeable-neutral", "placeable-player", "player-creation"},
      minable = {mining_time = 0.3, result = name},
      max_health = params.health,
      corpse = params.size > 3 and "big-remnants" or "medium-remnants",
      dying_explosion = "solar-panel-explosion",
      collision_box = {{0.3 - half, 0.3 - half}, {half - 0.3, half - 0.3}},
      selection_box = {{-half, -half}, {half, half}},
      gui_mode = "none",
      allow_copy_paste = false,
      energy_source = {
        type = "electric",
        usage_priority = "primary-output",
        buffer_capacity = params.buffer,
        input_flow_limit = "0kW",
        output_flow_limit = params.peak,
        render_no_power_icon = false,
        render_no_network_icon = true,
      },
      energy_production = "0kW",
      energy_usage = "0kW",
      picture = (not animation) and picture_layers(name) or nil,
      animation = animation,
      continuous_animation = true,
      light = {intensity = 0.5, size = params.light, shift = {0, -1.2}, color = {0.62, 0.22, 1}},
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
      stack_size = 20,
    },
  })
end
field_coil{name = "magneta-field-coil", size = 3, health = 400, peak = "600kW", buffer = "12kJ", light = 8,
           order = "a[field-coil]"}
-- Big field coil: four toroids around one lodestone. Four times a field coil
-- at midnight, and steadier at noon. Its recipe and research are in magneta_grid.lua.
field_coil{name = "magneta-big-field-coil", size = 5, health = 1000, peak = "2.4MW", buffer = "48kJ", light = 12,
           order = "a[field-coil]-a[big]"}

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

data:extend({
  -- buildings, from what Magneta has
  recipe{name = "magneta-field-coil", energy_required = 4,
         ingredients = {item("magneta-magnetite", 10), item("copper-plate", 15), item("iron-plate", 10)},
         results = {item("magneta-field-coil", 1)}},
  recipe{name = "magneta-induction-furnace", energy_required = 4,
         ingredients = {item("copper-plate", 20), item("iron-plate", 10), item("magneta-mica", 5)},
         results = {item("magneta-induction-furnace", 1)}},
  recipe{name = "magneta-coil-winder", energy_required = 4,
         ingredients = {item("iron-gear-wheel", 10), item("iron-plate", 10), item("copper-plate", 10)},
         results = {item("magneta-coil-winder", 1)}},
  recipe{name = "magneta-magnetizer", energy_required = 5,
         ingredients = {item("magneta-coil", 5), item("iron-plate", 10), item("iron-gear-wheel", 5)},
         results = {item("magneta-magnetizer", 1)}},
  recipe{name = "magneta-magnetic-separator", energy_required = 8,
         ingredients = {item("magneta-electromagnet", 4), item("magneta-electric-motor", 2), item("iron-plate", 20),
                        item("iron-gear-wheel", 10)},
         results = {item("magneta-magnetic-separator", 1)}},
  recipe{name = "magneta-ferrofluid-basin", energy_required = 6,
         ingredients = {item("iron-plate", 20), item("pipe", 10), item("magneta-coil", 4), item("magneta-thermostat", 2)},
         results = {item("magneta-ferrofluid-basin", 1)}},
  -- no wood on Magneta: small poles with a mica insulator
  recipe{name = "magneta-small-electric-pole", energy_required = 0.5,
         subgroup = "magneta-energy", order = "c[small-electric-pole]",
         ingredients = {item("iron-plate", 1), item("copper-plate", 1), item("magneta-mica", 1)},
         results = {item("small-electric-pole", 2)}},
  -- no belts needed: coils drive the lab's turntable
  recipe{name = "magneta-lab", energy_required = 2,
         subgroup = "magneta-machines", order = "z[lab]",
         ingredients = {item("electronic-circuit", 10), item("iron-gear-wheel", 10), item("magneta-coil", 2)},
         results = {item("lab", 1)}},

  -- induction furnace: magnetite is Fe3O4; the fines that do not melt in are ferrite powder
  recipe{name = "magneta-iron-plate", categories = {"magneta-induction-smelting"}, energy_required = 16,
         subgroup = "magneta-metallurgy", order = "0[iron]", allow_productivity = true,
         ingredients = {item("magneta-magnetite", 5)},
         results = {item("iron-plate", 5), item("magneta-ferrite-powder", 1)}, main_product = "iron-plate"},
  -- roasted and milled magnetite: the slow way to ferrite powder
  recipe{name = "magneta-roast-ferrite", categories = {"magneta-induction-smelting"}, energy_required = 6.4,
         subgroup = "magneta-metallurgy", order = "a[ferrite-powder]-a", allow_productivity = true,
         ingredients = {item("magneta-magnetite", 3)}, results = {item("magneta-ferrite-powder", 2)}},

  -- windings
  recipe{name = "magneta-mica-tape", energy_required = 4,
         ingredients = {item("magneta-mica", 2)}, results = {item("magneta-mica-tape", 1)}},
  -- the local fallback: wrapping cable in mica tape is slow and brittle
  recipe{name = "magneta-insulated-wire", categories = {"magneta-winding"}, energy_required = 4,
         ingredients = {item("copper-cable", 2), item("magneta-mica-tape", 1)}, results = {item("magneta-insulated-wire", 2)}},
  recipe{name = "magneta-coil", categories = {"magneta-winding"}, energy_required = 4,
         ingredients = {item("magneta-insulated-wire", 6), item("iron-plate", 1)}, results = {item("magneta-coil", 1)}},

  -- magnets
  recipe{name = "magneta-ferrite-magnet", categories = {"magneta-magnetizing"}, energy_required = 3,
         ingredients = {item("magneta-ferrite-powder", 4)}, results = {item("magneta-ferrite-magnet", 1)}},
  -- the needle (iron, magnetised), a copper case and a mica window
  recipe{name = "magneta-compass", categories = {"magneta-magnetizing"}, energy_required = 4,
         ingredients = {item("iron-plate", 1), item("copper-plate", 2), item("magneta-mica", 1)},
         results = {item("magneta-compass", 1)}},
  recipe{name = "magneta-compass-pack", energy_required = 6,
         ingredients = {item("magneta-compass", 1), item("inserter", 1)}, results = {item("magneta-compass-pack", 1)}},
  -- Nd2Fe14B: mostly iron, a little neodymium
  recipe{name = "magneta-neodymium-magnet", categories = {"magneta-magnetizing"}, energy_required = 8,
         ingredients = {item("magneta-rare-earth-oxide", 1), item("iron-plate", 3)},
         results = {item("magneta-neodymium-magnet", 1)}},

  -- parts
  recipe{name = "magneta-electromagnet", energy_required = 2,
         ingredients = {item("magneta-coil", 1), item("iron-plate", 2)}, results = {item("magneta-electromagnet", 1)}},
  recipe{name = "magneta-electric-motor", categories = {"magneta-winding"}, energy_required = 8,
         ingredients = {item("magneta-coil", 2), item("magneta-ferrite-magnet", 2), item("iron-gear-wheel", 2),
                        item("iron-plate", 2)},
         results = {item("magneta-electric-motor", 1)}},
  -- silver mica capacitors: copper foil and mica sheets
  recipe{name = "magneta-capacitor", energy_required = 4,
         ingredients = {item("magneta-mica", 2), item("copper-cable", 2)}, results = {item("magneta-capacitor", 1)}},
  -- a bimetal strip (iron and copper) and a small magnet that makes it snap
  recipe{name = "magneta-thermostat", energy_required = 4,
         ingredients = {item("iron-plate", 1), item("copper-plate", 1), item("magneta-ferrite-magnet", 1)},
         results = {item("magneta-thermostat", 1)}},

  -- magnetic separator
  -- the fine magnetic fraction of the black sand is ferrite grade; the rest is mica
  recipe{name = "magneta-sort-black-sand", categories = {"magneta-separating"}, energy_required = 4,
         subgroup = "magneta-metallurgy", order = "a[ferrite-powder]-b",
         ingredients = {item("magneta-magnetite", 10)},
         results = {item("magneta-ferrite-powder", 5), chance("magneta-mica", 1, 0.5)},
         main_product = "magneta-ferrite-powder"},
  -- monazite is weakly magnetic: the drum takes the magnetite out, the concentrate
  -- is cracked into rare earth oxide
  recipe{name = "magneta-separate-monazite", categories = {"magneta-separating"}, energy_required = 6,
         subgroup = "magneta-metallurgy", order = "b[rare-earth-oxide]",
         ingredients = {item("magneta-monazite", 10)},
         results = {item("magneta-rare-earth-oxide", 2), item("magneta-magnetite", 3)},
         main_product = "magneta-rare-earth-oxide"},

  -- ferrofluid basin
  -- a strong field pulls the magnetite nanoparticles out of the carrier fluid
  recipe{name = "magneta-ferrofluid-ferrite", categories = {"magneta-ferrofluid-processing"}, energy_required = 5,
         subgroup = "magneta-metallurgy", order = "a[ferrite-powder]-c",
         ingredients = {fluid("magneta-ferrofluid", 50)}, results = {item("magneta-ferrite-powder", 6)}},
  -- iron without ore: the magnets gather the magnetite, their field melts it.
  -- A little slower than the induction furnace, and no ferrite powder left over.
  -- auto_recycle: iron plates keep the recycling Duo Stars gives them.
  recipe{name = "magneta-ferrofluid-iron-plate", categories = {"magneta-ferrofluid-processing"}, energy_required = 10,
         subgroup = "magneta-metallurgy", order = "0[iron]-b", allow_productivity = true, auto_recycle = false,
         ingredients = {fluid("magneta-ferrofluid", 50)}, results = {item("iron-plate", 5)}},
  -- a ring of ferrofluid held by the magnet seals the shaft and wears nothing
  recipe{name = "magneta-ferrofluid-motor", categories = {"magneta-ferrofluid-processing"}, energy_required = 5,
         subgroup = "magneta-parts", order = "b[motor]-b",
         ingredients = {item("magneta-coil", 2), item("magneta-ferrite-magnet", 2), item("iron-gear-wheel", 1),
                        fluid("magneta-ferrofluid", 10)},
         results = {item("magneta-electric-motor", 1)}},
  -- neodymium: one strong magnet does the work of two ferrite ones
  recipe{name = "magneta-neodymium-motor", categories = {"magneta-winding"}, energy_required = 6,
         subgroup = "magneta-parts", order = "b[motor]-c",
         ingredients = {item("magneta-coil", 2), item("magneta-neodymium-magnet", 1), item("iron-gear-wheel", 1),
                        item("iron-plate", 1)},
         results = {item("magneta-electric-motor", 2)}},
})

-- Recipes named differently from their product keep their own name.
for _, name in pairs({"magneta-small-electric-pole", "magneta-lab", "magneta-iron-plate", "magneta-roast-ferrite",
                      "magneta-sort-black-sand", "magneta-separate-monazite", "magneta-ferrofluid-ferrite",
                      "magneta-ferrofluid-iron-plate",
                      "magneta-ferrofluid-motor", "magneta-neodymium-motor"}) do
  data.raw.recipe[name].localised_name = {"recipe-name." .. name}
end

---------------------------------------------------------------- technologies

local function unlocks(recipes)
  local effects = {}
  for _, name in pairs(recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  return effects
end

--- A trigger technology (as in prototypes/progression.lua).
local function stage(name, trigger, prerequisites, recipes)
  data:extend({{
    type = "technology",
    name = name,
    icon = lib.G .. "technology/" .. name .. ".png",
    icon_size = 256,
    essential = true,
    prerequisites = prerequisites,
    effects = unlocks(recipes),
    research_trigger = trigger,
    order = "a[magneta]-" .. name,
  }})
end

local RED, COMPASS = "automation-science-pack", "magneta-compass-pack"

--- A lab technology with red + compass packs; icon from an item until it has its own picture.
local function tech(name, icon, prerequisites, recipes, count, time, packs)
  local ingredients = {}
  for _, p in pairs(packs or {RED, COMPASS}) do table.insert(ingredients, {p, 1}) end
  data:extend({{
    type = "technology",
    name = name,
    icon = lib.G .. "technology/" .. name .. ".png",
    icon_size = 256,
    prerequisites = prerequisites,
    effects = unlocks(recipes),
    unit = {count = count, time = time, ingredients = ingredients},
    order = "a[magneta]-z-" .. name,
  }})
end

stage("magneta-first-spark", {type = "mine-entity", entities = {"magneta-lodestone"}}, nil,
  {"magneta-field-coil", "magneta-small-electric-pole"})
stage("magneta-induction", {type = "build-entity", entity = "magneta-field-coil"}, {"magneta-first-spark"},
  {"magneta-induction-furnace", "magneta-iron-plate", "magneta-roast-ferrite"})
-- ferrite powder only comes from magnetite: the first plates smelted on Magneta
stage("magneta-winding", {type = "craft-item", item = "magneta-ferrite-powder", count = 10}, {"magneta-induction"},
  {"magneta-coil-winder", "magneta-mica-tape", "magneta-insulated-wire", "magneta-coil"})
stage("magneta-magnetism", {type = "craft-item", item = "magneta-coil", count = 10}, {"magneta-winding"},
  {"magneta-magnetizer", "magneta-ferrite-magnet", "magneta-compass", "magneta-lab"})

tech("magneta-compass-science", "magneta-compass-pack", {RED, "magneta-magnetism"},
  {"magneta-compass-pack"}, 30, 10, {RED})
data.raw.technology["magneta-compass-science"].essential = true
tech("magneta-motors", "magneta-electric-motor", {"magneta-compass-science"},
  {"magneta-electromagnet", "magneta-electric-motor", "magneta-capacitor", "magneta-thermostat"}, 50, 15)
tech("magneta-separation", "magneta-magnetic-separator", {"magneta-motors"},
  {"magneta-magnetic-separator", "magneta-sort-black-sand"}, 75, 15)
tech("magneta-ferrofluid", "magneta-ferrofluid-basin", {"magneta-motors", "steam-power"},
  {"magneta-ferrofluid-basin", "magneta-ferrofluid-ferrite", "magneta-ferrofluid-iron-plate", "magneta-ferrofluid-motor"}, 100, 20)
tech("magneta-rare-earths", "magneta-neodymium-magnet", {"magneta-separation"},
  {"magneta-separate-monazite", "magneta-neodymium-magnet", "magneta-neodymium-motor"}, 150, 30)
