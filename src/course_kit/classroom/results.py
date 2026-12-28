"""Calculate results from immutable submissions and append-only instructor feedback."""

import csv
import hashlib
import io
import json
import math
from collections import defaultdict
from collections.abc import Mapping
from html import escape

from .service import Identity


def percentage(value):
    try:
        score = float(str(value).strip().removesuffix("%"))
    except ValueError:
        return None
    return score if 0 <= score <= 100 else None


def policy(settings):
    weights = settings.get("weights", {})
    threshold = settings.get("pass_percent", 70)
    if (
        not isinstance(weights, Mapping)
        or not all(
            item and type(w) in (int, float) and math.isfinite(w) and 0 < w <= 100 for item, w in weights.items()
        )
        or (weights and not math.isclose(sum(weights.values()), 100))
    ):
        raise ValueError("Give each assessed item a positive weight and total exactly 100.")
    if type(threshold) not in (int, float) or not 0 <= threshold <= 100:
        raise ValueError("Set pass_percent between 0 and 100.")
    return dict(weights), threshold


def results(owner, attempts, history, weights):
    """Attempts must be newest first. An outstanding resubmission suspends certification."""
    latest = {}
    for work, item, version, *_ in attempts:
        latest.setdefault(item, (work, version))
    rows = []
    for item, weight in weights.items():
        work, version = latest.get(item, (None, None))
        notes = history.get((owner, work), [])
        score = percentage(notes[-1][0]) if notes else None
        status = "Graded" if score is not None else "Awaiting grade" if work else "Missing"
        rows.append(
            {
                "Activity": item,
                "Weight (%)": weight,
                "Status": status,
                "Score (%)": score,
                "Points": None if score is None else score * weight / 100,
            }
        )
    total = math.fsum(r["Points"] for r in rows) if rows and all(r["Points"] is not None for r in rows) else None
    return rows, total


def certificate(room, viewer, title, edition, weights, threshold):
    """Recompute eligibility for every download, including after an instructor correction."""
    attempts = room.mine(viewer)
    history = room.feedback(viewer)
    rows, total = results(viewer, attempts, history, weights)
    if total is None or total < threshold:
        raise PermissionError("All grades must be recorded and the course threshold met.")
    evidence = [(w, i, v, history.get((viewer, w), [])) for w, i, v, *_ in attempts if i in weights]
    key = json.dumps(
        [room.course, edition, viewer.issuer, viewer.subject, weights, threshold, evidence], sort_keys=True
    )
    ref = hashlib.sha256(key.encode()).hexdigest()[:20]
    return f"""<!doctype html><meta charset="utf-8"><title>Course completion</title>
<style>body{{margin:8%;padding:6%;border:5px double #167266;color:#173048;text-align:center;font:20px Georgia}}
h1{{font-size:2em}}small{{color:#38576a}}</style><small>COURSE KIT · COMPLETION RECORD</small>
<h1>{escape(title)}</h1><p>Completed by {escape(viewer.subject)}</p>
<p>Final grade {total:.2f}% · Required {threshold:g}%</p>
<small>Edition {escape(str(edition))} · Record {ref}</small>
<p>Personal copy. Check current eligibility with the instructor.</p>""".encode()


def report(room, viewer, weights):
    grouped = defaultdict(list)
    for issuer, subject, *attempt in room.review(viewer):
        grouped[Identity(issuer, subject)].append(attempt)
    history = room.feedback(viewer, all_students=True)
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(["issuer", "student", "cohort", "activity", "weight", "status", "score", "points", "total"])
    by_item = defaultdict(list)
    owners = set(grouped).union(room.students, room.cohorts)
    for owner in sorted(owners, key=lambda student: (student.issuer, student.subject)):
        rows, total = results(owner, grouped[owner], history, weights)
        for row in rows:
            by_item[row["Activity"]].append(row)
            values = [owner.issuer, owner.subject, room.cohorts.get(owner, ""), *row.values(), total]
            writer.writerow(
                [
                    "'" + v
                    if isinstance(v, str)
                    and (v.lstrip().startswith(("=", "+", "-", "@")) or v.startswith(("\t", "\r", "\n")))
                    else v
                    for v in values
                ]
            )
    metrics = []
    for name, rows in by_item.items():
        graded = [row["Score (%)"] for row in rows if row["Score (%)"] is not None]
        metrics.append(
            {
                "Activity": name,
                "Graded": len(graded),
                "Outstanding": len(rows) - len(graded),
                "Missing": sum(row["Status"] == "Missing" for row in rows),
                "Awaiting grade": sum(row["Status"] == "Awaiting grade" for row in rows),
                "Mean (%)": round(sum(graded) / len(graded), 2) if graded else None,
            }
        )
    return metrics, output.getvalue()
