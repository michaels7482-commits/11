# Routing and cost accounting — V101

ZERO_SPEND is enabled and the monthly paid-inference ceiling is `0.00` on a fresh database. No payment/trial/upgrade action is implemented. All routing policies remain subject to the independent budget guard; `QUALITY_FIRST` or `MANUAL` does not bypass it.

Supported policy names are `LOCAL_ONLY`, `FREE_ONLY`, `ZERO_SPEND_AUTO`, `QUALITY_FIRST`, `SPEED_FIRST`, `PRIVACY_FIRST`, `CODING`, `RESEARCH`, `VISION`, `LONG_CONTEXT`, `MANUAL` and `COUNCIL`. Local/privacy modes restrict candidates to local providers. Task/capability modes select from data-driven model metadata; they cannot invent vision or long-context support. Free/zero-spend modes reject paid and unknown-cost inference. A configured free quota is separately labeled from local inference and paid usage.

Paid inference requires an enabled configured provider, valid credentials, a selected model with sufficient price metadata, explicit ZERO_SPEND disablement and a positive applicable ceiling. Before a call, the router estimates bounded input/output cost and makes a durable reservation. Reservations count against UTC calendar-month exposure and any project/mission ceiling in one SQLite transaction. Concurrent calls cannot individually reserve the same remaining money.

Money is integer micro-USD, rounded conservatively rather than floating-point currency. The usage ledger stores provider/model, mission/project, input/output/cached tokens when reported, latency, estimated/reported/charged cost, cache-savings estimate and timestamp. Missing token counts remain unknown; provider guesses are not presented as reported usage. Local inference shows `LOCAL_ZERO` monetary inference cost with compute latency; this excludes hardware/electricity.

Preflight paid estimates use conservative UTF-8 token upper bounds and owner-configured rate metadata. A token-derived amount is an estimate, not a provider-reported invoice. A declared legitimate free quota requires a token limit and expiry; a returned nonzero charge is recorded as PAID and disables the provider.

A success settles the reservation with available usage evidence. A failed or cancelled paid call that might have reached the provider remains `UNCERTAIN`; absence of a response is not proof of no charge. Unknown remote actual cost is charged conservatively for budget protection. Cancellations cannot reverse external bills, and a configured ceiling cannot guarantee a vendor's invoice if its price metadata is stale or a response violates the agreed pricing assumptions.

Monthly summaries use UTC months. Project/mission limits cover the lifetime of that scope. Lowering a ceiling below current exposure immediately blocks further applicable spending. A restart preserves reservations and usage. The accounting unit is a model API charge, not a purchasing mechanism or management of third-party balances/subscriptions.

Restoring an older database cannot erase a provider's real bill. Restore deliberately forces ZERO_SPEND on, resets the paid ceiling to zero and disables cloud providers. External usage/billing reconciliation is required before paid inference can be re-enabled; restored ledger totals alone cannot prove the current account's remaining budget. Existing DENY authority is preserved and leases are revoked. Reconfiguration remains an explicit owner action after reconciliation, not an automatic continuation of old paid settings.

See the actual release evidence in [TESTING.md](TESTING.md) for ZERO_SPEND, ceiling and concurrent reservation checks. Provider protocol tests with controlled transports are not live billing tests.
