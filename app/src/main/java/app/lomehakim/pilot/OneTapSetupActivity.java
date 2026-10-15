package app.lomehakim.pilot;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.widget.Toast;

import java.util.List;

public class OneTapSetupActivity extends Activity {
    private static final int REQUEST_SEND_SMS = 7002;
    private static final String STATE_WIDGET_ID = "state_widget_id";
    private static final String STATE_PENDING_NAME = "state_pending_name";

    private AppConfig config;
    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;
    private String pendingContactName = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);
        config = AppConfig.load(this);

        if (savedInstanceState != null) {
            appWidgetId = savedInstanceState.getInt(STATE_WIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
            pendingContactName = savedInstanceState.getString(STATE_PENDING_NAME, "");
        } else {
            Intent intent = getIntent();
            if (intent != null) {
                appWidgetId = intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
            }
        }

        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("קודם מגדירים אדם ל־🔴")
                    .setMessage("כדי ש־SOS בווידג׳ט יידע למי לפנות, צריך קודם להגדיר אדם פרטי אחד לפחות לרמה האדומה. שום גוף רשמי לא נוסף אוטומטית.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        // The exact private target is always confirmed while calm. It is never inferred.
        // If Android recreates this Activity while its runtime-permission dialog is visible,
        // do not open a second target chooser on top of the permission flow.
        if (savedInstanceState == null || pendingContactName.isEmpty()) {
            chooseTarget(redContacts);
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        outState.putInt(STATE_WIDGET_ID, appWidgetId);
        outState.putString(STATE_PENDING_NAME, pendingContactName);
        super.onSaveInstanceState(outState);
    }

    private void chooseTarget(List<AppConfig.SupportContact> contacts) {
        String[] labels = new String[contacts.size()];
        for (int i = 0; i < contacts.size(); i++) {
            AppConfig.SupportContact c = contacts.get(i);
            labels[i] = c.name + " · " + c.role;
        }

        new AlertDialog.Builder(this)
                .setTitle("למי SOS בווידג׳ט יפנה? בוחרים עכשיו בזמן רגוע")
                .setItems(labels, (d, which) -> showConsent(contacts.get(which)))
                .setNegativeButton("ביטול", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showConsent(AppConfig.SupportContact contact) {
        new AlertDialog.Builder(this)
                .setTitle("SOS בווידג׳ט")
                .setMessage("כפתור ה־SOS יפתח מסך אישור לפני ניסיון לשלוח הודעה מוכנה רק ל־" + contact.name + ". לשם כך Android יבקש הרשאת SMS. בחלק מגרסאות Android חלון המערכת עשוי לנסח את ההרשאה בצורה רחבה, אבל האפליקציה עצמה מבקשת רק SEND_SMS ואין לה הרשאת READ_SMS או RECEIVE_SMS. היא גם לא קוראת אנשי קשר, לא שולחת לגוף רשמי ולא מוסיפה אף אדם שלא בחרת. אם ההרשאה חסרה או השליחה לא זמינה, האפליקציה מציגה חלופות בלי לשלוח שוב אוטומטית.")
                .setPositiveButton("הגדר יעד SOS", (d, w) -> configureTarget(contact))
                .setNegativeButton("לא עכשיו", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void configureTarget(AppConfig.SupportContact contact) {
        if (!config.setOneTapContact(contact.id)) {
            Toast.makeText(this, "לא הצלחתי לשמור את יעד ה־SOS. נסה שוב.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        pendingContactName = contact.name;
        if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            finishConfigured("יעד SOS נשמר: " + contact.name + ". נדרש אישור לפני שליחה.");
            return;
        }

        requestPermissions(new String[]{Manifest.permission.SEND_SMS}, REQUEST_SEND_SMS);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_SEND_SMS) return;

        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        String targetName = pendingContactName.isEmpty() ? "האדם שבחרת" : pendingContactName;
        if (granted) {
            finishConfigured("יעד SOS נשמר: " + targetName + ". נדרש אישור לפני שליחה.");
        } else {
            finishConfigured("היעד נשמר. בלי הרשאת SMS, יוצגו חלופות. שום הודעה לא תישלח אוטומטית.");
        }
    }

    private void finishConfigured(String message) {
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
