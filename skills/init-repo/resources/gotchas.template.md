# Operational & Runtime Gotchas

> Non-obvious third-party, runtime, database, or test-environment landmines that linters and types cannot express. Keep each entry to 1–2 lines; prune immediately when upstream fixes make an entry obsolete.

| Area | Trap / Symptom | Required Workaround |
| :--- | :--- | :--- |
| _Example (delete once real entries exist)_ | _Third-party webhook events can arrive out of order_ | _Upsert parent state idempotently instead of assuming creation event arrived first_ |
