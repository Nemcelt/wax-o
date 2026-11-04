-- Workshop module checks (wired into tools/selftest/control.lua by the integrator).
-- on_init(check, surface): prototypes, labs, curing, wild plants.

local M = {}

function M.on_init(check, surface)
  local items = prototypes.item
  for _, name in pairs({"wax-o-calibrated-wick", "wax-o-dye-chips-rose", "wax-o-workshop-pack",
                        "wax-o-fresh-candle-rose", "wax-o-scented-jar-candle-rose", "wax-o-second-choice-candle"}) do
    check(items[name] ~= nil, "workshop item " .. name)
  end
  local fresh = items["wax-o-fresh-candle-rose"]
  if fresh then
    local ok, ticks = pcall(function() return fresh.get_spoil_ticks() end)
    local result = fresh.spoil_result
    check(ok and ticks and ticks > 0 and result and result.name == "wax-o-scented-jar-candle-rose",
          "fresh candles cure into scented candles", ok and tostring(ticks) or tostring(ticks))
  end
  local lab = prototypes.entity["lab"]
  local accepts = false
  for _, input in pairs(lab and lab.lab_inputs or {}) do if input == "wax-o-workshop-pack" then accepts = true end end
  check(accepts, "labs accept the Workshop pack")
  for _, tech in pairs({"wax-o-wicks", "wax-o-fragrance", "wax-o-colours", "wax-o-curing", "wax-o-recycling", "wax-o-workshop-science"}) do
    check(game.forces.player.technologies[tech] ~= nil, "technology " .. tech)
  end
  local area = {{-160, -160}, {160, 160}}
  local wild = surface.count_entities_filtered{area = area, name = {"wax-o-cotton-plant", "wax-o-lavender-plant",
    "wax-o-jasmine-plant", "wax-o-madder-plant", "wax-o-indigo-plant"}}
  check(wild > 0, "wild workshop plants on the plains", tostring(wild))
end

return M
