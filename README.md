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
  `0x80003140`, one main program and no REL modules; text `0x80005BA0`,
  `0xE5140` bytes. Movies as THP, card and field data in MRG archives.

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
