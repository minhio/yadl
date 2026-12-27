# Deferred review findings

| ID | Level | Round | Location | Impact | Reason or mitigation | Revisit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B2-SPACE | P3 | 1 | skills/ship/scripts/review&#95;policy.py:16 | A nonbreaking space before an inline reason can block a valid review at preview or decision. | Use a regular space or put the reason on the next line when drafting. Resolve any approved text discrepancy with the owner before proceeding. | When extending separator support&#44; test U&#43;00A0 and U&#43;202F at preview&#44; execution and decision. | Deferred |
