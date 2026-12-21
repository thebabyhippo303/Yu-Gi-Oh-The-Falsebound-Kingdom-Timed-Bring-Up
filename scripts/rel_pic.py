#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Make a staged Nimbus Lifter REL source tree slot-independent (relocatable).

A REL lifted at canonical base CANON_BASE (e.g. 0x81700000, size < 32 KiB)
only references its own address range [CANON_BASE, CANON_BASE + 0x8000) via
32-bit hex literals in lifted function bodies (R_PPC_ADDR16_HA/LO, ctx->pc,
ctx->lr). Rewriting those literals to (0x8170XXXXu + nimbus_rel_delta),
normalizing switch(ctx->pc) dispatchers, and normalizing sagas_dispatch /
sagas_dispatch_lookup lets Kami-No-Shinden run the single lifted image at
ANY heap slot where the game links that REL module.
"""
from pathlib import Path
import re

DEFAULT_CANON_BASE = 0x81700000


def apply(staged_dir, canon_base=DEFAULT_CANON_BASE):
    """Rewrite a staged REL source tree in-place to use nimbus_rel_delta."""
    staged = Path(staged_dir)
    if (canon_base & 0xFFFF) != 0:
        raise ValueError(f"canon_base must be 64 KiB aligned, got 0x{canon_base:08X}")
    hi = f"{(canon_base >> 16) & 0xFFFF:04X}"
    hi_u16 = (canon_base >> 16) & 0xFFFF
    hi_s16 = hi_u16 - 0x10000 if hi_u16 >= 0x8000 else hi_u16
    lis_expr = f"((u32)(s32)({hi_s16}) << 16)"
    lis_repl = f"({lis_expr} + nimbus_rel_delta)"
    base_lit = f"0x{canon_base:08X}u"
    pat = re.compile(rf"(?<![A-Za-z0-9_])0x{hi}[0-7][0-9A-Fa-f]{{3}}[uU]?\b", re.IGNORECASE)
    sw_norm = f"switch (((u32)(ctx->pc - ({base_lit} + nimbus_rel_delta)) < 0x8000u) ? (ctx->pc - nimbus_rel_delta) : ctx->pc)"

    # 1. Declare extern u32 nimbus_rel_delta in generated.h
    gen_h = staged / "generated.h"
    if gen_h.is_file():
        txt = gen_h.read_text(encoding="utf-8")
        if "nimbus_rel_delta" not in txt:
            txt += "\nextern u32 nimbus_rel_delta;\n"
            gen_h.write_text(txt, encoding="utf-8")

    # 2. Define exported nimbus_rel_delta in module.c
    mod_c = staged / "module.c"
    if mod_c.is_file():
        txt = mod_c.read_text(encoding="utf-8")
        if "nimbus_rel_delta" not in txt:
            txt += '\n__attribute__((used, visibility("default"))) u32 nimbus_rel_delta = 0;\n'
            mod_c.write_text(txt, encoding="utf-8")

    # 3. Rewrite canonical-base address literals in lifted function bodies (skip sagas_dc_* helpers)
    rewrites = 0
    for sub in ("unity", "funcs"):
        d = staged / sub
        if not d.is_dir():
            continue
        for cf in sorted(d.glob("*.c")):
            if cf.name.startswith("sagas_dc_"):
                continue
            lines = cf.read_text(encoding="utf-8").splitlines(keepends=True)
            changed = False
            out = []
            for line in lines:
                s = line.lstrip()
                if s.startswith("//") or s.startswith("case ") or s.startswith("#"):
                    out.append(line)
                    continue
                if lis_expr in line:
                    cnt = line.count(lis_expr)
                    line = line.replace(lis_expr, lis_repl)
                    rewrites += cnt
                    changed = True
                if f"0x{hi}".lower() in line.lower():
                    def repl(m):
                        nonlocal rewrites
                        rewrites += 1
                        tok = m.group(0)
                        if not tok.lower().endswith("u"):
                            tok += "u"
                        return f"({tok} + nimbus_rel_delta)"
                    new_line = pat.sub(repl, line)
                    if new_line != line:
                        changed = True
                        line = new_line
                if "switch (ctx->pc)" in line:
                    line = line.replace("switch (ctx->pc)", sw_norm)
                    changed = True
                out.append(line)
            if changed:
                cf.write_text("".join(out), encoding="utf-8")

    # 4. Normalize incoming guest addresses in direct.c (sagas_dispatch + sagas_dispatch_lookup)
    direct_c = staged / "direct.c"
    if direct_c.is_file():
        txt = direct_c.read_text(encoding="utf-8")
        if "nimbus_rel_delta" not in txt:
            decl = '#include "lookup.h"\nextern u32 nimbus_rel_delta;\n'
            assert '#include "lookup.h"\n' in txt, "unexpected direct.c header"
            txt = txt.replace('#include "lookup.h"\n', decl, 1)

            norm_lookup = (
                "void (*sagas_dispatch_lookup(u32 address))(CPUState*) {\n"
                f"    if ((u32)(address - ({base_lit} + nimbus_rel_delta)) < 0x8000u) address -= nimbus_rel_delta;\n"
            )
            assert "void (*sagas_dispatch_lookup(u32 address))(CPUState*) {\n" in txt
            txt = txt.replace("void (*sagas_dispatch_lookup(u32 address))(CPUState*) {\n", norm_lookup, 1)

            norm_disp = (
                "int sagas_dispatch(CPUState* ctx, u32 address) {\n"
                f"    if ((u32)(address - ({base_lit} + nimbus_rel_delta)) < 0x8000u) address -= nimbus_rel_delta;\n"
            )
            assert "int sagas_dispatch(CPUState* ctx, u32 address) {\n" in txt
            txt = txt.replace("int sagas_dispatch(CPUState* ctx, u32 address) {\n", norm_disp, 1)
            direct_c.write_text(txt, encoding="utf-8")

    return rewrites
