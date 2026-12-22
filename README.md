![Waxo & Magneta](docs/portal/images/banner.jpg)

**Two twin starting planets for [Duo Stars](https://github.com/Nemcelt/Duo-stars), made to be played together.** One player starts on Waxo, the candle planet of fire and wax; the other on Magneta, the magnetic planet of aurora and current. Neither can make it alone.

> **Early development.** Waxo & Magneta is played and tested by its authors, but it has not been through a full playthrough yet. Expect balance changes and the odd bug, and keep backups of your saves.

## Install

Waxo & Magneta is a planet add-on of **Duo Stars**: it does not run on its own. Install it from the **official Factorio mod portal**, not from this repository:

1. In Factorio, open **Mods**, then **Install**, and search for **Waxo & Magneta**. Or download it from [mods.factorio.com/mod/wax-o](https://mods.factorio.com/mod/wax-o) while logged in.
2. Duo Stars and its three graphics mods are required and installed with it.
3. Enable **Space Age**, **Quality** and **Elevated Rails** (they come with Space Age), then start a **new game**.

This repository holds the source code; the mod on the portal is the one to play. **New games only**: added to an existing save, the mod sends every player back to the planet choice.

**Playing together.** Only the host needs to install anything: when you join a multiplayer game, Factorio offers to download the same mods and versions from the portal. Made for two players; the **solo mode** map setting lets one player run both planets.

## Two planets, two players

At the start, the first player chooses Waxo or Magneta and the next one lands on the other. Each player respawns on their own planet until you leave together for Nauvis.

**Waxo makes no electricity. Magneta has no fuel, no organics and no wax.** Each planet needs parts from the other: Waxo builds its machines with Magneta's motors, magnets and thermostats, Magneta works better with Waxo's thread, wax and grease. Four duo milestones need both science packs. Even the shuttles to Nauvis need a part from the other planet: you leave together.

## Waxo, the candle planet

![The Waxo landing site, by day and by night](docs/portal/images/waxo.jpg)

Warm and fertile, its ground made of wax that softens by day and sets again at night. No coal, no oil: you start with fossil wax (ozokerite) and rushes.

- Mine ozokerite, gather rushes for wicks, melt the wax and pour your first candles.
- Grow plants, keep bees, refine your waxes, all with fire-powered machines whose flames light up the night.
- Research with red science and Waxo's own **Candle pack**. Early steps are small and unlocked by doing: mining, gathering, building, pouring.
- **Logicire**, a wax belt (30/s) that only exists on Waxo.

Every candle-making step follows real craft, checked by a professional candle maker.

![Waxo machines](docs/portal/images/machines-waxo.jpg)

## Magneta, the planet of current

![Magneta machines on black sand](docs/portal/images/magneta.jpg)

A huge magnetic field: a green and violet aurora shines day and night over dunes of black sand, ferrofluid lakes bristle with spikes and lodestones stand everywhere. Nothing burns here, but there is no shortage of current.

- Magnetite, monazite and mica; field coils, small and big, whose output follows the magnetic storms, stronger at night.
- Its own machines, the **Compass pack**, and its own logistics: coil pylons, great pylon, aurora lamp, shielded crates, electromagnetic inserter, basalt wall.
- Filing crawlers and colossi live in nests far from the start. No attack in the first 35 minutes; then raids on working electric machines, more at night, bigger in a great storm.

![Magneta machines](docs/portal/images/machines-magneta.jpg)

## The Duo Relay

One shared chest on each planet, next to the landing site: what one player puts in, the other takes out. It also carries Magneta's power to Waxo (with 20 % loss): Waxo receives 2 MW from the start, 20 MW after first contact, then no limit with the **Relay link** research. The Relay only takes the power Magneta does not use. Fluids do not pass: put them in barrels or cartridges.

## The journey

1. **Act I**, on the twin planets (about 5-6 hours): build up, trade through the Relay, and leave together by shuttle.
2. **Act II**, Nauvis and Lumen: the Duo Stars game.
3. **Act III**, back home by platform (about 3-4 hours): paraffin refining and the lost-wax foundry on Waxo, sintered magnets and levitation melting on Magneta. Both gates are needed before the inner planets.
4. Then Vulcanus, Fulgora and Gleba, where the planets' keys go into Duo Stars' tier-5 buildings: lost-wax titanium castings from Waxo, precision inductors from Magneta.

## Compatibility

Requires Duo Stars, for Factorio 2.1 with Space Age. Other mods that change the starting planet are unlikely to work together.

## Bugs and ideas

Report them in the **Discussion** tab of the mod portal, or open an issue here. Please give your Factorio and mod versions, and the log file (`%APPDATA%\Factorio\factorio-current.log` on Windows) if the game crashed.

## For contributors

Repository layout, tools and tests: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Design of the two planets: [docs/MAGNETA.md](docs/MAGNETA.md). These are in French.

## License

Code and original graphics: MIT, see [LICENSE](LICENSE). Graphics derived from Factorio stay Wube Software's: see [CREDITS.md](CREDITS.md).
