# Yu-Gi-Oh! The Falsebound Kingdom: native GameCube port

A native static recompilation of *Yu-Gi-Oh! The Falsebound Kingdom* (GameCube,
USA, `GYFEA4`) on the open Nimbus stack: the Nimbus Lifter turns the game's own
PowerPC code into native code, this host runs it, and Eye of Providence draws it.

Built live on stream (Nimbus Live, nimbusrecomp.org), timed from the first
step to the first battle won. No decompilation is used: a matching decomp and
a port built from it exist, but they are all rights reserved, so this port
starts from the retail disc and our own open tools only.

## Status

**First battle won natively, 43 minutes after the start (2026-12-18, 17:24 to 18:07).** `docs/STATUS.md` has the exact state.

- Disc intake: `GYFEA4`, `main.dol` SHA-256 `f46abfde…7f6bcb`, entry
  `0x80003140`; text `0x80005BA0`, `0xE5140` bytes. Movies as THP, card and
  field data in MRG archives. The battle effects are REL modules packed in
  `effect/b_module.mrg` and `effect/z_module.mrg`, one per fighter in its own
  32 KiB heap slot (`lift/rel-slots.tsv`).

## The run, in pictures

Everything below is the native port on Linux (laptop), captured live from the
stream's desktop, in order. Times are the clock on stream (start 17:24:24).

**17:34 first boot: Konami logo, the performance overlay at 30 fps, 100% speed**

![17:34 first boot: Konami logo, the performance overlay at 30 fps, 100% speed](docs/screenshots/01-konami-hud.png)

**17:34 the opening movie: Obelisk, Slifer and Ra**

![17:34 the opening movie: Obelisk, Slifer and Ra](docs/screenshots/02-opening-movie.png)

**17:35 title menu**

![17:35 title menu](docs/screenshots/03-title-menu.png)

**17:36 Story mode, choose your hero: Yugi**

![17:36 Story mode, choose your hero: Yugi](docs/screenshots/04-hero-select.png)

**17:37 the story in 3D: the S.I.C. Domino Lab**

![17:37 the story in 3D: the S.I.C. Domino Lab](docs/screenshots/05-story-3d.png)

**17:40 the world map of the game kingdom**

![17:40 the world map of the game kingdom](docs/screenshots/06-world-map.png)

**17:42 Team Maker: Yugi's team in 3D on the map**

![17:42 Team Maker: Yugi's team in 3D on the map](docs/screenshots/07-team-maker.png)

**17:43 saving to the memory card works**

![17:43 saving to the memory card works](docs/screenshots/08-save.png)

**17:44 the 3D battlefield, in control**

![17:44 the 3D battlefield, in control](docs/screenshots/09-battlefield.png)

**17:46 the first battle starts**

![17:46 the first battle starts](docs/screenshots/10-battle-start.png)

**18:04 after the battle modules are lifted: Kuriboh's Needle Sprinkler runs natively**

![18:04 after the battle modules are lifted: Kuriboh's Needle Sprinkler runs natively](docs/screenshots/11-needle-sprinkler.png)

**18:05 Feral Imp's Shadow Claw: CRITICAL, 208**

![18:05 Feral Imp's Shadow Claw: CRITICAL, 208](docs/screenshots/12-critical.png)

**18:05 the wolf strikes back: Wild Sonic Storm**

![18:05 the wolf strikes back: Wild Sonic Storm](docs/screenshots/13-enemy-attack.png)

**18:06 Needle Sprinkler with particles**

![18:06 Needle Sprinkler with particles](docs/screenshots/14-particles.png)

**18:07:24 first battle won: experience for Yugi and his team**

![18:07:24 first battle won: experience for Yugi and his team](docs/screenshots/15-victory.png)

**18:07 back on the field map, the wolf's unit gone**

![18:07 back on the field map, the wolf's unit gone](docs/screenshots/16-back-to-map.png)

## Build and run

You need your own Yu-Gi-Oh! The Falsebound Kingdom disc (USA).

```sh
scripts/make_core.sh /path/to/disc.iso         # lift + compile the core (long)
scripts/build_eop.sh                           # the renderer
scripts/build_host.sh
scripts/run.sh /path/to/disc.iso
```

## No game code or assets are in this repository

The disc, the lifted C, the compiled core, saves and RAM dumps stay in a
private work folder next to this checkout (`../work`), never in the tree.

## License and provenance

GPL-3.0-only (`LICENSE`); see `PROVENANCE.md`. Started from the host of the
Harvest Moon: A Wonderful Life port (thebabyhippo303/Harvest-Moon-AWL-GC-RECOMP).
