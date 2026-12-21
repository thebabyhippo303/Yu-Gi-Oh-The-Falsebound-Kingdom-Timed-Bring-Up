# SPDX-License-Identifier: GPL-3.0-only
"""Validate the exact battle dispatch map before compiling or packaging it."""
import re


def read_map(path):
    if not path.is_file():
        raise SystemExit(f"Missing battle dispatch map: {path}")
    payload = path.read_bytes()
    rows = {}
    for line in payload.decode("ascii").splitlines():
        spec = line.strip()
        if not spec or spec.startswith("#"):
            continue
        match = re.fullmatch(r"(0|[1-9][0-9]*):any:0x81700000:(m[0-9]+_)", spec)
        if not match:
            raise SystemExit(f"Invalid battle module: {spec}")
        mid = int(match[1])
        if mid in rows or match[2] != f"m{mid:03d}_":
            raise SystemExit(f"Duplicate or mismatched battle module: {spec}")
        rows[mid] = match[2]
    # The USA disc contains IDs 7 through 239, split over the two effect archives.
    if set(rows) != set(range(7, 240)):
        raise SystemExit(f"Expected battle modules 7 through 239, got {len(rows)} entries")
    return payload, rows


def verify_images(path, result):
    data, rows = read_map(path)
    images = result.get("images", [])
    if (result.get("id") != "GYFEA4" or len(images) != len(rows)
            or any(int(img.get("relocatable_base", "0"), 0) != 0x81700000 for img in images)
            or {img.get("mid"): img.get("prefix") for img in images} != rows):
        raise SystemExit("The lifted images and battle module list disagree. Use a fresh FBK_WORK.")
    return data


def verify_symbols(rows, symbols):
    required = {prefix + name for prefix in rows.values()
                for name in ("nimbus_get_module", "nimbus_core_build_id_v1", "nimbus_rel_delta")}
    required.update(("nimbus_get_module", "nimbus_core_build_id_v1", "nimbus_gx_stream"))
    missing = required - symbols
    if missing:
        raise SystemExit(f"Core and REL manifest disagree. Missing {sorted(missing)[0]}")
