package app.lomehakim.pilot;

import android.app.Activity;
import android.app.Application;
import android.os.Bundle;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;

/**
 * Applies system-bar safe-area padding to the main scroll container.
 *
 * Android 16 (targetSdk 36) enforces edge-to-edge layouts, so app content can otherwise
 * render under the status/navigation bars. Keeping this in one application-level hook lets
 * the existing screen stay simple while ensuring the distress controls remain unobscured.
 */
public class SafeAreaApplication extends Application {
    @Override
    public void onCreate() {
        super.onCreate();
        registerActivityLifecycleCallbacks(new ActivityLifecycleCallbacks() {
            @Override
            public void onActivityCreated(Activity activity, Bundle savedInstanceState) {
                if (!(activity instanceof MainActivity)) return;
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

    @SuppressWarnings("deprecation")
    private void applyMainSafeArea(Activity activity) {
        View content = activity.findViewById(android.R.id.content);
        if (!(content instanceof ViewGroup)) return;
        ViewGroup contentGroup = (ViewGroup) content;
        if (contentGroup.getChildCount() == 0) return;

        View screen = contentGroup.getChildAt(0);
        screen.setOnApplyWindowInsetsListener((v, insets) -> {
            int left = insets.getSystemWindowInsetLeft();
            int top = insets.getSystemWindowInsetTop();
            int right = insets.getSystemWindowInsetRight();
            int bottom = insets.getSystemWindowInsetBottom();
            v.setPadding(left, top, right, bottom);
            return insets;
        });
        screen.requestApplyInsets();
    }
}
