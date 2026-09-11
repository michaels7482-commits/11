package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

public class QuickHelpActivity extends Activity {
    private AppConfig config;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        config = AppConfig.load(this);
        showQuickHelp();
    }

    private void showQuickHelp() {
        String first = config.redFirst;
        if (first == null || first.isEmpty()) {
            AppConfig.SupportContact c = config.primaryContact();
            if (c != null) first = "contact:" + c.id;
            else {
                List<AppConfig.OfficialService> enabled = config.enabledServices();
                if (!enabled.isEmpty()) first = "official:" + enabled.get(0).id;
            }
        }

        final String target = first;
        String label = labelFor(target);
        AlertDialog.Builder b = new AlertDialog.Builder(this)
                .setTitle("צריך עזרה עכשיו")
                .setMessage("האפשרות הראשונה היא זו שהוגדרה מראש. שום הודעה או שיחה לא נשלחת בלי פעולה שלך.")
                .setPositiveButton(label, (d,w) -> openTarget(target))
                .setNeutralButton("עוד אפשרויות", (d,w) -> showMore())
                .setNegativeButton("ביטול", (d,w) -> finish());
        AlertDialog dialog = b.create();
        dialog.setOnCancelListener(d -> finish());
        dialog.show();
    }

    private String labelFor(String target) {
        if (target != null && target.startsWith("contact:")) {
            AppConfig.SupportContact c = config.contactById(target.substring("contact:".length()));
            if (c != null) return "★ " + c.name + " — WhatsApp";
        }
        if (target != null && target.startsWith("official:")) {
            AppConfig.OfficialService s = config.serviceById(target.substring("official:".length()));
            if (s != null && s.enabled) return "☎ " + s.name + " — " + s.phone;
        }
        return "פתח את האפליקציה";
    }

    private void openTarget(String target) {
        if (target != null && target.startsWith("contact:")) {
            AppConfig.SupportContact c = config.contactById(target.substring("contact:".length()));
            if (c != null) { openWhatsApp(c.phone, "🔴 צריך עזרה עכשיו\n" + config.redMessage); finish(); return; }
        }
        if (target != null && target.startsWith("official:")) {
            AppConfig.OfficialService s = config.serviceById(target.substring("official:".length()));
            if (s != null && s.enabled) { openDialer(s.phone); finish(); return; }
        }
        startActivity(new Intent(this, MainActivity.class).setAction(MainActivity.ACTION_RED));
        finish();
    }

    private void showMore() {
        List<String> labels = new ArrayList<>();
        List<Runnable> actions = new ArrayList<>();

        AppConfig.SupportContact primary = config.primaryContact();
        if (primary != null) {
            labels.add("WhatsApp ל־" + primary.name);
            actions.add(() -> openWhatsApp(primary.phone, "🔴 צריך עזרה עכשיו\n" + config.redMessage));
            labels.add("חייג ל־" + primary.name);
            actions.add(() -> openDialer(primary.phone));
        }
        for (AppConfig.OfficialService s : config.enabledServices()) {
            labels.add(s.name + " — " + s.phone);
            actions.add(() -> openDialer(s.phone));
        }
        labels.add("פתח את האפליקציה המלאה");
        actions.add(() -> startActivity(new Intent(this, MainActivity.class).setAction(MainActivity.ACTION_RED)));

        new AlertDialog.Builder(this)
                .setTitle("עוד אפשרויות")
                .setItems(labels.toArray(new String[0]), (d, which) -> { actions.get(which).run(); finish(); })
                .setNegativeButton("חזרה", (d,w) -> showQuickHelp())
                .setOnCancelListener(d -> finish())
                .show();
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
