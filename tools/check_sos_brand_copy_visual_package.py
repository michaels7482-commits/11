#!/usr/bin/env python3
from pathlib import Path

FILES=[
 "docs/SOS_LANDING_PAGE_COPY_V1_2026-09-27.md",
 "docs/SOS_ONE_PAGER_COPY_V1_2026-09-27.md",
 "docs/SOS_PARTNER_PITCH_COPY_V1_2026-09-27.md",
 "docs/SOS_PRODUCT_MICROCOPY_V1_2026-09-27.md",
 "docs/SOS_FINAL_VISUAL_COMPOSITION_SPEC_V1_2026-09-27.md",
]
required_global=[
 "רמזור בולנס",
]
forbidden_front=[
 "ecosystem",
 "אופטימיזציה",
 "מערכת חכמה",
 "אלגוריתם",
]
for f in FILES:
    s=Path(f).read_text(encoding="utf-8")
    for x in required_global:
        assert x in s, (f,x)
    for x in forbidden_front:
        assert x.lower() not in s.lower(), (f,x)

landing=Path(FILES[0]).read_text(encoding="utf-8")
for x in [
 "לא מחכים לקצה. מתחילים בקשר אנושי.",
 "שלושה צבעים. שלוש רמות צורך. מטרה אחת — להגיע לאדם.",
 "קשר אנושי עכשיו",
 "מעגל תמיכה",
 "מצב חירום",
]:
    assert x in landing, x

micro=Path(FILES[3]).read_text(encoding="utf-8")
for x in [
 "וידאו בוואטסאפ",
 "צ׳אט בוואטסאפ",
 "שיחה קולית",
 "SMS",
 "לא שולחים שוב אוטומטית",
]:
    assert x in micro, x

visual=Path(FILES[4]).read_text(encoding="utf-8")
for x in [
 "PROMINENT RED/BLUE CHECKLAKA",
 "Physical 3D traffic-light housing",
 "Golan / Kinneret / Hermon",
 "checklaka absent/hidden",
]:
    assert x in visual, x

print("SOS_BRAND_COPY_VISUAL_PACKAGE_QC_PASS")
