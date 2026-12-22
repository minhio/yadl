# Project review lessons

## SNAP-001 — Local snapshot and evidence agreement

**Applies to** changes to the working fingerprint, changed paths or acceptance of commit evidence.

Git can report a clean checkout while the local permissions differ from the verified contents. A digest change alone does not establish that a reviewer saw the affected path.

**Check** In one disposable repository, capture the inventory and verification evidence, change one input, then check the old target, the refreshed file list and the old evidence against the fresh target. Compare a clean control with a tracked 0644 file changed to 0600 and a 0755 executable changed to 0744. Repeat an owner-execute change with core.filemode disabled.

**Expected** The clean control passes. Each permission change invalidates the old target, appears in local review and prevents reuse of the old commit evidence.

**Origin** Spec 003, AC-02 and AC-07. The second review found tracked permissions outside Git's executable bit. See `SnapshotTest.test_tracked_permission_inventory` and `DecisionTest.test_public_cli_rechecks_receipt_evidence_and_checkout`.

### Normalized contents

Git text conversion can also hide changed working bytes. With a tracked LF shell script marked `text eol=lf`, switch its working copy to CRLF and refresh the index. Compare the raw bytes, reviewed paths and eligibility of the previous commit evidence, even when Git reports a clean tree. The script's interpreter line can now fail on POSIX.

The original LF control passes. The changed file must appear in local review, invalidate the old snapshot and require verification of the actual contents. Spec 003 round three exposed this case. See `SnapshotTest.test_normalized_working_bytes_still_require_review` and `VerifyPlanTest.test_commit_snapshot_rejects_normalized_byte_drift`.

### Nested repositories

An untracked nested checkout can appear as a single directory in Git's inventory. Changing a file inside it must invalidate verification or block local capture entirely. Compare with a regular directory replacing a tracked file, whose descendants Git does enumerate. Spec 003 verifier finding VER-02 identified this distinction. See `SnapshotTest.test_opaque_nested_repository_blocks_capture_and_confirmation` and `DecisionTest.test_public_cli_rechecks_receipt_evidence_and_checkout`.

### Path identity

Indexed spelling and bytes alone can conceal a changed path. Renaming a parent by case on a case-insensitive volume may leave every indexed name readable. A Windows junction can redirect reads outside the project.

**Check** Compare exact directory entries and ordinary parents against case-only renames and redirected parents. Check both local capture and clean evidence.

**Expected** Refuse ambiguous spelling and junctions before opening descendants. Preserve the ordinary control.

**Origin** Spec 003, AC-02, round eleven and manual follow-up. See `SnapshotTest.test_case_only_drift_and_junction_guard`.

### Case-folded siblings and replacements

Git configured to fold case can hide an untracked path on a case-sensitive filesystem. An indexed `Config` can coexist with `config`, or a rename can leave only `config`. Looking up the old spelling alone can mistake the rename for a deletion.

**Check** Try both cases for files and parent directories. Edit the replacement twice. Compare local capture, confirmation and clean evidence with genuine deletion, directory-to-file replacement and case-sensitive Git enumeration.

**Expected** Reject ambiguous spelling before treating a path as deleted. When Git distinguishes the names, retain both paths and detect subsequent edits.

**Origin** Spec 003, AC-02, round twelve and VER-03. See `SnapshotTest.test_folded_sibling_requires_complete_inventory` and `SnapshotTest.test_folded_replacement_is_not_a_deletion`.

## SNAP-002 — Git reads and configured helpers

**Applies to** read-only Git inspection, inventory and confirmation.

An unstaged Git diff can invoke clean filters even with external diff and text conversion disabled. Reading the index can also invoke a configured filesystem monitor. Correct output alone can hide side effects.

**Check** A disposable fixture with a changed tracked file, a clean filter and a filesystem monitor records each invocation in separate marker files. Capture and confirmation should report the change with neither marker present and the index byte-for-byte unchanged. Review the manual inspection commands for the same behavior.

**Origin** Spec 003, AC-02 and AC-05. The fifth review identified both helpers. See `SnapshotTest.test_inventory_never_runs_clean_filter_or_monitor`.

## SNAP-003 — Branch selection and rechecks

Git can resolve a missing branch name to a tag. A tag at the feature tip can yield an empty diff.

**Check** Replace the branch with a tag of the same name, first at the original commit and then at the feature tip.

**Expected** Both the original recheck and new branch capture must block. An explicit commit ID must still show the change.

**Origin** Spec 003, AC-02, review seven. See `SnapshotTest.test_branch_must_exist_even_when_a_tag_resolves`.

### Pinned revisions after divergence

Treating a pinned ID like a branch can shift the comparison base. After a rebase, only the old pinned tree contains a particular file.

**Check** Compare branch selection with an explicit pinned revision after divergence.

**Expected** A branch uses the merge base. A pinned revision retains its exact tree and exposes the deletion.

**Origin** Spec 003, AC-02, round twelve. See `SnapshotTest.test_fixed_range_and_diverged_branch`.

## REPLAY-001 — Recovery and approval checks

One approval can accidentally fund two different actions. A retry may specify the right finding and round yet reuse a spent decision.

**Check** Reuse an intake or paused continuation reference for a retry and each type of extension. Repeat with separate owner grants.

**Expected** A duplicate grant must pause or block. Separate grants permit the authorized action within the remaining limits.

**Origin** Spec 003, AC-07, review seven. See `DecisionTest.test_recovery_grants_cannot_fund_retries_or_extensions`.

### A defect returns after confirmation

An intervening repair can hide a repeated defect. A repair of F passes while G needs work. Fixing G brings F back.

**Check** Compare F, G, F with and without a fresh retry decision for F. Replay the saved events after removing that grant.

**Expected** A budget extension alone must pause. A separate grant permits the retry. Replay with the grant removed must block.

**Origin** Spec 003, AC-07, review eight. See `DecisionTest.test_retry_after_intervening_resolution_and_replay`.

### Recovery after a checkout change

A team can have an empty reader report and a human blocker. A retry of F can also have grant A when G forces a pause and grant B permits continuation on a changed checkout.

**Check** Remove the feedback mapping or the original paused decisions from a saved event. Compare with an explicitly empty mapping and with the complete human report. Try both A and B as the next grant.

**Expected** Missing records block replay. The human finding needs a disposition. Neither grant can fund another action. A fresh grant still works.

**Origin** Spec 003, AC-07, review nine. See `DecisionTest.test_historical_feedback_must_distinguish_missing_from_empty` and `test_superseded_pause_retains_prior_retry_grants`.

### Contradictory records

Empty escalations can accompany a budget pause. A pause is relabelled as undecided. The decisions are gone but a verdict or accepted mapping remains.

**Check** Test each retained decision field on its own, then replay a complete paused record with and without a distinct continuation grant.

**Expected** Any retained decision field must block triage. A consistent paused record still needs the grant.

**Origin** Spec 003, AC-07, review ten. See `DecisionTest.test_budget_pause_cannot_be_relabelled_as_undecided`.

### Current feedback and launch records

An amended decision can lose information before the next historical replay. A later grant appears after a verifier ran. A retry disappears from an amended decision, or a missing report becomes an empty one.

**Check** Compare grant-before-launch with grant-after-launch, amend a paused retry, and remove current feedback while retaining the proposed resolution.

**Expected** A launch requires an earlier grant. A retry remains bound after amendment. Missing feedback must block before recording the next event.

**Origin** Spec 003, AC-07, round eleven and manual follow-up. See `DecisionTest.test_current_feedback_is_explicit_before_resolution, test_later_extension_cannot_fund_a_completed_verifier and test_same_round_amendment_keeps_retry_reserved`.

## REPLAY-002 — Evidence for rejected findings

A nonempty explanation can still lack evidence. A rejection says only “nope” or references a line without describing the behavior.

**Check** Compare an unsupported dismissal with a citation to an actual guard and a description of how it handles the trigger. Check both current triage and replay.

**Expected** Both paths must reject the unsupported dismissal. A valid citation still needs inspection to establish its merits.

**Origin** Spec 003, AC-07, review eight. See `DecisionTest.test_rejection_requires_cited_observation_even_on_replay`.

## REPORT-001 — Grouping findings by cause

Different causes can share the same input and location. A single export call can miss both an ownership check and field redaction.

**Check** Use two causes and a duplicate of one, with identical trigger and location. Then give both causes the same ID.

**Expected** Two IDs survive with all three observations. Reusing an ID across causes must block.

**Origin** Spec 003, AC-03, review ten. See `ReportTest.test_same_input_and_location_can_have_distinct_causes`.

## LESSON-001 — Eligibility for a project lesson

A non-ignored destination and no explicit scope warning do not establish eligibility. The destination is inside a separate repository, or the scope flag is a string.

**Check** Compare an ordinary folder with a nested checkout and compare explicit false with missing or malformed scope.

**Expected** Only an owned destination and an explicit no-scope-change decision can qualify for persistence.

**Origin** Spec 003, AC-11, round eleven and manual follow-up. See `LessonTest.test_lesson_requires_resolved_scope and test_nested_lesson_destination_is_proposal_only`.

### Evidence of a skipped check

Coverage by an existing lesson does not establish a prior omission. A covered check was performed or its earlier record is unavailable.

**Check** Compare a cited omission against unknown history and a completed check.

**Expected** Only an observed omission with a source supports recording a skipped check.

**Origin** Spec 003, AC-11, round twelve. See `LessonTest.test_recurrence_requires_observed_skip`.
