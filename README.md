# Yu-Gi-Oh! The Falsebound Kingdom · GameCube to Linux

A native static-recompilation port of **Yu-Gi-Oh! The Falsebound Kingdom**
(GameCube, USA, `GYFEA4`) built with the TNRP method: the game's PowerPC
code is lifted ahead of time to C (**Nimbus Lifter Kit 07**) and compiled to
a native module, and a host supplies guest RAM, the Flipper device
registers, timing and interrupts, pads, memory card, disc and the audio
DSP's work. Graphics go only through **Eye of Providence (EoP)**, the TNRP
Vulkan renderer, opened as a GX window session. There is no emulator and no
interpreter anywhere in this tree, and no fallback path: an unlifted guest
address, an unknown device register or an unrecognised DSP command is a
loud stop that names itself.

No decompilation is used. A matching decompilation of this game and a port
built on it exist, but they are all rights reserved, so this port starts
from the retail disc and the open TNRP tools only.

## First battle

| | |
|---|---|
| ![Title menu: New Game and Load Game over Obelisk, Slifer and Ra](docs/screenshots/title.png) | ![The War Campaign map of the game kingdom](docs/screenshots/war-campaign.png) |
| ![The battlefield briefing: "The resistance is about to engage in its first battle!"](docs/screenshots/briefing.png) | ![In control on the battlefield: our fortress, the minimap and the time limit](docs/screenshots/battlefield.png) |
| ![The first battle: Yugi's three monsters against the wolf in the forest arena](docs/screenshots/battle-start.png) | ![Feral Imp's Shadow Claw, with its particles](docs/screenshots/shadow-claw.png) |
| ![Kuriboh's Needle Sprinkler hits the wolf for 31](docs/screenshots/needle-sprinkler.png) | ![The battle won: experience for Yugi, Feral Imp, Celtic Guardian and Kuriboh](docs/screenshots/victory.png) |

All gameplay pictures are from one run started with **PLAY** in the launcher,
on the Eye of Providence **0.1.3 release** (18:49; `setup.sh` now downloads
0.1.4, on which the same battle was played again at 19:19), at the
launcher's default 2× (1280×960), played live with the keyboard on Linux.

## No game code or assets are in this repository

You need your own disc of the USA release (`GYFEA4`): a plain ISO, an NKit
ISO, or the 7z/zip archive it came in. Setup checks the game ID and the
SHA-256 of its `main.dol`. Everything made from the disc (the lifted C, the
compiled core, the battle modules split out of the disc, saves, renderer
caches) is written to `../work` next to this checkout and is never
committed (see `.gitignore`; `scripts/gate.sh` checks it).

## Requirements

- Linux x86-64 with a Vulkan driver (the renderer needs `libvulkan.so.1`,
  `libpng16` and `libfreetype`; see EoP's `REQUIREMENTS.txt`).
- Clang 20 (or clang), CMake 3.25+, Ninja, Python 3.12+, git, curl, patch,
  binutils (`nm`).
- For the launcher window: `python3-gi` with GTK 3. For archives: `7z`.

On Ubuntu:

```sh
sudo apt-get install build-essential git cmake ninja-build clang-20 python3 python3-gi \
  gir1.2-gtk-3.0 p7zip-full curl libvulkan1 libpng16-16t64 libfreetype6
```

## Quick start

```sh
# 1. Once: download Eye of Providence 0.1.6 (checksum pinned), build the host,
#    unpack and check your disc, lift and compile the game (all into ../work).
scripts/setup.sh "/path/to/your/Falsebound Kingdom disc or archive"

# 2. Play: the graphical launcher ...
scripts/launcher.sh
#    ... or straight from the command line
scripts/run.sh

# optional: a "Play Yu-Gi-Oh! The Falsebound Kingdom" desktop entry with your disc's banner as icon
scripts/desktop.py
```

The lift (Nimbus Lifter Kit 07, pinned to `c88fc71` in
`scripts/make_core.sh`) makes one native core at `-O2`: `main.dol` plus the
battle-effect modules (see Status) built into the same `.so`. On a 16-thread
machine it took about four minutes. To build Eye of Providence from source
instead of downloading the release, run `EOP_FROM_SOURCE=1 scripts/setup.sh …`
(see its `BUILD.md`). `EOP_LIB=/path/to/libsagas_live_graphics.so` uses a
library you already have.

### Launcher

![The launcher: disc, Eye of Providence 0.1.4 release, host and game ready; internal resolution, full screen, vertical sync, overlay and volume](docs/screenshots/launcher.png)

**Choose disc…** takes an ISO, NKit ISO or an archive (unpacked once into
`../work/disc`); the cover is your disc's own banner. **Set up…** runs
`scripts/setup.sh` with a live log. **PLAY** starts the game with the
settings on the right: internal resolution 1x to 6x, full screen, vertical
sync, the performance overlay and volume. These are Eye of Providence
settings: the launcher writes them to the renderer's files in
`../work/eop/user` before each start, and the in-game **F1** menu changes the
same files. **Controls** lists the keys, **Saves folder** opens
`../work/saves`, **About** links this repository. If the game stops, the
launcher shows the last lines of its log (kept in `../work/logs`).

## Controls

| Keyboard | GameCube |
|---|---|
| Arrow keys | Control stick: move the cursor, choose |
| `X` | A: confirm, command, attack |
| `Z` | B: cancel, back |
| `C` / `S` | X / Y: item / info in battle |
| `D` | Z: save on the campaign map, icon mode on the battlefield |
| `Q` / `W` | L / R: escape / defense in battle |
| `I` `J` `K` `L` | C-stick: camera |
| `T` `F` `G` `H` | D-pad |
| `Return` | Start: begin the battle on the campaign map, skip |
| `F1` or `Esc` / `F3` / `F11` | Renderer menu / performance overlay / full screen |

These are Eye of Providence's default keys (rebind them in F1 → Controls). A
controller works as player 1 through the renderer's SDL3 input.

- **Campaign map:** Start begins the next battle; Z saves to the memory card
  (`SAVE SUCCESSFUL`). Load Game on the title loads it.
- **Battlefield:** A on your fortress → Team Command → choose a team (A
  attacks) → move the cursor onto a target and A, **Move here**. B backs out
  to the map, and the teams march. Meeting an enemy team starts a battle.
- **Battle:** each monster acts in turn: A attacks the highlighted enemy.

## Status

**The first battle is won natively, started from the launcher on a
released renderer** (2026-12-18, 18:49, Eye of Providence 0.1.3): load the save, start the battle,
march Yugi's team on the enemy castle, beat the wolf in the forest arena,
results screen, back on the field map in control. Before that, in the same
day's timed run: first boot, the opening movie, title, New Game, Story,
hero select, the story scenes in 3D, the Team Maker and the War Campaign
map; the memory card saves (`SAVE SUCCESSFUL`) and loads back in a second
start (`LOAD SUCCESSFUL`). The sound microcode is recognised as AX and its
frames are mixed by the host.

**The battle-effect modules.** Each monster's attack is its own REL module,
packed one per 32 KiB slot in `effect/b_module.mrg` (183 modules, ids 51 to
239) and `effect/z_module.mrg`. A battle links one per fighter, each into
its own 32 KiB heap slot, so a module's address is its slot's.
`lift/rel-slots.tsv` lists the (module, address, archive) pairs lifted so far
(the five the first battle links); `scripts/rel_modules.py` splits them out
of your disc into `../work/rel` and adds them to the lift. Another battle
that links a pair not in the table stops loudly and names it: add the line
and relift.

Not yet verified: any battle but the first, the Challenge mode, the sound
level (the host mixes AX frames; nobody has listened or measured the
output), a controller, a clean-clone `setup.sh` run, Windows and Android.
`docs/STATUS.md` has the timeline and the open items.

## Performance

**The performance pass is not done.** Nothing below is a measurement by the
TNRP rules (sustained, uncapped, matched A/B, frame-time statistics); these
are readings of the renderer's performance overlay during the launcher run
of 18:49, on the laptop (Intel Core Ultra 7 155H, Arc graphics), EoP 0.1.3
release, internal resolution 2× (not repeated on 0.1.4):

| Scene | FPS (overlay) | Speed | Max (headroom) | CPU |
|---|---|---|---|---|
| Title, campaign map, battlefield | 29.9–31.0 | 100% | 270–515% | 18–37% |
| Battle, ordinary turn | 29.9–30.0 | 100% | 209–261% | 38–47% |
| Battle, Needle Sprinkler particles | 28.8 | 100% | 151% | 66% |

The game runs at its own 30 pictures a second. An earlier "13.9 FPS during
Needle Sprinkler" note was one screenshot on a development renderer, not a
measurement, and is withdrawn. The idle-loop skip (`--idle`) is not set for
this game yet: its idle loop has not been found from a profile.

## Replay and diagnostics

Run options: `--frames N`, `--seconds N`, `--uncapped`, `--status-every N`,
`--trace-{mmio,spr,di,si,dsp,exi} N`, `--save-dir DIR`, `--card-a FILE`,
`--eop-dir DIR`, `--idle ADDR:SDA`, `--rel-image ID:BASE:BSS:PREFIX`,
`--rel-core ID:BASE:BSS:PATH`; see `build/fbk-gc --help`. `scripts/run.sh`
passes any of them through and adds one `--rel-image` per line of
`../work/rel-images.txt`. `--frames` and `--seconds` only stop a run; only
`--uncapped` lifts the real-speed pacing.

The pad of channel 1 can be recorded and replayed by video field:
`FBK_PAD_RECORD=FILE` writes `FIELD BUTTONS X Y` lines, `FBK_PAD_REPLAY=FILE`
plays them back and then hands the pad back to live input;
`FBK_PAD_SCRIPT="FIELD:BUTTONS:FIELDS,..."` holds buttons for headless runs.
Give each replay its own empty `--save-dir`. `FBK_DUMP_RAM=FILE` writes guest
RAM at a loud stop (that is how the battle modules' slots were found).

Other switches: `FBK_DET_SYNC=0` (raise GPU draw-done and token interrupts
when the renderer reports them; faster, no longer exact), `FBK_EFB_PEEK=0`
(answer EFB depth peeks with 0 instead of the renderer's snapshot; exact
replays), `FBK_FRAME_LOG=FILE` (one line per game picture),
`FBK_AUDIO_DUMP=FILE` (the pushed audio blocks), `FBK_PLACE=off`,
`FBK_HUGETEXT=0`, `FBK_HUGERAM=0` (thread placement, 2 MiB pages),
`FBK_WATCH_PC`, `FBK_THREADS` (the SDK thread list at exit), and the traces
`FBK_TRACE_{PAD,MC,PERF,VI,FIN,AI,ARAM,IRQ,PIMASK,SLICE,VEC,IPL,FONT}`.

## Smoke test

```sh
tests/smoke.sh ../work/ppc/native/GYFEA4.so /path/to/disc.iso /path/to/libsagas_live_graphics.so 300
ctest --test-dir build --output-on-failure   # Hashi gc-dev contract test
scripts/gate.sh                               # source rules (EoP required, no FIFO path, no game data)
```

The smoke test boots headless (under `xvfb-run` when there is no display)
with the battle modules from `../work/rel-images.txt` and fails on any loud
stop. It passes 300 fields on the 0.1.4 release (and did on 0.1.3).

## Source layout

| Path | What |
|---|---|
| `host/gc_host.cpp` | The host: DOL loader, Flipper device model (CP/PE/VI/PI/MI/DSP+ARAM+AI/DI/SI/EXI/GP), timing and interrupts, EoP session (Direct GX records, audio, pads, overlay numbers), memory card, IPL RTC/SRAM/font, REL module switching |
| `host/gc_disc.cpp` | Disc image and file system (plain and NKit ISO), the boot block |
| `host/gc_ax.cpp` | The AX DSP microcode's frame work: command lists, voice decode, resampling, mixing, AI-DMA output |
| `lift/` | The lift profile, the Direct GX descriptors (`dgx.json`, `dgx-rel.json`) and `rel-slots.tsv` |
| `launcher/launcher.py` | The GTK launcher (`--check` prints what is ready without a window) |
| `scripts/setup.sh` · `run.sh` · `launcher.sh` · `desktop.py` | One-time setup, command-line play, the launcher, a desktop entry |
| `scripts/build_eop.sh` · `build_host.sh` · `make_core.sh` · `rel_modules.py` | The renderer (release download or source build), the host, the lift, the battle modules |
| `scripts/fbkdisc.py` | Disc check, archive import, banner |
| `scripts/gate.sh` | Source gate: EoP required, no FIFO or emulator path, no game data |
| `tests/smoke.sh` | Headless boot with loud-stop check |
| `third_party/hashi/` · `third_party/fonts/` | Vendored Hashi components (GPL-3.0), the DejaVu font for the IPL ROM font |
| `docs/STATUS.md` | Timeline and open items |

## Timeline

A timed bring-up, streamed live, timer from 17:24:19 CST on 2026-12-18.

- **T+0** — Stream and timer start; disc unpacked, `main.dol` read off it.
- **T+2m** — The Harvest Moon: A Wonderful Life host and scripts renamed for
  this game; `dtk dol split` finds 2,732 functions, 776 SDK functions named
  by code signature against Super Mario Sunshine and Harvest Moon.
- **T+3m** — Direct GX profile proven against Super Mario Sunshine's
  GXBegin (same 2002 SDK): GXBegin `8004D468`, header store at `8004D538`,
  `__GXData` at `r13-32616`.
- **T+5m** — The boot block's arena top matches the reference for this
  disc; lift started on the build desktop (RTX 5070 machine, 16 jobs).
- **T+9m** — Core compiled: 2,786 functions, one `.so`.
- **T+10m** — **First boot**: opening movie, title, New Game, Story, hero
  select, story scenes, Team Maker, War Campaign map, at 30 FPS.
- **T+19m** — Saving works; later it loads back.
- **T+22m** — **First battle starts**; the first attack stops loudly: REL
  module 99 at `0x8036DC80` has no lifted core. The RAM dump shows five
  battle modules linked at once, one per fighter in its own 32 KiB slot.
- **T+29m** — Relift with those five (module, slot) pairs.
- **T+43m00s (18:07:24)** — **First battle won**, started straight from the
  host on a development renderer build.
- **T+1h13m (18:37)** — Won again with **PLAY** in the launcher, still on the
  development renderer.
- **T+1h25m (18:49)** — Won again from the launcher on the **Eye of
  Providence 0.1.3 release**, the one `setup.sh` downloaded then. The launcher's
  controls, About link and readiness label corrected; the smoke test,
  gate and desktop entry cleaned of names copied from the template hosts.
- **T+1h40m (19:04)** — Eye of Providence **0.1.4** released (TMEM preloads
  and a lighting fix for the Harvest Moon and Sunshine ports); this port
  pinned to it.
- **T+1h55m (19:19)** — The first battle played again from the launcher on
  0.1.4: load, march, the battle to its end, back on the field map in
  control; no loud stop, the five battle modules loaded.

## Changes made to Eye of Providence

None made for this port. It runs on the unmodified Eye of Providence 0.1.6
release, which setup downloads; this game was not re-run on 0.1.6 (the play above was on 0.1.4; 0.1.5's one change, the CPU-written
XFB, was made for the movie ports, and this game's boot was checked on it
off screen: 2,281 frames, no flashed frame). Its EFB depth peek (new in 0.1.3) answers the game's `GXPeekZ`
reads; `FBK_EFB_PEEK=0` turns it off. 0.1.4's changes (TMEM preloads,
lighting with 0/0 attenuation) were made for the Harvest Moon and Super
Mario Sunshine ports.

## License and provenance

The host, scripts, launcher and documents are **GPL-3.0-only** (`LICENSE`).
The vendored Hashi components are GPL-3.0, as upstream Hashi now is
(`third_party/hashi/LICENSE`), the DejaVu font its own licence
(`third_party/fonts/`). Nimbus Lifter (pinned Kit 07 commit), Eye of
Providence (0.1.6 release) and the game disc are not bundled and stay under
their own terms. Exact revisions, digests and borrowed components are in
`PROVENANCE.md`.
