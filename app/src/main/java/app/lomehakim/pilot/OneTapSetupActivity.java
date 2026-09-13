package app.lomehakim.pilot;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.telephony.SubscriptionManager;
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

        if (config.personalDataLoadFailed()) {
            new AlertDialog.Builder(this)
                    .setTitle("לא ניתן להגדיר SOS כרגע")
                    .setMessage("המעגל הפרטי המוצפן לא נקרא, ולכן האפליקציה לא משנה יעד SOS ולא מבקשת הרשאת SMS. פתח את האפליקציה כדי לנסות לקרוא מחדש או לבצע איפוס מאובטח במפורש.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("קודם מגדירים אדם ל־🔴")
                    .setMessage("כדי ש־SOS בלחיצה אחת יידע למי לפנות, צריך קודם להגדיר אדם פרטי אחד לפחות לרמה האדומה. שום גוף רשמי לא נוסף אוטומטית.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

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
                .setTitle("למי SOS בלחיצה אחת יפנה? בוחרים עכשיו בזמן רגוע")
                .setItems(labels, (d, which) -> showConsent(contacts.get(which)))
                .setNegativeButton("ביטול", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showConsent(AppConfig.SupportContact contact) {
        new AlertDialog.Builder(this)
                .setTitle("SOS בלחיצה אחת")
                .setMessage("לחיצה אחת על SOS תפנה רק ל־" + contact.name + ". האפליקציה תנסה לשלוח מיד SMS ישיר לאותו אדם, ובאותה פעולה תפתח WhatsApp לאותו אדם עם אותה הודעה מוכנה. WhatsApp עצמו שומר את פעולת השליחה הסופית בידי המשתמש ולכן ייתכן שתידרש שם לחיצה אחת על ‘שלח’.\n\nהאפליקציה עצמה מבקשת רק SEND_SMS כדי לאפשר SMS ישיר. היא אינה מבקשת READ_SMS או RECEIVE_SMS, אינה קוראת את כל אנשי הקשר ואינה מוסיפה גוף רשמי או אדם שלא בחרת. אם ערוץ אחד אינו זמין, הערוץ האחר נשאר זמין והיעד לעולם אינו מוחלף אוטומטית.")
                .setPositiveButton("הפעל SOS בלחיצה אחת", (d, w) -> configureTarget(contact))
                .setNegativeButton("לא עכשיו", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void configureTarget(AppConfig.SupportContact contact) {
        if (config.personalDataLoadFailed()) {
            Toast.makeText(this, "המעגל הפרטי נעול להגנה. יעד SOS לא שונה.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        // Prove calm-time readiness before persisting one-tap. Emergency dispatch uses
        // this same canonicalizer, so setup must never claim "active" for a target that
        // would later fail closed because of an ambiguous number, extension, pause or wait.
        String canonicalPhone = PhoneTargetCanonicalizer.canonicalize(contact.phone);
        if (canonicalPhone.isEmpty()) {
            pendingContactName = "";
            Toast.makeText(this, "המספר של " + contact.name + " אינו חד־משמעי ל־SOS בלחיצה אחת. ערוך/י אותו למספר ישראלי רגיל או למספר בינלאומי עם קידומת מדינה, בלי שלוחה או השהיה.", Toast.LENGTH_LONG).show();
            chooseTarget(config.contactsFor(MainActivity.Level.RED));
            return;
        }

        if (!config.setOneTapContact(contact.id)) {
            Toast.makeText(this, "לא הצלחתי לשמור את יעד ה־SOS. נסה שוב.", Toast.LENGTH_LONG).show();
            finish();
            return;
        }

        pendingContactName = contact.name;
        if (checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED) {
            finishConfiguredWithReadiness(contact.name);
            return;
        }

        requestPermissions(new String[]{Manifest.permission.SEND_SMS}, REQUEST_SEND_SMS);
    }

    @Override
    protected void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_SEND_SMS) return;

        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        String targetName = pendingContactName.isEmpty() ? "האדם שבחרת" : pendingContactName;
        if (granted) {
            finishConfiguredWithReadiness(targetName);
        } else {
            finishConfigured("היעד נשמר. בלי הרשאת SMS, לחיצה על SOS תפתח WhatsApp עם ההודעה מוכנה ותשמור את אותו יעד.");
        }
    }

    private void finishConfiguredWithReadiness(String targetName) {
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_TELEPHONY_MESSAGING)) {
            finishConfigured("היעד נשמר ל־" + targetName + ". במכשיר הזה אין יכולת SMS ישירה; לחיצה על SOS תפתח WhatsApp עם ההודעה מוכנה לאותו אדם.");
            return;
        }

        int subscriptionId;
        try {
            subscriptionId = SubscriptionManager.getDefaultSmsSubscriptionId();
        } catch (RuntimeException e) {
            finishConfigured("היעד נשמר ל־" + targetName + ". Android לא הצליח לאמת כרגע SIM ברירת מחדל ל־SMS; WhatsApp נשאר מוכן לאותו אדם.");
            return;
        }

        if (subscriptionId == SubscriptionManager.INVALID_SUBSCRIPTION_ID) {
            finishConfigured("היעד נשמר ל־" + targetName + ". כדי ש־SMS ייצא אוטומטית בלחיצה אחת, בחר/י בהגדרות Android SIM ברירת מחדל לשליחת SMS. עד אז WhatsApp ייפתח מוכן לאותו אדם.");
            return;
        }

        finishConfigured("SOS בלחיצה אחת פעיל ל־" + targetName + " — SMS ישיר + WhatsApp מוכן");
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
