# Bitrise QC notes

Verified against current Bitrise Android documentation on 2026-09-12:
- Android scanner expects a `gradlew` file and an Android Gradle plugin.
- Android Build can build a debug APK and expose it as an artifact.
- Install Missing Android SDK Components should precede Android Build when SDK components may need installation.
- Repository remains private and should be connected through the Bitrise GitHub App with access limited to this repository.

Fallback path must not weaken the existing SOS safety gates.
