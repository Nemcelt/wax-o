-- Twin module, runtime (docs/MAGNETA.md):
--  * the start: nobody lands on Nauvis. A new player waits as a spectator
--    (their starting items in a script inventory) and picks Wax-O or Magneta
--    in a window; once a planet is taken, the next players are sent to the
--    other one, alternating. Each player respawns on their own planet until
--    they leave it by shuttle (scripts/departure.lua sets `left`).
--  * starter kits per planet, given the first time a player lands there.
--  * solo mode (map setting "wax-o-solo-mode"): the Relay is also a
--    teleporter, its panel has a "Cross to ..." button. Admins (and solo
--    games) also have the /twin-switch command.
--  * the Duo Relay on each planet (one shared linked inventory) and the power
--    it carries from Magneta to Wax-O, 20 % loss, capped by research.
-- State: storage.twin. storage.left_wax_o is still set by departure.

local M = {}

local PLANETS = {"wax-o", "magneta"}
local OTHER = {["wax-o"] = "magneta", magneta = "wax-o"}
local START = {x = 0, y = 0}

local RELAY = "wax-o-twin-relay"
local SKIN = {["wax-o"] = "wax-o-twin-relay-wax-o", magneta = "wax-o-twin-relay-magneta"}
local POWER = {["wax-o"] = "wax-o-twin-relay-power-out", magneta = "wax-o-twin-relay-power-in"}
local LINK_ID = 1

local PERIOD = 10                     -- ticks between two panel refreshes
local EFFICIENCY = 0.8                -- 20 % lost on the way
local STORES_PERIOD = 300             -- ticks between two searches for Magneta's flywheels
local FIRST_CONTACT = "wax-o-twin-first-contact"
-- W carried by the Relay, set from what Waxo receives after the loss:
-- 2 MW from the start, 20 MW after first contact, then no limit with the
-- "Relay link" research (all of Magneta's surplus, less the loss). "No limit"
-- is a cap no Magneta reaches; Waxo's buffer holds two ticks of it at most.
local START_CAP = 2e6 / EFFICIENCY
local UNLIMITED = 1e9 / EFFICIENCY
local CAPS = {20e6 / EFFICIENCY, UNLIMITED}
local LINK = "wax-o-twin-relay-link-1"

local CHOICE = "wax-o-twin-choice"
local SWITCH = "wax_o_twin_switch"
local PANEL = "wax-o-twin-relay-panel"
local CROSS = "wax_o_twin_cross"
local SOLO_SETTING = "wax-o-solo-mode"
local CROSS_REACH = 12                -- tiles from the Relay to cross

-- Starter kits, added once per player and planet. Wax-O's melter, pouring line
-- and wicks are not in it: they are discovered by doing (prototypes/progression.lua).
local KITS = {
  ["wax-o"] = {
    ["wax-o-ceresin-belt"] = 10,
    ["burner-mining-drill"] = 1,
    ["stone-furnace"] = 1,
    ["burner-inserter"] = 4,
    ["wax-o-sealed-crate"] = 2,
  },
  magneta = {
    ["magneta-field-coil"] = 5,
    ["magneta-induction-furnace"] = 1,
    ["small-electric-pole"] = 10,
    ["electric-mining-drill"] = 1,
  },
}

-- ---------------------------------------------------------------- state

local function state()
  storage.twin = storage.twin or {players = {}, relays = {}, taken = {["wax-o"] = 0, magneta = 0},
                                  flow = 0, drawn = 0, cap = -1, viewers = {}}
  return storage.twin
end

local function record(index)
  local players = state().players
  players[index] = players[index] or {kits = {}}
  return players[index]
end

--- True when both planets exist (Magneta's prototypes are loaded).
local function twins()
  return game.planets["wax-o"] ~= nil and game.planets["magneta"] ~= nil
end

--- Solo mode: one player plays both planets, crossing through the Relay.
local function solo()
  local setting = settings.global[SOLO_SETTING]
  return setting ~= nil and setting.value == true
end

local function planet_name(planet)
  return {"space-location-name." .. planet}
end

local function watts(w)
  if w >= 1e6 then return string.format("%.1f MW", w / 1e6) end
  return string.format("%.0f kW", w / 1e3)
end

-- ---------------------------------------------------------------- surfaces

local function planet_surface(name)
  local planet = game.planets[name]
  if not planet then return nil end
  return planet.surface or planet.create_surface()
end

--- Creates, generates and charts a planet's landing site, and sets the spawn there.
local function prepare(name)
  local surface = planet_surface(name)
  if not surface then return nil end
  surface.request_to_generate_chunks(START, 4)
  surface.force_generate_chunk_requests()
  local force = game.forces.player
  force.set_spawn_position(surface.find_non_colliding_position("character", START, 64, 0.5) or START, surface)
  force.chart(surface, {{-160, -160}, {160, 160}})
  return surface
end

local function landing(surface, force)
  local spawn = (force or game.forces.player).get_spawn_position(surface)
  return surface.find_non_colliding_position("character", spawn, 32, 0.5) or spawn
end

-- ---------------------------------------------------------------- the Relay

-- strict: nothing at all on the spot (no ore, plant or rock); otherwise only
-- neutral things (trees, rocks, plants) that can be cleared, ore allowed.
local function spot_ok(surface, position, strict)
  local area = {{position.x - 3.5, position.y - 3.5}, {position.x + 3.5, position.y + 3.5}}
  if surface.count_tiles_filtered{area = area, collision_mask = "water_tile"} > 0 then return false end
  for _, entity in pairs(surface.find_entities_filtered{area = area}) do
    if strict or entity.type == "character" or entity.force.name ~= "neutral" then return false end
  end
  return true
end

local function clear_spot(surface, position)
  local area = {{position.x - 3, position.y - 3}, {position.x + 3, position.y + 3}}
  for _, entity in pairs(surface.find_entities_filtered{area = area, force = "neutral"}) do
    if entity.valid and entity.type ~= "resource" then entity.destroy() end
  end
  surface.destroy_decoratives{area = area}
end

--- A clear 5x5 spot 10 to 28 tiles from the landing site.
local function relay_spot(surface, center)
  for pass = 1, 2 do
    for _, radius in pairs({12, 14, 10, 16, 18, 20, 24, 28}) do
      for k = 0, 15 do
        local angle = k * math.pi / 8
        local position = {x = math.floor(center.x + radius * math.cos(angle)) + 0.5,
                          y = math.floor(center.y + radius * math.sin(angle)) + 0.5}
        if spot_ok(surface, position, pass == 1) then
          if pass == 2 then clear_spot(surface, position) end
          if surface.can_place_entity{name = RELAY, position = position, force = "player"} then return position end
        end
      end
    end
  end
  return surface.find_non_colliding_position(RELAY, center, 64, 1)
end

local function companion(surface, name, position)
  local entity = surface.find_entities_filtered{name = name, position = position, radius = 0.5, limit = 1}[1]
  entity = entity or surface.create_entity{name = name, position = position, force = "player"}
  if entity then entity.destructible = false end
  return entity
end

-- Ground light at each Relay (it is a linked-container: no light of its own)
local RELAY_LIGHT = {
  ["wax-o"] = {color = {1, 0.6, 0.25}, offset = {0, -0.9}},
  magneta = {color = {0.62, 0.22, 1}, offset = {0, -1.95}},
}

local function relay_light(entry, planet)
  if entry.light and entry.light.valid then return end
  local look = RELAY_LIGHT[planet]
  if not (look and entry.container and entry.container.valid) then return end
  entry.light = rendering.draw_light{
    sprite = "utility/light_medium", scale = 2.5, intensity = 0.8, minimum_darkness = 0.2,
    color = look.color, target = {entity = entry.container, offset = look.offset},
    surface = entry.container.surface,
  }
end

--- The Relay of a planet: placed once near the landing site, found again if
--- the state was lost, its look and power interface restored if missing.
local function ensure_relay(planet)
  local root = state()
  local entry = root.relays[planet]
  if entry and entry.container and entry.container.valid and entry.skin and entry.skin.valid
     and entry.power and entry.power.valid then
    relay_light(entry, planet)
    return entry
  end
  if not prototypes.entity[RELAY] then return nil end
  local surface = game.planets[planet] and planet_surface(planet)
  if not surface then return nil end
  local container = surface.find_entities_filtered{name = RELAY, limit = 1}[1]
  if not container then
    local position = relay_spot(surface, game.forces.player.get_spawn_position(surface))
    if not position then return nil end
    clear_spot(surface, position)
    container = surface.create_entity{name = RELAY, position = position, force = "player"}
    if not container then return nil end
  end
  container.link_id = LINK_ID
  container.destructible = false
  entry = {
    container = container,
    skin = companion(surface, SKIN[planet], container.position),
    power = companion(surface, POWER[planet], container.position),
    light = entry and entry.light,  -- the old entry's light, if its container survived
  }
  relay_light(entry, planet)
  root.relays[planet] = entry
  root.cap = -1 -- buffers are sized again on the next transfer
  return entry
end

-- ---------------------------------------------------------------- power

local function researched(force, name)
  local tech = force.technologies[name]
  return tech ~= nil and tech.researched
end

--- Power the Relay can carry now (W). Without the exchange module (no first
--- contact research) the base power is there from the start.
local function power_cap(force)
  -- a test override (/twin-power, scripts/playtest.lua)
  local override = state().cap_override
  if override then return override end
  if force.technologies[FIRST_CONTACT] and not researched(force, FIRST_CONTACT) then return START_CAP end
  return researched(force, LINK) and CAPS[2] or CAPS[1]
end

--- What is stored on Magneta (flywheels, accumulators) on the Relay's own
--- network. Looked up again every few seconds, only while Waxo is short.
local function relay_stores(root, from)
  local network = from.electric_network_id
  local stores = root.stores
  if not (stores and stores.network == network and game.tick - stores.tick < STORES_PERIOD) then
    stores = {network = network, tick = game.tick, list = {}}
    if network then
      for _, entity in pairs(from.surface.find_entities_filtered{type = "accumulator", force = from.force}) do
        if entity.electric_network_id == network then
          table.insert(stores.list, {entity = entity, limit = entity.get_electric_output_flow_limit(entity.quality) or 0})
        end
      end
    end
    root.stores = stores
  end
  return stores.list
end

--- Takes up to `wanted` J from what Magneta stored, and returns what it got.
--- The game never lets an accumulator feed the Relay's intake (it charges like
--- an accumulator itself), so the script does it: each one gives in proportion
--- to what it can, and never more than its output limit in a tick, counting
--- what it already gives to Magneta. No reserve is kept (owner's choice).
local function draw_stores(root, from, wanted)
  local list, offered = relay_stores(root, from), 0
  local tick = game.tick
  for _, store in pairs(list) do
    store.offer = 0
    if store.entity.valid then
      local energy = store.entity.energy
      local given = store.seen == tick - 1 and math.max(0, store.left - energy) or 0
      store.offer = math.max(0, math.min(energy, store.limit - given))
      store.left, store.seen = energy, tick
      offered = offered + store.offer
    end
  end
  if offered <= 0 then return 0 end
  local share = math.min(1, wanted / offered)
  for _, store in pairs(list) do
    if store.offer > 0 then
      store.left = store.left - store.offer * share
      store.entity.energy = store.left
    end
  end
  return offered * share
end

local function tick_power()
  local root = state()
  local source, sink = root.relays.magneta, root.relays["wax-o"]
  local from, to = source and source.power, sink and sink.power
  if not (from and from.valid and to and to.valid) then
    root.flow, root.drawn = 0, 0
    return
  end
  local cap = power_cap(from.force)
  local window = cap / 60   -- J per transfer (one every tick)
  if cap ~= root.cap then
    root.cap = cap
    from.electric_buffer_size = math.max(window, 1)
    to.electric_buffer_size = math.max(2 * window * EFFICIENCY, 1)
  end
  -- Steady flow on both sides: Magneta's side fills at the Relay's rate, and
  -- Waxo's side gives at most that rate (less the loss) each tick. Without
  -- these limits Waxo's buffer emptied in one tick after each transfer and its
  -- grid blinked between full power and none. Set every time (cheap) so old
  -- saves and replaced interfaces get them too.
  from.input_flow_limit = cap / 60
  to.output_flow_limit = cap * EFFICIENCY / 60
  local moved = 0
  if cap > 0 then
    -- never take more than Wax-O's buffer can hold: what Wax-O does not use stays on Magneta
    local room = (to.electric_buffer_size - to.energy) / EFFICIENCY
    local wanted = math.max(0, math.min(window, room))
    moved = math.min(from.energy, wanted)
    if moved > 0 then from.energy = from.energy - moved end
    -- the surplus is not enough: the rest comes from Magneta's flywheels
    if moved < wanted then moved = moved + draw_stores(root, from, wanted - moved) end
    if moved > 0 then
      to.energy = to.energy + moved * EFFICIENCY
    end
  end
  root.drawn = root.drawn * 0.95 + moved * 60 * 0.05
  root.flow = root.drawn * EFFICIENCY
end

-- ---------------------------------------------------------------- Relay panel

local function power_caption(planet)
  local root = state()
  local cap = math.max(root.cap or 0, 0)
  if cap <= 0 then return {"wax-o-twin.power-locked"} end
  if cap >= UNLIMITED then
    if planet == "magneta" then return {"wax-o-twin.power-sent-free", watts(root.drawn)} end
    return {"wax-o-twin.power-received-free", watts(root.flow)}
  end
  if planet == "magneta" then return {"wax-o-twin.power-sent", watts(root.drawn), watts(cap)} end
  return {"wax-o-twin.power-received", watts(root.flow), watts(cap * EFFICIENCY)}
end

local function close_panel(player)
  local frame = player.gui.relative[PANEL]
  if frame then frame.destroy() end
  state().viewers[player.index] = nil
end

local function open_panel(player, relay)
  close_panel(player)
  local planet = relay.surface.name
  local frame = player.gui.relative.add{
    type = "frame", name = PANEL, direction = "vertical", caption = {"wax-o-twin.panel-title"},
    anchor = {gui = defines.relative_gui_type.linked_container_gui, position = defines.relative_gui_position.right,
              name = RELAY},
  }
  frame.style.maximal_width = 320
  local text = frame.add{type = "label", caption = {"wax-o-twin.panel-explain-" .. (planet == "magneta" and "magneta" or "wax-o")}}
  text.style.single_line = false
  local line = frame.add{type = "label", name = "power", caption = power_caption(planet)}
  line.style.single_line = false
  line.style.font = "default-semibold"
  if solo() and OTHER[planet] then
    local button = frame.add{type = "button", name = CROSS, style = "confirm_button",
                             caption = {"wax-o-twin.cross-button", planet_name(OTHER[planet])},
                             tooltip = {"wax-o-twin.cross-tooltip"}}
    button.style.horizontally_stretchable = true
    button.style.top_margin = 8
  end
  state().viewers[player.index] = planet
end

local function refresh_panels()
  for index, planet in pairs(state().viewers) do
    local player = game.get_player(index)
    local frame = player and player.gui.relative[PANEL]
    if frame and frame.power then
      frame.power.caption = power_caption(planet)
    else
      state().viewers[index] = nil
    end
  end
end

-- ---------------------------------------------------------------- kits and luggage

local function give_kit(player, planet)
  local rec = record(player.index)
  rec.kits = rec.kits or {}
  if rec.kits[planet] then return end
  rec.kits[planet] = true
  for name, count in pairs(KITS[planet] or {}) do
    if prototypes.item[name] then player.insert{name = name, count = count} end
  end
end

local CARRIED = {"character_main", "character_guns", "character_ammo", "character_armor", "character_trash"}

--- While choosing: the character goes, its items wait in a script inventory,
--- and the player watches as a spectator.
local function stow(player, rec)
  local character = player.character
  if character and character.valid then
    local stacks = {}
    for _, key in pairs(CARRIED) do
      local inventory = defines.inventory[key] and character.get_inventory(defines.inventory[key])
      if inventory then
        for i = 1, #inventory do
          if inventory[i].valid_for_read then table.insert(stacks, inventory[i]) end
        end
      end
    end
    local luggage = game.create_inventory(math.max(#stacks, 1))
    for i, stack in pairs(stacks) do luggage[i].transfer_stack(stack) end
    rec.luggage = luggage
  end
  player.set_controller{type = defines.controllers.spectator}
  if character and character.valid then character.destroy() end
end

local function unpack(player, rec)
  local luggage = rec.luggage
  rec.luggage = nil
  if not (luggage and luggage.valid) then return end
  -- The worn armor goes back on first (Duo Stars dismantles a role armor
  -- that lands in the main inventory).
  local armor_slot = player.get_inventory(defines.inventory.character_armor)
  for i = 1, #luggage do
    local stack = luggage[i]
    if armor_slot and armor_slot.is_empty() and stack.valid_for_read and stack.type == "armor" then
      armor_slot[1].transfer_stack(stack)
      break
    end
  end
  for i = 1, #luggage do
    local stack = luggage[i]
    if stack.valid_for_read then
      local count = stack.count
      local inserted = player.insert(stack)
      if inserted < count then
        stack.count = count - inserted
        player.physical_surface.spill_item_stack{position = player.physical_position, stack = stack,
                                                 enable_looted = true, allow_belts = false}
      end
    end
  end
  luggage.destroy()
end

-- ---------------------------------------------------------------- switch button

local function can_switch(player)
  return solo() or player.admin
end

-- The old top "Switch" button is gone (the Relay is the teleporter in solo
-- mode); this only removes it from older saves.
local function update_switch_button(player)
  local wanted = false
  local button = player.gui.top[SWITCH]
  if wanted and not button then
    player.gui.top.add{type = "button", name = SWITCH, caption = {"wax-o-twin.switch-button"},
                       tooltip = {"wax-o-twin.switch-tooltip"}}
  elseif button and not wanted then
    button.destroy()
  end
end

local function update_switch_buttons()
  for _, player in pairs(game.players) do update_switch_button(player) end
end

-- ---------------------------------------------------------------- landing

local function close_choice(player)
  local frame = player.gui.screen[CHOICE]
  if frame then frame.destroy() end
end

--- Sends the player to a planet's landing site (with their character, if any).
local function send(player, planet)
  local surface = planet_surface(planet)
  if not surface then return false end
  if player.character and player.vehicle then player.driving = false end
  player.teleport(landing(surface, player.force), surface)
  return true
end

--- A player arrives on their planet for the first time.
local function land(player, planet)
  local root, rec = state(), record(player.index)
  close_choice(player)
  if not send(player, planet) then return end
  if rec.luggage or not player.character then
    -- create_character only works from the god controller: leave the
    -- spectator view first (the player is already on their planet)
    if player.controller_type == defines.controllers.spectator then
      player.set_controller{type = defines.controllers.god}
    end
    if not player.character and player.controller_type == defines.controllers.god then
      player.create_character()
    end
    unpack(player, rec)
  end
  rec.home, rec.state = planet, "landed"
  root.taken[planet] = (root.taken[planet] or 0) + 1
  root.last = planet
  give_kit(player, planet)
  update_switch_button(player)
end

--- The planet a new player is sent to, or nil if they choose (nobody has yet).
local function assigned_planet()
  if not twins() then return "wax-o" end
  local root = state()
  local a, b = root.taken["wax-o"] or 0, root.taken.magneta or 0
  if a + b == 0 then return nil end
  if a < b then return "wax-o" elseif b < a then return "magneta" end
  return OTHER[root.last] or "wax-o"
end

local function add_card(row, planet)
  local card = row.add{type = "frame", direction = "vertical", style = "inside_shallow_frame_with_padding"}
  card.style.width = 300
  card.style.vertically_stretchable = true
  local head = card.add{type = "flow", direction = "vertical"}
  head.style.horizontal_align = "center"
  head.style.horizontally_stretchable = true
  local path, px = "wax-o-choice-" .. planet, 200
  if not helpers.is_valid_sprite_path(path) then
    path, px = "space-location/" .. planet, 128
  end
  if helpers.is_valid_sprite_path(path) then
    local picture = head.add{type = "sprite", sprite = path}
    picture.style.width = px
    picture.style.height = px
    picture.style.stretch_image_to_widget_size = true
  end
  local title = head.add{type = "label", caption = planet_name(planet)}
  title.style.font = "default-large-bold"
  local tagline = head.add{type = "label", caption = {"wax-o-twin.tagline-" .. planet}}
  tagline.style.font = "default-semibold"
  tagline.style.single_line = false
  local pitch = card.add{type = "label", caption = {"wax-o-twin.pitch-" .. planet}}
  pitch.style.single_line = false
  pitch.style.vertically_stretchable = true
  local button = card.add{type = "button", style = "confirm_button", caption = {"wax-o-twin.land-on", planet_name(planet)},
                          tags = {wax_o_twin_choose = planet}}
  button.style.horizontally_stretchable = true
end

local function open_choice(player)
  close_choice(player)
  local frame = player.gui.screen.add{type = "frame", name = CHOICE, direction = "vertical", caption = {"wax-o-twin.choice-title"}}
  frame.auto_center = true
  local intro = frame.add{type = "label", caption = {"wax-o-twin.choice-intro"}}
  intro.style.single_line = false
  intro.style.maximal_width = 620
  local row = frame.add{type = "flow", direction = "horizontal"}
  row.style.horizontal_spacing = 12
  for _, planet in pairs(PLANETS) do add_card(row, planet) end
  local footer = frame.add{type = "label", caption = {"wax-o-twin.choice-footer"}}
  footer.style.single_line = false
  footer.style.maximal_width = 620
  footer.style.font_color = {0.75, 0.75, 0.75}
end

--- New players: sent to a planet, or waiting to choose.
local function process_new()
  for index, rec in pairs(state().players) do
    if rec.state == "new" and game.tick > (rec.created or 0) then
      local player = game.get_player(index)
      if player and player.valid then
        local planet = assigned_planet()
        if planet then
          land(player, planet)
          if twins() then player.print({"wax-o-twin.sent-to", planet_name(planet), planet_name(OTHER[planet])}) end
        else
          stow(player, rec)
          rec.state = "choosing"
          open_choice(player)
        end
      end
    end
  end
end

local function choose(player, planet)
  local rec = record(player.index)
  if rec.state ~= "choosing" or not OTHER[planet] then return end
  land(player, planet)
  game.print({"wax-o-twin.chose", player.name, planet_name(planet)})
  -- whoever was still choosing goes to the other planet
  for index, other in pairs(state().players) do
    if index ~= player.index and other.state == "choosing" then
      local waiting = game.get_player(index)
      if waiting then
        local target = assigned_planet()
        land(waiting, target)
        waiting.print({"wax-o-twin.sent-by", player.name, planet_name(target)})
      end
    end
  end
end

local function switch(player)
  if not twins() then player.print({"wax-o-twin.switch-no-twin"}) return end
  if not can_switch(player) then player.print({"wax-o-twin.switch-denied"}) return end
  local rec = record(player.index)
  if rec.state ~= "landed" then player.print({"wax-o-twin.switch-choose-first"}) return end
  local target = OTHER[player.physical_surface.name] or rec.home or "wax-o"
  if not send(player, target) then return end
  if not rec.left then rec.home = target end
  give_kit(player, target)
  player.print({"wax-o-twin.switched", planet_name(target)})
end

--- Solo mode: through the Relay to the other planet's Relay.
local function cross(player)
  if not (twins() and solo()) then player.print({"wax-o-twin.cross-solo-only"}) return end
  local rec = record(player.index)
  if rec.state ~= "landed" or not player.character then return end
  local here = player.physical_surface.name
  local target = OTHER[here]
  if not target then return end
  local relays = state().relays
  local from, to = relays[here] and relays[here].container, ensure_relay(target)
  to = to and to.container
  if not (from and from.valid and to and to.valid) then return end
  local p, q = player.physical_position, from.position
  if (p.x - q.x) ^ 2 + (p.y - q.y) ^ 2 > CROSS_REACH ^ 2 then player.print({"wax-o-twin.cross-too-far"}) return end
  local surface = to.surface
  local arrival = surface.find_non_colliding_position("character", {to.position.x, to.position.y + 4}, 16, 0.5)
                  or landing(surface, player.force)
  player.opened = nil
  if player.vehicle then player.driving = false end
  rendering.draw_light{sprite = "utility/light_medium", scale = 3, intensity = 1, color = {0.62, 0.22, 1},
                       target = q, surface = from.surface, time_to_live = 60}
  player.teleport(arrival, surface)
  rendering.draw_light{sprite = "utility/light_medium", scale = 3, intensity = 1,
                       color = target == "magneta" and {0.62, 0.22, 1} or {1, 0.6, 0.25},
                       target = to.position, surface = surface, time_to_live = 90}
  player.play_sound{path = "utility/research_completed", volume_modifier = 0.5}
  if not rec.left then rec.home = target end
  give_kit(player, target)
  player.print({"wax-o-twin.crossed", planet_name(target)})
end

--- "wax-o", "magneta", "twin" (a Duo milestone) or nil, from the technology name
--- (same rule as the icon badges in data-final-fixes.lua).
local function research_planet(name)
  if string.find(name, "^wax%-o%-twin%-") then return "twin" end
  if string.find(name, "^magneta%-") or name == "planet-discovery-magneta" then return "magneta" end
  if string.find(name, "^wax%-o%-") or name == "planet-discovery-wax-o" then return "wax-o" end
  return nil
end

-- ---------------------------------------------------------------- setup

local function setup_world()
  for _, planet in pairs(PLANETS) do
    if game.planets[planet] then
      prepare(planet)
      ensure_relay(planet)
    end
  end
end

-- Saves from before the twin module: everybody is already on Wax-O (or has left).
local function adopt_players()
  local root = state()
  for _, player in pairs(game.players) do
    if not root.players[player.index] then
      local rec = record(player.index)
      local surface = player.physical_surface.name
      rec.home = OTHER[surface] and surface or "wax-o"
      rec.state = "landed"
      rec.left = storage.left_wax_o == true
      rec.kits[rec.home] = true
      root.taken[rec.home] = (root.taken[rec.home] or 0) + 1
      root.last = rec.home
    end
  end
end

M.on_init = function()
  state()
  setup_world()
  -- players already there when the mod is added: they choose like new ones
  for _, player in pairs(game.players) do
    local rec = record(player.index)
    rec.state, rec.created = "new", game.tick
  end
end

M.on_configuration_changed = function()
  local fresh = storage.twin == nil
  state()
  if fresh then adopt_players() end
  setup_world()
  state().cap = -1
  update_switch_buttons()
end

local function on_player_event() update_switch_buttons() end

M.events = {
  [defines.events.on_player_created] = function(event)
    local rec = record(event.player_index)
    rec.state, rec.created = "new", game.tick
  end,
  [defines.events.on_player_removed] = function(event)
    local rec = state().players[event.player_index]
    if rec and rec.luggage and rec.luggage.valid then rec.luggage.destroy() end
    state().players[event.player_index] = nil
    state().viewers[event.player_index] = nil
  end,
  -- until they leave by shuttle, players respawn on their own planet
  [defines.events.on_player_respawned] = function(event)
    local player = game.get_player(event.player_index)
    local rec = state().players[event.player_index]
    if not (player and rec and rec.state == "landed" and rec.home and not rec.left) then return end
    if player.physical_surface.name == rec.home then return end
    local surface = game.surfaces[rec.home]
    if surface then player.teleport(landing(surface, player.force), surface) end
  end,
  [defines.events.on_player_joined_game] = on_player_event,
  [defines.events.on_player_left_game] = on_player_event,
  [defines.events.on_player_promoted] = on_player_event,
  [defines.events.on_player_demoted] = on_player_event,
  [defines.events.on_gui_click] = function(event)
    local element = event.element
    if not (element and element.valid) then return end
    local player = game.get_player(event.player_index)
    if element.name == SWITCH then
      switch(player)
    elseif element.name == CROSS then
      cross(player)
    elseif element.tags and element.tags.wax_o_twin_choose then
      choose(player, element.tags.wax_o_twin_choose)
    end
  end,
  [defines.events.on_gui_opened] = function(event)
    local entity = event.entity
    if entity and entity.valid and entity.name == RELAY then
      open_panel(game.get_player(event.player_index), entity)
    end
  end,
  [defines.events.on_gui_closed] = function(event)
    if event.entity and event.entity.valid and event.entity.name == RELAY then
      close_panel(game.get_player(event.player_index))
    end
  end,
  [defines.events.on_runtime_mod_setting_changed] = function(event)
    if event.setting == SOLO_SETTING then
      game.print({solo() and "wax-o-twin.solo-on" or "wax-o-twin.solo-off"})
    end
  end,
  [defines.events.on_research_finished] = function(event)
    local name = event.research.name
    -- whose research it is, in the chat: Waxo, Magneta or both (Duo milestones)
    local whose = research_planet(name)
    if whose and twins() and not event.by_script then event.research.force.print({"wax-o-twin.research-done-" .. whose, name}) end
    if twins() and (name == FIRST_CONTACT or string.find(name, "^wax%-o%-twin%-relay%-link%-")) then
      state().cap = -1
      local cap = power_cap(event.research.force)
      if cap >= UNLIMITED then
        event.research.force.print({"wax-o-twin.power-now-free"})
      else
        event.research.force.print({"wax-o-twin.power-now", watts(cap * EFFICIENCY)})
      end
    end
  end,
}

M.on_nth_tick = {
  [1] = function() tick_power() end,
  [PERIOD] = function()
    process_new()
    refresh_panels()
  end,
  [600] = function()
    for _, planet in pairs(PLANETS) do
      if game.planets[planet] then ensure_relay(planet) end
    end
  end,
}

commands.add_command("twin-switch", {"wax-o-twin.command-help"}, function(command)
  local player = command.player_index and game.get_player(command.player_index)
  if player then switch(player) end
end)

M.remote = {
  -- tests: carry exactly this many watts (nil: back to research)
  twin_set_power_cap = function(watts) state().cap_override = watts; state().cap = -1 end,
  -- a player's home planet ("wax-o", "magneta"), nil while choosing
  twin_home = function(player_index)
    local rec = state().players[player_index]
    return rec and rec.home
  end,
  -- tests: land a player (waiting or new) on a planet now
  twin_land = function(player_index, planet)
    local player = game.get_player(player_index)
    if not (player and OTHER[planet]) then return false end
    land(player, planet)
    return true
  end,
  -- the Relay containers by planet
  twin_relays = function()
    local list = {}
    for _, planet in pairs(PLANETS) do
      local entry = ensure_relay(planet)
      list[planet] = entry and entry.container
    end
    return list
  end,
  -- power now: cap (W carried at most, before loss), drawn on Magneta, received on Wax-O
  twin_power = function()
    local root = state()
    return {cap = power_cap(game.forces.player), drawn = root.drawn, flow = root.flow}
  end,
  -- tests: run one power transfer now
  twin_tick_power = function() tick_power() return state().flow end,
}

return M
