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
  .
- 17:43 saving works (`SAVE SUCCESSFUL`, `GYFEA4-A.raw`); later
  `LOAD SUCCESSFUL` from the title.
- 17:46 **first battle starts** : Yugi's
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
  orders No loud stop. This
  run was started straight from the host, on a local development build of
  Eye of Providence (HEAD `ffd4dc9`, not a release).
- 18:37 won again from the launcher (**PLAY**; `fbk-gc` a child of the
  launcher), still on the development renderer.
- 18:49 won again from the launcher on the **Eye of Providence 0.1.3
  release** that `scripts/build_eop.sh` downloads (pinned SHA-256): load the
  save, start the battle, march, beat the wolf, results, back on the field
  map. Log `../work/logs/run-20261218-184344.log`: the five battle modules
  loaded, no loud stop. Pictures in `README.md`.
- 18:53 the copy-over leftovers fixed: launcher controls and tip (they were
  Super Mario Sunshine's), its About link (Harvest Moon's), the smoke test's
  idle loop (Sunshine's address) and battle modules, the gate's core name
  (Beyblade's), the desktop entry's file name, two host comments.
  `tests/smoke.sh` passes 300 fields on the 0.1.3 release.
- 19:04 Eye of Providence 0.1.4 released (0.1.3 + TMEM preloads + the 0/0
  light attenuation fix; made for Harvest Moon and Sunshine). Pinned here.
- 19:19 the first battle played again from the launcher on 0.1.4 (`fbk-gc`
  the launcher's child, `--eop` the 0.1.4 library): load, march, the battle
  (wolf 750 -> 456 seen mid-battle), on to its end and back on the field map
  in control. The result screen was pressed through without a picture.
  Log `../work/logs/run-20261218-191404.log`: five battle modules loaded, no
  loud stop.

## Open

- Other battles link other modules, or these at other slots: the host stops
  and names each (module, address) pair; add it to `lift/rel-slots.tsv` and
  relift. Lifting every module at every slot is the complete answer but slow
  with the lifter's one-image-at-a-time order (~14 s each).
- Performance: the performance pass is not done. Overlay readings at 2x on
  the 0.1.3 release: 30 FPS (the game's own rate) at 100% speed, 28.8 FPS
  at 100% during Needle Sprinkler's particles. The earlier "13.9 FPS" note
  was one screenshot on a development renderer and is withdrawn.
- The idle-loop skip (`--idle`) is not set: this game's idle loop has not
  been found from a profile.
- Not verified: the sound level (AX frames mixed, output not measured), any
  battle but the first, the Challenge mode, a controller, a clean-clone
  `setup.sh` run, Windows and Android.
- 2026-12-19 02:35 Eye of Providence 0.1.5 (tag commit `2da1430`, the CPU-written XFB) pinned in `scripts/build_eop.sh`. This game's boot checked on the published 0.1.5 library off screen: no flashed frame.
- 2026-12-19 08:35 Eye of Providence 0.1.6 (tag commit `d5b8fdf`: a texture copy sampled through a larger texture descriptor sits at its top-left, which puts Budokai's projected shadows back under the fighters) pinned in `scripts/build_eop.sh`. This game was not re-run on 0.1.6.
