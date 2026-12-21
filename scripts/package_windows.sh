#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Cross-build the downloadable Windows x64 package (../work/windows/yfbk-windows-x86_64.zip) on Linux:
#   - prebuilt host (app/bin/kami-gc.exe, cross-built with pinned LLVM-MinGW 20261215) plus full GPL-3.0 host source
#   - pinned Eye of Providence 0.1.10 Windows x64 release (app/eye-of-providence-0.1.10-windows-x86_64/, SHA-256 checked)
#   - launcher, lift profiles (70c9e2c), setup/lift scripts, PLAY.cmd, and empty work/ folder
#   - optional FBK_BUNDLED_CORES_DIR: include verified GYFEA4.dll into app/cores/GYFEA4/ for all-in-one release packaging
#   - optional FBK_PYTHON_TK_ZIP / FBK_PYTHON_TK_SHA256: include portable CPython/Tk into app/python/ and compile FalseboundKingdom.exe
#   - optional FBK_SHADER_SEED / FBK_SHADER_SEED_SHA256: include initial_pipeline_cache.db into app/shaders/ and app/bin/
#   - zero game data, discs, or saves
#
#   scripts/package_windows.sh   -> ../work/windows/yfbk-windows-x86_64.zip
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
OUT="$WORK/windows"
TOOLS="$WORK/tools"
mkdir -p "$OUT" "$TOOLS"

LLVM_MINGW=llvm-mingw-20261215-ucrt-ubuntu-22.04-x86_64
LLVM_TAR="$TOOLS/$LLVM_MINGW.tar.xz"
CC="${MINGW_CC:-}"
CXX="${MINGW_CXX:-}"
STRIP="${MINGW_STRIP:-}"
if [ -z "$CC" ] || [ -z "$CXX" ]; then
  if command -v x86_64-w64-mingw32-clang >/dev/null 2>&1 && command -v x86_64-w64-mingw32-clang++ >/dev/null 2>&1; then
    CC="$(command -v x86_64-w64-mingw32-clang)"
    CXX="$(command -v x86_64-w64-mingw32-clang++)"
    STRIP="$(command -v x86_64-w64-mingw32-strip || command -v llvm-strip || true)"
  else
    if [ ! -x "$TOOLS/$LLVM_MINGW/bin/x86_64-w64-mingw32-clang++" ]; then
      echo "== compiler ($LLVM_MINGW)"
      curl -fL --retry 3 -o "$LLVM_TAR" \
        "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/$LLVM_MINGW.tar.xz"
      tar -xf "$LLVM_TAR" -C "$TOOLS"
      rm -f "$LLVM_TAR"
    fi
    CC="$TOOLS/$LLVM_MINGW/bin/x86_64-w64-mingw32-clang"
    CXX="$TOOLS/$LLVM_MINGW/bin/x86_64-w64-mingw32-clang++"
    STRIP="$TOOLS/$LLVM_MINGW/bin/x86_64-w64-mingw32-strip"
  fi
fi

EOP_VERSION=0.1.10
EOP_NAME="eye-of-providence-$EOP_VERSION-windows-x86_64"
EOP_ZIP="$WORK/$EOP_NAME.zip"
EOP_SHA256=2c49c7a6dc142779c239f0bd98589592f35c357aefe9a222de9190eaf476d413
if [ ! -f "$WORK/$EOP_NAME/bin/libsagas_live_graphics.dll" ]; then
  echo "== Eye of Providence $EOP_VERSION for Windows x64"
  [ -f "$EOP_ZIP" ] || curl -fL --retry 3 -o "$EOP_ZIP" \
    "https://github.com/thebabyhippo303/eye-of-providence/releases/download/v$EOP_VERSION/$EOP_NAME.zip"
  echo "$EOP_SHA256  $EOP_ZIP" | sha256sum -c --quiet || { echo "package_windows.sh: $EOP_ZIP SHA-256 mismatch" >&2; exit 1; }
  rm -rf "$WORK/$EOP_NAME" && unzip -q "$EOP_ZIP" -d "$WORK"
fi

STAGE="$OUT/stage/yfbk-windows-x86_64"
APP="$STAGE/app"
rm -rf "$OUT/stage" "$OUT/yfbk-windows-x86_64.zip"
mkdir -p "$APP/bin" "$STAGE/work"
KAMI="$(python3 -IB "$ROOT/scripts/kami.py" --work "$WORK" --stage "$APP/Kami-No-Shinden")"
echo "== host (kami-gc.exe from Kami-No-Shinden)"
OBJ="$OUT/obj"
rm -rf "$OBJ" && mkdir -p "$OBJ"
HASHI="$KAMI/third_party/hashi/components"
INC=(-I "$KAMI/src" -I "$HASHI/gc-dev/include" -I "$HASHI/gc-cheats/include")
"$CC" -std=c11 -O2 -DNDEBUG "${INC[@]}" -c "$HASHI/gc-dev/src/gc_dev.c" -o "$OBJ/gc_dev.o"
"$CC" -std=c11 -O2 -DNDEBUG "${INC[@]}" -c "$HASHI/gc-cheats/src/gc_cheats.c" -o "$OBJ/gc_cheats.o"
for s in gc_ax gc_host gc_disc gc_lan; do
  "$CXX" -std=c++17 -O3 -DNDEBUG "${INC[@]}" -c "$KAMI/src/$s.cpp" -o "$OBJ/$s.o"
done

"$CXX" -static -Wl,--image-base,0x180000000 -Wl,--dynamicbase -Wl,--high-entropy-va -o "$APP/bin/kami-gc.exe" "$OBJ"/*.o -lws2_32
[ -n "$STRIP" ] && [ -x "$STRIP" ] && "$STRIP" --strip-unneeded "$APP/bin/kami-gc.exe"

for f in LICENSE PROVENANCE.md README.md CMakeLists.txt; do [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$APP/$f"; done
for f in LICENSE PROVENANCE.md README.md; do [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$STAGE/$f"; done
for d in docs launcher lift scripts; do [ -d "$ROOT/$d" ] && cp -R "$ROOT/$d" "$APP/$d"; done
find "$APP" -name '__pycache__' -o -name '*.pyc' | xargs -r rm -rf
cp -R "$WORK/$EOP_NAME" "$APP/$EOP_NAME"

if [ -n "${FBK_BUNDLED_CORES_DIR:-}" ]; then
  src="$FBK_BUNDLED_CORES_DIR/GYFEA4.dll"
  [ -f "$src" ] || src="$FBK_BUNDLED_CORES_DIR/GYFEA4/GYFEA4.dll"
  [ -f "$src" ] || { echo "package_windows.sh: missing bundled core GYFEA4.dll in $FBK_BUNDLED_CORES_DIR" >&2; exit 1; }
  mkdir -p "$APP/cores/GYFEA4"
  cp "$src" "$APP/cores/GYFEA4/GYFEA4.dll"
fi

if [ -n "${FBK_PYTHON_TK_ZIP:-}" ]; then
  [ -f "$FBK_PYTHON_TK_ZIP" ] || { echo "package_windows.sh: missing FBK_PYTHON_TK_ZIP=$FBK_PYTHON_TK_ZIP" >&2; exit 1; }
  if [ -n "${FBK_PYTHON_TK_SHA256:-}" ]; then
    echo "$FBK_PYTHON_TK_SHA256  $FBK_PYTHON_TK_ZIP" | sha256sum -c --quiet || { echo "package_windows.sh: $FBK_PYTHON_TK_ZIP SHA-256 mismatch" >&2; exit 1; }
  fi
  echo "== bundled Python/Tk runtime"
  PY_TMP="$OUT/py-tmp"
  rm -rf "$PY_TMP" && mkdir -p "$PY_TMP" "$APP/python"
  unzip -q "$FBK_PYTHON_TK_ZIP" -d "$PY_TMP"
  if [ -f "$PY_TMP/pythonw.exe" ]; then
    cp -R "$PY_TMP"/. "$APP/python/"
  elif [ -f "$PY_TMP/python/pythonw.exe" ]; then
    cp -R "$PY_TMP/python"/. "$APP/python/"
  else
    rm -rf "$PY_TMP"
    echo "package_windows.sh: FBK_PYTHON_TK_ZIP missing pythonw.exe (at root or under python/)" >&2
    exit 1
  fi
  rm -rf "$PY_TMP"
  echo "== GUI launcher stub (FalseboundKingdom.exe)"
  "$CC" -std=c11 -O2 -municode -mwindows -Wall -Wextra -Werror -o "$STAGE/FalseboundKingdom.exe" "$ROOT/scripts/yfbk_launcher_stub.c"
  [ -n "$STRIP" ] && [ -x "$STRIP" ] && "$STRIP" --strip-unneeded "$STAGE/FalseboundKingdom.exe"
fi

if [ -n "${FBK_SHADER_SEED:-}" ]; then
  [ -f "$FBK_SHADER_SEED" ] || { echo "package_windows.sh: missing FBK_SHADER_SEED=$FBK_SHADER_SEED" >&2; exit 1; }
  if [ -n "${FBK_SHADER_SEED_SHA256:-}" ]; then
    echo "$FBK_SHADER_SEED_SHA256  $FBK_SHADER_SEED" | sha256sum -c --quiet || { echo "package_windows.sh: $FBK_SHADER_SEED SHA-256 mismatch" >&2; exit 1; }
  fi
  echo "== bundling shader pipeline seed ($FBK_SHADER_SEED)"
  mkdir -p "$APP/shaders"
  cp "$FBK_SHADER_SEED" "$APP/shaders/initial_pipeline_cache.db"
  cp "$FBK_SHADER_SEED" "$APP/bin/initial_pipeline_cache.db"
fi

printf '@echo off\r\nrem SPDX-License-Identifier: GPL-3.0-only\r\nrem Start the Yu-Gi-Oh! The Falsebound Kingdom launcher.\r\ncall "%%~dp0app\\scripts\\launcher.cmd"\r\n' > "$STAGE/PLAY.cmd"

# Gate: zero game data, discs, or saves in the staged package.
if find "$STAGE" -type f \( -iname '*.iso' -o -iname '*.gcm' -o -iname '*.rvz' -o -iname '*.dol' -o -iname '*.raw' -o -iname '*.so' -o -iname '*.7z' \) | grep -q .; then
  echo "package_windows.sh: refusing to package game data" >&2
  exit 1
fi
EXTRA_DLL_OK=()
if [ -n "${FBK_BUNDLED_CORES_DIR:-}" ]; then
  EXTRA_DLL_OK=(! -path "*/app/cores/GYFEA4/GYFEA4.dll")
fi
if find "$STAGE" -type f -iname '*.dll' ! -path "*/$EOP_NAME/*" ! -path "*/app/python/*" "${EXTRA_DLL_OK[@]}" | grep -q .; then
  echo "package_windows.sh: refusing to package unexpected DLL outside Eye of Providence" >&2
  exit 1
fi

(cd "$OUT/stage" && zip -qr "$OUT/yfbk-windows-x86_64.zip" yfbk-windows-x86_64)
rm -rf "$OUT/stage" "$OBJ"
sha256sum "$OUT/yfbk-windows-x86_64.zip"
ls -la "$OUT/yfbk-windows-x86_64.zip"
