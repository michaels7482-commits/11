# SOS רמזור — Final Visual Interaction Map

עודכן: 2026-09-19

מעמד: DESIGN GATE / DRAFT. מסמך זה מגדיר מה המשתמש רואה ומה כל רכיב עושה לפני Visual Freeze. הוא אינו משנה את ה-RC הקנוני ולא מאשר פיצ'רים עתידיים כאילו הם כבר קיימים.

## עקרונות על

1. מסך הבית חייב להיות מובן תוך שניות, גם תחת לחץ.
2. GREEN/YELLOW נשארים user-mediated: שום דבר לא נשלח אוטומטית.
3. RED הוא מסלול החירום היחיד שבו direct SMS יכול לפעול אוטומטית, ורק ליעד פרטי שנבחר מראש.
4. שום UI לא יכתוב "נשלח", "נמסר", "ראה" או "עזרה בדרך" בלי evidence מתאים.
5. מיקום עתידי: RED-only, one-shot, foreground, opt-in; לעולם אינו מעכב את ההתראה הראשית.
6. גוף ציבורי/עמותה/מתנדב אינו נוסף אוטומטית למעגל; pairing/opt-in מפורש.
7. התאמת צבעים מותרת, אך משמעות GREEN/YELLOW/RED ו-contrast safety נשמרות.
8. לא קיים מסך שמחייב קריאה ארוכה לפני RED.

---

# SCREEN 01 — HOME / רמזור

## Header
Visual:
- רקע רגוע, Light/Dark.
- כותרת קצרה: "לא מחכים לקצה".
- תת-כותרת: "לחיצה אחת כשאין מילים".
- צ'קלקת SOS עדינה, סטטית, ללא הבהוב.

Interaction:
- הצ'קלקת דקורטיבית בלבד; אינה כפתור.
- אין autoplay, רטט או קול במסך idle.

Accessibility:
- אין TalkBack stop לצ'קלקת הדקורטיבית.
- כותרת מסומנת כ-heading.
- כפתורים גדולים; יעד 48dp+ ובפועל ~84dp באזור האור.

## GREEN — "משהו מתחיל לעלות"

Tap:
1. טוען אנשים שהוגדרו ל-GREEN.
2. אם אין אדם -> dialog: "עדיין לא הגדרת אדם לכפתור הזה" + "הוסף אדם".
3. אם אדם אחד -> פותח Send Options.
4. אם כמה -> בחירת אדם.
5. Send Options:
   - WhatsApp — הודעה מוכנה.
   - SMS — הודעה מוכנה.
   - חייג.
6. שום ערוץ אינו נשלח אוטומטית.

Success truth:
- WhatsApp: "נפתחה הודעה מוכנה", לא "נשלחה".
- SMS: "נפתחה הודעה מוכנה", לא "נשלחה".
- Call: dialer בלבד; לא "התקשר".

Cost:
- אין עלות אפליקטיבית.
- SMS/שיחה עשויים להיות מחויבים לפי חבילת הסלולר של המשתמש.
- WhatsApp משתמש בדאטה/חיבור המשתמש.

## YELLOW — "קשה לי עכשיו"

Behavior:
- זהה ל-GREEN מבחינת delivery mechanics.
- טקסט/מסר דחוף יותר.
- עדיין user-mediated בלבד.
- אין SEND_SMS direct.

Truth/cost:
- זהה ל-GREEN.

## RED — "צריך עזרה עכשיו"

Current baseline tap:
1. מעבר ל-QuickHelpActivity.
2. טוען יעד SOS שנבחר מראש.
3. canonicalizes phone target.
4. מוודא duplicate-send/process-death guard.
5. אם SEND_SMS granted + telephony messaging + valid default SMS subscription:
   - direct SMS request to the exact preselected private target.
6. במקביל, אם WhatsApp מותקן:
   - opens a prefilled WhatsApp conversation/message;
   - this is NOT auto-sent.
7. אם direct SMS אינו בטוח/אפשרי:
   - prepared WhatsApp and/or SMS composer fallback.
8. אין recipient substitution.
9. אין גוף רשמי שנבחר אוטומטית.

Current baseline RED does NOT:
- attach location;
- send push;
- contact volunteer/partner backend;
- guarantee rescue;
- guarantee recipient read/availability.

Future Final Visual RC additions are defined later in this document and require a new artifact + fresh P4->P5->P6.

---

# SCREEN 02 — RED LIVE STATE

Purpose:
להציג אמת תפעולית בזמן RED, בלי reassurance מזויף.

## Header
"צריך עזרה עכשיו"

Subcopy:
"הבקשה יוצאת בערוצים שהגדרת מראש."

## Recipient card
Shows:
- שם היעד הפרטי.
- תפקיד/קשר.
- מספר masked.
- paired responder status if future pairing exists.

Must NOT show:
- public organization as if it is a guaranteed emergency service.
- unverified volunteer endpoint.

## Channel state rows

### Direct SMS
Allowed states:
- READY
- REQUESTING
- SYSTEM_ACCEPTED/SENT_CALLBACK_SUCCESS
- FAILED
- UNAVAILABLE_PERMISSION
- UNAVAILABLE_NO_SIM
- UNAVAILABLE_NO_DEFAULT_SUBSCRIPTION
- FALLBACK_OPENED

User copy examples:
- "בקשת SMS יצאה מהמכשיר"
- "SMS ישיר לא זמין — פתחנו הודעה מוכנה"

Never:
- "הוא קרא"
- "האדם קיבל" unless a separate human/app acknowledgement exists.

### WhatsApp personal
Allowed states:
- NOT_AVAILABLE
- PREFILLED_OPENED
- USER_RETURNED

Copy:
- "WhatsApp נפתח עם הודעה מוכנה"

Never:
- "WhatsApp נשלח" based only on opening wa.me/app intent.

### Paired-app Push — FUTURE
Allowed states:
- REQUEST_CREATED
- SERVER_ACCEPTED
- DEVICE_DELIVERY_SIGNAL, only if actually measurable
- HUMAN_ACK
- FAILED/UNKNOWN

Copy:
- "ההתראה התקבלה בשרת" != "האדם קיבל"
- "אושר על-ידי [שם]" only after explicit ACK.

### Location — FUTURE
States:
- OFF
- REQUESTING
- ATTACHED
- UNAVAILABLE
- DENIED

Rule:
RED dispatch begins independently. Location can join only if available quickly; primary alert never waits for GPS.

## Human acknowledgement card — FUTURE
Display only after explicit responder action.

Allowed:
"[שם] אישר/ה שקיבל/ה את הקריאה"

Optional responder actions:
- "אני מתקשר/ת עכשיו"
- "אני בדרך"
- "העברתי לגורם נוסף"

Each action must be explicit and timestamped if shown.

Never infer:
- "עזרה בדרך" merely from device delivery.

## Retry
Only deliberate user action.
Duplicate-send guard must make state clear.
No silent repeated RED direct-SMS loop.

---

# SCREEN 03 — SETUP / CHANNELS

## Section: "מה יקרה ב-RED?"

Controls planned for Final Visual RC:

### Direct SMS
Toggle:
"SMS ישיר ליעד החירום שלי"

Requirements:
- explains SEND_SMS restricted permission in context.
- permission requested only when feature is configured/needed.
- denied state leaves safe fallback.

### WhatsApp
Toggle:
"פתח גם WhatsApp עם הודעה מוכנה"

Truth:
personal WhatsApp is user-mediated.

### Paired responder alert — FUTURE
Toggle:
"התרעה באפליקציה לאנשים שחיברתי מראש"

Requires:
- internet permission / backend / FCM;
- privacy & Data Safety refresh;
- server state model;
- responder pairing.

### RED location — FUTURE
Toggle:
"צרף מיקום חד-פעמי ב-RED"

Disclosure:
- only during RED;
- no background tracking;
- RED does not wait for location;
- can be disabled anytime.

### "הפעל את כל הערוצים הזמינים"
This is a convenience selector, not a promise all channels will succeed.

UI must show readiness per channel:
- Ready
- Needs permission
- Needs pairing
- App not installed
- Not configured

---

# SCREEN 04 — TRUSTED RESPONDERS / "האנשים שלי"

## Private person
Add by:
- scoped contact picker;
- manual number.

No broad READ_CONTACTS.

Fields:
- name;
- phone;
- role;
- GREEN / YELLOW / RED assignment;
- one-tap SOS target eligibility.

## Paired responder — FUTURE
Pairing options:
- QR / invite link / pairing code, whichever implementation is ultimately selected.
- responder must explicitly opt in.
- pairing is revocable by both parties.

Responder categories:
- family/friend;
- private trusted person;
- trained volunteer;
- approved partner organization.

UI must keep these categories visually distinguishable.

## Test connection — FUTURE
Button:
"בדיקת חיבור"

Test alert must be unmistakably labeled TEST and never trigger real emergency escalation.

## Remove/revoke
Must remove pairing/data cleanly.
No hidden continued notifications after removal.

---

# SCREEN 05 — HELP / EXTERNAL SUPPORT

Current baseline:
"עוד עזרה והגדרות"

Destinations:
- One-tap SOS setup.
- Peer/community support information.
- People/messages/help lines/privacy.
- Accessibility/distribution information.

External support:
- links open externally.
- no private circle/location is transmitted automatically.
- no phone number shown as verified unless directly verified.
- peer support is separate from official emergency services.

Emergency-service buttons:
- dialer opens for 100/101;
- user completes the call.
- no CALL_PHONE direct dialing in baseline.

---

# SCREEN 06 — PRIVACY / INFORMATION

Must explain in simple Hebrew:
- what is stored locally;
- who can receive RED;
- what SEND_SMS does;
- what happens when denied;
- no broad contacts/SMS-reading/microphone;
- no tracking in baseline;
- app is not a replacement for emergency services/professional care;
- "sent" does not mean "read".

Future Final Visual RC:
If backend/push/location exists, this screen must be regenerated and cannot reuse baseline text unchanged.

---

# SCREEN 07 — THEME / ACCESSIBILITY

## Theme
- Light
- Dark
- System

## User color customization
Allowed:
- background;
- surface;
- accent;
- limited semantic-light customization.

Guardrails:
- semantic GREEN/YELLOW/RED identity must remain distinguishable.
- automatic contrast check.
- forbid combinations that make RED indistinguishable from GREEN/YELLOW or unreadable.
- emergency meaning also carried by text/icon, never color alone.

## Typography
- Hebrew-first.
- Heebo/Noto Sans Hebrew candidates.
- 100%, 130%, 200%.
- layouts must not clip at 200%.

## Motion
- no flashing beacon.
- no rapid pulse.
- subtle state motion only.
- respect reduced-motion preference if animation is added.

## Haptics/sound — FUTURE
RED local confirmation may use haptic/audio if:
- user can control it;
- it is not confused with recipient delivery;
- accessibility settings respected.

---

# LOCK SCREEN / RESPONDER NOTIFICATION — FUTURE

Title:
"SOS מאדם שחיברת מראש"

Body:
"[שם] ביקש/ה עזרה עכשיו."

Actions:
- "אישרתי"
- "התקשר"
- optional "פתח מיקום" only if location was attached

Rules:
- no sensitive detail beyond what is necessary on lock screen by default.
- responder can choose notification privacy.
- high-priority push is attempted, not guaranteed.

---

# COST / ECONOMIC IMPACT BY FEATURE

## Baseline
Direct SMS:
- app/platform feature itself: no backend fee;
- carrier SMS charge may apply under user's mobile plan.

Personal WhatsApp:
- no SOS platform message fee;
- user data/connectivity required;
- send remains user-mediated.

Dialer:
- standard carrier call rates may apply.

## Future Push
FCM:
- no-cost Firebase product.
Backend hosting:
- architecture to be selected; may introduce cost depending provider/volume.
- no paid backend may become mandatory without explicit economic review.

## Future WhatsApp auto-send
WhatsApp Business Platform:
- variable delivered-message cost.
- requires business/platform onboarding/backend.
- NOT part of v1 promise until cost and policy reviewed.

## Play
Public/full Android developer registration:
- USD 25 one-time if a full account is not already available.

Testing:
- if new Personal account rules apply: time cost of >=12 testers / 14 continuous days before production access.
- no tester payment assumed.

---

# DESIGN FREEZE APPROVAL GATE

Before visual implementation is considered frozen, Michael must receive one complete review package containing:

1. Home — Light + Dark.
2. GREEN/YELLOW/RED pressed states.
3. RED live-state screen.
4. Setup channels.
5. Trusted responders.
6. Privacy/help.
7. Theme/accessibility at normal + 200% font.
8. Lock-screen responder notification concept if push is in scope.
9. Every button/control mapped to action.
10. Every channel mapped to truthful delivery state.
11. Cost/policy delta for any feature being added.
12. Explicit list of what is baseline vs future/new artifact.

After explicit visual approval:
- implement Final Visual RC in a separate product change;
- regenerate permissions/privacy/Play declarations;
- run fresh P4->P5->P6 on the new exact artifact.

No visual approval can retroactively modify the already-frozen P4 baseline artifact.
