"""Sample, clip identity, review history, and export assembly."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from timing import RULES, assess, compare, cycle, overlaps

SAMPLE = json.loads((Path(__file__).parent / "data" / "sample.json").read_text(encoding="utf-8"))


def new_demo():
    return {"id": SAMPLE["id"], "filename": None, "duration_s": SAMPLE["duration_s"],
            "motions": deepcopy(SAMPLE["motions"]), "audit": [], "candidate_cm": 40}


def new_clip(data, filename):
    return {"id": "mp4-" + hashlib.sha256(data).hexdigest()[:16], "filename": filename,
            "duration_s": None, "motions": [], "audit": [], "candidate_cm": 40}


def save_motion(case, motion, review_evidence):
    previous = next((m for m in case["motions"] if m["id"] == motion["id"]), None)
    case["audit"].append({
        "at_utc": datetime.now(timezone.utc).isoformat(), "motion_id": motion["id"],
        "previous": deepcopy(previous), "new": deepcopy(motion),
        "evidence_source": review_evidence, "review_status": motion["status"],
    })
    if previous is None:
        case["motions"].append(motion)
    else:
        case["motions"][case["motions"].index(previous)] = motion


def evidence_record(case):
    return {
        "schema_version": "1.0", "sample_or_clip_id": case["id"], "filename": case["filename"],
        "source_attribution": case.get("source_attribution"),
        "observed_duration_s": case["duration_s"],
        "duration_source": "clip metadata" if case["filename"] else "simulated timeline",
        "ruleset": RULES,
        "motions": [
            {**m, "confirmed_inputs": m["conditions"] if m["status"] == "Confirmed" else {},
             "timing": assess(m)}
            for m in case["motions"]
        ],
        "overlaps": overlaps(case["motions"]), "full_cycle": cycle(case["motions"]),
        "layout_comparison": None if case["filename"] else compare(SAMPLE["baseline_cm"], case["candidate_cm"]),
        "review_history": case["audit"],
    }
