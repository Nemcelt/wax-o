-- Shared builders for Wax-O prototypes.
-- Sprite sizes and shifts: prototypes/sprites.lua (core) and one generated
-- file per module, prototypes/sprites_<module>.lua, when present.
local sprites = {}
for _, file in pairs({"sprites", "sprites_bees", "sprites_coast", "sprites_workshop", "sprites_logistics", "sprites_departure",
                          "sprites_magneta_world", "sprites_magneta_buildings", "sprites_twin",
                          "sprites_magneta_enemies", "sprites_magneta_logistics", "sprites_twin_machines",
                          "sprites_lostwax", "sprites_magneta_field", "sprites_magneta_grid"}) do
  local ok, part = pcall(require, "prototypes." .. file)
  if ok and type(part) == "table" then
    for key, value in pairs(part) do sprites[key] = value end
  end
end

local lib = {}
lib.sprites = sprites
lib.G = "__wax-o__/graphics/"

function lib.icon(name)
  return lib.G .. "icons/" .. name .. ".png"
end

--- One sprite layer of a rendered entity: `suffix` "", "-shadow" or "-glow".
function lib.layer(name, suffix, extra, folder)
  local spec = sprites[name]
  local sprite = {
    filename = lib.G .. "entity/" .. (folder or name) .. "/" .. name .. suffix .. ".png",
    width = spec.width,
    height = spec.height,
    shift = spec.shift,
    scale = 0.5,
  }
  for key, value in pairs(extra or {}) do sprite[key] = value end
  return sprite
end

--- Tints every sprite layer under `value` (pictures of a copied entity),
--- except shadows, glows and files whose path contains one of `keep`.
--- Used for the wax and basalt versions of pipes and walls: Duo Stars has
--- already replaced Factorio's sprites with its own models by then.
function lib.tint_sprites(value, tint, keep)
  if type(value) ~= "table" then return value end
  local file = value.filename or (value.filenames and value.filenames[1])
  if type(file) == "string" and file:sub(-4) == ".png" then
    local skip = value.draw_as_shadow or value.draw_as_glow or value.draw_as_light
    for _, word in pairs(keep or {}) do
      if file:find(word, 1, true) then skip = true end
    end
    if not skip then value.tint = tint end
  end
  for key, child in pairs(value) do
    if type(child) == "table" and key ~= "filenames" then lib.tint_sprites(child, tint, keep) end
  end
  return value
end

function lib.item(name, amount) return {type = "item", name = name, amount = amount} end
function lib.fluid(name, amount, extra)
  local stack = {type = "fluid", name = name, amount = amount}
  for key, value in pairs(extra or {}) do stack[key] = value end
  return stack
end

--- A fluid box with one connection.
function lib.fluid_box(direction, flow, position)
  return {
    production_type = flow,
    pipe_covers = pipecoverspictures(),
    pipe_picture = assembler2pipepictures and assembler2pipepictures() or nil,
    volume = 500,
    pipe_connections = {{flow_direction = flow, direction = direction, position = position}},
  }
end

--- A Wax-O crafting machine (assembling-machine), square, rendered by tools/render.py.
---   name, size (tiles), categories, energy (usage), burner (true: chemical fuel,
---   otherwise electric), fluid_boxes, light_shift (nil: no light), order
function lib.machine(params)
  local name = params.name
  local half = params.size / 2
  local furnace = data.raw.furnace["stone-furnace"]
  local assembler = data.raw["assembling-machine"]["assembling-machine-2"]
  local energy_source
  if params.burner then
    energy_source = {type = "burner", fuel_categories = {"chemical"}, effectivity = 1, fuel_inventory_size = 1,
                     emissions_per_minute = {pollution = 2}}
  else
    energy_source = {type = "electric", usage_priority = "secondary-input", emissions_per_minute = {pollution = 1}}
  end
  local graphics_set = {animation = {layers = {lib.layer(name, ""), lib.layer(name, "-shadow", {draw_as_shadow = true})}}}
  if params.light_shift then
    -- flames and hot parts glow at night, and light the ground, while it works
    graphics_set.working_visualisations = {{
      fadeout = true,
      effect = "flicker",
      animation = lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
      light = {intensity = 0.5, size = 3 + 2 * params.size, shift = params.light_shift, color = {1.0, 0.62, 0.28}},
    }}
  end
  local sounds = params.burner and furnace or assembler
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
      energy_source = energy_source,
      fluid_boxes = params.fluid_boxes,
      fluid_boxes_off_when_no_fluid_recipe = false,
      module_slots = params.modules or 0,
      allowed_effects = {"consumption", "speed", "productivity", "pollution", "quality"},
      graphics_set = graphics_set,
      working_sound = table.deepcopy(params.sound or sounds.working_sound),
      open_sound = table.deepcopy(sounds.open_sound),
      close_sound = table.deepcopy(sounds.close_sound),
      impact_category = "stone",
    },
    {
      type = "item",
      name = name,
      icon = lib.icon(name),
      icon_size = 64,
      subgroup = params.subgroup or "wax-o-machines",
      order = params.order,
      place_result = name,
      stack_size = params.size > 3 and 10 or 20,
    },
  })
end

--- A plain item with its rendered icon.
function lib.simple_item(name, subgroup, order, extra)
  local item = {
    type = "item",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = subgroup,
    order = order,
    stack_size = 100,
  }
  for key, value in pairs(extra or {}) do item[key] = value end
  -- a seed places a plant of another name: the recycler would then name its
  -- recycling recipe "entity-name.<seed>", a key that does not exist
  if item.place_result and item.place_result ~= name and not item.localised_name then
    item.localised_name = {"item-name." .. name}
  end
  data:extend({item})
  return item
end

--- A fluid with its rendered icon.
function lib.simple_fluid(name, subgroup, order, base_color, flow_color, extra)
  local fluid = {
    type = "fluid",
    name = name,
    icon = lib.icon(name),
    icon_size = 64,
    subgroup = subgroup,
    order = order,
    default_temperature = 20,
    max_temperature = 120,
    heat_capacity = "1kJ",
    base_color = base_color,
    flow_color = flow_color,
  }
  for key, value in pairs(extra or {}) do fluid[key] = value end
  data:extend({fluid})
  return fluid
end

return lib
