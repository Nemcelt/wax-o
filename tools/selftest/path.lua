-- Self-test of prototypes/path.lua: the shuttle's researches unlock no retired
-- recipe, carnauba and dipping wait for the return after Lumen, and both
-- shuttles take the products of their planet's lines.
local M = {}

local function needs(recipe_name, item_name)
  local recipe = prototypes.recipe[recipe_name]
  for _, ingredient in pairs(recipe and recipe.ingredients or {}) do
    if ingredient.name == item_name then return true end
  end
  return false
end

-- Two fluids side by side on the same edge: their pipes would join.
local function touching_connections()
  local found, machines = {}, 0
  for name, proto in pairs(prototypes.get_entity_filtered{{filter = "type", type = {"assembling-machine", "furnace", "boiler"}}}) do
    if string.find(name, "wax-o-", 1, true) or string.find(name, "magneta-", 1, true) then
      machines = machines + 1
      local ends = {}
      for index, box in pairs(proto.fluidbox_prototypes) do
        for _, pipe in pairs(box.pipe_connections) do
          if pipe.connection_type == "normal" then
            local at = pipe.positions[1]
            for _, other in pairs(ends) do
              if other.index ~= index and other.direction == pipe.direction
                 and math.abs(other.x - at.x) + math.abs(other.y - at.y) < 1.5 then found[name] = true end
            end
            table.insert(ends, {index = index, direction = pipe.direction, x = at.x, y = at.y})
          end
        end
      end
    end
  end
  local names = {}
  for name in pairs(found) do table.insert(names, name) end
  return names, machines
end

-- A furnace picks its recipe by what goes in: two recipes with the same
-- ingredient in the same furnace, and one of them can never be made.
local function furnace_clashes()
  local found = {}
  for _, proto in pairs(prototypes.get_entity_filtered{{filter = "type", type = "furnace"}}) do
    for category in pairs(proto.crafting_categories) do
      local made_from = {}
      for name, recipe in pairs(prototypes.get_recipe_filtered{{filter = "category", category = category}}) do
        local input = #recipe.ingredients == 1 and recipe.ingredients[1].name
        if input and made_from[input] then found[made_from[input] .. " / " .. name] = true end
        if input then made_from[input] = name end
      end
    end
  end
  local names = {}
  for name in pairs(found) do table.insert(names, name) end
  return names
end

function M.on_init(check, surface)
  local clashes = furnace_clashes()
  check(#clashes == 0, "no two furnace recipes start from the same ingredient", table.concat(clashes, ", "))
  local touching, machines = touching_connections()
  check(machines > 10 and #touching == 0, "path: no machine has two fluid connections side by side",
        machines .. " machines, touching: " .. table.concat(touching, ", "))
  -- the machines whose recipes mix two fluids take both on the same side
  for _, name in pairs({"wax-o-oil-refinery", "wax-o-hydrogenator", "wax-o-fermenter", "wax-o-biodiesel-reactor", "wax-o-dewaxer"}) do
    local sides, inputs = {}, 0
    for _, box in pairs(prototypes.entity[name].fluidbox_prototypes) do
      if box.production_type == "input" then
        inputs = inputs + 1
        sides[box.pipe_connections[1].direction] = true
      end
    end
    check(inputs == 2 and table_size(sides) == 1, "path: " .. name .. " takes its two fluids on one side")
  end
  local function range(name)
    for _, pipe in pairs(prototypes.entity[name].fluidbox_prototypes[1].pipe_connections) do
      if pipe.connection_type == "underground" then return pipe.max_underground_distance end
    end
  end
  check(range("wax-o-wax-pipe-to-ground") == range("pipe-to-ground"), "path: wax and iron underground pipes reach as far",
        tostring(range("wax-o-wax-pipe-to-ground")))
  -- every research on the way to the departure
  local path, open = {}, {"wax-o-twin-departure"}
  while #open > 0 do
    local tech = prototypes.technology[table.remove(open)]
    if tech and not path[tech.name] then
      path[tech.name] = tech
      for name in pairs(tech.prerequisites) do table.insert(open, name) end
    end
  end
  for name, tech in pairs(path) do
    if tech.hidden then check(false, "path: retired research on the way: " .. name) end
    for _, effect in pairs(tech.effects) do
      local recipe = effect.type == "unlock-recipe" and prototypes.recipe[effect.recipe]
      -- (retired recipes stay unlocked out of sight, for machines in saves)
      if recipe and recipe.hidden and not effect.hidden then
        check(false, "path: " .. name .. " unlocks the retired " .. recipe.name)
      end
    end
  end
  for _, name in pairs({"wax-o-workshop-science", "wax-o-honey-extraction", "wax-o-biofuels", "magneta-flywheels",
                        "magneta-magnetometry", "magneta-ferrofluid", "magneta-high-voltage"}) do
    check(path[name] ~= nil, "path: " .. name .. " leads to the departure")
  end
  -- enriched loam: laid on dry ground, it takes crops like the plains' own loam
  -- (this force has every research: read the prototypes)
  local unlocked_by = {}
  for name, tech in pairs(prototypes.technology) do
    for _, effect in pairs(tech.effects) do
      if effect.type == "unlock-recipe" and effect.recipe == "wax-o-enriched-soil" then table.insert(unlocked_by, name) end
    end
  end
  check(needs("wax-o-enriched-soil", "wax-o-oilcake") and not prototypes.recipe["wax-o-enriched-soil"].enabled
        and #unlocked_by == 1 and unlocked_by[1] == "wax-o-carnauba" and path["wax-o-carnauba"] == nil,
        "path: oilcake makes enriched loam, only after the return from Lumen", table.concat(unlocked_by, ", "))
  local where = {x = 460, y = 460}
  surface.request_to_generate_chunks(where, 1)
  surface.force_generate_chunk_requests()
  local function grows_on(tile)
    local tiles = {}
    for x = -4, 4 do for y = -4, 4 do table.insert(tiles, {name = tile, position = {where.x + x, where.y + y}}) end end
    surface.set_tiles(tiles)
    for _, e in pairs(surface.find_entities({{where.x - 5, where.y - 5}, {where.x + 5, where.y + 5}})) do
      if e.type ~= "character" then e.destroy() end
    end
    return surface.can_place_entity{name = "wax-o-rapeseed-plant", position = {where.x + 0.5, where.y + 0.5}, force = "player",
                                    build_check_type = defines.build_check_type.manual}
  end
  local natural, laid, wax = grows_on("wax-o-fertile-soil"), grows_on("wax-o-enriched-soil"), grows_on("wax-o-poured-wax")
  check(natural and laid and not wax, "path: rapeseed grows on enriched loam as on the plains, not on wax",
        string.format("plains %s, enriched %s, wax %s", tostring(natural), tostring(laid), tostring(wax)))
  for _, name in pairs({"wax-o-carnauba", "wax-o-dipping", "wax-o-coconut", "wax-o-rapeseed-wax"}) do
    check(path[name] == nil, "path: " .. name .. " is not needed to leave")
  end
  for _, name in pairs({"wax-o-carnauba", "wax-o-dipping"}) do
    check(prototypes.technology[name].prerequisites["planet-discovery-wax-o"] ~= nil, "path: " .. name .. " waits for the return")
  end
  for recipe, list in pairs({
    ["wax-o-shuttle-hull"] = {"wax-o-beeswax", "wax-o-coir-composite"},
    ["wax-o-coir-composite"] = {"wax-o-hulls", "wax-o-glycerine"},
    ["wax-o-fresh-candle-rose"] = {"wax-o-braided-wick", "wax-o-scented-soy-wax"},
    ["wax-o-hydrogenator"] = {"magneta-electric-motor", "magneta-thermostat"},
    ["wax-o-shuttle-guidance-magneta"] = {"magneta-magnetometer", "magneta-ferrofluid"},
    ["wax-o-shuttle-silo-magneta"] = {"magneta-flywheel", "magneta-transformer"},
  }) do
    for _, name in pairs(list) do check(needs(recipe, name), "path: " .. recipe .. " takes " .. name) end
  end
end

return M
