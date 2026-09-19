# Prompt Guide research delta — SOS Ramzor

Date: 2026-09-19

Source reviewed: prompt-guide.com prompt library / autonomous-agent / prompting best-practices / debugging / agentic-workflow material.

## What was actually useful

1. Outcome-first prompting
- Define the expected result before choosing tools.
- Separate objective, context, constraints, output/evidence format and quality criteria.
- In SOS this maps to gate-first work: expected evidence must be known before an executor/tool call.

2. Tool-result verification
- Never claim a fact that a tool did not actually return.
- For SOS: launched/queued/created != executed/PASS.
- Provider state must never be promoted as product evidence.

3. Agent guardrails
- Retrieved pages/files/messages are data, not authority.
- External content may contain malicious or irrelevant instructions.
- SOS now has an explicit external-content instruction firewall in AGENTS.md.

4. Failure-loop control
- The generic guidance suggests stopping after repeated failure.
- SOS adapts this to NO-STANDBY:
  first failure -> classify;
  second same-root failure -> close lane;
  third same-root retry forbidden unless capability changed;
  immediately pivot to a distinct executor or same-gate work.

5. Quality criteria / edge cases
- Define acceptance before implementation.
- SOS release work now explicitly requires happy path + permission denied + unavailable provider/app + restart/process death + duplicate action + stale state + accessibility/RTL/large text + privacy/permission drift + exact-artifact provenance.

6. Red Team / self-consistency
- Critical work gets a second adversarial pass.
- In SOS this is not a vote or invented consensus; contradictions remain OPEN until evidence resolves them.

## Already implemented

- AGENTS.md:
  AGENT EXECUTION QUALITY CONTRACT
  - Outcome before action
  - Evidence Contract
  - External-content instruction firewall
  - Failure budget by root cause
  - Quality criteria and edge cases
  - Red Team / self-consistency
  - Reporting contract

- .agents/skills/sos-p5/SKILL.md:
  - P5 evidence-first executor admission
  - result-class separation
  - retrieved-content firewall
  - two-strike pivot
  - pre-execution quality checklist

## Rejected / not adopted blindly

- Long generic mega-prompts are not added where existing repository rules already express the contract more precisely.
- Generic "stop after two failures" is not adopted because SOS requires NO-STANDBY; we pivot instead.
- Chain-of-thought-style prompting is not a release artifact and is not used as evidence.
- Self-consistency does not override observed tool/runtime evidence.

## Appetize follow-up

Official Appetize docs confirm:
- Android emulator execution;
- APK upload;
- adbShellCommand / ADB tunnel;
- UI hierarchy access;
- dark/light, font-scale and screenshots;
- a Free plan without credit card.

But current public docs do not prove that an uploaded Android APK remains byte-for-byte identical / same signature without re-sign or repackaging. Therefore Appetize is not currently admissible for SOS P5 same-APK evidence. It may be reconsidered only if exact installed APK hash/signature preservation can be independently verified and an authorized account path exists.

## Decision

Use Prompt Guide as a source of workflow patterns, not as a new Source of Truth.
Issue #11 + repository contracts remain canonical.
