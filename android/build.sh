#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# The Android app (arm64), as an APK: the host (libmain.so, built here with the NDK), Eye of Providence's Android
# release (the renderer, SDL3, the C++ runtime and SDL's Java side; downloaded and checked against the SHA-256 pinned
# below) and the launcher in app/.
#
#   android/build.sh            -> ../work/android/yfbk.apk (DIY core picker unless FBK_BUNDLE_CORE is set)
#
# Optional environment variables:
#   FBK_BUNDLE_CORE=/path/to/GYFEA4.so       bundle verified arm64 core (player only links disc)
#   FBK_SHADER_SEED=/path/to/initial_pipeline_cache.db   bundle verified Aurora ver=20 shader seed
#   FBK_SHADER_SEED_SHA256=<64-hex>          verify shader seed digest
#   FBK_RECORD_SESSIONS=1                    private RP5 PGO session-recorder build (default 0 for release)
#   FBK_PROFILEABLE=1                        opt a private build in to Android shell profiling
#   FBK_APK_OUT=/path/to/out.apk             override output APK path
set -euo pipefail
unset ZIP ZIPOPT UNZIP UNZIPOPT
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${FBK_WORK:-$(dirname "$ROOT")/work}"
OUT="$WORK/android"
B="$OUT/build"
: "${ANDROID_NDK:?set ANDROID_NDK}" "${ANDROID_BUILD_TOOLS:?set ANDROID_BUILD_TOOLS}" "${ANDROID_JAR:?set ANDROID_JAR}"
: "${JAVA_HOME:?set JAVA_HOME}"
export PATH="$JAVA_HOME/bin:$PATH"
DEFAULT_KS="$OUT/yfbk-release.keystore"
if [ -f "$WORK/hand-off/yfbk-release.keystore" ]; then
  DEFAULT_KS="$WORK/hand-off/yfbk-release.keystore"
fi
KEYSTORE="${FBK_KEYSTORE:-$DEFAULT_KS}"
APK_OUT="${FBK_APK_OUT:-$OUT/yfbk.apk}"
mkdir -p "$OUT" "$B" "$(dirname "$APK_OUT")"

EOP_VERSION=0.1.10
EOP_ZIP=eye-of-providence-$EOP_VERSION-android-arm64.zip
EOP_ZIP_SHA256=a423a6d61f806da8edb8d02134f24601bd178bff976820bc483a0bfc54f063ac
echo "== Eye of Providence $EOP_VERSION for Android"
if [ ! -f "$WORK/$EOP_ZIP" ]; then
  curl -fL --retry 3 -o "$WORK/$EOP_ZIP.part" \
    "https://github.com/thebabyhippo303/eye-of-providence/releases/download/v$EOP_VERSION/$EOP_ZIP"
  mv "$WORK/$EOP_ZIP.part" "$WORK/$EOP_ZIP"
fi
echo "$EOP_ZIP_SHA256  $WORK/$EOP_ZIP" | sha256sum -c --quiet || { echo "android/build.sh: $EOP_ZIP does not match its pinned SHA-256" >&2; exit 1; }
EOP="$B/eye-of-providence-$EOP_VERSION-android-arm64"
rm -rf "$EOP"
unzip -q "$WORK/$EOP_ZIP" -d "$B"

echo "== host (libmain.so)"
KAMI="$(python3 -IB "$ROOT/scripts/kami.py" --work "$WORK")"
cmake -S "$ROOT/android" -DKAMI_HOST_DIR="$KAMI" -B "$B/native" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-30 -DANDROID_STL=c++_shared -DCMAKE_BUILD_TYPE=Release >/dev/null
ninja -j "${JOBS:-$(nproc)}" -C "$B/native" main

echo "== native libraries"
LIBS="$B/apk/lib/arm64-v8a"
rm -rf "$B/apk" && mkdir -p "$LIBS"
cp "$B/native/libmain.so" "$LIBS/"
cp "$EOP"/lib/arm64-v8a/{libSDL3,libc++_shared,libsagas_live_graphics}.so "$LIBS/"
"$ANDROID_NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip" --strip-unneeded "$LIBS/libmain.so"

echo "== disc, shader seed and texture import checks"
python3 -IB "$ROOT/android/tests/test_rel_dispatch.py"
mkdir -p "$B/tests"
"$JAVA_HOME/bin/javac" --release 11 -encoding UTF-8 -d "$B/tests" \
  "$ROOT/android/app/java/org/nimbusrecomp/yfbk/Disc.java" "$ROOT/android/tests/DiscTest.java" \
  "$ROOT/android/app/java/org/nimbusrecomp/yfbk/TexturePack.java" "$ROOT/android/tests/TexturePackTest.java" \
  "$ROOT/android/app/java/org/nimbusrecomp/yfbk/ShaderSeed.java" "$ROOT/android/tests/ShaderSeedTest.java"
"$JAVA_HOME/bin/java" -cp "$B/tests" org.nimbusrecomp.yfbk.DiscTest
"$JAVA_HOME/bin/java" -cp "$B/tests" org.nimbusrecomp.yfbk.TexturePackTest
"$JAVA_HOME/bin/java" -cp "$B/tests" org.nimbusrecomp.yfbk.ShaderSeedTest

echo "== resources and Java"
RES="$B/res"
rm -rf "$RES" "$B/java" "$B/classes" && mkdir -p "$RES/values" "$RES/drawable" "$B/classes"
NM_TOOL="$ANDROID_NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm"
python3 -IB - "$ROOT" "$RES/values/strings.xml" "$LIBS" "$EOP_VERSION" "$NM_TOOL" "$ROOT/lift/rel-images.txt" <<'PY_INNER'
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
from xml.etree import ElementTree as ET

root = Path(sys.argv[1])
strings_out = Path(sys.argv[2])
libs = Path(sys.argv[3])
eop_ver = sys.argv[4]
nm_tool = sys.argv[5]

sys.path.insert(0, str(root / "scripts"))
from fbkdisc import GAME_ID, DOL_SHA256

bundle_core = os.environ.get("FBK_BUNDLE_CORE", "").strip()
allow_pgo_instr = os.environ.get("FBK_ALLOW_PGO_INSTR", "0") != "0"
record_sessions = os.environ.get("FBK_RECORD_SESSIONS", "0") != "0"

if bundle_core:
    cpath = Path(bundle_core)
    if not cpath.is_file():
        sys.exit(f"FBK_BUNDLE_CORE not found: {cpath}")
    hdr = cpath.open("rb").read(20)
    if len(hdr) < 20 or hdr[:4] != b"\x7fELF" or hdr[4] != 2 or hdr[5] != 1 or hdr[16:20] != bytes((3, 0, 183, 0)):
        sys.exit("FBK_BUNDLE_CORE is not a 64-bit little-endian ARM64 ELF shared library")
    syms = subprocess.check_output([nm_tool, "-D", "--defined-only", str(cpath)], text=True)
    if "nimbus_core_build_id_v1" not in {line.split()[-1] for line in syms.splitlines() if line.split()}:
        sys.exit("FBK_BUNDLE_CORE is missing nimbus_core_build_id_v1")
    if not allow_pgo_instr and "__llvm_prf_" in syms:
        sys.exit("Refusing to bundle an instrumented PGO core into a release APK (PARITY 6.4)")
    dst = libs / "libGYFEA4.so"
    shutil.copyfile(cpath, dst)
    print(f"Bundled verified libGYFEA4.so ({dst.stat().st_size} B, sha256 {hashlib.sha256(dst.read_bytes()).hexdigest()})")

seed = os.environ.get("FBK_SHADER_SEED", "").strip()
pin = os.environ.get("FBK_SHADER_SEED_SHA256", "").strip()
if pin and not seed:
    sys.exit("Set FBK_SHADER_SEED when providing FBK_SHADER_SEED_SHA256")
fingerprint = ""
if seed:
    spath = Path(seed)
    if not spath.is_file() or spath.stat().st_size > (64 << 20):
        sys.exit("FBK_SHADER_SEED must be a finalized Aurora SQLite database")
    payload = spath.read_bytes()
    fingerprint = hashlib.sha256(payload).hexdigest()
    if pin and fingerprint != pin.lower():
        sys.exit("Shader seed SHA-256 mismatch")
    asset = libs.parents[1] / "assets" / "shaders" / "initial_pipeline_cache.db"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_bytes(payload)
    db = sqlite3.connect(asset.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            sys.exit("Invalid shader seed database")
        if db.execute("SELECT value FROM aurora_schema").fetchall() != [(1,)]:
            sys.exit("Unsupported Aurora shader seed schema")
        if set(db.execute("SELECT name FROM sqlite_master WHERE type='table'")) != {("aurora_schema",), ("pipeline_cache",)}:
            sys.exit("Unexpected table in shader seed")
        counts = list(db.execute("SELECT type,config_version,config_size,length(config),count(*) "
                                 "FROM pipeline_cache GROUP BY 1,2,3,4"))
        if not any(t == 3 for t, *_ in counts) or any(
                (t, v, n) not in {(3, 20, 876), (0, 2, 12), (4, 2, 16)} or n != size
                for t, v, n, size, _ in counts):
            sys.exit("Shader seed contains incompatible pipeline descriptions")
        print("Verified shader seed:", sum(row[-1] for row in counts), "pipelines")
    finally:
        db.close()

sys.path.insert(0, str(root / "android"))
from rel_dispatch import read_map, verify_symbols
rel_data, rels = read_map(Path(sys.argv[6]))
if bundle_core:
    verify_symbols(rels, {line.split()[-1] for line in syms.splitlines() if line.split()})
rel_asset = libs.parents[1] / "assets" / "rel-images.txt"
rel_asset.parent.mkdir(parents=True, exist_ok=True)
rel_asset.write_bytes(rel_data)
print(f"Verified {len(rels)} battle modules")

idle_file = root / "lift" / "idle.txt"
idle_spec = idle_file.read_text().strip() if idle_file.is_file() else ""
if idle_spec and idle_spec != "0" and not re.fullmatch(r"0x[0-9a-fA-F]+:-?[0-9]+", idle_spec):
    sys.exit(f"Invalid idle specification: {idle_spec}")

r = ET.Element("resources")
ET.SubElement(r, "string", name="shader_seed_digest").text = fingerprint
ET.SubElement(r, "bool", name="bundled_cores").text = "true" if bundle_core else "false"
ET.SubElement(r, "bool", name="record_sessions").text = "true" if record_sessions else "false"
ET.SubElement(r, "string", name="eop_version").text = eop_ver
ET.SubElement(r, "string", name="idle_spec").text = "" if idle_spec == "0" else idle_spec
discs = ET.SubElement(r, "string-array", name="disc_digests")
ET.SubElement(discs, "item").text = f"{GAME_ID}={DOL_SHA256}"
ET.ElementTree(r).write(strings_out, encoding="utf-8")

# Keep profiling opt-in and never mark the app debuggable. Always recreate the
# manifest from source so a subsequent ordinary build cannot inherit the flag.
original = root / "android/app/AndroidManifest.xml"
manifest = strings_out.parents[2] / "AndroidManifest.xml"
if os.environ.get("FBK_PROFILEABLE") == "1":
    ns = "http://schemas.android.com/apk/res/android"
    ET.register_namespace("android", ns)
    doc = ET.parse(original)
    ET.SubElement(doc.find("application"), "profileable", {f"{{{ns}}}shell": "true"})
    doc.write(manifest, encoding="utf-8", xml_declaration=True)
else:
    shutil.copyfile(original, manifest)
PY_INNER

cp "$ROOT/android/app/icon.xml" "$RES/drawable/icon.xml"
"$ANDROID_BUILD_TOOLS/aapt2" compile --dir "$RES" -o "$B/res.zip"
"$ANDROID_BUILD_TOOLS/aapt2" link -o "$B/base.apk" -I "$ANDROID_JAR" --manifest "$B/AndroidManifest.xml" \
  --java "$B/java" --auto-add-overlay "$B/res.zip" --min-sdk-version 30 --target-sdk-version 33
SDLJ="$EOP/java"
mapfile -d "" -t java_files < <(find "$ROOT/android/app/java" "$SDLJ" "$B/java" -name '*.java' -print0)
"$JAVA_HOME/bin/javac" --release 11 -nowarn -encoding UTF-8 -cp "$ANDROID_JAR" -d "$B/classes" "${java_files[@]}"
mapfile -d "" -t classes < <(find "$B/classes" -name '*.class' -print0)
"$ANDROID_BUILD_TOOLS/d8" --release --min-api 30 --lib "$ANDROID_JAR" --output "$B" "${classes[@]}"

echo "== APK"
cp "$B/base.apk" "$B/unsigned.apk"
(cd "$B" && zip -qj unsigned.apk classes.dex && cd apk
  zip -qr ../unsigned.apk lib assets/rel-images.txt
  if [ -f assets/shaders/initial_pipeline_cache.db ]; then
    zip -q ../unsigned.apk assets/shaders/initial_pipeline_cache.db
  fi
)
"$ANDROID_BUILD_TOOLS/zipalign" -f -P 16 4 "$B/unsigned.apk" "$B/aligned.apk"
# Keep an auto-created identity and its secret in the private work directory.
# Existing signing identities take their password from the environment or a sibling file.
umask 077
if [ -z "${FBK_KEY_PASS:-}" ]; then
  if [ ! -e "$KEYSTORE" ] && [ ! -e "$KEYSTORE.pass" ]; then
    python3 -IB - "$KEYSTORE.pass" <<'PY_SECRET'
import secrets, sys
with open(sys.argv[1], "x") as out:
    out.write(secrets.token_urlsafe(32) + "\n")
PY_SECRET
  fi
  if [ ! -s "$KEYSTORE.pass" ]; then
    echo "Provide FBK_KEY_PASS for the existing Android signing identity." >&2
    exit 1
  fi
  IFS= read -r FBK_KEY_PASS < "$KEYSTORE.pass"
fi
export FBK_KEY_PASS
if [ ! -f "$KEYSTORE" ]; then
  echo "Keep the new Android signing identity and its password for updates."
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" -storepass:env FBK_KEY_PASS -alias yfbk \
    -keyalg RSA -keysize 3072 -validity 20000 -dname "CN=The Falsebound Kingdom port" >/dev/null 2>&1
fi
"$ANDROID_BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-pass env:FBK_KEY_PASS --ks-key-alias yfbk \
  --out "$APK_OUT" "$B/aligned.apk"
"$ANDROID_BUILD_TOOLS/apksigner" verify "$APK_OUT"
"$ANDROID_BUILD_TOOLS/zipalign" -c -P 16 4 "$APK_OUT"
for lib in "$LIBS"/*.so; do
  unzip -p "$APK_OUT" "lib/arm64-v8a/${lib##*/}" | cmp - "$lib"
done
if [ -n "${FBK_SHADER_SEED:-}" ]; then
  unzip -p "$APK_OUT" assets/shaders/initial_pipeline_cache.db | cmp - "$FBK_SHADER_SEED"
fi
unzip -p "$APK_OUT" assets/rel-images.txt | cmp - "$ROOT/lift/rel-images.txt"
ls -lh "$APK_OUT"
