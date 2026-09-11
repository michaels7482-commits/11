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
import android.view.Gravity;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;
import java.util.UUID;

public class QuickHelpActivity extends Activity {
    private static final String ACTION_SMS_SENT_PREFIX = "app.lomehakim.pilot.SOS_SMS_SENT.";
    private static final long SEND_CONFIRMATION_TIMEOUT_MS = 20000L;
    private AppConfig config;
    private BroadcastReceiver sentReceiver;
    private boolean awaitingSmsResult = false;
    private final Handler handler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);

        // Direct one-tap SOS is intentionally stricter than the normal RED flow:
        // it sends only to the exact contact explicitly selected during calm-time setup.
        // It never silently substitutes another RED contact.
        AppConfig.SupportContact oneTap = explicitOneTapContact();
        if (config.oneTapSmsEnabled
                && oneTap != null
                && checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            sendOneTapSms(oneTap);
            return;
        }
        showQuickHelp();
    }

    private AppConfig.SupportContact explicitOneTapContact() {
        if (config.oneTapContactId == null || config.oneTapContactId.trim().isEmpty()) return null;
        AppConfig.SupportContact selected = config.contactById(config.oneTapContactId);
        return selected != null && selected.red ? selected : null;
    }

    private void sendOneTapSms(AppConfig.SupportContact contact) {
        String message = config.oneTapMessage;
        showSendingState(contact.name);
        try {
            SmsManager base = getSystemService(SmsManager.class);
            if (base == null) throw new IllegalStateException("SMS service unavailable");

            int subId = SmsManager.getDefaultSmsSubscriptionId();
            if (subId == SubscriptionManager.INVALID_SUBSCRIPTION_ID) {
                throw new IllegalStateException("No default SMS subscription");
            }
            SmsManager sms = Build.VERSION.SDK_INT >= 31
                    ? base.createForSubscriptionId(subId)
                    : SmsManager.getSmsManagerForSubscriptionId(subId);

            List<String> parts = sms.divideMessage(message);
            if (parts.size() != 1) throw new IllegalStateException("SOS message unexpectedly requires multipart SMS");

            // A per-send random action makes the result callback difficult for another app to spoof
            // on older Android releases where dynamic receiver export flags are unavailable.
            String sentAction = ACTION_SMS_SENT_PREFIX + UUID.randomUUID();
            registerSmsResultReceiver(contact, sentAction);
            Intent sent = new Intent(sentAction).setPackage(getPackageName());
            PendingIntent sentIntent = PendingIntent.getBroadcast(
                    this,
                    sentAction.hashCode(),
                    sent,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_ONE_SHOT | PendingIntent.FLAG_IMMUTABLE);

            awaitingSmsResult = true;
            sms.sendTextMessage(contact.phone, null, message, sentIntent, null);
            handler.postDelayed(() -> {
                if (!awaitingSmsResult) return;
                awaitingSmsResult = false;
                unregisterSmsReceiverSafely();
                Toast.makeText(this, "לא התקבל אישור שליחה. נפתחות חלופות עכשיו.", Toast.LENGTH_LONG).show();
                showQuickHelp();
            }, SEND_CONFIRMATION_TIMEOUT_MS);
        } catch (Exception e) {
            awaitingSmsResult = false;
            unregisterSmsReceiverSafely();
            Toast.makeText(this, "ה־SMS לא נשלח. נפתחות חלופות עכשיו.", Toast.LENGTH_LONG).show();
            showQuickHelp();
        }
    }

    @SuppressLint("UnspecifiedRegisterReceiverFlag")
    private void registerSmsResultReceiver(AppConfig.SupportContact contact, String expectedAction) {
        sentReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                if (!expectedAction.equals(intent.getAction()) || !awaitingSmsResult) return;
                awaitingSmsResult = false;
                handler.removeCallbacksAndMessages(null);
                unregisterSmsReceiverSafely();
                if (getResultCode() == Activity.RESULT_OK) {
                    Toast.makeText(QuickHelpActivity.this,
                            "הטלפון אישר שה־SOS יצא לשליחה ל־" + contact.name,
                            Toast.LENGTH_LONG).show();
                    finish();
                } else {
                    Toast.makeText(QuickHelpActivity.this, "ה־SMS לא נשלח. נפתחות חלופות עכשיו.", Toast.LENGTH_LONG).show();
                    showQuickHelp();
                }
            }
        };
        IntentFilter filter = new IntentFilter(expectedAction);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(sentReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            // Android 12L and older do not expose the receiver-export flag overload used on API 33+.
            // The callback action is random per send and the PendingIntent is package-scoped + one-shot.
            registerReceiver(sentReceiver, filter);
        }
    }

    private void unregisterSmsReceiverSafely() {
        if (sentReceiver == null) return;
        try { unregisterReceiver(sentReceiver); } catch (Exception ignored) { }
        sentReceiver = null;
    }

    private void showSendingState(String name) {
        TextView t = new TextView(this);
        t.setText("SOS\nשולח הודעה ל־" + name + "…");
        t.setTextSize(24);
        t.setGravity(Gravity.CENTER);
        t.setPadding(32, 48, 32, 48);
        t.setContentDescription("שולח עכשיו הודעת SOS לאדם שבחרת מראש");
        setContentView(t);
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
        String extra;
        if (config.oneTapSmsEnabled && explicitOneTapContact() == null) {
            extra = " יעד ה־SOS שנבחר בעבר כבר לא פעיל באדום, לכן לא נשלחה הודעה אוטומטית. בחר יעד מחדש בזמן רגוע.";
        } else if (config.oneTapSmsEnabled) {
            extra = " מצב SOS בלחיצה אחת אינו זמין כרגע, לכן מוצגות חלופות.";
        } else {
            extra = " אפשר להפעיל SOS בלחיצה אחת מראש בעת הוספת הווידג׳ט.";
        }

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("🔴 צריך עזרה עכשיו")
                .setMessage("הכפתור הזה פונה רק לאנשים שהגדרת לאדום. שום גוף רשמי לא מקבל את הלחיצה." + extra)
                .setPositiveButton("WhatsApp ל־" + first.name, (d, w) -> {
                    openWhatsApp(first.phone, "🔴 צריך עזרה עכשיו\n" + config.redMessage);
                    finish();
                })
                .setNeutralButton(redContacts.size() > 1 ? "אדם אחר מהאדום" : "פתח רמזור", (d, w) -> {
                    if (redContacts.size() > 1) showOtherRedContacts(redContacts);
                    else openMainRed();
                })
                .setNegativeButton("ביטול", (d, w) -> finish())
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
                .setItems(new String[]{"WhatsApp — הודעה מוכנה", "חיוג"}, (d, which) -> {
                    if (which == 0) openWhatsApp(c.phone, "🔴 צריך עזרה עכשיו\n" + config.redMessage);
                    else openDialer(c.phone);
                    finish();
                })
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
        handler.removeCallbacksAndMessages(null);
        unregisterSmsReceiverSafely();
        super.onDestroy();
    }
}
