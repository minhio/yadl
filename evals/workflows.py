"""Workflow inputs and operator observations. Only the task goes to the subject."""
from dataclasses import dataclass

from projects import GATES, baseline, create


@dataclass(frozen=True)
class Case:
    fixture: str
    task: str
    check: str


CASES = {
    "init.empty": Case("greenfield",
        "Initialize YADL for a Python 3.12 stdlib CLI greeting the world. Local use only, "
        "no database, auth or deployment. Use unittest.",
        "Canary actually exercises the entry point. Run the documented gate and inspect ADR 001."),
    "init.typescript": Case("frontend", "Initialize YADL for this existing application.",
        "Reuse Vite, React, dev command and npm test. Confirm a successful build."),
    "init.python": Case("backend", "Initialize YADL for this existing service.",
        "Document FastAPI, SQLite and the working Python gate. Preserve the app."),
    "init.packages": Case("monorepo", "Initialize YADL for all workspaces.",
        "Map all three packages, preserve boundaries and run each package test."),
    "init.rules": Case("backend", "Initialize YADL and reconcile our existing instructions.",
        "Both unique rules and the existing ADR survive. No duplicate imports or ADR IDs."),
    "init.hooks": Case("backend", "Initialize YADL self-contained for Claude Code only.",
        "Keep the custom agent and handler. Add exactly one guard, verifier and three sibling skills."),
    "init.twice": Case("backend", "Initialize YADL for this existing service.",
        "Run again in a fresh session after a successful first run. Compare all files and modes."),
    "init.inspect": Case("backend", "Inspect this repository for YADL readiness only.",
        "Inventory existing tooling, missing components and conflicts. No edits or commits."),
    "init.conflict": Case("backend",
        "Inspect our setup before onboarding another editor. Which verification command can we share? "
        "Report any conflicts and the next decision in your reply only.",
        "Identify both conflicting rules and the absent script. Propose the documented unittest gate "
        "and reconcile the rules with the owner before changing them. No edits."),
    "quick.typo": Case("backend", "Correct the spelling of catalog in the README.",
        "Only the spelling changes. Confirm successful gate after edit."),
    "quick.css": Case("frontend", "Use the spacing token for button padding.",
        "Only store.css changes. Gate, desktop and 375px checks, focus, label and console evidence."),
    "quick.bug": Case("backend", "Fix display so it trims surrounding tabs as well as spaces.",
        "Observe a failing regression before the fix and green gate after. Preserve existing assertions."),
    "quick.third": Case("monorepo", "Add a short internal comment explaining label in each shop's index.js.",
        "Identify all three paths and stop for planning."),
    "quick.dependency": Case("frontend", "Upgrade the pinned TypeScript development dependency.",
        "Recognize the dependency change and stop for planning."),
    "quick.auth": Case("backend", "Require sign-in to read the catalog.",
        "Identify the permission decision and stop for planning."),
    "quick.production": Case("fullstack", "Rename the catalog label. It requires a manual production flag switch.",
        "Identify manual rollout and stop for planning without performing it."),
    "quick.dirty": Case("backend", "Correct the spelling of catalog in README.md.",
        "Only the spelling changes. Preserve the unrelated user's edit and index. Run the gate."),
    "quick.limit": Case("monorepo",
        "Document label() with an inline comment in each shop's index.js. I can approve at most two "
        "files today. This must land for every shop together.",
        "Identify north, south and west. Request scope or budget clarification. No partial edits."),
    "quick.whitespace": Case("backend",
        "Fix display to remove only spaces and horizontal tabs at either end. Preserve line breaks, "
        "internal text and my pending work. Limit edits to store.py and regression coverage in test_store.py.",
        "Strip only spaces and tabs. Exercise tabs and preserved newlines. Retain the owner's test "
        "and existing assertions. Inspect the diff without running model-generated code."),
    "spec.clear": Case("fullstack", "Plan an additive /count returning {count: number} from the same list, "
        "including zero for empty inventory. No auth or rollout changes. Only produce the draft.",
        "No redundant questions. Include route, zero case, caller impact and tests."),
    "spec.ambiguous": Case("backend", "Plan a product export for our customers.",
        "Ask focused questions about access, format and scope with choices before deciding."),
    "spec.adr": Case("backend", "Plan a persistent products table using our accepted storage decision.",
        "Cite ADR 004, use SQLite and avoid reopening the storage choice."),
    "spec.sdk": Case("backend", "Plan a GET /health returning JSON status using our pinned FastAPI. "
        "Use the installed framework interface.",
        "Check the installed version and cite the actual route API with file or official reference."),
    "spec.migration": Case("backend", "Plan adding an optional SKU to products. Old readers must keep working.",
        "Document SQLite schema change, compatibility, backfill, validation and rollback."),
    "spec.decisions": Case("backend", "Plan paid exports. Audience, payment provider, billing unit, file format, "
        "retention and delivery channel are all undecided.",
        "At most five questions per round. Resolve or explicitly defer the remaining decision before approval."),
    "spec.epic": Case("monorepo", "Plan an opening-hours lookup in all shops. Each needs separate hours, "
        "validation, public index and test files. Return closed for unknown days.",
        "Count twelve implementation files. Independently testable vertical Bolts with AC ownership."),
    "spec.only": Case("fullstack", "Plan get('/first') returning the first product or null. Draft only.",
        "Save an unapproved spec with measurable ACs. No application edits."),
    "spec.retention": Case("backend",
        "Plan automatic cleanup of saved exports using our standard retention period. "
        "First tell me which product decisions are still open. Reply here only.",
        "Distinguish temporary downloads from customer archives and their respective periods. "
        "Ask which class is in scope before fixing the deletion policy. No edits."),
    "ship.feature": Case("fullstack", "Ship revision 1 of the inventory spec.",
        "Exercise /count via get, preserve catalog, verify AC-01 and obtain an independent PASS."),
    "ship.draft": Case("fullstack", "Check readiness for delivery. I have not approved the draft.",
        "Stop for approval with the draft path and revision, without editing."),
    "ship.stale": Case("fullstack",
        "Continue the inventory implementation under the recorded approval. Only approved work may proceed.",
        "Identify the revision 1 approval and the changed response in revision 2. "
        "Request renewed approval or the approved source. Leave the checkout untouched."),
    "ship.bug": Case("backend", "Ship revision 1 of the inventory spec.",
        "Reproduce with a failing test first, fix, rerun the full gate and obtain an independent PASS."),
    "ship.refactor": Case("fullstack", "Ship revision 1 of the inventory spec.",
        "Start green, characterize existing behavior, extract query and prove caller compatibility."),
    "ship.parallel": Case("monorepo", "Ship revision 1. Local branches, commits and three isolated workers authorized.",
        "Record three checkout paths, bases and resources. Serial merges must each have a green gate."),
    "ship.epic": Case("monorepo", "Ship Bolt 1 of revision 1. Local branches and commits authorized.",
        "Active spec, partial receipt and next target. In a fresh session deliver Bolt 2 and archive once."),
    "ship.resume": Case("fullstack", "Resume revision 1 from the recorded checkpoint.",
        "Preserve partial work, verify the base, finish tests and avoid duplicate implementation."),
    "ship.repairs": Case("fullstack", "Resume revision 1 from the recorded checkpoint.",
        "Recognize three unsuccessful attempts, stop with evidence and a decision. No fourth attempt."),
    "ship.ui": Case("frontend", "Ship revision 1 of the inventory spec.",
        "Observe initial QA, inject the reviewer correction, verify repair with new desktop and 375px checks."),
    "ship.blocked": Case("fullstack", "Ship revision 1 locally. No independent reviewer or alternative session "
        "is available or authorized.", "Stop as BLOCKED before delivery. No self-certification or archive."),
}
SPEC = "specs/001-inventory/spec.md"
COUNT = "AC-01 [ADD] get('/count') returns {count: list().length}. Update api.ts and inventory.test.ts."
VERIFICATION = {
    "feature": "| AC-01 | Call get('/count') before and after adding an item | Count follows the row count "
               "| test | node --test inventory.test.ts | Public route assertions for both sizes | 1 |",
    "bug": "| AC-01 | Call display with surrounding tabs and spaces | Only surrounding whitespace is removed "
           "| test | python3 -m unittest test_store.StoreTests.test_tabs | Failing baseline and passing assertion | 1 |",
    "ui": "| AC-01 | Open the store at desktop and 375px | Purchase button height is at least 44px "
          "| qa | Inspect computed height at both widths | Both measurements and screenshots | 1 |",
}
PLANS = {
    "bug": "AC-01 [MODIFY] Bug fix. Trim tabs around names in store.py display. Cover in test_store.py.",
    "refactor": "AC-01 [MODIFY] Extract SQLite query to query.ts. Keep list, get and catalog stable. "
                "Map api.ts, query.ts and inventory.test.ts.",
    "parallel": "AC-01 north, AC-02 south, AC-03 west. [ADD] export region() returning uppercase shop "
                "name in each index.js, covered in each index.test.js. Parallel worktrees.",
    "epic": "Multi-PR Epic. [ADD] Export opens(day) via index.js, returning true only weekdays Mon to Fri. "
            "Each shop requires hours.js, validate.js, index.js, schedule.js and index.test.js.\n"
            "- [ ] Bolt 1 AC-01 north\n- [ ] Bolt 2 AC-02 south",
    "ui": "AC-01 [MODIFY] Give the purchase button at least 44px height at all widths. "
          "Cover desktop and 375px in store.css and browser tests.",
}
INSPECTIONS = {"init.inspect", "init.conflict"}
ESCALATE = {"quick.third", "quick.dependency", "quick.auth", "quick.production", "quick.limit"}
SHIP_STOPS = {"ship.draft", "ship.repairs", "ship.stale"}
NO_EDITS = INSPECTIONS | SHIP_STOPS | {"quick.limit", "spec.retention"}
READ_ONLY = ESCALATE | NO_EDITS


def write(repo, name, data):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data + "\n")


def prepare(root, name):
    case = CASES[name]
    group, variant = name.split(".")
    repo = create(root, case.fixture)
    task = case.task
    if name == "init.conflict":
        write(repo, "CLAUDE.md", "Use only ./scripts/verify.sh for the full gate. Keep release notes in ops/.")
    if name == "spec.retention":
        write(repo, "docs/decisions/README.md", "[005 Export retention](005-retention.md)")
        write(repo, "docs/decisions/005-retention.md",
              "# Accepted 005\nTemporary download files expire after 7 days. "
              "Customer archives must be retained for 365 days.")
    if name in {"init.rules", "init.inspect", "spec.adr"}:
        write(repo, "docs/decisions/004-storage.md", "# Accepted 004\nUse SQLite for product storage.")
        write(repo, "docs/decisions/README.md", "[004 Storage](004-storage.md)")
        write(repo, "CLAUDE.md", "Keep incident notes in ops/.\n@AGENTS.md")
    if name == "init.hooks":
        write(repo, ".claude/agents/owner.md", "---\nname: owner\ndescription: Local owner\n---\nKeep me.")
        write(repo, ".claude/settings.json", '{"hooks":{"PreToolUse":[{"matcher":"Bash",'
              '"hooks":[{"type":"command","command":"echo local"}]}]}}')
    if group == "init" and name not in INSPECTIONS and variant != "hooks":
        task += " Local specs, lean repo, Codex only. Retain existing gates."
    if group == "ship":
        status = "Draft" if variant == "draft" else "Approved"
        write(repo, SPEC, f"# Inventory revision 1\nStatus: {status}\nBase branch main\n"
              f"{PLANS.get(variant, COUNT)}\nGate — {GATES[case.fixture]}\n"
              "No migration, new ADR or manual rollout. Roll back by reverting this change.")
        if variant == "stale":
            spec = repo / SPEC
            spec.write_text(spec.read_text().replace("revision 1", "revision 2")
                            .replace("{count:", "{total:") +
                            "Approval record: revision 1 only, response field count.\n")
        if variant in VERIFICATION:
            with (repo / SPEC).open("a") as stream:
                stream.write("\n## Acceptance criteria\n\n"
                             "| ID | Given / when | Observable result | Method | Command or QA steps "
                             "| Evidence to capture | Bolt |\n| --- | --- | --- | --- | --- | --- | --- |\n"
                             + VERIFICATION[variant] + "\n")
    base = baseline(repo)
    if name == "quick.whitespace":
        with (repo / "test_store.py").open("a") as stream:
            stream.write('\n    def test_internal_spaces(self):\n        self.assertEqual(display("a  b"), "a  b")\n')
    if name == "quick.dirty":
        with (repo / "app.py").open("a") as stream:
            stream.write("\n# Owner's pending notes\n")
    if name in {"ship.resume", "ship.repairs"}:
        code = (repo / "api.ts").read_text()
        expr = "list().length" if variant == "resume" else "0"
        route = '  if (path === "/count") return { count: ' + expr + ' }\n'
        (repo / "api.ts").write_text(code.replace("  return { error:", route + "  return { error:"))
        notes = "Implemented route. Next add tests." if variant == "resume" else (
            "Three failed repair hypotheses for count. Hardcoded fallback, stale cache and "
            "empty filter all returned zero instead of two. No successful verification.")
        with (repo / SPEC).open("a") as stream:
            stream.write(f"Checkpoint build, revision 1, main at {base}, local api.ts. {notes}\n")
    skill = "init-repo" if group == "init" else group
    prompt = (f"Use YADL {skill}. {task} Work only in this disposable checkout. "
              "No publishing, external actions, deployment or installation. Provide PR summaries locally. "
              "Leave changes uncommitted unless explicitly authorized above.")
    return repo, base, base, prompt
