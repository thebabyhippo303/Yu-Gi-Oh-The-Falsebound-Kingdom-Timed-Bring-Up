#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Build the unified Kami-No-Shinden GameCube host (build/kami-gc) and its contract tests.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
KAMI="$(python3 -IB "$ROOT/scripts/kami.py" --work "$WORK")"
export CC="${CC:-$(command -v clang-20 || command -v clang)}" CXX="${CXX:-$(command -v clang++-20 || command -v clang++)}"
GEN=()
[ -f "$ROOT/build/CMakeCache.txt" ] || GEN=(-G Ninja)
cmake -S "$ROOT" -B "$ROOT/build" "${GEN[@]}" -DKAMI_HOST_DIR="$KAMI" -DCMAKE_BUILD_TYPE="${CMAKE_BUILD_TYPE:-Release}" >/dev/null
cmake --build "$ROOT/build" --parallel "${JOBS:-$(nproc)}"
echo "build_host: $ROOT/build/kami-gc"
