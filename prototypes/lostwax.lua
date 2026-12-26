-- Module "lostwax" (act III, docs/MAGNETA.md "Acte III et clés de Duo Stars"):
-- back on Waxo after Lumen, the candle maker refines petroleum wax and casts
-- titanium with it.
--   * Crude oil comes from Nauvis in barrels. The vacuum column distils it:
--     the waxy distillate gives slack wax (gatsch), the rest leaves as heavy
--     oil (the vacuum residue) and light oil.
--   * The dewaxer works with a solvent chilled well below zero: the wax
--     crystallises and is filtered off the oil. Slack wax gives paraffin; the
--     heavy residue gives petrolatum, and petrolatum, deoiled in turn, gives
--     microcrystalline wax. Light oil is the make-up solvent (naphtha, as in
--     the old refineries).
--   * Foundry wax is the real investment-casting blend: paraffin for the body,
--     microcrystalline for toughness, carnauba for hardness, beeswax for a
--     clean, smooth surface.
--   * The lost-wax foundry: wax injected into dies (patterns), patterns welded
--     on a wax sprue (the tree), the tree dipped and stuccoed coat after coat
--     (ceramic shell), the wax melted out (part of it comes back) and titanium
--     poured into the hot shell under vacuum. The titanium casting is Waxo's
--     key into Duo Stars' tier-5 frame (prototypes/world.lua).
--   * The Chandler pack (Cirière): a carved candle, dipped layer after layer
--     in coloured paraffin, carved while warm, with beeswax for suppleness.
--   * Paraffin also makes two plain candles: a pillar and a container candle.
-- The machines are electric: they run on the power Magneta sends through the
-- Relay. They stand only on Waxo (with Duo Stars' world property).
-- The gate "wax-o-lost-wax-casting" is created in prototypes/world.lua (after
-- this file) and reworked in prototypes/lostwax_updates.lua.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local N, E, W = defines.direction.north, defines.direction.east, defines.direction.west
local box = lib.fluid_box
local sprites = lib.sprites

local function has_item(name)
  return name and (data.raw.item[name] or (data.raw.tool and data.raw.tool[name])) ~= nil
end
local function first_item(names)
  for _, name in pairs(names) do
    if has_item(name) then return name end
  end
end

-- Ingredients from other mods and modules, with a stand-in when missing.
local titanium = first_item({"duo-stars-titanium-plate", "steel-plate"})
local carnauba = first_item({"wax-o-carnauba-wax", "wax-o-sunflower-wax"})
local beeswax = first_item({"wax-o-beeswax", "wax-o-soy-wax"})
local large_wick = first_item({"wax-o-calibrated-wick-large", "wax-o-rush-wick"})
local wick = first_item({"wax-o-calibrated-wick", "wax-o-rush-wick"})
local function category_or(name, fallback)
  return data.raw["recipe-category"][name] and name or fallback
end

data:extend({
  {type = "item-subgroup", name = "wax-o-paraffin", group = "wax-o", order = "f1"},
  {type = "item-subgroup", name = "wax-o-lost-wax", group = "wax-o", order = "f2"},
  {type = "recipe-category", name = "wax-o-vacuum-distillation"},
  {type = "recipe-category", name = "wax-o-dewaxing"},
  {type = "recipe-category", name = "wax-o-lost-wax"},
})

---------------------------------------------------------------- items

local raw = lib.simple_item
raw("wax-o-slack-wax", "wax-o-paraffin", "a[slack-wax]")
raw("wax-o-paraffin", "wax-o-paraffin", "b[paraffin]")
raw("wax-o-petrolatum", "wax-o-paraffin", "c[petrolatum]")
raw("wax-o-microcrystalline-wax", "wax-o-paraffin", "d[microcrystalline]")
raw("wax-o-foundry-wax", "wax-o-lost-wax", "a[foundry-wax]")
raw("wax-o-wax-pattern", "wax-o-lost-wax", "b[pattern]")
raw("wax-o-wax-tree", "wax-o-lost-wax", "c[tree]", {stack_size = 20})
raw("wax-o-ceramic-shell", "wax-o-lost-wax", "d[shell]", {stack_size = 20})
raw("wax-o-titanium-casting", "wax-o-lost-wax", "e[casting]", {stack_size = 50})
raw("wax-o-sculpted-candle", data.raw["item-subgroup"]["wax-o-fine-candles"] and "wax-o-fine-candles" or "wax-o-candles",
    "e[sculpted]", {stack_size = 50})

-- the two paraffin candles reuse the icons of their vegetable cousins
local candle = {stack_size = 50, fuel_categories = {"chemical"}, fuel_value = "4MJ"}
local pillar = table.deepcopy(candle)
pillar.icon = lib.icon("wax-o-rapeseed-pillar-candle")
raw("wax-o-paraffin-pillar-candle", "wax-o-candles", "p[paraffin]-a", pillar)
local container = table.deepcopy(candle)
container.icon = lib.icon("wax-o-soy-jar-candle")
raw("wax-o-paraffin-container-candle", "wax-o-candles", "p[paraffin]-b", container)

-- molten paraffin (the melter), reusing the paraffin icon
lib.simple_fluid("wax-o-molten-paraffin", "wax-o-paraffin", "b[paraffin]-m", {0.93, 0.92, 0.86}, {1.0, 1.0, 0.96},
                 {icon = lib.icon("wax-o-paraffin")})

-- the Chandler pack: a sculpted candle; accepted by every lab that takes red
local base_pack = data.raw.item["automation-science-pack"] or (data.raw.tool and data.raw.tool["automation-science-pack"])
local pack = table.deepcopy(base_pack)
pack.name = "wax-o-chandler-pack"
pack.icon = lib.icon("wax-o-chandler-pack")
pack.icon_size = 64
pack.icons = nil
pack.pictures = nil
pack.order = "b[logistic-science-pack]-z[wax-o-workshop]-b[chandler]"
pack.localised_name = nil
pack.localised_description = nil
data:extend({pack})
for _, lab in pairs(data.raw.lab) do
  local accepts, has = false, false
  for _, input in pairs(lab.inputs or {}) do
    if input == "automation-science-pack" then accepts = true end
    if input == "wax-o-chandler-pack" then has = true end
  end
  if accepts and not has then table.insert(lab.inputs, "wax-o-chandler-pack") end
end

---------------------------------------------------------------- machines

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

local function sheet(key, folder, extra)
  local spec = sprites[key]
  local e = {frame_count = spec.frame_count, line_length = spec.line_length, animation_speed = 0.5}
  for k, v in pairs(extra or {}) do e[k] = v end
  return lib.layer(key, "", e, folder)
end

--- The rendered building when lib.sprites knows it (layers <name>, -shadow,
--- -glow, optional -animation and -glow-animation sheets), else a vanilla
--- picture scaled to the size.
local function machine_graphics(name, look, fallback)
  if sprites[name] then
    local moving = sprites[name .. "-animation"] and name .. "-animation"
    local glow_sheet = sprites[name .. "-glow-animation"] and name .. "-glow-animation"
    local frames = (moving and sprites[moving].frame_count) or (glow_sheet and sprites[glow_sheet].frame_count)
    local speed = look.speed or 0.5
    local base = moving and sheet(moving, name, {animation_speed = speed})
                 or lib.layer(name, "", frames and {repeat_count = frames} or nil)
    local shadow = lib.layer(name, "-shadow", {draw_as_shadow = true, repeat_count = frames})
    local glow = glow_sheet and sheet(glow_sheet, name, {draw_as_glow = true, blend_mode = "additive", animation_speed = speed})
                 or lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive", repeat_count = frames})
    return {
      animation = {layers = {base, shadow}},
      working_visualisations = {{
        fadeout = true,
        effect = look.flicker and "flicker" or nil,
        animation = glow,
        light = {intensity = 0.6, size = look.light_size, shift = look.light[1], color = look.light[2]},
      }},
    }
  end
  for _, candidate in pairs(fallback) do
    local source = data.raw["assembling-machine"][candidate[1]]
    if source then
      local set = table.deepcopy(source.graphics_set)
      if candidate[2] ~= 1 then rescale(set, candidate[2]) end
      return set
    end
  end
end

local assembler = data.raw["assembling-machine"]["assembling-machine-3"] or data.raw["assembling-machine"]["assembling-machine-2"]
local only_on_waxo = mods["duo-stars"] and {{property = "duo-stars-world-wax-o", min = 1}} or nil

--- An electric act III building (assembling-machine).
local function machine(params)
  local name = params.name
  local half = params.size / 2
  local sound_source = params.sound and data.raw["assembling-machine"][params.sound] or assembler
  data:extend({
    {
      type = "assembling-machine",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      flags = {"placeable-neutral", "placeable-player", "player-creation"},
      minable = {mining_time = 0.5, result = name},
      max_health = 200 * params.size,
      corpse = params.size > 3 and "big-remnants" or "medium-remnants",
      dying_explosion = params.size > 3 and "oil-refinery-explosion" or "assembling-machine-3-explosion",
      collision_box = {{-half + 0.3, -half + 0.3}, {half - 0.3, half - 0.3}},
      selection_box = {{-half, -half}, {half, half}},
      icon_draw_specification = {shift = {0, -0.3}, scale = params.size > 3 and 1.5 or 1},
      crafting_categories = params.categories,
      crafting_speed = params.speed or 1,
      energy_usage = params.energy,
      energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = params.pollution or 2}},
      fluid_boxes = params.fluid_boxes,
      fluid_boxes_off_when_no_fluid_recipe = false,
      module_slots = params.modules or 2,
      allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"},
      surface_conditions = only_on_waxo and table.deepcopy(only_on_waxo) or nil,
      graphics_set = machine_graphics(name, params.look, params.fallback),
      working_sound = table.deepcopy(sound_source.working_sound),
      open_sound = table.deepcopy(sound_source.open_sound),
      close_sound = table.deepcopy(sound_source.close_sound),
      impact_category = "metal",
    },
    {
      type = "item",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      subgroup = "wax-o-machines",
      order = params.order,
      place_result = name,
      stack_size = 10,
    },
  })
end

-- Vacuum column, 4x4: crude oil in (west), heavy oil out (east), light oil
-- out (north); the fired heater glows at its foot.
machine{name = "wax-o-vacuum-column", size = 4, order = "x[act-3]-a[vacuum-column]", energy = "400kW", pollution = 6,
        categories = {"wax-o-vacuum-distillation"}, sound = "oil-refinery",
        look = {flicker = true, speed = 0.3, light_size = 10, light = {{-0.45, -2.6}, {1.0, 0.62, 0.30}}},
        fallback = {{"oil-refinery", 0.8}, {"assembling-machine-3", 4 / 3}},
        fluid_boxes = {box(W, "input", {-1.5, 0.5}), box(E, "output", {1.5, 0.5}), box(N, "output", {0.5, -1.5})}}
-- Dewaxer, 3x3: light oil (the solvent) in from the west, heavy oil from the
-- north; chilled, so its light is cold.
machine{name = "wax-o-dewaxer", size = 3, order = "x[act-3]-b[dewaxer]", energy = "200kW",
        categories = {"wax-o-dewaxing"}, sound = "chemical-plant",
        look = {speed = 0.25, light_size = 7, light = {{-0.1, -1.3}, {0.65, 0.82, 1.0}}},
        fallback = {{"chemical-plant", 1}, {"assembling-machine-3", 1}},
        fluid_boxes = {box(W, "input", {-1, -1}), box(W, "input", {-1, 1})}}
-- Lost-wax foundry, 5x5: water for the ceramic slurry from the west; the
-- titanium pour glows white.
machine{name = "wax-o-lost-wax-foundry", size = 5, order = "x[act-3]-c[foundry]", energy = "900kW", pollution = 4,
        categories = {"wax-o-lost-wax"}, sound = "foundry",
        look = {flicker = true, speed = 0.3, light_size = 12, light = {{-0.55, -0.65}, {1.0, 0.55, 0.22}}},
        fallback = {{"foundry", 1}, {"assembling-machine-3", 5 / 3}},
        fluid_boxes = {box(W, "input", {-2, 0})}}

---------------------------------------------------------------- recipes

local function recipe(params)
  params.type = "recipe"
  params.enabled = false
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  return params
end

local blending = category_or("wax-o-blending", "wax-o-lost-wax")
local dipping = category_or("wax-o-dipping", "wax-o-pouring")
local refractory = {item("stone", 10)}
if has_item("duo-stars-quartz") then table.insert(refractory, item("duo-stars-quartz", 2)) else refractory[1].amount = 15 end

local shell_ingredients = {item("wax-o-wax-tree", 1), fluid("water", 100)}
for _, stack in pairs(refractory) do table.insert(shell_ingredients, stack) end

-- 1000 Chandler packs open the inner planets: about 86 barrels of crude (500 each since Duo Stars 0.18.4), 1 rocket from Nauvis
local sculpted_ingredients = {fluid("wax-o-molten-paraffin", 30, {minimum_temperature = 70, maximum_temperature = 90}),
                              item(beeswax, 1), item(large_wick, 1)}
for _, colour in pairs({"rose", "blue"}) do
  if has_item("wax-o-dye-chips-" .. colour) then table.insert(sculpted_ingredients, item("wax-o-dye-chips-" .. colour, 1)) end
end

local container_ingredients = {fluid("wax-o-molten-paraffin", 20, {minimum_temperature = 65, maximum_temperature = 85}),
                               item("wax-o-petrolatum", 1), item(wick, 1)}
if has_item("wax-o-stoneware-pot") then table.insert(container_ingredients, item("wax-o-stoneware-pot", 1)) end

data:extend({
  -- machines
  recipe{name = "wax-o-vacuum-column", energy_required = 10,
         ingredients = {item("steel-plate", 20), item("pipe", 30), item("advanced-circuit", 10), item("stone-brick", 40)},
         results = {item("wax-o-vacuum-column", 1)}},
  recipe{name = "wax-o-dewaxer", energy_required = 8,
         ingredients = {item("steel-plate", 20), item("pipe", 15), item("iron-gear-wheel", 10), item("advanced-circuit", 5)},
         results = {item("wax-o-dewaxer", 1)}},
  recipe{name = "wax-o-lost-wax-foundry", energy_required = 15,
         ingredients = {item("steel-plate", 50), item("stone-brick", 50), item("pipe", 20), item("processing-unit", 10),
                        item(titanium, 20)},
         results = {item("wax-o-lost-wax-foundry", 1)}},

  -- refining: crude oil -> slack wax -> paraffin; residue -> petrolatum -> microcrystalline
  recipe{name = "wax-o-vacuum-distillation", categories = {"wax-o-vacuum-distillation"}, energy_required = 5,
         subgroup = "wax-o-paraffin", order = "a0", icon = lib.icon("wax-o-slack-wax"), icon_size = 64,
         ingredients = {fluid("crude-oil", 100)},
         results = {item("wax-o-slack-wax", 10), fluid("heavy-oil", 30), fluid("light-oil", 30)}},
  recipe{name = "wax-o-deoil-slack-wax", categories = {"wax-o-dewaxing"}, energy_required = 6,
         subgroup = "wax-o-paraffin", order = "b0",
         ingredients = {item("wax-o-slack-wax", 10), fluid("light-oil", 10)}, results = {item("wax-o-paraffin", 7)}},
  recipe{name = "wax-o-residue-dewaxing", categories = {"wax-o-dewaxing"}, energy_required = 6,
         subgroup = "wax-o-paraffin", order = "c0",
         ingredients = {fluid("light-oil", 10), fluid("heavy-oil", 40)}, results = {item("wax-o-petrolatum", 4)}},
  recipe{name = "wax-o-deoil-petrolatum", categories = {"wax-o-dewaxing"}, energy_required = 8,
         subgroup = "wax-o-paraffin", order = "d0",
         ingredients = {item("wax-o-petrolatum", 4), fluid("light-oil", 10)}, results = {item("wax-o-microcrystalline-wax", 3)}},

  -- the investment-casting blend
  recipe{name = "wax-o-foundry-wax", categories = {blending}, energy_required = 6,
         ingredients = {item("wax-o-paraffin", 4), item("wax-o-microcrystalline-wax", 3), item(carnauba, 1), item(beeswax, 1)},
         results = {item("wax-o-foundry-wax", 9)}},

  -- paraffin candles
  recipe{name = "wax-o-melt-paraffin", categories = {"wax-o-melting"}, energy_required = 3.2,
         subgroup = "wax-o-paraffin", order = "b1",
         ingredients = {item("wax-o-paraffin", 4)}, results = {fluid("wax-o-molten-paraffin", 40, {temperature = 85})}},
  recipe{name = "wax-o-paraffin-pillar-candle", categories = {"wax-o-pouring"}, energy_required = 4,
         ingredients = {fluid("wax-o-molten-paraffin", 25, {minimum_temperature = 75, maximum_temperature = 95}),
                        item("wax-o-microcrystalline-wax", 1), item(large_wick, 1)},
         results = {item("wax-o-paraffin-pillar-candle", 1)}},
  recipe{name = "wax-o-paraffin-container-candle", categories = {"wax-o-pouring"}, energy_required = 3,
         ingredients = container_ingredients, results = {item("wax-o-paraffin-container-candle", 1)}},

  -- the Chandler pack
  recipe{name = "wax-o-sculpted-candle", categories = {dipping}, energy_required = 15,
         ingredients = sculpted_ingredients, results = {item("wax-o-sculpted-candle", 1)}},
  recipe{name = "wax-o-chandler-pack", energy_required = 5,
         ingredients = {item("wax-o-sculpted-candle", 1)}, results = {item("wax-o-chandler-pack", 1)}},

  -- lost-wax casting
  recipe{name = "wax-o-wax-pattern", categories = {"wax-o-lost-wax"}, energy_required = 4,
         ingredients = {item("wax-o-foundry-wax", 2)}, results = {item("wax-o-wax-pattern", 2)}},
  recipe{name = "wax-o-wax-tree", categories = {"wax-o-lost-wax"}, energy_required = 8,
         ingredients = {item("wax-o-wax-pattern", 6), item("wax-o-foundry-wax", 1)}, results = {item("wax-o-wax-tree", 1)}},
  recipe{name = "wax-o-ceramic-shell", categories = {"wax-o-lost-wax"}, energy_required = 30,
         ingredients = shell_ingredients, results = {item("wax-o-ceramic-shell", 1)}},
  -- dewax, fire and pour: the wax that melts out is cleaned and comes back for
  -- the next sprues. Prototypes/exchange.lua makes the noble copy with
  -- Magneta's pure titanium and this one four times dearer.
  recipe{name = "wax-o-titanium-casting", categories = {"wax-o-lost-wax"}, energy_required = 30,
         ingredients = {item("wax-o-ceramic-shell", 1), item(titanium, 3)},
         results = {item("wax-o-titanium-casting", 6), item("wax-o-foundry-wax", 2)},
         main_product = "wax-o-titanium-casting"},
})

---------------------------------------------------------------- technologies

local function tech(params)
  local effects = {}
  for _, name in pairs(params.recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  local ingredients = {}
  for _, p in pairs(params.packs) do
    if has_item(p) then table.insert(ingredients, {p, 1}) end
  end
  -- planet-discovery-wax-o is created by prototypes/world.lua, after the modules
  local prerequisites = {}
  for _, p in pairs(params.prerequisites) do
    -- kept even if defined later in this batch; data.lua drops the missing ones
    table.insert(prerequisites, p)
  end
  return {
    type = "technology",
    name = params.name,
    icon = lib.G .. "technology/" .. params.name .. ".png",
    icon_size = 256,
    effects = effects,
    prerequisites = prerequisites,
    unit = {count = params.count, time = params.time or 30, ingredients = ingredients},
    order = "z[wax-o]-y[act-3]-" .. params.order,
  }
end

local red, green, blue, space = "automation-science-pack", "logistic-science-pack", "chemical-science-pack", "space-science-pack"
local WORKSHOP = {red, green, blue, space, "wax-o-workshop-pack"}
local CHANDLER = {red, green, blue, space, "wax-o-chandler-pack"}

data:extend({
  tech{name = "wax-o-paraffin-refining", order = "a", count = 250, packs = WORKSHOP,
       prerequisites = {"planet-discovery-wax-o"},
       recipes = {"wax-o-vacuum-column", "wax-o-vacuum-distillation", "wax-o-dewaxer", "wax-o-deoil-slack-wax"}},
  tech{name = "wax-o-foundry-wax", order = "b", count = 300, packs = WORKSHOP,
       prerequisites = {"wax-o-paraffin-refining", "wax-o-carnauba", "wax-o-beekeeping"},
       recipes = {"wax-o-residue-dewaxing", "wax-o-deoil-petrolatum", "wax-o-foundry-wax"}},
  tech{name = "wax-o-chandler-science", order = "c", count = 300, packs = WORKSHOP,
       prerequisites = {"wax-o-foundry-wax", "wax-o-workshop-science", "wax-o-dipping"},
       recipes = {"wax-o-melt-paraffin", "wax-o-paraffin-pillar-candle", "wax-o-paraffin-container-candle",
                  "wax-o-sculpted-candle", "wax-o-chandler-pack"}},
  tech{name = "wax-o-investment-casting", order = "d", count = 500, packs = CHANDLER,
       prerequisites = {"wax-o-chandler-science"},
       recipes = {"wax-o-lost-wax-foundry", "wax-o-wax-pattern", "wax-o-wax-tree", "wax-o-ceramic-shell",
                  "wax-o-titanium-casting"}},
})
