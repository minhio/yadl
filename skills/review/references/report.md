# Report protocol

Keep raw replies and any per-phase observations outside the checkout or return them to the caller. Preserve each source and disagreement. After all readers finish, assign one stable ID per root cause and trigger, reusing earlier IDs. Normalize equivalent locations and triggers, retaining original citations in evidence. Keep distinct triggers at a shared line separate.

When independent causes share a location and trigger, keep both fields unchanged and add a short normalized `cause` to every finding for that pair. For example, one export request can expose both a missing ownership check and missing field redaction at the same call. Give each cause its own ID and disposition. Duplicate observations of one cause must use the same wording and ID. A single cause may omit this field consistently, including in older reports. Compare evidence before grouping, since the validator cannot infer causes.

From the project root run `python3 <scripts>/check_review.py target.json review.json` using the bundled [validator](../scripts/check_review.py) and exact output of [review_snapshot.py](../scripts/review_snapshot.py). The validator checks coverage and recomputes the target. Inspect the evidence yourself. It cannot authenticate isolation, prove completeness or infer semantic equivalence. Failure, missing required evidence or drift blocks clearance.

Use the following structure for review.json. Replace TARGET with the entire pinned target object. Use one reader per independent session, include the actual model when known and add specialty names in extra for Deep. Use focus "full" for comprehensive review. For focused reviews describe the narrower scope and justify exclusions. Use an empty findings list for a clean reader.

```json
{
  "policy":"risk-v1", "mode":"standard", "extra":[], "focus":"full",
  "readers":[{
    "id":"session ID", "host":"host and model", "role":"generalist",
    "target":"TARGET", "access":"effective limits and search evidence",
    "status":"complete", "files":["changed/path"],
    "discovery":"initial record reference and exposure limits",
    "lessons":"IDs and results or why absent", "reconciliation":"prior outcomes or first review",
    "passes":{"intent":"audit.py:4 preserve state changes"}, "coverage":{"callers":"audit.py:7 only consumer found via rg"},
    "findings":[{"id":"F1","severity":"P1","location":"audit.py:7","trigger":"input",
      "confidence":"confirmed","exposure":"audit users returning to an earlier state",
      "challenge":"the unchanged caller cannot reconstruct dropped entries",
      "impact":"missing audit event","evidence":"audit.py:4 required transition lost","fix":"compare adjacent entries"}]
  }]
}
```

Across readers supply every [pass](./reader.md) key and coverage for interfaces, callers, assertions, transitions and failures. Start each pass, coverage entry and finding evidence with a path, colon, positive line number, space and a concrete observation of at least two words. Use one leading `path:line` per observation. Refer to further lines in words, such as “lines 68 and 72” or “parser.py (line 14)”. Bare suffixes like `:72` can make the validator reject an otherwise valid entry. Cite the relevant path even for an exclusion and explain why it is inapplicable. Use a single path and line for location. Check source accuracy manually. Standard uses generalist. Elevated adds one named specialist in extra. Thorough requires correctness, reliability and architecture. Deep adds extra roles to Thorough. Keep the report, consolidation, pinned base, snapshot, optional spec digest, focus and next action together. Report unknown coverage rather than guessing.

If the source is unambiguous, expand a shorthand reference only in the grouped copy. Keep the original reply, record the author, field and change, compare the meaning and revalidate the report. If the path or observation is unclear, stop and resolve it with the original reader. Never invent support or change a finding to make validation pass.

Use P0–P4 and the [qualification rubric](./reader.md#qualify-findings). Capture exposure including reachability and frequency, challenge including counterevidence checked and recovery, and confidence (confirmed, likely or uncertain). Preserve disagreements in the original groups. For ship, account for the whole target file list even in repair mode. Distinguish inherited coverage from fresh inspection in the observations. Historical reports retain their original policy and validator.

For a verified external snapshot, or if the scripts are unavailable, independently inventory paths, contents, index, modes, deletions and links, verify the base and snapshot before and after, and check the same report fields manually. Record the method and limitations. Never substitute an arbitrary external identifier or bypass a failed validation.
