package app.lomehakim.pilot;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.widget.Toast;

public class OneTapSetupActivity extends Activity {
    private static final int REQUEST_SEND_SMS = 7301;
    private AppConfig config;
    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);
        config = AppConfig.load(this);

        Intent intent = getIntent();
        if (intent != null) {
            appWidgetId = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
        }

        AppConfig.SupportContact contact = config.oneTapContact();
        if (contact == null) {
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

        if (config.oneTapSmsEnabled && checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            finishConfigured("SOS בלחיצה אחת כבר פעיל ל־" + contact.name);
            return;
        }

        showConsent(contact);
    }

    private void showConsent(AppConfig.SupportContact contact) {
        new AlertDialog.Builder(this)
                .setTitle("SOS בלחיצה אחת")
                .setMessage("לאחר ההפעלה, לחיצה אחת על הווידג׳ט האדום תשלח מיד SMS מוכן ל־" + contact.name + ". האפליקציה לא קוראת הודעות SMS, לא שולחת לגוף רשמי ולא מוסיפה אנשים שלא בחרת. אם השליחה נכשלת, נפתחות חלופות.")
                .setPositiveButton("הפעל SOS בלחיצה אחת", (d, w) -> requestPermissions(new String[]{Manifest.permission.SEND_SMS}, REQUEST_SEND_SMS))
                .setNegativeButton("לא עכשיו", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_SEND_SMS) return;

        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        config.oneTapSmsEnabled = granted;
        config.save();
        if (granted) {
            AppConfig.SupportContact contact = config.oneTapContact();
            finishConfigured(contact == null ? "SOS בלחיצה אחת הופעל" : "SOS בלחיצה אחת הופעל ל־" + contact.name);
        } else {
            Toast.makeText(this, "לא הופעלה שליחה בלחיצה אחת. עדיין אפשר להשתמש ב־WhatsApp, SMS ידני או חיוג.", Toast.LENGTH_LONG).show();
            finish();
        }
    }

    private void finishConfigured(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
        Intent result = new Intent();
        if (appWidgetId != AppWidgetManager.INVALID_APPWIDGET_ID) {
            result.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
        }
        setResult(RESULT_OK, result);
        finish();
    }
}
