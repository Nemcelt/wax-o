-- Magneta's grid (module magneta_grid) checks, wired into tools/selftest/control.lua.
-- on_init(check, surface): items, buildings and their kinds, technologies and
-- their place before the shuttle, transformers in Magneta's silo; a survey of a
-- rich magnetite patch laid on Magneta (else the given surface) makes a map tag.
-- on_tick(check, tick): a flywheel on a powered bench stores energy.

local M = {}
local BENCH = {x = -448, y = 64}  -- a chunk corner (chunk -14, 2)
local flywheel

local function has(list, value)
  for key, entry in pairs(list or {}) do
    if entry == value or key == value or (type(entry) == "table" and (entry.name or entry[1]) == value) then
      return true
    end
  end
  return false
end

local function clear(surface, area)
  for _, entity in pairs(surface.find_entities_filtered{area = area}) do
    if entity.valid and entity.type ~= "character" then entity.destroy() end
  end
  local tile = surface.name == "wax-o" and "wax-o-poured-wax" or "magneta-basalt"
  if not prototypes.tile[tile] then tile = "refined-concrete" end
  local tiles = {}
  for x = area[1][1], area[2][1] - 1 do
    for y = area[1][2], area[2][2] - 1 do table.insert(tiles, {name = tile, position = {x, y}}) end
  end
  surface.set_tiles(tiles)
end

function M.on_init(check, surface)
  local planet = game.planets["magneta"]
  local bench_surface = planet and (planet.surface or planet.create_surface()) or surface
  local entities, items = prototypes.entity, prototypes.item
  for name, kind in pairs({["magneta-flywheel"] = "accumulator", ["magneta-magnetometer"] = "radar",
                           ["magneta-transformer-station"] = "electric-pole"}) do
    check(entities[name] ~= nil and entities[name].type == kind, "grid building " .. name .. " is a " .. kind)
    check(items[name] ~= nil and prototypes.recipe[name] ~= nil, "grid building " .. name .. " has an item and a recipe")
  end
  for _, name in pairs({"magneta-magnetic-bearing", "magneta-transformer"}) do
    check(items[name] ~= nil and prototypes.recipe[name] ~= nil, "grid part " .. name)
  end
  local station = entities["magneta-transformer-station"]
  check(station ~= nil and station.get_max_wire_distance() > 18, "the transformer station reaches further than a substation")

  -- flywheels go on Magneta and Nauvis, on no other planet or satellite
  local sites = {}
  for name, place in pairs(prototypes.space_location) do
    if place.type == "planet" then
      local fits = true
      for _, condition in pairs(entities["magneta-flywheel"].surface_conditions or {}) do
        local value = (place.surface_properties or {})[condition.property]
                      or prototypes.surface_property[condition.property].default_value
        if value < condition.min or value > condition.max then fits = false end
      end
      if fits then table.insert(sites, name) end
    end
  end
  table.sort(sites)
  check(table.concat(sites, ",") == "magneta,nauvis", "flywheels go on Magneta and Nauvis only", table.concat(sites, ","))

  local techs = game.forces.player.technologies
  local shuttle = techs["magneta-shuttle"]
  for _, name in pairs({"magneta-flywheels", "magneta-magnetometry", "magneta-high-voltage"}) do
    local tech = techs[name]
    check(tech ~= nil and has(tech.research_unit_ingredients, "magneta-compass-pack"), "technology " .. name .. " (red + compass)")
    check(shuttle ~= nil and shuttle.prerequisites[name] ~= nil, "magneta-shuttle needs " .. name)
  end
  local silo = prototypes.recipe["wax-o-shuttle-silo-magneta"]
  check(silo == nil or has(silo.ingredients, "magneta-transformer"), "Magneta's shuttle silo takes transformers")

  -- a rich magnetite patch: the survey of its chunk makes one tag
  if entities["magneta-magnetite"] then
    local area = {{BENCH.x, BENCH.y}, {BENCH.x + 32, BENCH.y + 32}}
    bench_surface.request_to_generate_chunks({BENCH.x + 16, BENCH.y + 16}, 1)
    bench_surface.force_generate_chunk_requests()
    clear(bench_surface, area)
    for x = 4, 12 do
      for y = 4, 12 do
        bench_surface.create_entity{name = "magneta-magnetite", position = {BENCH.x + x + 0.5, BENCH.y + y + 0.5},
                                    amount = 10000}
      end
    end
    local made = remote.call("wax-o", "magneta_grid_survey", bench_surface.index, BENCH.x / 32, BENCH.y / 32, "player")
    check(made == 1, "a magnetometer survey tags a rich magnetite field", tostring(made))
    local again = remote.call("wax-o", "magneta_grid_survey", bench_surface.index, BENCH.x / 32, BENCH.y / 32, "player")
    check(again == 0, "a field already tagged is not tagged again", tostring(again))
  end

  -- a flywheel beside a powered substation
  local area = {{BENCH.x + 40, BENCH.y}, {BENCH.x + 56, BENCH.y + 16}}
  bench_surface.request_to_generate_chunks({BENCH.x + 48, BENCH.y + 8}, 1)
  bench_surface.force_generate_chunk_requests()
  clear(bench_surface, area)
  -- the vanilla interface is tertiary, like accumulators, so it would never
  -- charge one: a primary-output source (a field coil, driven by
  -- scripts/magneta.lua on Magneta), or a solar panel elsewhere
  local source = bench_surface.name == "magneta" and "magneta-field-coil" or "solar-panel"
  local made = bench_surface.create_entity{name = source, position = {BENCH.x + 43.5, BENCH.y + 4.5}, force = "player", raise_built = true}
  check(made ~= nil, "grid bench: power source placed (" .. source .. ")")
  local pole = bench_surface.create_entity{name = "substation", position = {BENCH.x + 48, BENCH.y + 4}, force = "player"}
  check(pole ~= nil, "grid bench: substation placed")
  flywheel = bench_surface.create_entity{name = "magneta-flywheel", position = {BENCH.x + 52, BENCH.y + 4},
                                         force = "player"}
  check(flywheel ~= nil, "grid bench: flywheel placed")
end

function M.on_tick(check, tick)
  -- the map is saved after on_init and loaded again for the run: find the
  -- flywheel again (module locals do not survive the load)
  if not (flywheel and flywheel.valid) then
    local planet = game.planets["magneta"]
    local where = planet and planet.surface or game.surfaces[1]
    flywheel = where.find_entities_filtered{name = "magneta-flywheel", limit = 1}[1]
  end
  local stored = flywheel and flywheel.valid and flywheel.energy or 0
  local net = flywheel and flywheel.valid and flywheel.electric_network_id
  check(stored > 0, "the flywheel stores energy", string.format("%.0f J (tick %d, network %s)", stored, tick, tostring(net)))
end

return M
