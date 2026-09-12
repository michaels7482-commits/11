package app.lomehakim.pilot;

import android.app.Activity;
import android.app.Application;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowInsets;

/**
 * Keeps the main SOS screen clear of enforced edge-to-edge system UI.
 *
 * Android 15+ enforces edge-to-edge for this target SDK, and Android 16 removes
 * the target-36 opt-out. Apply insets to android.R.id.content (the persistent
 * Activity content container), not to the current ScrollView child. MainActivity
 * rebuilds its content after settings/contact changes, so a child listener would
 * silently disappear after the first rebuild and could leave urgent controls
 * underneath system bars.
 */
public class SafeAreaApplication extends Application {
    @Override
    public void onCreate() {
        super.onCreate();
        registerActivityLifecycleCallbacks(new ActivityLifecycleCallbacks() {
            @Override
            public void onActivityCreated(Activity activity, Bundle savedInstanceState) {
                if (!(activity instanceof MainActivity)) return;
                if (Build.VERSION.SDK_INT < 35) return;
                activity.getWindow().getDecorView().post(() -> applyMainSafeArea(activity));
            }

            @Override public void onActivityStarted(Activity activity) { }
            @Override public void onActivityResumed(Activity activity) { }
            @Override public void onActivityPaused(Activity activity) { }
            @Override public void onActivityStopped(Activity activity) { }
            @Override public void onActivitySaveInstanceState(Activity activity, Bundle outState) { }
            @Override public void onActivityDestroyed(Activity activity) { }
        });
    }

    private void applyMainSafeArea(Activity activity) {
        // Keep the API check in the same method as the API-30+ WindowInsets calls so
        // Android Lint can prove the calls are safe with minSdk 26.
        if (Build.VERSION.SDK_INT < 35) return;

        View content = activity.findViewById(android.R.id.content);
        if (content == null) return;

        content.setOnApplyWindowInsetsListener((v, windowInsets) -> {
            Insets safe = windowInsets.getInsets(
                    WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            v.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            return windowInsets;
        });
        content.requestApplyInsets();
    }
}
