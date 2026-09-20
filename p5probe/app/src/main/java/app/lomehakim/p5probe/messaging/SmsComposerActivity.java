package app.lomehakim.p5probe.messaging;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class SmsComposerActivity extends Activity {
    private static final String TAG = "SOS_P5_COMPOSER";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        render(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        render(intent);
    }

    private void render(Intent intent) {
        Uri data = intent == null ? null : intent.getData();
        String body = intent == null ? null : intent.getStringExtra("sms_body");
        if (body == null && intent != null) {
            CharSequence extra = intent.getCharSequenceExtra(Intent.EXTRA_TEXT);
            if (extra != null) body = extra.toString();
        }
        if (body == null) body = "";

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(48, 64, 48, 48);
        root.setBackgroundColor(Color.WHITE);

        TextView title = new TextView(this);
        title.setText("SOS P5 SMS Composer");
        title.setTextSize(22f);
        title.setTextColor(Color.BLACK);
        root.addView(title, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView target = new TextView(this);
        target.setText(data == null ? "" : data.toString());
        target.setTextSize(18f);
        target.setTextColor(Color.DKGRAY);
        root.addView(target, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView message = new TextView(this);
        message.setText(body);
        message.setTextSize(20f);
        message.setTextColor(Color.BLACK);
        message.setPadding(0, 48, 0, 0);
        root.addView(message, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        setContentView(root);
        Log.i(TAG, "uri=" + (data == null ? "" : data.toString()) + " body=" + body);
    }
}
