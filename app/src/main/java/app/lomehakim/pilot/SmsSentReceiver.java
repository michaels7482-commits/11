package app.lomehakim.pilot;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

/**
 * Receives the platform SMS sent callback even if QuickHelpActivity is no longer alive.
 * This receiver is internal-only (android:exported="false") and receives an explicit
 * PendingIntent targeted directly at this class. It never sends/retries an SMS and never
 * clears the duplicate guard: a delayed callback from an older dispatch must not be able
 * to clear the guard belonging to a newer dispatch.
 */
public final class SmsSentReceiver extends BroadcastReceiver {
    static final String ACTION_SMS_SENT = "app.lomehakim.sos.SMS_SENT_INTERNAL";
    static final String EXTRA_DISPATCH_ID = "dispatch_id";
    static final String EXTRA_RESULT_CODE = "result_code";

    private static final String TAG = "LoMehakimSOS";

    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null || !ACTION_SMS_SENT.equals(intent.getAction())) {
            Log.w(TAG, "ONE_PRESS_SMS_CALLBACK_IGNORED=BAD_ACTION");
            return;
        }

        String dispatchId = intent.getStringExtra(EXTRA_DISPATCH_ID);
        if (dispatchId == null || dispatchId.trim().isEmpty()
                || !dispatchId.startsWith("app.lomehakim.sos.SMS_SENT.")) {
            Log.w(TAG, "ONE_PRESS_SMS_CALLBACK_IGNORED=BAD_DISPATCH_ID");
            return;
        }

        int resultCode = getResultCode();
        boolean journaled = DispatchOutcomeStore.complete(context, dispatchId, resultCode);
        if (!journaled) {
            // A callback that does not match the current opaque dispatch must never
            // overwrite newer outcome state. The callback is still relayed so a live
            // Activity that owns this exact action can process its own result.
            Log.w(TAG, "ONE_PRESS_SMS_OUTCOME_JOURNAL=STALE_OR_UNAVAILABLE");
        } else {
            Log.i(TAG, "ONE_PRESS_SMS_OUTCOME_JOURNAL=RECORDED");
        }

        if (resultCode == Activity.RESULT_OK) {
            // Keep the short duplicate guard after a confirmed successful dispatch.
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=OK;PROCESS_RESILIENT=1;GUARD_RETAINED=1");
        } else {
            // Fail closed across process death and delayed callbacks. The live Activity,
            // when it still owns this exact opaque dispatch action, may clear the guard
            // after receiving the relay and confirmed failure. If the Activity is gone,
            // the guard remains until expiry or an explicit user resend records a fresh one.
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + resultCode
                    + ";PROCESS_RESILIENT=1;GUARD_RETAINED=1");
        }

        // Relay only the opaque random dispatch action + platform result inside this package.
        // No phone number, contact name or message text is included or persisted.
        Intent relay = new Intent(dispatchId)
                .setPackage(context.getPackageName())
                .putExtra(EXTRA_RESULT_CODE, resultCode);
        context.sendBroadcast(relay);
    }
}
