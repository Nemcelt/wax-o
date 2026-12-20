-- Twin module: the link between Wax-O and Magneta (docs/MAGNETA.md).
--   * The Duo Relay, one on each planet, placed by scripts/twin.lua at the
--     start. Linked containers only share an inventory when they have the same
--     prototype, force and link_id, so both planets use one linked container,
--     "wax-o-twin-relay" (invisible picture), and the planet's look is a second
--     entity drawn on top of it: "wax-o-twin-relay-wax-o" (a sealed wax chest)
--     or "wax-o-twin-relay-magneta" (a ring of copper coils). Neither can be
--     mined, moved, destroyed, copied or deconstructed; there is no item.
--   * Power: a hidden electric energy interface under each Relay. Magneta's
--     draws from its grid, Wax-O's gives it back to its grid; the
--     script moves the energy with 20 % loss, capped by the "Relay link"
--     research (wax-o-twin-relay-link-1, which lifts the cap).
local lib = require("prototypes.lib")
local G = lib.G

-- Large planet pictures for the start choice window (tools/make_planets.py).
for _, planet in pairs({"wax-o", "magneta"}) do
  data:extend({{
    type = "sprite",
    name = "wax-o-choice-" .. planet,
    filename = G .. "planets/choice-" .. planet .. ".png",
    size = 256,
    flags = {"gui-icon"},
  }})
end
local S = lib.sprites

local RELAY = "wax-o-twin-relay"
local SIZE = 5
local half = SIZE / 2
local EMPTY = {filename = "__core__/graphics/empty.png", width = 1, height = 1, priority = "extra-high"}
local LOCKED_FLAGS = {"not-rotatable", "not-blueprintable", "not-deconstructable", "not-upgradable",
                      "no-copy-paste", "not-flammable"}

local function flags(...)
  local list = table.deepcopy(LOCKED_FLAGS)
  for _, flag in pairs({...}) do table.insert(list, flag) end
  return list
end

-- The planet's look: rendered sprites when they exist, else the vanilla
-- linked chest blown up to 5x5 and tinted, so the mod loads either way.
local FALLBACK_TINT = {["wax-o-twin-relay-wax-o"] = {1.0, 0.82, 0.55}, ["wax-o-twin-relay-magneta"] = {0.72, 0.55, 1.0}}
local function look(name)
  if S[name] then
    return {layers = {
      lib.layer(name, ""),
      lib.layer(name, "-shadow", {draw_as_shadow = true}),
      lib.layer(name, "-glow", {draw_as_glow = true, blend_mode = "additive"}),
    }}
  end
  local picture = table.deepcopy(data.raw["linked-container"]["linked-chest"].picture)
  for _, layer in pairs(picture.layers or {picture}) do
    layer.scale = (layer.scale or 1) * 4.5
    if layer.shift then layer.shift = {layer.shift[1] * 4.5, layer.shift[2] * 4.5} end
    if not layer.draw_as_shadow then layer.tint = FALLBACK_TINT[name] end
  end
  return picture
end

local function icon(name)
  if S[name] then return {{icon = lib.icon(name), icon_size = 64}} end
  return {{icon = "__base__/graphics/icons/linked-chest-icon.png", icon_size = 64, tint = FALLBACK_TINT[name]}}
end

local steel_chest = data.raw.container["steel-chest"]

local relay = {
  type = "linked-container",
  name = RELAY,
  icons = icon("wax-o-twin-relay-wax-o"),
  flags = flags("placeable-neutral", "player-creation", "hide-alt-info"),
  -- no "minable": it cannot be mined
  max_health = 5000,
  resistances = {{type = "physical", percent = 100}, {type = "fire", percent = 100}, {type = "explosion", percent = 100},
                 {type = "impact", percent = 100}, {type = "acid", percent = 100}, {type = "laser", percent = 100},
                 {type = "electric", percent = 100}, {type = "poison", percent = 100}},
  hide_resistances = true,
  is_military_target = false,
  collision_box = {{-half + 0.2, -half + 0.2}, {half - 0.2, half - 0.2}},
  selection_box = {{-half, -half}, {half, half}},
  map_color = {0.85, 0.6, 0.95},
  inventory_size = 100,
  inventory_type = "with_filters_and_bar",
  gui_mode = "none",            -- nobody changes the link: the script sets it
  picture = EMPTY,
  open_sound = table.deepcopy(steel_chest.open_sound),
  close_sound = table.deepcopy(steel_chest.close_sound),
  impact_category = "metal-large",
  circuit_wire_max_distance = 9,
  circuit_connector = circuit_connector_definitions and circuit_connector_definitions["chest-single"] or nil,
  allow_copy_paste = false,
}

local function skin(name)
  return {
    type = "simple-entity-with-owner",
    name = name,
    icons = icon(name),
    flags = flags("placeable-neutral", "not-on-map", "not-selectable-in-game"),
    hidden = true,
    max_health = 5000,
    collision_box = {{-half + 0.2, -half + 0.2}, {half - 0.2, half - 0.2}},
    collision_mask = {layers = {}},
    selectable_in_game = false,
    render_layer = "object",
    picture = look(name),
    allow_copy_paste = false,
    is_military_target = false,
  }
end

-- Hidden power interfaces. Their collision box covers the Relay so that any
-- pole whose supply area touches the Relay connects them; the mask is empty
-- so they do not block anything. Buffers are sized by the script.
local function power(name, priority, input, output)
  return {
    type = "electric-energy-interface",
    name = name,
    icons = icon(name == "wax-o-twin-relay-power-in" and "wax-o-twin-relay-magneta" or "wax-o-twin-relay-wax-o"),
    flags = flags("placeable-neutral", "not-on-map", "not-selectable-in-game"),
    hidden = true,
    max_health = 5000,
    collision_box = {{-half + 0.2, -half + 0.2}, {half - 0.2, half - 0.2}},
    collision_mask = {layers = {}},
    selectable_in_game = false,
    gui_mode = "none",
    energy_source = {
      type = "electric",
      usage_priority = priority,
      buffer_capacity = "1MJ",
      input_flow_limit = input,
      output_flow_limit = output,
      render_no_power_icon = false,
      render_no_network_icon = false,
    },
    energy_production = "0W",
    energy_usage = "0W",
    picture = EMPTY,
    allow_copy_paste = false,
    is_military_target = false,
  }
end

data:extend({
  relay,
  skin("wax-o-twin-relay-wax-o"),
  skin("wax-o-twin-relay-magneta"),
  -- Magneta: takes only what Magneta's own buildings leave (like an accumulator
  -- charging), so Waxo never browns Magneta out; flow limits set by scripts/twin.lua
  power("wax-o-twin-relay-power-in", "tertiary", "100MW", "0W"),
  -- Wax-O: feeds its grid like a generator
  power("wax-o-twin-relay-power-out", "secondary-output", "0W", "100MW"),
})

-- ---------------------------------------------------------------- "Relay link" research

local function has_pack(name) return (data.raw.tool and data.raw.tool[name]) or data.raw.item[name] end
local packs = {{"automation-science-pack", 1}}
for _, pack in pairs({"wax-o-candle-pack", "magneta-compass-pack"}) do
  if has_pack(pack) then table.insert(packs, {pack, 1}) end
end
local first_prerequisites = {}
for _, tech in pairs({"wax-o-candle-science", "magneta-compass-science"}) do
  if data.raw.technology[tech] then table.insert(first_prerequisites, tech) end
end
-- wax-o-twin-first-contact (exchange module, loaded after this one) is added
-- as a prerequisite in prototypes/twin_updates.lua.

-- one level only: it lifts the Relay's cap (scripts/twin.lua)
local LINKS = {
  {count = 250, time = 30},
}
for level, spec in pairs(LINKS) do
  data:extend({{
    type = "technology",
    name = "wax-o-twin-relay-link-" .. level,
    icon = G .. "technology/wax-o-twin-relay-link.png",
    icon_size = 256,
    effects = {{type = "nothing", effect_description = {"wax-o-twin.relay-link-effect"}}},
    prerequisites = level == 1 and first_prerequisites or {"wax-o-twin-relay-link-" .. (level - 1)},
    unit = {count = spec.count, time = spec.time, ingredients = table.deepcopy(packs)},
    upgrade = level > 1,
    order = "z[wax-o-twin]-r[relay-link]-" .. level,
  }})
end
