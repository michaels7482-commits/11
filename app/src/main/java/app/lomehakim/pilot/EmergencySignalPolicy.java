package app.lomehakim.pilot;

/**
 * Cross-channel SOS recognition contract.
 *
 * SMS and WhatsApp notification sounds are controlled on the receiving device,
 * not by this sender app. Therefore every RED dispatch also carries a stable,
 * human-readable emergency signature that survives either transport.
 */
final class EmergencySignalPolicy {
    static final String HEADER = "🔴 רמזור SOS — הודעת חירום";

    private EmergencySignalPolicy() { }

    static String wrapRedMessage(String raw) {
        String body = raw == null ? "" : raw.trim();
        if (body.startsWith(HEADER)) return body;
        if (body.isEmpty()) return HEADER + "\nבבקשה צור/י קשר עכשיו.";
        return HEADER + "\n" + body;
    }

    static String trustedContactSetupText() {
        return "רמזור SOS — הכנת צליל חירום אצל איש הקשר\n\n"
                + "חשוב: אפליקציית רמזור אינה יכולה לכפות מרחוק את צליל ההתראה של WhatsApp או של אפליקציית ה-SMS במכשיר המקבל. "
                + "הצליל נקבע במכשיר של איש הקשר.\n\n"
                + "WhatsApp: פתח/י את הצ'אט איתי > השם שלי > התראות > צליל התראה, ובחר/י צליל ייחודי שתזהה/י מיד כ'רמזור SOS'. "
                + "הגדרות המכשיר יכולות להשתיק או לשנות את ההתראה.\n\n"
                + "SMS: אם אפליקציית ההודעות במכשיר מאפשרת צליל נפרד לשיחה/איש קשר, בחר/י שם צליל ייחודי. האפשרות והמיקום משתנים בין מכשירים ואפליקציות.\n\n"
                + "כל הודעת חירום שיוצאת מרמזור מתחילה גם בחתימה: " + HEADER + ".";
    }
}
