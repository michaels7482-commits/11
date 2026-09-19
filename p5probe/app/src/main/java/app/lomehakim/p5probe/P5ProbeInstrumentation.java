package app.lomehakim.p5probe;

import android.Manifest;
import android.app.Activity;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.util.Log;
import android.view.accessibility.AccessibilityNodeInfo;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

public final class P5ProbeInstrumentation extends Instrumentation {
    private static final String TAG = "SOS_P5_PROBE";
    private static final String TARGET = "app.lomehakim.sos";
    private UiAutomation ui;

    @Override
    public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        start();
    }

    @Override
    public void onStart() {
        ui = getUiAutomation();
        Bundle result = new Bundle();
        try {
            log("BEGIN target=" + TARGET);
            shell("logcat -c");

            launchTarget();
            waitText("לא מחכים לקצה", 12000);
            tapText("עוד עזרה והגדרות");
            waitText("הגדרת SOS בלחיצה אחת", 8000);
            tapText("הגדרת SOS בלחיצה אחת");
            waitText("מכינים את הרמזור בזמן רגוע", 8000);
            waitText("הזנה ידנית", 8000);
            tapText("הזנה ידנית");
            waitText("הוספת אדם", 8000);
            setEditable(0, "SmokeFriend");
            setEditable(1, "0501234567");
            tapText("הוסף");
            waitText("באילו כפתורי רמזור האדם הזה יופיע", 8000);
            tapText("שמור");

            assertText("לא מחכים לקצה");
            assertText("לחיצה אחת כשאין מילים");
            assertText("הרמזור שלך לאנשים שאתה בוחר וסומך עליהם");
            assertText("משהו מתחיל לעלות");
            assertText("קשה לי עכשיו");
            assertText("צריך עזרה עכשיו");
            assertAbsent("פיילוט");
            log("CHECK home=PASS");

            // Do not use pm clear / am force-stop here: those process-sensitive
            // checks remain owned by the external adb P5 harness.
            launchTarget();
            waitText("לא מחכים לקצה", 8000);
            tapText("עוד עזרה והגדרות");
            waitText("האנשים שלי, הודעות, קווי סיוע ופרטיות", 8000);
            tapText("האנשים שלי, הודעות, קווי סיוע ופרטיות");
            waitText("אדם אחד מוגדר כאן", 8000);
            log("CHECK activity_recreation_persistence=PASS");
            log("CHECK cold_process_persistence=DEFER_EXTERNAL_ADB");

            launchTarget();
            waitText("צריך עזרה עכשיו", 8000);
            tapText("צריך עזרה עכשיו");
            waitText("שלח עזרה ל־SmokeFriend", 8000);
            assertAbsent("נט״ל");
            assertAbsent("נפש אחת");
            assertAbsent("ער״ן");
            log("CHECK red_private_target=PASS");

            Context target = getTargetContext();
            if (target.checkSelfPermission(Manifest.permission.SEND_SMS) != PackageManager.PERMISSION_DENIED) {
                throw new IllegalStateException("SEND_SMS unexpectedly granted; denied-path proof invalid");
            }
            shell("logcat -c");
            launchTarget();
            waitText("צריך עזרה עכשיו", 8000);
            tapText("צריך עזרה עכשיו");
            waitText("שלח עזרה ל־SmokeFriend", 8000);
            tapText("שלח עזרה ל־SmokeFriend");
            SystemClock.sleep(2500);

            String fallbackLog = shell("logcat -d -s LoMehakimSOS:I '*:S'");
            requireContains(fallbackLog, "ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED", "permission denied guard");
            requireContains(fallbackLog, "ONE_PRESS_FALLBACK=SMS_COMPOSER", "SMS composer fallback");
            requireAbsent(fallbackLog, "ONE_PRESS_SMS_DISPATCH_REQUESTED", "real SMS dispatch request");
            requireAbsent(fallbackLog, "ONE_PRESS_SMS_RESULT=OK", "real SMS success");
            String activities = shell("dumpsys activity activities");
            if (!(activities.contains("com.android.messaging") ||
                    activities.contains("com.google.android.apps.messaging") ||
                    activities.contains("com.android.mms") ||
                    activities.toLowerCase().contains("messaging"))) {
                throw new IllegalStateException("SMS composer activity not foregrounded");
            }
            log("CHECK denied_fallback=PASS");

            shell("cmd uimode night yes");
            shell("settings put system font_scale 2.0");
            launchTarget();
            waitText("לא מחכים לקצה", 10000);
            assertText("משהו מתחיל לעלות");
            assertText("קשה לי עכשיו");
            assertText("צריך עזרה עכשיו");
            saveScreenshot("p5-final.png");
            log("CHECK accessibility_large_dark=PASS");

            String pkg = shell("dumpsys package " + TARGET);
            requireContains(pkg, "android.permission.SEND_SMS", "SEND_SMS declaration");
            for (String forbidden : new String[] {
                    "android.permission.READ_CONTACTS",
                    "android.permission.READ_SMS",
                    "android.permission.RECEIVE_SMS",
                    "android.permission.CALL_PHONE",
                    "android.permission.ACCESS_FINE_LOCATION"
            }) {
                requireAbsent(pkg, forbidden, "unexpected permission " + forbidden);
            }
            String allLogs = shell("logcat -d");
            requireAbsent(allLogs, "FATAL EXCEPTION", "fatal crash");
            log("CHECK permission_audit=PASS");
            log("CHECK fatal_crash=ABSENT");
            log("CHECK real_sms_sent=false");
            log("P5_PROBE_PASS_PARTIAL cold_process_persistence=EXTERNAL_ADB_REQUIRED");
            result.putString("p5Probe", "PASS_PARTIAL");
            result.putString("coldProcessPersistence", "EXTERNAL_ADB_REQUIRED");
            finish(Activity.RESULT_OK, result);
        } catch (Throwable t) {
            Log.e(TAG, "P5_PROBE_FAIL " + t.getClass().getSimpleName() + ": " + t.getMessage(), t);
            result.putString("p5Probe", "FAIL");
            result.putString("error", t.toString());
            finish(Activity.RESULT_CANCELED, result);
        } finally {
            try { shell("settings put system font_scale 1.0"); } catch (Throwable ignored) {}
            try { shell("cmd uimode night no"); } catch (Throwable ignored) {}
        }
    }

    private void launchTarget() {
        Context target = getTargetContext();
        Intent intent = target.getPackageManager().getLaunchIntentForPackage(TARGET);
        if (intent == null) throw new IllegalStateException("launcher intent missing");
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        target.startActivity(intent);
        SystemClock.sleep(1800);
    }

    private void waitText(String text, long timeoutMs) {
        long end = SystemClock.uptimeMillis() + timeoutMs;
        while (SystemClock.uptimeMillis() < end) {
            AccessibilityNodeInfo node = findText(text);
            if (node != null) { node.recycle(); return; }
            SystemClock.sleep(250);
        }
        throw new IllegalStateException("text not found: " + text);
    }

    private void assertText(String text) { waitText(text, 5000); }

    private void assertAbsent(String text) {
        AccessibilityNodeInfo node = findText(text);
        if (node != null) {
            node.recycle();
            throw new IllegalStateException("unexpected text present: " + text);
        }
    }

    private void tapText(String text) {
        waitText(text, 8000);
        AccessibilityNodeInfo node = findText(text);
        if (node == null) throw new IllegalStateException("tap target missing: " + text);
        AccessibilityNodeInfo clickable = node;
        while (clickable != null && !clickable.isClickable()) {
            AccessibilityNodeInfo parent = clickable.getParent();
            if (clickable != node) clickable.recycle();
            clickable = parent;
        }
        boolean ok = clickable != null && clickable.performAction(AccessibilityNodeInfo.ACTION_CLICK);
        if (clickable != null && clickable != node) clickable.recycle();
        node.recycle();
        if (!ok) throw new IllegalStateException("tap failed: " + text);
        SystemClock.sleep(600);
    }

    private void setEditable(int index, String value) {
        long end = SystemClock.uptimeMillis() + 7000;
        while (SystemClock.uptimeMillis() < end) {
            List<AccessibilityNodeInfo> edits = findEditableNodes();
            if (edits.size() > index) {
                AccessibilityNodeInfo node = edits.get(index);
                Bundle args = new Bundle();
                args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, value);
                boolean ok = node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
                recycleAll(edits);
                if (!ok) throw new IllegalStateException("set text failed at edit " + index);
                SystemClock.sleep(300);
                return;
            }
            recycleAll(edits);
            SystemClock.sleep(250);
        }
        throw new IllegalStateException("editable field missing at index " + index);
    }

    private AccessibilityNodeInfo findText(String wanted) {
        AccessibilityNodeInfo root = ui.getRootInActiveWindow();
        if (root == null) return null;
        ArrayDeque<AccessibilityNodeInfo> q = new ArrayDeque<>();
        q.add(root);
        AccessibilityNodeInfo found = null;
        while (!q.isEmpty()) {
            AccessibilityNodeInfo n = q.removeFirst();
            CharSequence txt = n.getText();
            CharSequence desc = n.getContentDescription();
            if ((txt != null && wanted.contentEquals(txt)) ||
                    (desc != null && wanted.contentEquals(desc))) {
                found = AccessibilityNodeInfo.obtain(n);
            }
            int count = n.getChildCount();
            for (int i = 0; i < count; i++) {
                AccessibilityNodeInfo c = n.getChild(i);
                if (c != null) q.addLast(c);
            }
            n.recycle();
            if (found != null) {
                while (!q.isEmpty()) q.removeFirst().recycle();
                break;
            }
        }
        return found;
    }

    private List<AccessibilityNodeInfo> findEditableNodes() {
        ArrayList<AccessibilityNodeInfo> out = new ArrayList<>();
        AccessibilityNodeInfo root = ui.getRootInActiveWindow();
        if (root == null) return out;
        ArrayDeque<AccessibilityNodeInfo> q = new ArrayDeque<>();
        q.add(root);
        while (!q.isEmpty()) {
            AccessibilityNodeInfo n = q.removeFirst();
            if (n.isEditable()) out.add(AccessibilityNodeInfo.obtain(n));
            int count = n.getChildCount();
            for (int i = 0; i < count; i++) {
                AccessibilityNodeInfo c = n.getChild(i);
                if (c != null) q.addLast(c);
            }
            n.recycle();
        }
        return out;
    }

    private static void recycleAll(List<AccessibilityNodeInfo> nodes) {
        for (AccessibilityNodeInfo n : nodes) n.recycle();
    }

    private String shell(String command) {
        ParcelFileDescriptor pfd = ui.executeShellCommand(command);
        try (InputStream in = new ParcelFileDescriptor.AutoCloseInputStream(pfd);
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            for (int n; (n = in.read(buf)) >= 0; ) out.write(buf, 0, n);
            return out.toString(StandardCharsets.UTF_8.name());
        } catch (Exception e) {
            throw new IllegalStateException("shell failed: " + command, e);
        }
    }

    private void saveScreenshot(String name) {
        Bitmap bitmap = ui.takeScreenshot();
        if (bitmap == null) return;
        try {
            File dir = getContext().getExternalFilesDir(null);
            if (dir == null) return;
            File out = new File(dir, name);
            try (FileOutputStream fos = new FileOutputStream(out)) {
                bitmap.compress(Bitmap.CompressFormat.PNG, 100, fos);
            }
            log("SCREENSHOT=" + out.getAbsolutePath());
        } catch (Exception e) {
            log("SCREENSHOT_FAIL=" + e);
        } finally {
            bitmap.recycle();
        }
    }

    private static void requireContains(String text, String needle, String label) {
        if (text == null || !text.contains(needle)) throw new IllegalStateException("missing " + label);
    }

    private static void requireAbsent(String text, String needle, String label) {
        if (text != null && text.contains(needle)) throw new IllegalStateException("unexpected " + label);
    }

    private static void log(String message) { Log.i(TAG, message); }
}
