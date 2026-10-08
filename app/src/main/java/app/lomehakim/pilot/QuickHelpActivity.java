package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.widget.Toast;

import java.util.List;

public class QuickHelpActivity extends Activity {
    private static final String TAG = "LoMehakimSOS";

    private AppConfig config;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);

        // The community pilot never sends privileged/direct SMS, even on upgraded devices
        // where an older build held direct-SMS permission. Keep the exact user-selected RED
        // target and open the system SMS composer for an explicit human send action.
        AppConfig.SupportContact oneTap = explicitOneTapContact();
        if (oneTap != null && openPreparedSms(oneTap)) {
            finish();
            return;
        }
        showQuickHelp();
    }

    private AppConfig.SupportContact explicitOneTapContact() {
        if (config.oneTapContactId == null || config.oneTapContactId.trim().isEmpty()) return null;
        AppConfig.SupportContact selected = config.contactById(config.oneTapContactId);
        return selected != null && selected.red ? selected : null;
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

}
