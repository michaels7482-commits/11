package app.lomehakim.pilot;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.telephony.SmsManager;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

public class QuickHelpActivity extends Activity {
    private AppConfig config;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);

        AppConfig.SupportContact oneTap = config.oneTapContact();
        if (config.oneTapSmsEnabled
                && oneTap != null
                && checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            sendOneTapSms(oneTap);
            return;
        }
        showQuickHelp();
    }

    private void sendOneTapSms(AppConfig.SupportContact contact) {
        String message = "🔴 צריך עזרה עכשיו\n" + config.redMessage;
        try {
            SmsManager sms = getSystemService(SmsManager.class);
            if (sms == null) throw new IllegalStateException("SMS service unavailable");
            ArrayList<String> parts = sms.divideMessage(message);
            if (parts.size() <= 1) {
                sms.sendTextMessage(contact.phone, null, message, null, null);
            } else {
                sms.sendMultipartTextMessage(contact.phone, null, parts, null, null);
            }
            Toast.makeText(this, "SOS נשלח ב־SMS ל־" + contact.name, Toast.LENGTH_LONG).show();
            finish();
        } catch (Exception e) {
            Toast.makeText(this, "ה־SMS לא נשלח. נפתחות חלופות עכשיו.", Toast.LENGTH_LONG).show();
            showQuickHelp();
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
        String extra = config.oneTapSmsEnabled
                ? " מצב SOS בלחיצה אחת אינו זמין כרגע, לכן מוצגות חלופות."
                : " אפשר להפעיל SOS בלחיצה אחת מראש בעת הוספת הווידג׳ט.";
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
}
