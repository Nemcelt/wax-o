-- Self-test for tools/test-load.ps1.
-- On a new map: checks the Wax-O surface (ores, rushes, water, wax ground,
-- fields), the starting recipes and technologies, builds a melter feeding a
-- pouring line, and a powered test bench with one machine per step of the
-- vegetable wax chain, each fed its inputs directly.
-- While the map runs (benchmark): checks every machine made its product.
-- Modules add their own checks in tools/selftest/<module>.lua (see tools/CONTRACT.md).

local lines = {}
local function check(ok, label, detail)
  table.insert(lines, (ok and "OK   " or "FAIL ") .. label .. (detail and (": " .. detail) or ""))
end

local function write(file)
  helpers.write_file(file, table.concat(lines, "\n") .. "\n")
  lines = {}
end

local INPUT = defines.inventory.crafter_input or defines.inventory.assembling_machine_input
local OUTPUT = defines.inventory.crafter_output or defines.inventory.assembling_machine_output

-- A module's checks run only when the module is loaded (one of its prototypes exists).
local MARKERS = {bees = "wax-o-beehive", coast = "wax-o-coconut-palm", workshop = "wax-o-cotton-plant",
                 logistics = "wax-o-ceresin-belt-splitter", departure = "wax-o-shuttle-silo",
                 magneta = "magneta-field-coil", twin = "wax-o-twin-relay-wax-o", exchange = "wax-o-induction-melter", path = "wax-o-shuttle-silo",
                 magneta_enemies = "magneta-filing-crawler", magneta_logistics = "magneta-coil-pylon",
                 lostwax = "wax-o-lost-wax-foundry", magneta_field = "magneta-levitation-melter",
                 magneta_grid = "magneta-flywheel"}
local modules = {}
for _, name in pairs({"bees", "coast", "workshop", "logistics", "departure", "magneta", "magneta_enemies", "magneta_logistics", "magneta_grid", "lostwax", "magneta_field", "twin", "exchange", "path"}) do
  local ok, module = pcall(require, name)
  if ok and type(module) == "table" then modules[name] = module end
end
local function active_modules()
  local list = {}
  for name, module in pairs(modules) do
    if prototypes.entity[MARKERS[name]] then list[name] = module end
  end
  return list
end

local function place_line(surface)
  for radius = 8, 80, 4 do
    for _, offset in pairs({{radius, 0}, {0, radius}, {-radius, 0}, {0, -radius}, {radius, radius}, {-radius, -radius}}) do
      local melter_pos = {x = offset[1] + 0.5, y = offset[2] + 0.5}
      local line_pos = {x = melter_pos.x + 3, y = melter_pos.y}
      if surface.can_place_entity{name = "wax-o-melter", position = melter_pos, force = "player"}
        and surface.can_place_entity{name = "wax-o-pouring-line", position = line_pos, force = "player"} then
        local melter = surface.create_entity{name = "wax-o-melter", position = melter_pos, force = "player"}
        local line = surface.create_entity{name = "wax-o-pouring-line", position = line_pos, force = "player"}
        return melter, line
      end
    end
  end
end

-- A flat, powered test bench far from the landing site.
local BENCH = {x = 400, y = 0}
local function bench(surface)
  surface.request_to_generate_chunks(BENCH, 2)
  surface.force_generate_chunk_requests()
  local area = {{BENCH.x - 30, BENCH.y - 20}, {BENCH.x + 30, BENCH.y + 20}}
  for _, entity in pairs(surface.find_entities_filtered{area = area}) do
    if entity.valid and entity.type ~= "character" then entity.destroy() end
  end
  local tiles = {}
  for x = area[1][1], area[2][1] - 1 do
    for y = area[1][2], area[2][2] - 1 do table.insert(tiles, {name = "wax-o-poured-wax", position = {x, y}}) end
  end
  surface.set_tiles(tiles)
  local power = surface.create_entity{name = "electric-energy-interface", position = {BENCH.x, BENCH.y - 10}, force = "player"}
  power.power_production = 100000000 / 60
  power.electric_buffer_size = 100000000
  for _, dx in pairs({-16, 0, 16}) do
    for _, dy in pairs({-8, 8}) do
      surface.create_entity{name = "substation", position = {BENCH.x + dx, BENCH.y + dy}, force = "player"}
    end
  end
end

-- One machine per step, fed directly: {machine, recipe, items, fluids, expected item or fluid}
local CHAIN = {
  {"wax-o-huller", "wax-o-dehull-soybean", {{"wax-o-soybean", 20}}, {}, {item = "wax-o-dehulled-soybean"}},
  {"wax-o-screw-press", "wax-o-press-rapeseed", {{"wax-o-rapeseed", 20}}, {}, {fluid = "wax-o-crude-rapeseed-oil"}},
  {"wax-o-oil-refinery", "wax-o-refine-rapeseed-oil", {{"wax-o-bleaching-earth", 5}},
   {{"wax-o-crude-rapeseed-oil", 200}, {"water", 200}}, {fluid = "wax-o-rapeseed-oil"}},
  {"wax-o-biodiesel-reactor", "wax-o-shuttle-fuel", {{"iron-plate", 10}}, {{"wax-o-biodiesel", 200}},
   {item = "wax-o-shuttle-fuel"}},
  {"wax-o-electrolyser", "wax-o-electrolysis", {}, {{"water", 200}}, {fluid = "wax-o-hydrogen"}},
  {"wax-o-hydrogenator", "wax-o-hydrogenate-soy-oil", {{"wax-o-copper-catalyst", 5}},
   {{"wax-o-soy-oil", 200}, {"wax-o-hydrogen", 200}}, {item = "wax-o-soy-wax"}},
}

local function build_chain(surface)
  storage.chain = {}
  local x = BENCH.x - 24
  for _, step in pairs(CHAIN) do
    local machine = surface.create_entity{name = step[1], position = {x, BENCH.y}, force = "player"}
    if machine then
      machine.set_recipe(step[2])
      for _, stack in pairs(step[3]) do machine.get_inventory(INPUT).insert{name = stack[1], count = stack[2]} end
      for _, fluid in pairs(step[4]) do machine.insert_fluid{name = fluid[1], amount = fluid[2]} end
    end
    check(machine ~= nil, "test bench: " .. step[1] .. " placed")
    table.insert(storage.chain, {entity = machine, step = step})
    x = x + 8
  end
end

-- Rows for the pipes and walls picture: Duo Stars' own next to the wax and
-- basalt versions (each row: entity name, kind).
local WALL_ROWS = {
  {"pipe", "pipe"}, {"wax-o-wax-pipe", "pipe"},
  {"stone-wall", "wall"}, {"wax-o-wax-brick-wall", "wall"}, {"magneta-basalt-wall", "wall"},
}
local WALLS = {x = 400, y = -80}

local function build_walls(surface)
  local tiles = {}
  for x = -10, 10 do
    for y = -8, 8 do table.insert(tiles, {name = "refined-concrete", position = {WALLS.x + x, WALLS.y + y}}) end
  end
  surface.set_tiles(tiles)
  for row, spec in pairs(WALL_ROWS) do
    local y = WALLS.y - 6 + (row - 1) * 3
    if prototypes.entity[spec[1]] then
      for x = -6, 6 do
        surface.create_entity{name = spec[1], position = {WALLS.x + x, y}, force = "player"}
      end
      -- a corner and an end piece
      surface.create_entity{name = spec[1], position = {WALLS.x + 6, y + 1}, force = "player"}
    end
  end
end

script.on_init(function()
  local surface = game.surfaces["wax-o"]
  check(surface ~= nil, "Wax-O surface exists")
  if not surface then write("wax-o-selftest.txt") return end
  local area = {{-128, -128}, {128, 128}}
  local wanted = {"wax-o-ozokerite", "iron-ore", "copper-ore", "stone", "wax-o-rushes",
                  "wax-o-soy-plant", "wax-o-rapeseed-plant"}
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
  -- rushes can be farmed: the rush is the seed, the plant grows on fertile soil only
  local rush_seed = prototypes.item["wax-o-rush"].plant_result
  check(rush_seed and rush_seed.name == "wax-o-rush-plant", "the rush is planted as wax-o-rush-plant")
  check(surface.count_entities_filtered{area = area, name = "wax-o-rush-plant"} == 0, "no cultivated rush on the map")
  local function rush_spot(tile)
    local found = surface.find_tiles_filtered{area = area, name = tile, limit = 200}
    for _, t in pairs(found) do
      local pos = {t.position.x + 0.5, t.position.y + 0.5}
      if surface.can_place_entity{name = "wax-o-rush-plant", position = pos, build_check_type = defines.build_check_type.manual} then
        return true
      end
    end
    return false
  end
  check(rush_spot("wax-o-fertile-soil"), "rushes can be planted on fertile soil")
  check(not rush_spot("wax-o-marbled-wax"), "rushes cannot be planted on marbled wax")
  for _, name in pairs({"wax-o-marbled-wax", "wax-o-poured-wax", "wax-o-waxy-rock", "wax-o-fertile-soil", "water"}) do
    local count = surface.count_tiles_filtered{area = area, name = name}
    check(count > 0, "tile " .. name, tostring(count))
  end
  local spawn = game.forces.player.get_spawn_position(surface)
  check(spawn ~= nil, "player spawn on Wax-O", serpent.line(spawn))
  local force = game.forces.player
  -- the first steps are trigger technologies: their recipes start locked
  local STEPS = {
    ["wax-o-fossil-wax"] = {"wax-o-melter", "wax-o-melt-ozokerite"},
    ["wax-o-rushlights"] = {"wax-o-rush-wick", "wax-o-rush-pole"},
    ["wax-o-first-pour"] = {"wax-o-pouring-line", "wax-o-ozokerite-candle"},
    ["wax-o-candle-making"] = {"wax-o-wax-inserter"},
    ["wax-o-logicire"] = {"wax-o-ceresin-belt", "wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter"},
  }
  for tech, recipes in pairs(STEPS) do
    local t = force.technologies[tech]
    check(t and t.prototype.research_trigger ~= nil, "trigger technology " .. tech)
    for _, recipe in pairs(recipes) do
      local unlocked = false
      for _, e in pairs(t and t.prototype.effects or {}) do if e.recipe == recipe then unlocked = true end end
      check(force.recipes[recipe] and not force.recipes[recipe].enabled and unlocked,
            recipe .. " starts locked, unlocked by " .. tech)
    end
  end
  local red_prereqs = prototypes.technology["automation-science-pack"].prerequisites
  check(red_prereqs["wax-o-candle-making"] ~= nil, "red science needs candle making")
  for _, tech in pairs({"wax-o-fields", "wax-o-oil-refining", "wax-o-hydrogenation"}) do
    check(force.technologies[tech] ~= nil, "technology " .. tech)
  end

  -- planet kits are given on landing (scripts/twin.lua), no longer through freeplay
  if remote.interfaces["freeplay"] then
    local kit = remote.call("freeplay", "get_created_items")
    check(not kit["wax-o-ceresin-belt"] and not kit["wax-o-melter"], "freeplay kit: no Wax-O items (planet kits come on landing)")
  end
  -- Wax-O as a Duo Stars add-on (prototypes/world.lua, ..\duo-stars\docs\ADDONS.md)
  check(script.active_mods["duo-stars"] ~= nil, "Duo Stars is loaded")
  local PROPERTY = "duo-stars-world-wax-o"
  check(surface.get_property(PROPERTY) == 1, "Wax-O has its world property", tostring(surface.get_property(PROPERTY)))
  local function condition(conditions, key)
    for _, c in pairs(conditions or {}) do
      if c.property == PROPERTY then return key == "min" and c.min or c.max end
    end
  end
  for _, name in pairs({"wax-o-ceresin-belt", "wax-o-ceresin-belt-underground", "wax-o-ceresin-belt-splitter"}) do
    check(condition(prototypes.recipe[name].surface_conditions, "min") == 1, "recipe " .. name .. " only on Wax-O")
    check(condition(prototypes.entity[name].surface_conditions, "min") == 1, "entity " .. name .. " only on Wax-O")
  end
  for _, name in pairs({"transport-belt", "underground-belt", "splitter", "fast-transport-belt"}) do
    local recipe = prototypes.recipe[name]
    check(recipe and condition(recipe.surface_conditions, "max") == 0, "recipe " .. name .. " not on Wax-O")
  end
  check(force.recipes["wax-o-ceresin-belt"].prototype.surface_conditions ~= nil, "Logicire recipe has conditions")
  local discovery = prototypes.technology["planet-discovery-wax-o"]
  check(discovery and discovery.prerequisites["duo-stars-lumen-survey"] ~= nil, "back to Wax-O after Lumen")
  for _, name in pairs({"planet-discovery-vulcanus", "planet-discovery-fulgora", "planet-discovery-gleba",
                        "duo-stars-cendre-discovery", "duo-stars-ion-discovery", "duo-stars-muta-discovery"}) do
    local tech = prototypes.technology[name]
    check(tech and tech.prerequisites["wax-o-lost-wax-casting"] ~= nil, name .. " needs lost-wax casting")
  end
  for name, tech in pairs(prototypes.technology) do
    if name:find("^wax%-o%-") then
      for _, ingredient in pairs(tech.research_unit_ingredients or {}) do
        -- act III (back on Waxo after Lumen, with space science) may use green
        local act3 = false
        for _, i in pairs(tech.research_unit_ingredients or {}) do
          if i.name == "space-science-pack" then act3 = true end
        end
        if ingredient.name == "logistic-science-pack" and not act3 then
          check(false, "no green science on Wax-O: " .. name)
        end
      end
      local unlocks = 0
      for _, e in pairs(tech.effects) do if e.type == "unlock-recipe" and not e.hidden then unlocks = unlocks + 1 end end
      if name ~= "wax-o-curing" and name ~= "wax-o-colours" and name ~= "wax-o-biofuels" then
        check(unlocks <= 7, "small research step: " .. name, tostring(unlocks))
      end
    end
  end

  local melter, line = place_line(surface)
  check(melter and line, "melter and pouring line placed")
  if melter and line then
    melter.set_recipe("wax-o-melt-ozokerite")
    line.set_recipe("wax-o-ozokerite-candle")
    melter.get_fuel_inventory().insert{name = "wax-o-ozokerite", count = 10}
    line.get_fuel_inventory().insert{name = "wax-o-rush", count = 10}
    melter.get_inventory(INPUT).insert{name = "wax-o-ozokerite", count = 20}
    line.get_inventory(INPUT).insert{name = "wax-o-rush-wick", count = 5}
    storage.line = line
  end
  -- the bench needs every Wax-O recipe: research them all
  for name, tech in pairs(force.technologies) do
    if string.find(name, "^wax%-o%-") then tech.researched = true end
  end
  bench(surface)
  build_chain(surface)
  build_walls(surface)
  for name, module in pairs(active_modules()) do
    if module.on_init then
      local ok, err = pcall(module.on_init, check, surface, BENCH)
      check(ok, "module self-test " .. name .. " ran", ok and nil or tostring(err))
    end
  end
  storage.start = game.tick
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
    {"wax-o-bench.png", {x = BENCH.x, y = BENCH.y}, 0.6, 0.0},
    {"wax-o-walls.png", {x = WALLS.x, y = WALLS.y}, 1, 0.0},
  }
  for _, shot in pairs(shots) do
    game.take_screenshot{surface = surface, position = shot[2], resolution = {1920, 1080}, zoom = shot[3],
                         daytime = shot[4], path = shot[1], show_entity_info = false, anti_alias = true}
  end
  -- Magneta: a few of its buildings on its own ground (graphics runs only).
  local planet = game.planets["magneta"]
  if not planet then return end
  local magneta = planet.surface or planet.create_surface()
  magneta.request_to_generate_chunks({0, 0}, 3)
  magneta.force_generate_chunk_requests()
  local area = {{-22, -12}, {22, 12}}
  for _, entity in pairs(magneta.find_entities_filtered{area = area}) do
    if entity.valid and entity.type ~= "character" then entity.destroy() end
  end
  local layout = {
    {"magneta-induction-furnace", -12, -4}, {"magneta-coil-winder", -4, -4}, {"magneta-magnetizer", 4, -4},
    {"magneta-sintering-furnace", 12, -4}, {"magneta-levitation-melter", -11, 5}, {"magneta-field-coil", 0, 5}, {"magneta-big-field-coil", -4.5, 5.5},
    {"magneta-flywheel", 6, 5}, {"magneta-magnetometer", 11, 5}, {"magneta-aurora-lamp", -16, 0},
    {"magneta-great-pylon", 16, 0},
  }
  for _, spec in pairs(layout) do
    if prototypes.entity[spec[1]] then
      magneta.create_entity{name = spec[1], position = {spec[2], spec[3]}, force = "player"}
    end
  end
  for _, shot in pairs({{"magneta-day.png", 0.0}, {"magneta-night.png", 0.5}}) do
    game.take_screenshot{surface = magneta, position = {0, 0}, resolution = {1920, 1080}, zoom = 1.5,
                         daytime = shot[2], path = shot[1], show_entity_info = false, anti_alias = true}
  end
end

script.on_event(defines.events.on_tick, function()
  if storage.start and not storage.shot and game.tick >= storage.start + 300 and #game.connected_players > 0 then
    storage.shot = true
    screenshots()
  end
  if storage.start and not storage.done then
    -- modules that measure something over time
    for name, module in pairs(active_modules()) do
      if module.every_tick then
        local ok, err = pcall(module.every_tick, game.tick - storage.start)
        if not ok then check(false, "module tick " .. name, tostring(err)) end
      end
    end
  end
  if not storage.start or storage.done or game.tick < storage.start + 580 then return end
  storage.done = true
  -- modules check their results once, at the end of the run
  for name, module in pairs(active_modules()) do
    if module.on_tick then
      local ok, err = pcall(module.on_tick, check, game.tick - storage.start)
      if not ok then check(false, "module runtime check " .. name, tostring(err)) end
    end
  end
  -- only Wax-O's own enemies on Wax-O
  local strangers = 0
  for _, entity in pairs(game.surfaces["wax-o"].find_entities_filtered{force = "enemy", type = {"unit-spawner", "turret", "unit"}}) do
    if not string.find(entity.name, "^wax%-o%-") then strangers = strangers + 1 end
  end
  check(strangers == 0, "no biter, spitter or worm on Wax-O", tostring(strangers))
  local line = storage.line
  local candles = line and line.valid and line.get_inventory(OUTPUT).get_item_count("wax-o-ozokerite-candle") or 0
  check(candles > 0, "the pouring line poured candles in 10 s", tostring(candles))
  for _, entry in pairs(storage.chain or {}) do
    local machine, want = entry.entity, entry.step[5]
    local got = 0
    if machine and machine.valid then
      got = want.item and machine.get_inventory(OUTPUT).get_item_count(want.item) or machine.get_fluid_count(want.fluid)
    end
    local status = "?"
    if machine and machine.valid then
      for key, value in pairs(defines.entity_status) do if value == machine.status then status = key end end
    end
    check(got > 0, entry.step[1] .. " made " .. (want.item or want.fluid), string.format("%g (%s)", got, status))
  end
  write("wax-o-selftest-runtime.txt")
end)
