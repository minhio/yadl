"""Check risk-based coverage against the original cycle and cumulative repairs."""
import json
import re

from check_review import LEVELS, MODES, POLICY, cited, consolidate, details, require, team, text
from review_snapshot import inventory_digest


def review_floors(narrative):
    """Read explicit levels only. An older narrative may omit either field."""
    floors = {}
    for name in ("minimum", "follow-up"):
        label = f"Review {name}:"
        pattern = rf"^(?:{label}|- {label}|\*\*{label}\*\*)(.*)$"
        for value in re.findall(pattern, narrative, re.M | re.I):
            match = re.fullmatch(r"([a-z]+)(?:[ \t]+\(([^()]*)\))?", value.strip().lower())
            require(match and match[1] in MODES and (match[2] is None or match[2].strip()),
                    f"Invalid review {name}: expected a depth with an optional parenthesized reason")
            if name not in floors or MODES.index(match[1]) > MODES.index(floors[name]):
                floors[name] = match[1]
    return floors


def check_policy(spec, policy):
    require(policy.get("version") == POLICY, "Missing or unknown shipping policy")
    details(policy, ["source"])
    require(policy["minimum"] in MODES and policy["repeat"] in MODES, "Invalid depth")
    for floor, experts in ((policy["minimum"], policy["experts"]),
                           (policy["repeat"], policy.get("repeat_experts", []))):
        require(isinstance(experts, list) and all(map(text, experts)), "Invalid expert list")
        if floor in ("deep", "elevated"):
            team(floor, experts)
        require(all(role.casefold() != "generalist" for role in experts), "Invalid expert")
    floors = review_floors(spec)
    for name, key in (("minimum", "minimum"), ("follow-up", "repeat")):
        if name in floors:
            require(MODES.index(policy[key]) >= MODES.index(floors[name]),
                    f"Review below approved depth: {name} requires {floors[name]}")


def check_team(policy, report, follow_up):
    mode = report["mode"]
    focus = report["focus"]
    require(focus in ("full", "repair"), "Invalid shipping focus")
    floor = policy["repeat" if focus == "repair" else "minimum"]
    if follow_up and MODES.index(policy["repeat"]) > MODES.index(floor):
        floor = policy["repeat"]
    risk = report["risk"]
    details(report, ["rationale"])
    require(risk in MODES and MODES.index(mode) >= max(MODES.index(floor), MODES.index(risk)),
            "Insufficient review depth")
    extras = report.get("extra", [])
    if risk in ("deep", "elevated"):
        details(report, ["expert"])
        roles = extras if risk == "deep" else team(mode, extras)
        require(report["expert"] in roles and report["expert"].casefold() != "generalist",
                "Missing risk specialist")
    required = set(policy["experts"]) if focus == "full" else set()
    if follow_up:
        required.update(policy.get("repeat_experts", []))
    require(required.issubset(team(mode, extras)), "Missing required expert")


def changed_paths(before, after):
    require(before["layers"] == after["layers"], "HEAD or index changed, review in full")
    a, b = before["paths"], after["paths"]
    return {path for path in a.keys() | b.keys() if a.get(path) != b.get(path)}


def check_repair_evidence(repair):
    """Check the report itself. Coverage also compares it with the actual history."""
    details(repair, ["anchor"])
    require(repair["bounded"] is True and repair["scope_changed"] is False
            and repair["drift"] is False, "Renew comprehensive review")
    ids = repair["ids"]
    require(isinstance(ids, list) and ids and all(map(text, ids)) and len(set(ids)) == len(ids),
            "Missing or repeated cumulative repair IDs")
    for key in ("unchanged", "callers", "behavior", "tests", "regressions"):
        cited(repair[key])
    paths = repair["paths"]
    require(isinstance(paths, dict) and paths, "Missing cumulative repair paths")
    for observation in paths.values():
        cited(observation)


class Coverage:
    """Recheck prior reports rather than trusting a cached 'covered' flag."""

    def __init__(self, state, scope):
        self.state = state
        self.scope = scope
        self.anchor = None
        self.repairs = set()
        self.paths = set()
        self.follow_up = False

    def check(self, inspection):
        state = self.state
        target, report = inspection["target"], inspection["report"]
        require(inspection["policy"] == state["policy"] and inspection["cycle"] == state["cycle"],
                "Changed review policy or cycle")
        require(target["kind"] == "local" and target["base"] == state["base"],
                "Wrong comparison base")
        summary = consolidate(target, report)
        for reader in report["readers"]:
            require(json.dumps(reader.get("scope"), sort_keys=True) == json.dumps(self.scope, sort_keys=True),
                    "Reader scope differs from the requested verification scope")
        check_team(state["policy"], report, self.follow_up)
        self.follow_up = True
        inventory = inspection["inventory"]
        require(text(inventory["layers"]) and isinstance(inventory["paths"], dict)
                and inventory_digest(inventory) == target["inventory_sha256"],
                "Missing or changed review inventory")
        if report["focus"] == "full":
            require("repair" not in report, "Unexpected repair scope")
            self.anchor = inspection
            self.repairs.clear()
            self.paths.clear()
        else:
            self.check_repair(inspection)
        return summary

    def check_repair(self, inspection):
        require(self.anchor and self.repairs, "Repair requires earlier comprehensive review and repairs")
        anchor = self.anchor
        repair = inspection["report"]["repair"]
        require(repair["anchor"] == anchor["target"]["snapshot"], "Wrong full review")
        check_repair_evidence(repair)
        require(set(repair["ids"]) == self.repairs, "Missing cumulative repair IDs")
        delta = changed_paths(anchor["inventory"], inspection["inventory"])
        self.paths.update(delta)
        require(repair["paths"].keys() == self.paths, "Unaccounted cumulative repair paths")

    def replay(self, event):
        inspection = event["inspection"]
        summary = self.check(inspection)
        require(event["snapshot"] == summary["target"]["snapshot"]
                and event["readers"] == summary["readers"]
                and event["findings"] == ratings(summary), "Inconsistent historical review")
        if event["kind"] == "superseded" or event.get("outcome") != "repair":
            self.anchor = None
        else:
            self.repairs.update(event["accepted"])


def ratings(summary):
    return {key: min(item["severity"] for item in group)
            for key, group in summary["findings"].items()}


def assess(row, reported, established, selected):
    """Keep reported risk independent from the builder's decision to act."""
    level, action = row["assessed"], row["action"]
    require(level in LEVELS and row["confidence"] in ("confirmed", "likely", "uncertain"),
            "Missing severity assessment or confidence")
    if action == "escalated":
        return level
    require(row.get("material_dispute", False) is False, "Escalate disputed material risk")
    if established is not None:
        require(action in ("resolved", "accepted"), "Pending repair needs independent confirmation")
    # The owner's selection survives confirmation and intervening repairs.
    # A disproved recurrence can still be rejected with cited counterevidence.
    if selected:
        require(action != "deferred", "Cannot defer a recurring selection")
    if action == "resolved":
        # A finding first carried from a superseded team can be fixed by the
        # owner before acceptance. In that case only the report is on record.
        prior = established if established is not None else reported
        require(level == prior, "Resolution must preserve the pre-fix severity")
        # A superseded team can raise a separate, more serious consequence.
        # Keep the accepted level and require evidence against the new claim.
        if level > reported:
            cited(row["counterevidence"])
            require(row.get("material_dispute") is False, "Clarify the superseded risk")
    if action in ("resolved", "rejected"):
        require(row["confidence"] == "confirmed", "Unresolved evidence")
        return level
    downgraded = level > reported
    if downgraded:
        cited(row["counterevidence"])
    if reported <= "P1" and downgraded:
        require(reported == "P1" and level == "P2" and action == "accepted"
                and row.get("material_dispute") is False, "Escalate disputed material risk")
    if level <= "P1":
        require(action == "accepted", "Cannot defer material risk")
    if action == "accepted":
        # Intake selections outlive a confirming team. Every selected ID is
        # already attempted, so dispositions still requires a fresh retry grant.
        selected_retry = selected and level == reported
        require((level <= "P2" or selected_retry) and row["confidence"] == "confirmed",
                "Automatic repairs require confirmed material harm")
    if action == "deferred":
        details(row, ["location", "impact", "revisit"])
        require(not row["location"].startswith(("/", "~", "\\")) and
                not re.match(r"^[A-Za-z]:", row["location"]), "Use project-relative locations")
        require(row["material_dispute"] is False, "Escalate disputed material risk")
        if min(level, reported) == "P2":
            details(row, ["mitigation"])
    if level == "P2" or (downgraded and reported == "P2"):
        details(row, ["tradeoff"])
    return level
