#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""rel_modules.py DISC WORK SLOTS: the battle-effect REL modules of Yu-Gi-Oh! The Falsebound Kingdom for the lift.

effect/b_module.mrg and effect/z_module.mrg pack the game's battle-effect modules, one plain SDK REL (version 2) per
32 KiB slot, each importing only from the main program and itself. A battle links one per fighter, each in its own
32 KiB slot of the heap (0x8035DC80, 0x80365C80, ...), so a module's address depends on the slot it lands in.
SLOTS (lift/rel-slots.tsv) lists the (module, address, archive) pairs the game has been seen to link; the host
stops and names any other. Each pair is written to WORK/rel/mNNN.rel with its own lift profile
WORK/rel-mNNNaAAAAAAAA-profile.json (a module with BSS gets it right after its file, rounded to 32 bytes), added
to WORK/lift-profile.json as an image (prefix mNNNaAAAAAAAA_), and listed in WORK/rel-images.txt as
ID:BASE:BSS:PREFIX for the host. Everything is written to WORK, nothing to the repository.
"""
import json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fbkdisc

disc, work, slots = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
(work / "rel").mkdir(parents=True, exist_ok=True)
archives, modules = {}, {}


def module(archive, mid):
    """The REL bytes of module MID in ARCHIVE (one module per 32 KiB slot), and its BSS size."""
    if archive not in archives:
        archives[archive] = fbkdisc.read_file(disc, archive)
        data = archives[archive]
        for at in range(0, len(data), 0x8000):
            h = data[at:at + 0x40]
            if len(h) < 0x40:
                break
            m, nxt, prv, nsec, secoff = struct.unpack(">5I", h[:20])
            if nxt or prv or struct.unpack(">I", h[0x1C:0x20])[0] != 2 or not 2 <= nsec <= 40:
                continue
            bss_size, rel_off, imp_off, imp_size = struct.unpack(">4I", h[0x20:0x30])
            secs = [struct.unpack(">II", data[at + secoff + 8 * i:at + secoff + 8 * i + 8]) for i in range(nsec)]
            end = max([rel_off, imp_off + imp_size] + [(o & ~1) + s for o, s in secs if o & ~1])
            imports = [struct.unpack(">I", data[at + imp_off + 8 * i:at + imp_off + 8 * i + 4])[0]
                       for i in range(imp_size // 8)]
            if any(x not in (0, m) for x in imports):
                sys.exit(f"rel_modules: module {m} imports from {imports}: another module needs rel_imports")
            modules[(archive, m)] = (data[at:at + end], bss_size)
    if (archive, mid) not in modules:
        sys.exit(f"rel_modules: no module {mid} in {archive}")
    return modules[(archive, mid)]


images, lines = [], []
for line in open(slots):
    if not line.strip() or line.startswith("#"):
        continue
    mid, base, archive = line.split()
    mid, base = int(mid), int(base, 0)
    data, bss_size = module(archive, mid)
    rel = work / "rel" / f"m{mid:03d}.rel"
    rel.write_bytes(data)
    bss = (base + len(data) + 31) & ~31 if bss_size else 0
    opts = {"rel_base": "0x%08X" % base, "gx_profile": "dgx-rel.json"}
    if bss:
        opts["rel_bss"] = "0x%08X" % bss
    tag = f"m{mid:03d}a{base:08x}"   # the lifter: lowercase letters and digits, then _
    prof = f"rel-{tag}-profile.json"
    json.dump({"schema": 1, "target": "gc", "id": "F%05X" % (((mid & 0xFF) << 12) | ((base >> 15) & 0xFFF)),
               "options": opts}, open(work / prof, "w"), indent=1)
    images.append({"file": str(rel), "profile": prof, "prefix": tag + "_"})
    lines.append(f"{mid}:0x{base:08X}:0x{bss:08X}:{tag}_")
prof = json.load(open(work / "lift-profile.json"))
prof["options"]["images"] = images
json.dump(prof, open(work / "lift-profile.json", "w"), indent=2)
(work / "rel-images.txt").write_text("\n".join(lines) + "\n")
print(f"rel_modules: {len(images)} battle-effect modules -> {work}/rel")
