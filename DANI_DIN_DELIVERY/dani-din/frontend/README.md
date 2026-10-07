# Frontend implementation index

The shipped frontend is [`../danidin/static/`](../danidin/static/): local HTML, CSS and JavaScript served by FastAPI. It uses Hebrew-first RTL, a conversation/control center, missions/detectives, provider/router/usage state, Human Gates, memory, commitments, schedules and evidence. There is no separate unbuilt TypeScript shell and no required Node build or remote UI asset provider.

The one-use desktop URL fragment is removed immediately and exchanged at `/api/bootstrap` for a normal session; keep nonces and keys out of localStorage, logs and template interpolation. Mutable API requests require the session's CSRF token. Render untrusted content as data. Provider/capability availability must remain visible as UNCONFIGURED/DOWN/OPTIONAL when absent.

If replacing the UI, retain versioned schemas, authentication/CSRF, provenance, verified receipts and explicit owner approvals. A room label is not proof that a capability is implemented. The maintained static browser scope and single-concurrency native runtime must remain clear.
