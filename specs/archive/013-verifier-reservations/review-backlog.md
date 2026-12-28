# Deferred review findings

| ID | Level | Round | Location | Impact | Reason or mitigation | Revisit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R013-R1 | P3 | 1 | skills/ship/references/feedback.md:113 | Recording an unreserved extended FAIL as an ordinary verifier failure can block replay even after a new grant. | Preserve the FAIL and count the actual launch. Stop before replacement if the history cannot replay. Never invent a start&#44; omit a failure or reuse the grant. | When defining unreserved FAIL recovery&#44; test both a genuine recorded start and its absence before dispatch. | Deferred |
