package app.lomehakim.pilot;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.PendingIntent;
import android.content.ActivityNotFoundException;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.telephony.SmsManager;
import android.telephony.SubscriptionManager;
import android.util.Log;
import android.widget.Toast;

import java.util.List;
import java.util.UUID;

public class QuickHelpActivity extends Activity {
    private static final String TAG = "LoMehakimSOS";
    private static final String ACTION_SMS_SENT_BASE = "app.lomehakim.sos.SMS_SENT";
    private static final String STATE_DISPATCH_STARTED = "state_dispatch_started";
    private static final long SEND_CONFIRM_TIMEOUT_MS = 15000L;
    private static final String WHATSAPP_VIDEO_PROMPT =
            "אני צריך/ה שיחת וידאו עכשיו. אם אפשר, פתח/י וידאו איתי.";

    private AppConfig config;
    private BroadcastReceiver sentReceiver;
    private Handler handler;
    private Runnable timeoutRunnable;
    private boolean waitingForSms;
    private boolean whatsappOpenedForDirect;
    private boolean dispatchStarted;
    private AppConfig.SupportContact directTarget;
    private String directMessage;
    private String currentSentAction;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);
        handler = new Handler(Looper.getMainLooper());
        dispatchStarted = savedInstanceState != null
                && savedInstanceState.getBoolean(STATE_DISPATCH_STARTED, false);

        DispatchOutcomeStore.Snapshot recoveredOutcome = DispatchOutcomeStore.peekFresh(this);
        if (recoveredOutcome != null) {
            Log.i(TAG, "ONE_PRESS_SMS_OUTCOME_RECOVERED=" + recoveredOutcome.state);
            showRecoveredDispatchOutcome(recoveredOutcome);
            return;
        }

        if (dispatchStarted) {
            Log.i(TAG, "ONE_PRESS_DUPLICATE_PREVENTED=ACTIVITY_RECREATED");
            Toast.makeText(this, "בקשת העזרה כבר הופעלה. כדי למנוע SMS כפול, לא שולחים שוב אוטומטית.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        if (config.personalDataLoadFailed()) {
            Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=PRIVATE_DATA_LOCKED");
            showPrivateDataLocked();
            return;
        }

        AppConfig.SupportContact oneTap = explicitOneTapContact();
        if (oneTap != null) {
            if (RecentDispatchGuard.isRecent(this)) {
                Log.i(TAG, "ONE_PRESS_DUPLICATE_PREVENTED=RECENT_PROCESS_GUARD");
                showRecentDispatchGuard(oneTap);
                return;
            }
            launchCombinedHelp(oneTap, config.oneTapMessage);
            return;
        }
        showQuickHelp();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        outState.putBoolean(STATE_DISPATCH_STARTED, dispatchStarted);
        super.onSaveInstanceState(outState);
    }

    private AppConfig.SupportContact explicitOneTapContact() {
        if (config.personalDataLoadFailed()) return null;
        if (config.oneTapContactId == null || config.oneTapContactId.trim().isEmpty()) return null;
        AppConfig.SupportContact selected = config.contactById(config.oneTapContactId);
        return selected != null && selected.red ? selected : null;
    }

    private void launchCombinedHelp(AppConfig.SupportContact contact, String message) {
        if (dispatchStarted) {
            Log.i(TAG, "ONE_PRESS_DUPLICATE_PREVENTED=REENTRY");
            Toast.makeText(this, "בקשת העזרה כבר הופעלה. כדי למנוע SMS כפול, לא שולחים שוב אוטומטית.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        // Resolve one canonical endpoint before any channel is opened or the duplicate
        // guard is persisted. Every emergency channel below receives this same endpoint.
        String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(contact == null ? null : contact.phone);
        if (canonicalPhone.isEmpty()) {
            Log.e(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=PHONE_NOT_CANONICALIZABLE");
            Toast.makeText(this, "מספר ה־SOS שנשמר אינו חד־משמעי. לא נשלחת הודעה אוטומטית.", Toast.LENGTH_LONG).show();
            showQuickHelp();
            return;
        }

        dispatchStarted = true;
        String exactMessage = message == null ? "" : message;
        Log.i(TAG, "ONE_PRESS_TARGET_CANONICALIZED=1");

        // A direct SMS is safe only if the process-death duplicate guard is durably
        // persisted first. If that synchronous write fails, fail closed: never attempt
        // direct SMS in this flow. An installed WhatsApp app or prepared SMS remain
        // user-mediated fallbacks and keep the exact same canonical endpoint/message.
        if (!RecentDispatchGuard.record(this)) {
            Log.e(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=DUPLICATE_GUARD_PERSIST_FAILED");
            Toast.makeText(this, "לא ניתן להפעיל SMS ישיר בבטחה כרגע. נפתחת חלופה מוכנה.", Toast.LENGTH_LONG).show();

            if (openInstalledWhatsApp(canonicalPhone, exactMessage)) {
                Log.i(TAG, "ONE_PRESS_CHANNELS=WHATSAPP_PREFILLED_ONLY;GUARD_PERSIST_FAILED=1");
                finish();
                return;
            }
            if (openPreparedSms(canonicalPhone, exactMessage)) {
                Log.i(TAG, "ONE_PRESS_CHANNELS=SMS_COMPOSER_ONLY;GUARD_PERSIST_FAILED=1");
                finish();
                return;
            }

            dispatchStarted = false;
            showQuickHelp();
            return;
        }

        boolean smsRequested = false;
        if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            smsRequested = attemptDirectSms(contact, canonicalPhone, exactMessage);
        } else {
            Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=PERMISSION_NOT_GRANTED");
        }

        // Only a real installed WhatsApp/WhatsApp Business handoff counts as "opened"
        // in the automatic one-press path. A generic browser/handler is retained only
        // for explicit user-mediated fallback so the UI never reports a false success.
        boolean whatsappOpened = openInstalledWhatsApp(canonicalPhone, exactMessage);
        whatsappOpenedForDirect = whatsappOpened;

        if (smsRequested) {
            Log.i(TAG, whatsappOpened
                    ? "ONE_PRESS_CHANNELS=SMS_REQUESTED+WHATSAPP_PREFILLED"
                    : "ONE_PRESS_CHANNELS=SMS_REQUESTED_ONLY");
            return;
        }

        if (whatsappOpened) {
            Log.i(TAG, "ONE_PRESS_CHANNELS=WHATSAPP_PREFILLED_ONLY");
            finish();
            return;
        }

        if (openPreparedSms(canonicalPhone, exactMessage)) {
            finish();
            return;
        }

        // No channel was successfully launched. Allow a deliberate manual retry from the fallback UI.
        RecentDispatchGuard.clear(this);
        dispatchStarted = false;
        showQuickHelp();
    }

    private boolean attemptDirectSms(AppConfig.SupportContact contact, String canonicalPhone, String message) {
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY_MESSAGING)) {
            Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_TELEPHONY_MESSAGING");
            return false;
        }

        int subscriptionId;
        try {
            subscriptionId = SubscriptionManager.getDefaultSmsSubscriptionId();
        } catch (RuntimeException e) {
            Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=SUBSCRIPTION_LOOKUP_ERROR");
            return false;
        }
        if (subscriptionId == SubscriptionManager.INVALID_SUBSCRIPTION_ID) {
            Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=NO_DEFAULT_SMS_SUBSCRIPTION");
            return false;
        }

        currentSentAction = ACTION_SMS_SENT_BASE + "." + UUID.randomUUID();
        if (!DispatchOutcomeStore.begin(this, currentSentAction)) {
            Log.e(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE=OUTCOME_JOURNAL_PERSIST_FAILED");
            currentSentAction = null;
            return false;
        }
        registerSentReceiver(currentSentAction);
        // Freeze the exact canonical endpoint selected for this dispatch into the
        // callback snapshot. Post-dispatch failure/timeout fallbacks must never
        // re-derive their target from the mutable/raw contact representation.
        directTarget = new AppConfig.SupportContact(
                contact.id, contact.name, canonicalPhone, contact.role,
                contact.green, contact.yellow, contact.red);
        directTarget.whatsappVideoCallLink = contact.whatsappVideoCallLink;
        directMessage = message;
        waitingForSms = true;

        Intent sent = new Intent(this, SmsSentReceiver.class)
                .setAction(SmsSentReceiver.ACTION_SMS_SENT)
                .putExtra(SmsSentReceiver.EXTRA_DISPATCH_ID, currentSentAction);
        PendingIntent sentIntent = PendingIntent.getBroadcast(
                this,
                (int) (System.currentTimeMillis() & 0x7fffffff),
                sent,
                PendingIntent.FLAG_ONE_SHOT | PendingIntent.FLAG_IMMUTABLE);

        try {
            SmsManager manager = SmsManager.getSmsManagerForSubscriptionId(subscriptionId);
            manager.sendTextMessage(canonicalPhone, null, message, sentIntent, null);
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_REQUESTED");
            Toast.makeText(this, "שולח SMS ל־" + contact.name + "…", Toast.LENGTH_SHORT).show();
            startSendTimeout();
            return true;
        } catch (SecurityException | IllegalArgumentException | UnsupportedOperationException e) {
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_ERROR=" + e.getClass().getSimpleName());
            String failedDispatch = currentSentAction;
            DispatchOutcomeStore.clearIfDispatch(this, failedDispatch);
            stopWaitingForSms();
            return false;
        } catch (RuntimeException e) {
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_ERROR=RuntimeException");
            String failedDispatch = currentSentAction;
            DispatchOutcomeStore.clearIfDispatch(this, failedDispatch);
            stopWaitingForSms();
            return false;
        }
    }

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private void registerSentReceiver(String action) {
        if (sentReceiver != null) return;
        sentReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                if (!waitingForSms) return;
                if (intent == null || currentSentAction == null || !currentSentAction.equals(intent.getAction())) return;

                int result = intent.getIntExtra(SmsSentReceiver.EXTRA_RESULT_CODE, getResultCode());
                AppConfig.SupportContact target = directTarget;
                String message = directMessage;
                boolean whatsappAlreadyOpen = whatsappOpenedForDirect;
                String completedDispatch = currentSentAction;
                if (!DispatchOutcomeStore.clearIfDispatch(QuickHelpActivity.this, completedDispatch)) {
                    Log.w(TAG, "ONE_PRESS_SMS_OUTCOME_JOURNAL=CLEAR_FAILED_OR_STALE");
                }
                stopWaitingForSms();
                if (result == Activity.RESULT_OK) {
                    Log.i(TAG, "ONE_PRESS_SMS_RESULT=OK");
                    String name = target == null ? "האדם שבחרת" : target.name;
                    if (whatsappAlreadyOpen) {
                        Toast.makeText(QuickHelpActivity.this, "ה־SMS יצא ל־" + name + ". WhatsApp פתוח ומוכן לאותו אדם; אפשר ללחוץ שם על מצלמת הווידאו.", Toast.LENGTH_LONG).show();
                    } else {
                        Toast.makeText(QuickHelpActivity.this, "ה־SMS יצא ל־" + name + ".", Toast.LENGTH_LONG).show();
                    }
                    finish();
                } else if (whatsappAlreadyOpen) {
                    Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + result + ";WHATSAPP_PREFILLED=1");
                    Toast.makeText(QuickHelpActivity.this, "ה־SMS לא יצא. WhatsApp כבר פתוח עם ההודעה המוכנה; אפשר לעבור מיד לשיחת וידאו דרך סמל המצלמה.", Toast.LENGTH_LONG).show();
                    finish();
                } else {
                    Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + result);
                    showDirectSendFailed(target, message);
                }
            }
        };
        IntentFilter filter = new IntentFilter(action);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(sentReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            registerReceiver(sentReceiver, filter);
        }
    }

    private void startSendTimeout() {
        timeoutRunnable = () -> {
            if (!waitingForSms) return;
            AppConfig.SupportContact target = directTarget;
            String message = directMessage;
            boolean whatsappAlreadyOpen = whatsappOpenedForDirect;
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT");
            stopWaitingForSms();
            if (whatsappAlreadyOpen) {
                Toast.makeText(this, "אין עדיין אישור SMS. WhatsApp כבר פתוח עם ההודעה המוכנה; אפשר לעבור לשיחת וידאו דרך סמל המצלמה.", Toast.LENGTH_LONG).show();
                finish();
            } else {
                showSendUncertain(target, message);
            }
        };
        handler.postDelayed(timeoutRunnable, SEND_CONFIRM_TIMEOUT_MS);
    }

    private void stopWaitingForSms() {
        waitingForSms = false;
        whatsappOpenedForDirect = false;
        if (timeoutRunnable != null && handler != null) handler.removeCallbacks(timeoutRunnable);
        timeoutRunnable = null;
        directTarget = null;
        directMessage = null;
        currentSentAction = null;
        if (sentReceiver != null) {
            try { unregisterReceiver(sentReceiver); } catch (IllegalArgumentException ignored) { }
            sentReceiver = null;
        }
    }

    private boolean acknowledgeRecoveredOutcome(DispatchOutcomeStore.Snapshot outcome) {
        if (DispatchOutcomeStore.acknowledge(this, outcome.dispatchId)) return true;
        Log.w(TAG, "ONE_PRESS_SMS_OUTCOME_ACK=FAILED_OR_STALE");
        Toast.makeText(this, "מצב השליחה השתנה. האפליקציה לא תשלח שוב אוטומטית.", Toast.LENGTH_LONG).show();
        finish();
        return false;
    }

    private void restartAfterRecoveredOutcome(DispatchOutcomeStore.Snapshot outcome) {
        if (!acknowledgeRecoveredOutcome(outcome)) return;
        // Restart from onCreate instead of entering showQuickHelp directly. This guarantees
        // the existing RecentDispatchGuard is consulted before any new automatic one-tap
        // dispatch; a recovered uncertain result can never bypass the duplicate-send gate.
        dispatchStarted = false;
        recreate();
    }

    private void openMainAfterRecoveredOutcome(DispatchOutcomeStore.Snapshot outcome) {
        if (!acknowledgeRecoveredOutcome(outcome)) return;
        openMainRed();
    }

    private void closeAfterRecoveredOutcome(DispatchOutcomeStore.Snapshot outcome) {
        if (!acknowledgeRecoveredOutcome(outcome)) return;
        finish();
    }

    private void showRecoveredDispatchOutcome(DispatchOutcomeStore.Snapshot outcome) {
        dispatchStarted = false;
        if (outcome.state == DispatchOutcomeStore.STATE_SENT) {
            new AlertDialog.Builder(this)
                    .setTitle("עדכון מהשליחה האחרונה")
                    .setMessage("Android אישר שה־SMS האחרון יצא מהמכשיר. זה אינו אישור שההודעה נמסרה ליעד. לא נשלח SMS נוסף אוטומטית.")
                    .setPositiveButton("הבנתי", (d, w) -> closeAfterRecoveredOutcome(outcome))
                    .setNeutralButton("פתח רמזור", (d, w) -> openMainAfterRecoveredOutcome(outcome))
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        if (outcome.state == DispatchOutcomeStore.STATE_FAILED) {
            new AlertDialog.Builder(this)
                    .setTitle("ה־SMS האחרון לא נשלח")
                    .setMessage("Android אישר כשל בשליחת ה־SMS האחרונה. האפליקציה לא ניסתה לשלוח שוב אוטומטית. אפשר לבחור עכשיו פעולה חדשה במפורש.")
                    .setPositiveButton("בחר עזרה עכשיו", (d, w) -> restartAfterRecoveredOutcome(outcome))
                    .setNeutralButton("פתח רמזור", (d, w) -> openMainAfterRecoveredOutcome(outcome))
                    .setNegativeButton("סגור", (d, w) -> closeAfterRecoveredOutcome(outcome))
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        new AlertDialog.Builder(this)
                .setTitle("אין עדיין אישור לשליחה האחרונה")
                .setMessage("הייתה בקשת SMS קודמת, אבל לא התקבל אישור הצלחה או כשל. כדי למנוע הודעה כפולה, האפליקציה לא שולחת שוב אוטומטית. אפשר לבחור פעולה נוספת רק במפורש, דרך שער מניעת הכפילויות.")
                .setPositiveButton("בחר עזרה עכשיו", (d, w) -> restartAfterRecoveredOutcome(outcome))
                .setNeutralButton("פתח רמזור", (d, w) -> openMainAfterRecoveredOutcome(outcome))
                .setNegativeButton("סגור", (d, w) -> closeAfterRecoveredOutcome(outcome))
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showDirectSendFailed(AppConfig.SupportContact contact, String message) {
        // A platform sent-callback explicitly reported failure, so a new direct retry is
        // safe only if the retry guard was actually cleared on disk. If clear fails, keep
        // the guard and report that state truthfully; user-mediated fallbacks remain available.
        boolean guardCleared = RecentDispatchGuard.clear(this);
        dispatchStarted = false;
        if (guardCleared) {
            Log.i(TAG, "ONE_PRESS_RETRY_ARMED=CONFIRMED_FAILURE");
        } else {
            Log.w(TAG, "ONE_PRESS_RETRY_GUARD_CLEAR_FAILED=CONFIRMED_FAILURE");
        }
        if (contact == null) {
            showQuickHelp();
            return;
        }
        String exactMessage = message == null ? config.oneTapMessage : message;
        new AlertDialog.Builder(this)
                .setTitle("ה־SMS לא נשלח")
                .setMessage("הטלפון החזיר כשל בשליחה ל־" + contact.name + ". שום יעד אחר לא נבחר אוטומטית. ניסיון נוסף יתבצע רק אם תבחר/י בו במפורש.")
                .setPositiveButton("פתח WhatsApp מוכן", (d, w) -> {
                    if (openWhatsApp(contact.phone, exactMessage)) finish();
                    else showQuickHelp();
                })
                .setNeutralButton("פתח SMS מוכן", (d, w) -> {
                    if (openPreparedSms(contact.phone, exactMessage)) finish();
                    else showQuickHelp();
                })
                .setNegativeButton("חיוג", (d, w) -> {
                    openDialer(contact.phone);
                    finish();
                })
                .setOnCancelListener(d -> showQuickHelp())
                .show();
    }

    private void showSendUncertain(AppConfig.SupportContact contact, String message) {
        // Keep dispatchStarted=true and keep the process-death guard. The platform did not
        // confirm failure, so this Activity must not expose a second direct-SMS action.
        if (contact == null) {
            finish();
            return;
        }
        String exactMessage = message == null ? config.oneTapMessage : message;
        new AlertDialog.Builder(this)
                .setTitle("אין עדיין אישור שליחה")
                .setMessage("כדי לא ליצור SMS כפול, האפליקציה לא שולחת אותו שוב במצב הלא־ודאי הזה. אפשר לפתוח WhatsApp מוכן לאותו אדם או לחייג אליו.")
                .setPositiveButton("פתח WhatsApp מוכן", (d, w) -> {
                    if (openWhatsApp(contact.phone, exactMessage)) finish();
                    else showSendUncertain(contact, exactMessage);
                })
                .setNeutralButton("חיוג", (d, w) -> {
                    openDialer(contact.phone);
                    finish();
                })
                .setNegativeButton("סגור", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showRecentDispatchGuard(AppConfig.SupportContact contact) {
        long ageSeconds = Math.max(0L, RecentDispatchGuard.ageMs(this) / 1000L);
        new AlertDialog.Builder(this)
                .setTitle("SOS הופעל לפני רגע")
                .setMessage("לפני " + ageSeconds + " שניות כבר הופעלה פעולת SOS. כדי למנוע SMS כפול אחרי שחזור של Android, לא שולחים שוב אוטומטית. אם באמת צריך לשלוח שוב, אפשר לבחור זאת במפורש.")
                .setPositiveButton("שלח שוב במפורש", (d, w) -> {
                    // Do not create an unguarded gap. The deliberate resend goes directly
                    // through launchCombinedHelp(), which must persist a fresh guard before
                    // attempting direct SMS. If that persistence fails, direct SMS fails closed.
                    Log.i(TAG, "ONE_PRESS_EXPLICIT_RESEND_REQUESTED=1");
                    launchCombinedHelp(contact, config.oneTapMessage);
                })
                .setNeutralButton("פתח WhatsApp מוכן", (d, w) -> {
                    openWhatsApp(contact.phone, config.oneTapMessage);
                    finish();
                })
                .setNegativeButton("סגור", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private boolean openPreparedSms(String phone, String message) {
        String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(phone);
        if (canonicalPhone.isEmpty()) {
            Log.i(TAG, "ONE_PRESS_FALLBACK=INVALID_PHONE_FOR_SMS_COMPOSER");
            Toast.makeText(this, "מספר הטלפון אינו חד־משמעי לשליחת SMS.", Toast.LENGTH_LONG).show();
            return false;
        }
        Intent i = new Intent(Intent.ACTION_SENDTO);
        i.setData(Uri.parse("smsto:" + Uri.encode(canonicalPhone)));
        i.putExtra("sms_body", message);
        try {
            startActivity(i);
            Log.i(TAG, "ONE_PRESS_FALLBACK=SMS_COMPOSER");
            return true;
        } catch (ActivityNotFoundException e) {
            Log.i(TAG, "ONE_PRESS_FALLBACK=NO_SMS_COMPOSER");
            Toast.makeText(this, "לא נמצאה אפליקציית SMS. נפתחות חלופות עכשיו.", Toast.LENGTH_LONG).show();
            return false;
        }
    }

    private void showQuickHelp() {
        if (config.personalDataLoadFailed()) {
            showPrivateDataLocked();
            return;
        }

        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("מצב חירום")
                    .setMessage("עוד לא הוגדר אדם לכפתור האדום. הרמזור פונה רק לאנשים שבחרת בעצמך.")
                    .setPositiveButton("פתח את הרמזור", (d, w) -> openMainRed())
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        AppConfig.SupportContact selectedOneTap = explicitOneTapContact();
        if (selectedOneTap == null && redContacts.size() > 1) {
            showOtherRedContacts(redContacts);
            return;
        }

        AppConfig.SupportContact first = selectedOneTap != null ? selectedOneTap : redContacts.get(0);
        String targetNote = selectedOneTap == null
                ? " כדי להפוך זאת ללחיצה אחת מלאה, אפשר לבחור מראש יעד מדויק ב‘הגדרת SOS בלחיצה אחת’."
                : " יעד ה־SOS שלך הוא " + selectedOneTap.name + ".";

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("🔴 מצב חירום")
                .setMessage("פעולה אחת תנסה לשלוח SMS, ובמקביל להכין WhatsApp לאותו אדם. שליחת WhatsApp מתבצעת בתוך WhatsApp." + targetNote)
                .setPositiveButton("הפעל עזרה ל־" + first.name, (d, w) -> launchCombinedHelp(first, config.oneTapMessage))
                .setNeutralButton("חיוג", (d, w) -> {
                    openDialer(first.phone);
                    finish();
                })
                .setNegativeButton(redContacts.size() > 1 ? "אדם אחר" : "חזרה", (d, w) -> {
                    if (redContacts.size() > 1) showOtherRedContacts(redContacts);
                    else openMainRed();
                })
                .create();
        dialog.setOnCancelListener(d -> finish());
        dialog.show();
    }

    private void showPrivateDataLocked() {
        new AlertDialog.Builder(this)
                .setTitle("ה־SOS הפרטי נעול להגנה")
                .setMessage("לא ניתן לקרוא כרגע את המעגל הפרטי המוצפן, ולכן האפליקציה לא שולחת SOS ולא בוחרת אדם אחר במקומך. פתח את האפליקציה כדי לנסות שוב או לבצע איפוס מאובטח במפורש. קווי סיוע ושירותי החירום נשארים באזור הנפרד באפליקציה.")
                .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                    startActivity(new Intent(this, MainActivity.class));
                    finish();
                })
                .setNegativeButton("ביטול", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showOtherRedContacts(List<AppConfig.SupportContact> contacts) {
        String[] labels = new String[contacts.size()];
        for (int i = 0; i < contacts.size(); i++) labels[i] = contacts.get(i).name + " · " + contacts.get(i).role;

        new AlertDialog.Builder(this)
                .setTitle("מי מהאנשים של 🔴?")
                .setItems(labels, (d, which) -> showContactActions(contacts.get(which)))
                .setNeutralButton("פתח רמזור", (d, w) -> openMainRed())
                .setNegativeButton("חזרה", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showContactActions(AppConfig.SupportContact c) {
        new AlertDialog.Builder(this)
                .setTitle(c.name)
                .setItems(new String[]{
                        "הפעל עזרה — SMS + WhatsApp מוכן",
                        "💬 קשר עכשיו · צ׳אט · וידאו · שיחה"
                }, (d, which) -> {
                    if (which == 0) {
                        launchCombinedHelp(c, config.oneTapMessage);
                    } else {
                        showQuickLiveConnectOptions(c);
                    }
                })
                .setNeutralButton("פתח רמזור", (d, w) -> openMainRed())
                .setNegativeButton("חזרה", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showQuickLiveConnectOptions(AppConfig.SupportContact contact) {
        String videoLabel = contact.whatsappVideoCallLink.isEmpty()
                ? "🎥 וידאו WhatsApp · פתח לצ׳אט"
                : "🎥 וידאו WhatsApp · קישור שיחה";

        new AlertDialog.Builder(this)
                .setTitle("קשר עכשיו · " + contact.name)
                .setMessage("בחר דרך אחת להתחבר עכשיו. הרמזור נשאר נקי — הפעולות החיות נמצאות כאן.")
                .setItems(new String[]{
                        "💬 צ׳אט WhatsApp",
                        videoLabel,
                        "☎ שיחה"
                }, (d, which) -> {
                    if (which == 0) {
                        openWhatsApp(contact.phone, config.oneTapMessage);
                        finish();
                    } else if (which == 1) {
                        openWhatsAppVideoHandoff(contact);
                        finish();
                    } else {
                        openDialer(contact.phone);
                        finish();
                    }
                })
                .setNegativeButton("חזרה", (d, w) -> showContactActions(contact))
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void openMainRed() {
        startActivity(new Intent(this, MainActivity.class).setAction(MainActivity.ACTION_RED));
        finish();
    }

    private void openWhatsAppVideoHandoff(AppConfig.SupportContact contact) {
        if (contact == null) {
            Toast.makeText(this, "לא נבחר אדם לשיחת וידאו.", Toast.LENGTH_LONG).show();
            Log.i(TAG, "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=NO_TARGET");
            return;
        }

        String callLink = WhatsAppVideoCallLink.canonicalize(contact.whatsappVideoCallLink);
        if (!callLink.isEmpty() && openInstalledWhatsAppUri(Uri.parse(callLink))) {
            Log.i(TAG, "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=CALL_LINK_READY");
            Toast.makeText(
                    this,
                    "קישור הווידאו של " + contact.name + " נפתח ב־WhatsApp. לחץ/י Join כדי להתחבר.",
                    Toast.LENGTH_LONG).show();
            return;
        }

        if (openWhatsApp(contact.phone, WHATSAPP_VIDEO_PROMPT)) {
            Log.i(TAG, "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=CHAT_READY");
            Toast.makeText(
                    this,
                    "WhatsApp נפתח ל־" + contact.name + ". כדי להתחיל וידאו, לחץ/י שם על סמל המצלמה.",
                    Toast.LENGTH_LONG).show();
            return;
        }
        Log.i(TAG, "ONE_PRESS_WHATSAPP_VIDEO_HANDOFF=UNAVAILABLE");
    }

    private Uri buildWhatsAppUri(String phone, String message) {
        String normalized = PhoneTargetCanonicalizer.whatsAppDigits(phone);
        if (normalized.isEmpty()) {
            Toast.makeText(this, "מספר הטלפון אינו חד־משמעי ל־WhatsApp.", Toast.LENGTH_LONG).show();
            Log.i(TAG, "ONE_PRESS_WHATSAPP_PREFILLED=INVALID_PHONE");
            return null;
        }
        return Uri.parse("https://wa.me/" + normalized + "?text=" + Uri.encode(message));
    }

    private boolean openInstalledWhatsApp(String phone, String message) {
        Uri uri = buildWhatsAppUri(phone, message);
        return uri != null && openInstalledWhatsAppUri(uri);
    }

    private boolean openInstalledWhatsAppUri(Uri uri) {
        Intent direct = new Intent(Intent.ACTION_VIEW, uri);
        direct.setPackage("com.whatsapp");
        try {
            startActivity(direct);
            Log.i(TAG, "ONE_PRESS_WHATSAPP_PREFILLED=STANDARD");
            return true;
        } catch (ActivityNotFoundException ignored) { }

        Intent business = new Intent(Intent.ACTION_VIEW, uri);
        business.setPackage("com.whatsapp.w4b");
        try {
            startActivity(business);
            Log.i(TAG, "ONE_PRESS_WHATSAPP_PREFILLED=BUSINESS");
            return true;
        } catch (ActivityNotFoundException ignored) { }

        Log.i(TAG, "ONE_PRESS_WHATSAPP_APP=UNAVAILABLE");
        return false;
    }

    private boolean openWhatsApp(String phone, String message) {
        Uri uri = buildWhatsAppUri(phone, message);
        if (uri == null) return false;
        if (openInstalledWhatsAppUri(uri)) return true;

        // Generic browser/handler fallback is deliberately user-mediated only. It is
        // not counted as an installed WhatsApp handoff in the automatic one-press path.
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
            Log.i(TAG, "ONE_PRESS_WHATSAPP_PREFILLED=BROWSER_OR_HANDLER");
            return true;
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "WhatsApp אינו זמין במכשיר.", Toast.LENGTH_LONG).show();
            Log.i(TAG, "ONE_PRESS_WHATSAPP_PREFILLED=UNAVAILABLE");
            return false;
        }
    }

    private void openDialer(String phone) {
        String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(phone);
        if (canonicalPhone.isEmpty()) {
            Toast.makeText(this, "מספר הטלפון אינו חד־משמעי לחיוג.", Toast.LENGTH_LONG).show();
            return;
        }
        try { startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(canonicalPhone)))); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "לא נמצאה אפליקציית חיוג.", Toast.LENGTH_LONG).show(); }
    }

    @Override
    protected void onDestroy() {
        stopWaitingForSms();
        super.onDestroy();
    }
}
