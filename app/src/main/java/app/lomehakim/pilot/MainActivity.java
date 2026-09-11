package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.ContactsContract;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

public class MainActivity extends Activity {
    private static final int REQUEST_PICK_CONTACT = 7001;
    private static final int MAX_CONTACTS = 5;
    private static final String HALUM_PHONE = "02-6466466";
    private static final String HALUM_WA = "97226466466";

    private final List<Contact> contacts = new ArrayList<>();
    private SecureStore secureStore;
    private LinearLayout root;
    private int bgColor;
    private int cardColor;
    private int textColor;
    private int subTextColor;

    enum Level {
        GREEN("🟢", "משהו מתחיל לעלות", "אני רוצה קשר. לא צריך לפתור או לתחקר — רק להיות איתי. אם אפשר, צור/י איתי קשר.", Color.rgb(47,166,106)),
        YELLOW("🟡", "קשה לי עכשיו", "אני צריך/ה קשר בהקדם. ייתכן שיהיה לי קשה להסביר או לדבר. בבקשה צור/י איתי קשר כשאת/ה רואה את ההודעה.", Color.rgb(240,180,41)),
        RED("🔴", "צריך עזרה עכשיו", "אני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו.", Color.rgb(214,75,75));

        final String symbol;
        final String title;
        final String message;
        final int color;
        Level(String symbol, String title, String message, int color) {
            this.symbol = symbol;
            this.title = title;
            this.message = message;
            this.color = color;
        }
    }

    static class Contact {
        final String name;
        final String phone;
        Contact(String name, String phone) {
            this.name = name == null || name.trim().isEmpty() ? "איש קשר" : name.trim();
            this.phone = phone == null ? "" : phone.trim();
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().setStatusBarColor(Color.rgb(14,65,108));
        secureStore = new SecureStore(this);
        configureColors();
        loadContacts();
        buildScreen();
        if (contacts.isEmpty()) {
            root.postDelayed(this::showFirstSetup, 450);
        }
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bgColor = dark ? Color.rgb(18,23,28) : Color.rgb(239,247,249);
        cardColor = dark ? Color.rgb(31,39,47) : Color.WHITE;
        textColor = dark ? Color.rgb(241,246,248) : Color.rgb(20,46,65);
        subTextColor = dark ? Color.rgb(186,201,209) : Color.rgb(82,112,126);
    }

    private void buildScreen() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(28), dp(20), dp(28));
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(root, new ScrollView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView eyebrow = text("פיילוט קהילתי • פרטי המגע נשמרים במכשיר בלבד", 12, subTextColor, Typeface.BOLD);
        root.addView(eyebrow);

        TextView title = text("לא מחכים לקצה", 34, Color.rgb(14,65,108), Typeface.BOLD);
        title.setPadding(0, dp(4), 0, 0);
        root.addView(title);

        TextView subtitle = text("כשקשה להסביר — בוחרים רמה, אדם, ודרך ליצור קשר.", 16, subTextColor, Typeface.NORMAL);
        subtitle.setPadding(0, dp(2), 0, dp(18));
        root.addView(subtitle);

        root.addView(infoCard("מה הכי קרוב למה שאתה מרגיש עכשיו?", "לא צריך לנסח. רק לבחור. לפני כל פעולה תופיע בקשת אישור."));
        addSpace(14);

        root.addView(levelButton(Level.GREEN, "אני עוד בסדר, אבל לא רוצה להישאר עם זה לבד."));
        addSpace(12);
        root.addView(levelButton(Level.YELLOW, "אני צריך קשר בהקדם. לא חייבים לפתור — רק להיות איתי."));
        addSpace(12);
        root.addView(levelButton(Level.RED, "אני צריך שמישהו יחזור אליי עכשיו."));

        addSpace(18);
        Button circle = secondaryButton("👥 מעגל התמיכה שלי (" + contacts.size() + "/" + MAX_CONTACTS + ")");
        circle.setOnClickListener(v -> showCircleManager());
        root.addView(circle);

        addSpace(10);
        Button halum = secondaryButton("☎ לדבר עם הלומבולנס 24/7 — " + HALUM_PHONE);
        halum.setOnClickListener(v -> showHalumOptions());
        root.addView(halum);

        addSpace(10);
        Button emergency = secondaryButton("עזרה מיידית מגורמי חירום");
        emergency.setOnClickListener(v -> showEmergencyOptions());
        root.addView(emergency);

        addSpace(16);
        TextView privacy = text("ללא חשבון • ללא פרסומות • ללא מעקב • ללא הרשאת גישה מלאה לאנשי הקשר • ללא גיבוי ענן של מעגל התמיכה", 12, subTextColor, Typeface.NORMAL);
        privacy.setGravity(Gravity.CENTER);
        privacy.setPadding(dp(8), dp(8), dp(8), dp(4));
        root.addView(privacy);

        TextView disclaimer = text("הפיילוט נועד להקל על בקשת קשר ותמיכה ואינו מחליף שירותי חירום או טיפול מקצועי.", 11, subTextColor, Typeface.NORMAL);
        disclaimer.setGravity(Gravity.CENTER);
        root.addView(disclaimer);

        setContentView(scroll);
    }

    private View levelButton(Level level, String detail) {
        Button button = new Button(this);
        button.setAllCaps(false);
        button.setText(level.symbol + "  " + level.title + "\n" + detail);
        button.setTextSize(18);
        button.setTextColor(textColor);
        button.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);
        button.setPadding(dp(18), dp(16), dp(18), dp(16));
        button.setMinHeight(dp(92));
        button.setBackground(roundRect(cardColor, level.color, 7, 22));
        button.setContentDescription(level.title + ". " + detail);
        button.setOnClickListener(v -> handleLevel(level));
        return button;
    }

    private void handleLevel(Level level) {
        if (contacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("קודם בוחרים אדם אחד")
                    .setMessage("הוסף אדם שאתה סומך עליו למעגל התמיכה. האפליקציה תקבל רק את פרטי האדם שבחרת.")
                    .setPositiveButton("בחירת איש קשר", (d, w) -> pickContact())
                    .setNegativeButton("ביטול", null)
                    .show();
            return;
        }

        if (level == Level.RED) {
            showRedGateway(level);
        } else {
            chooseContact(level);
        }
    }

    private void showRedGateway(Level level) {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("בחר מה הכי יעזור עכשיו", 20, Typeface.BOLD));
        box.addView(dialogText("אפשר לפנות לאדם מהמעגל, להלומבולנס או לשירותי חירום. שום פעולה לא מתבצעת בלי בחירה שלך.", 14, Typeface.NORMAL));
        Button circle = primaryButton("שלח בקשת קשר למעגל שלי", level.color);
        Button halum = secondaryButton("הלומבולנס 24/7");
        Button emergency = secondaryButton("שירותי חירום");
        box.addView(circle); addDialogSpace(box); box.addView(halum); addDialogSpace(box); box.addView(emergency);
        AlertDialog dialog = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        circle.setOnClickListener(v -> { dialog.dismiss(); chooseContact(level); });
        halum.setOnClickListener(v -> { dialog.dismiss(); showHalumOptions(); });
        emergency.setOnClickListener(v -> { dialog.dismiss(); showEmergencyOptions(); });
        dialog.show();
    }

    private void chooseContact(Level level) {
        String[] names = new String[contacts.size()];
        for (int i = 0; i < contacts.size(); i++) {
            names[i] = (i == 0 ? "★ " : "") + contacts.get(i).name + "  " + maskPhone(contacts.get(i).phone);
        }
        new AlertDialog.Builder(this)
                .setTitle("למי לפנות?")
                .setItems(names, (dialog, which) -> showSendOptions(contacts.get(which), level))
                .setNeutralButton("ניהול המעגל", (d, w) -> showCircleManager())
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void showSendOptions(Contact contact, Level level) {
        String message = level.symbol + " " + level.title + "\n" + level.message;
        LinearLayout box = dialogColumn();
        box.addView(dialogText(level.symbol + "  " + level.title, 22, Typeface.BOLD));
        box.addView(dialogText("עבור: " + contact.name, 14, Typeface.BOLD));
        TextView preview = dialogText(message, 15, Typeface.NORMAL);
        preview.setPadding(dp(14), dp(12), dp(14), dp(12));
        preview.setBackground(roundRect(bgColor, Color.TRANSPARENT, 0, 14));
        box.addView(preview);
        addDialogSpace(box);

        Button wa = primaryButton("WhatsApp — פתח הודעה מוכנה", level.color);
        Button sms = secondaryButton("SMS — פתח הודעה מוכנה");
        Button call = secondaryButton("חייג ל־" + contact.name);
        box.addView(wa); addDialogSpace(box); box.addView(sms); addDialogSpace(box); box.addView(call);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("ביטול", null)
                .create();
        wa.setOnClickListener(v -> { dialog.dismiss(); openWhatsApp(contact.phone, message); });
        sms.setOnClickListener(v -> { dialog.dismiss(); openSms(contact.phone, message); });
        call.setOnClickListener(v -> { dialog.dismiss(); openDialer(contact.phone); });
        dialog.show();
    }

    private void showFirstSetup() {
        new AlertDialog.Builder(this)
                .setTitle("בוחרים מעגל תמיכה בזמן רגוע")
                .setMessage("אפשר להוסיף עד חמישה אנשים שאתה סומך עליהם. האפליקציה לא מבקשת גישה לכל אנשי הקשר — רק לאדם שאתה בוחר בכל פעם.")
                .setPositiveButton("בחר איש קשר ראשון", (d, w) -> pickContact())
                .setNegativeButton("אחר כך", null)
                .show();
    }

    private void showCircleManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("מעגל התמיכה שלי", 22, Typeface.BOLD));
        box.addView(dialogText("הראשון ברשימה מסומן כעדיפות ראשונה. אפשר להוסיף עד חמישה אנשים.", 13, Typeface.NORMAL));

        if (contacts.isEmpty()) {
            box.addView(dialogText("עדיין לא הוגדרו אנשי קשר.", 15, Typeface.NORMAL));
        } else {
            for (int i = 0; i < contacts.size(); i++) {
                final int index = i;
                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setPadding(0, dp(5), 0, dp(5));

                TextView t = dialogText((i == 0 ? "★ " : "") + contacts.get(i).name + "  " + maskPhone(contacts.get(i).phone), 15, Typeface.BOLD);
                row.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));

                Button del = new Button(this);
                del.setAllCaps(false);
                del.setText("הסר");
                del.setTextSize(12);
                del.setOnClickListener(v -> confirmRemove(index));
                row.addView(del);
                box.addView(row);
            }
        }

        addDialogSpace(box);
        Button add = primaryButton(contacts.size() >= MAX_CONTACTS ? "המעגל מלא" : "＋ הוסף איש קשר", Color.rgb(14,65,108));
        add.setEnabled(contacts.size() < MAX_CONTACTS);
        box.addView(add);
        addDialogSpace(box);
        Button clear = secondaryButton("נקה את כל המעגל מהמכשיר");
        clear.setEnabled(!contacts.isEmpty());
        box.addView(clear);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("סיום", null)
                .create();
        add.setOnClickListener(v -> { dialog.dismiss(); pickContact(); });
        clear.setOnClickListener(v -> {
            dialog.dismiss();
            new AlertDialog.Builder(this)
                    .setTitle("למחוק את כל אנשי הקשר מהאפליקציה?")
                    .setMessage("המחיקה היא מהמכשיר הזה בלבד ולא מוחקת אותם מאפליקציית אנשי הקשר.")
                    .setPositiveButton("מחק", (d, w) -> { contacts.clear(); secureStore.clear(); rebuild(); })
                    .setNegativeButton("ביטול", null)
                    .show();
        });
        dialog.show();
    }

    private void confirmRemove(int index) {
        if (index < 0 || index >= contacts.size()) return;
        Contact c = contacts.get(index);
        new AlertDialog.Builder(this)
                .setTitle("להסיר את " + c.name + " מהמעגל?")
                .setPositiveButton("הסר", (d, w) -> {
                    contacts.remove(index);
                    saveContacts();
                    rebuild();
                })
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void pickContact() {
        if (contacts.size() >= MAX_CONTACTS) {
            Toast.makeText(this, "אפשר להגדיר עד חמישה אנשי קשר.", Toast.LENGTH_SHORT).show();
            return;
        }
        Intent intent = new Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI);
        try {
            startActivityForResult(intent, REQUEST_PICK_CONTACT);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציית אנשי קשר במכשיר.", Toast.LENGTH_LONG).show();
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_PICK_CONTACT || resultCode != RESULT_OK || data == null || data.getData() == null) return;

        Uri uri = data.getData();
        String[] projection = {
                ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                ContactsContract.CommonDataKinds.Phone.NUMBER
        };
        try (Cursor cursor = getContentResolver().query(uri, projection, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int nameIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME);
                int phoneIndex = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER);
                String name = nameIndex >= 0 ? cursor.getString(nameIndex) : "איש קשר";
                String phone = phoneIndex >= 0 ? cursor.getString(phoneIndex) : "";
                if (phone == null || phone.trim().isEmpty()) {
                    Toast.makeText(this, "לא נמצא מספר טלפון לאיש הקשר.", Toast.LENGTH_LONG).show();
                    return;
                }
                String comparable = digitsOnly(phone);
                for (Contact c : contacts) {
                    if (digitsOnly(c.phone).equals(comparable)) {
                        Toast.makeText(this, "איש הקשר כבר נמצא במעגל.", Toast.LENGTH_SHORT).show();
                        return;
                    }
                }
                contacts.add(new Contact(name, phone));
                saveContacts();
                rebuild();
                Toast.makeText(this, name + " נוסף למעגל התמיכה.", Toast.LENGTH_SHORT).show();
            }
        } catch (Exception e) {
            Toast.makeText(this, "לא הצלחתי לקרוא את איש הקשר שנבחר.", Toast.LENGTH_LONG).show();
        }
    }

    private void showHalumOptions() {
        new AlertDialog.Builder(this)
                .setTitle("הלומבולנס — זמין 24/7")
                .setMessage("אפשר לבחור שיחה או WhatsApp.")
                .setPositiveButton("שיחה", (d, w) -> openDialer(HALUM_PHONE))
                .setNeutralButton("WhatsApp", (d, w) -> openWhatsApp(HALUM_WA, "שלום, אני מבקש/ת לדבר עם קו העמיתים של הלומבולנס."))
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void showEmergencyOptions() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("עזרה מיידית", 22, Typeface.BOLD));
        box.addView(dialogText("אם יש סכנה מיידית או צורך רפואי דחוף, אפשר לפנות ישירות לשירותי החירום.", 14, Typeface.NORMAL));
        Button mda = primaryButton("מד״א — 101", Color.rgb(214,75,75));
        Button police = secondaryButton("משטרה — 100");
        Button halum = secondaryButton("הלומבולנס — " + HALUM_PHONE);
        box.addView(mda); addDialogSpace(box); box.addView(police); addDialogSpace(box); box.addView(halum);
        AlertDialog dialog = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        mda.setOnClickListener(v -> { dialog.dismiss(); openDialer("101"); });
        police.setOnClickListener(v -> { dialog.dismiss(); openDialer("100"); });
        halum.setOnClickListener(v -> { dialog.dismiss(); showHalumOptions(); });
        dialog.show();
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
            Toast.makeText(this, "WhatsApp אינו זמין. אפשר להשתמש ב־SMS או בשיחה.", Toast.LENGTH_LONG).show();
        }
    }

    private void openSms(String phone, String message) {
        Intent intent = new Intent(Intent.ACTION_SENDTO);
        intent.setData(Uri.parse("smsto:" + Uri.encode(phone)));
        intent.putExtra("sms_body", message);
        try {
            startActivity(intent);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציית SMS.", Toast.LENGTH_LONG).show();
        }
    }

    private void openDialer(String phone) {
        try {
            startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(phone))));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציית חיוג.", Toast.LENGTH_LONG).show();
        }
    }

    private void loadContacts() {
        contacts.clear();
        try {
            JSONArray array = new JSONArray(secureStore.load());
            for (int i = 0; i < array.length() && contacts.size() < MAX_CONTACTS; i++) {
                JSONObject o = array.optJSONObject(i);
                if (o != null) {
                    String phone = o.optString("phone", "");
                    if (!phone.isEmpty()) contacts.add(new Contact(o.optString("name", "איש קשר"), phone));
                }
            }
        } catch (Exception ignored) { }
    }

    private void saveContacts() {
        try {
            JSONArray array = new JSONArray();
            for (Contact c : contacts) {
                JSONObject o = new JSONObject();
                o.put("name", c.name);
                o.put("phone", c.phone);
                array.put(o);
            }
            secureStore.save(array.toString());
        } catch (Exception e) {
            Toast.makeText(this, "לא הצלחתי לשמור את מעגל התמיכה בבטחה.", Toast.LENGTH_LONG).show();
        }
    }

    private void rebuild() {
        configureColors();
        buildScreen();
    }

    private String normalizeForWhatsApp(String phone) {
        String digits = digitsOnly(phone);
        if (digits.startsWith("00")) digits = digits.substring(2);
        if (digits.startsWith("0") && digits.length() >= 9) digits = "972" + digits.substring(1);
        return digits;
    }

    private String digitsOnly(String s) {
        return s == null ? "" : s.replaceAll("[^0-9]", "");
    }

    private String maskPhone(String p) {
        String d = digitsOnly(p);
        if (d.length() <= 4) return d;
        return "•••" + d.substring(d.length() - 4);
    }

    private View infoCard(String headline, String body) {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(16), dp(15), dp(16), dp(15));
        box.setBackground(roundRect(cardColor, Color.rgb(207,224,230), 1, 20));
        box.addView(text(headline, 19, textColor, Typeface.BOLD));
        TextView bodyView = text(body, 14, subTextColor, Typeface.NORMAL);
        bodyView.setPadding(0, dp(5), 0, 0);
        box.addView(bodyView);
        return box;
    }

    private Button primaryButton(String label, int color) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(16);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(Color.WHITE);
        b.setMinHeight(dp(52));
        b.setBackground(roundRect(color, Color.TRANSPARENT, 0, 15));
        return b;
    }

    private Button secondaryButton(String label) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(15);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(textColor);
        b.setMinHeight(dp(52));
        b.setBackground(roundRect(cardColor, Color.rgb(207,224,230), 1, 15));
        return b;
    }

    private LinearLayout dialogColumn() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(22), dp(20), dp(22), dp(8));
        box.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        return box;
    }

    private TextView dialogText(String value, int sp, int style) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(textColor);
        t.setTypeface(Typeface.DEFAULT, style);
        t.setLineSpacing(0, 1.12f);
        t.setPadding(0, dp(4), 0, dp(8));
        return t;
    }

    private void addDialogSpace(LinearLayout box) {
        View v = new View(this);
        box.addView(v, new LinearLayout.LayoutParams(1, dp(8)));
    }

    private TextView text(String value, int sp, int color, int style) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.DEFAULT, style);
        t.setLineSpacing(0, 1.12f);
        return t;
    }

    private GradientDrawable roundRect(int fill, int stroke, int strokeWidthDp, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(dp(radiusDp));
        if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) g.setStroke(dp(strokeWidthDp), stroke);
        return g;
    }

    private void addSpace(int dp) {
        View v = new View(this);
        root.addView(v, new LinearLayout.LayoutParams(1, dp(dp)));
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
