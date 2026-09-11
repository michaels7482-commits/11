package app.lomehakim.pilot;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;

public class OneTapSetupActivity extends Activity {
    private static final int REQUEST_SEND_SMS = 7301;
    private static final String STATE_PERMISSION_IN_FLIGHT = "permission_in_flight";
    private AppConfig config;
    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;
    private boolean permissionRequestInFlight = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);
        config = AppConfig.load(this);
        permissionRequestInFlight = savedInstanceState != null
                && savedInstanceState.getBoolean(STATE_PERMISSION_IN_FLIGHT, false);

        Intent intent = getIntent();
        if (intent != null) {
            appWidgetId = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
        }

        // Runtime permission UI can cause the Activity stack to be recreated. Do not restart
        // target selection or issue a second permission request while the first result is pending.
        if (permissionRequestInFlight) {
            showPermissionWaitingState();
            return;
        }

        if (!hasSmsCapability()) {
            new AlertDialog.Builder(this)
                    .setTitle("SMS ישיר לא זמין במכשיר הזה")
                    .setMessage("אפשר עדיין להשתמש ברמזור, ב־WhatsApp, ב־SMS ידני ובחיוג. הווידג׳ט לא יוגדר כשליחה אוטומטית במכשיר בלי תמיכת SMS סלולרית.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("סגור", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("קודם מגדירים אדם ל־🔴")
                    .setMessage("כדי ש־SOS יהיה לחיצה אחת אמיתית, צריך קודם להגדיר אדם פרטי אחד לפחות לרמה האדומה. שום גוף רשמי לא נוסף אוטומטית.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        boolean widgetConfiguration = appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID;
        AppConfig.SupportContact selected = config.oneTapContact();

        // Widget setup/reconfiguration always asks the user to confirm the exact private target.
        // No target is inferred merely because only one RED contact happens to exist.
        if (widgetConfiguration) {
            chooseTarget(redContacts);
            return;
        }

        if (selected == null) {
            chooseTarget(redContacts);
            return;
        }

        if (config.oneTapSmsEnabled && checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            finishConfigured("SOS בלחיצה אחת כבר פעיל ל־" + selected.name);
            return;
        }

        showConsent(selected);
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        outState.putBoolean(STATE_PERMISSION_IN_FLIGHT, permissionRequestInFlight);
        super.onSaveInstanceState(outState);
    }

    private void showPermissionWaitingState() {
        TextView text = new TextView(this);
        text.setText("ממתין לאישור הרשאת SMS…");
        text.setTextSize(20);
        text.setGravity(Gravity.CENTER);
        text.setPadding(32, 48, 32, 48);
        text.setContentDescription("ממתין לתוצאת הרשאת SMS עבור SOS בלחיצה אחת");
        setContentView(text);
    }

    private void chooseTarget(List<AppConfig.SupportContact> contacts) {
        String[] labels = new String[contacts.size()];
        for (int i = 0; i < contacts.size(); i++) {
            AppConfig.SupportContact c = contacts.get(i);
            labels[i] = c.name + " · " + c.role;
        }

        // Android's stock AlertDialog does not reliably render both setMessage() and
        // setItems() together on every API/theme combination. This chooser is a safety-
        // critical path, so keep the target list directly visible and tappable.
        new AlertDialog.Builder(this)
                .setTitle("למי SOS בלחיצה אחת יישלח? בוחרים עכשיו בזמן רגוע")
                .setItems(labels, (d, which) -> {
                    AppConfig.SupportContact chosen = contacts.get(which);
                    if (!config.setOneTapContact(chosen.id)) {
                        Toast.makeText(this, "לא הצלחתי לשמור את יעד ה־SOS. נסה שוב.", Toast.LENGTH_LONG).show();
                        finish();
                        return;
                    }
                    showConsent(chosen);
                })
                .setNegativeButton("ביטול", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showConsent(AppConfig.SupportContact contact) {
        boolean permissionAlreadyGranted = checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED;
        String positive = permissionAlreadyGranted ? "אשר יעד SOS" : "הפעל SOS בלחיצה אחת";
        new AlertDialog.Builder(this)
                .setTitle("SOS בלחיצה אחת")
                .setMessage("לאחר ההפעלה, לחיצה אחת על הווידג׳ט האדום תשלח מיד SMS מוכן רק ל־" + contact.name + ". האפליקציה לא קוראת הודעות SMS, לא שולחת לגוף רשמי ולא מוסיפה אנשים שלא בחרת. חיוב SMS רגיל של המפעיל עשוי לחול. אם השליחה נכשלת, נפתחות חלופות.")
                .setPositiveButton(positive, (d, w) -> {
                    if (!config.setOneTapContact(contact.id)) {
                        Toast.makeText(this, "לא הצלחתי לשמור את יעד ה־SOS. נסה שוב.", Toast.LENGTH_LONG).show();
                        finish();
                        return;
                    }
                    if (permissionAlreadyGranted) {
                        config.oneTapSmsEnabled = true;
                        if (!config.save()) {
                            config.oneTapSmsEnabled = false;
                            Toast.makeText(this, "לא הצלחתי להפעיל SOS בלחיצה אחת. נסה שוב.", Toast.LENGTH_LONG).show();
                            finish();
                            return;
                        }
                        finishConfigured("SOS בלחיצה אחת מוגדר ל־" + contact.name);
                    } else {
                        permissionRequestInFlight = true;
                        requestPermissions(new String[]{Manifest.permission.SEND_SMS}, REQUEST_SEND_SMS);
                    }
                })
                .setNegativeButton("לא עכשיו", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_SEND_SMS) return;
        permissionRequestInFlight = false;

        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        config.oneTapSmsEnabled = granted;
        if (!config.save()) {
            config.oneTapSmsEnabled = false;
            Toast.makeText(this, "לא הצלחתי לשמור את הגדרת SOS. נסה שוב.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }
        if (granted) {
            AppConfig.SupportContact contact = config.oneTapContact();
            if (contact == null) {
                config.oneTapSmsEnabled = false;
                config.save();
                Toast.makeText(this, "יעד ה־SOS אינו זמין. בחר יעד מחדש.", Toast.LENGTH_LONG).show();
                finish();
                return;
            }
            finishConfigured("SOS בלחיצה אחת הופעל ל־" + contact.name);
        } else {
            Toast.makeText(this, "לא הופעלה שליחה בלחיצה אחת. עדיין אפשר להשתמש ב־WhatsApp, SMS ידני או חיוג.", Toast.LENGTH_LONG).show();
            finish();
        }
    }

    private boolean hasSmsCapability() {
        PackageManager pm = getPackageManager();
        if (Build.VERSION.SDK_INT >= 33) {
            return pm.hasSystemFeature(PackageManager.FEATURE_TELEPHONY_MESSAGING);
        }
        return pm.hasSystemFeature(PackageManager.FEATURE_TELEPHONY);
    }

    private void finishConfigured(String message) {
        permissionRequestInFlight = false;
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
        Intent result = new Intent();
        if (appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
            AppWidgetManager manager = AppWidgetManager.getInstance(this);
            QuickHelpWidgetProvider.updateWidget(this, manager, appWidgetId);
            result.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
        }
        setResult(RESULT_OK, result);
        finish();
    }
}
