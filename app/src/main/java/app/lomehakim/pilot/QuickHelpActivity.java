package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

public class QuickHelpActivity extends Activity {
    private static final String HALUM_PHONE = "02-6466466";
    private static final String HALUM_WA = "97226466466";
    private static final String NEFESH_EHAT_PHONE = "*8944";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        showQuickHelp();
    }

    private void showQuickHelp() {
        Contact primary = loadPrimaryContact();
        AlertDialog.Builder builder = new AlertDialog.Builder(this)
                .setTitle("עזרה עכשיו")
                .setMessage(primary == null
                        ? "עדיין לא הוגדר איש קשר ראשי. אפשר לפתוח את האפליקציה ולהגדיר מעגל תמיכה, או לפנות מיד לקו סיוע."
                        : "אפשר להגיע עכשיו לאיש הקשר הראשי או לקו סיוע. שום הודעה או שיחה לא נשלחת בלי פעולה נוספת שלך.")
                .setNegativeButton("ביטול", (d, w) -> finish());

        if (primary != null) {
            builder.setPositiveButton("WhatsApp ל־" + primary.name, (d, w) -> {
                openWhatsApp(primary.phone, redMessage());
                finish();
            });
            builder.setNeutralButton("חייג ל־" + primary.name, (d, w) -> {
                openDialer(primary.phone);
                finish();
            });
        } else {
            builder.setPositiveButton("פתח את האפליקציה", (d, w) -> {
                startActivity(new Intent(this, MainActivity.class));
                finish();
            });
            builder.setNeutralButton("הלומבולנס 24/7", (d, w) -> {
                openDialer(HALUM_PHONE);
                finish();
            });
        }

        AlertDialog first = builder.create();
        first.setOnCancelListener(d -> finish());
        first.setOnDismissListener(d -> {
            if (!isFinishing()) finish();
        });
        first.show();

        if (primary != null) {
            first.setButton(AlertDialog.BUTTON_NEGATIVE, "עוד אפשרויות", (d, which) -> showMoreOptions());
        }
    }

    private void showMoreOptions() {
        new AlertDialog.Builder(this)
                .setTitle("עוד אפשרויות עזרה")
                .setItems(new String[]{
                        "הלומבולנס 24/7 — " + HALUM_PHONE,
                        "קו נפש אחת 24/7 — " + NEFESH_EHAT_PHONE,
                        "WhatsApp להלומבולנס",
                        "פתח את האפליקציה המלאה"
                }, (d, which) -> {
                    if (which == 0) openDialer(HALUM_PHONE);
                    else if (which == 1) openDialer(NEFESH_EHAT_PHONE);
                    else if (which == 2) openWhatsApp(HALUM_WA, "שלום, אני מבקש/ת לדבר עם קו העמיתים של הלומבולנס.");
                    else startActivity(new Intent(this, MainActivity.class));
                    finish();
                })
                .setNegativeButton("חזרה", (d, w) -> showQuickHelp())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private Contact loadPrimaryContact() {
        try {
            SecureStore store = new SecureStore(this);
            JSONArray array = new JSONArray(store.load());
            if (array.length() == 0) return null;
            JSONObject o = array.optJSONObject(0);
            if (o == null) return null;
            String phone = o.optString("phone", "").trim();
            if (phone.isEmpty()) return null;
            return new Contact(o.optString("name", "איש קשר").trim(), phone);
        } catch (Exception ignored) {
            return null;
        }
    }

    private String redMessage() {
        return "🔴 צריך עזרה עכשיו\nאני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו.";
    }

    private void openWhatsApp(String phone, String message) {
        String normalized = normalizeForWhatsApp(phone);
        if (normalized.isEmpty()) {
            Toast.makeText(this, "מספר הטלפון אינו תקין.", Toast.LENGTH_LONG).show();
            return;
        }
        Uri uri = Uri.parse("https://wa.me/" + normalized + "?text=" + Uri.encode(message));
        Intent direct = new Intent(Intent.ACTION_VIEW, uri);
        direct.setPackage("com.whatsapp");
        try {
            startActivity(direct);
            return;
        } catch (ActivityNotFoundException ignored) { }

        Intent business = new Intent(Intent.ACTION_VIEW, uri);
        business.setPackage("com.whatsapp.w4b");
        try {
            startActivity(business);
            return;
        } catch (ActivityNotFoundException ignored) { }

        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "WhatsApp אינו זמין במכשיר.", Toast.LENGTH_LONG).show();
        }
    }

    private void openDialer(String phone) {
        try {
            startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(phone))));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציית חיוג.", Toast.LENGTH_LONG).show();
        }
    }

    private String normalizeForWhatsApp(String phone) {
        String digits = phone == null ? "" : phone.replaceAll("[^0-9]", "");
        if (digits.startsWith("00")) digits = digits.substring(2);
        if (digits.startsWith("0") && digits.length() >= 9) digits = "972" + digits.substring(1);
        return digits;
    }

    private static class Contact {
        final String name;
        final String phone;
        Contact(String name, String phone) {
            this.name = (name == null || name.isEmpty()) ? "איש קשר" : name;
            this.phone = phone;
        }
    }
}
