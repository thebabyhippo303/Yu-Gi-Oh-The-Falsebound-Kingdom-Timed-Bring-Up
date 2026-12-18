#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""rel_modules.py DISC WORK BASE: the battle-effect REL modules of Yu-Gi-Oh! The Falsebound Kingdom for the lift.

effect/b_module.mrg packs the modules one per 32 KiB slot, each a plain SDK REL (version 2, 14-16 sections) that
imports only from the main program and itself. Each is written to WORK/rel/mNNN.rel with its own lift profile
WORK/rel-mNNN-profile.json (linked at BASE; a module with BSS gets it right after its file, rounded to 32 bytes),
the images are added to WORK/lift-profile.json, and WORK/rel-images.txt gets one ID:BASE:BSS:PREFIX line each
for the host. Nothing here is game data in the repository: everything is written to WORK.
"""
import json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fbkdisc

disc, work, base = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3], 0)
data = fbkdisc.read_file(disc, "effect/b_module.mrg")
(work / "rel").mkdir(parents=True, exist_ok=True)
images, lines = [], []
for at in range(0, len(data), 0x8000):
    h = data[at:at + 0x40]
    if len(h) < 0x40:
        break
    mid, nxt, prv, nsec, secoff = struct.unpack(">5I", h[:20])
    version = struct.unpack(">I", h[0x1C:0x20])[0]
    if nxt or prv or version != 2 or not 2 <= nsec <= 40:
        continue
    bss_size, rel_off, imp_off, imp_size = struct.unpack(">4I", h[0x20:0x30])
    secs = [struct.unpack(">II", data[at + secoff + 8 * i:at + secoff + 8 * i + 8]) for i in range(nsec)]
    end = max([rel_off, imp_off + imp_size] + [(o & ~1) + s for o, s in secs if o & ~1])
    imports = [struct.unpack(">I", data[at + imp_off + 8 * i:at + imp_off + 8 * i + 4])[0] for i in range(imp_size // 8)]
    if any(m not in (0, mid) for m in imports):
        sys.exit(f"rel_modules: module {mid} imports from {imports}: another module needs rel_imports")
    rel = work / "rel" / f"m{mid:03d}.rel"
    rel.write_bytes(data[at:at + end])
    bss = (base + end + 31) & ~31 if bss_size else 0
    opts = {"rel_base": "0x%08X" % base, "gx_profile": "dgx-rel.json"}
    if bss:
        opts["rel_bss"] = "0x%08X" % bss
    prof = f"rel-m{mid:03d}-profile.json"
    json.dump({"schema": 1, "target": "gc", "id": "FBM%03d" % mid, "options": opts}, open(work / prof, "w"), indent=1)
    images.append({"file": str(rel), "profile": prof, "prefix": f"m{mid:03d}_"})
    lines.append(f"{mid}:0x{base:08X}:0x{bss:08X}:m{mid:03d}_")
prof = json.load(open(work / "lift-profile.json"))
prof["options"]["images"] = images
json.dump(prof, open(work / "lift-profile.json", "w"), indent=2)
(work / "rel-images.txt").write_text("\n".join(lines) + "\n")
print(f"rel_modules: {len(images)} battle-effect modules at 0x{base:08X} -> {work}/rel")
