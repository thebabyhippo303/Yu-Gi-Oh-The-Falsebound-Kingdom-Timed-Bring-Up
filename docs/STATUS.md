# Status

## Timed bring-up (live, from 2026-12-18 17:24:19)

- 17:24 stream and timer start; disc unpacked; `main.dol` read off the disc
  (one program, no REL modules).
- 17:26 `dtk dol split`: 2,732 functions; `sig_name.py` (Sunshine, Harvest Moon)
  named 776 by code signature, call graph and similarity.
- 17:27 Direct GX profile: `dgx_game.py --ref-gxbegin` against Sunshine's
  GXBegin (2002 SDK): GXBegin `8004D468`, header store `sth r31` at
  `8004D538`, `__GXData` at `r13-32616`, GX library `8004A9BC..80052168`.
- 17:29 lift on the 5070 (Nimbus Lifter Kit 07 `c88fc71`, 2,786 functions);
  host built here. Reference boot report (Dolphin, OSREPORT): apploader
  "Apr 10 2002", `Arena : 0x80295c80 - 0x817feec0`; the host's FST rule gives
  the same top for this disc.
- 17:33 core lifted and compiled on the 5070 in four minutes (`GYFEA4.so`
  `a03ea84b…`).
- 17:34 **first boot**: the opening movie, the title, New Game, Story, the hero
  (Yugi), the story scenes, the Team Maker, the War Campaign map. Sound
  microcode recognised as AX. 30 fps, 100% speed
  (`docs/screenshots/first-boot-movie.png`).
- 17:43 saving works (`SAVE SUCCESSFUL`, `GYFEA4-A.raw`); later
  `LOAD SUCCESSFUL` from the title.
- 17:46 **first battle starts** (`docs/screenshots/first-battle.png`): Yugi's
  team (three monsters) against the wolf, forest arena.
- 17:46 first loud stop at the first attack: REL module 99 linked at
  `0x8036DC80` has no lifted core. The battle-effect code lives in
  `effect/b_module.mrg` (183 REL modules) and `effect/z_module.mrg`. RAM at the
  stop: five modules linked at once, one per fighter, each in its own 32 KiB
  heap slot (`lift/rel-slots.tsv`).
- 17:53 relift with those five (module, slot) pairs.
- 18:02 core `ab4451e3…` with the five battle modules at their slots.
- 18:07:24 **first battle won**, 43 minutes 0 seconds after the start: Kuriboh's
  Needle Sprinkler, Feral Imp's Shadow Claw (a critical for 208), Celtic
  Guardian's Faerie Blade Slash and the wolf's Wild Sonic Storm all run
  natively from the lifted modules; the results screen (experience for Yugi
  and his three monsters), then back to the field map with the team awaiting
  orders (`docs/screenshots/battle-critical.png`,
  `docs/screenshots/first-battle-won.png`). No loud stop.

## Open

- Other battles link other modules, or these at other slots: the host stops
  and names each (module, address) pair; add it to `lift/rel-slots.tsv` and
  relift. Lifting every module at every slot is the complete answer but slow
  with the lifter's one-image-at-a-time order (~14 s each).
- Performance: some attack effects are CPU-bound on the laptop (Needle
  Sprinkler's particles: 13.9 fps, 77% speed, CPU 99%); 30 fps at 100% speed
  everywhere else.
- Not verified: sound on the stream (AX microcode recognised, level not
  measured), any battle but the first, the Challenge mode, the launcher, a
  release build.
