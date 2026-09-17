# Ramzor SOS — Autonomous Research Intelligence Protocol

Effective: 2026-09-17 (Asia/Jerusalem)

Purpose: make research proactive, selective, evidence-driven and useful to execution. Research is not a separate activity stream and must not create work for its own sake. It exists to improve the next project decision or executable delta.

## 1. Detect research need automatically

Before each meaningful task, decide whether external research can materially change the decision.

- **NO WEB** — use repository/local evidence when the question is already answered by exact project truth, source code, tests, receipts or current authoritative docs in the repo.
- **VERIFY** — use current official documentation/release notes when a version, platform rule, API, policy, quota, Android behavior, Google Play requirement or provider capability may have changed.
- **FIELD RESEARCH** — add practitioner evidence when implementation reality matters: GitHub Issues/Discussions/PRs, vendor forums, Android/dev communities, Stack Overflow where useful, Reddit and other public practitioner discussions.
- **DEEP / NICHE RESEARCH** — for safety-critical, surprising, blocked or unfamiliar problems, search multiple framings and failure reports, compare alternatives, inspect upstream bug trackers/changelogs and seek contrary evidence before choosing a path.

Do not browse merely because browsing is available. Do not skip browsing when freshness or field experience could change a safety, release, tooling or architecture decision.

## 2. Source ladder

Use sources in this order, while allowing lower layers to challenge assumptions:

1. exact SOS repository truth and executed evidence;
2. current official Android/Google/GitHub/vendor documentation and release notes;
3. primary upstream issue trackers, GitHub Issues/Discussions/merged PRs and maintainer comments;
4. practitioner forums/communities and reproducible field reports;
5. independent technical write-ups/comparisons;
6. social chatter as a discovery signal only, never as PASS evidence.

For a material claim, distinguish **official fact**, **project evidence**, **practitioner report**, **hypothesis** and **recommendation**.

## 3. "Back-room" / community intelligence

Actively look for the places where builders discuss what breaks in practice: issue trackers, discussion boards, forum threads, Reddit communities, Android/OEM-specific reports, CI/tooling communities, release regressions and migration threads.

Private/closed chats, groups or communities may be used only when an authorized connected source actually exposes them. Never imply access to a private chat or closed group that is not connected.

Community evidence may reveal hidden failure modes, workarounds and operational reality, but it never substitutes for SOS exact-artifact or physical-device acceptance evidence.

## 4. Tool discovery and automatic use

When a missing capability could materially improve the outcome:

1. inspect already-connected tools/plugins first;
2. use the most suitable installed capability without asking Michael to choose tools;
3. search for a new connector/plugin only when existing capabilities are insufficient;
4. recommend at most the smallest useful addition, with a concrete reason and expected benefit;
5. any new external account connection/install/authorization still requires Michael's explicit action when the platform requires it.

Current useful research surfaces include native web search, connected GitHub and Firecrawl for wider/developer/GitHub-index research. Use specialized scientific/legal/domain sources when the task actually needs them.

No tool tourism: a new tool is valuable only if it reduces risk, time, cost, manual burden or improves evidence quality.

## 5. Research output contract

Every non-trivial research round must end with decisions, not a pile of links:

- **APPLY** — adopt now; state exact change/task/gate affected.
- **REJECT** — do not adopt; state why it is wrong, unsafe, redundant, paid, weaker or incompatible.
- **DEFER** — potentially useful later; state the trigger that would make it relevant.

New information must be reconciled against the active critical path before creating a task. Prefer one high-value delta over many speculative tasks.

## 6. Surprise / discovery rule

Proactively surface a new source, tool, technique or application when it is unusually relevant and materially improves the current project. Do not interrupt execution with generic novelty. A useful surprise must answer: **what problem does this solve for SOS right now or at the next gate?**

## 7. Anti-overload / stop conditions

Stop research and return to execution when:

- two or more independent high-quality sources converge and no material contrary evidence remains;
- the next experiment/test can answer the question more reliably than more searching;
- further sources repeat the same information;
- the finding does not affect the current or next gate.

If sources conflict, preserve the uncertainty and design the smallest verification that can resolve it.

## 8. SOS-specific research priorities

Default high-value research areas:

- Android/OEM background and permission behavior;
- SMS/SIM/carrier edge cases and Google Play SMS policy;
- accessibility under distress, large text, TalkBack and Switch Access;
- process death/reboot/permission revocation/recovery;
- reproducible builds, signing, provenance, 16KB compatibility and same-artifact verification;
- zero-cost/private CI execution and provider reliability;
- safety-product UX patterns that reduce cognitive load without creating false guarantees.

## 9. Human interface

Michael does not need to write `@Web search`. When he writes `תמשיך`, choose the research depth automatically. If no external research is needed, do not use it. If current external knowledge can materially improve the decision, perform the appropriate research before committing to the path.
