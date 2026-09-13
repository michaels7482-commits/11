package app.lomehakim.pilot;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;

/**
 * Short-lived, non-sensitive duplicate guard for SOS dispatch across process death.
 * Stores only two technical timestamps: wall-clock epoch + monotonic elapsed-realtime.
 * No contact id, phone number, name, message or traffic-light level is persisted here.
 */
final class RecentDispatchGuard {
    static final long WINDOW_MS = 45_000L;
    static final long REBOOT_GUARD_MS = 5 * 60_000L;

    private static final String PREFS = "sos_dispatch_guard";
    private static final String KEY_LAST_STARTED_AT = "last_started_at_epoch_ms";
    private static final String KEY_LAST_STARTED_ELAPSED = "last_started_at_elapsed_ms";

    private RecentDispatchGuard() { }

    static boolean record(Context context) {
        // commit() is intentional: both timing anchors must reach disk atomically before
        // an external app is opened or Android kills this process. elapsedRealtime() is
        // immune to manual/network wall-clock changes during the same boot.
        return prefs(context).edit()
                .putLong(KEY_LAST_STARTED_AT, System.currentTimeMillis())
                .putLong(KEY_LAST_STARTED_ELAPSED, SystemClock.elapsedRealtime())
                .commit();
    }

    static boolean clear(Context context) {
        return prefs(context).edit()
                .remove(KEY_LAST_STARTED_AT)
                .remove(KEY_LAST_STARTED_ELAPSED)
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
        long elapsedNow = SystemClock.elapsedRealtime();

        if (elapsedThen > 0L) {
            if (elapsedNow >= elapsedThen) {
                // Same boot: monotonic time is authoritative. Wall-clock jumps in either
                // direction cannot shorten or extend the normal 45-second guard window.
                long elapsedAge = elapsedNow - elapsedThen;
                if (elapsedAge > WINDOW_MS) {
                    if (!clear(context)) return 0L;
                    return -1L;
                }
                return elapsedAge;
            }

            // elapsedRealtime resets at reboot. Do not trust a wall clock that may also have
            // been corrected while the device restarted. Keep a short conservative reboot
            // guard; explicit resend remains available through the guarded user flow.
            long wallAgeAfterReboot = System.currentTimeMillis() - wallThen;
            if (wallAgeAfterReboot < 0L || wallAgeAfterReboot <= REBOOT_GUARD_MS) return 0L;
            if (!clear(context)) return 0L;
            return -1L;
        }

        // Legacy development installs may contain only the old wall timestamp. Preserve
        // fail-closed behavior while allowing that old state to expire normally.
        long legacyAge = System.currentTimeMillis() - wallThen;
        if (legacyAge < 0L) return 0L;
        if (legacyAge > WINDOW_MS) {
            if (!clear(context)) return 0L;
            return -1L;
        }
        return legacyAge;
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
}
