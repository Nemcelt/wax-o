-- Wax-O machines. Sprites rendered by tools/render.py.
-- Milestone 1: the melter and the pouring line, burner powered, so the first
-- candle needs no electricity. Milestone 2: the oil and vegetable wax chain.
local lib = require("prototypes.lib")
local N, E, S, W = defines.direction.north, defines.direction.east, defines.direction.south, defines.direction.west
local box = lib.fluid_box

lib.machine{
  name = "wax-o-melter", size = 3, order = "a[melter]", burner = true, energy = "150kW",
  categories = {"wax-o-melting"}, light_shift = {-0.9, -1.6},
  -- molten wax leaves through the east side
  fluid_boxes = {box(E, "output", {1, 0})},
}
lib.machine{
  name = "wax-o-pouring-line", size = 3, order = "b[pouring-line]", burner = true, energy = "75kW",
  categories = {"wax-o-pouring"}, light_shift = {0, -0.6},
  -- molten wax and oils come in from the west and north
  fluid_boxes = {box(W, "input", {-1, 0}), box(N, "input", {0, -1})},
}
lib.machine{
  name = "wax-o-huller", size = 2, order = "c[huller]", energy = "60kW",
  categories = {"wax-o-hulling"}, light_shift = {0.5, -1.2},
}
lib.machine{
  name = "wax-o-screw-press", size = 3, order = "d[screw-press]", energy = "120kW",
  categories = {"wax-o-pressing"}, light_shift = {1.0, -1.6},
  fluid_boxes = {box(E, "output", {1, 0})},
}
lib.machine{
  name = "wax-o-oil-refinery", size = 4, order = "e[oil-refinery]", energy = "200kW",
  categories = {"wax-o-oil-refining"}, light_shift = {1.4, -2.2},
  -- one tile between the two inputs: side by side, the oil and water pipes would join
  fluid_boxes = {box(W, "input", {-1.5, -0.5}), box(W, "input", {-1.5, 1.5}), box(E, "output", {1.5, 0.5})},
}
lib.machine{
  name = "wax-o-electrolyser", size = 2, order = "f[electrolyser]", energy = "250kW",
  categories = {"wax-o-electrolysis"}, light_shift = {0.6, -1.0},
  fluid_boxes = {box(W, "input", {-0.5, 0.5}), box(E, "output", {0.5, 0.5})},
}
lib.machine{
  name = "wax-o-hydrogenator", size = 3, order = "g[hydrogenator]", energy = "180kW",
  categories = {"wax-o-hydrogenation"}, light_shift = {-1.0, -1.4},
  -- both inputs on the same side, one tile apart
  fluid_boxes = {box(W, "input", {-1, -1}), box(W, "input", {-1, 1})},
}
lib.machine{
  name = "wax-o-winterisation-tank", size = 3, order = "h[winterisation]", energy = "120kW",
  categories = {"wax-o-winterisation"}, light_shift = {1.0, -1.6},
  fluid_boxes = {box(W, "input", {-1, 0}), box(E, "output", {1, 0})},
}
