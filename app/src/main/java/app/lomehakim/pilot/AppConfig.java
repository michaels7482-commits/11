package app.lomehakim.pilot;

import android.content.Context;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

final class AppConfig {
    static final int VERSION = 8;

    static final class SupportContact {
        String id;
        String name;
        String phone;
        String role;
        String whatsappVideoCallLink = "";
        boolean green;
        boolean yellow;
        boolean red;

        SupportContact(String id, String name, String phone, String role, boolean green, boolean yellow, boolean red) {
            this.id = (id == null || id.isEmpty()) ? UUID.randomUUID().toString() : id;
            this.name = clean(name, "איש קשר");
            this.phone = clean(phone, "");
            this.role = clean(role, "אדם קרוב");
            this.green = green;
            this.yellow = yellow;
            this.red = red;
        }

        SupportContact(
                String id,
                String name,
                String phone,
                String role,
                boolean green,
                boolean yellow,
                boolean red,
                String whatsappVideoCallLink) {
            this(id, name, phone, role, green, yellow, red);
            this.whatsappVideoCallLink = WhatsAppVideoCallLink.canonicalize(whatsappVideoCallLink);
        }

        boolean allowed(MainActivity.Level level) {
            if (level == MainActivity.Level.GREEN) return green;
            if (level == MainActivity.Level.YELLOW) return yellow;
            return red;
        }

        JSONObject toJson() throws Exception {
            JSONObject o = new JSONObject();
            o.put("id", id);
            o.put("name", name);
            o.put("phone", phone);
            o.put("role", role);
            o.put("whatsappVideoCallLink", whatsappVideoCallLink);
            o.put("green", green);
            o.put("yellow", yellow);
            o.put("red", red);
            return o;
        }

        static SupportContact fromJson(JSONObject o) {
            SupportContact contact = new SupportContact(
                    o.optString("id", ""),
                    o.optString("name", "איש קשר"),
                    o.optString("phone", ""),
                    o.optString("role", "אדם קרוב"),
                    o.optBoolean("green", true),
                    o.optBoolean("yellow", true),
                    o.optBoolean("red", true));
            contact.whatsappVideoCallLink = WhatsAppVideoCallLink.canonicalize(
                    o.optString("whatsappVideoCallLink", ""));
            return contact;
        }
    }

    static final class OfficialService {
        final String id;
        final String name;
        final String phone;
        final String whatsapp;
        final String note;
        boolean enabled;

        OfficialService(String id, String name, String phone, String whatsapp, String note, boolean enabled) {
            this.id = id;
            this.name = name;
            this.phone = phone;
            this.whatsapp = whatsapp == null ? "" : whatsapp;
            this.note = note == null ? "" : note;
            this.enabled = enabled;
        }
    }

    final List<SupportContact> contacts = new ArrayList<>();
    final List<OfficialService> services = new ArrayList<>();

    String greenMessage = "משהו מתחיל לעלות. אני רוצה קשר. לא צריך לפתור או לתחקר — רק להיות איתי. אם אפשר, צור/י איתי קשר.";
    String yellowMessage = "קשה לי עכשיו. אני צריך/ה קשר בהקדם. ייתכן שיהיה לי קשה להסביר או לדבר. בבקשה צור/י איתי קשר כשאת/ה רואה את ההודעה.";
    String redMessage = "🆘 רמזור בולנס — הודעת חירום\nצריך עזרה עכשיו. אני צריך/ה שמישהו יהיה איתי עכשיו. ייתכן שיהיה לי קשה לדבר או להסביר. בבקשה צור/י איתי קשר עכשיו.";
    String oneTapMessage = "🆘 רמזור בולנס — הודעת חירום\nצריך עזרה עכשיו. בבקשה צור/י איתי קשר מיד. קשה לי לדבר.";

    // Kept only so installs upgrading from earlier development builds can be read safely.
    boolean oneTapSmsEnabled = false;
    String oneTapContactId = "";

    private final SecureStore store;
    private boolean personalDataLoadFailed;

    private AppConfig(Context context) {
        store = new SecureStore(context);
        addOfficialDefaults();
    }

    static AppConfig load(Context context) {
        AppConfig c = new AppConfig(context);
        String raw = c.store.load();
        if (c.store.lastLoadFailed()) {
            c.personalDataLoadFailed = true;
            return c;
        }
        if (raw == null || raw.trim().isEmpty() || raw.trim().equals("[]")) return c;
        try {
            String t = raw.trim();
            if (t.startsWith("[")) {
                JSONArray old = new JSONArray(t);
                for (int i = 0; i < old.length(); i++) {
                    JSONObject o = old.optJSONObject(i);
                    if (o == null) continue;
                    String phone = o.optString("phone", "").trim();
                    if (!phone.isEmpty()) {
                        c.contacts.add(new SupportContact("", o.optString("name", "איש קשר"), phone,
                                "אדם קרוב", true, true, true));
                    }
                }
                c.requireUniqueContactIds();
                if (!c.save()) c.personalDataLoadFailed = true;
                return c;
            }

            JSONObject root = new JSONObject(t);
            JSONArray arr = root.optJSONArray("contacts");
            if (arr != null) {
                for (int i = 0; i < arr.length(); i++) {
                    JSONObject o = arr.optJSONObject(i);
                    if (o == null) continue;
                    SupportContact sc = SupportContact.fromJson(o);
                    if (!sc.phone.isEmpty()) c.contacts.add(sc);
                }
            }
            // An SOS target is an opaque exact id. Duplicate ids make that target ambiguous,
            // so never choose the first match silently even when the encrypted payload decrypts.
            c.requireUniqueContactIds();
            c.greenMessage = root.optString("greenMessage", c.greenMessage);
            c.yellowMessage = root.optString("yellowMessage", c.yellowMessage);
            c.redMessage = root.optString("redMessage", c.redMessage);
            c.oneTapContactId = root.optString("oneTapContactId", "");

            // Never reactivate a persisted permission toggle when loading data.
            c.oneTapSmsEnabled = false;

            // Never migrate or infer a new SOS target. The exact previously selected private
            // contact must still exist, still be RED, and still resolve to one unambiguous
            // emergency endpoint under the same canonicalizer used at dispatch time.
            if (c.oneTapContact() == null) c.oneTapContactId = "";

            JSONObject enabled = root.optJSONObject("officialEnabled");
            if (enabled != null) {
                for (OfficialService s : c.services) s.enabled = enabled.optBoolean(s.id, s.enabled);
            }
        } catch (Exception ignored) {
            // Decryption may succeed while the authenticated plaintext is still structurally
            // unusable (for example after an interrupted legacy migration). Treat that as a
            // personal-data load failure too; never overwrite the existing encrypted payload.
            c.contacts.clear();
            c.oneTapContactId = "";
            c.oneTapSmsEnabled = false;
            c.personalDataLoadFailed = true;
        }
        return c;
    }

    boolean personalDataLoadFailed() {
        return personalDataLoadFailed;
    }

    boolean save() {
        if (personalDataLoadFailed) return false;
        String previousTargetId = oneTapContactId;
        try {
            requireUniqueContactIds();
            if (oneTapContact() == null) oneTapContactId = "";
            oneTapSmsEnabled = false;

            JSONObject root = new JSONObject();
            root.put("version", VERSION);
            JSONArray arr = new JSONArray();
            for (SupportContact c : contacts) arr.put(c.toJson());
            root.put("contacts", arr);
            root.put("greenMessage", greenMessage);
            root.put("yellowMessage", yellowMessage);
            root.put("redMessage", redMessage);
            root.put("oneTapSmsEnabled", false);
            root.put("oneTapContactId", oneTapContactId);
            JSONObject enabled = new JSONObject();
            for (OfficialService s : services) enabled.put(s.id, s.enabled);
            root.put("officialEnabled", enabled);
            store.save(root.toString());
            return true;
        } catch (Exception ignored) {
            oneTapContactId = previousTargetId;
            oneTapSmsEnabled = false;
            return false;
        }
    }

    boolean resetPersonalDataAfterLoadFailure() {
        if (!personalDataLoadFailed) return true;
        // One destructive operation only. If the encrypted payload cannot be removed, remain
        // locked. If removal succeeds, absence of a payload is already the canonical empty state;
        // do not add a second write that could fail after the old data has been deleted.
        if (!store.clear()) return false;
        contacts.clear();
        oneTapSmsEnabled = false;
        oneTapContactId = "";
        personalDataLoadFailed = false;
        return true;
    }

    boolean clearPersonalContacts() {
        if (personalDataLoadFailed) return false;
        List<SupportContact> previousContacts = new ArrayList<>(contacts);
        String previousTargetId = oneTapContactId;
        contacts.clear();
        oneTapSmsEnabled = false;
        oneTapContactId = "";
        if (save()) return true;
        contacts.clear();
        contacts.addAll(previousContacts);
        oneTapContactId = previousTargetId;
        oneTapSmsEnabled = false;
        return false;
    }

    SupportContact primaryContact() {
        return contacts.isEmpty() ? null : contacts.get(0);
    }

    private String emergencyCanonicalPhone(SupportContact contact) {
        if (contact == null) return "";
        return PhoneTargetCanonicalizer.canonicalize(contact.phone);
    }

    private boolean emergencyTargetReady(SupportContact contact) {
        return !emergencyCanonicalPhone(contact).isEmpty();
    }

    private SupportContact emergencySnapshot(SupportContact contact) {
        String canonicalPhone = emergencyCanonicalPhone(contact);
        if (canonicalPhone.isEmpty()) return null;
        return new SupportContact(contact.id, contact.name, canonicalPhone, contact.role,
                contact.green, contact.yellow, contact.red, contact.whatsappVideoCallLink);
    }

    SupportContact oneTapContact() {
        if (oneTapContactId == null || oneTapContactId.trim().isEmpty()) return null;
        SupportContact selected = contactById(oneTapContactId);
        SupportContact redSelected = selected != null && selected.red ? selected : null;
        return emergencyTargetReady(redSelected) ? redSelected : null;
    }

    boolean setOneTapContact(String contactId) {
        SupportContact c = contactById(contactId);
        if (c == null || !c.red || !emergencyTargetReady(c)) return false;
        String previousTargetId = oneTapContactId;
        oneTapContactId = c.id;
        oneTapSmsEnabled = false;
        if (save()) return true;
        oneTapContactId = previousTargetId;
        return false;
    }

    boolean makePrimary(String contactId) {
        if (personalDataLoadFailed) return false;
        List<SupportContact> previousContacts = new ArrayList<>(contacts);
        for (int i = 0; i < contacts.size(); i++) {
            if (contacts.get(i).id.equals(contactId)) {
                SupportContact c = contacts.remove(i);
                contacts.add(0, c);
                if (save()) return true;
                contacts.clear();
                contacts.addAll(previousContacts);
                return false;
            }
        }
        return false;
    }

    boolean removeContact(String contactId) {
        if (personalDataLoadFailed) return false;
        List<SupportContact> previousContacts = new ArrayList<>(contacts);
        String previousTargetId = oneTapContactId;
        boolean removed = false;
        for (int i = contacts.size() - 1; i >= 0; i--) {
            if (contacts.get(i).id.equals(contactId)) {
                contacts.remove(i);
                removed = true;
            }
        }
        if (!removed) return false;
        if (contactId != null && contactId.equals(oneTapContactId)) oneTapContactId = "";
        oneTapSmsEnabled = false;
        if (save()) return true;
        contacts.clear();
        contacts.addAll(previousContacts);
        oneTapContactId = previousTargetId;
        oneTapSmsEnabled = false;
        return false;
    }

    SupportContact contactById(String id) {
        if (id == null || id.isEmpty()) return null;
        for (SupportContact c : contacts) if (c.id.equals(id)) return c;
        return null;
    }

    OfficialService serviceById(String id) {
        for (OfficialService s : services) if (s.id.equals(id)) return s;
        return null;
    }

    List<SupportContact> contactsFor(MainActivity.Level level) {
        List<SupportContact> out = new ArrayList<>();
        for (SupportContact c : contacts) {
            if (!c.allowed(level)) continue;
            if (level == MainActivity.Level.RED) {
                SupportContact snapshot = emergencySnapshot(c);
                if (snapshot == null) continue;
                out.add(snapshot);
            } else {
                out.add(c);
            }
        }
        return out;
    }

    List<OfficialService> enabledServices() {
        List<OfficialService> out = new ArrayList<>();
        for (OfficialService s : services) if (s.enabled) out.add(s);
        return out;
    }

    String messageFor(MainActivity.Level level) {
        if (level == MainActivity.Level.GREEN) return greenMessage;
        if (level == MainActivity.Level.YELLOW) return yellowMessage;
        return redMessage;
    }

    private void requireUniqueContactIds() throws Exception {
        Set<String> ids = new HashSet<>();
        for (SupportContact c : contacts) {
            if (c.id == null || c.id.trim().isEmpty() || !ids.add(c.id)) {
                throw new Exception("Ambiguous private contact id");
            }
        }
    }

    private void addOfficialDefaults() {
        services.add(new OfficialService("natal", "נט״ל", "*3362", "", "קו סיוע לטראומה על רקע מלחמה וטרור — 24/7", true));
        services.add(new OfficialService("one_soul", "נפש אחת — אגף השיקום", "*8944", "", "קו תמיכה 24/7 של אגף השיקום", true));
        services.add(new OfficialService("eran", "ער״ן", "1201", "", "עזרה ראשונה נפשית — 24/7", true));
    }

    private static String clean(String s, String fallback) {
        if (s == null) return fallback;
        String t = s.trim();
        return t.isEmpty() ? fallback : t;
    }
}
