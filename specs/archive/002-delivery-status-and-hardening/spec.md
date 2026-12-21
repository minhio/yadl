# Spec 002 — Archive completed specs and protect package integrity

- **Intent** Refactor

## Outcome and scope

Release 0.0.6 removes the post-merge status edit and protects standalone installs and verifier upgrades. Keep the plan and receipt schemas, on-demand skill loading, Python 3.12 minimum and shipped verifier fingerprints unchanged.

- **[MODIFY] AC-01 — Delivery.** When all Bolts pass review, archive the spec as `Shipped`. Git records the merge. Keep publication failures pending in the handoff and preserve recovery instructions. Continue reading legacy `Shipped (Pending Merge)` plans. Close the obsolete follow-up for merged spec 001.
- **[MODIFY] AC-02 — Verifier history.** Sync can accumulate fingerprints from intermediate edits. On changes to either history file or a verifier template, compare the committed histories with the branch base and check every active template against its recorded fingerprint. Preserve each released list as a prefix. Only regular files named as verifier templates qualify as active. Allow at most one transition per active template and none for retired templates. A new template starts with the fingerprint of its committed contents. A rollback appends the restored fingerprint, even if it appeared earlier. Reject consecutive duplicates and entries that do not match the committed template. Require identical copies in both skills.
- **[MODIFY] AC-03 — Checkout consistency.** Apply LF rules to Python, YAML workflows and SVGs as well as existing text formats. This keeps generated files byte-identical on Windows and Unix.
- **[MODIFY] AC-04 — Documentation links.** Check ordinary inline Markdown file destinations throughout the repository, including images and literal examples. Reject unknown URI schemes, network paths and absolute local paths before joining paths. Resolve relative to the source document and keep every skill's links inside its own directory. Cover broken paths, encoded escapes, code-formatted labels and links following list fences. Keep the direct Codex skills and subagents URLs and Python 3.12 baseline in the README.
- **[MODIFY] AC-05 — Package metadata.** Use `plugin.json` as the source for shared metadata, including homepage and MIT license. Include the Antigravity schema and keywords for all seven hosts. Document the shared fields and keyword sync in the maintainer rules. Sync keywords to `package.json`, keep versions out of marketplace entries and bump all four manifests to 0.0.6.

## Scope decision

Revision 1 stopped after three unsuccessful Markdown parser reviews. The owner delegated reassessment and continuation of spec 002. Revision 2 limits AC-04 to the inline file paths used here. Match simple destinations directly, including examples inside code, without interpreting labels or code blocks. Ignore fragments and queries when resolving files. Heading identifiers, reference definitions, HTML, complex Markdown destinations and remote URL availability are outside the check. CI runs on Python 3.12, so omit the separate AST compatibility test. No external test dependencies are needed. Keep the original exclusions for observation heuristics and extra Codex role flags.

Revision 3 reopens AC-02 for the three PR #6 findings. Preserve the released prefix and count transitions, including rollbacks, toward the one-entry limit. The final entry still identifies the current profile. Existing templates keep their historical coverage. New templates need only one entry. Release fixtures must advance from their own version, including after 0.1.0. The follow-up tightens verifier eligibility, local link portability and maintainer guidance within revision 3. The published file format and unreleased 0.0.6 version stay unchanged.

## Implementation and verification

See the adjacent `plan.json` for acceptance checks. The change covers `.agents/rules/maintainer.md`, `skills/ship/references/delivery-checklist.md`, `README.md`, `CONTRIBUTING.md`, archived spec 001, `.gitattributes`, `scripts/check_version.py`, `scripts/sync.py`, the root, Claude, Cursor and Pi manifests, and the package integrity, release, plan and workflow tests.

Run the plan cumulatively and run `./scripts/verify-release.sh` for sync, tests, strict native validation and whitespace checks. Run the suite on Python 3.12. Compare both history files to the base and run `python3 scripts/check_version.py origin/main` against a commit containing the candidate files. Use a disposable Git copy for local delivery.

## Pre-Merge & Production Rollout Checklist

Publish the regenerated manifests with version 0.0.6 after review. No new settings, flags, data migration or backfill. To roll back, revert the change on a branch, bump the patch version above the published version, run sync and repeat the release checks.

## Handoff

Single Bolt on `chore/002-delivery-status-and-hardening` from `main` at `e4d1007`. Revision 2 was delivered in PR #6 at `be37698`. All five criteria passed cumulative verification and independent review at `ba74052`, including the AC-04 hostname and terminal dot fixes. The receipt covers that commit before archival.
