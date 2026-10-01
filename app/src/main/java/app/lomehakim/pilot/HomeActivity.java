package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.net.Uri;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.speech.tts.TextToSpeech;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.Locale;

/** Focused entry point for distress use. */
public class HomeActivity extends Activity {
    private static final String PEER_SERVICE_URL = "https://halombulance.com/halom-bulance";
    private static final String DISTRIBUTION_CONTACT_TYPE = "none";
    private static final String DISTRIBUTION_CONTACT_LABEL = "יצירת קשר לקבלת האפליקציה";
    private static final String DISTRIBUTION_CONTACT_VALUE = "";

    private int bg;
    private int text;
    private int sub;
    private int housing;
    private int accent;
    private AppConfig config;
    private TextToSpeech redVoice;
    private boolean redVoiceReady;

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
        initRedVoice();
        setContentView(buildHome());
    }

    private void configureColors() {
        boolean dark = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        bg = dark ? Color.rgb(9, 26, 38) : Color.rgb(245, 249, 250);
        text = dark ? Color.rgb(243, 247, 248) : Color.rgb(16, 42, 58);
        sub = dark ? Color.rgb(181, 197, 205) : Color.rgb(70, 96, 111);
        housing = dark ? Color.rgb(15, 24, 31) : Color.rgb(34, 40, 45);
        accent = dark ? Color.rgb(116, 183, 227) : Color.rgb(14, 65, 108);
        getWindow().setStatusBarColor(dark ? Color.rgb(9, 26, 38) : Color.rgb(14, 65, 108));
    }

    private View buildHome() {
        final boolean largeText = isLargeTextMode();
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(bg);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setPadding(
                dp(largeText ? 12 : 20),
                dp(largeText ? 10 : 22),
                dp(largeText ? 12 : 20),
                dp(largeText ? 16 : 26));
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        scroll.addView(root, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView eyebrow = label("רמזור בולנס", largeText ? 11 : 14, sub, Typeface.BOLD);
        eyebrow.setGravity(Gravity.CENTER);
        root.addView(eyebrow);

        TextView title = label("לא נשארים לבד.", largeText ? 22 : 34, accent, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        title.setPadding(0, dp(4), 0, dp(4));
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = label("שלושה מצבים. דרך קצרה לאדם הנכון.", largeText ? 12 : 16, sub, Typeface.NORMAL);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(dp(12), 0, dp(12), dp(largeText ? 8 : 16));
        root.addView(subtitle);

        LinearLayout shell = new LinearLayout(this);
        shell.setOrientation(LinearLayout.VERTICAL);
        shell.setGravity(Gravity.CENTER);
        shell.setPadding(
                dp(largeText ? 12 : 18),
                dp(largeText ? 10 : 16),
                dp(largeText ? 12 : 18),
                dp(largeText ? 12 : 22));
        shell.setBackground(trafficHousing3d());
        shell.setElevation(dp(14));
        // Decorative container only. Keep TalkBack focused on the three actionable levels.
        shell.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        // The red/blue checklaka is a locked part of the product identity and must
        // remain visible in normal, dark and large-text accessibility states.
        shell.addView(buildStaticBeacon());
        shell.addView(space(largeText ? 8 : 14));
        shell.addView(levelButton(MainActivity.Level.GREEN, "קשר אנושי עכשיו", "לא צריך לחכות שיהיה יותר קשה"));
        shell.addView(space(largeText ? 8 : 14));
        shell.addView(levelButton(MainActivity.Level.YELLOW, "מעגל תמיכה", "קשה עכשיו? מרחיבים את המעגל"));
        shell.addView(space(largeText ? 8 : 14));
        shell.addView(levelButton(MainActivity.Level.RED, "מצב חירום", "צריך עזרה עכשיו"));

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

    private View buildStaticBeacon() {
        LinearLayout beacon = new LinearLayout(this);
        beacon.setOrientation(LinearLayout.HORIZONTAL);
        beacon.setGravity(Gravity.CENTER);
        beacon.setPadding(dp(14), dp(8), dp(14), dp(8));
        beacon.setBackground(beaconHousing3d());
        beacon.setElevation(dp(10));
        // Visual SOS beacon only: static, no flashing, and no extra TalkBack stop.
        beacon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        TextView red = beaconDot(Color.rgb(197, 63, 63));
        TextView blue = beaconDot(Color.rgb(52, 119, 182));
        TextView sos = label("SOS", 12, Color.rgb(239, 244, 246), Typeface.BOLD);
        sos.setGravity(Gravity.CENTER);
        sos.setPadding(dp(8), 0, dp(8), 0);
        sos.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);

        beacon.addView(red, new LinearLayout.LayoutParams(dp(22), dp(22)));
        beacon.addView(sos, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(24)));
        beacon.addView(blue, new LinearLayout.LayoutParams(dp(22), dp(22)));

        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.gravity = Gravity.CENTER;
        beacon.setLayoutParams(lp);
        return beacon;
    }

    private TextView beaconDot(int color) {
        TextView dot = new TextView(this);
        dot.setBackground(signalLens3d(color));
        dot.setElevation(dp(6));
        dot.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return dot;
    }

    private GradientDrawable beaconHousing3d() {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{
                        Color.rgb(89, 99, 109),
                        Color.rgb(45, 51, 58),
                        Color.rgb(20, 24, 29)
                });
        g.setCornerRadius(dp(22));
        g.setStroke(dp(2), Color.argb(120, 255, 255, 255));
        return g;
    }

    private View levelButton(MainActivity.Level level, String title, String detail) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        final boolean largeText = isLargeTextMode();
        row.setPadding(
                dp(largeText ? 10 : 14),
                dp(largeText ? 7 : 11),
                dp(largeText ? 10 : 14),
                dp(largeText ? 7 : 11));
        row.setMinimumHeight(dp(104));
        if (largeText) row.setMinimumHeight(dp(88)); // reviewed 200% text adaptation: keep all three SOS stages visible
        row.setClickable(true);
        row.setFocusable(true);
        row.setBackground(roundRect(Color.argb(22, 255, 255, 255), Color.argb(42, 255, 255, 255), 1, 30));
        row.setContentDescription(title + ". " + detail);

        TextView light = new TextView(this);
        light.setGravity(Gravity.CENTER);
        light.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        light.setText(level == MainActivity.Level.GREEN ? "✓" : level == MainActivity.Level.YELLOW ? "!" : "SOS");
        light.setTextSize(largeText
                ? (level == MainActivity.Level.RED ? 13 : 22)
                : (level == MainActivity.Level.RED ? 16 : 30));
        light.setTextColor(level == MainActivity.Level.YELLOW ? Color.rgb(29, 37, 42) : Color.WHITE);
        light.setBackground(signalLens3d(level.color));
        light.setElevation(dp(12));
        light.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams lightLp = new LinearLayout.LayoutParams(
                dp(largeText ? 64 : 84),
                dp(largeText ? 64 : 84));
        lightLp.gravity = Gravity.CENTER_VERTICAL;
        row.addView(light, lightLp);

        LinearLayout copy = new LinearLayout(this);
        copy.setOrientation(LinearLayout.VERTICAL);
        copy.setGravity(Gravity.CENTER_VERTICAL | Gravity.END);
        copy.setPadding(dp(largeText ? 10 : 16), 0, dp(4), 0);
        TextView h = label(title, largeText ? 16 : 20, Color.WHITE, Typeface.BOLD);
        h.setMaxLines(2);
        TextView d = label(detail, largeText ? 11 : 13, Color.rgb(218, 225, 229), Typeface.NORMAL);
        d.setMaxLines(2);
        // The clickable row already exposes title + detail as one concise accessibility node.
        h.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        d.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        copy.addView(h);
        // At very large system font sizes, keep all three emergency stages in the
        // initial viewport. The full detail remains in the row contentDescription.
        if (!largeText) copy.addView(d);
        row.addView(copy, new LinearLayout.LayoutParams(
                0,
                ViewGroup.LayoutParams.WRAP_CONTENT,
                1f));

        row.setOnClickListener(v -> {
            playStageHaptic(level);
            if (level == MainActivity.Level.RED) {
                playRedAcknowledgementTone();
                speakRedSupport();
            }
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
        if (strokeWidthDp > 0 && stroke != Color.TRANSPARENT) {
            g.setStroke(dp(strokeWidthDp), stroke);
        }
        return g;
    }

    private GradientDrawable oval(int fill) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(fill);
        g.setStroke(dp(3), Color.argb(80, 255, 255, 255));
        return g;
    }

    /**
     * Strong but calm 3D traffic-light housing. The depth is purely visual:
     * no flashing, no motion, no extra accessibility stop.
     */
    private GradientDrawable trafficHousing3d() {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{
                        Color.rgb(76, 84, 91),
                        housing,
                        Color.rgb(10, 14, 18)
                });
        g.setCornerRadius(dp(38));
        g.setStroke(dp(2), Color.argb(115, 255, 255, 255));
        return g;
    }

    /**
     * A beveled signal lens with a bright upper-left highlight and darker lower edge.
     * Keeps the semantic signal color while making the traffic light visibly three-dimensional.
     */
    private GradientDrawable signalLens3d(int base) {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                new int[]{
                        shade(base, 1.28f),
                        base,
                        shade(base, 0.56f)
                });
        g.setShape(GradientDrawable.OVAL);
        g.setStroke(dp(4), Color.argb(135, 255, 255, 255));
        return g;
    }

    private int shade(int color, float factor) {
        int r = Math.min(255, Math.max(0, Math.round(Color.red(color) * factor)));
        int g = Math.min(255, Math.max(0, Math.round(Color.green(color) * factor)));
        int b = Math.min(255, Math.max(0, Math.round(Color.blue(color) * factor)));
        return Color.rgb(r, g, b);
    }

    private void playStageHaptic(MainActivity.Level level) {
        try {
            int enabled = Settings.System.getInt(
                    getContentResolver(),
                    Settings.System.HAPTIC_FEEDBACK_ENABLED,
                    1);
            if (enabled != 1) return;

            Vibrator vibrator;
            if (android.os.Build.VERSION.SDK_INT >= 31) {
                VibratorManager manager = getSystemService(VibratorManager.class);
                vibrator = manager == null ? null : manager.getDefaultVibrator();
            } else {
                vibrator = (Vibrator) getSystemService(VIBRATOR_SERVICE);
            }
            if (vibrator == null || !vibrator.hasVibrator()) return;

            long[] timings;
            int[] amplitudes;
            if (level == MainActivity.Level.GREEN) {
                timings = new long[]{0, 70};
                amplitudes = new int[]{0, 90};
            } else if (level == MainActivity.Level.YELLOW) {
                timings = new long[]{0, 90, 100, 90};
                amplitudes = new int[]{0, 150, 0, 150};
            } else {
                timings = new long[]{0, 110, 90, 110, 90, 110};
                amplitudes = new int[]{0, 220, 0, 220, 0, 220};
            }

            if (android.os.Build.VERSION.SDK_INT >= 26) {
                vibrator.vibrate(VibrationEffect.createWaveform(timings, amplitudes, -1));
            } else {
                vibrator.vibrate(timings, -1);
            }
        } catch (RuntimeException ignored) {
            // Haptics are reinforcement only; never block an SOS action.
        }
    }

    private void initRedVoice() {
        redVoice = new TextToSpeech(this, status -> {
            if (status != TextToSpeech.SUCCESS || redVoice == null) return;
            int result = redVoice.setLanguage(new Locale("he", "IL"));
            redVoiceReady = result != TextToSpeech.LANG_MISSING_DATA
                    && result != TextToSpeech.LANG_NOT_SUPPORTED;
            redVoice.setSpeechRate(0.92f);
        });
    }

    private void speakRedSupport() {
        if (!redVoiceReady || redVoice == null) return;
        String prompt = "אני איתך. בקשת העזרה הופעלה. אם קשה ללחוץ או לדבר, לא צריך לעשות עוד דבר עכשיו.";
        redVoice.speak(prompt, TextToSpeech.QUEUE_FLUSH, null, "sos-red-support");
    }

    @Override
    protected void onDestroy() {
        if (redVoice != null) {
            redVoice.stop();
            redVoice.shutdown();
            redVoice = null;
        }
        super.onDestroy();
    }

    private void playRedAcknowledgementTone() {
        try {
            AudioManager audio = getSystemService(AudioManager.class);
            if (audio != null && audio.getRingerMode() == AudioManager.RINGER_MODE_SILENT) return;
            ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 70);
            tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 180);
            new android.os.Handler(getMainLooper()).postDelayed(tone::release, 260);
        } catch (RuntimeException ignored) {
            // Audio is reinforcement only. Never block RED.
        }
    }

    private boolean isLargeTextMode() {
        return getResources().getConfiguration().fontScale >= 1.7f;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
