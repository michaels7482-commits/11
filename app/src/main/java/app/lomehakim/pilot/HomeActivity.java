package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Focused entry point for distress use. */
public class HomeActivity extends Activity {
    private int bg;
    private int text;
    private int sub;
    private int housing;
    private int accent;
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
        configureColors();
        View home = buildHome();
        setContentView(home);
        home.postDelayed(this::maybeOfferCalmSetup, 500);
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bg = dark ? Color.rgb(9, 26, 38) : Color.rgb(245, 249, 250);
        text = dark ? Color.rgb(243, 247, 248) : Color.rgb(16, 42, 58);
        sub = dark ? Color.rgb(181, 197, 205) : Color.rgb(70, 96, 111);
        housing = dark ? Color.rgb(18, 31, 41) : Color.rgb(38, 45, 50);
        accent = dark ? Color.rgb(116, 183, 227) : Color.rgb(14, 65, 108);
        getWindow().setStatusBarColor(dark ? Color.rgb(9, 26, 38) : Color.rgb(14, 65, 108));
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
        scroll.addView(root, new ScrollView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView eyebrow = label("לחיצה אחת כשאין מילים", 13, sub, Typeface.BOLD);
        eyebrow.setGravity(Gravity.CENTER);
        root.addView(eyebrow);

        TextView title = label("לא מחכים לקצה", 34, accent, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(4), 0, dp(4));
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = label("הרמזור שלך לאנשים שאתה בוחר וסומך עליהם", 16, sub, Typeface.NORMAL);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(dp(12), 0, dp(12), dp(16));
        root.addView(subtitle);

        LinearLayout shell = new LinearLayout(this);
        shell.setOrientation(LinearLayout.VERTICAL);
        shell.setGravity(Gravity.CENTER);
        shell.setPadding(dp(18), dp(18), dp(18), dp(20));
        shell.setBackground(roundRect(housing, Color.argb(45, 255, 255, 255), 1, 36));
        shell.setElevation(dp(6));

        TextView beacon = label("SOS", 12, Color.rgb(225, 232, 236), Typeface.BOLD);
        beacon.setGravity(Gravity.CENTER);
        beacon.setContentDescription("רמזור תמיכה. ללא הבהוב.");
        LinearLayout.LayoutParams beaconLp = new LinearLayout.LayoutParams(dp(72), dp(30));
        beaconLp.gravity = Gravity.CENTER;
        beacon.setBackground(roundRect(Color.rgb(72, 82, 90), Color.TRANSPARENT, 0, 15));
        shell.addView(beacon, beaconLp);
        shell.addView(space(12));

        shell.addView(levelButton(MainActivity.Level.GREEN, "משהו מתחיל לעלות", "אני רוצה קשר מוקדם"));
        shell.addView(space(12));
        shell.addView(levelButton(MainActivity.Level.YELLOW, "קשה לי עכשיו", "אני צריך קשר בהקדם"));
        shell.addView(space(12));
        shell.addView(levelButton(MainActivity.Level.RED, "צריך עזרה עכשיו", "שלח עזרה לאדם שהוגדר מראש"));
        root.addView(shell, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        root.addView(space(16));
        TextView trust = label("הצבעים פונים רק לאנשים שלך. שום גוף רשמי או שירות עמיתים לא מקבל לחיצה אוטומטית.", 13, sub, Typeface.BOLD);
        trust.setGravity(Gravity.CENTER);
        trust.setPadding(dp(10), 0, dp(10), 0);
        root.addView(trust);

        root.addView(space(16));
        Button more = secondaryButton("🤝 עוד עזרה והגדרות");
        more.setOnClickListener(v -> showMoreHelpMenu());
        root.addView(more, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        root.addView(space(12));
        TextView publicBenefit = label("מיועד לטובת כולם • ללא פרסומות וללא מעקב", 12, sub, Typeface.NORMAL);
        publicBenefit.setGravity(Gravity.CENTER);
        root.addView(publicBenefit);
        return scroll;
    }

    private void maybeOfferCalmSetup() {
        if (config == null || config.personalDataLoadFailed() || config.oneTapContact() != null) return;
        boolean hasRed = !config.contactsFor(MainActivity.Level.RED).isEmpty();
        new AlertDialog.Builder(this)
                .setTitle("מכינים פעם אחת בזמן רגוע")
                .setMessage(hasRed
                        ? "כדי שהכפתור האדום באמת יהיה לחיצה אחת, בוחרים עכשיו אדם אחד מדויק מתוך האנשים שכבר הגדרת ל־🔴."
                        : "כדי שהכפתור האדום באמת יהיה לחיצה אחת, מגדירים קודם אדם פרטי שסומכים עליו ואז בוחרים אותו כיעד SOS. שום גוף רשמי לא נוסף אוטומטית.")
                .setPositiveButton("הגדר עכשיו", (d, w) -> {
                    if (hasRed) startActivity(new Intent(this, OneTapSetupActivity.class));
                    else startActivity(new Intent(this, MainActivity.class));
                })
                .setNegativeButton("אחר כך", null)
                .show();
    }

    private View levelButton(MainActivity.Level level, String title, String detail) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(dp(14), dp(10), dp(14), dp(10));
        row.setMinimumHeight(dp(96));
        row.setClickable(true);
        row.setFocusable(true);
        row.setBackground(roundRect(Color.argb(24, 255, 255, 255), Color.argb(35, 255, 255, 255), 1, 26));
        row.setContentDescription(title + ". " + detail);

        TextView light = new TextView(this);
        light.setGravity(Gravity.CENTER);
        light.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        light.setText(level == MainActivity.Level.GREEN ? "✓" : level == MainActivity.Level.YELLOW ? "!" : "SOS");
        light.setTextSize(level == MainActivity.Level.RED ? 15 : 28);
        light.setTextColor(level == MainActivity.Level.YELLOW ? Color.rgb(29, 37, 42) : Color.WHITE);
        light.setBackground(oval(level.color));
        light.setElevation(dp(5));
        light.setContentDescription("");
        LinearLayout.LayoutParams lightLp = new LinearLayout.LayoutParams(dp(72), dp(72));
        lightLp.gravity = Gravity.CENTER_VERTICAL;
        row.addView(light, lightLp);

        LinearLayout copy = new LinearLayout(this);
        copy.setOrientation(LinearLayout.VERTICAL);
        copy.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        copy.setPadding(dp(14), 0, dp(4), 0);
        TextView h = label(title, 19, Color.WHITE, Typeface.BOLD);
        TextView d = label(detail, 13, Color.rgb(218, 225, 229), Typeface.NORMAL);
        copy.addView(h);
        copy.addView(d);
        row.addView(copy, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        row.setOnClickListener(v -> {
            if (level == MainActivity.Level.RED) {
                startActivity(new Intent(this, QuickHelpActivity.class));
            } else {
                String nextAction = level == MainActivity.Level.GREEN ? MainActivity.ACTION_GREEN : MainActivity.ACTION_YELLOW;
                startActivity(new Intent(this, MainActivity.class).setAction(nextAction));
            }
        });
        return row;
    }

    private void showMoreHelpMenu() {
        String[] options = new String[]{
                "⚡ הגדרת SOS בלחיצה אחת",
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
                        showPeerSupportInfo();
                    } else if (which == 2) {
                        startActivity(new Intent(this, MainActivity.class));
                    } else {
                        showAccessInfo();
                    }
                })
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showPeerSupportInfo() {
        new AlertDialog.Builder(this)
                .setTitle("אנשים שמבינים / עזרת עמיתים")
                .setMessage("יש רגעים שבהם מה שהכי חשוב הוא להגיע למישהו שמבין את החוויה מבפנים — לאו דווקא למערכת. לכן עזרת עמיתים מקבלת מקום נפרד ובולט באפליקציה.\n\nהלומבולנס מסומן כעת כשירות עמיתים חשוב. פרטי הקשר שלו נמצאו בפרסומים ציבוריים אמינים, אבל עדיין לא אומתו ישירות מול הגוף המפעיל. עד האימות הישיר האפליקציה לא מחייגת ולא שולחת אליו אוטומטית, כדי לא לסכן משתמש במספר שגוי או מיושן.\n\nברגע שהאימות הישיר יושלם, ניתן יהיה להציג אותו כאן לפני קווי המערכת — בלי לחבר אותו אוטומטית לרמזור הפרטי.")
                .setPositiveButton("הבנתי", null)
                .show();
    }

    private void showAccessInfo() {
        new AlertDialog.Builder(this)
                .setTitle("מידע ונגישות")
                .setMessage("האפליקציה מיועדת לטובת כולם — לכל מי שצריך דרך פשוטה לבקש קשר כשקשה לדבר. אם לא הצלחת להשיג, להתקין או להפעיל את האפליקציה, אפשר לבקש סיוע מהאדם או מהגוף שהעביר לך אותה. בכל הפצה ניתן להגדיר גורם קשר מקומי בלי לשנות את מנגנון ה־SOS.\n\nהמטרה היא נגישות: כפתורים גדולים, עברית פשוטה, תמיכה בקורא מסך, ללא הבהוב, ללא פרסומות וללא מעקב.\n\nהאפליקציה אינה מחליפה שירות חירום או טיפול מקצועי.")
                .setPositiveButton("הבנתי", null)
                .show();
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
        if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) g.setStroke(dp(strokeWidthDp), stroke);
        return g;
    }

    private GradientDrawable oval(int fill) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(fill);
        g.setStroke(dp(3), Color.argb(75, 255, 255, 255));
        return g;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
