# SOS רמזור — Final Visual Freeze workspace state

Updated: 2026-09-19

## Figma workspace

File:
SOS רמזור — Final Visual Freeze

File key:
3WyJmdGyGpqi0ya03I6ztU

URL:
https://www.figma.com/design/3WyJmdGyGpqi0ya03I6ztU

Plan constraint:
Figma Starter. The workspace is intentionally limited to three pages; no paid upgrade is required for the chosen information architecture.

Pages:
1. 01 Core UX — Home + RED
2. 02 Setup — Channels + Responders
3. 03 Design System — Theme + Accessibility + States

## Core UX — Draft A

### HOME
Android-size frame: 393x852.

Visual direction currently materialized:
- calm dark background;
- large vertical traffic light;
- subtle red rescue beacon / "צ'קלקה" motif;
- Hebrew-first RTL;
- minimal copy:
  - לא מחכים לקצה
  - לחיצה אחת כשאין מילים
  - משהו מתחיל לעלות
  - קשה לי עכשיו
  - צריך עזרה עכשיו
  - הרמזור שלך — לאנשים שאתה בוחר וסומך עליהם
- green / amber / red states remain visually distinct without making the idle screen feel alarming.

Status:
DRAFT A — not frozen.

### RED
Android-size frame: 393x852.

Visual direction currently materialized:
- warm dark emergency background;
- title: צריך עזרה עכשיו;
- explicit preselected responder card;
- per-channel truth rather than a generic "sent" claim;
- representation of:
  - SMS request state;
  - WhatsApp prepared-for-user-send state;
  - paired-app emergency alert device-delivery state;
  - optional RED-only one-shot location state;
- responder acknowledgement card;
- explicit caveat that "received/acknowledged" does not equal guaranteed rescue;
- parallel-channel fallback message when no ACK is received.

Status:
DRAFT A — not frozen.

## Setup page — next materialization

Two Android-size screens will be built inside page 2 when the Figma MCP quota is available again.

### SETUP — Channels
Required controls:
- RED dispatch selection:
  - SMS
  - WhatsApp prepared
  - both
  - paired-app emergency alert
  - all available
- per-channel readiness state;
- "צרף מיקום ב-🔴" opt-in;
- disclosure: location is one-shot / foreground / RED-only;
- primary RED request never waits for GPS;
- no background tracking;
- honest WhatsApp wording: prepared/opened is not sent.

### SETUP — Trusted Responders
Required controls:
- private person / family / friend;
- trained volunteer;
- approved partner organization;
- responder opt-in / pairing state;
- channel readiness;
- location-sharing permission status;
- test connection action;
- no public/official endpoint added silently;
- partner organization must not be presented as emergency-services equivalent.

## Design System page — next materialization

Required areas:
- Light and Dark modes;
- user color customization;
- contrast safety guard;
- traffic-light semantic colors remain understandable after customization;
- typography in Heebo / Hebrew-first;
- font scale 100% / 130% / 200%;
- RTL spacing and icon placement;
- idle / pressed / unavailable / delivery-pending / device-ACK / human-ACK / failed states;
- lock-screen notification concepts;
- no misleading "read" state without explicit human action.

## Current Figma MCP limit

The connected Starter/View seat reached its MCP call quota while beginning page 2.
No paid upgrade is authorized or required for product progress.

Operational decision:
- preserve the current Figma file as the design workspace;
- continue design specification / visual exploration outside Figma while quota is unavailable;
- sync the resulting selected direction back into this file when write access becomes available;
- do not make Figma a release blocker.

## Freeze gate

Nothing in this file is final until Michael receives:
1. complete Home view;
2. complete RED view;
3. Setup / channels / responders;
4. accessibility/theme/state sheet;
5. interaction map for every visible control;
6. cost/policy implications that affect visible UX;
7. side-by-side final review.

Only after explicit visual approval is the Final Visual RC implementation allowed to be treated as visually frozen.
