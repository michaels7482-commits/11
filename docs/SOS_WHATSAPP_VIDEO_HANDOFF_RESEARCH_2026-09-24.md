# SOS — WhatsApp messaging + video handoff research — 2026-09-24

## Applied product truth

1. **Direct SMS**
   - The Android app already uses `SmsManager.sendTextMessage(...)` when `SEND_SMS` is granted.
   - This is the only current channel in the local-first Android app that can dispatch without opening a composer.
   - The dispatch keeps duplicate-send protection and sent-callback evidence.

2. **WhatsApp text**
   - Official Click to Chat supports `https://wa.me/<number>?text=<encoded>`.
   - This opens the target chat with a pre-filled message.
   - The user still sends from WhatsApp; the app must not claim the WhatsApp message was sent automatically.

3. **WhatsApp 1:1 video**
   - Official WhatsApp user flow is: open the individual chat, then tap the video-camera control.
   - No documented public `wa.me` or Android deep link was found that starts a 1:1 WhatsApp video call automatically.
   - Therefore SOS implements a truthful **video handoff**: open the exact target chat and tell the user that one final tap on the video-camera icon starts the call.

4. **WhatsApp Call Links**
   - WhatsApp can create secure voice/video call links.
   - The link is created inside WhatsApp. The public documentation does not expose an app-facing API here for SOS to mint a fresh call link.
   - Future-safe option: if a trusted responder provides a pre-created call link, SOS may open that configured link explicitly. Do not fabricate or silently rotate links.

5. **Android platform future**
   - Android documents PeopleContract video-interaction APIs at API 37.2.
   - Current SOS compatibility work is API36, so this cannot be used as the present implementation.

## Applied UI semantics

- RED / one-tap: **SMS automatic + WhatsApp ready**.
- WhatsApp message: user-mediated final send.
- New contact action: **"וידאו WhatsApp — פתח לצ׳אט"**.
- Video handoff opens the same canonical recipient and explains that the user starts video by tapping the camera icon in WhatsApp.
- Never display "video call started" or equivalent unless a future documented API provides verifiable evidence.

## Official references

- WhatsApp Help Center — How to use click to chat:
  https://faq.whatsapp.com/5913398998672934
- WhatsApp Help Center — How to make a 1:1 video call:
  https://faq.whatsapp.com/1862285217468140
- WhatsApp Help Center — How to create and share WhatsApp call links:
  https://faq.whatsapp.com/456694046556486
- Android Developers — PeopleContract / video interaction (future platform API):
  https://developer.android.com/reference/android/provider/PeopleContract

## Release boundary

These changes live only on the post-frozen Final UI branch. They do not mutate the frozen P5/P6 APK identity.
