#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Extract all 233 battle-effect REL modules of Yu-Gi-Oh! The Falsebound Kingdom
(effect/b_module.mrg [183] + effect/z_module.mrg [50]) for slot-independent
relocatable lifting at canonical base 0x81700000.

  rel_modules.py DISC OUT_DIR [--canon-base 0x81700000] [--only ID,ID,...]

Writes OUT_DIR/rel/mNNN.rel, OUT_DIR/rel-mNNN-profile.json, and OUT_DIR/rel-images.txt
(lines of ID:any:0x81700000:mNNN_). Everything stays inside OUT_DIR (never the repo).
"""
import argparse
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fbkdisc  # noqa: E402

ARCHIVES = ("effect/b_module.mrg", "effect/z_module.mrg")
DEFAULT_CANON_BASE = 0x81700000


def scan_all(disc):
    """Return sorted list of (mid, archive, rel_bytes, bss_size) for every REL in b_module/z_module."""
    found = {}
    for archive in ARCHIVES:
        data = fbkdisc.read_file(disc, archive)
        for at in range(0, len(data), 0x8000):
            h = data[at:at + 0x40]
            if len(h) < 0x40:
                break
            m, nxt, prv, nsec, secoff = struct.unpack(">5I", h[:20])
            ver = struct.unpack(">I", h[0x1C:0x20])[0]
            if not (0 < m < 10000 and nxt == 0 and prv == 0 and ver == 2 and 2 <= nsec <= 40 and secoff == 0x48):
                continue
            bss_size, rel_off, imp_off, imp_size = struct.unpack(">4I", h[0x20:0x30])
            secs = [struct.unpack(">II", data[at + secoff + 8 * i:at + secoff + 8 * i + 8]) for i in range(nsec)]
            end = max([rel_off, imp_off + imp_size] + [(o & ~1) + s for o, s in secs if o & ~1])
            imports = [struct.unpack(">I", data[at + imp_off + 8 * i:at + imp_off + 8 * i + 4])[0]
                       for i in range(imp_size // 8)]
            if any(x not in (0, m) for x in imports):
                raise RuntimeError(f"rel_modules: module {m} imports from {imports}")
            if end + ((bss_size + 31) & ~31) >= 0x8000:
                raise RuntimeError(f"rel_modules: module {m} exceeds 32 KiB slot ({end:#x} + {bss_size:#x})")
            if m in found:
                raise RuntimeError(f"rel_modules: duplicate module ID {m}")
            found[m] = (archive, data[at:at + end], bss_size)
    return [(m, *found[m]) for m in sorted(found)]


def extract(disc, out_dir, canon_base=DEFAULT_CANON_BASE, only_ids=None):
    out_dir = Path(out_dir)
    rel_dir = out_dir / "rel"
    rel_dir.mkdir(parents=True, exist_ok=True)
    mods = scan_all(disc)
    if only_ids is not None:
        want = set(only_ids)
        mods = [row for row in mods if row[0] in want]
    specs = []
    lines = []
    for mid, archive, data, bss_size in mods:
        rel_path = rel_dir / f"m{mid:03d}.rel"
        rel_path.write_bytes(data)
        bss = (canon_base + len(data) + 31) & ~31 if bss_size else 0
        opts = {"rel_base": f"0x{canon_base:08X}", "gx_profile": "dgx-rel.json"}
        if bss:
            opts["rel_bss"] = f"0x{bss:08X}"
        prefix = f"m{mid:03d}_"
        prof_name = f"rel-m{mid:03d}-profile.json"
        (out_dir / prof_name).write_text(
            json.dumps({"schema": 1, "target": "gc", "id": f"F{mid:05X}", "options": opts}, indent=1) + "\n",
            encoding="utf-8",
        )
        specs.append({
            "id": f"F{mid:05X}",
            "mid": mid,
            "archive": archive,
            "file": str(rel_path),
            "profile": prof_name,
            "prefix": prefix,
            "relocatable_base": f"0x{canon_base:08X}",
        })
        lines.append(f"{mid}:any:0x{canon_base:08X}:{prefix}")
    (out_dir / "rel-images.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return specs, lines


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("disc")
    ap.add_argument("out_dir")
    ap.add_argument("--canon-base", default=f"0x{DEFAULT_CANON_BASE:08X}")
    ap.add_argument("--only", default="", help="comma-separated module IDs to extract")
    args = ap.parse_args(argv)
    only = [int(x) for x in args.only.split(",") if x.strip()] if args.only else None
    specs, _ = extract(args.disc, args.out_dir, int(args.canon_base, 0), only)
    print(f"rel_modules: {len(specs)} relocatable battle-effect modules -> {Path(args.out_dir) / 'rel'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
