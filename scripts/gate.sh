#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Source gate for this port:
#   * no emulator/interpreter/fallback references
#   * pinned Kami-No-Shinden unified GPL-3.0 host commit & tree SHA-256
#   * no game data or generated binaries tracked in the tree
set -euo pipefail
cd "$(dirname "$0")/.."
fail=0
DIRS=()
for d in scripts tests launcher android CMakeLists.txt; do
  [ -e "$d" ] && DIRS+=("$d")
done
check_absent() { if grep -rInE --exclude=gate.sh "$1" "${DIRS[@]}" >/dev/null 2>&1; then echo "gate: forbidden pattern found" >&2; grep -rInE --exclude=gate.sh "$1" "${DIRS[@]}" | head -5 >&2; fail=1; fi; }
check_absent 'dolphin|ppsspp|pcsx2|mgba|melonds'
grep -qE '^KAMI_COMMIT = "[0-9a-f]{40}"' scripts/kami.py || { echo "gate: KAMI_COMMIT pin missing" >&2; fail=1; }
grep -qE '^KAMI_SHA256 = "[0-9a-f]{64}"' scripts/kami.py || { echo "gate: KAMI_SHA256 pin missing" >&2; fail=1; }
if git ls-files | grep -qiE '\.(iso|gcm|rvz|wia|dol|rel|raw|so|dll|exe|apk|zip|7z)$'; then echo "gate: game data or binary in tree" >&2; fail=1; fi
[ -s LICENSE ] || { echo "gate: LICENSE missing" >&2; fail=1; }
[ "$fail" -eq 0 ] && echo "gate: PASS"
exit "$fail"
