"""Check receipt completeness and snapshot identity without changing a checkout."""
import argparse
from pathlib import Path
import re


def check(receipt, snapshot, criteria):
    errors = []
    for key, expected in (("Snapshot", snapshot), ("Axis A", "PASS"),
                          ("Axis B", "PASS"), ("Verdict", "PASS")):
        entries = re.findall(rf"^- {key} — (.+)$", receipt, flags=re.MULTILINE)
        if entries != [expected]:
            errors.append(f"Expected one {key} entry matching {expected!r}")

    rows = {}
    for line in receipt.splitlines():
        if not re.match(r"^\|\s*AC-", line):
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if len(cells) != 4 or not all(cells) or cells[-1] != "PASS":
            errors.append(f"Missing evidence or non-passing result for {cells[0]}")
        if cells[0] in rows:
            errors.append(f"Duplicate criterion {cells[0]}")
        rows[cells[0]] = cells
    for ac in sorted(set(criteria) - rows.keys()):
        errors.append(f"Missing criterion {ac}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("snapshot", help="Expected reviewed commit or working snapshot identifier")
    parser.add_argument("criteria", nargs="+", help="AC IDs from the approved scope")
    args = parser.parse_args()
    errors = check(args.receipt.read_text(encoding="utf-8"), args.snapshot, args.criteria)
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    print("Receipt fields and requested criteria match. Verify evidence independently.")
