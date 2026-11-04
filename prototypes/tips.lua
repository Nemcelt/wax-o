-- Tips & Tricks: a Wax-O entry that tells the player where to start, without
-- giving everything away. The title is suggested from the first minute; the
-- other tips appear as the game moves on.

local function has(kind, name) return data.raw[kind] and data.raw[kind][name] end

local function tip(name, order, params)
  if params.needs and not has(params.needs[1], params.needs[2]) then return end
  local trigger
  if params.after then
    if not data.raw.technology[params.after] then return end
    trigger = {type = "research", technology = params.after}
  end
  data:extend({{
    type = "tips-and-tricks-item",
    name = name,
    category = "wax-o",
    order = order,
    indent = params.indent,
    is_title = params.is_title,
    tag = params.tag,
    trigger = trigger,
    starting_status = params.starting_status,
    dependencies = params.dependencies,
  }})
end

data:extend({{type = "tips-and-tricks-item-category", name = "wax-o", order = "0-[wax-o]"}})

tip("wax-o", "a", {is_title = true, tag = "[planet=wax-o]", starting_status = "suggested"})
tip("wax-o-first-candles", "b", {indent = 1, tag = "[item=wax-o-ozokerite-candle]", dependencies = {"wax-o"}})
tip("wax-o-energy", "c", {indent = 1, tag = "[item=wax-o-ozokerite]", after = "wax-o-first-pour", dependencies = {"wax-o"}})
tip("wax-o-power-tip", "c2", {indent = 1, tag = "[item=steam-engine]", after = "steam-power", dependencies = {"wax-o"}})
tip("wax-o-defence-tip", "c3", {indent = 1, tag = "[item=gun-turret]", after = "wax-o-first-pour",
                               needs = {"unit", "wax-o-moth"}, dependencies = {"wax-o"}})
tip("wax-o-fields-tip", "d", {indent = 1, tag = "[item=wax-o-soybean]", after = "automation-science-pack",
                             dependencies = {"wax-o"}})
tip("wax-o-bees-tip", "e", {indent = 1, tag = "[item=wax-o-beehive]", after = "wax-o-fields",
                           needs = {"item", "wax-o-beehive"}, dependencies = {"wax-o"}})
tip("wax-o-departure-tip", "f", {indent = 1, tag = "[item=wax-o-shuttle-silo]", after = "wax-o-hydrogenation",
                                needs = {"item", "wax-o-shuttle-silo"}, dependencies = {"wax-o"}})
