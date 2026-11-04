-- Twin module, data-updates stage: every module is loaded now, so the first
-- "Relay link" research can wait for the first duo milestone (exchange module).
local link = data.raw.technology["wax-o-twin-relay-link-1"]
if link and data.raw.technology["wax-o-twin-first-contact"] then
  link.prerequisites = link.prerequisites or {}
  table.insert(link.prerequisites, "wax-o-twin-first-contact")
end
