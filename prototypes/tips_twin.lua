-- Tips & Tricks for the twin planets: the start, the Duo Relay, what each
-- planet needs from the other, Magneta's first steps, the shared research and
-- solo mode. Same model as prototypes/tips.lua: the title is suggested from the
-- first minute, the other tips open as the game moves on. Nothing here when
-- Magneta or the Relay is missing.

local function has(kind, name) return data.raw[kind] and data.raw[kind][name] end

if not (has("planet", "magneta") and has("linked-container", "wax-o-twin-relay")) then return end

local function research(name) return {type = "research", technology = name} end

local function tip(name, order, params)
  for _, need in pairs(params.needs or {}) do
    if not has(need[1], need[2]) then return end
  end
  local trigger = params.trigger
  if params.after then
    if not data.raw.technology[params.after] then return end
    trigger = research(params.after)
  end
  data:extend({{
    type = "tips-and-tricks-item",
    name = name,
    category = "wax-o-twin",
    order = order,
    indent = params.indent,
    is_title = params.is_title,
    tag = params.tag,
    trigger = trigger,
    starting_status = params.starting_status,
    dependencies = params.dependencies,
  }})
end

-- right after Waxo's own category ("0-[wax-o]")
data:extend({{type = "tips-and-tricks-item-category", name = "wax-o-twin", order = "0-[wax-o]-b[twin]"}})

local TITLE = {"wax-o-twin"}

tip("wax-o-twin", "a", {is_title = true, tag = "[planet=wax-o][planet=magneta]", starting_status = "suggested"})

-- the Duo Relay: inventory, then power
tip("wax-o-twin-relay-tip", "b", {indent = 1, tag = "[entity=wax-o-twin-relay]", dependencies = TITLE})
tip("wax-o-twin-power-tip", "b2", {indent = 2, tag = "[item=small-electric-pole]", dependencies = {"wax-o-twin-relay-tip"},
                                  needs = {{"technology", "wax-o-twin-first-contact"}}})

-- what each planet gives the other, and the local fallbacks
tip("wax-o-twin-trade-tip", "c", {indent = 1, tag = "[item=magneta-electric-motor]", dependencies = TITLE,
                                 needs = {{"item", "magneta-electric-motor"}, {"item", "wax-o-cotton-thread"}}})
tip("wax-o-twin-fallback-tip", "c2", {indent = 2, tag = "[item=wax-o-melter]", dependencies = {"wax-o-twin-trade-tip"},
                                     needs = {{"item", "wax-o-melter"}}})

-- Magneta: shown when landing there, or once the first lodestone is mined
-- (research is shared, so the Waxo player learns it at the same time)
local landed = {type = "change-surface", surface = "magneta"}
if data.raw.technology["magneta-first-spark"] then
  landed = {type = "or", triggers = {landed, research("magneta-first-spark")}}
end
tip("wax-o-twin-magneta-tip", "d", {indent = 1, tag = "[planet=magneta]", trigger = landed, dependencies = TITLE})
tip("wax-o-twin-storms-tip", "d2", {indent = 2, tag = "[item=magneta-field-coil]",
                                   trigger = {type = "build-entity", entity = "magneta-field-coil"},
                                   dependencies = {"wax-o-twin-magneta-tip"},
                                   needs = {{"electric-energy-interface", "magneta-field-coil"}}})

-- research: one tree for both; Duo milestones once either planet has its pack
tip("wax-o-twin-research-tip", "e", {indent = 1, tag = "[item=automation-science-pack]", dependencies = TITLE})
local packs = {}
for _, tech in pairs({"wax-o-candle-science", "magneta-compass-science"}) do
  if data.raw.technology[tech] then table.insert(packs, research(tech)) end
end
tip("wax-o-twin-milestones-tip", "e2", {indent = 2, tag = "[item=wax-o-candle-pack][item=magneta-compass-pack]",
                                       trigger = #packs > 0 and {type = "or", triggers = packs} or nil,
                                       dependencies = {"wax-o-twin-research-tip"},
                                       needs = {{"technology", "wax-o-twin-first-contact"}, {"tool", "wax-o-candle-pack"},
                                                {"tool", "magneta-compass-pack"}}})

-- solo mode
tip("wax-o-twin-solo-tip", "f", {indent = 1, tag = "[entity=wax-o-twin-relay]", dependencies = TITLE})
