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
    private static final long SEND_CONFIRM_TIMEOUT_MS = 15000L;
    private static final long DUPLICATE_GUARD_MS = 10 * 60_000L;

    private AppConfig config;
    private BroadcastReceiver sentReceiver;
    private Handler handler;
    private Runnable timeoutRunnable;
    private boolean waitingForSms;
    private AppConfig.SupportContact directTarget;
    private String currentSentAction;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);
        handler = new Handler(Looper.getMainLooper());

        // One-press SOS is allowed only for the exact private RED contact selected while calm.
        // If SEND_SMS was not granted, there is no SIM/default SMS subscription, or sending
        // fails, we degrade to a prepared composer/private alternatives. We never infer a new
        // recipient and never route a private SOS to an official service.
        // An external widget or shortcut can launch this Activity accidentally. Never
        // dispatch an SMS, or open a preaddressed composer, just because it was launched.
        // Requiring a fresh tap also prevents process recreation from replaying an alert.
        AppConfig.SupportContact oneTap = explicitOneTapContact();
        if (oneTap == null) {
            showQuickHelp();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("🔴 עזרה דחופה / חירום")
                .setMessage("לשלוח SMS לאדם שהגדרת, " + oneTap.name + "? הפעולה עלולה לחייב בתשלום SMS. אפשר לבטל עכשיו. לאחר שליחה, ביטול לא ימחק את ההודעה.")
                .setPositiveButton("אישור ושליחת SMS", (dialog, which) -> {
                    if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED
                            && attemptDirectSms(oneTap)) return;
                    Log.i(TAG, "ONE_PRESS_DIRECT_UNAVAILABLE_OR_FAILED");
                    showQuickHelp();
                })
                .setNegativeButton("ביטול", (dialog, which) -> finish())
                .setOnCancelListener(dialog -> finish())
                .show();
    }

    private AppConfig.SupportContact explicitOneTapContact() {
        if (config.oneTapContactId == null || config.oneTapContactId.trim().isEmpty()) return null;
        AppConfig.SupportContact selected = config.contactById(config.oneTapContactId);
        return selected != null && selected.red ? selected : null;
    }

    private boolean attemptDirectSms(AppConfig.SupportContact contact) {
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

        // Commit a non-personal attempt marker before asking Android to send. A recreated
        // Activity or a second tap cannot start another direct SMS while the outcome may
        // still be uncertain. Failure to persist the marker fails closed.
        if (!reserveDirectAttempt()) {
            Toast.makeText(this, "ייתכן ש־SOS כבר הופעל לאחרונה. לא נשלח שוב אוטומטית; בדוק/י את מצב ההודעה או התקשר/י.", Toast.LENGTH_LONG).show();
            return false;
        }

        // The per-attempt action is deliberately unguessable. On Android 13+ the dynamic
        // receiver is also explicitly NOT_EXPORTED. On API 26-32, the random action plus the
        // package-scoped immutable PendingIntent prevents a stable public broadcast target.
        currentSentAction = ACTION_SMS_SENT_BASE + "." + UUID.randomUUID();
        registerSentReceiver(currentSentAction);
        directTarget = contact;
        waitingForSms = true;

        Intent sent = new Intent(currentSentAction).setPackage(getPackageName());
        PendingIntent sentIntent = PendingIntent.getBroadcast(
                this,
                (int) (System.currentTimeMillis() & 0x7fffffff),
                sent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        try {
            SmsManager manager = SmsManager.getSmsManagerForSubscriptionId(subscriptionId);
            // Keep the direct alert to the single short organization-approved oneTapMessage.
            // This avoids needlessly turning the distress alert into a multipart SMS.
            manager.sendTextMessage(contact.phone, null, config.oneTapMessage, sentIntent, null);
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_REQUESTED");
            Toast.makeText(this, "שולח SOS ל־" + contact.name + "…", Toast.LENGTH_SHORT).show();
            startSendTimeout();
            return true;
        } catch (SecurityException | IllegalArgumentException | UnsupportedOperationException e) {
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_ERROR=" + e.getClass().getSimpleName());
            stopWaitingForSms();
            return false;
        } catch (RuntimeException e) {
            Log.i(TAG, "ONE_PRESS_SMS_DISPATCH_ERROR=RuntimeException");
            stopWaitingForSms();
            return false;
        }
    }

    private boolean reserveDirectAttempt() {
        android.content.SharedPreferences prefs = getSharedPreferences("sos_attempt_guard", MODE_PRIVATE);
        long now = System.currentTimeMillis();
        long previous = prefs.getLong("last_attempt_ms", 0L);
        if (previous > 0L && (now < previous || now - previous < DUPLICATE_GUARD_MS)) return false;
        return prefs.edit().putLong("last_attempt_ms", now).commit();
    }

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private void registerSentReceiver(String action) {
        if (sentReceiver != null) return;
        sentReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                if (!waitingForSms) return;
                if (intent == null || currentSentAction == null || !currentSentAction.equals(intent.getAction())) return;

                int result = getResultCode();
                AppConfig.SupportContact target = directTarget;
                stopWaitingForSms();
                if (result == Activity.RESULT_OK) {
                    // No personal data is written to logs; this marker exists so automated QA can
                    // distinguish a completed direct-send callback from a crash or silent exit.
                    Log.i(TAG, "ONE_PRESS_SMS_RESULT=OK");
                    String name = target == null ? "האדם שבחרת" : target.name;
                    Toast.makeText(QuickHelpActivity.this, "הטלפון אישר שליחה ל־" + name + ". אין אישור מסירה או מענה מאדם.", Toast.LENGTH_LONG).show();
                    finish();
                } else {
                    Log.i(TAG, "ONE_PRESS_SMS_RESULT=FAILED_CODE_" + result);
                    showDirectSendFailed(target);
                }
            }
        };
        IntentFilter filter = new IntentFilter(action);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(sentReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            // API 26–32 do not provide the export-flag overload. The action is randomized for
            // every send attempt and the immutable PendingIntent is package-scoped.
            registerReceiver(sentReceiver, filter);
        }
    }

    private void startSendTimeout() {
        timeoutRunnable = () -> {
            if (!waitingForSms) return;
            AppConfig.SupportContact target = directTarget;
            Log.i(TAG, "ONE_PRESS_SMS_RESULT=UNCERTAIN_TIMEOUT");
            stopWaitingForSms();
            showSendUncertain(target);
        };
        handler.postDelayed(timeoutRunnable, SEND_CONFIRM_TIMEOUT_MS);
    }

    private void stopWaitingForSms() {
        waitingForSms = false;
        if (timeoutRunnable != null && handler != null) handler.removeCallbacks(timeoutRunnable);
        timeoutRunnable = null;
        directTarget = null;
        currentSentAction = null;
        if (sentReceiver != null) {
            try { unregisterReceiver(sentReceiver); } catch (IllegalArgumentException ignored) { }
            sentReceiver = null;
        }
    }

    private void showDirectSendFailed(AppConfig.SupportContact contact) {
        if (contact == null) {
            showQuickHelp();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("ה־SMS לא נשלח")
                .setMessage("הטלפון החזיר כשל בשליחה ל־" + contact.name + ". שום יעד אחר לא נבחר אוטומטית.")
                .setPositiveButton("פתח SMS מוכן", (d, w) -> {
                    if (openPreparedSms(contact)) finish();
                    else showQuickHelp();
                })
                .setNeutralButton("חיוג", (d, w) -> {
                    openDialer(contact.phone);
                    finish();
                })
                .setNegativeButton("אפשרויות נוספות", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> showQuickHelp())
                .show();
    }

    private void showSendUncertain(AppConfig.SupportContact contact) {
        if (contact == null) {
            showQuickHelp();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("אין עדיין אישור שליחה")
                .setMessage("כדי לא ליצור הודעה כפולה, האפליקציה לא שולחת שוב אוטומטית. אפשר לעבור עכשיו לחיוג או ל־WhatsApp ל־" + contact.name + ".")
                .setPositiveButton("חיוג", (d, w) -> {
                    openDialer(contact.phone);
                    finish();
                })
                .setNeutralButton("WhatsApp", (d, w) -> {
                    openWhatsApp(contact.phone, config.oneTapMessage);
                    finish();
                })
                .setNegativeButton("אפשרויות נוספות", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> showQuickHelp())
                .show();
    }

    private boolean openPreparedSms(AppConfig.SupportContact contact) {
        Intent i = new Intent(Intent.ACTION_SENDTO);
        i.setData(Uri.parse("smsto:" + Uri.encode(contact.phone)));
        i.putExtra("sms_body", config.oneTapMessage);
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
        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("צריך עזרה עכשיו")
                    .setMessage("עוד לא הוגדר אדם לכפתור האדום. הרמזור פונה רק לאנשים שבחרת בעצמך.")
                    .setPositiveButton("פתח את הרמזור", (d, w) -> openMainRed())
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        AppConfig.SupportContact first = redContacts.get(0);
        String targetNote = explicitOneTapContact() == null
                ? " אפשר להגדיר מראש יעד SOS בלחיצה אחת בווידג׳ט."
                : " יעד ה־SOS שלך הוא " + explicitOneTapContact().name + ".";

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("🔴 צריך עזרה עכשיו")
                .setMessage("המסך הזה פונה רק לאנשים שהגדרת לאדום. שום גוף רשמי לא מקבל את הלחיצה." + targetNote)
                .setPositiveButton("SMS מוכן ל־" + first.name, (d, w) -> {
                    if (openPreparedSms(first)) finish();
                    else showQuickHelp();
                })
                .setNeutralButton("WhatsApp ל־" + first.name, (d, w) -> {
                    openWhatsApp(first.phone, config.redMessage);
                    finish();
                })
                .setNegativeButton(redContacts.size() > 1 ? "אדם אחר / חיוג" : "חיוג / רמזור", (d, w) -> {
                    if (redContacts.size() > 1) showOtherRedContacts(redContacts);
                    else showContactActions(first);
                })
                .create();
        dialog.setOnCancelListener(d -> finish());
        dialog.show();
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
                .setItems(new String[]{"SMS — הודעה מוכנה", "WhatsApp — הודעה מוכנה", "חיוג"}, (d, which) -> {
                    if (which == 0) {
                        if (!openPreparedSms(c)) showQuickHelp();
                        else finish();
                    } else if (which == 1) {
                        openWhatsApp(c.phone, config.redMessage);
                        finish();
                    } else {
                        openDialer(c.phone);
                        finish();
                    }
                })
                .setNeutralButton("פתח רמזור", (d, w) -> openMainRed())
                .setNegativeButton("חזרה", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void openMainRed() {
        startActivity(new Intent(this, MainActivity.class).setAction(MainActivity.ACTION_RED));
        finish();
    }

    private void openWhatsApp(String phone, String message) {
        String normalized = normalizeForWhatsApp(phone);
        if (normalized.isEmpty()) {
            Toast.makeText(this, "מספר הטלפון אינו תקין ל־WhatsApp.", Toast.LENGTH_LONG).show();
            return;
        }
        Uri uri = Uri.parse("https://wa.me/" + normalized + "?text=" + Uri.encode(message));
        Intent direct = new Intent(Intent.ACTION_VIEW, uri);
        direct.setPackage("com.whatsapp");
        try { startActivity(direct); return; } catch (ActivityNotFoundException ignored) { }

        Intent business = new Intent(Intent.ACTION_VIEW, uri);
        business.setPackage("com.whatsapp.w4b");
        try { startActivity(business); return; } catch (ActivityNotFoundException ignored) { }

        try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "WhatsApp אינו זמין במכשיר.", Toast.LENGTH_LONG).show(); }
    }

    private void openDialer(String phone) {
        try { startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(phone)))); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "לא נמצאה אפליקציית חיוג.", Toast.LENGTH_LONG).show(); }
    }

    private String normalizeForWhatsApp(String phone) {
        String d = phone == null ? "" : phone.replaceAll("[^0-9]", "");
        if (d.startsWith("00")) d = d.substring(2);
        if (d.startsWith("0") && d.length() >= 9) d = "972" + d.substring(1);
        return d;
    }

    @Override
    protected void onDestroy() {
        stopWaitingForSms();
        super.onDestroy();
    }
}
