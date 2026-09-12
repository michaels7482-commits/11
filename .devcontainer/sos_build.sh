#!/usr/bin/env bash
set -euo pipefail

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
  git add -f "$DIST"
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
grep -Fq "applicationId 'app.lomehakim.sos'" app/build.gradle
grep -Fq "versionName '1.0.0'" app/build.gradle
grep -Fq 'compileSdk 36' app/build.gradle
grep -Fq 'targetSdk 36' app/build.gradle
grep -Fq 'minSdk 26' app/build.gradle
grep -Fq 'android:targetPackage="app.lomehakim.sos"' app/src/main/res/xml/shortcuts.xml
grep -Fq 'לחיצה אחת כשאין מילים' app/src/main/java/app/lomehakim/pilot/MainActivity.java
! grep -Fq 'פיילוט קהילתי' app/src/main/java/app/lomehakim/pilot/MainActivity.java

step "77-point release gate"
python3 tools/release_gate_77.py

step "Privacy permission gate"
manifest='app/src/main/AndroidManifest.xml'
! grep -Fq 'android.permission.INTERNET' "$manifest"
! grep -Fq 'android.permission.READ_CONTACTS' "$manifest"
! grep -Fq 'android.permission.READ_SMS' "$manifest"
! grep -Fq 'android.permission.RECEIVE_SMS' "$manifest"
grep -Fq 'android.permission.SEND_SMS' "$manifest"
! grep -Fq 'android.permission.CALL_PHONE' "$manifest"
! grep -Fq 'android.permission.ACCESS_FINE_LOCATION' "$manifest"
! grep -Fq 'android.permission.ACCESS_COARSE_LOCATION' "$manifest"
! grep -Fq 'android.permission.RECORD_AUDIO' "$manifest"
grep -Fq 'android:allowBackup="false"' "$manifest"
grep -Fq 'android:dataExtractionRules="@xml/backup_rules"' "$manifest"
grep -Eq '<uses-feature android:name="android.hardware.telephony" android:required="false" */>' "$manifest"

step "One-press SOS gate"
setup='app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java'
quick='app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java'
config='app/src/main/java/app/lomehakim/pilot/AppConfig.java'
test -f "$setup"
grep -Fq 'requestPermissions' "$setup"
grep -Fq 'Manifest.permission.SEND_SMS' "$setup"
grep -Fq 'config.setOneTapContact' "$setup"
grep -Fq 'oneTapContactId' "$config"
grep -Fq 'String oneTapMessage' "$config"
grep -Fq 'return selected != null && selected.red ? selected : null;' "$config"
! grep -Fq 'for (SupportContact c : contacts) if (c.red) return c;' "$config"
grep -Fq 'contactById(config.oneTapContactId)' "$quick"
grep -Fq 'config.oneTapMessage' "$quick"
grep -Fq 'SmsManager' "$quick"
grep -Fq 'sendTextMessage' "$quick"
grep -Fq 'SubscriptionManager.getDefaultSmsSubscriptionId' "$quick"
grep -Fq 'Activity.RESULT_OK' "$quick"
grep -Fq 'Intent.ACTION_SENDTO' "$quick"
grep -Fq 'smsto:' "$quick"
grep -Fq 'SEND_CONFIRM_TIMEOUT_MS' "$quick"
! grep -Fq 'serviceById' "$quick"

step "Organization and support-directory gates"
python3 -m json.tool org-config/content-he.json >/dev/null
python3 tools/check_org_sync.py
grep -Fq '"natal"' "$config"
grep -Fq '"*3362"' "$config"
grep -Fq '"one_soul"' "$config"
grep -Fq '"*8944"' "$config"
grep -Fq '"eran"' "$config"
grep -Fq '"1201"' "$config"
grep -Fq '"halumbulance"' "$config"
grep -Fq '"02-6466466"' "$config"

step "Quick-access gate"
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java
test -f app/src/main/res/xml/shortcuts.xml
test -f app/src/debug/AndroidManifest.xml
grep -Fq 'android.app.shortcuts' app/src/main/AndroidManifest.xml
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/main/AndroidManifest.xml | grep -Fq 'android:exported="false"'
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/debug/AndroidManifest.xml | grep -Fq 'android:exported="true"'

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
grep -Eq 'display.*standalone' web/manifest.webmanifest
grep -Fq 'lo-mehakim-secure' web/app.js
grep -Fq 'AES-GCM' web/app.js
grep -Fq 'SECURE_STORAGE_UNAVAILABLE' web/app.js
! grep -Fq 'plain:obj' web/app.js
! grep -R -E 'google-analytics|googletagmanager|facebook\.net|segment\.com|mixpanel|amplitude' web/

step "Android build"
gradle :app:assembleDebug --stacktrace
test -s "$APK_SRC"

step "Android 16 / 16 KB gate"
if unzip -Z1 "$APK_SRC" | grep -Eq '(^|/)lib/.+\.so$'; then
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
  curl --fail --silent http://127.0.0.1:8765/ | grep -Fq 'לא מחכים לקצה'
  curl --fail --silent http://127.0.0.1:8765/ | grep -Fq 'הרמזור פונה רק לאנשים שלך'
  curl --fail --silent http://127.0.0.1:8765/manifest.webmanifest | grep -Fq 'standalone'
  curl --fail --silent http://127.0.0.1:8765/sw.js | grep -Fq 'lo-mehakim-v2'
)

step "PASS"
echo "All Codespaces build, static QA, lint and PWA gates passed."
