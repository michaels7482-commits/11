# רמזור בולנס — Google Play SEND_SMS Release Packet

Date: 2026-09-29
Status: PREPARED / NO STORE SUBMISSION / NO FROZEN-APK MUTATION
Authority: GitHub Issue #11 + exact frozen identity below.

## Frozen identity
- source SHA: `af6f71cc14e8721022f0e1aa442d11b9b4d52223`
- APK SHA-256: `c8000586bc06c3593225d624af6a1a2e6e302005f02443c8b84771c4b6293734`
- rebuild: forbidden
- re-sign: forbidden
- substitution: forbidden

## Verified policy fit to prepare — not an approval claim
Google Play's current SMS/Call Log policy lists **Physical safety/emergency alerts to send SMS** as an exception eligible for `SEND_SMS`, subject to Play review and approval. Apps using restricted SMS permissions must submit the required Permissions Declaration and the permission must be critical core functionality.

Primary sources:
- https://support.google.com/googleplay/android-developer/answer/10208820
- https://support.google.com/googleplay/android-developer/answer/9214102

## Reviewer evidence packet
Prepare these as one internally consistent release bundle:
1. Core-function statement: Ramzor's purpose is rapid human emergency contact when a person cannot complete the ordinary communication flow.
2. Exact permission statement: `SEND_SMS` only; do not imply READ_SMS/Call Log access.
3. Exact trigger description: user-configured emergency flow; no advertising, profiling, marketing, contact harvesting or passive SMS reading.
4. Exact-frozen-artifact identity: source SHA + APK SHA above.
5. Physical P6 evidence: exactly one authorized carrier event, recipient confirmation and no resend.
6. API36 evidence: no real SMS during compatibility matrix; verify gesture/3-button navigation, Predictive Back, edge-to-edge, dark mode, 200% font, no crash/ANR, exact APK rehash and hash-bound visual/state evidence.
7. Permission-denied fallback evidence: show the truthful fallback path without claiming equivalent automatic delivery.
8. Privacy/Data Safety consistency: store listing, privacy disclosure and Play declaration must describe the same behavior.
9. Reviewer demo plan: a short, factual video/script demonstrating the emergency core flow and why SMS permission is required.
10. Negative claims: no guarantee of Play approval; no permission expansion; no background location requirement; no AI gatekeeper.

## Release gate
Do not submit to Play until API36 runtime truth and Final UI Gate are closed. Store/declaration submission remains an explicit external-action approval gate.

## Success criterion
The Play packet is READY only when every statement above maps to durable evidence on the exact frozen APK and conflicts=0.
