#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Get Eye of Providence, the required renderer
# (https://github.com/thebabyhippo303/eye-of-providence, GPL-3.0).
#
# Default: download the v0.1.5 Linux release and check it against the pinned
# SHA-256 below -> ../work/eye-of-providence-0.1.5-linux-x86_64/lib/libsagas_live_graphics.so
# EOP_FROM_SOURCE=1: clone and build tag v0.1.5 instead (its BUILD.md quotes
# about half an hour on a laptop) -> ../work/eye-of-providence/build/...
# EOP_DIR=CHECKOUT: use an existing, already built checkout, read-only:
# nothing is fetched or built in it.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
EOP_VERSION=0.1.5
EOP_TAG_COMMIT=2da143065a5fe389615094eb97d5617a9cc1cfd5
EOP_TARBALL=eye-of-providence-$EOP_VERSION-linux-x86_64.tar.gz
EOP_TARBALL_SHA256=25e930fcaac0cd09dd18a405098b247207b020d68d529d4ffcfffe65cc8c3f8c
SO=libsagas_live_graphics.so

if [ -n "${EOP_DIR:-}" ]; then
  LIB="$EOP_DIR/build/renderer/base/native/sagas/$SO"
  [ -f "$LIB" ] || { echo "build_eop: $LIB not found; build that checkout yourself (its BUILD.md) or unset EOP_DIR" >&2; exit 1; }
  echo "build_eop: using $LIB (EOP_DIR, read-only)"
  exit 0
fi
mkdir -p "$WORK"

if [ "${EOP_FROM_SOURCE:-0}" != 1 ]; then
  DEST="$WORK/eye-of-providence-$EOP_VERSION-linux-x86_64"
  if [ ! -f "$DEST/lib/$SO" ]; then
    TMP="$(mktemp -d "$WORK/.eop-download.XXXXXX")"
    trap 'rm -rf "$TMP"' EXIT
    curl -fL --retry 3 -o "$TMP/$EOP_TARBALL" \
      "https://github.com/thebabyhippo303/eye-of-providence/releases/download/v$EOP_VERSION/$EOP_TARBALL"
    echo "$EOP_TARBALL_SHA256  $TMP/$EOP_TARBALL" | sha256sum -c --quiet || { echo "build_eop: checksum mismatch" >&2; exit 1; }
    tar xzf "$TMP/$EOP_TARBALL" -C "$WORK"
  fi
  echo "build_eop: $DEST/lib/$SO"
  exit 0
fi

EOP="$WORK/eye-of-providence"
if [ ! -d "$EOP/.git" ]; then
  git clone https://github.com/thebabyhippo303/eye-of-providence.git "$EOP"
fi
git -C "$EOP" fetch -q origin --tags
git -C "$EOP" checkout -q "$EOP_TAG_COMMIT"
export CC="${CC:-$(command -v clang-20 || command -v clang)}" CXX="${CXX:-$(command -v clang++-20 || command -v clang++)}"
JOBS="${JOBS:-$(( $(nproc) > 2 ? $(nproc) / 2 : 1 ))}"
cd "$EOP"
if ! python3 -IB tools/bootstrap.py --verify >/dev/null 2>&1; then
  python3 -IB tools/bootstrap.py --jobs "$JOBS"
fi
[ -f build/build.ninja ] || cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target sagas_live_graphics --parallel "$JOBS"
echo "build_eop: $EOP/build/renderer/base/native/sagas/$SO"
