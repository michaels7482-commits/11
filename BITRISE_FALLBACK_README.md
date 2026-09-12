# Bitrise fallback branch

Purpose: private, no-cost fallback build path while GitHub-hosted Actions is quota-blocked.

Active base candidate: `759deb9b5c274284e6cdb5b2ced5712cec942289` from PR #4.

Rules:
- Do not infer code failure from GitHub jobs with `runner_id=0`, `steps=[]`, no logs.
- Do not make repository public.
- Do not weaken lint, QA, privacy, SOS or emulator gates.
- A Bitrise build is only evidence if it checks out this branch/commit and completes the declared build/test gates.
- Final release still requires real-device testing with a SIM.
