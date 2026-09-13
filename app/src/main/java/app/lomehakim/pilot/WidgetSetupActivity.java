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
    private static final String STATE_WIDGET_ID = "state_widget_id";
    private static final String STATE_INTERNAL_SETUP_STARTED = "state_internal_setup_started";

    private int appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID;
    private boolean internalSetupStarted = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setResult(RESULT_CANCELED);

        Intent incoming = getIntent();
        if (incoming == null || !AppWidgetManager.ACTION_APPWIDGET_CONFIGURE.equals(incoming.getAction())) {
            finish();
            return;
        }

        if (savedInstanceState != null) {
            appWidgetId = savedInstanceState.getInt(
                    STATE_WIDGET_ID,
                    AppWidgetManager.INVALID_APPWIDGET_ID
            );
            internalSetupStarted = savedInstanceState.getBoolean(
                    STATE_INTERNAL_SETUP_STARTED,
                    false
            );
        } else {
            appWidgetId = incoming.getIntExtra(
                    AppWidgetManager.EXTRA_APPWIDGET_ID,
                    AppWidgetManager.INVALID_APPWIDGET_ID
            );
        }

        if (!isOwnWidget(appWidgetId)) {
            finish();
            return;
        }

        // Android may recreate this exported wrapper while the private setup Activity
        // is still on top. Never launch a second target/permission flow automatically.
        if (internalSetupStarted) return;
        internalSetupStarted = true;

        Intent setup = new Intent(this, OneTapSetupActivity.class);
        setup.putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId);
        startActivityForResult(setup, REQUEST_INTERNAL_SETUP);
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        outState.putInt(STATE_WIDGET_ID, appWidgetId);
        outState.putBoolean(STATE_INTERNAL_SETUP_STARTED, internalSetupStarted);
        super.onSaveInstanceState(outState);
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
