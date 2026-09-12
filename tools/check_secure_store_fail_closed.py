#!/usr/bin/env python3
"""Fail-closed structural gate for the private SOS encrypted store.

This is deliberately separate from the historical 77-point gate. It protects one
release-critical invariant: an unreadable encrypted payload must not silently become
an empty writable model. Destructive recovery is allowed only through the existing
explicit user-confirmed clear action.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SECURE_PATH = ROOT / "app/src/main/java/app/lomehakim/pilot/SecureStore.java"
CONFIG_PATH = ROOT / "app/src/main/java/app/lomehakim/pilot/AppConfig.java"
MAIN_PATH = ROOT / "app/src/main/java/app/lomehakim/pilot/MainActivity.java"

secure = SECURE_PATH.read_text(encoding="utf-8")
config = CONFIG_PATH.read_text(encoding="utf-8")
main = MAIN_PATH.read_text(encoding="utf-8")

checks = []

def check(name, ok):
    checks.append((name, bool(ok)))

# SecureStore itself must reject ordinary writes after a decrypt/load failure.
check(
    "SecureStore blocks normal save after unreadable ciphertext",
    "if (lastLoadFailed)" in secure
    and "Refusing to overwrite unreadable secure store; explicit clear required" in secure
    and secure.index("if (lastLoadFailed)") < secure.index("SecretKey key = getOrCreateKey(KEY_ALIAS, true);")
)
check(
    "decrypt failures mark store unreadable",
    secure.count("lastLoadFailed = true;") >= 3
    and "Unable to decrypt current secure store" in secure
    and "Unable to decrypt v2 secure store" in secure
    and "Unable to decrypt legacy secure store" in secure
)
check(
    "explicit clear is synchronous and reports failure",
    "boolean clear()" in secure
    and "preferences.edit().remove(VALUE_KEY).commit()" in secure
    and "if (!ok)" in secure
    and "return false;" in secure
    and "lastLoadFailed = false;" in secure
    and "return true;" in secure
)

# AppConfig must distinguish unreadable storage from a legitimately empty store.
load_failed_idx = config.find("if (c.store.lastLoadFailed())")
empty_idx = config.find('raw.trim().equals("[]")')
check(
    "AppConfig checks decrypt failure before empty-store handling",
    load_failed_idx >= 0 and empty_idx >= 0 and load_failed_idx < empty_idx
    and "c.secureStoreReadOnly = true;" in config
)
check(
    "malformed decrypted model becomes read-only",
    "Decryption succeeded but the plaintext model is not trustworthy" in config
    and config.count("secureStoreReadOnly = true;") >= 2
)

save_idx = config.find("boolean save()")
save_guard_idx = config.find("if (secureStoreReadOnly || store.lastLoadFailed()) return false;", save_idx)
store_save_idx = config.find("store.save(root.toString());", save_idx)
check(
    "normal AppConfig save is fail-closed",
    save_idx >= 0 and save_guard_idx > save_idx and store_save_idx > save_guard_idx
)

clear_idx = config.find("boolean clearPersonalContacts()")
clear_store_idx = config.find("if (!store.clear()) return false;", clear_idx)
unlock_idx = config.find("secureStoreReadOnly = false;", clear_idx)
contacts_clear_idx = config.find("contacts.clear();", clear_idx)
check(
    "explicit clear removes unreadable ciphertext before unlocking persistence",
    clear_idx >= 0
    and clear_store_idx > clear_idx
    and unlock_idx > clear_store_idx
    and contacts_clear_idx > unlock_idx
)
check(
    "storage recovery state remains inspectable",
    "boolean secureStoreNeedsExplicitReset()" in config
    and "return secureStoreReadOnly || store.lastLoadFailed();" in config
)

# The only intended destructive recovery surface is an existing explicit confirmation.
check(
    "UI clear path requires explicit user confirmation",
    'setTitle("למחוק את כל האנשים מהאפליקציה?")' in main
    and 'setPositiveButton("מחק"' in main
    and "config.clearPersonalContacts()" in main
)

failed = [name for name, ok in checks if not ok]
for name, ok in checks:
    print(("PASS " if ok else "FAIL ") + name)

print(f"\nSECURE-STORE FAIL-CLOSED GATE: {len(checks) - len(failed)}/{len(checks)} passed")
if failed:
    print("Failed checks:")
    for name in failed:
        print(" - " + name)
    sys.exit(1)
sys.exit(0)
