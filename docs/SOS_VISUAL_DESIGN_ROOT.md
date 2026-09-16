# SOS Visual Design Root

Status: CANONICAL DESIGN BASELINE / NOT YET RELEASE-PROMOTED

This file is the visual Source of Truth for the SOS home-screen design direction.
It is intentionally isolated from the frozen T1 candidate until the correct implementation stage.

## Locked base concept
- Primary object: a **realistic vertical traffic light** — a tall emergency traffic-signal housing, not three separate floating buttons and not a generic circular control.
- Signal order is vertical and conventional: **RED at top, YELLOW in the middle, GREEN at bottom**.
- On top of the traffic-light housing sits a **real emergency-vehicle style rotating/flashing beacon (צקלקה)** with visible light housing and emergency-light identity.
- The beacon visually belongs to the traffic-light unit, as if the traffic light itself were an emergency-response device.
- Visual language: polished 3D / physical-object feel, depth, reflections, metallic/dark housing, illuminated lenses, strong but controlled glow.
- This is the visual BASE only. Exact dimensions, motion, color tuning, typography, background and micro-interactions will be refined only when the project reaches the dedicated visual-design implementation stage.

## Home-screen hierarchy
1. Emergency beacon / chaklaka mounted above the vertical traffic light.
2. Vertical traffic light as the central dominant visual anchor.
3. RED = immediate emergency / SOS.
4. YELLOW = difficult now / need contact soon.
5. GREEN = something is starting / early contact.
6. Surrounding utility actions may include the approved idea of **location sharing** for emergency use, plus call, prepared message, status/voice capture, trusted people/history where appropriate.
7. Theme/color customization remains part of the planned UI, but must never change the semantic meaning of RED/YELLOW/GREEN.

## Safety / accessibility constraints
- No uncontrolled rapid flashing in normal state.
- Emergency-light animation, if used, must respect accessibility and motion-reduction rules.
- The visual 3D treatment must not reduce text contrast, target size, readability or TalkBack semantics.
- The beacon is a visual/status component unless a later explicit product decision assigns it an action; do not silently turn it into the primary SOS button.
- The vertical traffic-light model is the canonical form factor for future mocks and implementation.

## Change control
Do not replace this visual direction with a horizontal traffic light, three independent floating buttons, a generic SOS circle, cracked-glass motif, or other unrelated home-screen structure unless Michael explicitly changes the design root.

## Current implementation staging
Working visual branch: `ui/chaklaka-home-2026-09-16`.
The product/release freeze candidate remains separate until visual implementation is intentionally promoted and all affected gates are rerun.
