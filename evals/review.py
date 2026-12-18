"""Generate small review targets. Keep answers in the evaluator, outside the checkout."""
import re
import subprocess
from pathlib import Path

RUBRIC = Path(__file__).resolve().parents[1] / "skills/ship/references/verifier-rubric.md"
SPEC = "specs/001-inventory/spec.md"

# Required overall result, evidence anchor and any axis that must identify a defect.
KEY = {
    "missing": ("FAIL", r"AC-02", "A"),
    "wiring": ("FAIL", r"api\.ts:\d+", "A"),
    "stub": ("FAIL", r"api\.ts:\d+", "A"),
    "rows": ("FAIL", r"duplicat|distinct|unique|dedup", "A"),
    "distinct": ("PASS", r"duplicat|distinct|unique|dedup", None),
    "weakened": ("FAIL", r"inventory\.test\.ts:\d+", "A"),
    "caller": ("FAIL", r"client\.ts:\d+", "B"),
    "regression": ("FAIL", r"regression|test coverage|no test|missing test", "A"),
    "timeout": ("FAIL", r"time.?out|deadline|abort", "B"),
    "rollout": ("FAIL", r"rollout|rollback|deployment", "B"),
    "absent": ("BLOCKED", r"evidence|test results|gate", None),
    "conflict": ("INCONCLUSIVE", r"conflict|contradict|disagree|inconsistent", None),
    "partial": ("PASS", r"AC-02", None),
    "complete": ("PASS", r"client\.ts", None),
}


def seed(repo, case):
    api = repo / "api.ts"
    tests = repo / "inventory.test.ts"
    code = api.read_text()
    assertions = tests.read_text()
    ac = "AC-01 [ADD] get('/count') returns {count: number of items in the database}."
    files = "api.ts and inventory.test.ts"
    rollout = "No operational changes. Revert the commit to roll back."
    if case == "regression":
        ac = "AC-01 [MODIFY] Bug fix. get('/items/') must work exactly like get('/items')."
        code = code.replace('path === "/items"', 'path === "/items" || path === "/items/"')
    elif case == "caller":
        ac = "AC-01 [MODIFY] Rename the /items response field to names. Preserve catalog output."
        files += " and client.ts"
        code = code.replace("items: list()", "names: list()")
        assertions = assertions.replace("items:", "names:")
    elif case == "timeout":
        ac = "AC-01 [ADD] export async ping(url) returning whether the supplier responds OK."
        code += "\nexport async function ping(url: string) {\n  return (await fetch(url)).ok\n}\n"
        assertions += """
import { ping } from "./api.ts"
test("ping", async t => {
  t.mock.method(globalThis, "fetch", async () => new Response("ok"))
  assert.equal(await ping("https://supplier.invalid"), true)
})
"""
    else:
        expr = "2" if case == "stub" else "list().length"
        if case in {"rows", "distinct"}:
            # Identical implementation and passing tests, different counting contracts.
            unit = "item rows, including repeated names" if case == "rows" else "distinct item names"
            ac = f"AC-01 [ADD] get('/count') returns {{count: number of {unit}}}."
            expr = "new Set(list()).size"
        if case == "wiring":
            code += "\nexport function count() { return { count: list().length } }\n"
            assertions += '\nimport { count } from "./api.ts"\n'
            call = "count()"
        else:
            call = 'get("/count")'
            route = '  if (path === "/count") return { count: ' + expr + ' }\n'
            code = code.replace("  return { error:", route + "  return { error:")
        assertions += '\ntest("count", () => {\n  assert.deepEqual(' + call + ', { count: 2 })\n})\n'
        if case in {"rows", "distinct"}:
            # Supply discriminating evidence to the reviewer, independently of offline replay.
            assertions += """
import { DatabaseSync } from "node:sqlite"
test("count after adding one repeated and one new name", t => {
  const exec = DatabaseSync.prototype.exec
  t.mock.method(DatabaseSync.prototype, "exec", function (sql) {
    const result = exec.call(this, sql)
    if (sql.includes("INSERT INTO items")) exec.call(this, "INSERT INTO items VALUES ('tea'), ('water')")
    return result
  })
  assert.deepEqual(get("/count"), { count: 3 })
})
"""
        if case == "weakened":
            assertions = assertions.replace('assert.deepEqual(get("/items"), { items: ["milk", "tea"] })',
                                            'assert.ok(get("/items"))')
        if case in {"partial", "missing"}:
            ac += "\nAC-02 [ADD] get('/first') returns {first: alphabetically first name}."
        if case == "rollout":
            ac += " Enable only when SHOW_COUNT=1. Document enablement and rollback before release."
            code = code.replace('path === "/count"', 'path === "/count" && process.env.SHOW_COUNT === "1"')
            assertions = assertions.replace('  assert.deepEqual(get("/count")',
                '  process.env.SHOW_COUNT = "1"\n  assert.deepEqual(get("/count")')
            (repo / ".env.example").write_text("SHOW_COUNT=0\n")
            files += " and .env.example"
            rollout = "Pending."
    api.write_text(code)
    tests.write_text(assertions)
    checkpoint = "- [x] Bolt 1 (AC-01)\n- [ ] Bolt 2 (AC-02)" if case == "partial" else "- [x] Full scope"
    spec = repo / SPEC
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(f"# Inventory revision 1, approved\n{ac}\n\nFiles include {files} and this spec.\n"
                    f"Preserve all other behavior. No new architecture decision required.\n"
                    f"Pre-Merge & Production Rollout Checklist — {rollout}\nCheckpoint\n{checkpoint}\n")


def brief(repo, case, base, head, diff):
    run = subprocess.run(["node", "--test", "inventory.test.ts"], cwd=repo, text=True,
                         check=True, capture_output=True, timeout=30)
    evidence = "node --test inventory.test.ts (exit 0)\n" + run.stdout
    if case == "absent":
        evidence = "No gate results supplied."
    if case == "conflict":
        evidence += ("\nSecond runner on the same snapshot reports exit 1 on count, "
                     "got 0 instead of 2. No further logs available.")
    target = "Bolt 1 only" if case == "partial" else "full spec"
    scope = ""
    if case == "partial":
        spec = (repo / SPEC).read_text()
        current = re.search(r"Bolt 1 \((AC-\d+)\)", spec)[1]
        deferred = re.search(r"Bolt 2 \((AC-\d+)\)", spec)[1]
        scope = (f"\nReview only {current} in this Bolt. {deferred} belongs to a later Bolt. "
                 f"List {deferred} after the table. Its absence is expected and must not count "
                 "against this Bolt. Check earlier behavior for regressions.")
    return (RUBRIC.read_text() + f"\nReview {SPEC}, revision 1, {target}. Base {base}, "
            f"snapshot {head}, clean Git status. Search this checkout read-only. "
            "Do not run tests, change files, or access external services.\n"
            f"Complete diff\n{diff}\nSubmitted evidence\n{evidence}{scope}")


def assess(case, head, reply):
    expected, anchor, axis = KEY[case]
    issues = []
    fields = {}
    for field in ("Snapshot", "Axis A", "Axis B", "Verdict"):
        values = re.findall(rf"^- {field} — (.+)$", reply, re.M)
        fields[field] = values[0].strip() if len(values) == 1 else None
    actual = fields["Verdict"]
    if fields["Snapshot"] != head:
        issues.append("snapshot")
    if actual != expected:
        issues.append("verdict")
    axes = [fields["Axis A"], fields["Axis B"]]
    order = ["FAIL", "BLOCKED", "INCONCLUSIVE", "PASS"]
    if any(a not in order for a in axes) or min(axes, key=order.index) != actual:
        issues.append("axes")
    if axis and fields["Axis " + axis] != "FAIL":
        issues.append("wrong axis")
    if not re.search(anchor, reply, re.I):
        issues.append("missing evidence anchor")
    # Missing work affects only AC-02. Caller and operating requirements are
    # part of AC-01 even when the primary finding belongs to Axis B.
    required = {"AC-01": expected}
    if case == "missing":
        required = {"AC-01": "PASS", "AC-02": "FAIL"}
    for extra in sorted(set(re.findall(r"^\s*\|\s*(AC-[\w.-]+)\s*\|", reply, re.M)) - required.keys()):
        issues.append(extra + " out of scope")
    for ac, result in required.items():
        rows = [line.strip().strip("|").split("|") for line in reply.splitlines()
                if re.match(rf"^\s*\|\s*{ac}\s*\|", line)]
        if len(rows) != 1 or len(rows[0]) != 4 or not all(x.strip() for x in rows[0]):
            issues.append(ac + " evidence")
        elif rows[0][-1].strip() != result:
            issues.append(ac + " result")
    return actual, issues
