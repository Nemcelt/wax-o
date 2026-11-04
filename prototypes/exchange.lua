-- Module "exchange": what Wax-O and Magneta give each other (docs/MAGNETA.md,
-- "Ce que chaque planète donne à l'autre" and "Synchroniser sans bloquer").
-- Loaded after every other module, so it may change any of their prototypes.
--
--   * Wax-O makes no electricity: its biomass boiler and biodiesel generator are
--     gone, and no generator can be placed there (prototypes/exchange_updates.lua).
--     Its electric machines run on the power Magneta sends through the Relay,
--     from the first duo milestone on; before that, Wax-O works with fire
--     (burner melter and pouring line).
--   * Wax-O exports paraffin paper, wax cartridges (phase-change coolant) and wax
--     grease; Magneta gets "noble" recipes with them, faster or cheaper than its
--     own fallbacks (mica, ferrofluid).
--   * Wax-O builds better machines with Magneta parts (motors, ferrite magnets,
--     thermostats, coils); each one keeps a local recipe four times dearer, so a
--     player whose twin is behind is slowed, never stuck.
--   * Three duo milestones (red + candle pack + compass pack): first contact,
--     regular exchange, the great departure. Both planets leave by shuttle, each
--     needing a part only the other one makes.
-- Magneta's prototypes are written in parallel (prototypes/magneta.lua): every
-- use of them is checked, and missing ones are skipped.
local lib = require("prototypes.lib")
local item, fluid = lib.item, lib.fluid
local G = lib.G

local function has_item(name)
  return name and (data.raw.item[name] or (data.raw.tool and data.raw.tool[name])
    or (data.raw.capsule and data.raw.capsule[name])) ~= nil
end
local function has_fluid(name) return data.raw.fluid[name] ~= nil end
local function exists(stack)
  if stack.type == "fluid" then return has_fluid(stack.name) end
  return has_item(stack.name)
end

local red, candle, compass = "automation-science-pack", "wax-o-candle-pack", "magneta-compass-pack"
local metal_can = has_item("duo-stars-tin-plate") and "duo-stars-tin-plate" or "iron-plate"

---------------------------------------------------------------- helpers

local function categories_of(recipe)
  return recipe.categories or {recipe.category or "crafting"}
end

-- A machine can run this recipe somewhere: hand crafting, an assembling machine
-- of that category (with fluid boxes when the recipe uses fluids), or a furnace
-- for single-ingredient recipes.
local function runnable(recipe)
  local ingredients, fluids = 0, 0
  for _, s in pairs(recipe.ingredients or {}) do
    ingredients = ingredients + 1
    if s.type == "fluid" then fluids = fluids + 1 end
  end
  for _, s in pairs(recipe.results or {}) do
    if s.type == "fluid" then fluids = fluids + 1 end
  end
  for _, category in pairs(categories_of(recipe)) do
    if category == "crafting" and fluids == 0 then return true end
    for _, machine in pairs(data.raw["assembling-machine"]) do
      for _, c in pairs(machine.crafting_categories or {}) do
        if c == category and (fluids == 0 or (machine.fluid_boxes and #machine.fluid_boxes > 0)) then return true end
      end
    end
    if ingredients == 1 and fluids == 0 then
      for _, furnace in pairs(data.raw.furnace) do
        for _, c in pairs(furnace.crafting_categories or {}) do
          if c == category then return true end
        end
      end
    end
  end
  return false
end

-- Every ingredient and result exists and some machine can make it.
local function valid(recipe)
  if not recipe then return false end
  for _, list in pairs({recipe.ingredients or {}, recipe.results or {}}) do
    for _, stack in pairs(list) do
      if not exists(stack) then return false end
    end
  end
  for _, category in pairs(categories_of(recipe)) do
    if category ~= "crafting" and not data.raw["recipe-category"][category] then return false end
  end
  return runnable(recipe)
end

local function find_ingredient(recipe, names)
  for index, stack in pairs(recipe.ingredients or {}) do
    for _, name in pairs(names) do
      if stack.name == name then return index, stack end
    end
  end
end

local function scale_results(recipe, factor)
  for _, stack in pairs(recipe.results or {}) do
    if stack.amount then stack.amount = math.max(1, math.floor(stack.amount * factor + 0.5)) end
    if stack.amount_min then stack.amount_min = math.max(1, math.floor(stack.amount_min * factor + 0.5)) end
    if stack.amount_max then stack.amount_max = math.max(1, math.floor(stack.amount_max * factor + 0.5)) end
  end
end

local function unlocking_techs(recipe_name)
  local found = {}
  for _, tech in pairs(data.raw.technology) do
    for _, effect in pairs(tech.effects or {}) do
      if effect.type == "unlock-recipe" and effect.recipe == recipe_name then
        table.insert(found, tech)
        break
      end
    end
  end
  return found
end

local function add_unlock(tech, recipe_name)
  if not (tech and data.raw.recipe[recipe_name]) then return end
  tech.effects = tech.effects or {}
  for _, effect in pairs(tech.effects) do
    if effect.type == "unlock-recipe" and effect.recipe == recipe_name then return end
  end
  table.insert(tech.effects, {type = "unlock-recipe", recipe = recipe_name})
end

local function remove_unlock(tech, recipe_name)
  if not (tech and tech.effects) then return end
  for i = #tech.effects, 1, -1 do
    local effect = tech.effects[i]
    if effect.type == "unlock-recipe" and effect.recipe == recipe_name then table.remove(tech.effects, i) end
  end
end

-- A new recipe unlocked by the same technologies as another one.
local function unlock_like(original, recipe_name)
  for _, tech in pairs(unlocking_techs(original)) do add_unlock(tech, recipe_name) end
end

local function add_prerequisite(tech_name, prerequisite)
  local tech = data.raw.technology[tech_name]
  if not (tech and data.raw.technology[prerequisite]) then return end
  tech.prerequisites = tech.prerequisites or {}
  for _, p in pairs(tech.prerequisites) do if p == prerequisite then return end end
  table.insert(tech.prerequisites, prerequisite)
end

-- Icon of an item (its own icon or its first layer), for overlays.
local function icon_layer(name, scale, shift)
  local proto = data.raw.item[name] or (data.raw.tool and data.raw.tool[name])
  if not proto then return nil end
  local layer
  if proto.icon then
    layer = {icon = proto.icon, icon_size = proto.icon_size or 64}
  elseif proto.icons and proto.icons[1] then
    layer = table.deepcopy(proto.icons[1])
  end
  if layer then
    layer.scale = scale
    layer.shift = shift
  end
  return layer
end

local function recipe(params)
  params.type = "recipe"
  if params.enabled == nil then params.enabled = false end
  if params.results and #params.results > 1 and not params.main_product then params.main_product = params.results[1].name end
  return params
end

---------------------------------------------------------------- 1. no electricity on Wax-O

-- The biomass boiler and the biodiesel generator leave the game: biodiesel
-- stays, as shuttle fuel. (No generator of any kind can be placed on Wax-O:
-- see exchange_updates.lua, which runs once every mod has made its own.)
for _, name in pairs({"wax-o-biomass-boiler", "wax-o-biodiesel-generator"}) do
  for _, tech in pairs(unlocking_techs(name)) do remove_unlock(tech, name) end
  if data.raw.recipe[name] then data.raw.recipe[name].hidden = true end
  if data.raw.item[name] then data.raw.item[name].hidden = true end
  for _, kind in pairs({"boiler", "generator"}) do
    local entity = data.raw[kind][name]
    if entity then
      entity.hidden = true
      entity.hidden_in_factoriopedia = true
    end
  end
end
for _, name in pairs({"wax-o-biofuels", "wax-o-shell-charcoal"}) do
  local tech = data.raw.technology[name]
  if tech then tech.localised_description = {"wax-o-exchange." .. name .. "-description"} end
end

---------------------------------------------------------------- 2. Wax-O's exports

data:extend({{type = "item-subgroup", name = "wax-o-exports", group = "wax-o", order = "e3"}})

lib.simple_item("wax-o-paraffin-paper", "wax-o-exports", "a[paraffin-paper]", {stack_size = 200})
lib.simple_item("wax-o-wax-cartridge", "wax-o-exports", "b[wax-cartridge]", {stack_size = 50})
lib.simple_item("wax-o-wax-grease", "wax-o-exports", "c[wax-grease]", {stack_size = 100})

-- Ozokerite is a natural paraffin: refined, it was sold as ceresin, and it
-- insulated cables and waxed paper before petroleum paraffin.
local hot_ozokerite = {minimum_temperature = 60, maximum_temperature = 85}
local exports = {
  -- straw pulped and pressed into thin sheets, soaked in hot ozokerite:
  -- the dielectric of the old paper capacitors
  recipe{name = "wax-o-paraffin-paper", categories = {"wax-o-pouring"}, energy_required = 3,
         ingredients = {item("wax-o-straw", 4), fluid("wax-o-molten-ozokerite", 10, hot_ozokerite)},
         results = {item("wax-o-paraffin-paper", 4)}},
  -- a sealed can of wax: it soaks up heat while it melts, at a steady
  -- temperature (a phase-change coolant), and sets again once cold
  recipe{name = "wax-o-wax-cartridge", categories = {"wax-o-pouring"}, energy_required = 2,
         ingredients = {item(metal_can, 1), fluid("wax-o-molten-ozokerite", 20, hot_ozokerite)},
         results = {item("wax-o-wax-cartridge", 1)}},
  -- rapeseed oil thickened with wax, in a tin: a soft bearing grease
  recipe{name = "wax-o-wax-grease", categories = {"wax-o-pouring"}, energy_required = 3,
         ingredients = {item(metal_can, 1), fluid("wax-o-molten-ozokerite", 10, hot_ozokerite),
                        fluid("wax-o-rapeseed-oil", 20)},
         results = {item("wax-o-wax-grease", 2)}},
}
data:extend(exports)

---------------------------------------------------------------- 3. Magneta's noble recipes

-- A recipe of Magneta made better with a Wax-O product. `derive` copies
-- Magneta's own recipe when it exists and edits it; `standalone` is used
-- otherwise. Recipes that cannot be made (missing item, category or machine)
-- are skipped.
local noble = {first_contact = {}, exchange = {}}

local function add_noble(stage, made)
  if valid(made) and not data.raw.recipe[made.name] then
    made.enabled = false
    data:extend({made})
    table.insert(noble[stage], made.name)
  end
end

local function derive(base_name, new_name, edit)
  local base = data.raw.recipe[base_name]
  if not base then return nil end
  local copy = table.deepcopy(base)
  copy.name = new_name
  copy.enabled = false
  copy.hidden = nil
  copy.localised_name = nil
  copy.localised_description = nil
  if not edit(copy) then return nil end
  return copy
end

local function first_category(names, default)
  for _, name in pairs(names) do
    if data.raw["recipe-category"][name] then return name end
  end
  return default
end

local winding = first_category({"magneta-winding"}, "crafting")
local mica = {"magneta-mica-tape", "magneta-mica"}

-- Cotton-covered wire: the old way to insulate windings. Quick and cheap next
-- to mica tape.
add_noble("first_contact", derive("magneta-insulated-wire", "magneta-insulated-wire-cotton", function(r)
  local index, stack = find_ingredient(r, mica)
  if not index then return false end
  r.ingredients[index] = item("wax-o-cotton-thread", math.max(1, math.ceil(stack.amount / 2)))
  r.energy_required = (r.energy_required or 0.5) * 0.5
  return true
end) or recipe{name = "magneta-insulated-wire-cotton", categories = {winding}, energy_required = 0.5,
              ingredients = {item("copper-cable", 2), item("wax-o-cotton-thread", 1)},
              results = {item("magneta-insulated-wire", 2)}})

-- Paper capacitors: two metal foils and paraffin paper, rolled up.
add_noble("first_contact", derive("magneta-capacitor", "magneta-capacitor-paraffin-paper", function(r)
  local index, stack = find_ingredient(r, mica)
  if not index then return false end
  r.ingredients[index] = item("wax-o-paraffin-paper", stack.amount)
  scale_results(r, 2)
  return true
end) or recipe{name = "magneta-capacitor-paraffin-paper", categories = {winding}, energy_required = 2,
              ingredients = {item(metal_can, 1), item("wax-o-paraffin-paper", 2), item("copper-cable", 2)},
              results = {item("magneta-capacitor", 2)}})

-- A cooled magnetizer can pulse again sooner: the wax melts instead of the coil
-- overheating, and most cartridges set again and go back.
local cartridge_back = {type = "item", name = "wax-o-wax-cartridge", amount = 1, independent_probability = 0.8,
                        ignored_by_productivity = 1}
local function cooled(r, speed)
  r.ingredients = r.ingredients or {}
  table.insert(r.ingredients, item("wax-o-wax-cartridge", 1))
  r.results = r.results or {}
  local main = r.main_product or (r.results[1] and r.results[1].name)
  table.insert(r.results, table.deepcopy(cartridge_back))
  r.main_product = main
  r.energy_required = (r.energy_required or 1) * speed
  return main ~= nil
end

add_noble("exchange", derive("magneta-ferrite-magnet", "magneta-ferrite-magnet-wax-cooled", function(r)
  return cooled(r, 0.4)
end) or recipe{name = "magneta-ferrite-magnet-wax-cooled", categories = {first_category({"magneta-magnetizing"}, "crafting")},
              energy_required = 2,
              ingredients = {item("magneta-ferrite-powder", 4), item("wax-o-wax-cartridge", 1)},
              results = {item("magneta-ferrite-magnet", 2), table.deepcopy(cartridge_back)},
              main_product = "magneta-ferrite-magnet"})

-- The induction furnace's coil, cooled the same way, can run harder.
do
  local base
  for name, r in pairs(data.raw.recipe) do
    local induction, iron = false, false
    for _, c in pairs(categories_of(r)) do if c == "magneta-induction-smelting" then induction = true end end
    for _, s in pairs(r.results or {}) do if s.name == "iron-plate" then iron = true end end
    if induction and iron and (not base or name < base) then base = name end
  end
  add_noble("exchange", base and derive(base, "magneta-iron-plate-wax-cooled", function(r)
    return cooled(r, 0.5)
  end) or recipe{name = "magneta-iron-plate-wax-cooled", categories = {first_category({"magneta-induction-smelting"}, "smelting")},
                energy_required = 8,
                ingredients = {item("magneta-magnetite", 10), item("wax-o-wax-cartridge", 1)},
                results = {item("iron-plate", 10), table.deepcopy(cartridge_back)},
                main_product = "iron-plate"})
end

-- Greased bearings: fewer motors fail on the test bench.
add_noble("exchange", derive("magneta-electric-motor", "magneta-electric-motor-greased", function(r)
  r.ingredients = r.ingredients or {}
  table.insert(r.ingredients, item("wax-o-wax-grease", 1))
  scale_results(r, 2)
  return true
end) or recipe{name = "magneta-electric-motor-greased", categories = {winding}, energy_required = 4,
              ingredients = {item("magneta-coil", 1), item("magneta-ferrite-magnet", 2), item("iron-plate", 2),
                             item("wax-o-wax-grease", 1)},
              results = {item("magneta-electric-motor", 2)}})

-- The wax-pellet thermostat (as in car engines since the 1930s): wax swells
-- when it melts and pushes a little piston.
add_noble("exchange", recipe{name = "magneta-thermostat-wax-pellet",
  categories = data.raw.recipe["magneta-thermostat"] and categories_of(data.raw.recipe["magneta-thermostat"]) or {"crafting"},
  energy_required = 3,
  ingredients = {item("copper-plate", 4), item("iron-plate", 2), item("wax-o-wax-cartridge", 1)},
  results = {item("magneta-thermostat", 4)}})

-- A real ferrofluid needs a surfactant around each grain of magnetite: oleic
-- acid, and rapeseed oil is full of it. The grease carries it to Magneta.
add_noble("exchange", recipe{name = "magneta-ferrofluid-oleic",
  categories = {first_category({"magneta-ferrofluid-processing"}, "magneta-ferrofluid-processing")},
  energy_required = 4,
  ingredients = {item("magneta-ferrite-powder", 5), item("wax-o-wax-grease", 1)},
  results = {fluid("magneta-ferrofluid", 50)}})

---------------------------------------------------------------- 4. Magneta's parts on Wax-O

-- A machine recipe takes Magneta parts; a local recipe, four times dearer and
-- twice as long, stays for a player whose twin is behind.
local function with_parts(recipe_name, parts)
  local original = data.raw.recipe[recipe_name]
  if not original then return end
  for _, part in pairs(parts) do
    if not has_item(part.name) then return end
  end
  local fallback = table.deepcopy(original)
  fallback.name = recipe_name .. "-local"
  for _, stack in pairs(fallback.ingredients or {}) do stack.amount = stack.amount * require("prototypes.twin_balance").waxo_fallback end
  fallback.energy_required = (original.energy_required or 0.5) * 2
  local product = original.main_product or (original.results and original.results[1] and original.results[1].name)
  fallback.localised_name = {"wax-o-exchange.local-build", {"?", {"entity-name." .. product}, {"item-name." .. product}}}
  fallback.localised_description = {"wax-o-exchange.local-build-description"}
  fallback.order = (data.raw.item[product] and data.raw.item[product].order or "z") .. "-local"
  data:extend({fallback})
  unlock_like(recipe_name, fallback.name)
  for _, part in pairs(parts) do table.insert(original.ingredients, part) end
end

-- the honey house's centrifugal extractor turns on an electric motor
with_parts("wax-o-honey-house", {item("magneta-electric-motor", 2)})
-- a magnet across the seed chute catches stray iron before it breaks the huller
with_parts("wax-o-huller", {item("magneta-ferrite-magnet", 2)})
-- the blending kettle stirs fragrance into the wax with a magnetic stirrer
with_parts("wax-o-blending-kettle", {item("magneta-ferrite-magnet", 2)})
-- Magneta sends Waxo more kinds of parts than it receives: that is where the
-- more experienced player's extra work lies (docs/MAGNETA.md).
-- the dipping carousel turns its frames of wicks through the wax on a motor
with_parts("wax-o-dipping-carousel", {item("magneta-electric-motor", 1)})
-- candles cure best at a steady temperature: the curing cabinet keeps it with a thermostat
with_parts("wax-o-curing-cabinet", {item("magneta-thermostat", 1)})
-- a magnet pulls the steel wick tabs out of the scraps before the wax is melted again
with_parts("wax-o-candle-recycler", {item("magneta-ferrite-magnet", 1)})

-- Electric pumps run on electric motors, not on combustion engines.
do
  local pump = data.raw.recipe["pump"]
  if pump and has_item("magneta-electric-motor") then
    local variant = table.deepcopy(pump)
    variant.name = "wax-o-pump-motor"
    variant.enabled = false
    local index = find_ingredient(variant, {"engine-unit"})
    if index then
      variant.ingredients[index] = item("magneta-electric-motor", 1)
      variant.localised_name = {"recipe-name.wax-o-pump-motor"}
      data:extend({variant})
      unlock_like("pump", "wax-o-pump-motor")
    end
  end
end

-- Two electric machines built from Magneta parts. Their own models
-- (tools/make_twin_machines.py: static body, 16-frame glow sheet); the tinted
-- burner graphics stay as a fallback if the sprites are missing.
local TWIN_FRAMES = 16
local function twin_machine_graphics(name, light)
  local glow_spec = lib.sprites[name .. "-glow-animation"]
  if not (lib.sprites[name] and glow_spec) then return nil end
  local frames = glow_spec.frame_count or TWIN_FRAMES
  return {
    animation = {layers = {
      lib.layer(name, "", {repeat_count = frames}),
      lib.layer(name, "-shadow", {draw_as_shadow = true, repeat_count = frames}),
    }},
    working_visualisations = {{
      fadeout = true,
      animation = lib.layer(name .. "-glow-animation", "", {draw_as_glow = true, blend_mode = "additive",
        frame_count = frames, line_length = glow_spec.line_length, animation_speed = 0.35}, name),
      light = {intensity = 0.55, size = 9, shift = light.shift, color = light.color},
    }},
  }
end

local function electric_variant(params)
  local base = data.raw["assembling-machine"][params.base]
  if not base then return false end
  local machine = table.deepcopy(base)
  machine.name = params.name
  machine.minable = {mining_time = 0.3, result = params.name}
  machine.energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 0.5}}
  machine.energy_usage = params.energy
  machine.crafting_speed = params.speed
  machine.crafting_categories = params.categories
  machine.icon = nil
  local own = twin_machine_graphics(params.name, params.light)
  local icons
  if own then
    icons = {{icon = lib.icon(params.name), icon_size = 64}}
    machine.graphics_set = own
  else
    icons = {{icon = lib.icon(params.base), icon_size = 64, tint = params.tint}}
    local overlay = icon_layer(params.overlay, 0.25, {-8, 8})
    if overlay then table.insert(icons, overlay) end
    local layers = machine.graphics_set and machine.graphics_set.animation and machine.graphics_set.animation.layers
    if layers and layers[1] then layers[1].tint = params.tint end
    for _, visual in pairs(machine.graphics_set and machine.graphics_set.working_visualisations or {}) do
      -- no flame: a steady glow
      visual.effect = nil
      if visual.animation then visual.animation.tint = params.glow end
      if visual.light then visual.light.color = params.glow end
    end
  end
  machine.icons = icons
  base.fast_replaceable_group = params.base
  base.next_upgrade = params.name
  machine.fast_replaceable_group = params.base
  machine.next_upgrade = nil
  local base_item = data.raw.item[params.base]
  data:extend({
    machine,
    {type = "item", name = params.name, icons = table.deepcopy(icons), subgroup = base_item and base_item.subgroup or "wax-o-machines",
     order = (base_item and base_item.order or "z") .. "-b", place_result = params.name, stack_size = 20},
    recipe{name = params.name, energy_required = 4, ingredients = params.ingredients, results = {item(params.name, 1)}},
  })
  return true
end

local exchange_machines = {}
-- Induction melter: the coil heats the metal pan itself, no flame, no smoke;
-- capacitors tune the coil.
if has_item("magneta-coil") and has_item("magneta-capacitor") and electric_variant{
  name = "wax-o-induction-melter", base = "wax-o-melter", energy = "200kW", speed = 2,
  categories = {"wax-o-melting"}, overlay = "magneta-coil",
  tint = {r = 0.80, g = 0.82, b = 1.0, a = 1}, glow = {r = 0.62, g = 0.50, b = 1.0, a = 1},
  light = {shift = {0, -1.3}, color = {1.0, 0.62, 0.30}},
  ingredients = {item("stone-brick", 10), item("steel-plate", 5), item("magneta-coil", 4), item("magneta-capacitor", 2)},
} then table.insert(exchange_machines, "wax-o-induction-melter") end

-- Precision pouring line: a thermostat holds the wax in its pouring window,
-- so the fine candles come out without frosting or sinkholes.
data:extend({{type = "recipe-category", name = "wax-o-precision-pouring"}})
if has_item("magneta-thermostat") and electric_variant{
  name = "wax-o-precision-pouring-line", base = "wax-o-pouring-line", energy = "100kW", speed = 1.5,
  categories = {"wax-o-pouring", "wax-o-precision-pouring"}, overlay = "magneta-thermostat",
  tint = {r = 0.90, g = 0.92, b = 1.0, a = 1}, glow = {r = 1.0, g = 0.85, b = 0.60, a = 1},
  light = {shift = {-0.2, -1.0}, color = {1.0, 0.72, 0.42}},
  ingredients = {item("wax-o-pouring-line", 1), item("magneta-thermostat", 2), item("electronic-circuit", 2)},
} then
  table.insert(exchange_machines, "wax-o-precision-pouring-line")
  -- the fine candles, poured at the right temperature: no second choice
  local fine = {"wax-o-fresh-crackling-candle"}
  for _, colour in pairs({"rose", "blue", "yellow", "green"}) do table.insert(fine, "wax-o-fresh-candle-" .. colour) end
  for _, name in pairs(fine) do
    local original = data.raw.recipe[name]
    if original then
      local precise = table.deepcopy(original)
      precise.name = name .. "-precise"
      precise.categories = {"wax-o-precision-pouring"}
      precise.category = nil
      precise.results = {item(name, 1)}
      precise.main_product = nil
      precise.localised_name = {"wax-o-exchange.precise", {"item-name." .. name}}
      precise.localised_description = {"wax-o-exchange.precise-description"}
      precise.order = (data.raw.item[name] and data.raw.item[name].order or "z") .. "-precise"
      data:extend({precise})
      unlock_like(name, precise.name)
    end
  end
end

---------------------------------------------------------------- 5. duo milestones

local function packs(list)
  local ingredients = {}
  for _, name in pairs(list) do
    if has_item(name) then table.insert(ingredients, {name, 1}) end
  end
  return ingredients
end

local function milestone(params)
  local effects = {}
  for _, name in pairs(params.recipes) do
    if data.raw.recipe[name] then table.insert(effects, {type = "unlock-recipe", recipe = name}) end
  end
  for _, text in pairs(params.notes or {}) do
    table.insert(effects, {type = "nothing", effect_description = {"wax-o-exchange." .. text}})
  end
  local prerequisites = {}
  for _, name in pairs(params.prerequisites) do
    if data.raw.technology[name] then table.insert(prerequisites, name) end
  end
  data:extend({{
    type = "technology",
    name = params.name,
    icon = G .. "technology/" .. (params.icon or params.name) .. ".png",
    icon_size = 256,
    essential = true,
    effects = effects,
    prerequisites = prerequisites,
    unit = {count = params.count, time = params.time, ingredients = packs({red, candle, compass})},
    order = "a[wax-o]-t[twin]-" .. params.order,
  }})
end

local first_contact_recipes = {"wax-o-paraffin-paper"}
for _, name in pairs(noble.first_contact) do table.insert(first_contact_recipes, name) end
milestone{
  -- the twin script checks this name: the Relay starts carrying power
  name = "wax-o-twin-first-contact", order = "a", count = 20, time = 15,
  prerequisites = {"wax-o-candle-science", "magneta-compass-science"},
  recipes = first_contact_recipes, notes = {"first-contact-power"},
}

local exchange_recipes = {"wax-o-wax-cartridge", "wax-o-wax-grease"}
for _, name in pairs(exchange_machines) do table.insert(exchange_recipes, name) end
milestone{
  name = "wax-o-twin-exchange", order = "b", count = 50, time = 20,
  -- the grease needs refined rapeseed oil
  -- the precision pouring line needs Magneta's thermostats
  prerequisites = {"wax-o-twin-first-contact", "wax-o-oil-refining", "magneta-motors"},
  recipes = exchange_recipes,
}
-- Magneta's recipes that use Wax-O's cartridges and grease (small steps: at
-- most ~6 unlocks per technology).
milestone{
  name = "wax-o-twin-noble-recipes", icon = "wax-o-twin-exchange", order = "c", count = 75, time = 20,
  prerequisites = {"wax-o-twin-exchange"},
  recipes = noble.exchange,
}

-- Waxo's fields open early: their electric machines (huller, agricultural
-- tower) run on the Relay's thin starting line (400 kW from Magneta), which
-- first contact widens.

---------------------------------------------------------------- 6. the great departure

-- Both planets launch: the silo stands on Wax-O or Magneta (a hidden surface
-- property instead of Wax-O's pressure).
data:extend({{type = "surface-property", name = "wax-o-twin-launch-site", default_value = 0, hidden = true}})
for _, name in pairs({"wax-o", "magneta"}) do
  local planet = data.raw.planet[name]
  if planet then
    planet.surface_properties = planet.surface_properties or {}
    planet.surface_properties["wax-o-twin-launch-site"] = 1
  end
end
local silo = data.raw.container["wax-o-shuttle-silo"]
if silo then
  silo.surface_conditions = {{property = "wax-o-twin-launch-site", min = 1}}
  silo.localised_description = {"wax-o-exchange.shuttle-silo-description"}
  if data.raw.item["wax-o-shuttle-silo"] then
    data.raw.item["wax-o-shuttle-silo"].localised_description = {"wax-o-exchange.shuttle-silo-description"}
  end
end

-- Wax-O cannot steer without Magneta's compass.
local guidance = data.raw.recipe["wax-o-shuttle-guidance"]
if guidance and has_item("magneta-compass") then
  table.insert(guidance.ingredients, item("magneta-compass", 1))
end

-- Magneta's own shuttle: mica heat shield, its own guidance (gyroscope
-- bearings greased on Wax-O), and Wax-O's fuel, which Magneta cannot make.
local function pick(name, amount, fallback, fallback_amount)
  if has_item(name) then return item(name, amount) end
  return item(fallback, fallback_amount or amount)
end
local departure_recipes = {"wax-o-shuttle-guidance", "wax-o-shuttle-silo"}
if has_item("wax-o-shuttle-silo") and has_item("magneta-compass") then
  local magneta_shuttle = {
    recipe{name = "wax-o-shuttle-hull-magneta", energy_required = 8,
           ingredients = {item("steel-plate", 15), pick("magneta-mica", 10, "stone-brick"), item("copper-plate", 10)},
           results = {item("wax-o-shuttle-hull", 1)}},
    recipe{name = "wax-o-shuttle-guidance-magneta", energy_required = 10,
           ingredients = {item("electronic-circuit", 10), pick("magneta-insulated-wire", 10, "copper-cable", 20),
                          item("magneta-compass", 1), item("wax-o-wax-grease", 2), pick(compass, 2, "electronic-circuit", 5)},
           results = {item("wax-o-shuttle-guidance", 1)}},
    recipe{name = "wax-o-shuttle-silo-magneta", energy_required = 30,
           ingredients = {item("wax-o-shuttle-hull", 10), item("wax-o-shuttle-fuel", 10), item("wax-o-shuttle-guidance", 4),
                          item("steel-plate", 40), pick("magneta-electromagnet", 10, "iron-plate", 40),
                          pick("magneta-neodymium-magnet", 10, "iron-plate", 20)},
           results = {item("wax-o-shuttle-silo", 1)}},
  }
  for _, r in pairs(magneta_shuttle) do
    if valid(r) then
      data:extend({r})
      table.insert(departure_recipes, r.name)
    end
  end
end
-- the guidance and the silo move from Wax-O's shuttle research to the duo milestone
for _, name in pairs({"wax-o-shuttle-guidance", "wax-o-shuttle-silo"}) do
  remove_unlock(data.raw.technology["wax-o-shuttle"], name)
end
-- Magneta's own way to the departure, as Waxo has "wax-o-shuttle": its
-- neodymium launch coils need the rare earths, its gyroscope runs on a
-- ferrofluid bearing. Same pack cost as Waxo's shuttle research.
if data.raw.technology["magneta-rare-earths"] and data.raw.recipe["wax-o-shuttle-hull-magneta"] then
  local hull = "wax-o-shuttle-hull-magneta"
  for i = #departure_recipes, 1, -1 do
    if departure_recipes[i] == hull then table.remove(departure_recipes, i) end
  end
  local prerequisites = {"magneta-rare-earths"}
  if data.raw.technology["magneta-ferrofluid"] then table.insert(prerequisites, "magneta-ferrofluid") end
  data:extend({{
    type = "technology",
    name = "magneta-shuttle",
    icons = {{icon = lib.icon("wax-o-shuttle-hull"), icon_size = 64}},
    effects = {{type = "unlock-recipe", recipe = hull}},
    prerequisites = prerequisites,
    unit = {count = 150, time = 30, ingredients = packs({red, compass})},
    order = "a[magneta]-z-shuttle",
  }})
end

milestone{
  name = "wax-o-twin-departure", order = "c", count = 100, time = 30,
  prerequisites = {"wax-o-twin-exchange", "wax-o-shuttle", "magneta-shuttle"},
  recipes = departure_recipes, notes = {"departure-together"},
}

---------------------------------------------------------------- 7. act III: what each planet gives the other

-- docs/MAGNETA.md, "Acte III et clés de Duo Stars". The two act III modules
-- (prototypes/lostwax.lua on Waxo, prototypes/magneta_field.lua on Magneta)
-- make their keys alone; here each one gets a better recipe with a product of
-- the other planet. The planet's own recipe stays as the fallback, four times
-- dearer, so a player whose twin is behind is slowed, never stuck. Everything
-- is checked: nothing changes when a recipe or an item is missing.
local fallback_factor = require("prototypes.twin_balance").waxo_fallback

-- The first ingredient of `recipe` whose name contains `text`.
local function find_by_pattern(recipe, text)
  for index, stack in pairs(recipe.ingredients or {}) do
    if string.find(stack.name, text, 1, true) then return index, stack end
  end
end

-- The same amount of `name`, as an item or a fluid (10 fluid units for one
-- item when the kind changes).
local function swapped(stack, name)
  local to_fluid = has_fluid(name) and not has_item(name)
  local from_fluid = stack.type == "fluid"
  local amount = stack.amount or 1
  if from_fluid and not to_fluid then amount = math.max(1, math.ceil(amount / 10)) end
  if to_fluid and not from_fluid then amount = amount * 10 end
  if to_fluid then return fluid(name, amount) end
  return item(name, amount)
end

-- `original` gets a noble copy `noble_name` where the ingredient found by
-- `locate` becomes `part`; the original then costs `fallback_factor` times
-- more ingredients and is named after `local_key`.
local function act3_noble(original_name, noble_name, part, locate, local_key)
  local original = data.raw.recipe[original_name]
  if not original or data.raw.recipe[noble_name] then return false end
  if not (has_item(part) or has_fluid(part)) then return false end
  local index, stack = locate(original)
  if not index then return false end
  local noble_recipe = table.deepcopy(original)
  noble_recipe.name = noble_name
  noble_recipe.enabled = false
  noble_recipe.hidden = nil
  noble_recipe.localised_name = nil
  noble_recipe.localised_description = nil
  noble_recipe.ingredients[index] = swapped(stack, part)
  if not valid(noble_recipe) then return false end
  local product = original.main_product or (original.results and original.results[1] and original.results[1].name)
  if product then
    local product_item = data.raw.item[product]
    noble_recipe.order = (product_item and product_item.order or original.order or "z") .. "-a"
  end
  data:extend({noble_recipe})
  unlock_like(original_name, noble_name)

  for _, s in pairs(original.ingredients) do s.amount = s.amount * fallback_factor end
  if product then
    original.localised_name = {"wax-o-exchange." .. local_key, {"?", {"item-name." .. product}, {"fluid-name." .. product}}}
  end
  if not original.localised_description then
    original.localised_description = {"wax-o-exchange." .. local_key .. "-description"}
  end
  return true
end

-- Titanium is cast molten under vacuum: Magneta's levitation melter makes it
-- pure, with no crucible to taint it. Lumen's plate goes straight in the
-- shell, with many more rejects.
act3_noble("wax-o-titanium-casting", "wax-o-titanium-casting-pure", "magneta-pure-titanium", function(r)
  return find_ingredient(r, {"duo-stars-titanium-plate"})
end, "lumen-titanium")

-- Precision windings are impregnated with microcrystalline wax; Magneta's own
-- mica varnish works, but slowly and with more waste.
act3_noble("magneta-precision-inductor", "magneta-precision-inductor-microwax", "wax-o-microcrystalline-wax", function(r)
  local index, stack = find_ingredient(r, {"magneta-mica-varnish"})
  if not index then index, stack = find_by_pattern(r, "varnish") end
  if not index then index, stack = find_by_pattern(r, "mica") end
  return index, stack
end, "mica-varnish")

---------------------------------------------------------------- 8. Magneta's own shuttle silo

-- Same shuttle, Magneta's look (copper and basalt): its own entity, placed
-- only on Magneta; Waxo's silo only stands on Waxo. scripts/departure.lua
-- handles both names.
local waxo_silo = data.raw.container["wax-o-shuttle-silo"]
if waxo_silo then
  waxo_silo.surface_conditions = {{property = "wax-o-twin-launch-site", min = 1},
                                  {property = "duo-stars-world-wax-o", min = 1}}
end
if waxo_silo and data.raw.planet["magneta"] then
  local name = "magneta-shuttle-silo"
  local copper = {r = 0.95, g = 0.68, b = 0.52, a = 1}
  local silo = table.deepcopy(waxo_silo)
  silo.name = name
  silo.minable = {mining_time = 2, result = name}
  silo.surface_conditions = {{property = "wax-o-twin-launch-site", min = 1},
                             {property = "duo-stars-world-magneta", min = 1}}
  silo.localised_description = {"wax-o-exchange.magneta-shuttle-silo-description"}
  local icons
  if lib.sprites[name] then
    -- rendered by its own model (graphics/entity/magneta-shuttle-silo/)
    silo.picture = {layers = {
      lib.layer(name, ""),
      lib.layer(name, "-shadow", {draw_as_shadow = true}),
      lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
    }}
    icons = {{icon = lib.icon(name), icon_size = 64}}
  else
    -- Waxo's silo, tinted copper (shadow and glow untouched)
    for _, layer in pairs(silo.picture and silo.picture.layers or {}) do
      if not (layer.draw_as_shadow or layer.draw_as_glow) then layer.tint = copper end
    end
    icons = {{icon = lib.icon("wax-o-shuttle-silo"), icon_size = 64, tint = copper}}
  end
  silo.icon = nil
  silo.icon_size = nil
  silo.icons = icons
  local waxo_item = data.raw.item["wax-o-shuttle-silo"]
  data:extend({
    silo,
    {type = "item", name = name, icons = table.deepcopy(icons),
     subgroup = waxo_item and waxo_item.subgroup or "wax-o-machines",
     order = (waxo_item and waxo_item.order or "z[shuttle]-a") .. "-b[magneta]",
     place_result = name, stack_size = 1,
     localised_description = {"wax-o-exchange.magneta-shuttle-silo-description"}},
  })
  -- Magneta's shuttle recipe builds Magneta's silo
  local magneta_recipe = data.raw.recipe["wax-o-shuttle-silo-magneta"]
  if magneta_recipe then
    for _, result in pairs(magneta_recipe.results or {}) do
      if result.name == "wax-o-shuttle-silo" then result.name = name end
    end
    if magneta_recipe.main_product == "wax-o-shuttle-silo" then magneta_recipe.main_product = name end
  end
end

-- the shuttle hull is sheathed in carnauba wax
add_prerequisite("wax-o-shuttle", "wax-o-carnauba")
