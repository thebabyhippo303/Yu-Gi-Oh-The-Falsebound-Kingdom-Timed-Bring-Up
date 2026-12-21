#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# One-time setup for Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4):
# fetch Eye of Providence 0.1.10, build the shared Kami-No-Shinden host,
# and (when a disc is given) stage it and lift main.dol + all 233 REL modules.
#
#   scripts/setup.sh [DISC.iso | ARCHIVE.7z/.zip]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
export FBK_WORK="$WORK"

missing=()
for c in git cmake ninja python3 patch nm curl tar sha256sum; do command -v "$c" >/dev/null || missing+=("$c"); done
command -v clang-20 >/dev/null || command -v clang >/dev/null || missing+=("clang-20")
if [ ${#missing[@]} -gt 0 ]; then
  echo "setup: missing: ${missing[*]}" >&2
  exit 1
fi
mkdir -p "$WORK"

echo "== Eye of Providence (renderer)"
if [ -n "${EOP_LIB:-}" ] && [ -f "$EOP_LIB" ]; then echo "setup: using EOP_LIB=$EOP_LIB"; else "$ROOT/scripts/build_eop.sh"; fi

echo "== host"
"$ROOT/scripts/build_host.sh"

if [ $# -gt 0 ]; then
  echo "== disc"
  DISC="$(python3 -I "$ROOT/scripts/fbkdisc.py" import "$1")"
  GAME="$(python3 -I "$ROOT/scripts/fbkdisc.py" info "$DISC" | cut -d" " -f1)"
  GW="$WORK/$GAME"
  echo "== core ($GAME)"
  if ls "$GW"/core/*.so >/dev/null 2>&1; then
    echo "setup: using the core you supplied in $GW/core"
  else
    "$ROOT/scripts/make_core.sh" "$DISC"
  fi
  echo "setup: done. Play with scripts/launcher.sh, or scripts/run.sh"
else
  echo "setup: done. Give your disc to the launcher (scripts/launcher.sh) or run scripts/setup.sh DISC"
fi
