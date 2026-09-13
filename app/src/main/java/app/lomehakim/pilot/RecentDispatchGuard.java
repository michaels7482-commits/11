package app.lomehakim.pilot;

import android.content.Context;
import android.content.SharedPreferences;

/**
 * Short-lived, non-sensitive duplicate guard for SOS dispatch across process death.
 * Stores only an epoch timestamp: no contact id, phone number, name, message or level.
 */
final class RecentDispatchGuard {
    static final long WINDOW_MS = 45_000L;

    private static final String PREFS = "sos_dispatch_guard";
    private static final String KEY_LAST_STARTED_AT = "last_started_at_epoch_ms";

    private RecentDispatchGuard() { }

    static void record(Context context) {
        prefs(context).edit()
                .putLong(KEY_LAST_STARTED_AT, System.currentTimeMillis())
                .apply();
    }

    static void clear(Context context) {
        prefs(context).edit().remove(KEY_LAST_STARTED_AT).apply();
    }

    static boolean isRecent(Context context) {
        return ageMs(context) >= 0L;
    }

    static long ageMs(Context context) {
        long then = prefs(context).getLong(KEY_LAST_STARTED_AT, 0L);
        if (then <= 0L) return -1L;
        long now = System.currentTimeMillis();
        long age = now - then;
        if (age < 0L || age > WINDOW_MS) {
            clear(context);
            return -1L;
        }
        return age;
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }
}
