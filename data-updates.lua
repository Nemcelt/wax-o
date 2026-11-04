-- Wax-O, data-updates stage: modules that change other mods' prototypes do it
-- here, after every mod's data.lua (prototypes/<module>_updates.lua when present).
for _, module in pairs({"bees", "coast", "workshop", "logistics", "departure", "magneta", "magneta_enemies", "magneta_logistics", "magneta_grid", "lostwax", "magneta_field", "twin", "exchange"}) do
  local ok, err = pcall(require, "prototypes." .. module .. "_updates")
  if not ok and not string.find(tostring(err), "not found", 1, true) then error(err) end
end
