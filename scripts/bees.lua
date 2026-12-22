-- Module "bees": hives that depend on flowers, pollination, and the sun.
--
-- Method (documented for balancing):
-- * Every 5 s each hive counts flowering plants (rapeseed, sunflower) within
--   FLOWER_RADIUS tiles. With none, the hive stops (disabled by script):
--   bees need forage. With some, it works at its base speed, and the script
--   adds crafting progress on top: +1/8 of the base rate per flower, up to
--   MAX_FLOWERS flowers (x4 at most). The bonus is only added while the hive
--   is actually working, and never completes a craft by itself (capped below 1).
-- * Every 10 s each hive pollinates the crops within FLOWER_RADIUS tiles
--   (soy, rapeseed, sunflower): their growth is moved forward by a quarter
--   of the elapsed time, so crops near hives grow 25 % faster.
-- * Every 2 s the solar wax melters follow the sun: they work while the
--   surface is in daylight and stop at night.
-- Hives and melters are tracked when built, and rescanned on configuration change.

local FLOWER_RADIUS = 12
local MAX_FLOWERS = 24
local FLOWERS = {"wax-o-rapeseed-plant", "wax-o-sunflower-plant"}
local CROPS = {"wax-o-soy-plant", "wax-o-rapeseed-plant", "wax-o-sunflower-plant"}
local HIVE, SOLAR = "wax-o-beehive", "wax-o-solar-wax-melter"
local HIVE_TICKS, POLLEN_TICKS, SUN_TICKS = 300, 600, 120

local function state()
  storage.bees = storage.bees or {hives = {}, solar = {}, flowers = {}}
  return storage.bees
end

--- Runs or stops a machine. A stopped one says why (`reason`, a key of
--- [wax-o-bees]) instead of the game's "disabled by script".
local function set_enabled(entity, on, reason)
  local ok = pcall(function() entity.disabled_by_script = not on end)
  if not ok then pcall(function() entity.active = on end) end
  if on then
    entity.custom_status = nil
  else
    entity.custom_status = {diode = defines.entity_status_diode.yellow, label = {"wax-o-bees." .. reason}}
  end
end

local function track(entity)
  if not (entity and entity.valid) then return end
  local s = state()
  if entity.name == HIVE then
    s.hives[entity.unit_number] = entity
  elseif entity.name == SOLAR then
    s.solar[entity.unit_number] = entity
  end
end

local function rescan()
  local s = state()
  s.hives, s.solar = {}, {}
  for _, surface in pairs(game.surfaces) do
    for _, entity in pairs(surface.find_entities_filtered{name = {HIVE, SOLAR}}) do track(entity) end
  end
end

local function on_built(event)
  track(event.entity or event.destination)
end

local function count_flowers(hive)
  return hive.surface.count_entities_filtered{position = hive.position, radius = FLOWER_RADIUS, name = FLOWERS}
end

local function update_hives()
  local s = state()
  for id, hive in pairs(s.hives) do
    if not hive.valid then
      s.hives[id] = nil
      s.flowers[id] = nil
    else
      local flowers = count_flowers(hive)
      s.flowers[id] = flowers
      set_enabled(hive, flowers > 0, "no-flowers")
      local recipe = hive.get_recipe()
      if flowers > 0 and recipe and hive.status == defines.entity_status.working then
        local craft_ticks = recipe.energy * 60 / hive.crafting_speed
        local bonus = HIVE_TICKS / craft_ticks * math.min(flowers, MAX_FLOWERS) / 8
        hive.crafting_progress = math.min(0.99, hive.crafting_progress + bonus)
      end
    end
  end
end

local function pollinate()
  local s = state()
  local tick = game.tick
  for _, hive in pairs(s.hives) do
    if hive.valid and (s.flowers[hive.unit_number] or 0) > 0 then
      for _, plant in pairs(hive.surface.find_entities_filtered{position = hive.position, radius = FLOWER_RADIUS, name = CROPS}) do
        pcall(function()
          if plant.tick_grown > tick then
            plant.tick_grown = math.max(tick, plant.tick_grown - math.floor(POLLEN_TICKS / 4))
          end
        end)
      end
    end
  end
end

local function is_day(surface)
  local ok, darkness = pcall(function() return surface.darkness end)
  if ok and darkness then return darkness < 0.45 end
  local daytime = surface.daytime  -- 0 is noon, 0.5 is midnight
  return daytime < 0.3 or daytime > 0.7
end

local function follow_sun()
  local s = state()
  for id, melter in pairs(s.solar) do
    if not melter.valid then
      s.solar[id] = nil
    else
      set_enabled(melter, is_day(melter.surface), "waits-for-day")
    end
  end
end

local built = {}
for _, name in pairs({"on_built_entity", "on_robot_built_entity", "script_raised_built", "script_raised_revive",
                      "on_space_platform_built_entity", "on_entity_cloned"}) do
  if defines.events[name] then built[defines.events[name]] = on_built end
end

return {
  on_init = function() state() end,
  on_configuration_changed = function() state(); rescan() end,
  events = built,
  on_nth_tick = {
    [HIVE_TICKS] = update_hives,
    [POLLEN_TICKS] = pollinate,
    [SUN_TICKS] = follow_sun,
  },
  remote = {
    -- for tests: the number of flowers a hive last counted (nil if unknown)
    bees_hive_flowers = function(unit_number) return state().flowers[unit_number] end,
    bees_rescan = function() rescan() end,
  },
}
