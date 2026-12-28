# Deferred review findings

| ID | Level | Round | Location | Impact | Reason or mitigation | Revisit | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B9-CRLF | P3 | 1 | tests/review&#95;workflow&#95;test.py:2105 | A correct CRLF-terminated diagnostic fails the LF-only assertion in new and existing negative summary tests. | Only the test comparison is affected. Check for empty stdout and the exact diagnostic with a single native line ending. The required Ubuntu job uses LF. | Before Windows validation&#44; accept a single LF or CRLF terminator and verify that extra output still fails. | Deferred |
