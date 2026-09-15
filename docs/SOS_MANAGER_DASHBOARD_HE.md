# SOS — Manager Dashboard

Single outcome: exact RC → executor → APK+AAB → evidence → independent verification → P4 → P5 → P6.

Current gates are read from live evidence, never from this file alone.

## Manager check order
1. PASS artifact branch?
2. Diagnostic FAIL branch?
3. Executed job/logs?
4. Genuine executor available?
5. If blocked: next highest-value independent arm.
6. If P4 PASS: switch execution priority to P5 immediately.
7. If P5 PASS: switch execution priority to P6 immediately.

This dashboard is a controller coordination aid only; it is not evidence and cannot promote a gate.
