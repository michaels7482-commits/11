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
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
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
    private static final String ERAN_PHONE = "1201";

    private final List<Contact> contacts = new ArrayList<>();
    private SecureStore secureStore;
    private LinearLayout root;
    private int bgColor;
    private int cardColor;
    private int textColor;
    private int subTextColor;

    enum Level {
        GREEN(
                "🟢",
                "משהו מתחיל לעלות",
                "אני רוצה קשר. אני עדיין מתפקד/ת, אבל לא רוצה להישאר עם זה לבד. לא צריך לפתור או לתחקר — רק להיות איתי וליצור קשר כשאפשר.",
                Color.rgb(47, 166, 106)
        ),
        YELLOW(
                "🟡",
                "קשה לי עכשיו",
                "אני צריך/ה קשר בהקדם. ייתכן שיהיה לי קשה להסביר או לדבר. בבקשה צור/י איתי קשר כשאת/ה רואה את ההודעה.",
                Color.rgb(240, 180, 41)
        ),
        RED(
                "🔴",
                "צריך עזרה עכשיו",
                "אני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו.",
                Color.rgb(214, 75, 75)
        );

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
        getWindow().setStatusBarColor(Color.rgb(14, 65, 108));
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
        bgColor = dark ? Color.rgb(18, 23, 28) : Color.rgb(239, 247, 249);
        cardColor = dark ? Color.rgb(31, 39, 47) : Color.WHITE;
        textColor = dark ? Color.rgb(241, 246, 248) : Color.rgb(20, 46, 65);
        subTextColor = dark ? Color.rgb(186, 201, 209) : Color.rgb(82, 112, 126);
    }

    private void buildScreen() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(28), dp(20), dp(28));
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(root, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
        ));

        TextView eyebrow = text("פיילוט קהילתי • אין היסטוריית מצוקה • אנשי הקשר נשמרים במכשיר בלבד", 12, subTextColor, Typeface.BOLD);
        root.addView(eyebrow);

        TextView title = text("לא מחכים לקצה", 34, Color.rgb(14, 65, 108), Typeface.BOLD);
        title.setPadding(0, dp(4), 0, 0);
        root.addView(title);

        TextView subtitle = text("כשקשה להסביר — בוחרים רמה, אדם, ודרך ליצור קשר.", 16, subTextColor, Typeface.NORMAL);
        subtitle.setPadding(0, dp(2), 0, dp(18));
        root.addView(subtitle);

        root.addView(infoCard(
                "מה הכי קרוב למה שאתה מרגיש עכשיו?",
                "לא צריך לנסח. רק לבחור. לפני כל פעולה תופיע בקשת אישור."
        ));
        addSpace(14);

        root.addView(levelButton(
                Level.GREEN,
                "אני עוד מתפקד/ת, אבל לא רוצה לחכות שהמצב יחמיר."
        ));
        addSpace(12);

        root.addView(levelButton(
                Level.YELLOW,
                "אני צריך קשר בהקדם. לא חייבים לפתור — רק להיות איתי."
        ));
        addSpace(12);

        root.addView(levelButton(
                Level.RED,
                "אני צריך עזרה עכשיו ולא רוצה להישאר לבד עם הרגע הזה."
        ));

        addSpace(18);

        Button circle = secondaryButton("👥 מעגל התמיכה שלי (" + contacts.size() + "/" + MAX_CONTACTS + ")");
        circle.setOnClickListener(v -> showCircleManager());
        root.addView(circle);

        addSpace(10);

        Button halum = secondaryButton("☎ לדבר עם הלומבולנס 24/7 — " + HALUM_PHONE);
        halum.setOnClickListener(v -> showHalumOptions());
        root.addView(halum);

        addSpace(10);

        Button emergency = secondaryButton("עזרה מיידית וקווי סיוע");
        emergency.setOnClickListener(v -> showEmergencyOptions());
        root.addView(emergency);

        addSpace(10);

        Button privacy = secondaryButton("🔒 פרטיות ואיך האפליקציה עובדת");
        privacy.setOnClickListener(v -> showPrivacyInfo());
        root.addView(privacy);

        addSpace(16);

        TextView privacySummary = text(
                "ללא חשבון • ללא פרסומות • ללא מעקב • ללא הרשאת גישה מלאה לאנשי הקשר • ללא גיבוי ענן של מעגל התמיכה",
                12,
                subTextColor,
                Typeface.NORMAL
        );
        privacySummary.setGravity(Gravity.CENTER);
        privacySummary.setPadding(dp(8), dp(8), dp(8), dp(4));
        root.addView(privacySummary);

        TextView disclaimer = text(
                "האפליקציה מסייעת ליצור קשר ואינה מאבחנת מצב נפשי, אינה טיפול רפואי ואינה מחליפה שירותי חירום או איש מקצוע.",
                11,
                subTextColor,
                Typeface.NORMAL
        );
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
        button.setMinHeight(dp(96));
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
                    .setNeutralButton("הוסף מספר ידנית", (d, w) -> addManualContact())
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
        Contact primary = contacts.get(0);

        LinearLayout box = dialogColumn();
        box.addView(dialogText("צריך עזרה עכשיו", 22, Typeface.BOLD));
        box.addView(dialogText(
                "לא צריך להסביר הכול. אפשר לפנות מיד לאדם הראשון במעגל, לבחור אדם אחר, או לפנות לקו סיוע. אם יש סכנה מיידית — לא מחכים לתשובה מאדם פרטי.",
                14,
                Typeface.NORMAL
        ));

        Button primaryContact = primaryButton("פנה עכשיו ל־" + primary.name, level.color);
        Button otherContact = secondaryButton("בחר אדם אחר מהמעגל");
        Button halum = secondaryButton("הלומבולנס 24/7");
        Button emergency = secondaryButton("שירותי חירום וקווי סיוע");

        box.addView(primaryContact);
        addDialogSpace(box);
        box.addView(otherContact);
        addDialogSpace(box);
        box.addView(halum);
        addDialogSpace(box);
        box.addView(emergency);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("חזרה", null)
                .create();

        primaryContact.setOnClickListener(v -> {
            dialog.dismiss();
            showSendOptions(primary, level);
        });
        otherContact.setOnClickListener(v -> {
            dialog.dismiss();
            chooseContact(level);
        });
        halum.setOnClickListener(v -> {
            dialog.dismiss();
            showHalumOptions();
        });
        emergency.setOnClickListener(v -> {
            dialog.dismiss();
            showEmergencyOptions();
        });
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

        box.addView(wa);
        addDialogSpace(box);
        box.addView(sms);
        addDialogSpace(box);
        box.addView(call);
        addDialogSpace(box);

        TextView fallback = dialogText(
                "אם אין מענה ואת/ה צריך/ה עזרה עכשיו, חזור/י לאפליקציה ופנה/י לאדם נוסף, להלומבולנס או לשירותי החירום.",
                12,
                Typeface.NORMAL
        );
        box.addView(fallback);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("ביטול", null)
                .create();

        wa.setOnClickListener(v -> {
            dialog.dismiss();
            openWhatsApp(contact.phone, message);
        });
        sms.setOnClickListener(v -> {
            dialog.dismiss();
            openSms(contact.phone, message);
        });
        call.setOnClickListener(v -> {
            dialog.dismiss();
            openDialer(contact.phone);
        });
        dialog.show();
    }

    private void showFirstSetup() {
        new AlertDialog.Builder(this)
                .setTitle("בונים את המעגל בזמן רגוע")
                .setMessage("בחר אדם אחד או יותר שאתה סומך עליו. מומלץ גם לשלוח לו הודעת תיאום מראש, כדי שיכיר את סימני הרמזור ויידע איך להגיב.")
                .setPositiveButton("בחר איש קשר ראשון", (d, w) -> pickContact())
                .setNeutralButton("הוסף מספר ידנית", (d, w) -> addManualContact())
                .setNegativeButton("אחר כך", null)
                .show();
    }

    private void showCircleManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("מעגל התמיכה שלי", 22, Typeface.BOLD));
        box.addView(dialogText(
                "הראשון ברשימה הוא איש הקשר הראשי. אפשר להוסיף עד חמישה אנשים. כדאי לתאם איתם מראש מה משמעות 🟢 🟡 🔴.",
                13,
                Typeface.NORMAL
        ));

        if (contacts.isEmpty()) {
            box.addView(dialogText("עדיין לא הוגדרו אנשי קשר.", 15, Typeface.NORMAL));
        } else {
            for (int i = 0; i < contacts.size(); i++) {
                final int index = i;
                Contact contact = contacts.get(i);

                LinearLayout row = new LinearLayout(this);
                row.setOrientation(LinearLayout.VERTICAL);
                row.setPadding(0, dp(7), 0, dp(7));

                TextView t = dialogText(
                        (i == 0 ? "★ " : "") + contact.name + "  " + maskPhone(contact.phone),
                        15,
                        Typeface.BOLD
                );
                row.addView(t);

                LinearLayout actions = new LinearLayout(this);
                actions.setOrientation(LinearLayout.HORIZONTAL);
                actions.setGravity(Gravity.CENTER_VERTICAL);

                Button prep = new Button(this);
                prep.setAllCaps(false);
                prep.setText("תיאום מראש");
                prep.setTextSize(12);
                prep.setMinHeight(dp(48));
                prep.setOnClickListener(v -> showIntroOptions(contact));
                actions.addView(prep, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));

                Button del = new Button(this);
                del.setAllCaps(false);
                del.setText("הסר");
                del.setTextSize(12);
                del.setMinHeight(dp(48));
                del.setOnClickListener(v -> confirmRemove(index));
                actions.addView(del, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));

                row.addView(actions);
                box.addView(row);
            }
        }

        addDialogSpace(box);

        Button add = primaryButton(
                contacts.size() >= MAX_CONTACTS ? "המעגל מלא" : "＋ בחר איש קשר",
                Color.rgb(14, 65, 108)
        );
        add.setEnabled(contacts.size() < MAX_CONTACTS);
        box.addView(add);

        addDialogSpace(box);

        Button manual = secondaryButton("＋ הוסף מספר ידנית");
        manual.setEnabled(contacts.size() < MAX_CONTACTS);
        box.addView(manual);

        addDialogSpace(box);

        Button clear = secondaryButton("נקה את כל המעגל מהמכשיר");
        clear.setEnabled(!contacts.isEmpty());
        box.addView(clear);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("סיום", null)
                .create();

        add.setOnClickListener(v -> {
            dialog.dismiss();
            pickContact();
        });

        manual.setOnClickListener(v -> {
            dialog.dismiss();
            addManualContact();
        });

        clear.setOnClickListener(v -> {
            dialog.dismiss();
            new AlertDialog.Builder(this)
                    .setTitle("למחוק את כל אנשי הקשר מהאפליקציה?")
                    .setMessage("המחיקה היא מהמכשיר הזה בלבד ולא מוחקת אותם מאפליקציית אנשי הקשר.")
                    .setPositiveButton("מחק", (d, w) -> {
                        contacts.clear();
                        secureStore.clear();
                        rebuild();
                    })
                    .setNegativeButton("ביטול", null)
                    .show();
        });

        dialog.show();
    }

    private void showIntroOptions(Contact contact) {
        String message =
                "היי " + contact.name + ", הוספתי אותך למעגל התמיכה שלי באפליקציה \"לא מחכים לקצה\".\n" +
                "אם אשלח 🟢 / 🟡 / 🔴, זו בקשת קשר ברמת דחיפות שונה.\n" +
                "אין צורך לפתור או לתחקר — חשוב ליצור איתי קשר ולבדוק מה אני צריך/ה באותו רגע.\n" +
                "זו הודעת תיאום מראש. תודה שאת/ה איתי.";

        LinearLayout box = dialogColumn();
        box.addView(dialogText("תיאום מראש עם " + contact.name, 20, Typeface.BOLD));
        box.addView(dialogText(
                "מומלץ לעשות את זה בזמן רגוע. ההודעה מסבירה בקצרה מה משמעות הרמזור.",
                13,
                Typeface.NORMAL
        ));

        TextView preview = dialogText(message, 14, Typeface.NORMAL);
        preview.setPadding(dp(14), dp(12), dp(14), dp(12));
        preview.setBackground(roundRect(bgColor, Color.TRANSPARENT, 0, 14));
        box.addView(preview);
        addDialogSpace(box);

        Button wa = primaryButton("שלח ב־WhatsApp", Color.rgb(14, 65, 108));
        Button sms = secondaryButton("שלח ב־SMS");
        box.addView(wa);
        addDialogSpace(box);
        box.addView(sms);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("ביטול", null)
                .create();

        wa.setOnClickListener(v -> {
            dialog.dismiss();
            openWhatsApp(contact.phone, message);
        });

        sms.setOnClickListener(v -> {
            dialog.dismiss();
            openSms(contact.phone, message);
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
            Toast.makeText(this, "לא נמצאה אפליקציית אנשי קשר. אפשר להוסיף מספר ידנית.", Toast.LENGTH_LONG).show();
            addManualContact();
        }
    }

    private void addManualContact() {
        if (contacts.size() >= MAX_CONTACTS) {
            Toast.makeText(this, "אפשר להגדיר עד חמישה אנשי קשר.", Toast.LENGTH_SHORT).show();
            return;
        }

        LinearLayout box = dialogColumn();
        box.addView(dialogText("הוספת איש קשר ידנית", 20, Typeface.BOLD));

        EditText name = new EditText(this);
        name.setHint("שם");
        name.setSingleLine(true);
        name.setMinHeight(dp(52));
        box.addView(name);

        EditText phone = new EditText(this);
        phone.setHint("מספר טלפון");
        phone.setInputType(InputType.TYPE_CLASS_PHONE);
        phone.setSingleLine(true);
        phone.setMinHeight(dp(52));
        box.addView(phone);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setPositiveButton("הוסף", null)
                .setNegativeButton("ביטול", null)
                .create();

        dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String phoneValue = phone.getText().toString().trim();
            String comparable = digitsOnly(phoneValue);

            if (comparable.length() < 7) {
                phone.setError("הזן מספר טלפון תקין");
                return;
            }

            for (Contact c : contacts) {
                if (digitsOnly(c.phone).equals(comparable)) {
                    phone.setError("איש הקשר כבר נמצא במעגל");
                    return;
                }
            }

            String nameValue = name.getText().toString().trim();
            contacts.add(new Contact(nameValue, phoneValue));
            saveContacts();
            dialog.dismiss();
            rebuild();
            Toast.makeText(this, "איש הקשר נוסף למעגל התמיכה.", Toast.LENGTH_SHORT).show();
        }));

        dialog.show();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);

        if (requestCode != REQUEST_PICK_CONTACT
                || resultCode != RESULT_OK
                || data == null
                || data.getData() == null) {
            return;
        }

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

                Toast.makeText(
                        this,
                        name + " נוסף למעגל. מומלץ לשלוח לו הודעת תיאום מראש.",
                        Toast.LENGTH_LONG
                ).show();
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
                .setNeutralButton(
                        "WhatsApp",
                        (d, w) -> openWhatsApp(
                                HALUM_WA,
                                "שלום, אני מבקש/ת לדבר עם קו העמיתים של הלומבולנס."
                        )
                )
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void showEmergencyOptions() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("עזרה מיידית וקווי סיוע", 22, Typeface.BOLD));
        box.addView(dialogText(
                "אם יש סכנה מיידית או צורך רפואי דחוף, אפשר לפנות ישירות לשירותי החירום. אפשר גם לפנות לקו תמיכה נפשית 24/7.",
                14,
                Typeface.NORMAL
        ));

        Button mda = primaryButton("מד״א — 101", Color.rgb(214, 75, 75));
        Button police = secondaryButton("משטרה — 100");
        Button halum = secondaryButton("הלומבולנס — " + HALUM_PHONE);
        Button eran = secondaryButton("ער״ן — 1201");

        box.addView(mda);
        addDialogSpace(box);
        box.addView(police);
        addDialogSpace(box);
        box.addView(halum);
        addDialogSpace(box);
        box.addView(eran);

        AlertDialog dialog = new AlertDialog.Builder(this)
                .setView(box)
                .setNegativeButton("חזרה", null)
                .create();

        mda.setOnClickListener(v -> {
            dialog.dismiss();
            openDialer("101");
        });
        police.setOnClickListener(v -> {
            dialog.dismiss();
            openDialer("100");
        });
        halum.setOnClickListener(v -> {
            dialog.dismiss();
            showHalumOptions();
        });
        eran.setOnClickListener(v -> {
            dialog.dismiss();
            openDialer(ERAN_PHONE);
        });

        dialog.show();
    }

    private void showPrivacyInfo() {
        new AlertDialog.Builder(this)
                .setTitle("פרטיות כברירת מחדל")
                .setMessage(
                        "• האפליקציה לא מבקשת הרשאת גישה מלאה לאנשי הקשר.\n" +
                        "• היא מקבלת רק את איש הקשר שבחרת, או מספר שהוספת ידנית.\n" +
                        "• מעגל התמיכה נשמר מוצפן במכשיר באמצעות Android Keystore.\n" +
                        "• גיבוי ענן של נתוני האפליקציה כבוי.\n" +
                        "• אין חשבון, פרסומות, Analytics או היסטוריה של הלחיצות על צבעי המצוקה.\n" +
                        "• האפליקציה לא שולחת הודעה לבד: WhatsApp / SMS / החייגן נפתחים ואת/ה מאשר/ת את הפעולה."
                )
                .setPositiveButton("הבנתי", null)
                .show();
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
        } catch (ActivityNotFoundException ignored) {
        }

        Intent business = new Intent(Intent.ACTION_VIEW, uri);
        business.setPackage("com.whatsapp.w4b");

        try {
            startActivity(business);
            return;
        } catch (ActivityNotFoundException ignored) {
        }

        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(
                    this,
                    "WhatsApp אינו זמין. אפשר להשתמש ב־SMS או בשיחה.",
                    Toast.LENGTH_LONG
            ).show();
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
            startActivity(new Intent(
                    Intent.ACTION_DIAL,
                    Uri.parse("tel:" + Uri.encode(phone))
            ));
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
                    if (!phone.isEmpty()) {
                        contacts.add(new Contact(
                                o.optString("name", "איש קשר"),
                                phone
                        ));
                    }
                }
            }
        } catch (Exception ignored) {
        }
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
            Toast.makeText(
                    this,
                    "לא הצלחתי לשמור את מעגל התמיכה בבטחה.",
                    Toast.LENGTH_LONG
            ).show();
        }
    }

    private void rebuild() {
        configureColors();
        buildScreen();
    }

    private String normalizeForWhatsApp(String phone) {
        String digits = digitsOnly(phone);
        if (digits.startsWith("00")) digits = digits.substring(2);
        if (digits.startsWith("0") && digits.length() >= 9) {
            digits = "972" + digits.substring(1);
        }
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
        box.setBackground(roundRect(cardColor, Color.rgb(207, 224, 230), 1, 20));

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
        b.setBackground(roundRect(cardColor, Color.rgb(207, 224, 230), 1, 15));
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

        if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) {
            g.setStroke(dp(strokeWidthDp), stroke);
        }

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
