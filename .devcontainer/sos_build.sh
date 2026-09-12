#!/usr/bin/env bash
set -uo pipefail

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
DIST="$ROOT/dist/codespace"
mkdir -p "$DIST"
LOG="$DIST/build.log"
STATUS="$DIST/status.txt"
APK_SRC="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
SHORT_SHA="$(git rev-parse --short=12 HEAD)"
APK_OUT="$DIST/LO_MEHAKIM_SOS_TEST_${SHORT_SHA}.apk"
APK_B64="$APK_OUT.b64"

exec > >(tee "$LOG") 2>&1

finalize() {
  code=$?
  trap - EXIT
  set +e
  {
    echo "timestamp_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "source_branch=ci/sos-codespaces-free-build"
    echo "source_sha=$(git rev-parse HEAD)"
    echo "exit_code=$code"
    if [ "$code" -eq 0 ]; then
      echo "result=PASS"
    else
      echo "result=FAIL"
    fi
  } > "$STATUS"

  if [ -s "$APK_SRC" ]; then
    cp "$APK_SRC" "$APK_OUT"
    sha256sum "$APK_OUT" > "$DIST/SHA256.txt"
    base64 -w 0 "$APK_OUT" > "$APK_B64"
  fi

  git config user.name "SOS Codespaces Builder"
  git config user.email "sos-codespaces@users.noreply.github.com"
  git add "$DIST"
  git commit -m "ci: Codespaces SOS build evidence ${SHORT_SHA}" || true
  git push origin HEAD:ci/sos-codespaces-free-build || true
  exit "$code"
}
trap finalize EXIT

step() { printf '\n===== %s =====\n' "$1"; }

step "Environment"
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 nodejs curl unzip ca-certificates
java -version
python3 --version
node --version
sdkmanager --version

echo "ANDROID_SDK_ROOT=${ANDROID_SDK_ROOT:-}"

step "Gradle 8.13"
GRADLE_VERSION=8.13
GRADLE_DIR="/opt/gradle/gradle-${GRADLE_VERSION}"
if [ ! -x "$GRADLE_DIR/bin/gradle" ]; then
  mkdir -p /opt/gradle
  curl -fsSL "https://services.gradle.org/distributions/gradle-${GRADLE_VERSION}-bin.zip" -o /tmp/gradle.zip
  unzip -q -o /tmp/gradle.zip -d /opt/gradle
fi
export PATH="$GRADLE_DIR/bin:$PATH"
gradle --version

step "Apply organization content"
python3 tools/apply_org_config.py

step "Production identity and SDK gate"
grep -q "applicationId 'app.lomehakim.sos'" app/build.gradle
grep -q "versionName '1.0.0'" app/build.gradle
grep -q 'compileSdk 36' app/build.gradle
grep -q 'targetSdk 36' app/build.gradle
grep -q 'minSdk 26' app/build.gradle
grep -q 'android:targetPackage="app.lomehakim.sos"' app/src/main/res/xml/shortcuts.xml
grep -q 'לחיצה אחת כשאין מילים' app/src/main/java/app/lomehakim/pilot/MainActivity.java
! grep -q 'פיילוט קהילתי' app/src/main/java/app/lomehakim/pilot/MainActivity.java

step "77-point release gate"
python3 tools/release_gate_77.py

step "Privacy permission gate"
manifest='app/src/main/AndroidManifest.xml'
! grep -q 'android.permission.INTERNET' "$manifest"
! grep -q 'android.permission.READ_CONTACTS' "$manifest"
! grep -q 'android.permission.READ_SMS' "$manifest"
! grep -q 'android.permission.RECEIVE_SMS' "$manifest"
grep -q 'android.permission.SEND_SMS' "$manifest"
! grep -q 'android.permission.CALL_PHONE' "$manifest"
! grep -q 'android.permission.ACCESS_FINE_LOCATION' "$manifest"
! grep -q 'android.permission.ACCESS_COARSE_LOCATION' "$manifest"
! grep -q 'android.permission.RECORD_AUDIO' "$manifest"
grep -q 'android:allowBackup="false"' "$manifest"
grep -q 'android:dataExtractionRules="@xml/backup_rules"' "$manifest"
grep -Eq '<uses-feature android:name="android.hardware.telephony" android:required="false" */>' "$manifest"

step "One-press SOS gate"
setup='app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java'
quick='app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java'
config='app/src/main/java/app/lomehakim/pilot/AppConfig.java'
test -f "$setup"
grep -q 'requestPermissions' "$setup"
grep -q 'Manifest.permission.SEND_SMS' "$setup"
grep -q 'config.setOneTapContact' "$setup"
grep -q 'oneTapContactId' "$config"
grep -q 'String oneTapMessage' "$config"
grep -q 'return selected != null && selected.red ? selected : null;' "$config"
! grep -q 'for (SupportContact c : contacts) if (c.red) return c;' "$config"
grep -q 'contactById(config.oneTapContactId)' "$quick"
grep -q 'config.oneTapMessage' "$quick"
grep -q 'SmsManager' "$quick"
grep -q 'sendTextMessage' "$quick"
grep -q 'SubscriptionManager.getDefaultSmsSubscriptionId' "$quick"
grep -q 'Activity.RESULT_OK' "$quick"
grep -q 'Intent.ACTION_SENDTO' "$quick"
grep -q 'smsto:' "$quick"
grep -q 'SEND_CONFIRM_TIMEOUT_MS' "$quick"
! grep -q 'serviceById' "$quick"

step "Organization and support-directory gates"
python3 -m json.tool org-config/content-he.json >/dev/null
python3 tools/check_org_sync.py
grep -q '"natal"' "$config"
grep -q '"\\*3362"' "$config"
grep -q '"one_soul"' "$config"
grep -q '"\\*8944"' "$config"
grep -q '"eran"' "$config"
grep -q '"1201"' "$config"
grep -q '"halumbulance"' "$config"
grep -q '"02-6466466"' "$config"

step "Quick-access gate"
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java
test -f app/src/main/res/xml/shortcuts.xml
test -f app/src/debug/AndroidManifest.xml
grep -q 'android.app.shortcuts' app/src/main/AndroidManifest.xml
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/main/AndroidManifest.xml | grep -q 'android:exported="false"'
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/debug/AndroidManifest.xml | grep -q 'android:exported="true"'

step "PWA structure and privacy gate"
test -f web/index.html
test -f web/app.js
test -f web/styles.css
test -f web/manifest.webmanifest
test -f web/sw.js
test -f web/icon.svg
node --check web/app.js
node --check web/sw.js
node -e "JSON.parse(require('fs').readFileSync('web/manifest.webmanifest','utf8'))"
grep -q 'display.*standalone' web/manifest.webmanifest
grep -q 'lo-mehakim-secure' web/app.js
grep -q 'AES-GCM' web/app.js
grep -q 'SECURE_STORAGE_UNAVAILABLE' web/app.js
! grep -q 'plain:obj' web/app.js
! grep -R -E 'google-analytics|googletagmanager|facebook\\.net|segment\\.com|mixpanel|amplitude' web/

step "Android build"
gradle :app:assembleDebug --stacktrace
test -s "$APK_SRC"

step "Android 16 / 16 KB gate"
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\\.so$'; then
  echo 'Native .so library detected: explicit 16 KB ELF alignment review is required.' >&2
  exit 1
fi

step "Android lint"
gradle :app:lintDebug --stacktrace

step "Local PWA smoke"
(
  cd web
  python3 -m http.server 8765 >/tmp/pwa-http.log 2>&1 &
  pid=$!
  trap 'kill $pid || true' EXIT
  sleep 2
  curl --fail --silent http://127.0.0.1:8765/ | grep -q 'לא מחכים לקצה'
  curl --fail --silent http://127.0.0.1:8765/ | grep -q 'הרמזור פונה רק לאנשים שלך'
  curl --fail --silent http://127.0.0.1:8765/manifest.webmanifest | grep -q 'standalone'
  curl --fail --silent http://127.0.0.1:8765/sw.js | grep -q 'lo-mehakim-v2'
)

step "PASS"
echo "All Codespaces build, static QA, lint and PWA gates passed."
