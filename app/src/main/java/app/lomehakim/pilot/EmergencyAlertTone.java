package app.lomehakim.pilot;

import android.media.AudioManager;
import android.media.ToneGenerator;
import android.os.Handler;
import android.os.Looper;

/**
 * Canonical in-app SOS recognition tone.
 *
 * This does not and cannot replace the receiver's WhatsApp/SMS notification tone.
 * It defines the recognizable pattern used by SOS itself for preview and for any
 * future first-party companion alert path that runs inside this app.
 */
final class EmergencyAlertTone {
    private EmergencyAlertTone() { }

    static void playPreview() {
        ToneGenerator tone = new ToneGenerator(AudioManager.STREAM_NOTIFICATION, 88);
        Handler h = new Handler(Looper.getMainLooper());

        // Distinctive non-siren pattern: short-short-long.
        h.post(() -> tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 170));
        h.postDelayed(() -> tone.startTone(ToneGenerator.TONE_PROP_BEEP2, 170), 300);
        h.postDelayed(() -> tone.startTone(ToneGenerator.TONE_PROP_BEEP, 620), 620);
        h.postDelayed(tone::release, 1450);
    }
}
