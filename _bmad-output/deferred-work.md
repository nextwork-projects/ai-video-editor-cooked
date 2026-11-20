## Deferred from: code review of spec-1-1-configure-and-resolve-account-entitlements (2026-11-20)

- Preserve the existing assert-only demo convention; all current demo entries use bare assertions, so changing the shared test convention is outside Story 1.1.
- Add concurrency guarantees to the in-memory ledger snapshot; thread-safe durable adapter semantics are explicitly deferred to the stack spike and no concurrent adapter contract is promised here.
