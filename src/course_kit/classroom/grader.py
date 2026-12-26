"""Batch evaluation on a dedicated Docker host, never in the student-facing app."""

import argparse
import hashlib
import json
import re
import subprocess
import threading
import tomllib
from pathlib import Path
from uuid import uuid4

import numpy as np

from .service import Classroom, Database, Identity


def run_case(image, code, probe):
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError("Provide the immutable local grading image ID.")
    name = "kit-grade-" + uuid4().hex
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "-i",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--pids-limit=24",
        "--memory=256m",
        "--memory-swap=256m",
        "--cpus=1",
        "--ulimit",
        "cpu=4:5",
        "--log-driver=none",
        "--env",
        "OPENBLAS_NUM_THREADS=1",
        image,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        timer = threading.Timer(12, proc.kill)
        timer.start()
        try:
            proc.stdin.write(json.dumps([code, probe]).encode())
            proc.stdin.close()
            output = proc.stdout.read(65537)
            if len(output) > 65536:
                proc.kill()
                raise ValueError("Output exceeds limit")
            if proc.wait() != 0:
                raise RuntimeError("No complete worker result")
            return json.loads(output)
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            if proc.wait() != 0:
                subprocess.run(["docker", "rm", "-f", name], timeout=10, capture_output=True, check=False)


def matches(actual, expected):
    if not isinstance(actual, list) or not expected or len(actual) != len(expected):
        return False
    for a, b in zip(actual, expected, strict=True):
        x, y = np.asarray(a), np.asarray(b)
        if x.shape != y.shape or x.dtype.kind not in "iuf" or not np.isfinite(x).all():
            return False
        if not np.allclose(x, y, rtol=1e-5, atol=1e-7):
            return False
    return True


def batch(room, reviewer, plan, image, *, apply=False, regrade=False):
    if room.course != plan["course"]:
        raise ValueError("Wrong grading plan")
    history = room.feedback(reviewer, all_students=True)
    stats = dict(graded=0, pending=0, skipped=0)
    for issuer, subject, work, item, version, answer, _ in room.review(reviewer):
        owner = Identity(issuer, subject)
        spec = plan["items"].get(item)
        prior = history.get((owner, work), [])
        if not spec or version != spec["version"] or (prior and not regrade):
            stats["skipped"] += 1
            continue
        cases = spec["cases"]
        if not cases or len(answer.encode()) > 65536:
            stats["pending"] += 1
            continue
        try:
            count = sum(matches(run_case(image, answer, c["probe"]), c["expected"]) for c in cases)
        except (OSError, ValueError, RuntimeError, TypeError, OverflowError, subprocess.SubprocessError):
            stats["pending"] += 1
            continue
        fingerprint = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
        if apply:
            current = room.feedback(reviewer, all_students=True).get((owner, work), [])
            if current != prior:
                stats["skipped"] += 1
                continue
            room.add_feedback(
                reviewer,
                owner,
                work,
                f"{100 * count / len(cases):.6g}",
                f"Numerical checks {count}/{len(cases)} · plan {fingerprint} · image {image}",
            )
        stats["graded"] += 1
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("settings", type=Path)
    parser.add_argument("image")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--regrade", action="store_true", help="Include previously graded work, even manual feedback")
    args = parser.parse_args()
    settings = tomllib.loads(args.settings.read_text())["classroom"]
    plan = json.loads(args.plan.read_text())
    course = plan["course"]
    identity = settings["grading_reviewer"]
    actor = Identity(identity["issuer"], identity["subject"])
    reviewers = frozenset(Identity(v["issuer"], v["subject"]) for v in settings["reviewers"][course])
    room = Classroom(
        Database(settings["database_url"]),
        course,
        reviewers,
        rubrics=settings.get("courses", {}).get(course, {}).get("rubrics", {}),
    )
    print(
        "Applied" if args.apply else "Dry run",
        batch(room, actor, plan, args.image, apply=args.apply, regrade=args.regrade),
    )


if __name__ == "__main__":
    main()
