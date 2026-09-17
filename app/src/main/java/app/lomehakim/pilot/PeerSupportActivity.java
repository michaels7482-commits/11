package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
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

/**
 * Secondary human-support hub. Never auto-dispatches private data, location or
 * traffic-light state to external providers.
 */
public class PeerSupportActivity extends Activity {
    private final PeerSupportDirectory.Provider provider = PeerSupportDirectory.primary();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(buildUi());
    }

    private View buildUi() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(Color.rgb(244, 248, 250));

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        root.setPadding(dp(20), dp(24), dp(20), dp(30));
        scroll.addView(root, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView title = text("🤝 אנשים שמבינים", 30, Color.rgb(14, 65, 108), Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        if (android.os.Build.VERSION.SDK_INT >= 28) title.setAccessibilityHeading(true);
        root.addView(title);

        TextView subtitle = text("לפעמים צריך קודם אדם, לא מערכת.", 17, Color.rgb(61, 85, 99), Typeface.BOLD);
        subtitle.setGravity(Gravity.CENTER);
        subtitle.setPadding(0, dp(6), 0, dp(18));
        root.addView(subtitle);

        LinearLayout providerCard = card();
        providerCard.addView(cardTitle(provider.name));
        providerCard.addView(cardBody(provider.description));
        providerCard.addView(cardBody(
                (provider.published24x7 ? "• הספק מפרסם את השירות כ־24/7\n" : "")
                        + (provider.bestEffortNoAvailabilityGuarantee ? "• השירות ניתן במאמץ מיטבי; אין הבטחה למענה או לזמן תגובה\n" : "")
                        + (provider.peerVolunteers ? "• מתנדבים/ות עם תמיכת עמיתים\n" : "")
                        + (provider.whatsappRoutingPublished ? "• הספק מפרסם חיבור דרך WhatsApp/צ'אט\n" : "")
                        + (provider.locationMatchingPublished ? "• הספק מפרסם התאמת מתנדב לפי מיקום, בכפוף להסכמה במסלול החיצוני\n" : "")
                        + "• לא מחליף מוקד חירום או טיפול מקצועי"));

        Button openProvider = action("פתח חיבור אנושי דרך " + provider.name, Color.rgb(14, 105, 100));
        openProvider.setOnClickListener(v -> confirmExternalHandoff());
        providerCard.addView(openProvider);

        Button shareStatus = action("שתף מה עובר עליי בלי להסביר הכול", Color.rgb(14, 65, 108));
        shareStatus.setOnClickListener(v -> showLowBurdenStatus());
        providerCard.addView(space(10));
        providerCard.addView(shareStatus);

        LinearLayout.LayoutParams cardLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        cardLp.setMargins(0, 0, 0, dp(16));
        root.addView(providerCard, cardLp);

        LinearLayout verification = card();
        verification.addView(cardTitle("מה מחובר כרגע"));
        verification.addView(cardBody(
                "✓ דף שירות חיצוני מאומת\n"
                        + "✓ מסלול אנושי/מתנדבים פורסם על ידי הספק\n"
                        + "✓ WhatsApp/צ'אט פורסמו על ידי הספק\n"
                        + "✓ התאמת מתנדב לפי מיקום מתבצעת בצד הספק ורק לאחר מעבר מפורש\n"
                        + "△ מספר חיוג ישיר לא הוכנס עד אימות עצמאי\n"
                        + "△ וידאו לא יוצג עד שנמצא endpoint מאומת\n"
                        + "△ רמזור SOS לא שולח אוטומטית מיקום או מידע רפואי לספק חיצוני"));
        root.addView(verification, cardLp);

        Button immediate = action("🔴 סכנה מיידית — חזרה ל־SOS", Color.rgb(183, 36, 38));
        immediate.setOnClickListener(v -> startActivity(new Intent(this, QuickHelpActivity.class)));
        root.addView(immediate, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT));

        root.addView(space(12));
        TextView privacy = text(
                "פתיחת שירות חיצוני היא פעולה מפורשת. מרגע המעבר חלים תנאי הפרטיות שלו. רמזור SOS אינו מעביר אליו אוטומטית אנשי קשר, מיקום, מצב רפואי או היסטוריית רמזור.",
                12,
                Color.rgb(72, 92, 104),
                Typeface.NORMAL);
        privacy.setGravity(Gravity.CENTER);
        root.addView(privacy);
        return scroll;
    }

    private void confirmExternalHandoff() {
        new AlertDialog.Builder(this)
                .setTitle("פתיחת שירות חיצוני")
                .setMessage("נפתח את " + provider.name + ". זהו שירות נפרד עם תנאי פרטיות משלו. רמזור SOS לא שולח אליו אוטומטית את אנשי הקשר, המיקום או מצב הרמזור שלך. אם תבחר/י להשתמש במיקום או ב־WhatsApp בתוך השירות החיצוני, ההסכמה והעיבוד נעשים שם.")
                .setPositiveButton("פתח שירות", (d, w) -> openUrl(provider.serviceUrl))
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void showLowBurdenStatus() {
        String[] states = new String[]{
                "אני צריך/ה רק שמישהו יהיה איתי עכשיו.",
                "קשה לי להסביר. בבקשה תישאר/י איתי ותדבר/י איתי.",
                "אני בחרדה/לחץ עכשיו ורוצה קשר אנושי.",
                "אני לא בסכנה מיידית, אבל לא רוצה להישאר לבד עם זה."
        };
        new AlertDialog.Builder(this)
                .setTitle("מה הכי קרוב למה שאני צריך/ה?")
                .setItems(states, (d, which) -> shareText("רמזור SOS — " + states[which]))
                .setNegativeButton("חזרה", null)
                .show();
    }

    private void shareText(String value) {
        Intent share = new Intent(Intent.ACTION_SEND);
        share.setType("text/plain");
        share.putExtra(Intent.EXTRA_TEXT, value);
        try {
            startActivity(Intent.createChooser(share, "שתף/י עם אדם או שירות תמיכה"));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציה לשיתוף.", Toast.LENGTH_LONG).show();
        }
    }

    private void openUrl(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "לא נמצאה אפליקציה לפתיחת השירות.", Toast.LENGTH_LONG).show();
        }
    }

    private LinearLayout card() {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(18), dp(18), dp(18), dp(18));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.WHITE);
        bg.setCornerRadius(dp(24));
        bg.setStroke(dp(1), Color.rgb(213, 225, 232));
        card.setBackground(bg);
        card.setElevation(dp(4));
        return card;
    }

    private TextView cardTitle(String value) {
        TextView t = text(value, 21, Color.rgb(18, 48, 65), Typeface.BOLD);
        t.setPadding(0, 0, 0, dp(8));
        return t;
    }

    private TextView cardBody(String value) {
        TextView t = text(value, 14, Color.rgb(67, 88, 100), Typeface.NORMAL);
        t.setPadding(0, 0, 0, dp(14));
        return t;
    }

    private Button action(String label, int color) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(15);
        b.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        b.setTextColor(Color.WHITE);
        b.setMinHeight(dp(56));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(28));
        b.setBackground(bg);
        return b;
    }

    private TextView text(String value, int sp, int color, int style) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.DEFAULT, style);
        t.setLineSpacing(0, 1.13f);
        return t;
    }

    private View space(int dp) {
        View v = new View(this);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, this.dp(dp)));
        return v;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
