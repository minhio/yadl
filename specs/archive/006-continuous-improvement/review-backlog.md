# Deferred review findings

| ID | Level | Round | Location | Impact | Reason or mitigation | Revisit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REL-001 | P3 | 1 | skills/ship/scripts/review&#95;summary.py:177 | A linked closure can show the original severity after a retry changed it. | Read the confirmation or include the complete linked cycle without consumed requests. | Before comparing severity across linked repairs. | Deferred |
| REL-002 | P3 | 1 | skills/ship/scripts/review&#95;summary.py:188 | The total counts team repeats and omits repeat intake observations. | For all observations&#44; subtract one from each finding count and sum the differences. | Before using repeat totals across intake and team observations. | Deferred |
| REL-003 | P3 | 1 | skills/ship/scripts/review&#95;summary.py:137 | Copying a team into another cycle can inflate repeats in a manually assembled bundle. | Compare each source history with its original validated record before reporting. | Before automating assembly of reports across cycles. | Deferred |
