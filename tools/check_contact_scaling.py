#!/usr/bin/env python3
import sys
from pathlib import Path

MAIN = Path("app/src/main/java/app/lomehakim/pilot/MainActivity.java")
CONFIG = Path("app/src/main/java/app/lomehakim/pilot/AppConfig.java")
ORG = Path("org-config/content-he.json")


def fail(message: str) -> None:
    print(f"CONTACT SCALING FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def require(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def main() -> None:
    main = MAIN.read_text(encoding="utf-8")
    config = CONFIG.read_text(encoding="utf-8")
    org = ORG.read_text(encoding="utf-8")

    require("MAX_CONTACTS" not in main, "UI reintroduced a fixed contact cap")
    require("contacts.size() < 8" not in config, "storage loader reintroduced the legacy eight-contact cap")
    require("contacts.size() >=" not in main, "UI contains a size-based block on adding trusted people")
    require("ScrollView peopleScroll" in main, "people manager must remain scrollable for larger circles")
    require("contactsFor(MainActivity.Level level)" in config, "per-level multi-person routing list is missing")
    require("List<SupportContact> contacts = new ArrayList<>()" in config, "trusted-circle list is missing")
    require("eligible.size() == 1" in main and "choosePersonalContact(level)" in main,
            "multi-person level must offer explicit person selection")

    # Multiple RED people are allowed, but one-press SOS must still use one exact preselected id.
    require("String oneTapContactId" in config, "exact one-press SOS target id is missing")
    require("contactById(oneTapContactId)" in config, "one-press SOS target must resolve by exact id")
    require("selected != null && selected.red ? selected : null" in config,
            "one-press target must fail closed if the exact selected RED person is invalid")

    require("מתוך האנשים שהגדרת מראש" in org, "home copy must communicate a multi-person level")

    print("CONTACT SCALING PASS: no artificial contact cap; levels allow many people while one-press SOS stays exact")


if __name__ == "__main__":
    main()
