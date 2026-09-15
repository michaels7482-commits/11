# SOS — Executor Requirements

Executor eligible for P4 must be:
- genuine Linux x86_64 or supported macOS;
- able to run JDK17, Gradle 8.13, Android API36 and Build Tools 36.0.0;
- able to retrieve exact private RC or verified exact snapshot/capsule;
- able to preserve nonempty build logs and APK/AAB/evidence;
- able to return artifacts for independent verification;
- free/no-card/no-PAYG/no-paid-trial;
- isolated from release signing secrets.

Linux ARM64 is not eligible under the current canonical build contract. Architecture spoofing/emulation that does not provide a genuine approved host environment is not acceptable.
