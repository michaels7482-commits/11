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

    private static final String PRODUCT_NAME = "לא מחכים לקצה";
    private static final String PRODUCT_SUBTITLE = "הרמזור שלך לאנשים שאתה בוחר וסומך עליהם.";
    private static final String HOME_PROMPT = "מה הכי קרוב למה שאתה מרגיש עכשיו?";
    private static final String HOME_HINT = "לוחצים על צבע ובוחרים אדם שהגדרת מראש לאותה רמה. אף גוף רשמי לא מקבל את הלחיצה.";
    private static final String GREEN_DETAIL = "אני עוד בסדר, אבל לא רוצה להישאר עם זה לבד.";
    private static final String YELLOW_DETAIL = "אני צריך קשר בהקדם. לא חייבים לפתור — רק להיות איתי.";
    private static final String RED_DETAIL = "אני צריך שמישהו יחזור אליי עכשיו.";

    static final String ACTION_GREEN = "app.lomehakim.pilot.GREEN";
    static final String ACTION_YELLOW = "app.lomehakim.pilot.YELLOW";
    static final String ACTION_RED = "app.lomehakim.pilot.RED";

    enum Level {
        GREEN("🟢", "משהו מתחיל לעלות", Color.rgb(40, 145, 88)),
        YELLOW("🟡", "קשה לי עכשיו", Color.rgb(235, 179, 40)),
        RED("🔴", "צריך עזרה עכשיו", Color.rgb(190, 47, 47));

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
    private int housingColor;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);
        configureColors();
        buildScreen();

        if (!getPreferences(MODE_PRIVATE).contains("display_mode_accessible")) {
            root.post(this::showDisplayModeChoice);
        } else if (config.contacts.isEmpty()) {
            root.postDelayed(this::showFirstSetup, 450);
        }

        String action = getIntent() == null ? null : getIntent().getAction();
        if (getPreferences(MODE_PRIVATE).contains("display_mode_accessible")) openShortcutAction(action);
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bgColor = dark ? Color.rgb(14, 18, 22) : Color.rgb(245, 249, 250);
        cardColor = dark ? Color.rgb(30, 37, 43) : Color.WHITE;
        textColor = dark ? Color.rgb(245, 248, 250) : Color.rgb(24, 42, 54);
        subTextColor = dark ? Color.rgb(188, 201, 208) : Color.rgb(84, 105, 115);
        titleColor = dark ? Color.rgb(132, 198, 235) : Color.rgb(21, 82, 120);
        housingColor = dark ? Color.rgb(20, 24, 28) : Color.rgb(39, 45, 49);
        getWindow().setStatusBarColor(dark ? Color.rgb(9, 26, 38) : Color.rgb(21, 82, 120));
    }

    private boolean accessibleMode() {
        return getPreferences(MODE_PRIVATE).getBoolean("display_mode_accessible", false);
    }

    private void showDisplayModeChoice() {
        new AlertDialog.Builder(this)
                .setTitle("בחרו מצב תצוגה")
                .setMessage("אפשר לשנות את הבחירה בכל עת במסך הראשי.")
                .setPositiveButton("♿ מצב נגיש · כפתורים וטקסט גדולים", (d, w) -> saveDisplayMode(true))
                .setNegativeButton("מצב רגיל", (d, w) -> saveDisplayMode(false))
                .setCancelable(false)
                .show();
    }

    private void saveDisplayMode(boolean accessible) {
        getPreferences(MODE_PRIVATE).edit().putBoolean("display_mode_accessible", accessible).apply();
        buildScreen();
        if (config.contacts.isEmpty()) root.postDelayed(this::showFirstSetup, 350);
        openShortcutAction(getIntent() == null ? null : getIntent().getAction());
    }

    private void openShortcutAction(String action) {
        if (ACTION_GREEN.equals(action)) root.postDelayed(() -> handleLevel(Level.GREEN), 300);
        else if (ACTION_YELLOW.equals(action)) root.postDelayed(() -> handleLevel(Level.YELLOW), 300);
        else if (ACTION_RED.equals(action)) root.postDelayed(() -> handleLevel(Level.RED), 300);
        // A configuration change must not replay a shortcut action.
        if (getIntent() != null) getIntent().setAction(Intent.ACTION_MAIN);
    }

    private void buildScreen() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bgColor);

        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(24), dp(20), dp(30));
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(root, new ScrollView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView eyebrow = text("פיילוט קהילתי • הרמזור פונה רק לאנשים שלך", 12, subTextColor, Typeface.BOLD);
        eyebrow.setGravity(Gravity.CENTER);
        root.addView(eyebrow);

        TextView title = text(PRODUCT_NAME, 34, titleColor, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(5), 0, 0);
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = text(PRODUCT_SUBTITLE, 16, subTextColor, Typeface.NORMAL);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(dp(14), dp(4), dp(14), dp(14));
        root.addView(subtitle);

        TextView prompt = text(HOME_PROMPT, 20, textColor, Typeface.BOLD);
        prompt.setGravity(Gravity.CENTER);
        root.addView(prompt);

        TextView hint = text(HOME_HINT, 14, subTextColor, Typeface.NORMAL);
        hint.setGravity(Gravity.CENTER);
        hint.setPadding(dp(8), dp(5), dp(8), dp(14));
        root.addView(hint);

        root.addView(trafficLightPanel());

        addSpace(16);
        TextView trust = text("הצבעים = האנשים שלך בלבד. קווי סיוע וגורמי חירום נמצאים בנפרד למטה.", 13, subTextColor, Typeface.BOLD);
        trust.setGravity(Gravity.CENTER);
        trust.setPadding(dp(12), 0, dp(12), 0);
        root.addView(trust);

        addSpace(20);
        Button people = pillButton("👥 האנשים שלי  ·  " + config.contacts.size() + "/" + MAX_CONTACTS, titleColor, Color.WHITE);
        people.setOnClickListener(v -> showPeopleManager());
        root.addView(people);

        addSpace(10);
        Button displayMode = outlinedPillButton("♿ מצב תצוגה: " + (accessibleMode() ? "נגיש" : "רגיל") + " · שינוי");
        displayMode.setOnClickListener(v -> showDisplayModeChoice());
        root.addView(displayMode);

        addSpace(10);
        Button messages = outlinedPillButton("✍ ההודעות המוכנות שלי");
        messages.setOnClickListener(v -> showMessageManager());
        root.addView(messages);

        addSpace(24);
        TextView separate = text("עזרה מעבר למעגל שלי", 16, textColor, Typeface.BOLD);
        separate.setGravity(Gravity.CENTER);
        root.addView(separate);

        TextView separateHint = text("נפרד לגמרי מהרמזור. שום לחיצה בצבע לא נשלחת לכאן.", 13, subTextColor, Typeface.NORMAL);
        separateHint.setGravity(Gravity.CENTER);
        separateHint.setPadding(dp(10), dp(3), dp(10), dp(10));
        root.addView(separateHint);

        Button external = pillButton("☎ קווי תמיכה וחירום", Color.rgb(70, 92, 108), Color.WHITE);
        external.setOnClickListener(v -> showExternalSupportHub());
        root.addView(external);

        addSpace(20);
        TextView privacy = text("האנשים שלך נשמרים מוצפנים במכשיר בלבד • אין גישה מלאה לפנקס אנשי הקשר • אין חשבון • אין מעקב", 12, subTextColor, Typeface.NORMAL);
        privacy.setGravity(Gravity.CENTER);
        privacy.setPadding(dp(8), dp(8), dp(8), 0);
        root.addView(privacy);

        setContentView(scroll);
    }

    private View trafficLightPanel() {
        LinearLayout housing = new LinearLayout(this);
        housing.setOrientation(LinearLayout.VERTICAL);
        housing.setGravity(Gravity.CENTER);
        housing.setPadding(dp(22), dp(22), dp(22), dp(22));
        housing.setBackground(roundRect(housingColor, Color.rgb(20, 20, 20), 1, 38));
        housing.setElevation(dp(5));

        housing.addView(trafficCircle(Level.GREEN, "מתחיל\nלעלות"));
        addHousingSpace(housing, 14);
        housing.addView(trafficCircle(Level.YELLOW, "קשה לי\nעכשיו"));
        addHousingSpace(housing, 14);
        housing.addView(trafficCircle(Level.RED, "צריך עזרה\nעכשיו"));
        return housing;
    }

    private View trafficCircle(Level level, String shortLabel) {
        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setGravity(Gravity.CENTER);

        TextView circle = new TextView(this);
        circle.setText(shortLabel);
        circle.setTextSize(accessibleMode() ? 22 : 18);
        circle.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        circle.setGravity(Gravity.CENTER);
        circle.setPadding(dp(12), dp(12), dp(12), dp(12));
        circle.setTextColor(level == Level.YELLOW ? Color.rgb(55, 45, 20) : Color.WHITE);
        circle.setBackground(oval(level.color));
        circle.setElevation(dp(4));
        circle.setClickable(true);
        circle.setFocusable(true);
        circle.setContentDescription(level.title + ". " + detailFor(level) + ". " + countLabel(level));
        circle.setOnClickListener(v -> handleLevel(level));

        int circleSize = accessibleMode() ? 164 : 136;
        LinearLayout.LayoutParams circleLp = new LinearLayout.LayoutParams(dp(circleSize), dp(circleSize));
        circleLp.gravity = Gravity.CENTER;
        wrap.addView(circle, circleLp);

        TextView count = text(countLabel(level), 12, Color.rgb(218, 225, 229), Typeface.BOLD);
        count.setGravity(Gravity.CENTER);
        count.setPadding(0, dp(7), 0, 0);
        wrap.addView(count);
        return wrap;
    }

    private String countLabel(Level level) {
        int n = config.contactsFor(level).size();
        if (n == 0) return "עוד לא הוגדר אדם";
        if (n == 1) return "אדם אחד מוגדר כאן";
        return n + " אנשים מוגדרים כאן";
    }

    private String detailFor(Level level) {
        if (level == Level.GREEN) return GREEN_DETAIL;
        if (level == Level.YELLOW) return YELLOW_DETAIL;
        return RED_DETAIL;
    }

    private void handleLevel(Level level) {
        List<AppConfig.SupportContact> eligible = config.contactsFor(level);
        if (eligible.isEmpty()) {
            showNoPersonalContact(level);
            return;
        }
        if (eligible.size() == 1) {
            showSendOptions(eligible.get(0), level);
            return;
        }
        choosePersonalContact(level);
    }

    private void showNoPersonalContact(Level level) {
        new AlertDialog.Builder(this)
                .setTitle(level.symbol + " " + level.title)
                .setMessage("עדיין לא הגדרת אדם לכפתור הזה. הרמזור פונה רק לאנשים שאתה בוחר בעצמך.")
                .setPositiveButton("הוסף אדם", (d, w) -> showPeopleManager())
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void choosePersonalContact(Level level) {
        List<AppConfig.SupportContact> eligible = config.contactsFor(level);
        String[] rows = new String[eligible.size()];
        for (int i = 0; i < eligible.size(); i++) {
            AppConfig.SupportContact c = eligible.get(i);
            rows[i] = (i == 0 ? "★ " : "") + c.name + " · " + c.role + " · " + maskPhone(c.phone);
        }
        new AlertDialog.Builder(this)
                .setTitle(level.symbol + " למי מהאנשים שלך?")
                .setItems(rows, (d, which) -> showSendOptions(eligible.get(which), level))
                .setNeutralButton("ניהול האנשים", (d, w) -> showPeopleManager())
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showSendOptions(AppConfig.SupportContact c, Level level) {
        String message = level.symbol + " " + level.title + "\n" + config.messageFor(level);
        LinearLayout box = dialogColumn();
        box.addView(dialogText(level.symbol + "  " + level.title, 22, Typeface.BOLD));
        box.addView(dialogText("עבור: " + c.name + " · " + c.role, 14, Typeface.BOLD));
        box.addView(dialogText("ההודעה מוכנה. שום דבר לא נשלח עד שאתה בוחר WhatsApp, SMS או חיוג.", 13, Typeface.NORMAL));

        TextView preview = dialogText(message, 15, Typeface.NORMAL);
        preview.setPadding(dp(14), dp(12), dp(14), dp(12));
        preview.setBackground(roundRect(bgColor, Color.TRANSPARENT, 0, 16));
        box.addView(preview);
        addDialogSpace(box);

        Button wa = primaryButton("WhatsApp — הודעה מוכנה", level.color);
        Button sms = secondaryButton("SMS — הודעה מוכנה");
        Button call = secondaryButton("חייג ל־" + c.name);
        box.addView(wa);
        addDialogSpace(box);
        box.addView(sms);
        addDialogSpace(box);
        box.addView(call);

        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("ביטול", null).create();
        wa.setOnClickListener(v -> { d.dismiss(); openWhatsApp(c.phone, message); });
        sms.setOnClickListener(v -> { d.dismiss(); openSms(c.phone, message); });
        call.setOnClickListener(v -> { d.dismiss(); openDialer(c.phone); });
        d.show();
    }

    private void showPeopleManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("האנשים שלי", 22, Typeface.BOLD));
        box.addView(dialogText("כל אדם יכול להיות בירוק, בצהוב, באדום — או בכמה צבעים. רק אנשים שאתה מוסיף נמצאים כאן.", 13, Typeface.NORMAL));

        if (config.contacts.isEmpty()) {
            box.addView(dialogText("עוד לא הוספת אנשים.", 15, Typeface.NORMAL));
        } else {
            for (AppConfig.SupportContact c : config.contacts) {
                Button row = secondaryButton((c == config.primaryContact() ? "★ " : "") + c.name + " · " + c.role + " · " + levelSummary(c));
                row.setOnClickListener(v -> editContact(c));
                box.addView(row);
                addDialogSpace(box);
            }
        }

        Button addPhone = primaryButton(config.contacts.size() >= MAX_CONTACTS ? "המעגל מלא" : "＋ הוסף מאנשי הקשר בטלפון", titleColor);
        addPhone.setEnabled(config.contacts.size() < MAX_CONTACTS);
        Button addManual = secondaryButton("＋ הוסף מספר ידנית");
        addManual.setEnabled(config.contacts.size() < MAX_CONTACTS);
        box.addView(addPhone);
        addDialogSpace(box);
        box.addView(addManual);

        if (!config.contacts.isEmpty()) {
            addDialogSpace(box);
            Button clear = secondaryButton("נקה את המעגל הפרטי מהמכשיר");
            box.addView(clear);
            clear.setOnClickListener(v -> {
                new AlertDialog.Builder(this)
                        .setTitle("למחוק את כל האנשים מהאפליקציה?")
                        .setMessage("המחיקה היא רק מהאפליקציה הזו ולא מפנקס אנשי הקשר בטלפון.")
                        .setPositiveButton("מחק", (x, y) -> {
                            if (config.clearPersonalContacts()) {
                                Toast.makeText(this, "המעגל נוקה.", Toast.LENGTH_SHORT).show();
                                rebuild();
                            } else {
                                Toast.makeText(this, "לא הצלחתי לשמור את המחיקה. נסה שוב.", Toast.LENGTH_LONG).show();
                            }
                        })
                        .setNegativeButton("ביטול", null)
                        .show();
            });
        }

        AlertDialog d = new AlertDialog.Builder(this).setView(box).setNegativeButton("סיום", null).create();
        addPhone.setOnClickListener(v -> { d.dismiss(); pickContact(); });
        addManual.setOnClickListener(v -> { d.dismiss(); addContactManually("", ""); });
        d.show();
    }

    private String levelSummary(AppConfig.SupportContact c) {
        String s = "";
        if (c.green) s += "🟢";
        if (c.yellow) s += "🟡";
        if (c.red) s += "🔴";
        return s.isEmpty() ? "לא פעיל" : s;
    }

    private void editContact(AppConfig.SupportContact c) {
        LinearLayout box = dialogColumn();
        box.addView(dialogText(c.name, 22, Typeface.BOLD));
        box.addView(dialogText("באילו כפתורי רמזור האדם הזה יופיע?", 14, Typeface.BOLD));

        EditText role = input("קשר/תפקיד — למשל משפחה, חבר, חבר מהיחידה, מטפל", c.role, InputType.TYPE_CLASS_TEXT);
        box.addView(role);
        addDialogSpace(box);

        CheckBox green = check("🟢 משהו מתחיל לעלות", c.green);
        CheckBox yellow = check("🟡 קשה לי עכשיו", c.yellow);
        CheckBox red = check("🔴 צריך עזרה עכשיו", c.red);
        box.addView(green);
        box.addView(yellow);
        box.addView(red);

        Button primary = secondaryButton(c == config.primaryContact() ? "★ זה האדם הראשי שלי" : "קבע כאדם ראשי");
        primary.setEnabled(c != config.primaryContact());
        box.addView(primary);
        addDialogSpace(box);

        Button coordinate = secondaryButton("שלח הודעת תיאום מראש");
        Button remove = secondaryButton("הסר מהמעגל");
        box.addView(coordinate);
        addDialogSpace(box);
        box.addView(remove);

        AlertDialog d = new AlertDialog.Builder(this)
                .setView(box)
                .setPositiveButton("שמור", null)
                .setNegativeButton("סיום", null)
                .create();

        d.setOnShowListener(x -> {
            d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                if (!green.isChecked() && !yellow.isChecked() && !red.isChecked()) {
                    Toast.makeText(this, "בחר לפחות צבע אחד.", Toast.LENGTH_LONG).show();
                    return;
                }
                String oldRole = c.role;
                boolean oldG = c.green, oldY = c.yellow, oldR = c.red;
                c.role = role.getText().toString().trim().isEmpty() ? "אדם קרוב" : role.getText().toString().trim();
                c.green = green.isChecked();
                c.yellow = yellow.isChecked();
                c.red = red.isChecked();
                if (!config.save()) {
                    c.role = oldRole; c.green = oldG; c.yellow = oldY; c.red = oldR;
                    Toast.makeText(this, "לא הצלחתי לשמור את השינוי. נסה שוב.", Toast.LENGTH_LONG).show();
                    return;
                }
                d.dismiss();
                rebuild();
            });
            primary.setOnClickListener(v -> { config.makePrimary(c.id); d.dismiss(); rebuild(); });
            coordinate.setOnClickListener(v -> openWhatsApp(c.phone, coordinationMessage()));
            remove.setOnClickListener(v -> {
                d.dismiss();
                new AlertDialog.Builder(this)
                        .setTitle("להסיר את " + c.name + "?")
                        .setPositiveButton("הסר", (a, b) -> { config.removeContact(c.id); rebuild(); })
                        .setNegativeButton("ביטול", null)
                        .show();
            });
        });
        d.show();
    }

    private String coordinationMessage() {
        return "אני מגדיר/ה אותך במעגל התמיכה שלי באפליקציה ‘לא מחכים לקצה’. אם תקבל/י ממני הודעה עם 🟢, 🟡 או 🔴, הדבר העיקרי שאני מבקש/ת הוא ליצור איתי קשר ולהיות איתי לפי מה שסיכמנו מראש. לא חייבים לפתור או לחקור — קודם להיות בקשר.";
    }

    private void showMessageManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("ההודעות המוכנות שלי", 22, Typeface.BOLD));
        box.addView(dialogText("אפשר לערוך בזמן רגוע. ההודעה נפתחת אצל האדם שבחרת ורק אז אתה שולח.", 13, Typeface.NORMAL));

        EditText green = multiline("🟢 הודעת ירוק", config.greenMessage);
        EditText yellow = multiline("🟡 הודעת צהוב", config.yellowMessage);
        EditText red = multiline("🔴 הודעת אדום", config.redMessage);
        box.addView(green); addDialogSpace(box);
        box.addView(yellow); addDialogSpace(box);
        box.addView(red);

        new AlertDialog.Builder(this)
                .setView(box)
                .setPositiveButton("שמור", (d, w) -> {
                    String oldG = config.greenMessage, oldY = config.yellowMessage, oldR = config.redMessage;
                    config.greenMessage = nonEmpty(green.getText().toString(), oldG);
                    config.yellowMessage = nonEmpty(yellow.getText().toString(), oldY);
                    config.redMessage = nonEmpty(red.getText().toString(), oldR);
                    if (!config.save()) {
                        config.greenMessage = oldG; config.yellowMessage = oldY; config.redMessage = oldR;
                        Toast.makeText(this, "לא הצלחתי לשמור. נסה שוב.", Toast.LENGTH_LONG).show();
                    } else {
                        Toast.makeText(this, "ההודעות נשמרו.", Toast.LENGTH_SHORT).show();
                    }
                })
                .setNegativeButton("ביטול", null)
                .show();
    }

    private void showExternalSupportHub() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("עזרה מעבר למעגל שלי", 22, Typeface.BOLD));
        box.addView(dialogText("המסך הזה נפרד מהרמזור. רק בחירה מפורשת כאן פותחת קו תמיכה או חירום.", 13, Typeface.NORMAL));

        for (AppConfig.OfficialService s : config.enabledServices()) {
            Button b = secondaryButton("☎ " + s.name + " — " + s.phone);
            b.setOnClickListener(v -> showOfficialService(s));
            box.addView(b);
            addDialogSpace(box);
        }

        Button emergency = primaryButton("שירותי חירום", Level.RED.color);
        emergency.setOnClickListener(v -> showEmergencyOptions());
        box.addView(emergency);
        addDialogSpace(box);

        Button manage = secondaryButton("בחר אילו קווי תמיכה יוצגו כאן");
        manage.setOnClickListener(v -> showOfficialManager());
        box.addView(manage);

        new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).show();
    }

    private void showOfficialManager() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("קווי תמיכה חיצוניים", 22, Typeface.BOLD));
        box.addView(dialogText("הם לעולם לא מחוברים אוטומטית לצבעי הרמזור. כאן רק בוחרים מה יוצג במסך הנפרד.", 13, Typeface.NORMAL));
        for (AppConfig.OfficialService s : config.services) {
            CheckBox cb = check(s.name + " — " + s.phone + (s.note.isEmpty() ? "" : "\n" + s.note), s.enabled);
            cb.setOnCheckedChangeListener((buttonView, isChecked) -> {
                s.enabled = isChecked;
                if (!config.save()) Toast.makeText(this, "לא הצלחתי לשמור את הבחירה.", Toast.LENGTH_LONG).show();
            });
            box.addView(cb);
        }
        new AlertDialog.Builder(this).setView(box).setPositiveButton("סיום", (d, w) -> rebuild()).show();
    }

    private void showOfficialService(AppConfig.OfficialService s) {
        LinearLayout box = dialogColumn();
        box.addView(dialogText(s.name, 22, Typeface.BOLD));
        if (!s.note.isEmpty()) box.addView(dialogText(s.note, 13, Typeface.NORMAL));
        Button call = primaryButton("חייג — " + s.phone, Color.rgb(70, 92, 108));
        box.addView(call);
        AlertDialog d;
        if (!s.whatsapp.isEmpty()) {
            addDialogSpace(box);
            Button wa = secondaryButton("WhatsApp");
            box.addView(wa);
            d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
            wa.setOnClickListener(v -> { d.dismiss(); openWhatsApp(s.whatsapp, ""); });
        } else {
            d = new AlertDialog.Builder(this).setView(box).setNegativeButton("חזרה", null).create();
        }
        call.setOnClickListener(v -> { d.dismiss(); openDialer(s.phone); });
        d.show();
    }

    private void showEmergencyOptions() {
        LinearLayout box = dialogColumn();
        box.addView(dialogText("שירותי חירום", 22, Typeface.BOLD));
        box.addView(dialogText("גם כאן שום דבר לא מחויג אוטומטית — אתה בוחר.", 13, Typeface.NORMAL));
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
                .setTitle("מכינים את הרמזור בזמן רגוע")
                .setMessage("קודם מוסיפים אנשים שסומכים עליהם. אחרי ההוספה בוחרים באילו צבעים כל אדם יופיע. שום גוף רשמי לא מחובר לרמזור.")
                .setPositiveButton("מהטלפון", (d, w) -> pickContact())
                .setNeutralButton("הזנה ידנית", (d, w) -> addContactManually("", ""))
                .setNegativeButton("אחר כך", null)
                .show();
    }

    private void pickContact() {
        if (config.contacts.size() >= MAX_CONTACTS) {
            Toast.makeText(this, "הגעת למספר המרבי של אנשי קשר.", Toast.LENGTH_LONG).show();
            return;
        }
        Intent intent = new Intent(Intent.ACTION_PICK, ContactsContract.CommonDataKinds.Phone.CONTENT_URI);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivityForResult(intent, REQUEST_PICK_CONTACT);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצא בורר אנשי קשר. נפתח הזנה ידנית.", Toast.LENGTH_LONG).show();
            addContactManually("", "");
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_PICK_CONTACT || resultCode != RESULT_OK || data == null || data.getData() == null) return;

        Uri uri = data.getData();
        String name = "";
        String phone = "";
        String[] projection = {
                ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                ContactsContract.CommonDataKinds.Phone.NUMBER,
                ContactsContract.CommonDataKinds.Phone.NORMALIZED_NUMBER
        };

        try (Cursor cursor = getContentResolver().query(uri, projection, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) {
                int ni = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME);
                int pi = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NUMBER);
                int npi = cursor.getColumnIndex(ContactsContract.CommonDataKinds.Phone.NORMALIZED_NUMBER);
                if (ni >= 0 && cursor.getString(ni) != null) name = cursor.getString(ni).trim();
                if (pi >= 0 && cursor.getString(pi) != null) phone = cursor.getString(pi).trim();
                if (digitsOnly(phone).length() < 7 && npi >= 0 && cursor.getString(npi) != null) phone = cursor.getString(npi).trim();
            }
        } catch (Exception ignored) {
        }

        if (digitsOnly(phone).length() < 7) {
            Toast.makeText(this, "לא הצלחתי לקרוא את המספר מהטלפון. אפשר להשלים אותו ידנית.", Toast.LENGTH_LONG).show();
            addContactManually(name, phone);
            return;
        }
        if (name.isEmpty()) name = "איש קשר";
        addContact(name, phone, "אדם קרוב");
    }

    private void addContactManually(String preName, String prePhone) {
        LinearLayout box = dialogColumn();
        EditText name = input("שם", preName, InputType.TYPE_CLASS_TEXT);
        EditText phone = input("מספר טלפון", prePhone, InputType.TYPE_CLASS_PHONE);
        EditText role = input("קשר/תפקיד (אופציונלי)", "", InputType.TYPE_CLASS_TEXT);
        box.addView(name); addDialogSpace(box); box.addView(phone); addDialogSpace(box); box.addView(role);

        AlertDialog d = new AlertDialog.Builder(this)
                .setTitle("הוספת אדם")
                .setView(box)
                .setPositiveButton("הוסף", null)
                .setNegativeButton("ביטול", null)
                .create();

        d.setOnShowListener(x -> d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            String n = name.getText().toString().trim();
            String p = phone.getText().toString().trim();
            String r = role.getText().toString().trim();
            if (n.isEmpty() || digitsOnly(p).length() < 7) {
                Toast.makeText(this, "צריך שם ומספר טלפון תקין.", Toast.LENGTH_LONG).show();
                return;
            }
            if (isDuplicate(p)) {
                Toast.makeText(this, "המספר כבר נמצא במעגל.", Toast.LENGTH_LONG).show();
                return;
            }
            d.dismiss();
            addContact(n, p, r.isEmpty() ? "אדם קרוב" : r);
        }));
        d.show();
    }

    private void addContact(String name, String phone, String role) {
        if (config.contacts.size() >= MAX_CONTACTS) {
            Toast.makeText(this, "המעגל מלא.", Toast.LENGTH_LONG).show();
            return;
        }
        if (digitsOnly(phone).length() < 7) {
            Toast.makeText(this, "לא נמצא מספר תקין.", Toast.LENGTH_LONG).show();
            return;
        }
        if (isDuplicate(phone)) {
            Toast.makeText(this, "המספר כבר נמצא במעגל.", Toast.LENGTH_LONG).show();
            return;
        }

        AppConfig.SupportContact c = new AppConfig.SupportContact("", name, phone, role, true, true, true);
        config.contacts.add(c);
        if (!config.save()) {
            config.contacts.remove(c);
            Toast.makeText(this, "לא הצלחתי לשמור את איש הקשר במכשיר. נסה שוב.", Toast.LENGTH_LONG).show();
            return;
        }
        Toast.makeText(this, name + " נוסף. עכשיו בחר באילו צבעים הוא יופיע.", Toast.LENGTH_LONG).show();
        editContact(c);
    }

    private boolean isDuplicate(String phone) {
        String d = normalizeComparable(phone);
        for (AppConfig.SupportContact c : config.contacts) {
            if (normalizeComparable(c.phone).equals(d)) return true;
        }
        return false;
    }

    private void openWhatsApp(String phone, String message) {
        String normalized = normalizeForWhatsApp(phone);
        if (normalized.isEmpty()) {
            Toast.makeText(this, "מספר הטלפון אינו תקין ל־WhatsApp.", Toast.LENGTH_LONG).show();
            return;
        }
        Uri uri = Uri.parse("https://wa.me/" + normalized + (message.isEmpty() ? "" : "?text=" + Uri.encode(message)));
        Intent direct = new Intent(Intent.ACTION_VIEW, uri);
        direct.setPackage("com.whatsapp");
        try { startActivity(direct); return; } catch (ActivityNotFoundException ignored) { }

        Intent business = new Intent(Intent.ACTION_VIEW, uri);
        business.setPackage("com.whatsapp.w4b");
        try { startActivity(business); return; } catch (ActivityNotFoundException ignored) { }

        try { startActivity(new Intent(Intent.ACTION_VIEW, uri)); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "WhatsApp אינו זמין. נסה SMS או שיחה.", Toast.LENGTH_LONG).show(); }
    }

    private void openSms(String phone, String message) {
        Intent i = new Intent(Intent.ACTION_SENDTO);
        i.setData(Uri.parse("smsto:" + Uri.encode(phone)));
        i.putExtra("sms_body", message);
        try { startActivity(i); }
        catch (ActivityNotFoundException e) { Toast.makeText(this, "לא נמצאה אפליקציית SMS.", Toast.LENGTH_LONG).show(); }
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

    private String digitsOnly(String s) {
        return s == null ? "" : s.replaceAll("[^0-9]", "");
    }

    private String maskPhone(String p) {
        String d = digitsOnly(p);
        return d.length() <= 4 ? d : "•••" + d.substring(d.length() - 4);
    }

    private String nonEmpty(String value, String fallback) {
        String t = value == null ? "" : value.trim();
        return t.isEmpty() ? fallback : t;
    }

    private CheckBox check(String label, boolean value) {
        CheckBox c = new CheckBox(this);
        c.setText(label);
        c.setTextColor(textColor);
        c.setTextSize(15);
        c.setChecked(value);
        c.setMinHeight(dp(52));
        return c;
    }

    private EditText input(String hint, String value, int type) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setText(value);
        e.setInputType(type);
        e.setTextColor(textColor);
        e.setHintTextColor(subTextColor);
        e.setTextSize(15);
        e.setMinHeight(dp(52));
        e.setPadding(dp(12), dp(10), dp(12), dp(10));
        e.setBackground(roundRect(cardColor, Color.rgb(180, 205, 215), 1, 14));
        return e;
    }

    private EditText multiline(String hint, String value) {
        EditText e = input(hint, value, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        e.setMinLines(3);
        e.setGravity(Gravity.TOP | Gravity.START);
        return e;
    }

    private Button primaryButton(String label, int color) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(16);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(Color.WHITE);
        b.setMinHeight(dp(56));
        b.setPadding(dp(16), dp(10), dp(16), dp(10));
        b.setBackground(roundRect(color, Color.TRANSPARENT, 0, 28));
        return b;
    }

    private Button secondaryButton(String label) {
        return outlinedPillButton(label);
    }

    private Button pillButton(String label, int fill, int labelColor) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(16);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(labelColor);
        b.setMinHeight(dp(58));
        b.setPadding(dp(18), dp(11), dp(18), dp(11));
        b.setBackground(roundRect(fill, Color.TRANSPARENT, 0, 30));
        return b;
    }

    private Button outlinedPillButton(String label) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(15);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(textColor);
        b.setMinHeight(dp(56));
        b.setPadding(dp(14), dp(10), dp(14), dp(10));
        b.setBackground(roundRect(cardColor, Color.rgb(180, 205, 215), 1, 28));
        return b;
    }

    private LinearLayout dialogColumn() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(22), dp(20), dp(22), dp(10));
        box.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        return box;
    }

    private TextView dialogText(String value, int sp, int style) {
        TextView t = text(value, sp, textColor, style);
        t.setPadding(0, dp(4), 0, dp(8));
        return t;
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

    private void addDialogSpace(LinearLayout box) {
        View v = new View(this);
        box.addView(v, new LinearLayout.LayoutParams(1, dp(8)));
    }

    private void addHousingSpace(LinearLayout box, int amount) {
        View v = new View(this);
        box.addView(v, new LinearLayout.LayoutParams(1, dp(amount)));
    }

    private void addSpace(int amount) {
        View v = new View(this);
        root.addView(v, new LinearLayout.LayoutParams(1, dp(amount)));
    }

    private GradientDrawable roundRect(int fill, int stroke, int strokeWidthDp, int radiusDp) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(dp(radiusDp));
        if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) g.setStroke(dp(strokeWidthDp), stroke);
        return g;
    }

    private GradientDrawable oval(int fill) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(fill);
        g.setStroke(dp(3), Color.argb(70, 255, 255, 255));
        return g;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void rebuild() {
        config = AppConfig.load(this);
        configureColors();
        buildScreen();
    }
}
