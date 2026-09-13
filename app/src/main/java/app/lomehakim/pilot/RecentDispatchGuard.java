package app.lomehakim.pilot;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.provider.Settings;

/**
 * Short-lived, non-sensitive duplicate guard for SOS dispatch across process death.
 * Stores two technical timestamps plus Android's boot counter. No contact id, phone
 * number, name, message or traffic-light level is persisted here.
 */
final class RecentDispatchGuard {
    static final long WINDOW_MS = 45_000L;
    static final long REBOOT_GUARD_MS = 5 * 60_000L;

    private static final String PREFS = "sos_dispatch_guard";
    private static final String KEY_LAST_STARTED_AT = "last_started_at_epoch_ms";
    private static final String KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms";
    private static final String KEY_LAST_STARTED_BOOT_COUNT = "last_started_boot_count";

    private RecentDispatchGuard() { }

    static boolean record(Context context) {
        int bootCount = currentBootCount(context);
        if (bootCount < 0) return false;

        // commit() is intentional: all timing anchors must reach disk atomically before
        // an external app is opened or Android kills this process. elapsedRealtime() is
        // immune to manual/network wall-clock changes during the same verified boot.
        return prefs(context).edit()
                .putLong(KEY_LAST_STARTED_AT, System.currentTimeMillis())
                .putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())
                .putInt(KEY_LAST_STARTED_BOOT_COUNT, bootCount)
                .commit();
    }

    static boolean clear(Context context) {
        return prefs(context).edit()
                .remove(KEY_LAST_STARTED_AT)
                .remove(KEY_LAST_STARTED_ELAPSED)
                .remove(KEY_LAST_STARTED_BOOT_COUNT)
                .commit();
    }

    static boolean isRecent(Context context) {
        return ageMs(context) >= 0L;
    }

    static long ageMs(Context context) {
        SharedPreferences p = prefs(context);
        long wallThen = p.getLong(KEY_LAST_STARTED_AT, 0L);
        if (wallThen <= 0L) return -1L;

        long elapsedThen = p.getLong(KEY_LAST_STARTED_ELAPSED, 0L);
        int bootThen = p.getInt(KEY_LAST_STARTED_BOOT_COUNT, -1);
        int bootNow = currentBootCount(context);

        if (elapsedThen > 0L && bootThen >= 0) {
            // If Android cannot report the current boot identity, fail closed instead of
            // guessing whether the stored monotonic timestamp belongs to this boot.
            if (bootNow < 0) return 0L;

            if (bootNow == bootThen) {
                long elapsedNow = SystemClock.elapsedRealtime();
                if (elapsedNow < elapsedThen) return 0L;

                // Same verified boot: monotonic time is authoritative. Wall-clock jumps
                // in either direction cannot shorten or extend the normal guard window.
                long elapsedAge = elapsedNow - elapsedThen;
                if (elapsedAge > WINDOW_MS) {
                    if (!clear(context)) return 0L;
                    return -1L;
                }
                return elapsedAge;
            }

            // A different boot is proven by Android's boot counter. Keep a conservative
            // grace period based on wall time; backwards/uncertain wall time stays guarded.
            long wallAgeAfterReboot = System.currentTimeMillis() - wallThen;
            if (wallAgeAfterReboot < 0L || wallAgeAfterReboot <= REBOOT_GUARD_MS) return 0L;
            if (!clear(context)) return 0L;
            return -1L;
        }

        // Legacy development installs may contain only the old wall timestamp. Preserve
        // fail-closed rollback behavior while allowing that old state to expire normally.
        long legacyAge = System.currentTimeMillis() - wallThen;
        if (legacyAge < 0L) return 0L;
        if (legacyAge > WINDOW_MS) {
            if (!clear(context)) return 0L;
            return -1L;
        }
        return legacyAge;
    }

    private static int currentBootCount(Context context) {
        return Settings.Global.getInt(
                context.getContentResolver(),
                Settings.Global.BOOT_COUNT,
                -1);
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
}
