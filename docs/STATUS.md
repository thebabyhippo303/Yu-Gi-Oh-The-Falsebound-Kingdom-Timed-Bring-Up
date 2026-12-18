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
