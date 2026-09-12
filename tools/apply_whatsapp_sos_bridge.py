#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUICK = ROOT / "app" / "src" / "main" / "java" / "app" / "lomehakim" / "pilot" / "QuickHelpActivity.java"

text = QUICK.read_text(encoding="utf-8")
marker = "WHATSAPP_SOS_BRIDGE_V1"

if marker in text:
    print("WHATSAPP BRIDGE APPLY PASS: already applied")
    raise SystemExit(0)

old = '''                    Toast.makeText(QuickHelpActivity.this, "הודעת ה־SOS יצאה מהמכשיר ל־" + name + ".", Toast.LENGTH_LONG).show();
                    finish();'''
new = '''                    Toast.makeText(QuickHelpActivity.this, "הודעת ה־SOS יצאה מהמכשיר ל־" + name + ".", Toast.LENGTH_LONG).show();
                    showSmsSentOptions(target);'''
if old not in text:
    raise SystemExit("whatsapp-bridge error: SMS success block changed")
text = text.replace(old, new, 1)

anchor = '''    private void showDirectSendFailed(AppConfig.SupportContact contact) {'''
method = '''    // WHATSAPP_SOS_BRIDGE_V1
    private void showSmsSentOptions(AppConfig.SupportContact contact) {
        if (contact == null) {
            finish();
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("SOS נשלח ב־SMS")
                .setMessage("הטלפון אישר שה־SMS יצא מהמכשיר ל־" + contact.name
                        + ". אפשר לפתוח גם WhatsApp עם אותה הודעת SOS מוכנה. "
                        + "WhatsApp לא שולח אוטומטית — ההודעה תישלח רק אחרי שתלחץ/י שלח בתוך WhatsApp.")
                .setPositiveButton("פתח גם WhatsApp", (d, w) -> {
                    openWhatsApp(contact.phone, config.oneTapMessage);
                    finish();
                })
                .setNeutralButton("חיוג", (d, w) -> {
                    openDialer(contact.phone);
                    finish();
                })
                .setNegativeButton("סיום", (d, w) -> finish())
                .setOnCancelListener(d -> finish())
                .show();
    }

'''
if anchor not in text:
    raise SystemExit("whatsapp-bridge error: insertion anchor changed")
text = text.replace(anchor, method + anchor, 1)

QUICK.write_text(text, encoding="utf-8")
print("WHATSAPP BRIDGE APPLY PASS: direct SMS keeps one-press behavior and offers explicit no-cost WhatsApp follow-up")
