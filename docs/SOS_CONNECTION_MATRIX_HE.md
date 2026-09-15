# SOS — Connection / Execution Matrix

מטרה: לדעת בכל רגע אילו חיבורים יכולים לבצע, לא רק לייעץ.

| Lane | מצב | שימוש מותר |
|---|---|---|
| GitHub private repo | CONNECTED / SoT | source, controller, issues, evidence branches, workflow/status reads/writes לפי connector |
| Google Drive | CONNECTED / transport | verified checkpoint, handoff, sync, read-back; לא authority |
| Codespaces | PREPARED / interactive boundary | exact-RC controller bootstrap; PASS/FAIL branch publication |
| GitHub self-hosted | RUNNER_UNALLOCATED until evidence changes | no blind retry |
| Buildkite | READY_IF_AUTHORIZED | canonical external bootstrap on genuine Linux x86_64 |
| CircleCI | READY_IF_AUTHORIZED | canonical exact-RC config |
| Codemagic | READY_IF_AUTHORIZED | supported macOS Android path |
| Semaphore | READY_IF_AUTHORIZED | canonical exact-RC config |
| Harness | READY_IF_AUTHORIZED | no speculative config before real account identifiers |
| Floot VM | ARM_DIAGNOSTIC_ONLY | diagnostics/research only; P4 rejected in current sandbox |
| Netlify/Vercel | NOT ADMISSIBLE CURRENTLY | no proven private exact-RC Android executor path through available connector |
| Hugging Face Jobs | REJECT_PAID | no PAYG/credit balance |
| Replit | BLOCKED_ENTITLEMENT | no paid subscription workaround |
| Local Windows | READY_WHEN_DEVICE/HOST AVAILABLE | canonical one-button exact-RC P4 |
| Remote local agent / terminal | AUTHORIZATION_BOUND | useful only if free and exposes real filesystem+terminal |

## Connection rules
- Never create a competing product project merely to obtain compute.
- Never upload signing credentials to candidate workers.
- Prefer already-connected execution-capable lane over new signup.
- One unavoidable OAuth/Connect boundary at a time.
- Provider connection is not PASS; only retrievable exact-SHA evidence may promote.
