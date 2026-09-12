#!/usr/bin/env bash
set -euo pipefail

# Local mirror of the non-setup/non-upload checks in .github/workflows/qa-gates.yml.
# Keep this script synchronized with that workflow whenever a gate changes.
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" tools/apply_org_config.py

# Production identity and copy gate
grep -q "applicationId 'app.lomehakim.sos'" app/build.gradle
grep -q "versionName '1.0.0'" app/build.gradle
grep -q 'compileSdk 36' app/build.gradle
grep -q 'targetSdk 36' app/build.gradle
grep -q 'android:targetPackage="app.lomehakim.sos"' app/src/main/res/xml/shortcuts.xml
grep -q 'לחיצה אחת כשאין מילים' app/src/main/java/app/lomehakim/pilot/MainActivity.java
! grep -q 'פיילוט קהילתי' app/src/main/java/app/lomehakim/pilot/MainActivity.java

# 77-point release gate
"$PYTHON_BIN" tools/release_gate_77.py

# Privacy permission gate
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

# One-press SOS gate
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
grep -q 'android:configure="app.lomehakim.pilot.OneTapSetupActivity"' app/src/main/res/xml/quick_help_widget_info.xml
grep -A8 'OneTapSetupActivity' app/src/main/AndroidManifest.xml | grep -q 'android:exported="true"'
grep -A4 'QuickHelpActivity' app/src/main/AndroidManifest.xml | grep -q 'android:exported="false"'
! grep -q 'serviceById' "$quick"

# Google Play restricted-permission readiness gate
test -f docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md
grep -q 'Physical safety / emergency alerts to send SMS' docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md
grep -q 'Permissions Declaration Form' docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md
grep -q 'ACTION_SENDTO' docs/GOOGLE_PLAY_SMS_DECLARATION_HE.md

# Organization content gate
"$PYTHON_BIN" -m json.tool org-config/content-he.json >/dev/null
grep -q 'eyebrow' org-config/content-he.json
grep -q 'oneTapMessage' org-config/content-he.json
grep -q 'privateContactsNeverIncludedHere' org-config/content-he.json
grep -q 'clinicalCopyApprovalRequired' org-config/content-he.json
grep -q 'officialNumbersReverificationRequired' org-config/content-he.json
grep -q 'trafficLightRoutesToPrivateContactsOnly' org-config/content-he.json
"$PYTHON_BIN" tools/check_org_sync.py

# Safety-critical support directory gate
grep -q '"natal"' "$config"
grep -q '"\*3362"' "$config"
grep -q '"one_soul"' "$config"
grep -q '"\*8944"' "$config"
grep -q '"eran"' "$config"
grep -q '"1201"' "$config"
grep -q '"halumbulance"' "$config"
grep -q '"02-6466466"' "$config"

# Quick access gate
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpWidgetProvider.java
test -f app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java
test -f app/src/main/res/xml/shortcuts.xml
test -f app/src/debug/AndroidManifest.xml
grep -q 'android.app.shortcuts' app/src/main/AndroidManifest.xml
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/main/AndroidManifest.xml | grep -q 'android:exported="false"'
grep -A4 'android:name="app.lomehakim.pilot.QuickHelpActivity"' app/src/debug/AndroidManifest.xml | grep -q 'android:exported="true"'
grep -q 'app.lomehakim.pilot.RED' app/src/main/res/xml/shortcuts.xml
grep -q 'android:targetClass="app.lomehakim.pilot.MainActivity"' app/src/main/res/xml/shortcuts.xml
grep -q "applicationId 'app.lomehakim.sos'" app/build.gradle

# PWA structure and privacy gate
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
grep -q 'שום גוף רשמי לא מקבל את הלחיצה' web/app.js
! grep -q 'official:' web/app.js
! grep -R -E 'google-analytics|googletagmanager|facebook\.net|segment\.com|mixpanel|amplitude' web/
grep -q '\*3362' web/app.js
grep -q '\*8944' web/app.js
grep -q '1201' web/app.js
grep -q '02-6466466' web/app.js
grep -q 'security-guard.js' web/sw.js
grep -q 'compat.js' web/sw.js

# Local PWA smoke
pushd web >/dev/null
"$PYTHON_BIN" -m http.server 8765 >"${TMPDIR:-/tmp}/sos-pwa-http.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null || true' EXIT
sleep 2
curl --fail --silent http://127.0.0.1:8765/ | grep -q 'לא מחכים לקצה'
curl --fail --silent http://127.0.0.1:8765/ | grep -q 'הרמזור פונה רק לאנשים שלך'
curl --fail --silent http://127.0.0.1:8765/manifest.webmanifest | grep -q 'standalone'
curl --fail --silent http://127.0.0.1:8765/sw.js | grep -q 'lo-mehakim-v2'
kill $pid 2>/dev/null || true
trap - EXIT
popd >/dev/null

echo 'PASS: local release QA gates'
