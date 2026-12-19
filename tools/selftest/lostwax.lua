-- Self-test of the "lostwax" module (act III): prototypes, labs, the gate,
-- and three machines on the powered bench, each fed directly: the vacuum
-- column (crude oil -> slack wax), the dewaxer (slack wax -> paraffin) and the
-- foundry (foundry wax -> patterns). Checked at the end of the run.
local M = {}

local INPUT = defines.inventory.crafter_input or defines.inventory.assembling_machine_input
local OUTPUT = defines.inventory.crafter_output or defines.inventory.assembling_machine_output

local ITEMS = {"wax-o-slack-wax", "wax-o-paraffin", "wax-o-petrolatum", "wax-o-microcrystalline-wax", "wax-o-foundry-wax",
               "wax-o-wax-pattern", "wax-o-wax-tree", "wax-o-ceramic-shell", "wax-o-titanium-casting",
               "wax-o-sculpted-candle", "wax-o-chandler-pack"}
local TECHS = {"wax-o-paraffin-refining", "wax-o-foundry-wax", "wax-o-chandler-science", "wax-o-investment-casting"}

local function has(list, name)
  for _, value in pairs(list or {}) do
    if value == name or (type(value) == "table" and (value.name == name or value[1] == name)) then return true end
  end
  return false
end

local function find_spot(surface, name, bench)
  for dy = 12, 17 do
    for dx = -26, 26, 2 do
      local position = {x = bench.x + dx + 0.5, y = bench.y + dy + 0.5}
      if surface.can_place_entity{name = name, position = position, force = "player"} then return position end
    end
  end
end

local function build(surface, bench, name, recipe, items, fluids)
  local position = find_spot(surface, name, bench)
  if not position then return nil end
  local machine = surface.create_entity{name = name, position = position, force = "player"}
  if not machine then return nil end
  machine.set_recipe(recipe)
  for item_name, count in pairs(items) do machine.get_inventory(INPUT).insert{name = item_name, count = count} end
  for fluid_name, amount in pairs(fluids) do machine.insert_fluid{name = fluid_name, amount = amount} end
  return machine
end

function M.on_init(check, surface, bench)
  for _, name in pairs(ITEMS) do check(prototypes.item[name] ~= nil, "lostwax: item " .. name) end
  for _, name in pairs({"wax-o-vacuum-column", "wax-o-dewaxer", "wax-o-lost-wax-foundry"}) do
    check(prototypes.entity[name] ~= nil, "lostwax: building " .. name)
  end
  local force = game.forces.player
  for _, name in pairs(TECHS) do check(force.technologies[name] ~= nil, "lostwax: technology " .. name) end

  local lab = prototypes.entity["lab"]
  check(lab ~= nil and has(lab.lab_inputs, "wax-o-chandler-pack"), "lostwax: labs accept the Chandler pack")

  -- The oils of the vacuum column come from Nauvis in barrels (rockets carry no fluid):
  -- the barrels must exist and be emptied on Wax-O.
  local wax_o = game.surfaces["wax-o"]
  for _, fluid in pairs({"crude-oil", "light-oil", "heavy-oil"}) do
    local empty = prototypes.recipe["empty-" .. fluid .. "-barrel"]
    local allowed = empty ~= nil and wax_o ~= nil
    for _, c in pairs(allowed and empty.surface_conditions or {}) do
      local value = wax_o.get_property(c.property)
      if (c.min and value < c.min) or (c.max and value > c.max) then allowed = false end
    end
    check(prototypes.item[fluid .. "-barrel"] ~= nil and allowed, "lostwax: " .. fluid .. " reaches Wax-O in barrels")
  end

  local gate = prototypes.technology["wax-o-lost-wax-casting"]
  if gate then
    check(gate.prerequisites["wax-o-investment-casting"] ~= nil, "lostwax: the gate needs investment casting")
    check(has(gate.research_unit_ingredients, "wax-o-chandler-pack"), "lostwax: the gate is researched with the Chandler pack")
  end

  local casting = prototypes.recipe["wax-o-titanium-casting"]
  check(casting ~= nil and has(casting.ingredients, "wax-o-ceramic-shell"), "lostwax: titanium casting pours a ceramic shell")
  if prototypes.item["duo-stars-titanium-plate"] then
    local any = false
    for _, name in pairs({"wax-o-titanium-casting", "wax-o-titanium-casting-pure"}) do
      local r = prototypes.recipe[name]
      if r and (has(r.ingredients, "duo-stars-titanium-plate") or has(r.ingredients, "magneta-pure-titanium")) then any = true end
    end
    check(any, "lostwax: castings are made of titanium")
  end

  if surface.name ~= "wax-o" or not bench then return end
  storage.lostwax_selftest = {
    column = build(surface, bench, "wax-o-vacuum-column", "wax-o-vacuum-distillation", {}, {["crude-oil"] = 400}),
    dewaxer = build(surface, bench, "wax-o-dewaxer", "wax-o-deoil-slack-wax", {["wax-o-slack-wax"] = 20}, {["light-oil"] = 100}),
    foundry = build(surface, bench, "wax-o-lost-wax-foundry", "wax-o-wax-pattern", {["wax-o-foundry-wax"] = 20}, {}),
  }
  for key, machine in pairs(storage.lostwax_selftest) do
    check(machine ~= nil and machine.valid, "lostwax: bench " .. key .. " placed")
  end
end

local EXPECTED = {column = "wax-o-slack-wax", dewaxer = "wax-o-paraffin", foundry = "wax-o-wax-pattern"}

function M.on_tick(check, tick)
  local bench = storage.lostwax_selftest
  if not bench then return end
  for key, product in pairs(EXPECTED) do
    local machine = bench[key]
    if machine and machine.valid then
      local count = machine.get_inventory(OUTPUT).get_item_count(product)
      check(count > 0, "lostwax: " .. key .. " made " .. product, tostring(count) .. " after " .. tostring(tick) .. " ticks")
    end
  end
end

return M
