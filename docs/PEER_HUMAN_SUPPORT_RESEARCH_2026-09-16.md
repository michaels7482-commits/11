# Peer / Human Support research — 2026-09-16/17

Status: RESEARCHED / STAGED FOUNDATION / RUNTIME ROUTE NOT YET PROMOTED

## Fresh evidence revalidation

Fresh web revalidation was performed on 2026-09-17 before further integration.

### Independently verified from operator-controlled pages

1. `https://shikum.app/terms`
   - The operator terms describe a WhatsApp bot that can route a person in emotional distress to human HalumBulance volunteers.
   - The same terms state that WhatsApp interaction is subject to Meta's 24-hour messaging window.
   - This supports **WhatsApp as an operator-published routing capability**, but does NOT verify a current direct `wa.me` endpoint for Ramzor SOS.

2. `https://shikum.app/privacy`
   - The privacy policy identifies `shikum.app` and `halombulance.com` as services operated by Shmuel Harel / Aithink Ltd.
   - The HalumBulance app may request foreground location to match the nearest volunteer.
   - Background location is described for volunteers only, with separate consent, for nearby-call alerts.
   - This supports **provider-side volunteer matching by location**, but does NOT justify adding Ramzor location permissions or automatically forwarding Ramzor location.

3. `https://halombulance.com/halom-bulance`
   - Retained as the verified landing-page handoff already present in the project configuration.
   - Current search tooling could not independently extract the page content in this revalidation pass; therefore runtime capability claims are not derived from unobserved page text.

### User-provided current promotional image

The image supplied on 2026-09-16 visibly advertises:
- anonymous conversation;
- phone / WhatsApp;
- understanding volunteers;
- `24/7` availability;
- displayed phone `02-6466-466`.

This image is strong current promotional evidence, but the following were **not independently re-verified through a current first-party direct endpoint in the fresh web pass**:
- direct phone endpoint;
- direct WhatsApp endpoint;
- `24/7` as a runtime promise/guarantee.

Therefore these must remain fail-closed in Ramzor runtime until direct first-party verification is obtained.

## Product decisions for Ramzor SOS

### ADOPT NOW — evidence-backed foundation
- `Human support / people who understand` as a distinct secondary capability, separate from private trusted-contact dispatch and from official emergency services.
- A provider registry that records capabilities independently instead of assuming that a landing page implies direct phone/WhatsApp/video access.
- Verified external landing-page handoff only.
- Human-volunteer routing as a provider capability where supported by operator terms.
- WhatsApp as an operator-published routing capability, without inventing a direct `wa.me` endpoint.
- Provider-side location matching, without adding Ramzor location permissions or automatic location transfer.
- Low-burden shareable status text so a distressed user can ask for human contact without having to explain everything verbally.
- Explicit privacy handoff before leaving Ramzor SOS.
- Immediate escape back to Ramzor RED/SOS.

### DO NOT SURFACE YET
- Direct phone button for the promotional number.
- Direct WhatsApp button.
- Video support button.
- `24/7` runtime claim.
- Any automatic transfer of Ramzor contacts, traffic-light state, medical information or location to an external provider.

### WATCH / FUTURE
- Video support may be useful, but no verified current HalumBulance video endpoint was found. Keep `videoUrl` empty.
- A Ramzor-native volunteer network would be a separate operational/safety program, not a UI-only feature. It would require identity, training, safeguarding, escalation, staffing/availability, privacy, abuse handling and audit controls.
- Direct phone/WhatsApp can be promoted only after current first-party endpoint verification.
- `24/7` may be promoted only after current operator-controlled verification; the user-provided promo alone is not enough for a runtime guarantee.

## Safety boundary
- Private RED one-press SOS remains user-selected trusted-contact dispatch.
- Peer support is opt-in, explicit and secondary.
- Immediate danger remains routed to existing emergency surfaces.
- Ramzor SOS does not automatically transmit contacts, location, health information or traffic-light state to an external provider.
- External-provider consent and processing happen after explicit handoff.
- No unsupported claim of anonymity, E2EE, response time, volunteer proximity, phone, direct WhatsApp or video.

## Implementation correction

An earlier implementation pass modified `HomeActivity` in a way that bypassed the existing generated-source contract (`apply_home_config.py` / `apply_theme_config.py`). That was incorrect.

Correction:
- canonical gate-compatible physical traffic-light Home restored;
- peer-support hub kept internal-only and staged;
- existing generated Home peer-support dialog remains intact;
- runtime routing from generated Home into the new hub is deliberately deferred until a generator-aware source delta is implemented and committed;
- static gate now verifies the staged foundation without breaking generated-source idempotence.

This staged foundation must not be represented as fully integrated runtime behavior until the generator-aware route is added and the full affected preflight executes successfully.
