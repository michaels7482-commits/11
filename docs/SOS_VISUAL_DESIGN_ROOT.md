# SOS Visual Design Root

Status: CANONICAL DESIGN BASELINE / NOT YET RELEASE-PROMOTED

This file is the visual Source of Truth for the SOS home-screen design direction and the related visualization/trailer deliverables.
It is intentionally isolated from the frozen T1 candidate until the correct implementation stage.

## Approved reference asset
Historical approved visual reference in the File Library:
- `ממשק רמזור חירום בעברית.png` (2026-09-12 14:37). Michael's feedback on this asset: “מהמם... קצת יותר משהו של הלם קרב גם. אולי איזה צ'קלקה קטנה מעל הרמזור.”
- Preceding reference: `ממשק רמזור רגשי בעברית.png` (2026-09-12 14:33), where Michael asked to focus on the traffic-light appearance and use a subtle human/PTSD/combat-trauma visual cue instead of a generic traffic-light person.

These references are the historical visual base. Later mockups that replaced the traffic light with a generic large circular READY/SOS control are NOT the approved base.

## Locked base concept
- Primary object: a **realistic vertical traffic light** — a tall emergency traffic-signal housing, not three separate floating buttons and not a generic circular control.
- Signal order is vertical and conventional: **RED at top, YELLOW in the middle, GREEN at bottom**.
- On top of the traffic-light housing sits a **real emergency-vehicle style rotating/flashing beacon (צקלקה)** with visible light housing and emergency-light identity.
- The beacon visually belongs to the traffic-light unit, as if the traffic light itself were an emergency-response device.
- Visual language: polished 3D / physical-object feel, depth, reflections, metallic/dark housing, illuminated lenses, strong but controlled glow.
- PTSD/combat-trauma identity may be expressed subtly around the product language/visual context, but must not replace the traffic-light object or reduce clarity/accessibility.
- This is the visual BASE only. Exact dimensions, motion, color tuning, typography, background and micro-interactions will be refined only when the project reaches the dedicated visual-design implementation stage.

## Home-screen hierarchy
1. Emergency beacon / chaklaka mounted above the vertical traffic light.
2. Vertical traffic light as the central dominant visual anchor.
3. RED = immediate emergency / SOS.
4. YELLOW = difficult now / need contact soon.
5. GREEN = something is starting / early contact.
6. Surrounding utility actions may include the approved idea of **location sharing** for emergency use, plus call, prepared message, status/voice capture, trusted people/history where appropriate.
7. Theme/color customization remains part of the planned UI, but must never change the semantic meaning of RED/YELLOW/GREEN.
8. Recognizable SOS sound setup for trusted contacts may be shown as a setup/education feature; the sender app must never claim that it can remotely force WhatsApp/SMS notification sound on the receiver device.

## Final visualization task — user-facing mockup
The next final mockup must faithfully visualize the approved reference asset rather than invent a new form factor:
- vertical physical traffic-light body;
- real chaklaka physically mounted on top;
- red/yellow/green lenses with 3D depth and illumination;
- polished realistic product render rather than flat cards;
- subtle combat-trauma/PTSD visual identity without stigma or visual clutter;
- visible but secondary theme/color customization control;
- space for approved utility actions such as location sharing and recognizable-SOS-sound setup;
- Hebrew RTL and accessibility-safe text/targets;
- no generic giant blue READY circle and no horizontal traffic-light replacement.

## Vision trailer — user-facing distribution asset
Separate from the regulatory proof video. Purpose: explain the product vision and why it exists, for future distribution/presentation.

Target: ~30 seconds, low text, product-centered, emotionally clear, polished and cinematic rather than a slide deck.

Storyboard contract:
1. 0–4s — a person is in distress and has difficulty speaking/explaining. No sensationalism.
2. 4–8s — reveal the **vertical SOS traffic light with the chaklaka mounted above it**; this is the hero product shot.
3. 8–14s — show the three semantic levels clearly: green early contact, yellow need contact soon, red need help now.
4. 14–20s — show RED/SOS interaction and the recognizable outgoing emergency message concept; location sharing may appear only as product vision/planned capability unless verified in the current build.
5. 20–25s — trusted recipient immediately recognizes that this is a Ramzor SOS emergency request; no unsupported claim of guaranteed delivery.
6. 25–30s — close on the product and the message: `לא מחכים לקצה` / `אנשים מצילים אנשים`.

Trailer rules:
- not a slideshow;
- real camera/product motion, depth, light, reflections and UI transitions;
- no fake product capabilities;
- no claim that WhatsApp/SMS sounds are remotely controlled;
- no claim of delivered message/location unless the demonstrated build and scenario actually verify it;
- the vertical traffic light + chaklaka is the consistent hero object throughout.

## Regulatory / Play evidence video — separate deliverable
This is NOT the same as the 30-second vision trailer.
A research report proposed an approximately 45-second evidence artifact for SEND_SMS/Play review, demonstrating the emergency trigger and direct SMS path to a predefined trusted contact. The report specifically mentioned an offline/airplane-mode scenario. That exact scenario is NOT automatically canonical and must be verified against actual Android radio/SMS behavior and current Play policy before recording; the proof video must show only a real, reproducible supported scenario from the exact build.

Required governance for the evidence video:
- actual build, no mock-only substitution;
- show the user-initiated emergency flow;
- show the direct SMS path only if the exact release candidate supports and verifies it;
- capture truthful success/failure state, never fake “sent”;
- retain artifact/build provenance for the video used in any permission declaration.

## Safety / accessibility constraints
- No uncontrolled rapid flashing in normal state.
- Emergency-light animation, if used, must respect accessibility and motion-reduction rules.
- The visual 3D treatment must not reduce text contrast, target size, readability or TalkBack semantics.
- The beacon is a visual/status component unless a later explicit product decision assigns it an action; do not silently turn it into the primary SOS button.
- The vertical traffic-light model is the canonical form factor for future mocks and implementation.

## Change control
Do not replace this visual direction with a horizontal traffic light, three independent floating buttons, a generic SOS circle, cracked-glass motif, or other unrelated home-screen structure unless Michael explicitly changes the design root.
Do not merge the user-facing vision trailer and the regulatory evidence video into one artifact; they serve different goals and have different truth requirements.

## Current implementation staging
Working visual branch: `ui/chaklaka-home-2026-09-16`.
The product/release freeze candidate remains separate until visual implementation is intentionally promoted and all affected gates are rerun.
