# Provenance

Everything in this repository is GPL-3.0-only unless a file says otherwise.

## Started from

- **Super Mario Sunshine GameCube port** (same owner, GPL-3.0-only),
  https://github.com/thebabyhippo303/SMS-GC-TNRP-RT at `bf47a12`: the host
  (`host/`), scripts, launcher, tests and build files, renamed (`fbk-gc`,
  `FBK_*` switches) and adapted to this game (this disc's ID and `main.dol`
  digest). Its copyright lines are kept as they are. That port's own
  provenance carries over with the files: it started from the
  [Beyblade VForce port](https://github.com/thebabyhippo303/Beyblade-GC-Ember1.1-Template)
  (Hashi components under MIT in `third_party/hashi`, the DejaVu font for the
  IPL ROM font, code adapted from the Nimbus host by the owner's permission,
  the VI interrupt rule following the public description of the GameCube VI),
  and its JAudio mixer was written from Super Mario Sunshine's own DSP
  program.

## Tools and components used, not bundled

- **Nimbus Lifter** (same owner), https://github.com/thebabyhippo303/Nimbus-Lifter,
  pinned in `scripts/make_core.sh`.
- **Eye of Providence** 0.1.3 Linux release (same owner),
  https://github.com/thebabyhippo303/eye-of-providence/releases/tag/v0.1.3,
  pinned by SHA-256 in `scripts/build_eop.sh`.
- **decomp-toolkit** 1.9.1 (`dtk`, MIT / Apache-2.0),
  https://github.com/encounter/decomp-toolkit, run as a tool to find the
  function boundaries of `main.dol` (`dtk dol config` / `dtk dol split`).

## Inputs read during intake (not in this repository)

- The player's own disc: `GYFEA4`, revision 0, `main.dol` SHA-256
  `4f2fea4d578bd4001b4f6646bde55c6fb41956a422cfd72dd556a8c8bcc9b919`.
- To name the SDK's functions by code signature: the symbol map of the Super
  Mario Sunshine decompilation (https://github.com/doldecomp/sms, CC0-1.0)
  and the Dragon Ball Z: Sagas reference map the Nimbus Lifter checks Direct
  GX against. The maps and the named result stay in the work folder.
