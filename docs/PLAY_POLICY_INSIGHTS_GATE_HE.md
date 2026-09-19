# Google Android play-policy-insights gate

Updated: 2026-09-19

## Why this exists

Google Play announced an official open-source Android Skill for Play policy auditing in July 2026. The skill is maintained in the official `android/skills` repository and is designed to audit:

- restricted permissions and APIs;
- Data Safety / privacy declarations;
- demo/login credential requirements;
- manifest and permission hygiene;
- target SDK / platform policy risks.

Official skill:
`play-policy-insights`

Official install command:
`android skills add play-policy-insights --project=.`

## SOS rule

This is a pre-submission audit, not a substitute for:
- Play Console review;
- current policy verification;
- P4/P5/P6;
- permission declaration;
- human legal/policy review where applicable.

Before uploading the Final Visual RC to Play:
1. install/update the official skill;
2. run its full two-phase audit against the actual Final Visual RC source;
3. preserve the generated compliance report;
4. reconcile every finding against the live Privacy Policy, Data Safety, Health declaration and Permissions Declaration;
5. do not suppress a finding merely to obtain PASS;
6. re-run after any permission/data-flow change.

## Source integrity

Do not vendor a stale copied version of the Google skill as canonical.
Use the official Android CLI installer/update mechanism when available.

Local helper:
`tools/install_play_policy_skill.ps1`

## Current status

PREPARED / NOT YET EXECUTED.

Reason: the current environment used by ChatGPT does not expose an installed Android CLI against the private local project filesystem. No compliance PASS is claimed until the official auditor actually executes on the release candidate.
