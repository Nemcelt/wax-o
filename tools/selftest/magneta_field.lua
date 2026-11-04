-- Magneta act III (module magneta_field) checks, wired into tools/selftest/control.lua.
-- on_init(check, surface): items, buildings, categories, technologies, the gate,
-- the labs; builds a powered bench on Magneta (else the given surface) with a sintering
-- furnace and a levitation melter, each fed its inputs.
-- on_tick(check, tick): both made their product.

local M = {}
local INPUT = defines.inventory.crafter_input or defines.inventory.assembling_machine_input
local OUTPUT = defines.inventory.crafter_output or defines.inventory.assembling_machine_output
local BENCH = {x = -400, y = 0}
local machines = {}

local function has(list, value)
  for _, entry in pairs(list or {}) do
    if entry == value or (type(entry) == "table" and (entry.name or entry[1]) == value) then return true end
  end
  return false
end

local function build_bench(check, surface)
  surface.request_to_generate_chunks(BENCH, 1)
  surface.force_generate_chunk_requests()
  local area = {{BENCH.x - 12, BENCH.y - 12}, {BENCH.x + 12, BENCH.y + 12}}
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
  local power = surface.create_entity{name = "electric-energy-interface", position = {BENCH.x - 4, BENCH.y - 5}, force = "player"}
  if power then
    power.power_production = 20000000 / 60
    power.electric_buffer_size = 20000000
  end
  surface.create_entity{name = "substation", position = {BENCH.x, BENCH.y - 5}, force = "player"}
  local steps = {
    {"magneta-sintering-furnace", {BENCH.x - 4, BENCH.y + 1}, "magneta-sintered-magnet", {{"magneta-ndfeb-powder", 20}}},
    {"magneta-levitation-melter", {BENCH.x + 3.5, BENCH.y + 1.5}, "magneta-pure-titanium", {{"duo-stars-titanium-plate", 20}}},
  }
  for _, step in pairs(steps) do
    local machine = surface.create_entity{name = step[1], position = step[2], force = "player"}
    check(machine ~= nil, "act III bench: " .. step[1] .. " placed")
    if machine then
      machine.set_recipe(step[3])
      for _, stack in pairs(step[4]) do
        if prototypes.item[stack[1]] then machine.get_inventory(INPUT).insert{name = stack[1], count = stack[2]} end
      end
      table.insert(machines, {entity = machine, product = step[3]})
    end
  end
end

function M.on_init(check, surface)
  -- the bench stands on Magneta when it exists (its recipes may be kept off Waxo)
  local planet = game.planets["magneta"]
  local bench_surface = planet and (planet.surface or planet.create_surface()) or surface
  local items = prototypes.item
  for _, name in pairs({"magneta-ndfeb-powder", "magneta-sintered-magnet", "magneta-ferrite-core",
                        "magneta-pure-titanium", "magneta-precision-inductor", "magneta-levitron",
                        "magneta-levitation-pack", "magneta-sintering-furnace", "magneta-levitation-melter"}) do
    check(items[name] ~= nil, "act III item " .. name)
  end
  for _, name in pairs({"magneta-sintering-furnace", "magneta-levitation-melter"}) do
    local entity = prototypes.entity[name]
    check(entity ~= nil and entity.electric_energy_source_prototype ~= nil, "electric building " .. name)
  end
  for _, name in pairs({"magneta-sintering", "magneta-levitation-melting"}) do
    check(prototypes.recipe_category[name] ~= nil, "recipe category " .. name)
  end
  check(prototypes.recipe["magneta-precision-inductor"] ~= nil, "recipe magneta-precision-inductor")
  check(prototypes.recipe["magneta-pure-titanium"] ~= nil, "recipe magneta-pure-titanium")
  local lab = prototypes.entity["lab"]
  check(lab ~= nil and has(lab.lab_inputs, "magneta-levitation-pack"), "labs accept the Levitation pack")

  local techs = game.forces.player.technologies
  for _, name in pairs({"magneta-sintering", "magneta-levitation-melting", "magneta-levitation-science",
                        "magneta-precision-inductors"}) do
    check(techs[name] ~= nil, "technology " .. name)
  end
  local first = techs["magneta-sintering"]
  check(first ~= nil and first.prerequisites["planet-discovery-magneta"] ~= nil,
        "act III on Magneta needs the planet discovery")
  local gate = techs["magneta-field-mastery"]
  check(gate ~= nil and gate.prerequisites["magneta-precision-inductors"] ~= nil,
        "field mastery needs the precision inductors")
  check(gate ~= nil and has(gate.research_unit_ingredients, "magneta-levitation-pack"),
        "field mastery is researched with the Levitation pack")

  build_bench(check, bench_surface)
end

function M.on_tick(check, tick)
  for _, entry in pairs(machines) do
    local machine = entry.entity
    local got = machine and machine.valid and machine.get_inventory(OUTPUT).get_item_count(entry.product) or 0
    local status = "?"
    if machine and machine.valid then
      for key, value in pairs(defines.entity_status) do if value == machine.status then status = key end end
    end
    check(got > 0, (machine and machine.valid and machine.name or "?") .. " made " .. entry.product,
          string.format("%g (%s, tick %d)", got, status, tick))
  end
end

return M
