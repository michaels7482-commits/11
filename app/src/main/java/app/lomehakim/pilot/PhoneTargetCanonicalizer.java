package app.lomehakim.pilot;

/**
 * Canonicalizes private SOS phone targets without network lookups.
 *
 * Israel-local numbers may be entered in their familiar 0... form and are converted
 * to +972... . International numbers must be explicit (+country... or 00country...).
 * Ambiguous bare foreign/local numbers fail closed instead of guessing a country.
 */
final class PhoneTargetCanonicalizer {
    private PhoneTargetCanonicalizer() { }

    static String canonicalize(String raw) {
        if (raw == null) return "";
        String trimmed = raw.trim();
        if (trimmed.isEmpty()) return "";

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
