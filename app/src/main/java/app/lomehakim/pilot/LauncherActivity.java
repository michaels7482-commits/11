package app.lomehakim.pilot;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/**
 * Minimal exported launcher boundary.
 *
 * External launchers and static shortcuts may open this Activity, but it never
 * accepts or interprets distress-level actions and can never dispatch SOS.
 * All actionable product UI lives behind the non-exported HomeActivity.
 */
public final class LauncherActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        startActivity(new Intent(this, HomeActivity.class));
        finish();
    }
}
