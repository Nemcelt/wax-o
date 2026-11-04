-- Self-test checks for the magneta_logistics module (wired by the integrator
-- into tools/selftest/control.lua): Magneta's logistics entities exist with
-- near-vanilla stats, their recipes are unlocked by Magneta's research, two
-- coil pylons connect by wire and a shielded crate holds items.
local checks = {}

local ENTITIES = {
  ["magneta-coil-pylon"] = "small-electric-pole", ["magneta-great-pylon"] = "medium-electric-pole",
  ["magneta-aurora-lamp"] = "small-lamp", ["magneta-shielded-crate"] = "wooden-chest",
  ["magneta-shielded-chest"] = "iron-chest", ["magneta-electromagnetic-inserter"] = "inserter",
  ["magneta-basalt-wall"] = "stone-wall",
}
local UNLOCKS = {
  ["magneta-coil-pylon"] = "magneta-first-spark", ["magneta-shielded-crate"] = "magneta-first-spark",
  ["magneta-electromagnetic-inserter"] = "magneta-logistics", ["magneta-aurora-lamp"] = "magneta-logistics",
  ["magneta-shielded-chest"] = "magneta-logistics", ["magneta-basalt-wall"] = "magneta-logistics",
  ["magneta-great-pylon"] = "magneta-motors",
}

function checks.on_init(check, surface)
  for name, vanilla in pairs(ENTITIES) do
    local e, v = prototypes.entity[name], prototypes.entity[vanilla]
    check(e ~= nil and v ~= nil and e.type == v.type, "magneta logistics entity " .. name, e and e.type)
    check(prototypes.item[name] ~= nil and game.forces.player.recipes[name] ~= nil, "item and recipe " .. name)
  end
  for _, pair in pairs({{"magneta-coil-pylon", "small-electric-pole"}, {"magneta-great-pylon", "medium-electric-pole"}}) do
    local e, v = prototypes.entity[pair[1]], prototypes.entity[pair[2]]
    if e and v then
      check(e.get_max_wire_distance() == v.get_max_wire_distance()
            and e.get_supply_area_distance() == v.get_supply_area_distance(),
            pair[1] .. " reaches like " .. pair[2], e.get_max_wire_distance() .. " / " .. e.get_supply_area_distance())
    end
  end
  local chest_inv = defines.inventory.chest
  local crate, chest = prototypes.entity["magneta-shielded-crate"], prototypes.entity["magneta-shielded-chest"]
  if crate and chest then
    check(crate.get_inventory_size(chest_inv) == prototypes.entity["wooden-chest"].get_inventory_size(chest_inv)
          and chest.get_inventory_size(chest_inv) == prototypes.entity["iron-chest"].get_inventory_size(chest_inv),
          "shielded crate and chest hold as much as wood and iron")
  end
  for recipe, tech in pairs(UNLOCKS) do
    local found = false
    local t = prototypes.technology[tech]
    for _, effect in pairs(t and t.effects or {}) do
      if effect.type == "unlock-recipe" and effect.recipe == recipe then found = true end
    end
    check(found, recipe .. " unlocked by " .. tech)
  end
  for _, tech in pairs({"magneta-first-spark", "magneta-motors", "magneta-logistics"}) do
    local t = prototypes.technology[tech]
    check(t ~= nil and #t.effects <= 6, tech .. ": at most 6 unlocks", t and tostring(#t.effects))
  end

  -- two pylons wired together, a crate that takes items
  local origin = surface.find_non_colliding_position("magneta-shielded-chest", {x = 40, y = -40}, 60, 1)
  if not origin then check(false, "room for the magneta logistics test") return end
  local a = surface.create_entity{name = "magneta-coil-pylon", position = {origin.x, origin.y}, force = "player"}
  local b = surface.create_entity{name = "magneta-coil-pylon", position = {origin.x + 6, origin.y}, force = "player"}
  local connected = false
  if a and b then
    local ca = a.get_wire_connector(defines.wire_connector_id.pole_copper, true)
    local cb = b.get_wire_connector(defines.wire_connector_id.pole_copper, true)
    connected = ca.is_connected_to(cb) or ca.connect_to(cb)
  end
  check(connected, "two coil pylons connect by wire")
  local box = surface.create_entity{name = "magneta-shielded-crate", position = {origin.x + 2, origin.y + 2}, force = "player"}
  check(box ~= nil and box.insert({name = "iron-plate", count = 50}) == 50, "a shielded crate takes items")
end

return checks
