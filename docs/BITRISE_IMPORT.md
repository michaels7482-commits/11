# Bitrise import notes

Repository remains private. Use the Bitrise GitHub App and grant access only to `michaels7482-commits/11`.

Primary fallback workflow: `sos_verify` in `bitrise.yml`.

Expected verification order:
1. clone private repository
2. static SOS preflight
3. 77-point release gate
4. Android build
5. Android lint
6. upload debug APK artifact

Do not treat GitHub-hosted Actions quota failures as code failures.
Do not merge PR #4 until fresh verification exists on one exact commit.
