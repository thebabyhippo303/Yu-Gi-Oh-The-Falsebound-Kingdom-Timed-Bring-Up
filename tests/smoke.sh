#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Headless smoke run: boot the lifted core on EoP for a fixed number of
# video fields and require a clean stop with presented fields. A run
# that hits a loud stop (unmapped address, untranslated instruction,
# missing lifted function) fails here with the stop line.
#
#   tests/smoke.sh CORE.so DISC.iso EOP.so [FRAMES]
set -euo pipefail
cd "$(dirname "$0")/.."

CORE="${1:?usage: smoke.sh CORE.so DISC.iso EOP.so [FRAMES]}"
DISC="${2:?usage: smoke.sh CORE.so DISC.iso EOP.so [FRAMES]}"
EOP_LIB="${3:?usage: smoke.sh CORE.so DISC.iso EOP.so [FRAMES]}"
FRAMES="${4:-120}"

if [ -z "${DISPLAY:-}" ]; then
  if command -v xvfb-run >/dev/null; then
    exec xvfb-run -a -s "-screen 0 1280x720x24" "$0" "$CORE" "$DISC" "$EOP_LIB" "$FRAMES"
  fi
  echo "smoke: no DISPLAY and no xvfb-run; the EoP window needs one" >&2
  exit 1
fi

LOG="$(mktemp)"
trap 'rm -f "$LOG"' EXIT
timeout 180 ./build/fbk-gc \
  --core "$CORE" --disc "$DISC" --eop "$EOP_LIB" \
  --idle 0x80348814:-22976 \
  --eop-dir "$PWD/smoke-out/eop" \
  --save-dir "$PWD/smoke-out/saves" \
  --frames "$FRAMES" --uncapped --seconds 150 \
  --trace-mmio 2 --trace-spr 2 --trace-di 4 --trace-si 4 --trace-dsp 4 \
  >"$LOG" 2>&1 || { cat "$LOG"; echo "smoke: host exited non-zero" >&2; exit 1; }
cat "$LOG"
grep -q "stopped after $FRAMES fields" "$LOG" || { echo "smoke: frame limit not reached" >&2; exit 1; }
# (the host's own lines only: the renderer logs harmless "... unsupported" notes, e.g. GPU timestamps)
if grep -q "^fbk-gc: .*\(no lifted function\|unmapped address\|untranslated instruction\)\|^\[di\] unsupported command\|unsupported vector stub" "$LOG"; then
  echo "smoke: a loud stop fired (see log above)" >&2
  exit 1
fi
echo "smoke: PASS ($FRAMES fields)"
