-- Self-test of the "bees" module: a hive among flowering rapeseed counts
-- the flowers and works faster than its base rate; a hive with no flower stops.
local M = {}

local function free_spot(surface, name, from)
  for radius = 0, 120, 6 do
    for _, d in pairs({{radius, 0}, {0, radius}, {-radius, 0}, {0, -radius}}) do
      local pos = {x = from.x + d[1], y = from.y + d[2]}
      if surface.can_place_entity{name = name, position = pos, force = "player"} then return pos end
    end
  end
end

function M.on_init(check, surface)
  for _, name in pairs({"wax-o-beehive", "wax-o-honey-house", "wax-o-solar-wax-melter", "wax-o-fermenter", "wax-o-wild-hive"}) do
    check(prototypes.entity[name] ~= nil, "bees: entity " .. name)
  end
  for _, name in pairs({"wax-o-honey", "wax-o-mead", "wax-o-ethanol", "wax-o-molten-beeswax"}) do
    check(prototypes.fluid[name] ~= nil, "bees: fluid " .. name)
  end
  local area = {{-160, -160}, {160, 160}}
  check(surface.count_entities_filtered{area = area, name = "wax-o-wild-hive"} > 0, "bees: wild hives on the plains",
        tostring(surface.count_entities_filtered{area = area, name = "wax-o-wild-hive"}))

  local pos = free_spot(surface, "wax-o-beehive", {x = -60.5, y = 60.5})
  local lonely = free_spot(surface, "wax-o-beehive", {x = 60.5, y = -60.5})
  if not (pos and lonely) then check(false, "bees: room for test hives") return end
  local hive = surface.create_entity{name = "wax-o-beehive", position = pos, force = "player", raise_built = true}
  local alone = surface.create_entity{name = "wax-o-beehive", position = lonely, force = "player", raise_built = true}
  -- clear any wild flowers around the lonely hive, plant sixteen rapeseed around the other
  for _, plant in pairs(surface.find_entities_filtered{position = lonely, radius = 13, name = {"wax-o-rapeseed-plant", "wax-o-sunflower-plant"}}) do
    plant.destroy()
  end
  local planted = 0
  for i = 0, 15 do
    local a = i * math.pi / 8
    local r = (i % 2 == 0) and 5 or 8
    local p = {x = pos.x + r * math.cos(a), y = pos.y + r * math.sin(a)}
    local plant = surface.create_entity{name = "wax-o-rapeseed-plant", position = p, force = "neutral"}
    if plant then planted = planted + 1 end
  end
  check(planted > 0, "bees: rapeseed planted around the test hive", tostring(planted))
  for _, h in pairs({hive, alone}) do
    h.set_recipe("wax-o-hive-season")
    h.get_inventory(defines.inventory.crafter_input or defines.inventory.assembling_machine_input)
      .insert{name = "wax-o-empty-frame", count = 10}
  end
  storage.bees_test = {hive = hive, alone = alone, start = game.tick}
end

function M.on_tick(check, tick)
  local t = storage.bees_test
  if not t or t.done or tick < t.start + 580 then return end
  t.done = true
  local flowers = remote.call("wax-o", "bees_hive_flowers", t.hive.unit_number)
  check((flowers or 0) > 0, "bees: the hive counts the flowers around it", tostring(flowers))
  -- base rate: 40 s at speed 0.5 = 80 s per frame, so 10 s alone is 1/8 of a frame
  local progress = t.hive.crafting_progress
  check(progress > 0.2, "bees: flowers speed the hive up", string.format("%.2f of a frame in 10 s", progress))
  local lonely = t.alone.crafting_progress
  -- (the hive works at its base rate until the script's first pass, at most 5 s)
  check(lonely < 0.1, "bees: a hive with no flower stops", string.format("%.2f", lonely))
  local status = t.alone.custom_status
  check(status ~= nil and type(status.label) == "table" and status.label[1] == "wax-o-bees.no-flowers",
        "bees: the stopped hive says it has no flowers")
  check(t.hive.custom_status == nil, "bees: the working hive shows its normal status")
end

return M
