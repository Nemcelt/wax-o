-- The Wax-O crafting tab and its rows.
local G = "__wax-o__/graphics/"

data:extend({
  {
    type = "item-group",
    name = "wax-o",
    order = "c-wax-o",
    icon = G .. "icons/wax-o.png",
    icon_size = 128,
  },
  {type = "item-subgroup", name = "wax-o-raw", group = "wax-o", order = "a"},
  {type = "item-subgroup", name = "wax-o-crops", group = "wax-o", order = "a2"},
  {type = "item-subgroup", name = "wax-o-oils", group = "wax-o", order = "a3"},
  {type = "item-subgroup", name = "wax-o-chemistry", group = "wax-o", order = "a4"},
  {type = "item-subgroup", name = "wax-o-wax", group = "wax-o", order = "b"},
  {type = "item-subgroup", name = "wax-o-wicks", group = "wax-o", order = "c"},
  {type = "item-subgroup", name = "wax-o-candles", group = "wax-o", order = "d"},
  {type = "item-subgroup", name = "wax-o-machines", group = "wax-o", order = "e"},
  {type = "item-subgroup", name = "wax-o-energy", group = "wax-o", order = "e2"},
  {type = "item-subgroup", name = "wax-o-tiles", group = "tiles", order = "z-wax-o"},
  {type = "recipe-category", name = "wax-o-melting"},
  {type = "recipe-category", name = "wax-o-pouring"},
  {type = "recipe-category", name = "wax-o-hulling"},
  {type = "recipe-category", name = "wax-o-pressing"},
  {type = "recipe-category", name = "wax-o-oil-refining"},
  {type = "recipe-category", name = "wax-o-electrolysis"},
  {type = "recipe-category", name = "wax-o-hydrogenation"},
  {type = "recipe-category", name = "wax-o-winterisation"},
})
