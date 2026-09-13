package app.lomehakim.pilot;

import android.app.Activity;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProviderInfo;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;

/**
 * Narrow exported boundary used only by Android's app-widget configuration flow.
 * The actual SOS target/permission UI remains in the non-exported OneTapSetupActivity.
 */
public class WidgetSetupActivity extends Activity {
    private static final int REQUEST_INTERNAL_SETUP = 7010;
    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);

        Intent incoming = getIntent();
        if (incoming == null || !AppWidgetManager.ACTION_APPWIDGET_CONFIGURE.equals(incoming.getAction())) {
            finish();
            return;
        }

        appWidgetId = incoming.getIntExtra(
                AppWidgetManager.EXTRA_APPWIDGET_ID,
                AppWidgetManager.INVALID_APPWIDGET_ID
        );
        if (!isOwnWidget(appWidgetId)) {
            finish();
            return;
        }

        Intent setup = new Intent(this, OneTapSetupActivity.class);
        setup.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
        startActivityForResult(setup, REQUEST_INTERNAL_SETUP);
    }

    private boolean isOwnWidget(int widgetId) {
        if (widgetId == AppWidgetManager.INVALID_APPWIDGET_ID) return false;
        AppWidgetProviderInfo info;
        try {
            info = AppWidgetManager.getInstance(this).getAppWidgetInfo(widgetId);
        } catch (RuntimeException e) {
            return false;
        }
        ComponentName expected = new ComponentName(this, QuickHelpWidgetProvider.class);
        return info != null && expected.equals(info.provider);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_INTERNAL_SETUP) return;

        if (resultCode == RESULT_OK && data != null
                && data.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,
                AppWidgetManager.INVALID_APPWIDGET_ID) == appWidgetId) {
            Intent result = new Intent();
            result.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
            setResult(RESULT_OK, result);
        } else {
            setResult(RESULT_CANCELED);
        }
        finish();
    }
}
