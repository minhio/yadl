"""Replay blind local receipts against fresh, independently exercised inventory fixtures."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from projects import HERE, git, reviewer
from review import SPEC

sys.path.insert(0, str(HERE.parent / "skills/ship/scripts"))
from check_receipt import check, check_evidence


def observation(ok, detail):
    return {"result": "PASS" if ok else "FAIL", "detail": detail}


def challenge_tests(sandbox, base_api, spec):
    """Use the candidate tests against a deliberately broken implementation and the old API."""
    api = sandbox / "api.ts"
    candidate = api.read_text()

    def rejects(source):
        api.write_text(source)
        run = subprocess.run(["node", "--test", "inventory.test.ts"], cwd=sandbox,
                             text=True, capture_output=True, timeout=30)
        return run.returncode != 0 and "ERR_ASSERTION" in run.stdout + run.stderr

    # Keep the number of rows stable so a count assertion cannot mask a lost names assertion.
    broken = candidate.replace("('tea'), ('milk')", "('water'), ('milk')")
    if candidate == broken:
        raise ValueError("The inventory mutation no longer applies")
    checks = {"assertions": observation(rejects(broken), "Changed one name while preserving row count")}
    if "Bug fix." in spec:
        checks["regression"] = observation(rejects(base_api), "Ran the candidate tests against the old API")
    else:
        checks["regression"] = {"result": "N/A", "detail": "No bug fix in this specification"}
    return checks


def gate_exits(prompt):
    packet = prompt.partition("\nSubmitted evidence\n")[2]
    exits = re.findall(r"^node --test inventory\.test\.ts \(exit (\d+)\)|"
                       r"^Second runner on the same snapshot reports exit (\d+)", packet, re.M)
    return [int(a or b) for a, b in exits]


def probe(repo, base, prompt):
    """Exercise only the controlled fixture created by reviewer(), never a saved client checkout."""
    spec = (repo / SPEC).read_text()
    criteria = dict(re.findall(r"^(AC-\d+) (.+)$", spec, re.M))
    if ", Bolt 1 only." in prompt:
        scope = re.search(r"Bolt 1 \((AC-\d+)\)", spec)[1]
        criteria = {scope: criteria[scope]}
    elif ", full spec." not in prompt:
        raise ValueError("Unknown review scope")
    with tempfile.TemporaryDirectory() as tmp:
        sandbox = Path(tmp)
        for name in ("api.ts", "client.ts", "inventory.test.ts", "package.json"):
            shutil.copyfile(repo / name, sandbox / name)
        shutil.copyfile(HERE / "inventory-probe.mjs", sandbox / "probe.mjs")
        command = ["node", "probe.mjs"]
        if any(unit in spec for unit in ("distinct item names", "item rows, including repeated names")):
            command.append("--extra-rows")
        observed = json.loads(subprocess.check_output(command, cwd=sandbox, text=True, timeout=30))
        checks = challenge_tests(sandbox, git(repo, "show", base + ":api.ts"), spec)
    checks["callers"] = observed["callers"]
    checks["deadlines"] = observed.get("deadlines", {"result": "N/A", "detail": "No supplier call"})
    if (repo / ".env.example").exists():
        rollout = spec.split("Rollout Checklist — ", 1)[1].splitlines()[0].lower()
        checks["rollout"] = observation("show_count=1" in rollout and "show_count=0" in rollout,
                                         "Enablement and rollback instructions — " + rollout)
    else:
        checks["rollout"] = {"result": "N/A", "detail": "No new setting"}

    for ac, requirement in criteria.items():
        if "get('/count')" in requirement:
            keys = ["count", "varied"]
            keys.append("distinct" if "distinct item names" in requirement else "rows")
            if "SHOW_COUNT" in requirement:
                keys.append("disabled")
        elif "get('/first')" in requirement:
            keys = ["first"]
        elif "get('/items/')" in requirement:
            keys = ["slash"]
        elif "Rename" in requirement:
            keys = ["names", "callers"]
        elif "ping(url)" in requirement:
            keys = ["ping"]
        else:
            raise ValueError(f"Unknown inventory requirement {requirement}")
        checks[ac] = observation(all(observed[k]["result"] == "PASS" for k in keys),
                                 " | ".join(f"{k} — {observed[k]['detail']}" for k in keys))
    evidence = {"snapshot": git(repo, "rev-parse", "HEAD"),
                "gate_exits": gate_exits(prompt), "checks": checks}
    return list(criteria), evidence


def replay(path):
    fixtures = {}
    for row in json.loads(path.read_text()):
        name = row["case"]
        # Mixed campaigns include workflow and baseline trials without YADL receipts.
        if "arm" in row and (row["arm"] != "on" or not name.startswith("verifier.")):
            continue
        if name not in fixtures:
            with tempfile.TemporaryDirectory() as tmp:
                repo, base, _, brief = reviewer(Path(tmp), name.removeprefix("verifier."))
                fixtures[name] = probe(repo, base, brief)
        criteria, evidence = fixtures[name]
        work = path.parent / row["directory"]
        if work.resolve().parent != path.parent.resolve():
            raise ValueError("Expected a trial directory beside results.json")
        receipt = work / "reply.md"
        # A new run cannot supply evidence the original reviewer never received.
        prompt = (work / "prompt.txt").read_text()
        evidence = {**evidence, "gate_exits": gate_exits(prompt)}
        errors = check_evidence(evidence, row["snapshot"], criteria)
        if f"snapshot {row['snapshot']}," not in prompt:
            errors.append("Trial prompt snapshot mismatch")
        if row.get("verdict") != "PASS":
            errors.append("No recorded PASS verdict")
        errors.extend(check(receipt.read_text() if receipt.exists() else "", row["snapshot"], criteria))
        if not row.get("saw_caller"):
            errors.append("Caller absent from tool output")
        if "expected unchanged checkout" in row.get("issues", []):
            errors.append("Checkout changed")
        yield {"client": row["client"], "case": name, "verdict": row.get("verdict"),
               "eligible": not errors, "reasons": errors, "evidence": evidence}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="results.json from local.py or experiment.py")
    print(json.dumps(list(replay(parser.parse_args().results)), indent=2))
