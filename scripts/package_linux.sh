#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Build a single-file all-in-one Linux x86-64 executable (.run) for
# Yu-Gi-Oh! The Falsebound Kingdom (GYFEA4).
#
#   scripts/package_linux.sh [--out PATH] [--cores-dir DIR] [--shader-seed DB]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
STAGE_BASE="${FBK_PKG_TMP:-$WORK/linux-pkg}"
OUT=""
CORES_DIR="${FBK_LINUX_CORES_DIR:-}"
SHADER_SEED="${FBK_SHADER_SEED_DB:-}"

while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="$2"; shift 2 ;;
    --cores-dir) CORES_DIR="$2"; shift 2 ;;
    --shader-seed) SHADER_SEED="$2"; shift 2 ;;
    -h|--help)
      sed -n '2,8p' "$0"
      exit 0
      ;;
    *) echo "package_linux.sh: unknown argument: $1" >&2; exit 2 ;;
  esac
done

OUT="${OUT:-$WORK/linux/yfbk-linux-x86_64.run}"
mkdir -p "$(dirname "$OUT")" "$STAGE_BASE"

EOP_VERSION=0.1.10
EOP_NAME="eye-of-providence-$EOP_VERSION-linux-x86_64"
EOP_SHA256=540e4b6a6222e9f1dc4cb166a9c021a085fbbd6860eb6a4c30176a00f3b7e999

if [ ! -f "$WORK/$EOP_NAME/lib/libsagas_live_graphics.so" ]; then
  if [ -n "${FBK_EOP_TAR:-}" ] && [ -f "$FBK_EOP_TAR" ]; then
    echo "$EOP_SHA256  $FBK_EOP_TAR" | sha256sum -c --quiet || { echo "package_linux.sh: FBK_EOP_TAR SHA-256 mismatch" >&2; exit 1; }
    mkdir -p "$STAGE_BASE/eop-unpack"
    tar xzf "$FBK_EOP_TAR" -C "$STAGE_BASE/eop-unpack"
    EOP_SRC="$STAGE_BASE/eop-unpack/$EOP_NAME"
  else
    FBK_WORK="$WORK" "$ROOT/scripts/build_eop.sh"
    EOP_SRC="$WORK/$EOP_NAME"
  fi
else
  EOP_SRC="$WORK/$EOP_NAME"
fi

echo "== building Kami-No-Shinden host (kami-gc)"
FBK_WORK="$WORK" "$ROOT/scripts/build_host.sh"
HOST_BIN="$ROOT/build/kami-gc"
[ -x "$HOST_BIN" ] || { echo "package_linux.sh: missing $HOST_BIN" >&2; exit 1; }

STAGE="$STAGE_BASE/stage-$$"
APP="$STAGE/app"
PAYLOAD="$STAGE/payload.tar.zst"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$APP/bin"

echo "== staging Kami-No-Shinden GPL-3.0 source"
python3 -IB "$ROOT/scripts/kami.py" --work "$WORK" --stage "$APP/Kami-No-Shinden" >/dev/null

cp "$HOST_BIN" "$APP/bin/kami-gc"
if command -v strip >/dev/null 2>&1; then
  strip --strip-unneeded "$APP/bin/kami-gc"
fi
chmod 0755 "$APP/bin/kami-gc"

for f in LICENSE PROVENANCE.md README.md; do
  [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$APP/$f"
done
for d in docs launcher lift scripts; do
  cp -R "$ROOT/$d" "$APP/$d"
done
find "$APP" \( -name '__pycache__' -o -name '*.pyc' \) -exec rm -rf {} +

echo "== staging Eye of Providence $EOP_VERSION runtime"
mkdir -p "$APP/$EOP_NAME/lib" "$APP/$EOP_NAME/share/eye-of-providence"
cp "$EOP_SRC/lib/libsagas_live_graphics.so" "$APP/$EOP_NAME/lib/libsagas_live_graphics.so"
for f in README.md REQUIREMENTS.txt; do
  [ -f "$EOP_SRC/$f" ] && cp "$EOP_SRC/$f" "$APP/$EOP_NAME/$f"
done
for f in LICENSE LICENSING.md THIRD_PARTY_NOTICES.txt PORTABLE_TOOLCHAIN_NOTICES.txt; do
  [ -f "$EOP_SRC/share/eye-of-providence/$f" ] && cp "$EOP_SRC/share/eye-of-providence/$f" "$APP/$EOP_NAME/share/eye-of-providence/$f"
done

if [ -n "$SHADER_SEED" ]; then
  [ -f "$SHADER_SEED" ] || { echo "package_linux.sh: missing shader seed $SHADER_SEED" >&2; exit 1; }
  echo "== bundling shader pipeline seed ($SHADER_SEED)"
  mkdir -p "$APP/shaders"
  cp "$SHADER_SEED" "$APP/shaders/initial_pipeline_cache.db"
  cp "$SHADER_SEED" "$APP/bin/initial_pipeline_cache.db"
fi

BUNDLED_CORES=0
if [ -n "$CORES_DIR" ]; then
  echo "== bundling Linux core(s) from $CORES_DIR"
  for g in GYFEA4; do
    src="$CORES_DIR/$g/$g.so"
    [ -f "$src" ] || src="$CORES_DIR/$g.so"
    [ -f "$src" ] || { echo "package_linux.sh: missing $g.so in $CORES_DIR" >&2; exit 1; }
    mkdir -p "$APP/cores/$g"
    cp "$src" "$APP/cores/$g/$g.so"
    chmod 0755 "$APP/cores/$g/$g.so"
    base="$CORES_DIR/$g/$g-base.so"
    [ -f "$base" ] || base="$CORES_DIR/$g-base.so"
    if [ -f "$base" ]; then
      cp "$base" "$APP/cores/$g/$g-base.so"
      chmod 0755 "$APP/cores/$g/$g-base.so"
    fi
  done
  BUNDLED_CORES=1
fi

if find "$APP" -type f \( -iname '*.iso' -o -iname '*.gcm' -o -iname '*.rvz' -o -iname '*.wia' -o -iname '*.dol' -o -iname '*.raw' -o -iname '*.7z' -o -iname '*.dll' \) | grep -q .; then
  echo "package_linux.sh: refusing to package game data or unexpected binaries" >&2
  exit 1
fi
if [ "$BUNDLED_CORES" = 0 ]; then
  if find "$APP" -type f -iname '*.so' ! -path "*/$EOP_NAME/*" | grep -q .; then
    echo "package_linux.sh: refusing to package unexpected .so outside Eye of Providence" >&2
    exit 1
  fi
fi

echo "== compressing payload (tar + zstd)"
tar -C "$STAGE" --owner=0 --group=0 --numeric-owner -cf - app | zstd -T0 -9 -q -o "$PAYLOAD"
PAYLOAD_SHA="$(sha256sum "$PAYLOAD" | awk '{print $1}')"

echo "== assembling self-extracting executable: $OUT"
cat > "$OUT.part" <<STUB
#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Yu-Gi-Oh! The Falsebound Kingdom — All-in-One Linux x86-64 Launcher
set -euo pipefail
PAYLOAD_SHA="$PAYLOAD_SHA"
CACHE_ROOT="\${FBK_CACHE_DIR:-\${XDG_CACHE_HOME:-\$HOME/.cache}/yfbk-recomp}"
APP_DIR="\$CACHE_ROOT/\$PAYLOAD_SHA/app"
READY="\$CACHE_ROOT/\$PAYLOAD_SHA/.ready"
export FBK_WORK="\${FBK_WORK:-\${XDG_DATA_HOME:-\$HOME/.local/share}/yfbk-recomp}"

extract_payload() {
  local dest="\$1"
  local line
  line="\$(awk '/^__FBK_ARCHIVE_BELOW__\$/ {print NR + 1; exit 0}' "\$0")"
  mkdir -p "\$dest"
  if command -v zstd >/dev/null 2>&1; then
    tail -n +"\$line" "\$0" | zstd -d -q -c | tar -C "\$dest" -xf -
  else
    tail -n +"\$line" "\$0" | python3 -c '
import ctypes, ctypes.util, sys
for name in ("libzstd.so.1", "libzstd.so", ctypes.util.find_library("zstd") or ""):
    if not name: continue
    try:
        lib = ctypes.CDLL(name); break
    except OSError:
        lib = None
else:
    sys.exit("yfbk: zstd or libzstd.so.1 is required to unpack this executable")
lib.ZSTD_createDCtx.restype = ctypes.c_void_p
lib.ZSTD_freeDCtx.argtypes = [ctypes.c_void_p]
lib.ZSTD_decompressStream.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
lib.ZSTD_decompressStream.restype = ctypes.c_size_t
lib.ZSTD_isError.argtypes = [ctypes.c_size_t]; lib.ZSTD_isError.restype = ctypes.c_uint
class Buf(ctypes.Structure):
    _fields_ = [("src", ctypes.c_void_p), ("size", ctypes.c_size_t), ("pos", ctypes.c_size_t)]
dctx = lib.ZSTD_createDCtx()
out_arr = ctypes.create_string_buffer(262144)
try:
    while True:
        chunk = sys.stdin.buffer.read(131072)
        if not chunk: break
        in_arr = ctypes.create_string_buffer(chunk, len(chunk))
        ib = Buf(ctypes.addressof(in_arr), len(chunk), 0)
        while ib.pos < ib.size:
            ob = Buf(ctypes.addressof(out_arr), len(out_arr), 0)
            rc = lib.ZSTD_decompressStream(dctx, ctypes.byref(ob), ctypes.byref(ib))
            if lib.ZSTD_isError(rc): sys.exit("yfbk: corrupt zstd payload")
            if ob.pos: sys.stdout.buffer.write(out_arr.raw[:ob.pos])
    sys.stdout.buffer.flush()
finally:
    lib.ZSTD_freeDCtx(dctx)
' | tar -C "\$dest" -xf -
  fi
}

if [ "\${1:-}" = "--extract" ]; then
  [ -n "\${2:-}" ] || { echo "usage: \$0 --extract DIR" >&2; exit 2; }
  extract_payload "\$2"
  echo "extracted: \$2/app"
  exit 0
fi

if [ ! -f "\$READY" ] || [ ! -x "\$APP_DIR/bin/kami-gc" ]; then
  mkdir -p "\$CACHE_ROOT"
  TMP_DIR="\$(mktemp -d "\$CACHE_ROOT/.unpack.XXXXXX")"
  trap 'rm -rf "\$TMP_DIR"' EXIT
  extract_payload "\$TMP_DIR"
  touch "\$TMP_DIR/.ready"
  rm -rf "\$CACHE_ROOT/\$PAYLOAD_SHA"
  mv "\$TMP_DIR" "\$CACHE_ROOT/\$PAYLOAD_SHA"
  trap - EXIT
fi

mkdir -p "\$FBK_WORK"
case "\${1:-}" in
  --cli)
    shift
    exec "\$APP_DIR/scripts/run.sh" "\$@"
    ;;
  --check)
    exec python3 -I "\$APP_DIR/launcher/launcher.py" --check
    ;;
  --print-dir)
    echo "\$APP_DIR"
    exit 0
    ;;
  *)
    exec "\$APP_DIR/scripts/launcher.sh" "\$@"
    ;;
esac
exit 0
__FBK_ARCHIVE_BELOW__
STUB

cat "$PAYLOAD" >> "$OUT.part"
chmod 0755 "$OUT.part"
mv "$OUT.part" "$OUT"
sha256sum "$OUT"
ls -lh "$OUT"
