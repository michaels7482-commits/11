package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

/** Focused entry point for distress use. */
public class HomeActivity extends Activity {
    private static final String PEER_SERVICE_URL = "https://halombulance.com/halom-bulance";
    private static final String DISTRIBUTION_CONTACT_TYPE = "none";
    private static final String DISTRIBUTION_CONTACT_LABEL = "יצירת קשר לקבלת האפליקציה";
    private static final String DISTRIBUTION_CONTACT_VALUE = "";

    private static final String UI_PREFS = "sos_home_ui";
    private static final String UI_THEME = "theme";
    private static final int THEME_DEVICE = 0;
    private static final int THEME_SKY = 1;
    private static final int THEME_CALM = 2;
    private static final int THEME_HIGH_CONTRAST = 3;

    private int bg;
    private int text;
    private int sub;
    private int housing;
    private int accent;
    private int themeVariant;
    private AppConfig config;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        String action = getIntent() == null ? null : getIntent().getAction();
        if (MainActivity.ACTION_RED.equals(action)) {
            startActivity(new Intent(this, QuickHelpActivity.class));
            finish();
            return;
        }

        config = AppConfig.load(this);
        themeVariant = getSharedPreferences(UI_PREFS, MODE_PRIVATE).getInt(UI_THEME, THEME_DEVICE);
        configureColors();
        setContentView(buildHome());
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;

        if (themeVariant == THEME_SKY) {
            bg = Color.rgb(240, 248, 252);
            text = Color.rgb(12, 42, 62);
            sub = Color.rgb(67, 98, 116);
            housing = Color.rgb(31, 43, 52);
            accent = Color.rgb(10, 92, 156);
        } else if (themeVariant == THEME_CALM) {
            bg = Color.rgb(241, 249, 247);
            text = Color.rgb(18, 55, 54);
            sub = Color.rgb(72, 105, 103);
            housing = Color.rgb(29, 45, 45);
            accent = Color.rgb(16, 105, 100);
        } else if (themeVariant == THEME_HIGH_CONTRAST) {
            bg = Color.rgb(5, 12, 18);
            text = Color.WHITE;
            sub = Color.rgb(218, 229, 235);
            housing = Color.rgb(12, 19, 25);
            accent = Color.rgb(121, 196, 246);
        } else {
            bg = dark ? Color.rgb(9, 26, 38) : Color.rgb(245, 249, 250);
            text = dark ? Color.rgb(243, 247, 248) : Color.rgb(16, 42, 58);
            sub = dark ? Color.rgb(181, 197, 205) : Color.rgb(70, 96, 111);
            housing = dark ? Color.rgb(15, 24, 31) : Color.rgb(34, 40, 45);
            accent = dark ? Color.rgb(116, 183, 227) : Color.rgb(14, 65, 108);
        }
        getWindow().setStatusBarColor(themeVariant == THEME_HIGH_CONTRAST
                ? Color.BLACK
                : Color.rgb(14, 65, 108));
    }

    private View buildHome() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bg);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setPadding(dp(20), dp(22), dp(20), dp(26));
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(root, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView eyebrow = label("לחיצה אחת כשאין מילים", 13, sub, Typeface.BOLD);
        eyebrow.setGravity(Gravity.CENTER);
        root.addView(eyebrow);

        TextView title = label("לא מחכים לקצה", 34, accent, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(4), 0, dp(4));
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = label("הרמזור שלך לאנשים שאתה בוחר וסומך עליהם.", 16, sub, Typeface.NORMAL);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(dp(12), 0, dp(12), dp(10));
        root.addView(subtitle);

        Button themeButton = compactButton("🎨 החלפת צבעים");
        themeButton.setOnClickListener(v -> showThemeMenu());
        LinearLayout.LayoutParams themeLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        themeLp.gravity = Gravity.CENTER;
        root.addView(themeButton, themeLp);

        root.addView(space(14));
        root.addView(buildChaklaka());
        root.addView(space(16));

        LinearLayout shell = new LinearLayout(this);
        shell.setOrientation(LinearLayout.VERTICAL);
        shell.setGravity(Gravity.CENTER);
        shell.setPadding(dp(14), dp(16), dp(14), dp(18));
        shell.setBackground(roundRect(housing, Color.argb(55, 255, 255, 255), 1, 38));
        shell.setElevation(dp(8));
        shell.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        shell.addView(levelButton(MainActivity.Level.GREEN, "משהו מתחיל לעלות", "אני רוצה קשר מוקדם"));
        shell.addView(space(14));
        shell.addView(levelButton(MainActivity.Level.YELLOW, "קשה לי עכשיו", "אני צריך קשר בהקדם"));
        shell.addView(space(14));
        shell.addView(levelButton(MainActivity.Level.RED, "צריך עזרה עכשיו", "שלח עזרה לאדם שהוגדר מראש"));

        LinearLayout.LayoutParams shellLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        shellLp.setMargins(dp(8), 0, dp(8), 0);
        root.addView(shell, shellLp);

        root.addView(space(16));
        TextView trust = label("הצבעים פונים רק לאנשים שלך. שום גוף רשמי או שירות עמיתים לא מקבל לחיצה אוטומטית.", 13, sub, Typeface.BOLD);
        trust.setGravity(Gravity.CENTER);
        trust.setPadding(dp(10), 0, dp(10), 0);
        root.addView(trust);

        root.addView(space(16));
        Button more = secondaryButton("🤝 עוד עזרה והגדרות");
        more.setOnClickListener(v -> showMoreHelpMenu());
        root.addView(more, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        root.addView(space(12));
        TextView publicBenefit = label("מיועד לטובת כולם • ללא פרסומות וללא מעקב", 12, sub, Typeface.NORMAL);
        publicBenefit.setGravity(Gravity.CENTER);
        root.addView(publicBenefit);
        return scroll;
    }

    private View buildChaklaka() {
        LinearLayout block = new LinearLayout(this);
        block.setOrientation(LinearLayout.VERTICAL);
        block.setGravity(Gravity.CENTER);
        block.setPadding(dp(8), dp(4), dp(8), dp(4));

        TextView lens = new TextView(this);
        lens.setGravity(Gravity.CENTER);
        lens.setText("מוכן");
        lens.setTextSize(22);
        lens.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        lens.setTextColor(Color.WHITE);
        lens.setBackground(chaklakaLens());
        lens.setElevation(dp(14));
        lens.setClickable(false);
        lens.setFocusable(true);
        lens.setContentDescription("צקלקה. מצב המערכת: מוכן להפעלה. החיווי יציב ואינו מהבהב.");

        LinearLayout.LayoutParams lensLp = new LinearLayout.LayoutParams(dp(138), dp(138));
        lensLp.gravity = Gravity.CENTER;
        block.addView(lens, lensLp);

        TextView name = label("צקלקה • מצב נוכחי: מוכן", 13, sub, Typeface.BOLD);
        name.setGravity(Gravity.CENTER);
        name.setPadding(0, dp(10), 0, 0);
        name.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        block.addView(name);

        TextView hint = label("חיווי מצב בלבד — לא כפתור לחיצה", 12, sub, Typeface.NORMAL);
        hint.setGravity(Gravity.CENTER);
        hint.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        block.addView(hint);
        return block;
    }

    private GradientDrawable chaklakaLens() {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{Color.rgb(26, 108, 181), Color.rgb(7, 45, 91)});
        g.setShape(GradientDrawable.OVAL);
        g.setStroke(dp(5), Color.WHITE);
        return g;
    }

    private View levelButton(MainActivity.Level level, String title, String detail) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(14), dp(11), dp(14), dp(11));
        row.setMinimumHeight(dp(108));
        row.setClickable(true);
        row.setFocusable(true);
        row.setBackground(levelBackground(level));
        row.setElevation(dp(8));
        row.setContentDescription(title + ". " + detail);

        TextView light = new TextView(this);
        light.setGravity(Gravity.CENTER);
        light.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        light.setText(level == MainActivity.Level.GREEN ? "✓" : level == MainActivity.Level.YELLOW ? "!" : "SOS");
        light.setTextSize(level == MainActivity.Level.RED ? 16 : 30);
        light.setTextColor(level == MainActivity.Level.YELLOW ? Color.rgb(29, 37, 42) : Color.WHITE);
        light.setBackground(levelLens(level));
        light.setElevation(dp(12));
        light.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams lightLp = new LinearLayout.LayoutParams(dp(84), dp(84));
        lightLp.gravity = Gravity.CENTER_VERTICAL;
        row.addView(light, lightLp);

        boolean yellow = level == MainActivity.Level.YELLOW;
        int titleColor = yellow ? Color.rgb(24, 31, 35) : Color.WHITE;
        int detailColor = yellow ? Color.rgb(55, 63, 66) : Color.rgb(239, 246, 249);

        LinearLayout copy = new LinearLayout(this);
        copy.setOrientation(LinearLayout.VERTICAL);
        copy.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        copy.setPadding(dp(16), 0, dp(4), 0);
        TextView h = label(title, 20, titleColor, Typeface.BOLD);
        TextView d = label(detail, 13, detailColor, Typeface.NORMAL);
        h.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        d.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        copy.addView(h);
        copy.addView(d);
        row.addView(copy, new LinearLayout.LayoutParams(
                0,
                ViewGroup.LayoutParams.WRAP_CONTENT,
                1f));

        row.setOnClickListener(v -> {
            if (level == MainActivity.Level.RED) {
                startActivity(new Intent(this, QuickHelpActivity.class));
            } else {
                String nextAction = level == MainActivity.Level.GREEN
                        ? MainActivity.ACTION_GREEN
                        : MainActivity.ACTION_YELLOW;
                startActivity(new Intent(this, MainActivity.class).setAction(nextAction));
            }
        });
        return row;
    }

    private GradientDrawable levelBackground(MainActivity.Level level) {
        int[] colors;
        if (level == MainActivity.Level.GREEN) {
            colors = new int[]{Color.rgb(40, 155, 92), Color.rgb(19, 103, 61)};
        } else if (level == MainActivity.Level.YELLOW) {
            colors = new int[]{Color.rgb(255, 210, 76), Color.rgb(235, 165, 25)};
        } else {
            colors = new int[]{Color.rgb(224, 64, 55), Color.rgb(171, 30, 31)};
        }
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, colors);
        g.setCornerRadius(dp(30));
        g.setStroke(dp(2), Color.argb(100, 255, 255, 255));
        return g;
    }

    private GradientDrawable levelLens(MainActivity.Level level) {
        int top;
        int bottom;
        if (level == MainActivity.Level.GREEN) {
            top = Color.rgb(59, 202, 118);
            bottom = Color.rgb(12, 107, 55);
        } else if (level == MainActivity.Level.YELLOW) {
            top = Color.rgb(255, 224, 96);
            bottom = Color.rgb(222, 151, 15);
        } else {
            top = Color.rgb(255, 86, 76);
            bottom = Color.rgb(153, 20, 25);
        }
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{top, bottom});
        g.setShape(GradientDrawable.OVAL);
        g.setStroke(dp(3), Color.argb(180, 255, 255, 255));
        return g;
    }

    private void showThemeMenu() {
        String[] names = new String[]{
                "לפי צבעי המכשיר",
                "כחול בהיר",
                "רגוע / טורקיז",
                "ניגודיות גבוהה"
        };
        new AlertDialog.Builder(this)
                .setTitle("בחירת צבעי המסך")
                .setSingleChoiceItems(names, themeVariant, (dialog, which) -> {
                    SharedPreferences prefs = getSharedPreferences(UI_PREFS, MODE_PRIVATE);
                    prefs.edit().putInt(UI_THEME, which).apply();
                    themeVariant = which;
                    dialog.dismiss();
                    recreate();
                })
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showMoreHelpMenu() {
        String[] options = new String[]{
                "⚡ הגדרת SOS בלחיצה אחת",
                "🔊 צליל SOS אצל איש הקשר",
                "🤝 אנשים שמבינים / עזרת עמיתים",
                "⚙ האנשים שלי, הודעות, קווי סיוע ופרטיות",
                "♿ מידע, נגישות וקבלת האפליקציה"
        };
        new AlertDialog.Builder(this)
                .setTitle("עוד עזרה והגדרות")
                .setItems(options, (dialog, which) -> {
                    if (which == 0) {
                        if (config != null && !config.contactsFor(MainActivity.Level.RED).isEmpty()) {
                            startActivity(new Intent(this, OneTapSetupActivity.class));
                        } else {
                            startActivity(new Intent(this, MainActivity.class));
                        }
                    } else if (which == 1) {
                        showEmergencyToneSetup();
                    } else if (which == 2) {
                        showPeerSupportInfo();
                    } else if (which == 3) {
                        startActivity(new Intent(this, MainActivity.class));
                    } else {
                        showAccessInfo();
                    }
                })
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showEmergencyToneSetup() {
        new AlertDialog.Builder(this)
                .setTitle("🔊 צליל SOS מזוהה")
                .setMessage(EmergencySignalPolicy.trustedContactSetupText()
                        + "\n\nאפשר להשמיע כאן את תבנית הצליל הקנונית של רמזור — קצר, קצר, ארוך — כדי לבחור אצל איש הקשר צליל שמרגיש מספיק מובחן.")
                .setPositiveButton("השמע צליל SOS", (d, w) -> EmergencyAlertTone.playPreview())
                .setNeutralButton("שתף הוראות", (d, w) -> shareToneSetup())
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void shareToneSetup() {
        Intent share = new Intent(Intent.ACTION_SEND);
        share.setType("text/plain");
        share.putExtra(Intent.EXTRA_TEXT, EmergencySignalPolicy.trustedContactSetupText());
        try {
            startActivity(Intent.createChooser(share, "שליחת הוראות לצליל SOS"));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציה לשיתוף ההוראות.", Toast.LENGTH_LONG).show();
        }
    }

    private void showPeerSupportInfo() {
        new AlertDialog.Builder(this)
                .setTitle("אנשים שמבינים / עזרת עמיתים")
                .setMessage("יש מצבים שבהם האדם במצוקה מחפש קודם אדם שמבין את החוויה מבפנים ולא מערכת. קטגוריה זו מיועדת לשירותי עמיתים וקהילה, ונשארת נפרדת מהרמזור הפרטי ומקווי החירום הרשמיים.\n\nהלומבולנס הוא שירות עמיתים/חירום רגשי שמופעל בידי מתנדבים. דף השירות והמפעיל אומתו. מספר הטלפון שנמצא בפרסומים ציבוריים עדיין לא אומת ישירות מול המפעיל ולכן אינו מוצג כאן ואינו מחובר לחיוג.\n\nפתיחת הלינק היא מעבר לשירות חיצוני עם תנאי פרטיות משלו; SOS אינו מעביר אליו אוטומטית אנשי קשר, מיקום או מידע אישי.")
                .setPositiveButton("פתח הלום בולנס", (d, w) -> openExternal(PEER_SERVICE_URL))
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showAccessInfo() {
        AlertDialog.Builder builder = new AlertDialog.Builder(this)
                .setTitle("מידע ונגישות")
                .setMessage("האפליקציה מיועדת לטובת כולם — לכל מי שצריך דרך פשוטה לבקש קשר כשקשה לדבר. אם לא הצלחת להשיג, להתקין או להפעיל את האפליקציה, אפשר לפנות לגורם ההפצה שמופיע כאן. בכל הפצה ניתן להחליף את גורם הקשר בלי לשנות את מנגנון ה־SOS.\n\nהמטרה היא נגישות: כפתורים גדולים, עברית פשוטה, תמיכה בקורא מסך, ללא הבהוב, ללא פרסומות וללא מעקב.\n\nהאפליקציה אינה מחליפה שירות חירום או טיפול מקצועי.");

        if (!DISTRIBUTION_CONTACT_VALUE.trim().isEmpty() && !"none".equals(DISTRIBUTION_CONTACT_TYPE)) {
            builder.setPositiveButton(DISTRIBUTION_CONTACT_LABEL, (d, w) -> openDistributionContact());
            builder.setNegativeButton("חזרה", null);
        } else {
            builder.setPositiveButton("הבנתי", null);
        }
        builder.show();
    }

    private void openDistributionContact() {
        String value = DISTRIBUTION_CONTACT_VALUE == null ? "" : DISTRIBUTION_CONTACT_VALUE.trim();
        if (value.isEmpty() || "none".equals(DISTRIBUTION_CONTACT_TYPE)) return;

        Intent intent;
        switch (DISTRIBUTION_CONTACT_TYPE) {
            case "phone":
                intent = new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(value)));
                break;
            case "whatsapp":
                String digits = value.replaceAll("[^0-9]", "");
                if (digits.startsWith("00")) digits = digits.substring(2);
                if (digits.startsWith("0") && digits.length() >= 9) digits = "972" + digits.substring(1);
                if (digits.isEmpty()) {
                    Toast.makeText(this, "פרטי הקשר להפצה אינם תקינים.", Toast.LENGTH_LONG).show();
                    return;
                }
                intent = new Intent(Intent.ACTION_VIEW, Uri.parse("https://wa.me/" + digits));
                break;
            case "email":
                intent = new Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:" + Uri.encode(value)));
                break;
            case "url":
                intent = new Intent(Intent.ACTION_VIEW, Uri.parse(value));
                break;
            default:
                Toast.makeText(this, "גורם ההפצה עדיין לא הוגדר.", Toast.LENGTH_LONG).show();
                return;
        }

        try {
            startActivity(intent);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציה מתאימה ליצירת קשר.", Toast.LENGTH_LONG).show();
        }
    }

    private void openExternal(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציה שיכולה לפתוח את הקישור.", Toast.LENGTH_LONG).show();
        }
    }

    private Button compactButton(String value) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(value);
        b.setTextSize(13);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(Color.WHITE);
        b.setMinHeight(dp(48));
        b.setPadding(dp(18), dp(7), dp(18), dp(7));
        b.setBackground(roundRect(accent, Color.argb(80, 255, 255, 255), 1, 24));
        b.setElevation(dp(4));
        return b;
    }

    private Button secondaryButton(String value) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(value);
        b.setTextSize(15);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(Color.WHITE);
        b.setMinHeight(dp(56));
        b.setPadding(dp(14), dp(10), dp(14), dp(10));
        b.setBackground(roundRect(accent, Color.TRANSPARENT, 0, 28));
        b.setElevation(dp(5));
        return b;
    }

    private TextView label(String value, int sp, int color, int style) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.DEFAULT, style);
        t.setLineSpacing(0, 1.12f);
        return t;
    }

    private View space(int amount) {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, dp(amount)));
        return v;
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

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
