#!/usr/bin/env python3
import json
from pathlib import Path

cfg=json.loads(Path("org-config/content-he.json").read_text(encoding="utf-8"))

assert cfg["product"]["name"]=="רמזור בולנס"
assert cfg["product"]["eyebrow"]=="לא מחכים לקצה • מתחילים בקשר אנושי"
assert cfg["product"]["subtitle"]=="שלושה מצבים. דרך קצרה לאדם הנכון."

expected={
  "green":("קשר אנושי עכשיו","לא צריך לחכות שיהיה יותר קשה."),
  "yellow":("מעגל תמיכה","קשה עכשיו? מרחיבים את המעגל."),
  "red":("מצב חירום","צריך עזרה עכשיו.")
}
for key,(title,detail) in expected.items():
    assert cfg["levels"][key]["title"]==title
    assert cfg["levels"][key]["detail"]==detail

one=cfg["levels"]["red"]["oneTapMessage"]
assert len(one)<=60, len(one)
assert "רמזור בולנס" in one
assert "חירום" in one
assert "AI" not in json.dumps(cfg,ensure_ascii=False)
print("SOS_ORG_HUMAN_FIRST_COPY_CONTRACT_PASS")
