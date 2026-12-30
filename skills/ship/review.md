---
name: review
description: >-
  Independently review a local diff, branch, commit range or previous fixes.
  Return concise findings or a requested structured report without changing the project.
---

# Review a local changeset

Leave the checkout, index and refs untouched. No project execution, repairs, lesson writes or publication. A spec is optional. A standalone review never clears delivery.

Default to a **concise** standalone Standard review. In this format put exactly one plain word on line one, including on early stops. Apply the [short reader brief](./references/reader-brief.md) in order. Use `BLOCKED` for missing access, incomplete review, drift or material uncertainty, `REPAIR` for in-scope defects, missing required tests or material coverage gaps, otherwise `CLEAR`.

Use **structured** reporting for Full delivery (even one generalist), Elevated, Thorough, Deep, manual or external inspection, or requested or required structured output. Preserve report contracts on follow-up. Standard delivery assigns its own reader directly.

## 1. Select a target

Read project rules, decisions and requested scope. Separate unrelated work. From the project root run [review_snapshot.py](./scripts/review_snapshot.py) with Python 3.12+. Retain its exact JSON in memory or privately outside the checkout.

- Default to HEAD plus staged, working and non-ignored new files. Include the entire project before the first commit. For an originally unborn base after the first commit use `--from-empty` and retain the null base.
- Use `--against refs/heads/main` or another exact local branch ref for its merge base plus local work. Use `--against` with a verified full commit ID for direct comparison including local work, even after divergence.
- Use `--range BASE END` for fixed trees (last three commits use `HEAD~3 HEAD`).
- “Review again” uses the original base and scope against current contents, including after archival. Label specific fix checks focused. Clarify missing or ambiguous targets.

Follow [safe inspection](./references/inspection.md). Stop local capture on incomplete inventory, inaccessible directories, nested repositories, spelling or case conflicts, junctions or unsupported paths. External inspection requires a separately verified inventory covering the complete boundary, including nested contents. Never bypass failed validation.

## 2. Arrange fresh, read-only inspection

Assign one independent generalist by default. Honor higher requirements and requested coverage. Elevated adds a relevant specialist. Thorough requires three readers covering correctness and tests, reliability and security, and architecture and integration. Deep adds each requested specialty to Thorough. A person may request unlimited fresh reviews.

Prefer High effort for routine reviews and consider Extra High for consequential ambiguity, disputed severe impact or recurring material failures. Honor explicit choices. Report actual host, model and limits when known. Never automatically change effort, models, roles or budgets.

Use fresh contexts even on repeats. Exclude builders, verifiers and prior readers. Confirm effective read-only isolation, including inherited tools, disabled escalation and working search. Verify a symbol search and access to unchanged files. A profile name alone proves nothing. Use a restricted reader or isolated CLI such as `codex exec -s read-only` or `pi --no-mcp --no-extensions --tools read,grep,find,ls --no-session -p`. Run sequentially on one target or in parallel when authorized. If required access or coverage is missing, report BLOCKED with progress, gap and next step.

Give readers only the pinned target, checkout, applicable instructions, requirements, focus, relevant evidence and assigned brief. Withhold builder conclusions, verifier verdict, peers' work, lessons and prior findings during discovery. A targeted check may identify the issue. Disclose unavoidable exposure.

## 3. Choose one reporting path

**Concise** — Send the [short reader brief](./references/reader-brief.md) and safe inspection instructions. Skip JSON, pass maps and lesson proposals. Preserve independent discovery before checking applicable [project guidance](./references/knowledge.md#read-on-demand) and [lessons](./references/lessons.md). Reconcile prior findings last.

**Structured** — Use the [structured reader](./references/reader.md) per role. Keep raw replies. Save discovery before opening separate guidance and lessons, then reconcile prior findings, fixes and disagreements. Follow the [report protocol](./references/report.md) including validation. Only `ship` can combine comprehensive coverage with a focused repair review.

## 4. Confirm and return

Check actual access, search, coverage, citations and verdict against the original observations. Distinguish consumers from dependencies. Resolve unsupported claims with the reader or report the gap. Recheck the original target with `review_snapshot.py --check TARGET` or compare a fresh capture using the same selectors with the entire saved object. For manual checks follow the report protocol. On drift or incomplete inspection return BLOCKED, preserve earlier findings as historical and require fresh inspection. Never substitute a new target.

Return the scope, base and snapshot with findings and limits. Keep focused results scoped. Leave repairs to an authorized builder.
