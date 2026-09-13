package app.lomehakim.pilot;

/**
 * Canonicalizes private SOS phone targets without network lookups.
 *
 * Israel-local numbers may be entered in their familiar 0... form and are converted
 * to +972... . International numbers must be explicit (+country... or 00country...).
 * Ambiguous bare foreign/local numbers fail closed instead of guessing a country.
 * Extension/pause/wait syntax and ambiguous international trunk-prefix notation are
 * rejected instead of accidentally producing a different emergency endpoint.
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

        // International notation such as +972 (0) 50... contains an optional domestic
        // trunk prefix. Without a full numbering-plan parser, silently dropping or keeping
        // that zero could change the endpoint. Fail closed and require an unambiguous E.164
        // style number instead. Parentheses used for ordinary local formatting remain valid.
        if (trimmed.matches(".*\\(\\s*0\\s*\\).*") && (trimmed.startsWith("+") || trimmed.replaceAll("[^0-9]", "").startsWith("00"))) {
            return "";
        }

        boolean explicitInternational = trimmed.startsWith("+");
        String digits = trimmed.replaceAll("[^0-9]", "");

        if (digits.startsWith("00")) {
            digits = digits.substring(2);
            explicitInternational = true;
        }

        if (digits.length() < 8 || digits.length() > 15) return "";
        if (explicitInternational && digits.startsWith("0")) return "";

        // Israel's country code must never be followed by the domestic trunk zero.
        // +9720... / 009720... / bare 9720... are ambiguous/invalid for this fail-closed
        // SOS path and must be corrected during calm-time setup rather than guessed.
        if (digits.startsWith("9720")) return "";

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
