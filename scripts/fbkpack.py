#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 The SMS GC TNRP contributors.
"""User-supplied HD texture packs: validate, import from .zip/.7z archives or folders,
and resolve the directory root Eye of Providence reads (tex1_*.png / BC7 & ASTC .dds,
with optional 2x/3x/4x tier subfolders and manifest.json game ID verification).

  fbkpack.py check GID PATH       verify a texture pack directory or archive for GID
  fbkpack.py import GID PATH      stage/resolve pack for GID under WORK/textures/<GID>
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KNOWN_GAMES = ("GYFEA4",)
TIER_DIRS = ("2x", "3x", "4x", "2x-lite", "4x-lite", "bc7", "astc", "static")
GC_ID_RE = re.compile(r"(?<![A-Z0-9])([GDZBP][A-Z0-9]{2}[EJPU][A-Z0-9]{2})(?![A-Z0-9])")


def work_dir():
    return Path(os.environ.get("FBK_WORK") or ROOT.parent / "work")


def _is_tex_file(name):
    low = name.lower()
    return low.startswith("tex1_") and low.endswith((".png", ".dds"))


def _manifest_game(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        for k in ("game", "game_id", "gameId", "id"):
            v = str(data.get(k) or "").strip().upper()
            if len(v) == 6 and v.isalnum():
                return v
    except (OSError, ValueError, AttributeError):
        pass
    return ""


def _unwrap_root(base):
    cur = Path(base)
    for _ in range(3):
        if any(f.is_file() and _is_tex_file(f.name) for f in cur.iterdir()):
            return cur
        if (cur / "manifest.json").is_file():
            return cur
        subs = [p for p in cur.iterdir() if p.is_dir() and not p.name.startswith(".")]
        if any(p.name.lower() in TIER_DIRS for p in subs):
            return cur
        if len(subs) == 1:
            cur = subs[0]
            continue
        break
    return cur


def _detect_game_in_dir(root, extra_hint=""):
    for mf in (root / "manifest.json", root.parent / "manifest.json"):
        if mf.is_file():
            gid = _manifest_game(mf)
            if gid:
                return gid
    for part in (root.name, extra_hint):
        up = part.upper()
        for g in KNOWN_GAMES:
            if g in up:
                return g
        m = GC_ID_RE.search(up)
        if m:
            return m.group(1)
    return ""


def _count_textures(root):
    n = 0
    for p in root.iterdir():
        if p.is_file() and _is_tex_file(p.name):
            n += 1
        elif p.is_dir() and not p.name.startswith("."):
            for q in p.iterdir():
                if q.is_file() and _is_tex_file(q.name):
                    n += 1
                elif q.is_dir() and not q.name.startswith("."):
                    for r in q.iterdir():
                        if r.is_file() and _is_tex_file(r.name):
                            n += 1
    return n


def check_dir(gid, path):
    p = Path(path)
    if not p.is_dir():
        return False, None, f"texture pack folder not found: {p}"
    root = _unwrap_root(p)
    found_gid = _detect_game_in_dir(root, p.name)
    if found_gid and found_gid != gid:
        return False, None, f"wrong game: this pack is for {found_gid}, not {gid}"
    count = _count_textures(root)
    if count == 0:
        return False, None, f"no GameCube replacement textures (tex1_*.png / .dds) found in {p.name}"
    return True, root, f"{p.name} ({count:,} textures)"


def _archive_fingerprint(src):
    st = src.stat()
    h = hashlib.sha256()
    h.update(f"{src.name}:{st.st_size}:{int(st.st_mtime)}".encode("utf-8"))
    with open(src, "rb") as f:
        h.update(f.read(65536))
    return h.hexdigest()[:12]


def _validate_zip_members(z, gid, src_name):
    names = [n for n in z.namelist() if not n.endswith("/")]
    for n in names:
        parts = Path(n).parts
        if ".." in parts or Path(n).is_absolute():
            raise ValueError(f"unsafe path in archive: {n}")
    tex_count = sum(1 for n in names if _is_tex_file(Path(n).name))
    if tex_count == 0:
        raise ValueError(f"no GameCube replacement textures (tex1_*.png / .dds) found in {src_name}")
    for n in names:
        if Path(n).name.lower() == "manifest.json":
            try:
                data = json.loads(z.read(n).decode("utf-8", errors="replace"))
                for k in ("game", "game_id", "gameId", "id"):
                    v = str(data.get(k) or "").strip().upper()
                    if len(v) == 6 and v.isalnum() and v != gid:
                        raise ValueError(f"wrong game: this pack is for {v}, not {gid}")
            except ValueError:
                raise
            except Exception:
                pass
    m = GC_ID_RE.search(src_name.upper())
    if m and m.group(1) != gid:
        raise ValueError(f"wrong game: {src_name} is for {m.group(1)}, not {gid}")


def import_pack(gid, src):
    p = Path(src)
    if not p.exists():
        raise ValueError(f"path does not exist: {p}")
    if p.is_dir():
        ok, root, msg = check_dir(gid, p)
        if not ok:
            raise ValueError(msg)
        return root

    with open(p, "rb") as f:
        magic = f.read(6)
    is_zip = magic.startswith(b"PK\x03\x04")
    is_7z = magic.startswith(b"7z\xbc\xaf\x27\x1c")
    if not (is_zip or is_7z):
        raise ValueError(f"{p.name} is neither a texture pack folder nor a .zip/.7z archive")

    dest_base = work_dir() / "textures" / gid
    dest_base.mkdir(parents=True, exist_ok=True)
    fp = _archive_fingerprint(p)
    safe_stem = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in p.stem)[:48] or "pack"
    target = dest_base / f"{safe_stem}-{fp}"
    ready = target / ".fbk-pack-ready"
    if ready.is_file():
        ok, root, msg = check_dir(gid, target)
        if ok:
            return root

    if is_zip:
        with zipfile.ZipFile(p) as z:
            _validate_zip_members(z, gid, p.name)
            with tempfile.TemporaryDirectory(dir=dest_base) as tmp:
                stage = Path(tmp) / "unpack"
                stage.mkdir()
                z.extractall(stage)
                ok, root, msg = check_dir(gid, stage)
                if not ok:
                    raise ValueError(msg)
                if target.exists():
                    shutil.rmtree(target)
                stage.rename(target)
                ready.write_text(f"{p.name}\n", encoding="utf-8")
        ok, root, msg = check_dir(gid, target)
        if not ok:
            raise ValueError(msg)
        return root

    if not shutil.which("7z"):
        raise ValueError("7z is required to unpack a .7z texture pack (install p7zip-full / 7-Zip)")
    with tempfile.TemporaryDirectory(dir=dest_base) as tmp:
        stage = Path(tmp) / "unpack"
        stage.mkdir()
        subprocess.run(["7z", "x", "-y", f"-o{stage}", str(p)], check=True, capture_output=True)
        ok, root, msg = check_dir(gid, stage)
        if not ok:
            raise ValueError(msg)
        if target.exists():
            shutil.rmtree(target)
        stage.rename(target)
        ready.write_text(f"{p.name}\n", encoding="utf-8")
    ok, root, msg = check_dir(gid, target)
    if not ok:
        raise ValueError(msg)
    return root


def main(argv):
    if len(argv) < 4:
        print(__doc__.strip())
        return 2
    cmd, gid, src = argv[1], argv[2].upper(), argv[3]
    if gid not in KNOWN_GAMES:
        print(f"fbkpack: unknown game ID {gid}", file=sys.stderr)
        return 2
    try:
        if cmd == "check":
            if Path(src).is_dir():
                ok, root, msg = check_dir(gid, src)
                print(("ok: " if ok else "invalid: ") + msg)
                return 0 if ok else 1
            with zipfile.ZipFile(src) as z:
                _validate_zip_members(z, gid, Path(src).name)
            print(f"ok: {Path(src).name}")
            return 0
        if cmd == "import":
            root = import_pack(gid, src)
            print(root)
            return 0
    except (ValueError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as e:
        print(f"fbkpack: {e}", file=sys.stderr)
        return 1
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
