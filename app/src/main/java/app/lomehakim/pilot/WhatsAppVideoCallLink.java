package app.lomehakim.pilot;

import android.net.Uri;

import java.util.List;

final class WhatsAppVideoCallLink {
    private static final String HOST = "call.whatsapp.com";

    private WhatsAppVideoCallLink() { }

    static String canonicalize(String raw) {
        if (raw == null) return "";
        String value = raw.trim();
        if (value.isEmpty()) return "";
        try {
            Uri uri = Uri.parse(value);
            if (!"https".equalsIgnoreCase(uri.getScheme())) return "";
            if (!HOST.equalsIgnoreCase(uri.getHost())) return "";
            if (uri.getUserInfo() != null || uri.getPort() != -1) return "";
            if (uri.getQuery() != null || uri.getFragment() != null) return "";

            List<String> segments = uri.getPathSegments();
            if (segments.size() != 2) return "";
            if (!"video".equalsIgnoreCase(segments.get(0))) return "";

            String token = segments.get(1);
            if (token == null || !token.matches("[A-Za-z0-9_-]{8,128}")) return "";
            return "https://" + HOST + "/video/" + token;
        } catch (RuntimeException ignored) {
            return "";
        }
    }
}
