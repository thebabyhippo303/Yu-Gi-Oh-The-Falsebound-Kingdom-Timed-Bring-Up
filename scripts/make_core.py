#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Lift and compile Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4) — main.dol plus all
233 relocatable battle-effect REL modules (effect/b_module.mrg + z_module.mrg) —
with the pinned Nimbus Lifter (70c9e2c) into one native core (.so on Linux, .dll on Windows).

  python3 -IB scripts/make_core.py /path/to/game.iso [--lift-only]

Standard library only. Writes only to FBK_WORK (default ../work next to this checkout).
Environment:
  FBK_WORK, FBK_OPT (default O3), FBK_FASTMEM (default 0), FBK_PSFAST (default 1),
  FBK_SPLIT_COLD (default 1 on ELF), FBK_PGO_GEN, FBK_PGO_USE, FBK_LTO (thin|full),
  FBK_BOLT_EMIT_RELOCS (0|1), FBK_MARCH, FBK_OUT_NAME, FBK_REL_ONLY (comma IDs for quick tests), JOBS.
"""
import concurrent.futures
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fbkdisc as discmod  # noqa: E402
import kami  # noqa: E402
import psfast as psfast_mod  # noqa: E402
import rel_modules as relmod  # noqa: E402
import rel_pic  # noqa: E402

WINDOWS = os.name == "nt"
KIT_COMMIT = "70c9e2c9b58d974e8929e955878f051981de7795"
KIT_ZIP_URL = f"https://github.com/thebabyhippo303/Nimbus-Lifter/archive/{KIT_COMMIT}.zip"
LLVM_MINGW = "llvm-mingw-20261215-ucrt-x86_64"
LLVM_MINGW_URL = f"https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/{LLVM_MINGW}.zip"
LLVM_MINGW_SHA256 = "3a8a99a53ba23f48e8f9c41214e3170a97aeb1b0b7d9dd2eb4e2c514669a2797"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_lifter_tree(lifter):
    sums = lifter / "SHA256SUMS"
    for line in sums.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        want, rel = line.split("  ", 1)
        target = lifter / rel
        if not target.is_file() or sha256_file(target) != want:
            raise RuntimeError(f"Nimbus Lifter integrity check failed on {rel}")


def ensure_lifter(work):
    lifter = Path(os.environ["NIMBUS_LIFTER"]) if os.environ.get("NIMBUS_LIFTER") else work / "Nimbus-Lifter"
    if not (lifter / "tools" / "nimbus-lifter" / "lift.py").is_file():
        work.mkdir(parents=True, exist_ok=True)
        if shutil.which("git"):
            print(f"make_core: cloning Nimbus Lifter -> {lifter}", flush=True)
            subprocess.run(["git", "-c", "core.autocrlf=false", "clone",
                            "https://github.com/thebabyhippo303/Nimbus-Lifter.git", str(lifter)], check=True)
        else:
            zpath = work / f".nimbus-lifter-{KIT_COMMIT[:12]}.zip"
            stage = work / f".nimbus-lifter-stage-{os.getpid()}"
            try:
                urllib.request.urlretrieve(KIT_ZIP_URL, zpath)
                shutil.rmtree(stage, ignore_errors=True)
                with zipfile.ZipFile(zpath) as zf:
                    zf.extractall(stage)
                extracted = next(stage.iterdir())
                if lifter.exists():
                    shutil.rmtree(lifter)
                extracted.replace(lifter)
            finally:
                zpath.unlink(missing_ok=True)
                shutil.rmtree(stage, ignore_errors=True)
    if not os.environ.get("NIMBUS_LIFTER") and (lifter / ".git").is_dir() and shutil.which("git"):
        head = subprocess.check_output(["git", "-C", str(lifter), "rev-parse", "HEAD"], text=True).strip()
        if head != KIT_COMMIT:
            subprocess.run(["git", "-C", str(lifter), "-c", "core.autocrlf=false", "fetch", "-q", "origin"], check=True)
            subprocess.run(["git", "-C", str(lifter), "-c", "core.autocrlf=false", "checkout", "-q", KIT_COMMIT], check=True)
    verify_lifter_tree(lifter)
    return lifter


def find_tool(cc_path, tool_base):
    ext = ".exe" if WINDOWS else ""
    cands = [cc_path.with_name(f"llvm-{tool_base}{ext}"), cc_path.with_name(tool_base + ext)]
    name = cc_path.name
    if "-clang" in name:
        prefix = name.split("-clang")[0]
        cands.insert(0, cc_path.with_name(f"{prefix}-{tool_base}{ext}"))
    for c in cands:
        if c.is_file():
            return c
    for w in (f"llvm-{tool_base}-20", f"llvm-{tool_base}", tool_base):
        found = shutil.which(w)
        if found:
            return Path(found)
    raise RuntimeError(f"make_core: missing {tool_base} alongside {cc_path}")


def ensure_windows_compiler(work):
    if os.environ.get("CC"):
        cc = Path(shutil.which(os.environ["CC"]) or os.environ["CC"]).absolute()
    else:
        tools = work / "tools"
        cc = tools / LLVM_MINGW / "bin" / "clang.exe"
        if not cc.is_file():
            tools.mkdir(parents=True, exist_ok=True)
            archive = tools / f"{LLVM_MINGW}.zip"
            if not archive.is_file():
                part = tools / f"{LLVM_MINGW}.zip.part"
                urllib.request.urlretrieve(LLVM_MINGW_URL, part)
                part.replace(archive)
            got = sha256_file(archive)
            if got != LLVM_MINGW_SHA256:
                archive.unlink(missing_ok=True)
                raise RuntimeError(f"{archive} SHA-256 mismatch")
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(tools)
            archive.unlink(missing_ok=True)
    return cc, find_tool(cc, "objdump"), find_tool(cc, "nm"), find_tool(cc, "objcopy")


def extract_main_dol(disc, dest):
    with open(disc, "rb") as f:
        header = f.read(0x440)
        dol_off = struct.unpack(">I", header[0x420:0x424])[0]
        f.seek(dol_off)
        h = f.read(0x100)
        offs = struct.unpack(">18I", h[0:72])
        sizes = struct.unpack(">18I", h[0x90:0x90 + 72])
        length = max([0x100] + [o + s for o, s in zip(offs, sizes) if s])
        f.seek(dol_off)
        dest.write_bytes(f.read(length))


def lifter_env(lifter):
    env = dict(os.environ, NIMBUS_SOURCE_ROOT=str(lifter), NIMBUS_TOOL_ROOT=str(lifter),
               PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return env


ROUNDEVEN_C = """
#include <stdint.h>
#include <string.h>
__attribute__((visibility("hidden"))) double roundeven(double x) {
    uint64_t u;
    memcpy(&u, &x, sizeof(u));
    uint64_t sign = u & 0x8000000000000000ULL;
    int raw_exp = (int)((u >> 52) & 0x7FF);
    if (raw_exp == 0x7FF) {
        if ((u & 0x000FFFFFFFFFFFFFULL) != 0) u |= 0x0008000000000000ULL;
        memcpy(&x, &u, sizeof(x));
        return x;
    }
    int exp = raw_exp - 1023;
    if (exp >= 52) return x;
    if (exp < -1) { memcpy(&x, &sign, sizeof(x)); return x; }
    if (exp == -1) {
        if ((u & 0x000FFFFFFFFFFFFFULL) == 0) { memcpy(&x, &sign, sizeof(x)); return x; }
        uint64_t one = sign | 0x3FF0000000000000ULL;
        memcpy(&x, &one, sizeof(x));
        return x;
    }
    uint64_t frac_mask = (1ULL << (52 - exp)) - 1ULL;
    uint64_t half = 1ULL << (51 - exp);
    uint64_t int_lsb = 1ULL << (52 - exp);
    uint64_t frac = u & frac_mask;
    u &= ~frac_mask;
    if (frac > half || (frac == half && (u & int_lsb) != 0)) u += int_lsb;
    memcpy(&x, &u, sizeof(x));
    return x;
}
"""


def src_uses_direct_gx(src_dir):
    dgx = src_dir / "DGX_SITES.tsv"
    if dgx.is_file():
        lines = [l for l in dgx.read_text(encoding="utf-8", errors="ignore").splitlines() if l.strip()]
        return len(lines) > 1
    return (src_dir / "nimbus_hand_gx.h").is_file()


def compile_units(cc, src_dir, units, flags, obj_sub, jobs, coff_pe, include_roundeven):
    obj_sub.mkdir(parents=True, exist_ok=True)

    def compile_one(item):
        idx, rel_c = item
        obj = obj_sub / f"part{idx:05d}.o"
        subprocess.run([str(cc), *flags, "-c", rel_c, "-o", str(obj)], cwd=str(src_dir), check=True)
        return obj

    if jobs > 1 and len(units) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            objs = list(pool.map(compile_one, enumerate(units)))
    else:
        objs = [compile_one(item) for item in enumerate(units)]

    if coff_pe:
        gx_hdr = src_dir / "nimbus_hand_gx.h"
        inc_strong = ""
        if gx_hdr.is_file() and src_uses_direct_gx(src_dir):
            strong_text = gx_hdr.read_text(encoding="utf-8").replace("__attribute__((weak, ", "__attribute__((")
            (obj_sub / "nimbus_hand_gx_strong.h").write_text(strong_text, encoding="utf-8")
            inc_strong = '#include "nimbus_hand_gx_strong.h"\n'
        if inc_strong or include_roundeven:
            shim_c = obj_sub / "win_pe_shim.c"
            shim_c.write_text('#include "generated.h"\n' + inc_strong + (ROUNDEVEN_C if include_roundeven else ""),
                              encoding="utf-8")
            shim_o = obj_sub / "win_pe_shim.o"
            subprocess.run([str(cc), *flags, "-I", str(obj_sub), "-c", str(shim_c), "-o", str(shim_o)],
                           cwd=str(src_dir), check=True)
            objs.append(shim_o)
    return objs


def prefix_image_objects(nm_bin, objcopy_bin, objs, prefix, tmp_dir):
    defined = set()
    for o in objs:
        listing = subprocess.check_output([str(nm_bin), "--defined-only", "--extern-only", str(o)], text=True)
        for line in listing.splitlines():
            parts = line.split()
            if parts and not parts[-1].startswith("__start_") and not parts[-1].startswith("__stop_"):
                defined.add(parts[-1])
    defined -= {"roundeven", "memcpy", "memset", "memmove", "fabs", "sqrt", "floor", "ceil"}
    renames = tmp_dir / f"{prefix}renames.txt"
    renames.write_text("".join(f"{n} {prefix}{n}\n" for n in sorted(defined)), encoding="utf-8")
    for o in objs:
        subprocess.run([str(objcopy_bin), f"--redefine-syms={renames}", str(o)], check=True)


def lift_all(disc, prof_dir, gw, out, game, jobs):
    """Lift main.dol + all relocatable battle-effect REL modules in parallel."""
    lifter = ensure_lifter(gw.parent)
    env = lifter_env(lifter)
    gw.mkdir(parents=True, exist_ok=True)
    for jf in prof_dir.glob("*.json"):
        shutil.copy2(jf, gw / jf.name)
    for tf in ("idle.txt",):
        if (prof_dir / tf).is_file():
            shutil.copy2(prof_dir / tf, gw / tf)

    only_env = os.environ.get("FBK_REL_ONLY", "").strip()
    only_ids = [int(x) for x in only_env.split(",") if x.strip()] if only_env else None
    rel_specs, _ = relmod.extract(disc, gw, relmod.DEFAULT_CANON_BASE, only_ids)

    dol_tmp = gw / f"_{game}_main.dol"
    extract_main_dol(disc, dol_tmp)
    try:
        print(f"make_core: lifting {game} main.dol with Nimbus Lifter {KIT_COMMIT[:7]} ({jobs} jobs)...", flush=True)
        subprocess.run([sys.executable, "-I", "-B", str(lifter / "tools" / "nimbus-lifter" / "lift.py"),
                        "--profile", str(gw / "lift-profile.json"),
                        "--input", str(dol_tmp),
                        "--jobs", str(1 if WINDOWS else jobs),
                        "--out", str(out)], cwd=str(gw), env=env, check=True)
    finally:
        dol_tmp.unlink(missing_ok=True)

    # Lift all REL images in parallel (1 job per REL, `jobs` workers across RELs)
    imgs_root = out / "images"
    imgs_root.mkdir(parents=True, exist_ok=True)
    print(f"make_core: lifting {len(rel_specs)} relocatable REL modules in parallel ({jobs} workers)...", flush=True)
    t0 = time.monotonic()

    def lift_one_rel(spec):
        tag = spec["prefix"].rstrip("_")
        rel_out = imgs_root / tag
        if (rel_out / "source" / "build.json").is_file() and (rel_out / "result.json").is_file():
            r = json.loads((rel_out / "result.json").read_text(encoding="utf-8"))
        else:
            if rel_out.exists():
                shutil.rmtree(rel_out)
            subprocess.run([sys.executable, "-I", "-B", str(lifter / "tools" / "nimbus-lifter" / "lift.py"),
                            "--profile", str(gw / spec["profile"]),
                            "--input", spec["file"],
                            "--jobs", "1",
                            "--out", str(rel_out)], cwd=str(gw), env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, check=True)
            r = json.loads((rel_out / "result.json").read_text(encoding="utf-8"))
        return {
            "id": spec["id"],
            "mid": spec["mid"],
            "prefix": spec["prefix"],
            "relocatable_base": spec["relocatable_base"],
            "source": f"images/{tag}/source",
            "compilation_units": r.get("compilation_units", 0),
            "input_sha256": r.get("image_sha256", ""),
            "metrics": r.get("metrics", {}),
            "source_manifest_sha256": r.get("source_manifest_sha256", ""),
        }

    done = 0
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futs = [pool.submit(lift_one_rel, spec) for spec in rel_specs]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())
            done += 1
            if done % 40 == 0 or done == len(rel_specs):
                print(f"  REL lift progress: {done}/{len(rel_specs)} ({time.monotonic() - t0:.1f}s)", flush=True)
    results.sort(key=lambda r: r["mid"])
    res_path = out / "result.json"
    res = json.loads(res_path.read_text(encoding="utf-8"))
    res["images"] = results
    res_path.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"make_core: lifted main + {len(results)} REL modules in {time.monotonic() - t0:.1f}s", flush=True)


def main(argv):
    lift_only = "--lift-only" in argv
    args = [a for a in argv if a != "--lift-only"]
    if len(args) < 1:
        print("usage: make_core.py /path/to/game.iso [--lift-only]", file=sys.stderr)
        return 2
    work = Path(os.environ.get("FBK_WORK") or ROOT.parent / "work")
    disc = discmod.import_disc(args[0])
    ok, msg = discmod.check(disc)
    if not ok:
        print(f"make_core: {msg}", file=sys.stderr)
        return 1
    game = discmod.game_id(disc)
    prof_dir = ROOT / "lift"
    gw = work / game
    out = gw / "ppc"
    jobs = int(os.environ.get("JOBS") or (os.cpu_count() or 4))
    started = time.monotonic()

    if not (out / "source" / "build.json").is_file() or not (out / "result.json").is_file():
        if out.exists():
            shutil.rmtree(out)
        lift_all(disc, prof_dir, gw, out, game, jobs)
    else:
        for tf in ("idle.txt",):
            if (prof_dir / tf).is_file():
                shutil.copy2(prof_dir / tf, gw / tf)
        if not (gw / "rel-images.txt").is_file() and (prof_dir / "rel-images.txt").is_file():
            shutil.copy2(prof_dir / "rel-images.txt", gw / "rel-images.txt")
        print(f"make_core: reusing lifted portable C in {out / 'source'}", flush=True)

    if lift_only:
        return 0

    coff_pe = WINDOWS or ("mingw" in (os.environ.get("CC") or "").lower())
    ext = ".dll" if coff_pe else ".so"
    if WINDOWS and not os.environ.get("CC"):
        cc, objdump, nm_bin, objcopy_bin = ensure_windows_compiler(work)
    else:
        cc_bin = os.environ.get("CC") or shutil.which("clang-20") or shutil.which("clang")
        if not cc_bin:
            print("make_core: clang is required", file=sys.stderr)
            return 1
        cc = Path(shutil.which(cc_bin) or cc_bin).absolute()
        objdump = find_tool(cc, "objdump") if coff_pe else find_tool(cc, "nm")
        nm_bin = find_tool(cc, "nm")
        objcopy_bin = find_tool(cc, "objcopy")

    opt = os.environ.get("FBK_OPT") or "O3"
    rel_opt = os.environ.get("FBK_REL_OPT") or opt
    icf_mode = os.environ.get("FBK_ICF", "all" if not coff_pe else "").strip().lower()
    use_fastmem = os.environ.get("FBK_FASTMEM", "0") != "0"
    use_psfast = os.environ.get("FBK_PSFAST", "1") != "0"
    use_split_cold = (not coff_pe) and (os.environ.get("FBK_SPLIT_COLD", "1") != "0")
    pgo_gen = os.environ.get("FBK_PGO_GEN", "").strip()
    pgo_use = os.environ.get("FBK_PGO_USE", "").strip()
    pgo_main_only = os.environ.get("FBK_PGO_MAIN_ONLY", "0") != "0"
    lto_mode = os.environ.get("FBK_LTO", "").strip().lower()
    rel_lto_flag = os.environ.get("FBK_REL_LTO", "0" if len(os.listdir(out / "images")) > 16 else "1") != "0" if (out / "images").is_dir() else True
    emit_relocs = (not coff_pe) and (os.environ.get("FBK_BOLT_EMIT_RELOCS", "0") != "0")
    march = os.environ.get("FBK_MARCH", "").strip()
    if pgo_gen and pgo_use:
        print("make_core: FBK_PGO_GEN and FBK_PGO_USE are mutually exclusive", file=sys.stderr)
        return 2
    if pgo_use and not Path(pgo_use).is_file():
        print(f"make_core: FBK_PGO_USE profile not found: {pgo_use}", file=sys.stderr)
        return 2

    res_path = out / "result.json"
    res = json.loads(res_path.read_text(encoding="utf-8"))
    src_dir = out / "source"
    plan = json.loads((src_dir / "build.json").read_text(encoding="utf-8"))
    dst = out / "native"
    dst.mkdir(parents=True, exist_ok=True)
    obj_dir = dst / f".obj-{os.getpid()}"
    shutil.rmtree(obj_dir, ignore_errors=True)
    obj_dir.mkdir(parents=True, exist_ok=True)

    try:
        def build_flags(raw_flags, allow_lto=True, opt_level=None, allow_pgo=True, march_override=None):
            o = opt_level or opt
            m = march if march_override is None else march_override
            flt = [f for f in raw_flags if not (coff_pe and f == "-fPIC") and not (use_fastmem and f == "-DNIMBUS_NO_FASTMEM")]
            flt += ["-Ifuncs", f"-{o}"]
            if m:
                flt += [f"-march={m}"]
            if not coff_pe:
                flt += ["-fno-semantic-interposition", "-ffunction-sections"]
            if use_fastmem:
                flt += ["-DNIMBUS_FM_NAKED", "-DNIMBUS_FM_NAKED_PLAIN"]
            if allow_pgo:
                if pgo_gen:
                    flt += [f"-fprofile-generate={pgo_gen}"]
                elif pgo_use:
                    flt += [f"-fprofile-use={pgo_use}", "-Wno-profile-instr-out-of-date", "-Wno-profile-instr-unprofiled"]
            if allow_lto and lto_mode in ("thin", "full"):
                flt += ["-flto=thin" if lto_mode == "thin" else "-flto"]
            return flt

        staged_main, st_main = psfast_mod.stage_tree(
            src_dir, obj_dir / "src_main", split_cold=use_split_cold, enable_psfast=use_psfast
        )
        stamp = kami.image_stamper(work)
        build_ids = {"main": stamp(src_dir, staged_main, optimization=opt,
                                   psfast=use_psfast, fastmem=use_fastmem)}
        main_flags = build_flags(plan["flags"], allow_lto=True)
        print(f"make_core: compiling main ({len(plan['units'])} units, psfast={st_main['sites']} sites, lto={lto_mode or 'off'}, pgo={'gen' if pgo_gen else ('use' if pgo_use else 'off')}) at -{opt} ({jobs} jobs)...", flush=True)
        objs = compile_units(cc, staged_main, plan["units"], main_flags, obj_dir / "main", jobs,
                             coff_pe=coff_pe, include_roundeven=True)
        req_exports = list(plan.get("exports", [])) + ["nimbus_core_build_id_v1"]
        if src_uses_direct_gx(src_dir) and "nimbus_gx_stream" not in req_exports:
            req_exports.append("nimbus_gx_stream")

        lld = None
        if not coff_pe:
            cand = cc.with_name("ld.lld")
            if cand.is_file():
                lld = cand
            else:
                found = shutil.which("ld.lld-20") or shutil.which("ld.lld")
                lld = Path(found) if found else None

        images = res.get("images", [])
        rel_lto = (not coff_pe) and (lld is not None) and (lto_mode in ("thin", "full")) and rel_lto_flag
        rel_pgo = (not pgo_main_only)
        rel_march = os.environ.get("FBK_REL_MARCH", "" if pgo_main_only else march).strip()
        cache_key_src = json.dumps({
            "cc": str(cc), "cc_mt": int(cc.stat().st_mtime), "coff_pe": coff_pe,
            "rel_opt": rel_opt, "march": rel_march, "fastmem": use_fastmem, "psfast": use_psfast,
            "split_cold": use_split_cold, "rel_lto": rel_lto,
            "pgo": ("gen:" + pgo_gen) if (rel_pgo and pgo_gen) else (("use:" + sha256_file(pgo_use)[:16]) if (rel_pgo and pgo_use) else "off"),
            "rel_pic_sha": sha256_file(ROOT / "scripts" / "rel_pic.py")[:16],
            "psfast_sha": sha256_file(ROOT / "scripts" / "psfast.py")[:16],
        }, sort_keys=True)
        rel_cache_dir = out / "rel-obj-cache" / hashlib.sha256(cache_key_src.encode()).hexdigest()[:16]
        rel_cache_dir.mkdir(parents=True, exist_ok=True)
        print(f"make_core: compiling {len(images)} REL images in parallel ({jobs} workers, opt=-{rel_opt}, lto={'on' if rel_lto else 'off'}, pgo={'on' if (rel_pgo and (pgo_gen or pgo_use)) else 'off'}, cache={rel_cache_dir.name})...", flush=True)
        t_rel = time.monotonic()

        def compile_one_rel(img):
            prefix = img["prefix"]
            img_src = out / img["source"]
            img_plan = json.loads((img_src / "build.json").read_text(encoding="utf-8"))
            cdir = rel_cache_dir / prefix
            meta_file = cdir / "meta.json"
            if meta_file.is_file():
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                cached_objs = [cdir / name for name in meta["objs"]]
                if all(p.is_file() for p in cached_objs):
                    return prefix, meta["bid"], cached_objs, meta["exports"]
            staged_img, _ = psfast_mod.stage_tree(
                img_src, obj_dir / f"src_{prefix}", split_cold=use_split_cold, enable_psfast=use_psfast
            )
            if img.get("relocatable_base"):
                rel_pic.apply(staged_img, int(img["relocatable_base"], 0))
            bid = stamp(img_src, staged_img, optimization=rel_opt, psfast=use_psfast, fastmem=use_fastmem)
            img_flags = build_flags(img_plan["flags"], allow_lto=rel_lto, opt_level=rel_opt, allow_pgo=rel_pgo, march_override=rel_march)
            img_objs = compile_units(cc, staged_img, img_plan["units"], img_flags, obj_dir / prefix, 1,
                                     coff_pe=coff_pe, include_roundeven=False)
            if rel_lto:
                joined = obj_dir / f"{prefix}image.o"
                rel_r = [str(cc), "-r", "-nostdlib", f"--ld-path={lld}",
                         "-flto=thin" if lto_mode == "thin" else "-flto"]
                if rel_pgo and pgo_use:
                    rel_r.append(f"-fprofile-use={pgo_use}")
                rel_r += ["-o", str(joined), *map(str, img_objs)]
                subprocess.run(rel_r, check=True)
                img_objs = [joined]
            prefix_image_objects(nm_bin, objcopy_bin, img_objs, prefix, obj_dir)
            ex = [prefix + "nimbus_core_build_id_v1"] + [prefix + e for e in img_plan.get("exports", [])]
            if img.get("relocatable_base"):
                ex.append(prefix + "nimbus_rel_delta")
            if src_uses_direct_gx(img_src):
                ex.append(prefix + "nimbus_gx_stream")
            tmp_cdir = rel_cache_dir / f".tmp-{prefix}-{os.getpid()}"
            shutil.rmtree(tmp_cdir, ignore_errors=True)
            tmp_cdir.mkdir(parents=True, exist_ok=True)
            saved_names = []
            for o in img_objs:
                shutil.copy2(o, tmp_cdir / o.name)
                saved_names.append(o.name)
            (tmp_cdir / "meta.json").write_text(json.dumps({"bid": bid, "objs": saved_names, "exports": ex}), encoding="utf-8")
            shutil.rmtree(cdir, ignore_errors=True)
            tmp_cdir.replace(cdir)
            return prefix, bid, [cdir / n for n in saved_names], ex

        rel_results = []
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = [pool.submit(compile_one_rel, img) for img in images]
            for fut in concurrent.futures.as_completed(futs):
                rel_results.append(fut.result())
                done += 1
                if done % 50 == 0 or done == len(images):
                    print(f"  REL compile progress: {done}/{len(images)} ({time.monotonic() - t_rel:.1f}s)", flush=True)
        rel_results.sort(key=lambda x: x[0])
        for prefix, bid, img_objs, ex in rel_results:
            build_ids[prefix] = bid
            objs.extend(img_objs)
            req_exports.extend(ex)

        # Write response file for huge object list (avoids Windows/Linux command line limits with 233 RELs!)
        rsp = obj_dir / "objs.rsp"
        rsp.write_text("\n".join(str(o).replace("\\", "/") for o in objs) + "\n", encoding="utf-8")

        out_name = os.environ.get("FBK_OUT_NAME", "").strip() or f"{game}{ext}"
        module = dst / out_name
        candidate = obj_dir / module.name
        link_cmd = [str(cc), "-shared"]
        if pgo_gen:
            link_cmd += [f"-fprofile-generate={pgo_gen}"]
        elif pgo_use and lto_mode in ("thin", "full"):
            link_cmd += [f"-fprofile-use={pgo_use}"]
        if lto_mode in ("thin", "full"):
            link_cmd += ["-flto=thin" if lto_mode == "thin" else "-flto"]
        if coff_pe:
            link_cmd += ["-Wl,--export-all-symbols", "-o", str(candidate), f"@{rsp}"]
        else:
            link_cmd += ["-Wl,-z,defs", "-Wl,-Bsymbolic-functions"]
            if emit_relocs:
                link_cmd += ["-Wl,--emit-relocs"]
            if (use_split_cold or lto_mode in ("thin", "full") or icf_mode in ("safe", "all")) and lld:
                link_cmd.extend([f"--ld-path={lld}"])
                if use_split_cold:
                    link_cmd.extend(["-Wl,-z,keep-text-section-prefix"])
                if icf_mode in ("safe", "all"):
                    link_cmd.extend([f"-Wl,--icf={icf_mode}"])
            link_cmd += ["-o", str(candidate), f"@{rsp}", "-lm"]
        print(f"make_core: linking {candidate.name} ({len(objs)} object files)...", flush=True)
        subprocess.run(link_cmd, check=True)
        if coff_pe:
            exports = subprocess.check_output([str(objdump), "-p", str(candidate)], text=True, errors="replace")
        else:
            exports = subprocess.check_output([str(nm_bin), "-D", "--defined-only", str(candidate)], text=True, errors="replace")
        for req in req_exports:
            if req not in exports:
                raise RuntimeError(f"compiled module {module} is missing required export {req}")

        mod_sha = sha256_file(candidate)
        os.replace(candidate, module)
    finally:
        shutil.rmtree(obj_dir, ignore_errors=True)

    res.update(status="compiled", core_build_ids=build_ids,
               module=module.relative_to(out).as_posix(),
               module_sha256=mod_sha,
               optimization=opt, fastmem=use_fastmem, split_cold=use_split_cold,
               elapsed_seconds=round(time.monotonic() - started, 3))
    res_path.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"make_core: built {module} ({res['metrics']['functions']} main funcs + {len(images)} REL images, "
          f"sha256 {mod_sha[:16]}..., -{opt}, {res['elapsed_seconds']}s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
