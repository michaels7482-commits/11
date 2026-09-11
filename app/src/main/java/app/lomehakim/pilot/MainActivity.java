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
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;

public class MainActivity extends Activity {
    private static final int REQUEST_PICK_CONTACT = 7001;
    private static final int MAX_CONTACTS = 8;

    static final String ACTION_GREEN = "app.lomehakim.pilot.GREEN";
    static final String ACTION_YELLOW = "app.lomehakim.pilot.YELLOW";
    static final String ACTION_RED = "app.lomehakim.pilot.RED";

    enum Level {
        GREEN("🟢", "משהו מתחיל לעלות", Color.rgb(47,166,106)),
        YELLOW("🟡", "קשה לי עכשיו", Color.rgb(214,150,0)),
        RED("🔴", "צריך עזרה עכשיו", Color.rgb(196,50,50));
        final String symbol;
        final String title;
        final int color;
        Level(String symbol, String title, int color) {
            this.symbol = symbol;
            this.title = title;
            this.color = color;
        }
    }

    private AppConfig config;
    private LinearLayout root;
    private int bgColor;
    private int cardColor;
    private int textColor;
    private int subTextColor;
    private int titleColor;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);
        configureColors();
        buildScreen();

        if (config.contacts.isEmpty()) {
            root.postDelayed(this::showFirstSetup, 450);
        }
        String action = getIntent() == null ? null : getIntent().getAction();
        if (ACTION_GREEN.equals(action)) root.postDelayed(() -> handleLevel(Level.GREEN), 250);
        else if (ACTION_YELLOW.equals(action)) root.postDelayed(() -> handleLevel(Level.YELLOW), 250);
        else if (ACTION_RED.equals(action)) root.postDelayed(() -> handleLevel(Level.RED), 250);
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bgColor = dark ? Color.rgb(16,21,26) : Color.rgb(239,247,249);
        cardColor = dark ? Color.rgb(31,39,47) : Color.WHITE;
        textColor = dark ? Color.rgb(243,247,249) : Color.rgb(20,46,65);
        subTextColor = dark ? Color.rgb(190,204,211) : Color.rgb(82,112,126);
        titleColor = dark ? Color.rgb(120,190,235) : Color.rgb(14,65,108);
        getWindow().setStatusBarColor(dark ? Color.rgb(10,35,54) : Color.rgb(14,65,108));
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

        TextView eyebrow = text("פיילוט קהילתי • ללא חשבון וללא מעקב", 12, subTextColor, Typeface.BOLD);
        root.addView(eyebrow);

        TextView title = text("לא מחכים לקצה", 34, titleColor, Typeface.BOLD);
        title.setPadding(0, dp(4), 0, 0);
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = text("לחצן תמיכה בכיס: בוחרים רמה ומגיעים מהר לאדם שבחרת מראש.", 16, subTextColor, Typeface.NORMAL);
        subtitle.setPadding(0, dp(2), 0, dp(18));
        root.addView(subtitle);

        root.addView(infoCard("מה הכי קרוב למה שאתה מרגיש עכשיו?",
                "לא צריך להסביר או למלא שאלון. בוחרים רמה, ואז אדם או קו סיוע. שום הודעה או שיחה לא יוצאת בלי פעולה שלך."));
        addSpace(14);

        root.addView(levelButton(Level.GREEN, "אני עוד בסדר, אבל לא רוצה להישאר עם זה לבד."));
        addSpace(12);
        root.addView(levelButton(Level.YELLOW, "אני צריך קשר בהקדם. לא חייבים לפתור — רק להיות איתי."));
        addSpace(12);
        root.addView(levelButton(Level.RED, "אני צריך שמישהו יחזור אליי עכשיו."));

        addSpace(18);
        root.addView(sectionLabel("הגדרה בזמן רגוע"));
        addSpace(8);

        Button people = secondaryButton("👥 האנשים שלי (" + config.contacts.size() + "/" + MAX_CONTACTS + ")");
        people.setOnClickListener(v -> showPeopleManager());
        root.addView(people);
        addSpace(10);

        Button official = secondaryButton("☎ עזרה רשמית שאני רוצה לראות");
        official.setOnClickListener(v -> showOfficialManager());
        root.addView(official);
        addSpace(10);

        Button redFirst = secondaryButton("🔴 מה יופיע ראשון כשאני צריך עזרה עכשיו");
        redFirst.setOnClickListener(v -> chooseRedFirst());
        root.addView(redFirst);
        addSpace(10);

        Button messages = secondaryButton("✍ ההודעות המוכנות שלי");
        messages.setOnClickListener(v -> showMessageManager());
        root.addView(messages);

        addSpace(18);
        TextView privacy = text("האנשים שבחרת נשמרים מוצפנים במכשיר בלבד • אין הרשאת גישה מלאה לאנשי הקשר • אין היסטוריית מצוקה • אין פרסומות או Analytics", 12, subTextColor, Typeface.NORMAL);
        privacy.setGravity(Gravity.CENTER);
        privacy.setPadding(dp(8), dp(8), dp(8), dp(4));
        root.addView(privacy);

        TextView disclaimer = text("הכלי מקצר את הדרך לאדם אמיתי ולקווי תמיכה. הוא אינו מחליף שירותי חירום או טיפול מקצועי.", 11, subTextColor, Typeface.NORMAL);
        disclaimer.setGravity(Gravity.CENTER);
        root.addView(disclaimer);

        setContentView(scroll);
    }

    private View levelButton(Level level, String detail) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(level.symbol + "  " + level.title + "\n" + detail);
        b.setTextSize(18);
        b.setTextColor(textColor);
        b.setGravity(Gravity.RIGHT | Gravity.CENTER_VERTICAL);
        b.setPadding(dp(18), dp(16), dp(18), dp(16));
        b.setMinHeight(dp(92));
        b.setBackground(roundRect(cardColor, level.color, 7, 22));
        b.setContentDescription(level.title + ". " + detail);
        b.setOnClickListener(v -> handleLevel(level));
        return b;
    }

    private void handleLevel(Level level) {
        if (level == Level.RED) {
            showRedGateway();
            return;
        }
        List<AppConfig.SupportContact> eligible = config.contactsFor(level);
        if (eligible.isEmpty()) {
            showNoPersonalContact(level);
            return;
        }
        AppConfig.SupportContact primary = eligible.get(0);
        LinearLayout box = dialogColumn();
        box.addView(dialogText(level.symbol + "  " + level.title, 22, Typeface.BOLD));
        box.addView(dialogText("אפשר להגיע קודם לאדם שבחרת, או לבחור אדם אחר/קו סיוע.", 14, Typeface.NORMAL));
        Button first = primaryButton(primary.name + " — בקשת קשר", level.color);
        Button other = secondaryButton("אדם אחר מהמעגל שלי");
        Button official = secondaryButton("קו סיוע רשמי");
        box.addView(first); addDialogSpace(box); box.addView(other); addDialogSpace(box); box.addView(official);
        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        first.setOnClickListener(v -> { d.dismiss(); showSendOptions(primary, level); });
        other.setOnClickListener(v -> { d.dismiss(); choosePersonalContact(level); });
        official.setOnClickListener(v -> { d.dismiss(); chooseOfficialService(); });
        d.show();
    }

    private void showNoPersonalContact(Level level) {
        new AlertDialog.Builder(this)
                .setTitle("אין כרגע אדם שמוגדר לרמה הזו")
                .setMessage("אפשר להוסיף/לערוך אדם במעגל שלך, או לפנות לקו סיוע שהפעלת.")
                .setPositiveButton("קו סיוע", (d,w) -> chooseOfficialService())
                .setNeutralButton("האנשים שלי", (d,w) -> showPeopleManager())
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showRedGateway() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("🔴 צריך עזרה עכשיו", 22, Typeface.BOLD));
        box.addView(dialogText("מוצגת קודם האפשרות שבחרת בזמן רגוע. אפשר תמיד לבחור חלופה.", 14, Typeface.NORMAL));

        String label = redFirstLabel();
        Button first = primaryButton(label, Level.RED.color);
        Button people = secondaryButton("אדם מהמעגל שלי");
        Button official = secondaryButton("קו סיוע רשמי");
        Button emergency = secondaryButton("שירותי חירום");
        box.addView(first); addDialogSpace(box); box.addView(people); addDialogSpace(box); box.addView(official); addDialogSpace(box); box.addView(emergency);

        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        first.setOnClickListener(v -> { d.dismiss(); openConfiguredRedFirst(); });
        people.setOnClickListener(v -> { d.dismiss(); choosePersonalContact(Level.RED); });
        official.setOnClickListener(v -> { d.dismiss(); chooseOfficialService(); });
        emergency.setOnClickListener(v -> { d.dismiss(); showEmergencyOptions(); });
        d.show();
    }

    private String redFirstLabel() {
        if (config.redFirst.startsWith("contact:")) {
            AppConfig.SupportContact c = config.contactById(config.redFirst.substring("contact:".length()));
            if (c != null) return "★ " + c.name + " — בקשת קשר";
        }
        if (config.redFirst.startsWith("official:")) {
            AppConfig.OfficialService s = config.serviceById(config.redFirst.substring("official:".length()));
            if (s != null && s.enabled) return "☎ " + s.name + " — " + s.phone;
        }
        AppConfig.SupportContact c = config.primaryContact();
        if (c != null) return "★ " + c.name + " — בקשת קשר";
        List<AppConfig.OfficialService> enabled = config.enabledServices();
        if (!enabled.isEmpty()) return "☎ " + enabled.get(0).name + " — " + enabled.get(0).phone;
        return "בחר יעד ראשי";
    }

    private void openConfiguredRedFirst() {
        if (config.redFirst.startsWith("contact:")) {
            AppConfig.SupportContact c = config.contactById(config.redFirst.substring("contact:".length()));
            if (c != null) { showSendOptions(c, Level.RED); return; }
        }
        if (config.redFirst.startsWith("official:")) {
            AppConfig.OfficialService s = config.serviceById(config.redFirst.substring("official:".length()));
            if (s != null && s.enabled) { showOfficialService(s); return; }
        }
        AppConfig.SupportContact primary = config.primaryContact();
        if (primary != null) showSendOptions(primary, Level.RED);
        else chooseOfficialService();
    }

    private void choosePersonalContact(Level level) {
        List<AppConfig.SupportContact> eligible = config.contactsFor(level);
        if (eligible.isEmpty()) { showNoPersonalContact(level); return; }
        String[] rows = new String[eligible.size()];
        for (int i = 0; i < eligible.size(); i++) {
            AppConfig.SupportContact c = eligible.get(i);
            rows[i] = (i == 0 ? "★ " : "") + c.name + " · " + c.role + " · " + maskPhone(c.phone);
        }
        new AlertDialog.Builder(this)
                .setTitle("למי לפנות?")
                .setItems(rows, (d, which) -> showSendOptions(eligible.get(which), level))
                .setNeutralButton("ניהול המעגל", (d,w) -> showPeopleManager())
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showSendOptions(AppConfig.SupportContact c, Level level) {
        String message = level.symbol + " " + level.title + "\n" + config.messageFor(level);
        LinearLayout box = dialogColumn();
        box.addView(dialogText(level.symbol + "  " + level.title, 22, Typeface.BOLD));
        box.addView(dialogText("עבור: " + c.name + " · " + c.role, 14, Typeface.BOLD));
        TextView preview = dialogText(message, 15, Typeface.NORMAL);
        preview.setPadding(dp(14), dp(12), dp(14), dp(12));
        preview.setBackground(roundRect(bgColor, Color.TRANSPARENT, 0, 14));
        box.addView(preview);
        addDialogSpace(box);
        Button wa = primaryButton("WhatsApp — הודעה מוכנה", level.color);
        Button sms = secondaryButton("SMS — הודעה מוכנה");
        Button call = secondaryButton("חייג ל־" + c.name);
        box.addView(wa); addDialogSpace(box); box.addView(sms); addDialogSpace(box); box.addView(call);
        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("ביטול", null).create();
        wa.setOnClickListener(v -> { d.dismiss(); openWhatsApp(c.phone, message); });
        sms.setOnClickListener(v -> { d.dismiss(); openSms(c.phone, message); });
        call.setOnClickListener(v -> { d.dismiss(); openDialer(c.phone); });
        d.show();
    }

    private void showPeopleManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("האנשים שלי", 22, Typeface.BOLD));
        box.addView(dialogText("רק אנשים שאתה מוסיף נמצאים כאן. הראשון מסומן כראשי. אפשר לקבוע לכל אדם באילו דרגות הוא יופיע.", 13, Typeface.NORMAL));
        if (config.contacts.isEmpty()) box.addView(dialogText("עדיין לא הוספת אנשים.", 15, Typeface.NORMAL));
        else {
            for (AppConfig.SupportContact c : config.contacts) {
                Button row = secondaryButton((c == config.primaryContact() ? "★ " : "") + c.name + " · " + c.role + " · " + levelSummary(c));
                row.setOnClickListener(v -> editContact(c));
                box.addView(row); addDialogSpace(box);
            }
        }
        Button add = primaryButton(config.contacts.size() >= MAX_CONTACTS ? "המעגל מלא" : "＋ הוסף אדם", titleColor);
        add.setEnabled(config.contacts.size() < MAX_CONTACTS);
        box.addView(add);
        addDialogSpace(box);
        Button clear = secondaryButton("נקה את המעגל הפרטי מהמכשיר");
        clear.setEnabled(!config.contacts.isEmpty());
        box.addView(clear);
        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("סיום", null).create();
        add.setOnClickListener(v -> { d.dismiss(); chooseAddMethod(); });
        clear.setOnClickListener(v -> {
            d.dismiss();
            new AlertDialog.Builder(this)
                    .setTitle("למחוק את כל האנשים מהאפליקציה?")
                    .setMessage("המחיקה היא רק מהאפליקציה הזו ולא מפנקס אנשי הקשר של הטלפון.")
                    .setPositiveButton("מחק", (x,y) -> { config.clearPersonalContacts(); rebuild(); })
                    .setNegativeButton("ביטול", null)
                    .show();
        });
        d.show();
    }

    private String levelSummary(AppConfig.SupportContact c) {
        String s = "";
        if (c.green) s += "🟢";
        if (c.yellow) s += "🟡";
        if (c.red) s += "🔴";
        return s.isEmpty() ? "לא פעיל" : s;
    }

    private void chooseAddMethod() {
        new AlertDialog.Builder(this)
                .setTitle("הוסף אדם")
                .setItems(new String[]{"בחירה מאנשי הקשר", "הזנה ידנית"}, (d, which) -> {
                    if (which == 0) pickContact(); else addContactManually();
                })
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void editContact(AppConfig.SupportContact c) {
        LinearLayout box = dialogColumn();
        box.addView(dialogText(c.name, 22, Typeface.BOLD));
        EditText role = input("תפקיד/קשר — למשל משפחה, חבר, חבר מהיחידה, מטפל", c.role, InputType.TYPE_CLASS_TEXT);
        box.addView(role);
        CheckBox green = check("🟢 יופיע כשמשהו מתחיל לעלות", c.green);
        CheckBox yellow = check("🟡 יופיע כשקשה לי עכשיו", c.yellow);
        CheckBox red = check("🔴 יופיע כשצריך עזרה עכשיו", c.red);
        box.addView(green); box.addView(yellow); box.addView(red);
        Button primary = secondaryButton(c == config.primaryContact() ? "★ זה איש הקשר הראשי" : "קבע כאיש קשר ראשי");
        primary.setEnabled(c != config.primaryContact());
        box.addView(primary); addDialogSpace(box);
        Button coordinate = secondaryButton("שלח הודעת תיאום מראש");
        box.addView(coordinate); addDialogSpace(box);
        Button remove = secondaryButton("הסר מהמעגל");
        box.addView(remove);

        AlertDialog d = new AlertDialog.Builder(this)
                .setView(box)
                .setPositiveButton("שמור", null)
                .setNegativeButton("סיום", null)
                .create();
        d.setOnShowListener(x -> {
            d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                if (!green.isChecked() && !yellow.isChecked() && !red.isChecked()) {
                    Toast.makeText(this, "בחר לפחות רמה אחת.", Toast.LENGTH_LONG).show(); return;
                }
                c.role = role.getText().toString().trim().isEmpty() ? "אדם קרוב" : role.getText().toString().trim();
                c.green = green.isChecked(); c.yellow = yellow.isChecked(); c.red = red.isChecked();
                config.save(); d.dismiss(); rebuild();
            });
            primary.setOnClickListener(v -> { config.makePrimary(c.id); d.dismiss(); rebuild(); });
            coordinate.setOnClickListener(v -> openWhatsApp(c.phone, coordinationMessage()));
            remove.setOnClickListener(v -> {
                d.dismiss();
                new AlertDialog.Builder(this).setTitle("להסיר את " + c.name + "?")
                        .setPositiveButton("הסר", (a,b) -> { config.removeContact(c.id); rebuild(); })
                        .setNegativeButton("ביטול", null).show();
            });
        });
        d.show();
    }

    private String coordinationMessage() {
        return "אני מגדיר/ה אותך במעגל התמיכה שלי באפליקציה ‘לא מחכים לקצה’. אם תקבל/י ממני הודעה עם 🟢, 🟡 או 🔴, הדבר העיקרי שאני מבקש/ת הוא ליצור איתי קשר ולהיות איתי לפי מה שסיכמנו מראש. לא חייבים לפתור או לחקור — קודם להיות בקשר.";
    }

    private void showOfficialManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("עזרה רשמית", 22, Typeface.BOLD));
        box.addView(dialogText("אלה קווים נפרדים מהמעגל הפרטי. אתה מחליט מה יוצג באפליקציה.", 13, Typeface.NORMAL));
        for (AppConfig.OfficialService s : config.services) {
            CheckBox cb = check(s.name + " — " + s.phone + (s.note.isEmpty() ? "" : "\n" + s.note), s.enabled);
            cb.setOnCheckedChangeListener((buttonView, isChecked) -> { s.enabled = isChecked; config.save(); });
            box.addView(cb);
        }
        new AlertDialog.Builder(this).setView(box).setPositiveButton("סיום", (d,w) -> rebuild()).show();
    }

    private void chooseOfficialService() {
        List<AppConfig.OfficialService> enabled = config.enabledServices();
        if (enabled.isEmpty()) {
            new AlertDialog.Builder(this).setTitle("לא הופעלו קווי סיוע")
                    .setMessage("אפשר לבחור אילו קווים רשמיים יוצגו.")
                    .setPositiveButton("בחירה", (d,w) -> showOfficialManager())
                    .setNegativeButton("חזרה", null).show();
            return;
        }
        String[] rows = new String[enabled.size()];
        for (int i = 0; i < enabled.size(); i++) rows[i] = enabled.get(i).name + " — " + enabled.get(i).phone;
        new AlertDialog.Builder(this).setTitle("קו סיוע")
                .setItems(rows, (d, which) -> showOfficialService(enabled.get(which)))
                .setNeutralButton("ניהול הרשימה", (d,w) -> showOfficialManager())
                .setNegativeButton("חזרה", null).show();
    }

    private void showOfficialService(AppConfig.OfficialService s) {
        LinearLayout box = dialogColumn();
        box.addView(dialogText(s.name, 22, Typeface.BOLD));
        box.addView(dialogText(s.note, 14, Typeface.NORMAL));
        Button call = primaryButton("חייג " + s.phone, Level.RED.color);
        box.addView(call);
        Button wa = null;
        if (!s.whatsapp.isEmpty()) {
            addDialogSpace(box);
            wa = secondaryButton("WhatsApp");
            box.addView(wa);
        }
        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        call.setOnClickListener(v -> { d.dismiss(); openDialer(s.phone); });
        if (wa != null) {
            Button finalWa = wa;
            finalWa.setOnClickListener(v -> { d.dismiss(); openWhatsApp(s.whatsapp, "שלום, אני מבקש/ת קשר ותמיכה."); });
        }
        d.show();
    }

    private void chooseRedFirst() {
        java.util.ArrayList<String> labels = new java.util.ArrayList<>();
        java.util.ArrayList<String> values = new java.util.ArrayList<>();
        for (AppConfig.SupportContact c : config.contacts) {
            labels.add("אדם: " + c.name + " · " + c.role);
            values.add("contact:" + c.id);
        }
        for (AppConfig.OfficialService s : config.enabledServices()) {
            labels.add("קו סיוע: " + s.name + " · " + s.phone);
            values.add("official:" + s.id);
        }
        if (labels.isEmpty()) {
            new AlertDialog.Builder(this).setTitle("צריך קודם להגדיר יעד")
                    .setItems(new String[]{"הוסף אדם", "הפעל קו סיוע"}, (d,which) -> { if(which==0) chooseAddMethod(); else showOfficialManager(); })
                    .show();
            return;
        }
        new AlertDialog.Builder(this).setTitle("מה יופיע ראשון באדום?")
                .setItems(labels.toArray(new String[0]), (d,which) -> { config.redFirst = values.get(which); config.save(); Toast.makeText(this, "נשמר.", Toast.LENGTH_SHORT).show(); rebuild(); })
                .setNegativeButton("ביטול", null).show();
    }

    private void showMessageManager() {
        new AlertDialog.Builder(this).setTitle("איזו הודעה לערוך?")
                .setItems(new String[]{"🟢 משהו מתחיל לעלות", "🟡 קשה לי עכשיו", "🔴 צריך עזרה עכשיו"}, (d,which) -> {
                    editMessage(which == 0 ? Level.GREEN : which == 1 ? Level.YELLOW : Level.RED);
                }).setNegativeButton("חזרה", null).show();
    }

    private void editMessage(Level level) {
        EditText e = input("הודעה מוכנה", config.messageFor(level), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        e.setMinLines(4); e.setGravity(Gravity.TOP | Gravity.RIGHT);
        LinearLayout box = dialogColumn();
        box.addView(dialogText(level.symbol + " " + level.title, 20, Typeface.BOLD));
        box.addView(dialogText("ערוך בזמן רגוע. ההודעה תוצג לך שוב לפני פתיחת WhatsApp/SMS.", 13, Typeface.NORMAL));
        box.addView(e);
        new AlertDialog.Builder(this).setView(box)
                .setPositiveButton("שמור", (d,w) -> {
                    String value = e.getText().toString().trim();
                    if (value.isEmpty()) return;
                    if (level == Level.GREEN) config.greenMessage = value;
                    else if (level == Level.YELLOW) config.yellowMessage = value;
                    else config.redMessage = value;
                    config.save();
                })
                .setNegativeButton("ביטול", null).show();
    }

    private void showEmergencyOptions() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("שירותי חירום", 22, Typeface.BOLD));
        box.addView(dialogText("אם נדרשת עזרה רפואית או ביטחונית מיידית, אפשר לפתוח את החייגן לשירות המתאים.", 14, Typeface.NORMAL));
        Button mda = primaryButton("מד״א — 101", Level.RED.color);
        Button police = secondaryButton("משטרה — 100");
        box.addView(mda); addDialogSpace(box); box.addView(police);
        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        mda.setOnClickListener(v -> { d.dismiss(); openDialer("101"); });
        police.setOnClickListener(v -> { d.dismiss(); openDialer("100"); });
        d.show();
    }

    private void showFirstSetup() {
        new AlertDialog.Builder(this)
                .setTitle("מכינים את הכפתור בזמן רגוע")
                .setMessage("הוסף לפחות אדם אחד שאתה סומך עליו. אפשר לבחור מהטלפון או להזין מספר ידנית. רק האנשים שתבחר נשמרים באפליקציה.")
                .setPositiveButton("הוסף אדם", (d,w) -> chooseAddMethod())
                .setNeutralButton("בדוק קווי סיוע", (d,w) -> showOfficialManager())
                .setNegativeButton("אחר כך", null)
                .show();
    }

    private void pickContact() {
        if (config.contacts.size() >= MAX_CONTACTS) { Toast.makeText(this, "הגעת למספר המרבי של אנשי קשר.", Toast.LENGTH_LONG).show(); return; }
        Intent intent = new Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI);
        try { startActivityForResult(intent, REQUEST_PICK_CONTACT); }
        catch (ActivityNotFoundException e) { addContactManually(); }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_PICK_CONTACT || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri = data.getData();
        String[] projection = { ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER };
        try (Cursor cursor = getContentResolver().query(uri, projection, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int ni = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME);
                int pi = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER);
                String name = ni >= 0 ? cursor.getString(ni) : "איש קשר";
                String phone = pi >= 0 ? cursor.getString(pi) : "";
                addContact(name, phone);
            }
        } catch (Exception e) { Toast.makeText(this, "לא הצלחתי לקרוא את איש הקשר. אפשר להזין ידנית.", Toast.LENGTH_LONG).show(); }
    }

    private void addContactManually() {
        LinearLayout box = dialogColumn();
        EditText name = input("שם", "", InputType.TYPE_CLASS_TEXT);
        EditText phone = input("מספר טלפון", "", InputType.TYPE_CLASS_PHONE);
        EditText role = input("קשר/תפקיד (אופציונלי)", "", InputType.TYPE_CLASS_TEXT);
        box.addView(name); addDialogSpace(box); box.addView(phone); addDialogSpace(box); box.addView(role);
        AlertDialog d = new AlertDialog.Builder(this).setTitle("הוספת אדם ידנית").setView(box)
                .setPositiveButton("הוסף", null).setNegativeButton("ביטול", null).create();
        d.setOnShowListener(x -> d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String n = name.getText().toString().trim(); String p = phone.getText().toString().trim();
            if (n.isEmpty() || digitsOnly(p).length() < 7) { Toast.makeText(this, "צריך שם ומספר טלפון תקין.", Toast.LENGTH_LONG).show(); return; }
            if (isDuplicate(p)) { Toast.makeText(this, "המספר כבר נמצא במעגל.", Toast.LENGTH_LONG).show(); return; }
            AppConfig.SupportContact c = new AppConfig.SupportContact("", n, p, role.getText().toString(), true, true, true);
            config.contacts.add(c);
            if (config.contacts.size() == 1) config.redFirst = "contact:" + c.id;
            config.save(); d.dismiss(); rebuild();
        }));
        d.show();
    }

    private void addContact(String name, String phone) {
        if (phone == null || digitsOnly(phone).length() < 7) { Toast.makeText(this, "לא נמצא מספר תקין.", Toast.LENGTH_LONG).show(); return; }
        if (isDuplicate(phone)) { Toast.makeText(this, "המספר כבר נמצא במעגל.", Toast.LENGTH_LONG).show(); return; }
        AppConfig.SupportContact c = new AppConfig.SupportContact("", name, phone, "אדם קרוב", true, true, true);
        config.contacts.add(c);
        if (config.contacts.size() == 1) config.redFirst = "contact:" + c.id;
        config.save(); rebuild();
    }

    private boolean isDuplicate(String phone) {
        String d = normalizeComparable(phone);
        for (AppConfig.SupportContact c : config.contacts) if (normalizeComparable(c.phone).equals(d)) return true;
        return false;
    }

    private void openWhatsApp(String phone, String message) {
        String normalized = normalizeForWhatsApp(phone);
        if (normalized.isEmpty()) { Toast.makeText(this, "מספר הטלפון אינו תקין ל־WhatsApp.", Toast.LENGTH_LONG).show(); return; }
        Uri uri = Uri.parse("https://wa.me/" + normalized + "?text=" + Uri.encode(message));
        Intent direct = new Intent(Intent.ACTION_VIEW, uri); direct.setPackage("com.whatsapp");
        try { startActivity(direct); return; } catch (ActivityNotFoundException ignored) { }
        Intent business = new Intent(Intent.ACTION_VIEW, uri); business.setPackage("com.whatsapp.w4b");
        try { startActivity(business); return; } catch (ActivityNotFoundException ignored) { }
        try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "WhatsApp אינו זמין. נסה SMS או שיחה.", Toast.LENGTH_LONG).show(); }
    }

    private void openSms(String phone, String message) {
        Intent i = new Intent(Intent.ACTION_SENDTO); i.setData(Uri.parse("smsto:" + Uri.encode(phone))); i.putExtra("sms_body", message);
        try { startActivity(i); } catch (ActivityNotFoundException e) { Toast.makeText(this, "לא נמצאה אפליקציית SMS.", Toast.LENGTH_LONG).show(); }
    }

    private void openDialer(String phone) {
        try { startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(phone)))); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "לא נמצאה אפליקציית חיוג.", Toast.LENGTH_LONG).show(); }
    }

    private String normalizeForWhatsApp(String phone) {
        String d = digitsOnly(phone);
        if (d.startsWith("00")) d = d.substring(2);
        if (d.startsWith("0") && d.length() >= 9) d = "972" + d.substring(1);
        return d;
    }

    private String normalizeComparable(String phone) {
        String d = digitsOnly(phone);
        if (d.startsWith("972") && d.length() > 3) d = "0" + d.substring(3);
        return d;
    }

    private String digitsOnly(String s) { return s == null ? "" : s.replaceAll("[^0-9]", ""); }
    private String maskPhone(String p) { String d = digitsOnly(p); return d.length() <= 4 ? d : "•••" + d.substring(d.length()-4); }

    private CheckBox check(String label, boolean value) {
        CheckBox c = new CheckBox(this); c.setText(label); c.setTextColor(textColor); c.setTextSize(15); c.setChecked(value); c.setMinHeight(dp(52)); return c;
    }

    private EditText input(String hint, String value, int type) {
        EditText e = new EditText(this); e.setHint(hint); e.setText(value); e.setInputType(type); e.setTextColor(textColor); e.setHintTextColor(subTextColor); e.setTextSize(15); e.setMinHeight(dp(52)); e.setPadding(dp(12), dp(10), dp(12), dp(10)); e.setBackground(roundRect(cardColor, Color.rgb(180,205,215), 1, 12)); return e;
    }

    private TextView sectionLabel(String s) { TextView t = text(s, 14, subTextColor, Typeface.BOLD); t.setGravity(Gravity.RIGHT); return t; }

    private View infoCard(String headline, String body) {
        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL); box.setPadding(dp(16), dp(15), dp(16), dp(15)); box.setBackground(roundRect(cardColor, Color.rgb(190,215,225), 1, 20));
        box.addView(text(headline, 19, textColor, Typeface.BOLD)); TextView b = text(body, 14, subTextColor, Typeface.NORMAL); b.setPadding(0,dp(5),0,0); box.addView(b); return box;
    }

    private Button primaryButton(String label, int color) {
        Button b = new Button(this); b.setAllCaps(false); b.setText(label); b.setTextSize(16); b.setTypeface(Typeface.DEFAULT, Typeface.BOLD); b.setTextColor(Color.WHITE); b.setMinHeight(dp(56)); b.setBackground(roundRect(color, Color.TRANSPARENT, 0, 15)); return b;
    }

    private Button secondaryButton(String label) {
        Button b = new Button(this); b.setAllCaps(false); b.setText(label); b.setTextSize(15); b.setTypeface(Typeface.DEFAULT, Typeface.BOLD); b.setTextColor(textColor); b.setGravity(Gravity.CENTER); b.setPadding(dp(12), dp(10), dp(12), dp(10)); b.setMinHeight(dp(56)); b.setBackground(roundRect(cardColor, Color.rgb(190,215,225), 1, 15)); return b;
    }

    private LinearLayout dialogColumn() {
        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL); box.setPadding(dp(22), dp(20), dp(22), dp(10)); box.setLayoutDirection(View.LAYOUT_DIRECTION_RTL); return box;
    }

    private TextView dialogText(String value, int sp, int style) { TextView t = text(value, sp, textColor, style); t.setPadding(0,dp(4),0,dp(8)); return t; }
    private TextView text(String value, int sp, int color, int style) { TextView t = new TextView(this); t.setText(value); t.setTextSize(sp); t.setTextColor(color); t.setTypeface(Typeface.DEFAULT, style); t.setLineSpacing(0,1.12f); return t; }
    private void addDialogSpace(LinearLayout box) { View v = new View(this); box.addView(v, new LinearLayout.LayoutParams(1, dp(8))); }
    private void addSpace(int x) { View v = new View(this); root.addView(v, new LinearLayout.LayoutParams(1, dp(x))); }
    private GradientDrawable roundRect(int fill, int stroke, int strokeWidthDp, int radiusDp) { GradientDrawable g = new GradientDrawable(); g.setColor(fill); g.setCornerRadius(dp(radiusDp)); if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) g.setStroke(dp(strokeWidthDp), stroke); return g; }
    private int dp(int v) { return Math.round(v * getResources().getDisplayMetrics().density); }
    private void rebuild() { config = AppConfig.load(this); configureColors(); buildScreen(); }
}
