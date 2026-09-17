package app.lomehakim.pilot;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.provider.Settings;

/**
 * Short-lived, non-sensitive duplicate guard for SOS dispatch across process death.
 * New guard state stores only Android elapsed-realtime + boot counter. No wall-clock
 * time or user/contact/message data is written by the current implementation.
 */
final class RecentDispatchGuard {
    static final long WINDOW_MS = 45_000L;
    static final long REBOOT_GUARD_MS = WINDOW_MS;

    private static final String PREFS = "sos_dispatch_guard";
    // Read/remove only for compatibility with earlier development builds.
    private static final String LEGACY_KEY_LAST_STARTED_AT = "last_started_at_epoch_ms";
    private static final String KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms";
    private static final String KEY_LAST_STARTED_BOOT_COUNT = "last_started_boot_count";

    private RecentDispatchGuard() { }

    static boolean record(Context context) {
        int bootCount = currentBootCount(context);
        if (bootCount < 0) return false;

        // commit() is intentional: both non-sensitive anchors must reach disk atomically
        // before an external app is opened or Android kills this process. Neither value
        // changes when the user/network changes the wall clock.
        return prefs(context).edit()
                .remove(LEGACY_KEY_LAST_STARTED_AT)
                .putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())
                .putInt(KEY_LAST_STARTED_BOOT_COUNT, bootCount)
                .commit();
    }

    static boolean clear(Context context) {
        return prefs(context).edit()
                .remove(LEGACY_KEY_LAST_STARTED_AT)
                .remove(KEY_LAST_STARTED_ELAPSED)
                .remove(KEY_LAST_STARTED_BOOT_COUNT)
                .commit();
    }

    static boolean isRecent(Context context) {
        return ageMs(context) >= 0L;
    }

    static long ageMs(Context context) {
        SharedPreferences p = prefs(context);
        long elapsedThen = p.getLong(KEY_LAST_STARTED_ELAPSED, 0L);
        int bootThen = p.getInt(KEY_LAST_STARTED_BOOT_COUNT, -1);

        if (elapsedThen > 0L && bootThen >= 0) {
            int bootNow = currentBootCount(context);
            // If Android cannot report the current boot identity, fail closed instead of
            // guessing whether the stored monotonic timestamp belongs to this boot.
            if (bootNow < 0) return 0L;

            long elapsedNow = SystemClock.elapsedRealtime();
            if (bootNow == bootThen) {
                if (elapsedNow < elapsedThen) return 0L;

                // Same verified boot: monotonic time is authoritative. Manual/network
                // wall-clock changes cannot shorten or extend the normal guard window.
                long elapsedAge = elapsedNow - elapsedThen;
                if (elapsedAge > WINDOW_MS) {
                    if (!clear(context)) return 0L;
                    return -1L;
                }
                return elapsedAge;
            }

            // A different boot is proven by Android's boot counter. Ignore wall time
            // entirely. Because cross-boot age cannot be reconstructed from a monotonic
            // timestamp, keep the same conservative duplicate window after boot and then
            // clear it synchronously. This preserves fail-closed duplicate protection
            // without degrading one-press SOS for several minutes after a normal reboot.
            if (elapsedNow <= REBOOT_GUARD_MS) return 0L;
            if (!clear(context)) return 0L;
            return -1L;
        }

        // Earlier development builds stored only a wall timestamp. Read it only for safe
        // migration; new record() removes it and never writes it again.
        long legacyThen = p.getLong(LEGACY_KEY_LAST_STARTED_AT, 0L);
        if (legacyThen <= 0L) return -1L;
        long legacyAge = System.currentTimeMillis() - legacyThen;
        if (legacyAge < 0L) return 0L;
        if (legacyAge > WINDOW_MS) {
            if (!clear(context)) return 0L;
            return -1L;
        }
        return legacyAge;
    }

    /**
     * Proves that a new duplicate guard was synchronously recorded after a specific
     * dispatch began, on the exact same verified Android boot, and is still inside the
     * normal duplicate window. Unlike ageMs(), this helper never maps an unknown boot,
     * rollback, or cleanup failure to a value that could be mistaken for a fresh record.
     */
    static boolean hasFreshRecordAfter(Context context, long elapsedFloor, int expectedBootCount) {
        if (elapsedFloor < 0L || expectedBootCount < 0) return false;
        SharedPreferences p = prefs(context);
        long recordedElapsed = p.getLong(KEY_LAST_STARTED_ELAPSED, -1L);
        int recordedBoot = p.getInt(KEY_LAST_STARTED_BOOT_COUNT, -1);
        if (recordedElapsed <= elapsedFloor || recordedBoot != expectedBootCount) return false;

        int bootNow = currentBootCount(context);
        if (bootNow != expectedBootCount) return false;
        long elapsedNow = SystemClock.elapsedRealtime();
        if (elapsedNow < recordedElapsed) return false;
        return elapsedNow - recordedElapsed <= WINDOW_MS;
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
