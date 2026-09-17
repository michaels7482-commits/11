package app.lomehakim.pilot;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.provider.Settings;

/**
 * Minimal, non-sensitive journal for the most recent direct-SMS dispatch.
 *
 * Stores only an opaque dispatch id, state/result code, monotonic start time and
 * Android boot count. It deliberately never stores a phone number, contact name,
 * message body, or any other personal data. The opaque id lets a delayed callback
 * from an older dispatch fail closed instead of overwriting a newer dispatch state.
 */
final class DispatchOutcomeStore {
    static final int STATE_PENDING = 1;
    static final int STATE_SENT = 2;
    static final int STATE_FAILED = 3;
    static final long MAX_RECOVERY_AGE_MS = 10 * 60_000L;

    private static final String PREFS = "dispatch_outcome_v1";
    private static final String KEY_DISPATCH_ID = "dispatch_id";
    private static final String KEY_STATE = "state";
    private static final String KEY_RESULT_CODE = "result_code";
    private static final String KEY_STARTED_ELAPSED = "started_elapsed_ms";
    private static final String KEY_BOOT_COUNT = "boot_count";

    private DispatchOutcomeStore() { }

    static boolean begin(Context context, String dispatchId) {
        if (!validDispatchId(dispatchId)) return false;

        SharedPreferences p = prefs(context);
        if (hasJournalState(p)) {
            Snapshot existing = peekFresh(context);
            if (existing != null) {
                long startedElapsed = p.getLong(KEY_STARTED_ELAPSED, -1L);
                int startedBoot = p.getInt(KEY_BOOT_COUNT, -1);

                // Never supersede PENDING or SENT. A confirmed FAILED outcome may be
                // superseded only by a brand-new duplicate guard that was synchronously
                // recorded after that failed dispatch began, on the same verified boot.
                // This proves a fresh guarded attempt exists instead of treating unknown
                // boot/clock state as permission to retry.
                boolean explicitGuardedRetry = existing.state == STATE_FAILED
                        && RecentDispatchGuard.hasFreshRecordAfter(
                                context, startedElapsed, startedBoot);
                if (!explicitGuardedRetry || !clear(context)) return false;
            }

            // peekFresh() may clear only stale/malformed/cross-boot state. If that cleanup
            // fails, any residual key keeps the next direct dispatch fail-closed.
            if (hasJournalState(p)) return false;
        }

        int bootCount = bootCount(context);
        if (bootCount < 0) return false;
        return p.edit()
                .putString(KEY_DISPATCH_ID, dispatchId)
                .putInt(KEY_STATE, STATE_PENDING)
                .putInt(KEY_RESULT_CODE, Integer.MIN_VALUE)
                .putLong(KEY_STARTED_ELAPSED, SystemClock.elapsedRealtime())
                .putInt(KEY_BOOT_COUNT, bootCount)
                .commit();
    }

    /**
     * Completes only the currently journaled opaque dispatch. A stale delayed callback
     * returns false and cannot overwrite the state of a newer dispatch.
     */
    static boolean complete(Context context, String dispatchId, int resultCode) {
        if (!validDispatchId(dispatchId)) return false;
        SharedPreferences p = prefs(context);
        String currentId = p.getString(KEY_DISPATCH_ID, null);
        if (!dispatchId.equals(currentId)) return false;
        int state = resultCode == Activity.RESULT_OK ? STATE_SENT : STATE_FAILED;
        return p.edit()
                .putInt(KEY_STATE, state)
                .putInt(KEY_RESULT_CODE, resultCode)
                .commit();
    }

    /**
     * Returns a fresh same-boot snapshot without consuming it. The outcome remains durable
     * until the UI explicitly acknowledges this exact opaque dispatch. That prevents a
     * second Activity/process death between read and display from losing the safety result.
     * Stale, malformed, cross-boot, or monotonic-rollback state is deleted and ignored.
     */
    static Snapshot peekFresh(Context context) {
        SharedPreferences p = prefs(context);
        String dispatchId = p.getString(KEY_DISPATCH_ID, null);
        int state = p.getInt(KEY_STATE, 0);
        int resultCode = p.getInt(KEY_RESULT_CODE, Integer.MIN_VALUE);
        long startedElapsed = p.getLong(KEY_STARTED_ELAPSED, -1L);
        int startedBoot = p.getInt(KEY_BOOT_COUNT, -1);

        if (!validDispatchId(dispatchId)
                || (state != STATE_PENDING && state != STATE_SENT && state != STATE_FAILED)
                || startedElapsed < 0L || startedBoot < 0) {
            clear(context);
            return null;
        }

        int bootNow = bootCount(context);
        long elapsedNow = SystemClock.elapsedRealtime();
        if (bootNow < 0 || bootNow != startedBoot || elapsedNow < startedElapsed) {
            clear(context);
            return null;
        }
        long ageMs = elapsedNow - startedElapsed;
        if (ageMs > MAX_RECOVERY_AGE_MS) {
            clear(context);
            return null;
        }

        return new Snapshot(dispatchId, state, resultCode, ageMs);
    }

    /**
     * Explicit UI acknowledgement is the only normal path that may consume a completed
     * SENT/FAILED outcome. The exact opaque dispatch id must still match so an old screen
     * cannot clear a newer dispatch journal.
     */
    static boolean acknowledge(Context context, String dispatchId) {
        if (!validDispatchId(dispatchId)) return false;
        String currentId = prefs(context).getString(KEY_DISPATCH_ID, null);
        if (!dispatchId.equals(currentId)) return false;
        return clear(context);
    }

    /**
     * Cleanup for a dispatch that never reached a platform result (for example an exception
     * thrown while requesting send). Once the receiver has completed the journal to SENT or
     * FAILED, this method deliberately refuses to clear it; that completed outcome must stay
     * durable until acknowledge() is called or a separately proven explicit guarded retry
     * supersedes a confirmed FAILED outcome.
     */
    static boolean clearIfDispatch(Context context, String dispatchId) {
        if (!validDispatchId(dispatchId)) return false;
        SharedPreferences p = prefs(context);
        String currentId = p.getString(KEY_DISPATCH_ID, null);
        if (!dispatchId.equals(currentId)) return false;
        if (p.getInt(KEY_STATE, 0) != STATE_PENDING) return false;
        return clear(context);
    }

    static boolean clear(Context context) {
        return prefs(context).edit().clear().commit();
    }

    private static boolean hasJournalState(SharedPreferences p) {
        return p.contains(KEY_DISPATCH_ID)
                || p.contains(KEY_STATE)
                || p.contains(KEY_RESULT_CODE)
                || p.contains(KEY_STARTED_ELAPSED)
                || p.contains(KEY_BOOT_COUNT);
    }

    private static SharedPreferences prefs(Context context) {
        return context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    private static int bootCount(Context context) {
        try {
            return Settings.Global.getInt(context.getContentResolver(), Settings.Global.BOOT_COUNT, -1);
        } catch (RuntimeException e) {
            return -1;
        }
    }

    private static boolean validDispatchId(String dispatchId) {
        return dispatchId != null
                && dispatchId.startsWith("app.lomehakim.sos.SMS_SENT.")
                && dispatchId.length() <= 128;
    }

    static final class Snapshot {
        final String dispatchId;
        final int state;
        final int resultCode;
        final long ageMs;

        Snapshot(String dispatchId, int state, int resultCode, long ageMs) {
            this.dispatchId = dispatchId;
            this.state = state;
            this.resultCode = resultCode;
            this.ageMs = ageMs;
        }
    }
}
