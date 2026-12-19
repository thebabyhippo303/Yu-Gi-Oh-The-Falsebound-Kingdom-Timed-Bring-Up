# Provenance

Exact revisions used to produce the recorded lift and runs, and what was
borrowed from where. Game inputs, generated code and saves are **not** in
this repository (see `.gitignore`); they live in the per-user work folder
(`../work/` next to this checkout, or `$FBK_WORK`).

Everything in this repository is GPL-3.0-only unless a file says otherwise.

## Game input (user-local, not committed)

- Title: Yu-Gi-Oh! The Falsebound Kingdom (USA), GameCube `GYFEA4`
- Disc file supplied by the owner: one `.nkit.iso`, 584,765,440 bytes,
  SHA-256 `affb09a6c55d4bc8e683b8c756ea81a3f9603580475497cbca5ab440f457a4ed`
- Extracted `main.dol` SHA-256:
  `f46abfdeb18bc58a5d2de593ac78a5b459e29f205815a7e87c29c8f63a7f6bcb`
  (checked by `scripts/fbkdisc.py`, `DOL_SHA256`)
- DOL entry `0x80003140`; text `0x80005BA0`, `0xE5140` bytes
- The battle-effect REL modules are read from `effect/b_module.mrg` and
  `effect/z_module.mrg` on the disc by `scripts/rel_modules.py` and written to
  `../work/rel`; they are never committed.

## Lift (pinned Nimbus Lifter)

- Nimbus Lifter (Kit 07), commit `c88fc7143bd231727871bfa7aaf6c026b3c6cd3a`
  (pinned by `scripts/make_core.sh`):
  https://github.com/thebabyhippo303/Nimbus-Lifter/tree/c88fc7143bd231727871bfa7aaf6c026b3c6cd3a
- Command: `nimbus-lift --profile <work>/lift-profile.json --input <disc.iso>
  --out <work>/ppc --compile --opt O2 --jobs 16` (`scripts/make_core.sh`,
  run on the build desktop, then the core copied to the laptop)
- Result (2026-12-18 18:02): one module `native/GYFEA4.so` SHA-256
  `ab4451e38b029bd9406c7821653a4b3115e44e554fac3a357fc2d0d1581547b5`, `-O2`,
  99 compilation units, 334 s.
  - main `GYFEA4` = `main.dol`: 2,786 guest functions.
  - The five battle-effect modules of `lift/rel-slots.tsv`, each lifted for
    the heap slot the game links it at (Kit 07 `images`, prefix
    `mNNNaAAAAAAAA_`), input SHA-256:
    - module 181 at `8035DC80` (`b_module.mrg`): `b7e5df15a970f351b6fc6965525f81bfdfc0bf2ce970812d6bab8c688689961a`
    - module 205 at `80365C80` (`b_module.mrg`): `c8f0b449c386a21d619c38e2a2caf1fab6cd815da449cbe97fd57ee14f825821`
    - module 99 at `8036DC80` (`b_module.mrg`): `605dee68178dc261b4b18a27673c476093ae96024549decb74d871e68e3efb2c`
    - module 12 at `80375C80` (`z_module.mrg`): `568d2046d3526f3847ef5344dceefe82af9c990901c57e987c01ebcaaf3333b6`
    - module 95 at `8037DC80` (`b_module.mrg`): `13e2f1bd67d0f2d760d79c459e157530e53e76de70917ae59e0a400cd721277f`
  `gameplay_verified: false` in `result.json`, as the lifter reports
  (gameplay is verified by playing, see `README.md` and `docs/STATUS.md`).
- Direct GX descriptor `lift/dgx.json` (GXBegin `8004D468`, header store
  `8004D538`, `__GXData` at `r13-32616`, GX library `8004A9BC..80052168`) made
  with the lifter's `dgx_game.py --ref-gxbegin 8035DF88` against Super Mario
  Sunshine's GXBegin (same 2002 SDK); `lift/dgx-rel.json` is the same with
  GXBegin outside the module, for the battle modules.

## Renderer (required, no fallback)

- Eye of Providence **0.1.4** Linux release (pinned and checked by
  `scripts/build_eop.sh`):
  https://github.com/thebabyhippo303/eye-of-providence/releases/tag/v0.1.4,
  tag commit `c0dd6c3daf0f74c8ac731071de3ef3f93c670fcd`, tarball
  `eye-of-providence-0.1.4-linux-x86_64.tar.gz` SHA-256
  `6c8d4ec6a961226e4a9200025a48833f2ba327dd0a6d263cfaf241ea9ca844d8`.
  The first battle played from the launcher at 19:19 ran on it, unmodified.
- The first battle won from the launcher at 18:49 ran on the 0.1.3 release
  (tag commit `76074334d015adf675e71c48d88b4ab10e7287fc`, tarball SHA-256
  `3f35c953c297d3f29a332acd875222a654c3ee6b074e0c0e00690be9791460c3`),
  unmodified; the README's pictures come from that run.
- The runs before 18:49 (first boot to the 18:07 and 18:37 wins) used a local
  development build of Eye of Providence (`~/eye-of-providence-public`, HEAD
  `ffd4dc9`), which is not a release.

## Started from

- **Harvest Moon: A Wonderful Life GameCube port** (same owner,
  GPL-3.0-only), https://github.com/thebabyhippo303/Harvest-Moon-AWL-GC-RECOMP
  at `77007e4`: the host (`host/`), scripts, launcher, tests and build files,
  renamed (`fbk-gc`, `FBK_*` switches) and adapted to this game (this disc's
  ID and `main.dol` digest, no `--idle` until this game's idle loop is
  found, the battle-effect modules). Its copyright lines are kept as they
  are. That port's own provenance carries over with the files: it started
  from the Super Mario Sunshine port (https://github.com/thebabyhippo303/SMS-GC-TNRP-RT),
  which started from the [Beyblade VForce port](https://github.com/thebabyhippo303/Beyblade-GC-Ember1.1-Template)
  (Hashi components in `third_party/hashi`, the DejaVu font for the
  IPL ROM font, code adapted from the Nimbus host by the owner's permission,
  the VI interrupt rule following the public description of the GameCube
  VI). The AX frame work (`host/gc_ax.cpp`) comes with it.

## Tools used, not bundled

- **decomp-toolkit** 1.9.1 (`dtk`, MIT / Apache-2.0),
  https://github.com/encounter/decomp-toolkit, run as a tool to find the
  function boundaries of `main.dol` (`dtk dol config` / `dtk dol split`).
- **Nimbus Lifter** `sig_name.py` and `dgx_game.py` (same owner), run during
  intake.
- **Dolphin** (`dolphin-emu-nogui`), run only as a reference to read the
  game's boot report (apploader date, arena bounds); no code taken.

## Inputs read during intake (not in this repository)

- To name the SDK's functions by code signature: the symbol map of the Super
  Mario Sunshine decompilation (https://github.com/doldecomp/sms, CC0-1.0)
  and the names already given to Harvest Moon's SDK the same way. The maps
  and the named result stay in the work folder.
- Not used: the rights-reserved decompilation of this game and the port
  built on it.

## Hashi

`third_party/hashi` holds Hashi components (`gc-dev`: memory card, DTK, SRAM;
`gc-cheats`). Upstream, https://github.com/thebabyhippo303/hashi-lib, is now
licensed GPL-3.0 (its `LICENSE` at `5759a7031c9cbeef36b8af0333ca1bca4ca06981`,
copied to `third_party/hashi/LICENSE`); its source files still carry the MIT SPDX
header they had, as the copies here do.
