#!/usr/bin/env python3
import sys
from pathlib import Path

STORE = Path("app/src/main/java/app/lomehakim/pilot/SecureStore.java")
CONFIG = Path("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
MAIN = Path("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
QUICK = Path("app/src/main/java/app/lomehakim/pilot/QuickHelpActivity.java")
SETUP = Path("app/src/main/java/app/lomehakim/pilot/OneTapSetupActivity.java")


def fail(message: str) -> None:
    print(f"SECURE STORE FAIL-CLOSED FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def read(path: Path) -> str:
    require(path.is_file(), f"missing {path}")
    return path.read_text(encoding="utf-8")


def method_slice(text: str, start_marker: str, end_marker: str) -> str:
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[start:end]


def main() -> None:
    store = read(STORE)
    config = read(CONFIG)
    main_ui = read(MAIN)
    quick = read(QUICK)
    setup = read(SETUP)

    require('Cipher.getInstance("AES/GCM/NoPadding")' in store, "AES-GCM storage missing")
    require('.setKeySize(256)' in store, "256-bit Android Keystore key requirement missing")
    require('String load()' in store and 'lastLoadFailed = true' in store, "load failures are not tracked")
    require('boolean clear()' in store, "secure clear must return success/failure")
    require('preferences.edit().remove(VALUE_KEY).commit()' in store, "secure clear must be synchronous")
    require('putString(VALUE_KEY, value).commit()' in store, "encrypted save must be synchronous")
    require('if (!ok) throw new IllegalStateException("Secure preferences commit failed")' in store,
            "encrypted save must fail closed if disk commit fails")

    require('private boolean personalDataLoadFailed' in config, "AppConfig load-failure lock missing")
    require('if (c.store.lastLoadFailed())' in config, "AppConfig ignores keystore/decrypt failure")
    require('if (personalDataLoadFailed) return false;' in config, "save must fail closed while data is locked")
    require('boolean resetPersonalDataAfterLoadFailure()' in config, "explicit secure reset path missing")
    require('if (!store.clear()) return false;' in config, "reset must require successful ciphertext removal")
    require('personalDataLoadFailed = false;' in config, "successful explicit reset must unlock clean state")

    # An exact one-tap target is keyed by opaque contact id. Duplicate ids make that
    # target ambiguous and must lock private data instead of silently choosing first.
    require('private void requireUniqueContactIds() throws Exception' in config,
            "private-contact id uniqueness validator missing")
    require('Set<String> ids = new HashSet<>()' in config,
            "private-contact uniqueness set missing")
    require('!ids.add(c.id)' in config,
            "duplicate private-contact ids are not rejected")
    if config.count('c.requireUniqueContactIds();') < 2:
        fail("contact ids must be validated for legacy and structured encrypted payloads")
    require('requireUniqueContactIds();\n            if (oneTapContact() == null)' in config,
            "save must reject ambiguous ids before resolving one-tap target")
    require('throw new Exception("Ambiguous private contact id")' in config,
            "duplicate-id ambiguity must flow into fail-closed load/save handling")

    # Destructive/reordering mutations of the private circle must be transactional.
    clear_contacts = method_slice(config, 'boolean clearPersonalContacts()', 'SupportContact primaryContact()')
    require('List<SupportContact> previousContacts = new ArrayList<>(contacts);' in clear_contacts,
            "clearPersonalContacts must snapshot contacts")
    require('String previousTargetId = oneTapContactId;' in clear_contacts,
            "clearPersonalContacts must snapshot one-tap target")
    require('if (save()) return true;' in clear_contacts,
            "clearPersonalContacts must confirm encrypted persistence")
    require('contacts.addAll(previousContacts);' in clear_contacts and 'oneTapContactId = previousTargetId;' in clear_contacts,
            "clearPersonalContacts must roll back contacts+target after save failure")

    make_primary = method_slice(config, 'boolean makePrimary(String contactId)', 'boolean removeContact(String contactId)')
    require('List<SupportContact> previousContacts = new ArrayList<>(contacts);' in make_primary,
            "makePrimary must snapshot ordering")
    require('if (save()) return true;' in make_primary,
            "makePrimary must confirm encrypted persistence")
    require('contacts.addAll(previousContacts);' in make_primary,
            "makePrimary must roll back ordering after save failure")

    remove_contact = method_slice(config, 'boolean removeContact(String contactId)', 'SupportContact contactById(String id)')
    require('List<SupportContact> previousContacts = new ArrayList<>(contacts);' in remove_contact,
            "removeContact must snapshot contacts")
    require('String previousTargetId = oneTapContactId;' in remove_contact,
            "removeContact must snapshot one-tap target")
    require('if (save()) return true;' in remove_contact,
            "removeContact must confirm encrypted persistence")
    require('contacts.addAll(previousContacts);' in remove_contact and 'oneTapContactId = previousTargetId;' in remove_contact,
            "removeContact must roll back contacts+target after save failure")

    require('showPersonalDataLoadFailure()' in main_ui, "main UI has no visible load-failure state")
    require('confirmSecureReset()' in main_ui, "main UI has no second confirmation before destructive reset")
    require('resetPersonalDataAfterLoadFailure()' in main_ui, "main UI does not use explicit reset method")
    require('פרטיות ואבטחת מידע' in main_ui, "offline in-app privacy view is missing")
    require('if (config.personalDataLoadFailed())' in main_ui, "main UI does not guard private actions")
    require('if (!config.makePrimary(c.id))' in main_ui,
            "main UI must not present a failed primary-contact persistence as success")
    require('if (!config.removeContact(c.id))' in main_ui,
            "main UI must not present a failed contact removal as success")
    require('ההגדרה הקודמת נשארה' in main_ui and 'איש הקשר נשאר במעגל' in main_ui,
            "main UI must explicitly disclose rollback after private-circle save failure")

    require('ONE_PRESS_DIRECT_UNAVAILABLE=PRIVATE_DATA_LOCKED' in quick, "QuickHelp lacks locked-data evidence marker")
    require('showPrivateDataLocked()' in quick, "QuickHelp does not fail closed visibly")
    require('לא שולחת SOS ולא בוחרת אדם אחר' in quick, "QuickHelp must explicitly state no send/no target substitution")

    require('if (config.personalDataLoadFailed())' in setup, "one-tap setup ignores locked private data")
    require('לא משנה יעד SOS ולא מבקשת הרשאת SMS' in setup, "one-tap setup must explain no target/permission change")
    require('configureTarget' in setup and 'המעגל הפרטי נעול להגנה. יעד SOS לא שונה.' in setup,
            "one-tap target save needs a second fail-closed guard")

    forbidden_plaintext = (
        'putString("contacts"',
        'putString("phone"',
        'plaintext_contacts',
    )
    for marker in forbidden_plaintext:
        require(marker not in store, f"possible plaintext fallback marker found: {marker}")

    print("SECURE STORE FAIL-CLOSED PASS: encrypted commits synchronous; load failure locks writes; duplicate private ids fail closed; destructive/reorder mutations roll back; UI reports rollback; reset explicit")


if __name__ == "__main__":
    main()
