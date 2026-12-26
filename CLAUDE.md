# Waxo & Magneta (mod `wax-o`)

Player-facing names: the mod is "Waxo & Magneta" (portal and mod list title: "Waxo & Magneta (Duo Stars)"), the candle planet is "Waxo" (renamed from Wax-O on 2026-11-04). Internal names stay `wax-o` / `wax-o-*` (mod name, planet, prototypes) so saves and Duo Stars' tables keep working.

**Since 2026-11-04 this mod holds two twin starting planets: Wax-O (candles, no electricity of its own) and Magneta (magnetic, no fuel, organics or wax). Each player starts on one; they depend on each other through the Duo Relay (shared chest + power). Design: `docs/MAGNETA.md`.**

A candle-making starting planet, made for a professional candle maker. README.md is the player homepage (English, kept in step with docs/portal); docs/DEVELOPMENT.md has the structure and tools (French); tools/CONTRACT.md has module ownership and shared names.

## Wax-O is an add-on of Duo Stars

Read `..\duo-stars\docs\ADDONS.md` first: it is the architecture every planet mod follows.

- Wax-O **requires Duo Stars** (no standalone mode). Duo Stars never names Wax-O; Wax-O declares itself with `DuoStars.register_world{...}` and Duo Stars applies the declaration.
- Journey: act I on Wax-O (start, ~5-6 h) → one-way wax shuttle to Nauvis → act II, the normal Duo Stars game up to Lumen → **act III, back to Wax-O by platform (~3-4 h)** → only then Vulcanus, Fulgora, Gleba.
- Gate: the research "Fonte à cire perdue" (lost-wax casting), done with Wax-O's own science, is required to discover the inner planets.
- Key (planned, milestone 8): titanium parts cast with lost wax (Lumen titanium + Wax-O foundry wax) go into Duo's tier-5 frame.
- The declaration is `prototypes/world.lua`; Logicire keeps the internal names `wax-o-ceresin-belt*`. Wax-O research uses red + the Candle pack (`prototypes/science.lua`), never green.
- Belts: one wax belt only, **Logicire** (30/s, belt + underground + splitter, its own research in the Wax-O tab). Craftable and placeable only on Wax-O. Duo's belts cannot be crafted on Wax-O (they can be brought back in act III).
- Wax-O research uses red science + Wax-O's own pack instead of green, so Nauvis starts as a normal game.
- Research is split into small steps: at most ~5-6 unlocks per technology; early steps are trigger technologies (do something to unlock the next).

## Conventions

- Real-world candle making must be accurate; the candle maker validates the facts.
- Every name starts with `wax-o-`. Code and comments in English; texts in `locale/fr` (first, plain and warm) and `locale/en`.
- `tools\test-load.ps1 -WithDuo` is the reference test (Duo Stars is required).
- Planet pictures (`graphics/planets/*`) are made by `tools/make_planets.py`; do not run the old planet steps of `make_graphics.py` / `make_magneta_world.py`, they would overwrite them.

## State (2026-12-23)

- 0.6.9 (2026-12-26, not published; checked in game by the owner with the QoL mod): the repair turret is now in the optional mod `duo-stars-qol` (`(?)` dependency); the field repair research only exists with it. Load tests pass without it and with it (`tools\test-load.ps1 -WithQol`).
- 0.6.8, published on the portal 2026-12-23 (enemies of Nauvis also wait for the first shuttle before spreading): no hornets on Nauvis; new departure (scripts/shuttle.lua, prototypes/shuttle.lua). Load test passes; boarding, cancelling, flight, cargo and belongings checked on a copy of the owner's save, headless, with players forced as connected. Both take-offs, the flight and the landing seen on screen (one client, solo mode). Left: click the real buttons with a mouse, hear the sounds, try it with two connected players.
