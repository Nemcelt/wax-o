-- The melter (fondoir) and the pouring line (coulée): 3x3, burner powered,
-- so the first candle needs no electricity. Sprites rendered by tools/render.py.
local sprites = require("prototypes.sprites")
local G = "__wax-o__/graphics/"

local function layer(name, suffix, extra)
  local spec = sprites[name]
  local sprite = {
    filename = G .. "entity/" .. name .. "/" .. name .. suffix .. ".png",
    width = spec.width,
    height = spec.height,
    shift = spec.shift,
    scale = 0.5,
  }
  for key, value in pairs(extra or {}) do sprite[key] = value end
  return sprite
end

local function machine(params)
  local name = params.name
  local furnace = data.raw.furnace["stone-furnace"]
  return {
    type = "assembling-machine",
    name = name,
    icon = G .. "icons/" .. name .. ".png",
    icon_size = 64,
    flags = {"placeable-neutral", "placeable-player", "player-creation"},
    minable = {mining_time = 0.3, result = name},
    max_health = 300,
    corpse = "medium-remnants",
    dying_explosion = "assembling-machine-1-explosion",
    collision_box = {{-1.2, -1.2}, {1.2, 1.2}},
    selection_box = {{-1.5, -1.5}, {1.5, 1.5}},
    icon_draw_specification = {shift = {0, -0.2}},
    crafting_categories = params.categories,
    crafting_speed = 1,
    energy_usage = params.energy,
    energy_source = {
      type = "burner",
      fuel_categories = {"chemical"},
      effectivity = 1,
      fuel_inventory_size = 1,
      emissions_per_minute = {pollution = 2},
    },
    fluid_boxes = params.fluid_boxes,
    fluid_boxes_off_when_no_fluid_recipe = false,
    graphics_set = {
      animation = {layers = {
        layer(name, ""),
        layer(name, "-shadow", {draw_as_shadow = true}),
      }},
      -- the flame and the burner glow at night, and light the ground, while it works
      working_visualisations = {{
        fadeout = true,
        effect = "flicker",
        animation = layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
        light = {intensity = 0.55, size = 9, shift = params.light_shift, color = {1.0, 0.62, 0.28}},
      }},
    },
    working_sound = table.deepcopy(furnace.working_sound),
    open_sound = table.deepcopy(furnace.open_sound),
    close_sound = table.deepcopy(furnace.close_sound),
    impact_category = "stone",
  }
end

local function fluid_box(direction, flow, position)
  return {
    production_type = flow,
    pipe_covers = pipecoverspictures(),
    volume = 500,
    pipe_connections = {{flow_direction = flow, direction = direction, position = position}},
  }
end

data:extend({
  machine{
    name = "wax-o-melter",
    categories = {"wax-o-melting"},
    energy = "150kW",
    light_shift = {-0.9, -1.6},
    -- molten wax leaves through the east side
    fluid_boxes = {fluid_box(defines.direction.east, "output", {1, 0})},
  },
  machine{
    name = "wax-o-pouring-line",
    categories = {"wax-o-pouring"},
    energy = "75kW",
    light_shift = {0, -0.6},
    -- molten wax comes in from the west side
    fluid_boxes = {fluid_box(defines.direction.west, "input", {-1, 0})},
  },
})

for _, name in pairs({"wax-o-melter", "wax-o-pouring-line"}) do
  data:extend({{
    type = "item",
    name = name,
    icon = G .. "icons/" .. name .. ".png",
    icon_size = 64,
    subgroup = "wax-o-machines",
    order = name == "wax-o-melter" and "a" or "b",
    place_result = name,
    stack_size = 20,
  }})
end
