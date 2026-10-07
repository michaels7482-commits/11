"""Hebrew status labels and factual fallback updates with one public manager.

This renderer formats caller-supplied content without translating source quotes
or model answers. Model-answer language depends on the model and its system
instructions. Completion verification remains the upstream TruthLedger's job;
an evidence reference alone does not establish verified execution.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HumanUpdate:
    state: str
    achieved: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()
    next_safe_action: str = ""
    evidence_ids: tuple[str, ...] = ()
    affectionate: bool = False

    def render_he(self):
        labels = {"READY": "מוכן לעבודה", "ASSIGNED": "המשימה נשמרה וממתינה לביצוע", "ACTIVE": "בביצוע",
                  "DONE": "נמסרה תוצאת השלמה עם הפניות לראיות" if self.evidence_ids else "ממתין לאימות התוצאה ולצירוף ראיות",
                  "BLOCKED": "נדרש טיפול בחסם", "FAILED": "הפעולה נכשלה",
                  "UNAVAILABLE": "היכולת אינה זמינה כרגע", "RESERVED": "ההקצאה נשמרה; הביצוע טרם התחיל",
                  "DRAFT": "המשימה נמצאת בטיוטה", "PENDING": "ממתין לביצוע", "RETRY": "ממתין לניסיון נוסף",
                  "VERIFYING": "הראיות ותוצאות הביצוע בבדיקה", "WAITING_HUMAN": "ממתין לבדיקה אנושית",
                  "CANCELLED": "המשימה בוטלה", "REJECTED": "הבקשה נדחתה", "ROLLED_BACK": "הפעולה בוטלה ושוחזרה"}
        lines = ["דני־דין — " + labels.get(self.state, "נדרש אימות של המצב") + "."]
        if self.achieved:
            lines.append("מה בוצע: " + "; ".join(self.achieved) + ".")
        if self.blockers:
            lines.append("מה דורש טיפול: " + "; ".join(self.blockers) + ".")
        if self.next_safe_action:
            lines.append("הצעד הבא: " + self.next_safe_action + ".")
        if self.evidence_ids:
            lines.append("הפניות לראיות: " + ", ".join(self.evidence_ids) + ".")
        if self.affectionate:
            lines.append("מתקדמים צעד אחר צעד, בקשב ובשקיפות. <3")
        return "\n".join(lines)


def assistant_response_he(result, *, affectionate=False):
    """Preserve a valid model answer's language; use Hebrew for factual fallbacks."""
    if result.get("available") and result.get("structured_output_valid") and isinstance(result.get("text"), str) and result["text"].strip():
        return result["text"]
    unavailable = not result.get("available") or result.get("generation_status") == "UNAVAILABLE"
    blocker = "המודל המקומי אינו זמין; עדיין לא נוצרה תשובת מודל" if unavailable else "תשובת המודל לא עברה את בדיקת המבנה"
    return HumanUpdate("UNAVAILABLE" if unavailable else "BLOCKED", blockers=(blocker,),
                       next_safe_action="אפשר להמשיך במשימות מקומיות מורשות, ולבדוק את הגדרת המודל לפני ניסיון נוסף",
                       affectionate=affectionate).render_he()
