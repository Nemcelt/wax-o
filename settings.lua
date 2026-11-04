-- Waxo & Magneta is made for two players, one per planet. Solo mode lets one
-- player play both, crossing from one planet to the other through the Relay.
data:extend({
  {
    type = "bool-setting",
    name = "wax-o-solo-mode",
    setting_type = "runtime-global",
    default_value = false,
    order = "a[solo]",
  },
})
