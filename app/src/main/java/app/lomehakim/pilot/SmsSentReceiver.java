package app.lomehakim.pilot;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.util.Log;

/**
 * Receives the platform SMS sent callback even if QuickHelpActivity is no longer alive.
 * This receiver is internal-only (android:exported="false") and receives an explicit
 * PendingIntent targeted directly at this class. It never sends or retries an SMS.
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
        if (resultCode == Activity.RESULT_OK) {
            // Keep the short duplicate guard after a confirmed successful dispatch.
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=OK;PROCESS_RESILIENT=1");
        } else {
            // A platform callback has explicitly confirmed failure. Even if the Activity
            // died, a later deliberate press may safely try again. Clearing the guard is
            // best-effort for availability only; if the synchronous clear fails, staying
            // guarded is the safe state and the evidence must say so truthfully.
            boolean guardCleared = RecentDispatchGuard.clear(context);
            if (guardCleared) {
                Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + resultCode
                        + ";PROCESS_RESILIENT=1;RETRY_GUARD_CLEARED=1");
            } else {
                Log.w(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + resultCode
                        + ";PROCESS_RESILIENT=1;RETRY_GUARD_CLEAR_FAILED=1");
            }
        }

        // Relay only the opaque random dispatch action + platform result inside this package.
        // No phone number, contact name or message text is included or persisted.
        Intent relay = new Intent(dispatchId)
                .setPackage(context.getPackageName())
                .putExtra(EXTRA_RESULT_CODE, resultCode);
        context.sendBroadcast(relay);
    }
}