#!/usr/bin/env bash
set -euo pipefail

# Reproducible no-card Android build path for aarch64 Linux cloud VMs.
# Product/SOS logic is never modified here. This script only provisions a
# temporary Android toolchain, runs the canonical gates, builds, lints and
# emits evidence under dist/arm64-cloud/.

ROOT="${SOS_SOURCE_DIR:-$(pwd)}"
CACHE="${SOS_ARM64_CACHE:-/tmp/sos-arm64-toolchain}"
SDK="$CACHE/android-sdk"
JDK="$CACHE/jdk17"
GRADLE_HOME="$CACHE/gradle-8.13"
OUT="$ROOT/dist/arm64-cloud"
LOG="$OUT/build.log"
STATUS="$OUT/status.txt"
APK_SRC="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
BUILD_TOOLS_VERSION="36.0.0"
PLATFORM_VERSION="36"
SOURCE_SHA="${SOURCE_SHA:-unknown}"

mkdir -p "$CACHE" "$SDK" "$OUT"
exec > >(tee "$LOG") 2>&1

finish() {
  code=$?
  trap - EXIT
  set +e
  {
    echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_sha=$SOURCE_SHA"
    echo "architecture=$(uname -m)"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then echo "result=PASS"; else echo "result=FAIL"; fi
  } > "$STATUS"
  if [ -s "$APK_SRC" ]; then
    cp "$APK_SRC" "$OUT/LO_MEHAKIM_SOS_TEST_${SOURCE_SHA:0:12}.apk"
    python3 - "$OUT/LO_MEHAKIM_SOS_TEST_${SOURCE_SHA:0:12}.apk" "$OUT/SHA256.txt" <<'PY'
import hashlib, pathlib, sys
p=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2])
h=hashlib.sha256(p.read_bytes()).hexdigest()
out.write_text(f"{h}  {p.name}\n", encoding="utf-8")
print("APK SHA256:", h)
PY
  fi
  exit "$code"
}
trap finish EXIT

step() { printf '\n===== %s =====\n' "$1"; }

case "$(uname -m)" in
  aarch64|arm64) ;;
  *) echo "This build path is only for aarch64/arm64 Linux." >&2; exit 2 ;;
esac

test -f "$ROOT/app/build.gradle"
test -f "$ROOT/app/src/main/AndroidManifest.xml"
grep -q "buildToolsVersion '36.0.0'" "$ROOT/app/build.gradle" || {
  echo "ARM64 cloud build requires the candidate to pin Build Tools 36.0.0." >&2
  exit 2
}
if command -v git >/dev/null 2>&1 && git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  SOURCE_SHA="$(git -C "$ROOT" rev-parse HEAD)"
fi

py_download_verify() {
  local url="$1" path="$2" algo="$3" digest="$4"
  python3 - "$url" "$path" "$algo" "$digest" <<'PY'
import hashlib, pathlib, sys, urllib.request
url, dest, algo, expected = sys.argv[1:]
p = pathlib.Path(dest)
p.parent.mkdir(parents=True, exist_ok=True)
if not p.exists():
    print("download:", url)
    with urllib.request.urlopen(url, timeout=180) as r, p.open('wb') as w:
        while True:
            b=r.read(1024*1024)
            if not b: break
            w.write(b)
h=hashlib.new(algo)
with p.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
actual=h.hexdigest()
if actual.lower()!=expected.lower():
    raise SystemExit(f"checksum mismatch for {p.name}: {actual} != {expected}")
print(f"verified {algo}: {p.name} {actual}")
PY
}

extract_zip_single_root() {
  local archive="$1" dest="$2"
  python3 - "$archive" "$dest" <<'PY'
import pathlib, shutil, sys, zipfile
src=pathlib.Path(sys.argv[1]); dest=pathlib.Path(sys.argv[2])
shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True, exist_ok=True)
tmp=dest.parent/(dest.name+'.extract')
shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
with zipfile.ZipFile(src) as z: z.extractall(tmp)
items=list(tmp.iterdir())
root=items[0] if len(items)==1 and items[0].is_dir() else tmp
for item in list(root.iterdir()):
    target=dest/item.name
    if item.is_dir(): shutil.copytree(item,target,dirs_exist_ok=True)
    else: shutil.copy2(item,target)
shutil.rmtree(tmp, ignore_errors=True)
PY
}

step "JDK 17 (official Adoptium metadata + checksum)"
if [ ! -x "$JDK/bin/java" ]; then
  rm -rf "$JDK" "$CACHE/jdk-extract"
  mkdir -p "$CACHE/jdk-extract"
  python3 - "$CACHE/jdk.tar.gz" "$CACHE/jdk-meta.txt" <<'PY'
import hashlib, json, pathlib, sys, urllib.request
archive=pathlib.Path(sys.argv[1]); meta=pathlib.Path(sys.argv[2])
api=('https://api.adoptium.net/v3/assets/latest/17/hotspot'
     '?architecture=aarch64&heap_size=normal&image_type=jdk&jvm_impl=hotspot&os=linux&vendor=eclipse')
with urllib.request.urlopen(api,timeout=60) as r: data=json.load(r)
pkg=data[0]['binary']['package']; url=pkg['link']; expected=pkg['checksum']
if not archive.exists(): urllib.request.urlretrieve(url, archive)
h=hashlib.sha256(archive.read_bytes()).hexdigest()
if h.lower()!=expected.lower(): raise SystemExit('Adoptium JDK checksum mismatch')
meta.write_text(f'{url}\nsha256={h}\n',encoding='utf-8')
print('verified JDK sha256',h)
PY
  tar -xzf "$CACHE/jdk.tar.gz" -C "$CACHE/jdk-extract" --strip-components=1
  mv "$CACHE/jdk-extract" "$JDK"
fi
export JAVA_HOME="$JDK"
export PATH="$JAVA_HOME/bin:$PATH"
java -version

step "Gradle 8.13 (official pinned checksum)"
if [ ! -x "$GRADLE_HOME/bin/gradle" ]; then
  GRADLE_ZIP="$CACHE/gradle-8.13-bin.zip"
  py_download_verify \
    "https://services.gradle.org/distributions/gradle-8.13-bin.zip" \
    "$GRADLE_ZIP" sha256 \
    "20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78"
  python3 - "$GRADLE_ZIP" "$CACHE" <<'PY'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z: z.extractall(sys.argv[2])
PY
  chmod +x "$GRADLE_HOME/bin/gradle"
fi
"$GRADLE_HOME/bin/gradle" --version

step "Android SDK platform 36 + Build Tools 36.0.0"
BT_ZIP="$CACHE/build-tools_r36_linux.zip"
PLATFORM_ZIP="$CACHE/platform-36_r02.zip"
py_download_verify \
  "https://dl.google.com/android/repository/build-tools_r36_linux.zip" \
  "$BT_ZIP" sha1 \
  "b0b6376977657e8ad9b969bacf4093601da2c6fb"
py_download_verify \
  "https://dl.google.com/android/repository/platform-36_r02.zip" \
  "$PLATFORM_ZIP" sha1 \
  "2c1a80dd4d9f7d0e6dd336ec603d9b5c55a6f576"

if [ ! -f "$SDK/build-tools/$BUILD_TOOLS_VERSION/source.properties" ]; then
  extract_zip_single_root "$BT_ZIP" "$SDK/build-tools/$BUILD_TOOLS_VERSION"
fi
if [ ! -f "$SDK/platforms/android-$PLATFORM_VERSION/android.jar" ]; then
  extract_zip_single_root "$PLATFORM_ZIP" "$SDK/platforms/android-$PLATFORM_VERSION"
fi
# Python's zipfile extraction does not preserve executable mode bits.
for tool in apksigner d8 r8; do
  [ ! -f "$SDK/build-tools/$BUILD_TOOLS_VERSION/$tool" ] || chmod +x "$SDK/build-tools/$BUILD_TOOLS_VERSION/$tool"
done

step "Replace only native Build Tools with AOSP-built ARM64 binaries"
ARM_BASE="https://github.com/Commit451/android-arm-build-tools/releases/download/platform-tools-$BUILD_TOOLS_VERSION"
ARM_SUMS="$CACHE/arm64-$BUILD_TOOLS_VERSION-SHA256SUMS"
if [ ! -f "$ARM_SUMS" ]; then
  python3 - "$ARM_BASE/SHA256SUMS" "$ARM_SUMS" <<'PY'
import sys,urllib.request
urllib.request.urlretrieve(sys.argv[1],sys.argv[2])
PY
fi
for tool in aapt2 aidl zipalign split-select; do
  expected="$(awk -v f="$tool" '$2==f || $2=="*"f {print $1; exit}' "$ARM_SUMS")"
  test -n "$expected" || { echo "Missing $tool checksum in ARM64 release" >&2; exit 3; }
  py_download_verify "$ARM_BASE/$tool" "$CACHE/arm64-$BUILD_TOOLS_VERSION-$tool" sha256 "$expected"
  cp "$CACHE/arm64-$BUILD_TOOLS_VERSION-$tool" "$SDK/build-tools/$BUILD_TOOLS_VERSION/$tool"
  chmod +x "$SDK/build-tools/$BUILD_TOOLS_VERSION/$tool"
done

export ANDROID_HOME="$SDK"
export ANDROID_SDK_ROOT="$SDK"
"$SDK/build-tools/$BUILD_TOOLS_VERSION/aapt2" version
test -s "$SDK/platforms/android-$PLATFORM_VERSION/android.jar"

# AGP 8.11 uses the SDK Build Tools selected by buildToolsVersion. Do not set
# the AGP-9-only aapt2 Maven override here; the SDK aapt2 above is already the
# verified ARM64 replacement.

step "Canonical static product/release gates"
test -f "$ROOT/tools/preflight_all.py"
cd "$ROOT"
python3 tools/preflight_all.py

step "Android debug APK"
"$GRADLE_HOME/bin/gradle" --no-daemon :app:assembleDebug --stacktrace
test -s "$APK_SRC"

step "Android lint"
"$GRADLE_HOME/bin/gradle" --no-daemon :app:lintDebug --stacktrace

step "Built APK identity and merged-manifest evidence"
AAPT2="$SDK/build-tools/$BUILD_TOOLS_VERSION/aapt2"
APK_PACKAGE="$($AAPT2 dump packagename "$APK_SRC" | tr -d '\r\n')"
test "$APK_PACKAGE" = "app.lomehakim.sos" || {
  echo "Unexpected built package: $APK_PACKAGE" >&2
  exit 4
}
$AAPT2 dump badging "$APK_SRC" | tee "$OUT/aapt2-badging.txt"
grep -Fq "package: name='app.lomehakim.sos'" "$OUT/aapt2-badging.txt"
grep -Fq "versionCode='10000'" "$OUT/aapt2-badging.txt"
grep -Fq "versionName='1.0.0'" "$OUT/aapt2-badging.txt"
grep -Fq "sdkVersion:'26'" "$OUT/aapt2-badging.txt"
grep -Fq "targetSdkVersion:'36'" "$OUT/aapt2-badging.txt"
grep -Fq "uses-permission:'android.permission.SEND_SMS'" "$OUT/aapt2-badging.txt"
for forbidden in READ_SMS RECEIVE_SMS READ_CONTACTS ACCESS_FINE_LOCATION ACCESS_COARSE_LOCATION RECORD_AUDIO INTERNET CALL_PHONE; do
  if grep -Fq "uses-permission:'android.permission.$forbidden'" "$OUT/aapt2-badging.txt"; then
    echo "Unexpected merged permission in APK: android.permission.$forbidden" >&2
    exit 4
  fi
done

step "APK signature verification"
"$SDK/build-tools/$BUILD_TOOLS_VERSION/apksigner" verify --verbose --print-certs "$APK_SRC" | tee "$OUT/apksigner.txt"

step "Artifact fail-closed checks"
python3 - "$APK_SRC" <<'PY'
import zipfile,sys
apk=sys.argv[1]
with zipfile.ZipFile(apk) as z:
    names=z.namelist()
    native=[n for n in names if n.startswith('lib/') and n.endswith('.so')]
    dex=[n for n in names if n.endswith('.dex')]
if native: raise SystemExit('unexpected native .so payload: '+','.join(native))
if not dex: raise SystemExit('APK contains no DEX')
print('APK check: native_so=0 dex_files='+str(len(dex)))
PY

step "PASS"
echo "ARM64 cloud build passed canonical preflight + assembleDebug + lint + APK identity/signature verification."
