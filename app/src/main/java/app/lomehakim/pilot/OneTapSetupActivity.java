package app.lomehakim.pilot;

import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Toast;

import java.util.List;

public class OneTapSetupActivity extends Activity {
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

        List<AppConfig.SupportContact> redContacts = config.contactsFor(MainActivity.Level.RED);
        if (redContacts.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("קודם מגדירים אדם ל־🔴")
                    .setMessage("כדי ש־SOS מהיר יידע למי לפנות, צריך קודם להגדיר אדם פרטי אחד לפחות לרמה האדומה. שום גוף רשמי לא נוסף אוטומטית.")
                    .setPositiveButton("פתח את האפליקציה", (d, w) -> {
                        startActivity(new Intent(this, MainActivity.class));
                        finish();
                    })
                    .setNegativeButton("ביטול", (d, w) -> finish())
                    .setOnCancelListener(d -> finish())
                    .show();
            return;
        }

        // Always ask the user to confirm the exact private target when configuring/reconfiguring
        // the widget. No target is inferred merely because only one RED contact exists.
        chooseTarget(redContacts);
    }

    private void chooseTarget(List<AppConfig.SupportContact> contacts) {
        String[] labels = new String[contacts.size()];
        for (int i = 0; i < contacts.size(); i++) {
            AppConfig.SupportContact c = contacts.get(i);
            labels[i] = c.name + " · " + c.role;
        }

        // Keep the selectable target list directly visible. Some Android themes do not reliably
        // render a message and a list together inside the stock AlertDialog.
        new AlertDialog.Builder(this)
                .setTitle("למי SOS מהיר יפנה? בוחרים עכשיו בזמן רגוע")
                .setItems(labels, (d, which) -> showConsent(contacts.get(which)))
                .setNegativeButton("ביטול", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

    private void showConsent(AppConfig.SupportContact contact) {
        new AlertDialog.Builder(this)
                .setTitle("SOS מהיר")
                .setMessage("לחיצה על הווידג׳ט האדום תפתח מיד הודעת SMS מוכנה רק ל־" + contact.name + ". בגלל מגבלות האבטחה של Android, השליחה עצמה מאושרת באפליקציית ההודעות. האפליקציה לא קוראת SMS, לא שולחת לגוף רשמי ולא מוסיפה אנשים שלא בחרת.")
                .setPositiveButton("הגדר יעד SOS מהיר", (d, w) -> {
                    if (!config.setOneTapContact(contact.id)) {
                        Toast.makeText(this, "לא הצלחתי לשמור את יעד ה־SOS. נסה שוב.", Toast.LENGTH_LONG).show();
                        finish();
                        return;
                    }
                    finishConfigured("SOS מהיר מוגדר ל־" + contact.name);
                })
                .setNegativeButton("לא עכשיו", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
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
