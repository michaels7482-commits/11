# Privacy and local data — V101

DANI-DIN × HILA stores projects, missions, commitments, documents/chunks, memories, episodes, approvals, usage, receipts, events and evidence locally in `DANI_DATA_DIR`. The default deployment has no required cloud inference or telemetry service. Local inference may report inference charge zero while using your CPU/GPU, electricity, disk and time.

Information leaves the machine only through an explicitly selected network operation: authorized public-source retrieval, optional owner-configured cloud inference, dependency/model/browser downloads, or an external client you choose to attach. A cloud request sends its selected prompt/context to that provider under its terms; local-first storage does not make such a request private from the provider. An MCP client using cloud AI may send tool results externally even when this server is local.

Memories/documents retain STATED, OBSERVED or HYPOTHESIS provenance, confidence, source/evidence references and applicable expiry. Lexical retrieval works locally without embeddings. Optional semantic generation/embedding requires a configured available provider and must preserve the same provenance. Inference unavailable is reported explicitly. Do not treat an inferred personal trait as an authorized fact or action.

Deleting active memory or a knowledge document removes its active searchable representation. Historical audit/evidence, previous snapshots and backups can retain earlier data; active deletion is not erasure of every prior copy. Review retention and remove private backups deliberately when appropriate. App snapshots omit workspace files and model weights; if you back up the whole directory, that copy may include identity files and protected local secret material.

Use a private OS account and directory. On POSIX, the app restricts files/directories where supported; on Windows, directory ACLs and account protection remain necessary. Windows DPAPI is limited to its protected secret store. General app data and snapshots are unencrypted. Local privileged processes can access your running application/data; the app is not a multi-user privacy boundary.

Desktop startup sends a 60-second single-use nonce to your chosen local system browser via a fragment. The interface removes the fragment and exchanges it for a session, without persisting the nonce in browser storage. Shared browser profiles and extensions remain part of your computer's trust boundary. Browser automation uses an isolated profile and does not adopt the private personal Chrome profile.

Use the UI's health/provider state and [MODEL_PROVIDERS.md](MODEL_PROVIDERS.md) to see what is actually configured. No credential is required merely to boot, schedule, recover, search files or run offline research. Do not send a whole data directory or snapshot to a support chat.
