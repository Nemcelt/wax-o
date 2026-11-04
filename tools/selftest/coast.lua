-- Self-test checks of the coast module (wired by the integrator into tools/selftest/control.lua).
-- on_init: the beach and its palms near the landing site; a charcoal kiln is
-- built and fed. on_tick: the kiln made shell charcoal.

local coast = {}

function coast.on_init(check, surface)
  local area = {{-160, -160}, {160, 160}}
  local sand = surface.count_tiles_filtered{area = area, name = "wax-o-coast-sand"}
  check(sand > 0, "coast: shore sand near the landing site", tostring(sand))
  for _, name in pairs({"wax-o-coconut-palm", "wax-o-carnauba-palm"}) do
    local count = surface.count_entities_filtered{area = area, name = name}
    check(count > 0, "coast: wild " .. name, tostring(count))
  end
  for x = 20, 120, 4 do
    local position = {x = x + 0.5, y = -30.5}
    if surface.can_place_entity{name = "wax-o-charcoal-kiln", position = position, force = "player"} then
      local kiln = surface.create_entity{name = "wax-o-charcoal-kiln", position = position, force = "player"}
      kiln.set_recipe("wax-o-shell-charcoal")
      kiln.get_fuel_inventory().insert{name = "wax-o-ozokerite", count = 10}
      kiln.get_inventory(defines.inventory.crafter_input or defines.inventory.assembling_machine_input)
        .insert{name = "wax-o-coconut-shell", count = 10}
      storage.coast_kiln = kiln
      break
    end
  end
  check(storage.coast_kiln ~= nil, "coast: charcoal kiln placed")
end

function coast.on_tick(check, tick)
  local kiln = storage.coast_kiln
  if not (kiln and kiln.valid) or storage.coast_done then return end
  storage.coast_done = true
  local output = kiln.get_inventory(defines.inventory.crafter_output or defines.inventory.assembling_machine_output)
  local count = output.get_item_count("wax-o-shell-charcoal")
  check(count > 0, "coast: the kiln made shell charcoal", tostring(count))
end

return coast
