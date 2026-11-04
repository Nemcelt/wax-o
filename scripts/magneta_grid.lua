-- Magneta's grid (module magneta_grid), runtime: magnetic prospection.
-- Each time a magnetometer finishes a sector, the ore under that chunk is
-- weighed. A chunk rich in magnetite or monazite gets a map tag with the ore's
-- icon and the amount, at the heart of the deposit. A field already tagged
-- within MERGE tiles is not tagged again, so a large field gets one or two tags,
-- not one per chunk.
-- remote: remote.call("wax-o", "magneta_grid_survey", surface_index, chunk_x, chunk_y, force_name)
--   surveys one chunk at once (tests); returns the number of tags made.

local M = {}

local MAGNETOMETER = "magneta-magnetometer"
-- ore in one chunk (32 x 32 tiles) worth a tag
local RICH = {["magneta-magnetite"] = 300000, ["magneta-monazite"] = 100000}
local MERGE = 80

local function state()
  storage.magneta_grid = storage.magneta_grid or {tags = {}}
  storage.magneta_grid.tags = storage.magneta_grid.tags or {}
  return storage.magneta_grid
end

--- Tagged positions of one ore, for one force on one surface.
local function tagged(force, surface, ore)
  local tags = state().tags
  local key = force.index .. ":" .. surface.index .. ":" .. ore
  tags[key] = tags[key] or {}
  return tags[key]
end

local function amount_text(amount)
  if amount >= 1000000 then return string.format("%.1fM", amount / 1000000) end
  return string.format("%dk", math.floor(amount / 1000 + 0.5))
end

--- Weighs the ore of one chunk and tags it when it is rich; returns the tags made.
local function survey(surface, force, chunk)
  local area = {{chunk.x * 32, chunk.y * 32}, {chunk.x * 32 + 32, chunk.y * 32 + 32}}
  local names = {}
  for name in pairs(RICH) do
    if prototypes.entity[name] then table.insert(names, name) end
  end
  if #names == 0 then return 0 end
  local found = {}
  for _, entity in pairs(surface.find_entities_filtered{area = area, type = "resource", name = names}) do
    local f = found[entity.name] or {amount = 0, x = 0, y = 0}
    local a = entity.amount
    f.amount, f.x, f.y = f.amount + a, f.x + entity.position.x * a, f.y + entity.position.y * a
    found[entity.name] = f
  end
  local made = 0
  for ore, f in pairs(found) do
    if f.amount >= RICH[ore] then
      local position = {x = f.x / f.amount, y = f.y / f.amount}
      local known = tagged(force, surface, ore)
      local near = false
      for _, p in pairs(known) do
        if (p.x - position.x) ^ 2 + (p.y - position.y) ^ 2 < MERGE * MERGE then near = true break end
      end
      if not near then
        local tag = force.add_chart_tag(surface, {position = position, icon = {type = "item", name = ore},
                                                  text = amount_text(f.amount)})
        if tag then
          table.insert(known, position)
          made = made + 1
        end
      end
    end
  end
  return made
end

local function on_sector_scanned(event)
  local radar = event.radar
  if not (radar and radar.valid and radar.name == MAGNETOMETER) then return end
  survey(radar.surface, radar.force, event.chunk_position)
end

M.on_init = function() state() end
M.on_configuration_changed = function() state() end
M.events = {
  [defines.events.on_sector_scanned] = on_sector_scanned,
}
M.remote = {
  magneta_grid_survey = function(surface_index, chunk_x, chunk_y, force_name)
    local surface = game.surfaces[surface_index]
    local force = game.forces[force_name or "player"]
    if not (surface and force) then return 0 end
    return survey(surface, force, {x = chunk_x, y = chunk_y})
  end,
}

return M
