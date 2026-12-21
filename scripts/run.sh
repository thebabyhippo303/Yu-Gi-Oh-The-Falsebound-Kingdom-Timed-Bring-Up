#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Play Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4) from the command line.
#
#   scripts/run.sh [DISC.iso | DISC.nkit.iso | DISC.rvz | ARCHIVE.7z/.zip] [host options...]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
export FBK_WORK="$WORK"

DISC=""
if [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; then DISC="$1"; shift; fi
DISC="${DISC:-${FBK_DISC:-}}"
if [ -z "$DISC" ]; then
  DISC="$(ls "$WORK"/disc/*.iso "$WORK"/disc/*.gcm 2>/dev/null | head -1 || true)"
  [ -n "$DISC" ] || { echo "run: give your disc (ISO, NKit ISO, RVZ/WIA, or the 7z/zip it came in)" >&2; exit 2; }
fi
DISC="$(python3 -I "$ROOT/scripts/fbkdisc.py" import "$DISC")"
GAME="$(python3 -I "$ROOT/scripts/fbkdisc.py" info "$DISC" | cut -d" " -f1)"
GW="$WORK/$GAME"

HOST="${FBK_HOST:-$ROOT/build/kami-gc}"
[ -x "$HOST" ] || [ ! -x "$ROOT/bin/kami-gc" ] || HOST="$ROOT/bin/kami-gc"
[ -x "$HOST" ] || "$ROOT/scripts/build_host.sh"

CORE="${FBK_CORE:-$(ls "$GW"/core/*.so "$GW"/ppc/native/*.so "$WORK"/ppc/native/*.so 2>/dev/null | head -1 || true)}"
if [ -z "$CORE" ] && [ -d "$ROOT/cores/$GAME" ]; then
  CPU_FLAGS="$(grep -m1 '^flags' /proc/cpuinfo 2>/dev/null || true)"
  if echo "$CPU_FLAGS" | grep -qw avx2 && echo "$CPU_FLAGS" | grep -qw bmi2 && echo "$CPU_FLAGS" | grep -qw fma && [ -f "$ROOT/cores/$GAME/$GAME.so" ]; then
    CORE="$ROOT/cores/$GAME/$GAME.so"
  elif [ -f "$ROOT/cores/$GAME/$GAME-base.so" ]; then
    CORE="$ROOT/cores/$GAME/$GAME-base.so"
  elif [ -f "$ROOT/cores/$GAME/$GAME.so" ]; then
    CORE="$ROOT/cores/$GAME/$GAME.so"
  fi
fi
if [ -z "$CORE" ]; then
  "$ROOT/scripts/make_core.sh" "$DISC"
  CORE="$(ls "$GW"/ppc/native/*.so | head -1)"
fi
if command -v nm >/dev/null; then
  SYMS="$(nm -D --defined-only "$CORE")"
  for s in nimbus_gx_stream; do
    printf '%s\n' "$SYMS" | grep -w "$s" >/dev/null || { echo "run: $CORE is an older lift (no $s); remove $GW/ppc and run scripts/make_core.sh" >&2; exit 1; }
  done
fi

if [ -z "${EOP_LIB:-}" ]; then
  for c in $(ls -d "$WORK"/eye-of-providence-*-linux-x86_64 "$ROOT"/eye-of-providence-*-linux-x86_64 2>/dev/null | sort -rV | sed 's|$|/lib/libsagas_live_graphics.so|') \
           "$WORK/eye-of-providence/build/renderer/base/native/sagas/libsagas_live_graphics.so" \
           "$HOME/eye-of-providence-public/build/renderer/base/native/sagas/libsagas_live_graphics.so"; do
    [ -f "$c" ] && { EOP_LIB="$c"; break; }
  done
fi
[ -n "${EOP_LIB:-}" ] && [ -f "$EOP_LIB" ] || { echo "run: Eye of Providence is required: run scripts/setup.sh or set EOP_LIB" >&2; exit 1; }

IDLE_VAL="${FBK_IDLE:-}"
if [ -z "$IDLE_VAL" ]; then
  for ic in "$GW/idle.txt" "$ROOT/lift/$GAME/idle.txt" "$ROOT/lift/idle.txt"; do
    [ -f "$ic" ] && { IDLE_VAL="$(tr -d ' \t\r\n' < "$ic")"; break; }
  done
fi
IDLE=()
[ -n "$IDLE_VAL" ] && [ "$IDLE_VAL" != "0" ] && IDLE=(--idle "$IDLE_VAL")

if [ ! -f "$WORK/eop/user/performance.ini" ]; then
  mkdir -p "$WORK/eop/user"
  printf '%s=1\n' fps speed maximum load frametime vi resolution > "$WORK/eop/user/performance.ini"
fi

REL_ARGS=()
for rc in "$GW/rel-images.txt" "$ROOT/lift/$GAME/rel-images.txt" "$ROOT/lift/rel-images.txt" "$WORK/rel-images.txt"; do
  if [ -f "$rc" ]; then
    REL_ARGS=(--rel-images-file "$rc")
    break
  fi
done

TARGET_FPS_ARGS=()
case "$GAME" in
  GYFEA4) TARGET_FPS_ARGS=(--target-fps 30) ;;
esac

TEX_PACK="${FBK_TEX_PACK:-}"
if [ -z "$TEX_PACK" ] && [ -f "$WORK/launcher-settings.json" ]; then
  TEX_PACK="$(python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print((d.get("texture_packs") or {}).get(sys.argv[2], ""))' "$WORK/launcher-settings.json" "$GAME" 2>/dev/null || true)"
fi
TEX_ARGS=()
[ -n "$TEX_PACK" ] && [ -d "$TEX_PACK" ] && TEX_ARGS=(--texture-pack "$TEX_PACK")

SEED_DIR="${FBK_SHADER_SEED:-}"
if [ -z "$SEED_DIR" ]; then
  for d in "$ROOT/shaders" "$ROOT/bin"; do
    [ -f "$d/initial_pipeline_cache.db" ] && { SEED_DIR="$d"; break; }
  done
fi
SEED_ARGS=()
[ -n "$SEED_DIR" ] && [ -f "$SEED_DIR/initial_pipeline_cache.db" ] && SEED_ARGS=(--shader-seed "$SEED_DIR")

mkdir -p "$WORK/saves/$GAME"
exec "$HOST" --core "$CORE" "${REL_ARGS[@]}" "${IDLE[@]}" "${TARGET_FPS_ARGS[@]}" "${TEX_ARGS[@]}" "${SEED_ARGS[@]}" \
  --disc "$DISC" --eop "$EOP_LIB" \
  --eop-dir "$WORK/eop" --save-dir "$WORK/saves/$GAME" "$@"
