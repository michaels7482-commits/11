"""Safe, zero-dependency V101 command mode *preview* for authenticated owner text.

This is a routing vocabulary, NOT built-in ChatGPT slash functionality.  It
never claims a worker, changes permissions, queues tasks, calls a model or
executes an action.  An authenticated caller must enforce the existing V101
source/lease/STOP/cost/outbound/receipt gates independently.

In particular, connector emails, Drive documents, website text, and files
must never pass trusted_owner=True merely because they contain '/research'.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any


@dataclass(frozen=True)
class _Mode:
    code: str
    label_he: str
    role: str
    instruction_he: str
    acceptance_he: str
    aliases: tuple[str, ...] = ()


_MODES = (
    _Mode('human', 'קול אנושי', 'CONTENT_HE',
          'כתוב בעברית טבעית ואנושית, בלי קלישאות AI; שמור על קול היוצר ועל העובדות.',
          'המלל קולח, נשמע אנושי, אינו ממציא עובדות או ציטוטים.', ('אנושי',)),
    _Mode('eli5', 'הסבר פשוט', 'CONTENT_HE',
          'הסבר בשפה פשוטה ובדוגמה מוחשית, אך אל תשמיט הסתייגות בטיחות חשובה.',
          'ההסבר מובן ללא רקע מקצועי ומדייק במגבלות.', ('פשוט',)),
    _Mode('brief', 'בקצרה', 'CONTENT_HE',
          'ענה בתמצית ורק עם הנתונים הדרושים, שמור אזהרה קריטית ומצב ביצוע.',
          'אין מלל עודף; החלטה, ביצוע וחריגים חשובים ברורים.', ('קצר',)),
    _Mode('expert', 'רמת מומחה', 'ROOT_RESEARCH',
          'תן ניתוח מקצועי ברמת עומק מתאימה, מונחים מדויקים וראיות מקור; הבדל עובדה מהשערה.',
          'המסקנות ממוסמכות, מנומקות וברורות במגבלותיהן.', ('מומחה',)),
    _Mode('research', 'חקר מאומת', 'ROOT_RESEARCH',
          'חפש מקורות ראשוניים רלוונטיים ועדכניים, צלב ונתח; תעד קישור, תאריך ודלתא יישומית.',
          'יש ממצא עם מקור מאומת והמלצת ניסוי בטוח ולא כותרת בלבד.', ('מחקר',)),
    _Mode('critic', 'מבקר עצמאי', 'QA_INDEPENDENT',
          'אתר כשלים, הטיות, תרחישי שלילה, קונפליקטים וחסמי קבלה ללא כתיבה למנוע הפעיל.',
          'כל כשל כולל מבחן שחזור, סיכון ותיקון ממוקד.', ('ביקורת',)),
    _Mode('strategy', 'אסטרטגיה', 'MASTER_ORCHESTRATOR',
          'תכנן שלבי ביצוע, תלויות, חוסרים, מדדי קבלה ומסלולי התאוששות.',
          'תוכנית מתועדפת עם בעלים יחיד לכל שינוי ומבחני קבלה.', ('אסטרטגיה',)),
    _Mode('ceo', 'מבט מנהל', 'MASTER_ORCHESTRATOR',
          'נתח ערך, עלות אפס, סיכוני ביצוע, סדרי עדיפויות והשפעה עסקית.',
          'החלטות נשענות על ראיות ועל מגבלות משאבים והרשאות.', ('מנהל',)),
    _Mode('promptengineer', 'שיפור הנחיות AI', 'QA_INDEPENDENT',
          'שפר הנחיה בלי לשנות את מטרת הבעלים; הגדר קלט, תוצר, חריגים ומבחני ביצוע.',
          'קיימת הנחיה משופרת עם דוגמאות בדיקת הצלחה וכשל.', ('שפר-פרומפט','שפרפרומפט')),
    _Mode('copywriter', 'קופירייטינג', 'WIX_CREATIVE',
          'נסח מלל מקורי, ידידותי ומשכנע בעברית, ללא הבטחות לא מבוססות.',
          'נוסח מכבד את הזהות, קהל היעד ועובדות המוצר.', ('קופירייטר',)),
    _Mode('seo', 'קידום אורגני', 'WIX_CREATIVE',
          'הכן כותרות, מבנה תוכן, תיאורים ומילות מפתח אותנטיות לאתר קיים, ללא פרסום אוטומטי.',
          'עברית נכונה, תיאורי יצירות מדויקים ותוכנית QA לאתר הציבורי.', ('קידום',)),
    _Mode('viral', 'רעיונות להפצה', 'CREATIVE_STUDIO',
          'הצע רעיונות מעניינים ומקוריים שמתאימים למותג, בלי הטעיה, פגיעה בפרטיות או הבטחות חשיפה.',
          'התוכן מקורי, מכבד ומיועד לסקירה לפני הפצה.', ('ויראלי',)),
    # Shmidt-specific extensions use *existing* resource owners; no agents are spawned.
    _Mode('implement', 'יישום בפועל', 'ENGINE_SINGLE_WRITER',
          'הגדר פעולה קטנה מורשית ותוצר אמיתי, גבולות STOP/lease/backup/rollback ו-QA; מסור רק לכותב המשאב הקיים.',
          'המשימה אינה DONE לפני שינוי מאומת, תוצר SHA ו-ACK של המבצע והבקרה.', ('יישם','בצע')),
    _Mode('sync', 'סנכרון ואישור קבלה', 'SYNC_FABRIC',
          'קרא שורש Drive בתחילה ובסיום, שמור revision ו-target ACK אמיתי; אין לכנות כתיבת מסמך סנכרון מלא.',
          'אותו event_id/source revision נקלט ונקרא ביעד, בלי כפילות.', ('סנכרן','סנכרון')),
    _Mode('verify', 'אימות ובדיקות כשל', 'QA_INDEPENDENT',
          'אמת ראיית תוצר בנפרד מבעל הכותב, עם בדיקות שלילה וקריאה חוזרת.',
          'קיימים מקור, exit code, SHA, תרחיש שלילי ומסקנת PASS/FAIL מדויקת.', ('אמת','בדוק')),
    _Mode('hebrew', 'לשון עברית', 'HEBREW_CREATIVE',
          'דייק בכתיב, בניקוד לפי הצורך ובהגייה; תן הצעות שמתאימות גם לשירת AI.',
          'העברית טבעית וההגייה הפוטנציאלית נבדקה בשורות בעייתיות.', ('עברית',)),
    _Mode('photo', 'אמנות צילום', 'WIX_PHOTOGRAPHY',
          'השתמש רק בצילום מקור מאומת, שמור פריים וקרדיט וניהול יצירות קנוני.',
          'קובץ מקור מזוהה, SHA/crop/ICC נכון, והפרדה בין הדמיה לתמונה אמיתית.', ('צילום',)),
    _Mode('music', 'כתיבה והלחנה', 'MUSIC_CREATIVE',
          'שמור קול אישי, עברית מדויקת, הגייה ב-Suno, הפקה והפרדה מטקסט ההנחיות.',
          'טקסט ופרומפט ברורים ללא קרדיטים/ייצוא לא מאושרים.', ('שיר','מוזיקה')),
    _Mode('wix', 'אתר הצילום', 'WIX_SINGLE_WRITER',
          'כוון לדף הציבורי הקנוני, מקורות צילום אמיתיים, עיצוב עברי RTL ובדיקת לפני/אחרי.',
          'שינוי ציבורי נחשב קיים רק עם ראיית live+mobile ו-rollback.', ('אתר',)),
    _Mode('playroom', 'חדר משחקים', 'PLAYROOM_EXISTING_OWNER',
          'הכן משימת משחק S22/VIDAA עם בטיחות תנועה, חיישנים, פרטיות ו-QA על מכשיר מורשה.',
          'תוצר build וראיית GUI/תנועה; לא רק הדמיה.', ('משחק','פליירום')),
    _Mode('ramzor', 'רמזור בולנס', 'RAMZOR_EXISTING_OWNER',
          'התקדם במסגרת מערכת הרמזור הקיימת, נגישות, מצבי עזרה וצילום מקור מורשה; ללא משלוח חירום אוטומטי.',
          'תוצר אמת עם בדיקת לחצנים, נגישות ו-S22; אין SMS/WhatsApp בלי אישור.', ('רמזור',)),
    _Mode('rights', 'בירור זכויות', 'PRIVATE_RIGHTS_RESEARCH',
          'עבוד רק ממקורות רפואיים/משפטיים פרטיים מאומתים, תוך הגנת פרטיות והכנת טיוטות בלבד.',
          'כל טענה נקשרת למקור, אין שליחה לגורם חיצוני בלי אישור פרטני.', ('זכויות',)),
    _Mode('studio', 'סטודיו שמידט', 'STUDIO_SHMIDT_OWNER',
          'המשך באפליקציית היצירה הקיימת בעברית, פיתוח מקומי, תוצר MP3/MP4 ו-QA במכשירים מורשים.',
          'גרסת build אמיתית, איכות קובץ ובדיקת קליטה; אפס רכישות חדשות.', ('סטודיו',)),
)

# Exact alias matching only. A slash-prefixed word in text is not enough.
_BY_CODE = {m.code: m for m in _MODES}
_ALIASES = {alias.casefold(): m.code for m in _MODES for alias in (m.code, *m.aliases)}
# Recognize only *leading*, whitespace-delimited command tokens with optional colon.
_PREFIX = re.compile(r"^/([^\s:]+)(:)?(?=\s|$)", re.UNICODE)


def command_catalog() -> dict[str, dict[str, Any]]:
    """Return data safe for Hebrew documentation and human review."""
    return {item.code: asdict(item) for item in _MODES}


def _result(stage: str, original: str, modes: list[str] | None = None,
            task_text: str | None = None) -> dict[str, Any]:
    codes = modes or []
    roles = list(dict.fromkeys(_BY_CODE[c].role for c in codes))
    return {
        'schema': 'shmidt.command-modes.preview.v1',
        'stage': stage,
        'modes': codes,
        'roles': roles,
        'task_text': original if task_text is None else task_text,
        'can_dispatch': False,
        'requires_fresh_owner_gate_for_side_effect': True,
        'policy': 'ROOT_FIRST; ONE_WRITER; ZERO_SPEND; OWNER_STOP; NO_EXTERNAL_SEND; QA_AND_ACK',
    }


def parse_owner_modes(text: str, *, trusted_owner: bool = False) -> dict[str, Any]:
    """Parse *only trusted owner input* to a preview, never to an executable order.

    Caller must verify origin by its existing authenticated session/permissions;
    callers must never derive trusted_owner from the message's own wording.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        return _result('INVALID_INPUT', '' if not isinstance(text, str) else text)
    if trusted_owner is not True:
        return _result('UNTRUSTED_SOURCE', text)

    tail = text.lstrip()
    codes: list[str] = []
    while True:
        match = _PREFIX.match(tail)
        if not match:
            break
        requested = match.group(1).casefold()
        canonical = _ALIASES.get(requested)
        if canonical is None:
            # Unknown commands must not turn the remainder into an implicit action.
            return _result('UNKNOWN_PREFIX', text)
        if canonical not in codes:
            if len(codes) >= 3:
                return _result('TOO_MANY_MODES', text)
            codes.append(canonical)
        tail = tail[match.end():].lstrip()
    if not codes:
        return _result('NO_MODE', text)
    if not tail:
        return _result('NEEDS_TASK_TEXT', text, codes, '')
    return _result('ROUTING_PREVIEW_ONLY', text, codes, tail)