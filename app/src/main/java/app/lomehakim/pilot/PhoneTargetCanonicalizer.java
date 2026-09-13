package app.lomehakim.pilot;

/**
 * Canonicalizes private SOS phone targets without network lookups.
 *
 * Israel-local numbers may be entered in their familiar 0... form and are converted
 * to +972... . International numbers must be explicit (+country... or 00country...).
 * Ambiguous bare foreign/local numbers fail closed instead of guessing a country.
 * Extension/pause/wait syntax is rejected instead of accidentally appending its digits
 * to the emergency endpoint.
 */
final class PhoneTargetCanonicalizer {
    private PhoneTargetCanonicalizer() { }

    static String canonicalize(String raw) {
        if (raw == null) return "";
        String trimmed = raw.trim();
        if (trimmed.isEmpty()) return "";

        // Only ordinary visual phone-number formatting is safe to normalize. Characters
        // such as x/ext, #, comma or semicolon can encode extensions, pauses or waits; if
        // their digits were silently concatenated they could produce a different endpoint.
        if (!trimmed.matches("[0-9+().\\-\\s]+")) return "";
        int plus = trimmed.indexOf('+');
        if (plus >= 0 && (plus != 0 || trimmed.indexOf('+', 1) >= 0)) return "";

        boolean explicitInternational = trimmed.startsWith("+");
        String digits = trimmed.replaceAll("[^0-9]", "");

        if (digits.startsWith("00")) {
            digits = digits.substring(2);
            explicitInternational = true;
        }

        if (digits.length() < 8 || digits.length() > 15) return "";
        if (explicitInternational && digits.startsWith("0")) return "";

        if (explicitInternational) return "+" + digits;
        if (digits.startsWith("972")) return "+" + digits;

        // Israel-local private numbers: landline/mobile forms beginning with 0.
        if (digits.startsWith("0") && digits.length() >= 9 && digits.length() <= 10) {
            return "+972" + digits.substring(1);
        }

        // A bare number with no explicit country code is ambiguous; never guess.
        return "";
    }

    static String whatsAppDigits(String raw) {
        String canonical = canonicalize(raw);
        return canonical.startsWith("+") ? canonical.substring(1) : "";
    }
}
