-- Self-test for tools/test-load.ps1.
-- On a new map: checks the Wax-O surface (ores, rushes, water, wax ground),
-- the starting recipes, and builds a melter feeding a pouring line.
-- While the map runs (benchmark): checks that the line poured a candle.

local lines = {}
local function check(ok, label, detail)
  table.insert(lines, (ok and "OK   " or "FAIL ") .. label .. (detail and (": " .. detail) or ""))
end

local function write(file)
  helpers.write_file(file, table.concat(lines, "\n") .. "\n")
end

local function place_line(surface)
  for radius = 8, 80, 4 do
    for _, offset in pairs({{radius, 0}, {0, radius}, {-radius, 0}, {0, -radius}, {radius, radius}, {-radius, -radius}}) do
      local melter_pos = {x = offset[1] + 0.5, y = offset[2] + 0.5}
      local line_pos = {x = melter_pos.x + 3, y = melter_pos.y}
      if surface.can_place_entity{name = "wax-o-melter", position = melter_pos, force = "player"}
        and surface.can_place_entity{name = "wax-o-pouring-line", position = line_pos, force = "player"} then
        local melter = surface.create_entity{name = "wax-o-melter", position = melter_pos, force = "player"}
        local line = surface.create_entity{name = "wax-o-pouring-line", position = line_pos, force = "player",
                                           direction = defines.direction.north}
        return melter, line
      end
    end
  end
end

script.on_init(function()
  local surface = game.surfaces["wax-o"]
  check(surface ~= nil, "Wax-O surface exists")
  if not surface then write("wax-o-selftest.txt") return end
  local area = {{-128, -128}, {128, 128}}
  local wanted = {"wax-o-ozokerite", "iron-ore", "copper-ore", "stone", "wax-o-rushes"}
  if script.active_mods["duo-stars"] then
    for _, ore in pairs({"duo-stars-tin-ore", "duo-stars-lead-ore", "duo-stars-quartz"}) do table.insert(wanted, ore) end
  end
  for _, name in pairs(wanted) do
    local count = surface.count_entities_filtered{area = area, name = name}
    check(count > 0, "near the landing site: " .. name, tostring(count))
  end
  for _, name in pairs({"coal", "crude-oil"}) do
    check(surface.count_entities_filtered{area = area, name = name} == 0, "no " .. name .. " on Wax-O")
  end
  for _, name in pairs({"wax-o-marbled-wax", "wax-o-poured-wax", "wax-o-waxy-rock", "water"}) do
    local count = surface.count_tiles_filtered{area = area, name = name}
    check(count > 0, "tile " .. name, tostring(count))
  end
  local spawn = game.forces.player.get_spawn_position(surface)
  check(spawn ~= nil, "player spawn on Wax-O", serpent.line(spawn))
  for _, recipe in pairs({"wax-o-melter", "wax-o-pouring-line", "wax-o-rush-wick", "wax-o-melt-ozokerite",
                          "wax-o-ozokerite-candle", "wax-o-rush-pole"}) do
    check(game.forces.player.recipes[recipe].enabled, "recipe available from the start: " .. recipe)
  end

  local melter, line = place_line(surface)
  check(melter and line, "melter and pouring line placed")
  if melter and line then
    melter.set_recipe("wax-o-melt-ozokerite")
    line.set_recipe("wax-o-ozokerite-candle")
    melter.get_fuel_inventory().insert{name = "wax-o-ozokerite", count = 10}
    line.get_fuel_inventory().insert{name = "wax-o-rush", count = 10}
    melter.get_inventory((defines.inventory.crafter_input or defines.inventory.assembling_machine_input)).insert{name = "wax-o-ozokerite", count = 20}
    line.get_inventory((defines.inventory.crafter_input or defines.inventory.assembling_machine_input)).insert{name = "wax-o-rush-wick", count = 5}
    storage.line = line
    storage.start = game.tick
  end
  write("wax-o-selftest.txt")
end)

-- With graphics (tools/screenshots.ps1): pictures of the landing site, by
-- day and by night, once the melter and the line have been working a while.
local function screenshots()
  local line = storage.line
  if not (line and line.valid) then return end
  local surface, at = line.surface, {x = line.position.x - 1.5, y = line.position.y}
  local shots = {
    {"wax-o-day.png", at, 1, 0.0},
    {"wax-o-night.png", at, 1, 0.5},
    {"wax-o-wide.png", {x = 0, y = 0}, 0.35, 0.0},
  }
  for _, shot in pairs(shots) do
    game.take_screenshot{surface = surface, position = shot[2], resolution = {1920, 1080}, zoom = shot[3],
                         daytime = shot[4], path = shot[1], show_entity_info = false, anti_alias = true}
  end
end

script.on_event(defines.events.on_tick, function()
  if storage.start and not storage.shot and game.tick >= storage.start + 300 and #game.connected_players > 0 then
    storage.shot = true
    screenshots()
  end
  if not storage.start or storage.done or game.tick < storage.start + 580 then return end
  storage.done = true
  local line = storage.line
  local candles = line and line.valid and line.get_inventory((defines.inventory.crafter_output or defines.inventory.assembling_machine_output)).get_item_count("wax-o-ozokerite-candle") or 0
  check(candles > 0, "the pouring line poured candles in 10 s", tostring(candles))
  write("wax-o-selftest-runtime.txt")
end)
