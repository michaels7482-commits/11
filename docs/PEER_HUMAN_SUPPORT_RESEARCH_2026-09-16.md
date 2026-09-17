# Peer / Human Support research — 2026-09-16

Status: RESEARCHED / IMPLEMENTABLE CORE DELTA

## Evidence reviewed

1. `https://halombulance.com/halom-bulance`
   - Public service page describes HalumBulance as anonymous emotional support for IDF-disabled veterans and security-force wounded, operated by community volunteers, and presents the service as available 24/7.

2. `https://shikum.app/halom-bulance`
   - Public service page describes real-time initial emotional support by trained volunteers, including people with lived combat-trauma experience.
   - The page separates peer support from emergency services and exposes 100/101-style emergency escalation separately.

3. `https://shikum.app/terms`
   - Terms say HalumBulance volunteers are not licensed mental-health professionals and provide first emotional support only.
   - The service does not replace police/MDA/ERAN in immediate danger.
   - The WhatsApp bot can route a person to human HalumBulance volunteers in emotional distress.
   - WhatsApp response is subject to Meta's 24-hour messaging window.
   - The service is described as best-effort: there is no guarantee of availability, response time, or success. Therefore Ramzor SOS may say the provider *publishes* 24/7 operation, but must not promise that someone will answer immediately.

4. `https://shikum.app/privacy`
   - Foreground location can be used by HalumBulance to match a nearby volunteer.
   - Volunteer background location is a separate opt-in capability.
   - Location is used for dispatch only; service-side privacy rules and retention apply.
   - Ramzor SOS should not request or transfer location merely to support this external handoff. If a user chooses the provider's own location feature, consent and processing happen in the external provider flow.

5. User-provided current promotional image (2026-09-16)
   - Visually advertises anonymous conversation, phone/WhatsApp, understanding volunteers, and 24/7 availability.
   - The displayed phone number was NOT independently verified through the official public service/terms/privacy pages in this research pass, so Ramzor SOS MUST NOT embed it as a direct-dial endpoint yet.

## Product decisions for Ramzor SOS

### ADOPT
- `Human support / people who understand` as a first-class secondary capability, kept distinct from the private traffic-light dispatch and from official emergency services.
- One-tap opening of a verified external human-support service page.
- Explicit presentation that the provider publishes 24/7 operation, paired with a clear no-guarantee / best-effort disclaimer.
- Peer/lived-experience support where the provider states it.
- WhatsApp/chat as a capability only through a verified provider route; never invent a `wa.me` endpoint.
- Mood/status handoff text to reduce the need to explain verbally.
- Privacy disclosure before leaving Ramzor SOS: external provider has its own data/location/chat rules.
- Fail-closed endpoint policy: no direct phone / WhatsApp / video button until a current endpoint is independently verified.

### WATCH / FUTURE
- Nearby-volunteer matching using location can be valuable, but Ramzor SOS should not duplicate a provider's dispatch backend. Prefer a provider handoff unless a future Ramzor-native volunteer network is separately designed, staffed, consented, moderated and audited.
- Video support could help some users, but no verified HalumBulance video endpoint was found in this research pass. Do not surface a fake video button.
- A Ramzor-native volunteer network is a separate product/operations program, not a UI-only feature. It would require identity, training, safeguarding, escalation, availability, privacy, abuse handling and audit controls.

## Safety boundary
- Private RED one-press SOS remains user-selected trusted-contact dispatch.
- Peer support is opt-in, explicit and secondary.
- Immediate danger remains routed to official emergency services / existing emergency surfaces.
- Ramzor SOS does not automatically transmit contacts, location, health information or traffic-light state to an external provider.
- No unsupported claim of anonymity, E2EE, response time, volunteer proximity, WhatsApp, phone or video beyond what the selected provider currently publishes.
- `24/7` is a provider-published service description, not a Ramzor guarantee of actual availability or response time.

## Implemented architecture
- Provider directory with per-capability verification flags.
- Separate flags for `published24x7` and `bestEffortNoAvailabilityGuarantee` to avoid collapsing marketing availability into a response guarantee.
- Human Support Hub screen.
- Verified HalumBulance web handoff.
- No unverified direct phone/WhatsApp/video endpoint.
- Shareable low-burden status text for trusted people/provider handoff.
- Dedicated emergency escape back to Ramzor RED flow.
