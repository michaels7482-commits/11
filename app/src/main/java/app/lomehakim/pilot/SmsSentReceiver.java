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
    static final String ACTION_SMS_RESULT_INTERNAL = "app.lomehakim.sos.SMS_RESULT_INTERNAL";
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
        if (dispatchId == null || dispatchId.trim().isEmpty()) {
            Log.w(TAG, "ONE_PRESS_SMS_CALLBACK_IGNORED=MISSING_DISPATCH_ID");
            return;
        }

        int resultCode = getResultCode();
        if (resultCode == Activity.RESULT_OK) {
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=OK;PROCESS_RESILIENT=1");
        } else {
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + resultCode + ";PROCESS_RESILIENT=1");
        }

        // Relay only the opaque dispatch token + platform result inside this package.
        // No phone number, contact name or message text is included or persisted.
        Intent relay = new Intent(ACTION_SMS_RESULT_INTERNAL)
                .setPackage(context.getPackageName())
                .putExtra(EXTRA_DISPATCH_ID, dispatchId)
                .putExtra(EXTRA_RESULT_CODE, resultCode);
        context.sendBroadcast(relay);
    }
}
