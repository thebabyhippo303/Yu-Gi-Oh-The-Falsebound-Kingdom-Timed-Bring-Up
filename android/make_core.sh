#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Cross-compile GYFEA4 and its battle modules with the desktop lift and Android NDK r29.
#   ANDROID_NDK=/path/to/android-ndk-r29 android/make_core.sh /path/to/game.iso
# FBK_REL_OPT overrides FBK_OPT for battle modules only (e.g. Os). FBK_ICF accepts none, safe or all.
# FBK_PGO_MAIN_ONLY=1 trains only main.dol. FBK_REL_LTO=1 opts RELs in to link-time optimization.
# FBK_PREPARE_RELS=1 prepares reusable module objects without linking a core. FBK_REL_CACHE=0 disables reuse.
# All Android products are kept out of the portable source and desktop output.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$REPO_ROOT")/work}"
DISC="${1:?usage: ANDROID_NDK=... android/make_core.sh /path/to/game.iso}"
: "${ANDROID_NDK:?set ANDROID_NDK to Android NDK r29}"

TOOLCHAIN="$ANDROID_NDK/toolchains/llvm/prebuilt/linux-x86_64/bin"
CC="$TOOLCHAIN/aarch64-linux-android30-clang"
STRIP="$TOOLCHAIN/llvm-strip"
NM="$TOOLCHAIN/llvm-nm"
OBJCOPY="$TOOLCHAIN/llvm-objcopy"
[ -x "$CC" ] || { echo "android/make_core.sh: compiler not found: $CC" >&2; exit 1; }

GAME=GYFEA4
GW="$WORK/$GAME"
PPC="$GW/ppc"
if [ -e "$PPC" ] && { [ ! -f "$PPC/source/build.json" ] || [ ! -f "$PPC/result.json" ]; }; then
  echo "Incomplete lift. Wait for it to finish or choose a fresh FBK_WORK directory." >&2
  exit 1
fi
if [ -f "$PPC/result.json" ]; then
  # Leave the common lift strictly read-only while other targets compile it.
  FBK_WORK="$WORK" python3 -IB "$REPO_ROOT/scripts/fbkdisc.py" import "$DISC" >/dev/null
else
  FBK_WORK="$WORK" python3 -IB "$REPO_ROOT/scripts/make_core.py" "$DISC" --lift-only
fi
cmp "$GW/rel-images.txt" "$REPO_ROOT/lift/rel-images.txt" || {
  echo "Battle module map differs from lift/rel-images.txt" >&2
  exit 1
}

OUT_DIR="$GW/android-core"
mkdir -p "$OUT_DIR"
OPT="${FBK_OPT:-O3}"
JOBS="${JOBS:-$(nproc)}"
FASTMEM="${FBK_FASTMEM:-0}"
PSFAST="${FBK_PSFAST:-1}"
SPLIT_COLD="${FBK_SPLIT_COLD:-1}"
KEEP_UNSTRIPPED="${FBK_KEEP_UNSTRIPPED:-}"
PGO_GEN="${FBK_PGO_GEN:-}"
PGO_USE="${FBK_PGO_USE:-}"
LTO_MODE="${FBK_LTO:-}"
BOLT_RELOCS="${FBK_BOLT_EMIT_RELOCS:-0}"
OUT_NAME="${FBK_OUT_NAME:-}"
echo "android/make_core.sh: cross-compiling $GAME for arm64-v8a (-$OPT, fastmem=$FASTMEM, psfast=$PSFAST, split_cold=$SPLIT_COLD, lto=${LTO_MODE:-off}, pgo=${PGO_GEN:+gen}${PGO_USE:+use}, bolt_relocs=$BOLT_RELOCS, $JOBS jobs)"

python3 -IB - "$REPO_ROOT" "$PPC" "$OUT_DIR" "$GAME" "$CC" "$STRIP" "$NM" "$OBJCOPY" "$OPT" "$JOBS" "$FASTMEM" "$PSFAST" "$SPLIT_COLD" "$KEEP_UNSTRIPPED" "$PGO_GEN" "$PGO_USE" "$LTO_MODE" "$BOLT_RELOCS" "$OUT_NAME" <<'PY'
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

repo_root = Path(sys.argv[1])
ppc_dir = Path(sys.argv[2])
out_dir = Path(sys.argv[3])
game = sys.argv[4]
cc, strip, nm, objcopy = sys.argv[5], sys.argv[6], sys.argv[7], sys.argv[8]
opt = sys.argv[9]
rel_opt = os.environ.get("FBK_REL_OPT") or opt
icf = os.environ.get("FBK_ICF") or "none"
if icf not in ("none", "safe", "all"):
    raise SystemExit("FBK_ICF must be none, safe or all")
if not {opt, rel_opt} <= {"O0", "O1", "O2", "O3", "Os", "Oz"}:
    raise SystemExit("Unsupported FBK_OPT or FBK_REL_OPT")
print(f"  flags: main -{opt}, battle -{rel_opt}, ICF {icf}", flush=True)
jobs = int(sys.argv[10])
use_fastmem = sys.argv[11] != "0"
use_psfast = sys.argv[12] != "0"
use_split_cold = sys.argv[13] != "0"
keep_unstripped = sys.argv[14]
pgo_gen = sys.argv[15].strip()
pgo_use = sys.argv[16].strip()
lto_mode = sys.argv[17].strip().lower()
emit_relocs = sys.argv[18] != "0"
out_name = sys.argv[19].strip()
rel_pgo = bool(pgo_gen or pgo_use) and os.environ.get("FBK_PGO_MAIN_ONLY") != "1"
rel_lto = lto_mode in ("thin", "full") and os.environ.get("FBK_REL_LTO") == "1"
use_cache = not (rel_lto or rel_pgo) and os.environ.get("FBK_REL_CACHE") != "0"
prepare_only = os.environ.get("FBK_PREPARE_RELS") == "1"
if prepare_only and not use_cache:
    raise SystemExit("FBK_PREPARE_RELS needs cacheable modules without profile or LTO flags")
if pgo_gen and pgo_use:
    raise SystemExit("android/make_core.sh: FBK_PGO_GEN and FBK_PGO_USE are mutually exclusive")
if pgo_use and not Path(pgo_use).is_file():
    raise SystemExit(f"android/make_core.sh: FBK_PGO_USE profile not found: {pgo_use}")

sys.path.insert(0, str(repo_root / "scripts"))
import kami
import psfast as psfast_mod
import rel_pic
from make_core import compile_units, prefix_image_objects, src_uses_direct_gx
sys.path.insert(0, str(repo_root / "android"))
from rel_dispatch import verify_images

res = json.loads((ppc_dir / "result.json").read_text())
manifest = verify_images(ppc_dir.parent / "rel-images.txt", res)
src_dir = ppc_dir / "source"
plan = json.loads((src_dir / "build.json").read_text())


# The stamp covers all staged C and headers. Also bind the exact unit list,
# flags, target, NDK identity and object joining rules, and recheck file bytes.
tool_id = (Path(cc).name, subprocess.check_output([cc, "--version"], text=True),
           hashlib.sha256((repo_root / "android/make_core.sh").read_bytes()).hexdigest(),
           hashlib.sha256((repo_root / "scripts/make_core.py").read_bytes()).hexdigest())
cache_dir = out_dir / "rel-cache"


def compile_tree(tree_src: Path, tree_plan: dict, stage_dir: Path, obj_sub: Path, label: str, canon_base=None):
    croot, stats = psfast_mod.stage_tree(
        tree_src, stage_dir, split_cold=use_split_cold, enable_psfast=use_psfast
    )
    if canon_base is not None:
        rel_pic.apply(croot, canon_base)
    level = opt if canon_base is None else rel_opt
    build_id = stamp(tree_src, croot, optimization=level, psfast=use_psfast, fastmem=use_fastmem)
    base_flags = [f for f in tree_plan["flags"] if not (use_fastmem and f == "-DNIMBUS_NO_FASTMEM")]
    flags = [*base_flags, "-Ifuncs", "-" + level, "-fno-semantic-interposition", "-ffunction-sections"]
    if use_fastmem:
        flags += ["-DNIMBUS_FM_NAKED_A64", "-DNIMBUS_FM_PRESERVE_STORE"]
    if canon_base is None or rel_pgo:
        if pgo_gen:
            flags += [f"-fprofile-generate={pgo_gen}"]
        elif pgo_use:
            flags += [f"-fprofile-use={pgo_use}"]
    if lto_mode in ("thin", "full") and (canon_base is None or rel_lto):
        flags += ["-flto=thin" if lto_mode == "thin" else "-flto"]

    cache = None
    if canon_base is not None and use_cache:
        recipe = (tool_id, label, build_id, flags, tree_plan["units"])
        key = hashlib.sha256(json.dumps(recipe).encode()).hexdigest()
        cache = cache_dir / key
        obj = cache / "image.o"
        if obj.is_file() and (cache / "sha256").is_file():
            if hashlib.sha256(obj.read_bytes()).hexdigest() == (cache / "sha256").read_text().strip():
                return None, stats, build_id, cache
    objects = compile_units(cc, croot, tree_plan["units"], flags, obj_sub,
                            jobs if canon_base is None else 1, coff_pe=False, include_roundeven=False)
    return objects, stats, build_id, cache


t0 = time.monotonic()
total_units = len(plan["units"])
ps_summary = {}
build_ids = {}
stamp = kami.image_stamper(out_dir.parents[1])
with tempfile.TemporaryDirectory(dir=out_dir, prefix=".obj-") as tmp:
    tmp_path = Path(tmp)
    objects = []
    if not prepare_only:
        print(f"  ARM64 main: {len(plan['units'])} units", flush=True)
        objects, st_main, build_ids["main"], _ = compile_tree(
            src_dir, plan, tmp_path / "src_main", tmp_path / "obj_main", "main")
        ps_summary["main"] = st_main
    exports = list(plan.get("exports", [])) + ["nimbus_core_build_id_v1"]
    if src_uses_direct_gx(src_dir) and "nimbus_gx_stream" not in exports:
        exports.append("nimbus_gx_stream")
    if use_fastmem:
        for fm_sym in ("sagas_fastmem_base", "sagas_fastmem_extable"):
            if fm_sym not in exports:
                exports.append(fm_sym)

    def compile_image(img):
        prefix = img["prefix"]
        img_src = ppc_dir / img["source"]
        img_plan = json.loads((img_src / "build.json").read_text())
        parts, stats, build_id, cache = compile_tree(
            img_src, img_plan, tmp_path / f"src_{prefix}", tmp_path / f"obj_{prefix}", prefix,
            int(img["relocatable_base"], 0))
        if parts is None:
            joined = cache / "image.o"
        else:
            joined = tmp_path / f"{prefix}image.o"
            rel_r = ["-r", "-nostdlib"]
            if rel_lto:
                rel_r.append("-flto=thin" if lto_mode == "thin" else "-flto")
            if rel_pgo and pgo_use:
                rel_r.append(f"-fprofile-use={pgo_use}")
            subprocess.run([cc, *rel_r, "-o", str(joined), *map(str, parts)], check=True)
            prefix_image_objects(nm, objcopy, [joined], prefix, tmp_path)
            if cache is not None:
                cache.mkdir(parents=True, exist_ok=True)
                digest = tmp_path / f"{prefix}image.sha256"
                digest.write_text(hashlib.sha256(joined.read_bytes()).hexdigest())
                os.replace(joined, cache / "image.o")
                os.replace(digest, cache / "sha256")
                joined = cache / "image.o"
        required = list(img_plan.get("exports", [])) + ["nimbus_core_build_id_v1", "nimbus_rel_delta"]
        if src_uses_direct_gx(img_src):
            required.append("nimbus_gx_stream")
        return prefix, joined, stats, build_id, len(img_plan["units"]), [prefix + name for name in required], parts is None

    cache_hits = 0
    images = res["images"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        for i, result in enumerate(pool.map(compile_image, images), 1):
            prefix, joined, stats, build_id, count, required, cached = result
            cache_hits += int(cached)
            ps_summary[prefix] = stats
            build_ids[prefix] = build_id
            total_units += count
            objects.append(joined)
            exports.extend(required)
            if i % 25 == 0 or i == len(images):
                print(f"  ARM64 battle modules: {i}/{len(images)}", flush=True)

    print(f"  Reused {cache_hits}/{len(images)} verified battle objects", flush=True)
    if prepare_only:
        raise SystemExit(0)

    raw_so = tmp_path / f"{game}.so"
    link_flags = ["-shared", "-Wl,-z,defs", "-Wl,-Bsymbolic-functions", "-Wl,-z,max-page-size=16384"]
    if icf != "none":
        link_flags.append(f"-Wl,--icf={icf}")
    if use_split_cold:
        link_flags.append("-Wl,-z,keep-text-section-prefix")
    if lto_mode in ("thin", "full"):
        link_flags.append("-flto=thin" if lto_mode == "thin" else "-flto")
    if pgo_gen:
        link_flags.append(f"-fprofile-generate={pgo_gen}")
    elif pgo_use:
        link_flags.append(f"-fprofile-use={pgo_use}")
    if emit_relocs:
        real_lld = Path(cc).resolve().parent / "ld.lld"
        nofix = tmp_path / "ld.lld"
        nofix.write_text(
            "#!/usr/bin/env bash\n"
            "args=()\n"
            "for a in \"$@\"; do [ \"$a\" = \"--fix-cortex-a53-843419\" ] || args+=(\"$a\"); done\n"
            f"exec \"{real_lld}\" \"${{args[@]}}\"\n",
            encoding="utf-8",
        )
        nofix.chmod(0o755)
        link_flags += [f"--ld-path={nofix}", "-Wl,--emit-relocs", "-Wl,--pack-dyn-relocs=none", "-Wl,--no-relax"]
    subprocess.run([cc, *link_flags, "-o", str(raw_so), *map(str, objects), "-lm"], check=True)
    if keep_unstripped:
        kp = Path(keep_unstripped)
        kp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(raw_so, kp)
    if not emit_relocs:
        subprocess.run([strip, "--strip-unneeded", str(raw_so)], check=True)

    sym_out = subprocess.check_output([nm, "-D", "--defined-only", str(raw_so)], text=True)
    public = {line.split()[-1] for line in sym_out.splitlines() if line.split()}
    missing = [e for e in exports if e not in public]
    if missing:
        raise SystemExit(f"android/make_core.sh: missing expected exports: {missing}")

    dst_so = out_dir / (out_name if out_name else f"{game}.so")
    os.replace(raw_so, dst_so)

h = hashlib.sha256()
with dst_so.open("rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
digest = h.hexdigest()
elapsed = round(time.monotonic() - t0, 2)
meta = {
    "id": game,
    "abi": "arm64-v8a",
    "core_build_ids": build_ids,
    "optimization": opt,
    "rel_optimization": rel_opt,
    "icf": icf,
    "rel_cache_hits": cache_hits,
    "rel_pgo": rel_pgo,
    "rel_lto": rel_lto,
    "fastmem": use_fastmem,
    "psfast": ps_summary if use_psfast else False,
    "split_cold": use_split_cold,
    "compilation_units": total_units,
    "images": [i["prefix"] for i in res.get("images", [])],
    "module": dst_so.name,
    "rel_manifest_sha256": hashlib.sha256(manifest).hexdigest(),
    "module_sha256": digest,
    "size_bytes": dst_so.stat().st_size,
    "compile_seconds": elapsed,
}
(out_dir / "result-android.json").write_text(json.dumps(meta, indent=2) + "\n")
print(f"android/make_core.sh: built {dst_so} ({total_units} units, {len(res.get('images', []))} REL image(s), "
      f"fastmem={use_fastmem}, {dst_so.stat().st_size / (1024*1024):.1f} MiB, {elapsed}s, sha256 {digest[:16]}...)")
PY
