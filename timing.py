"""Deterministic demonstration timing, independent of the interface."""
import json
from decimal import Decimal
from itertools import combinations
from math import isfinite
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "data" / "rules.json").read_text(encoding="utf-8"))
REQUIRED = ("Hold housing", "Reach", "Grasp", "Align", "Insert")
HAND_ACTIONS = tuple(zip(("Left", "Right", "Right", "Right", "Right"), REQUIRED))


def seconds(tmu, rules=RULES):
    return float(Decimal(str(tmu)) * Decimal(str(rules["seconds_per_tmu"])))


def reach(distance_cm, rules=RULES):
    if distance_cm is None or not isfinite(distance_cm) or distance_cm < 0:
        raise ValueError("Provide a finite, nonnegative reach distance.")
    key = "above" if distance_cm > rules["reach_threshold_cm"] else "at_or_below"
    rule = rules["reach"][key]
    return {
        "distance_cm": distance_cm, "rule_id": rule["id"], "band": rule["band"],
        "rule_version": rules["version"], "classification": rules["classification"],
        "approved": rules["approved"], "tmu": rule["tmu"], "seconds": seconds(rule["tmu"], rules),
    }


def compare(baseline_cm, candidate_cm):
    baseline, candidate = reach(baseline_cm), reach(candidate_cm)
    delta = candidate["tmu"] - baseline["tmu"]
    return {
        "scope": "Reach element only", "baseline": baseline, "candidate": candidate,
        "delta_tmu": delta, "delta_seconds": seconds(delta),
    }


def assess(motion):
    action = motion["action"]
    conditions = motion["conditions"]
    flags = []
    if action == "Insert" and not conditions.get("force"):
        flags.append("Insertion force condition missing")
    distance = conditions.get("distance_cm")
    if action == "Reach" and distance is None:
        flags.append("Reach distance missing")
    if action != "Reach":
        flags.append(f"Timing rule missing for {action}")
    if motion["status"] != "Confirmed":
        flags.append("Annotation awaits confirmation")
    result = reach(distance) if not flags else None
    return {"status": "Resolved" if result else "Pending", "result": result, "unresolved": flags}


def overlaps(motions):
    return [
        {"motion_ids": [a["id"], b["id"]], "start": max(a["start"], b["start"]),
         "end": min(a["end"], b["end"])}
        for a, b in combinations(motions, 2)
        if a["hand"] != b["hand"] and max(a["start"], b["start"]) < min(a["end"], b["end"])
    ]


def cycle(motions):
    flags = [
        f"Required motion missing: {hand} · {action}"
        for hand, action in HAND_ACTIONS
        if not any(m["hand"] == hand and m["action"] == action for m in motions)
    ]
    for motion in motions:
        flags.extend(f'{motion["id"]} · {flag}' for flag in assess(motion)["unresolved"])
    if overlaps(motions):
        flags.append("Simultaneous-motion rule missing for overlapping hand motions")
    return {"status": "Pending" if flags else "Resolved", "unresolved": flags,
            "result": None if flags else _sum_resolved(motions)}


def _sum_resolved(motions):
    tmu = sum(assess(m)["result"]["tmu"] for m in motions)
    return {"tmu": tmu, "seconds": seconds(tmu)}
