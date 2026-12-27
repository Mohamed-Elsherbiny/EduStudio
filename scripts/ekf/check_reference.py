"""Execute only reviewed instructor starter/solution literals with the official EKF graders.

Run in a disposable local environment with NumPy. Never point at an untrusted
checkout. This script does not import auth_progress/regrade or access a database.
"""

import argparse
import importlib
import json
import sys
from pathlib import Path

if __package__:
    from .inventory import SESSIONS, audit
else:
    from inventory import SESSIONS, audit


def compare(source):
    report = audit(source)
    if report["errors"]:
        return report
    sys.path.insert(0, str(source.resolve()))
    try:
        results = []
        for session, module_name, prefix, grader_prefix, exercises in SESSIONS:
            module = importlib.import_module(f"core.{module_name}")
            if not Path(module.__file__).resolve().is_relative_to(source.resolve()):
                raise ValueError("Reference module resolved outside the reviewed checkout.")
            for index, exercise in enumerate(exercises, 1):
                grader = getattr(module, f"grade_{grader_prefix}_step{index}")
                solution = grader(getattr(module, f"{prefix}STEP{index}_SOLUTION"))
                starter = grader(getattr(module, f"{prefix}STEP{index}_STARTER"))
                results.append(
                    {
                        "exercise": exercise,
                        "session": session,
                        "solution_pass": bool(solution.passed),
                        "starter_pass": bool(starter.passed),
                        "solution_checks": len(solution.checks),
                        "starter_checks": len(starter.checks),
                    }
                )
        return {
            "scope": "official reference graders on reviewed instructor literals only",
            "exercises": results,
            "errors": [row["exercise"] for row in results if not row["solution_pass"] or row["starter_pass"]],
        }
    finally:
        sys.path.pop(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--reviewed-source", action="store_true", help="Confirm the checkout is trusted instructor code"
    )
    args = parser.parse_args()
    if not args.reviewed_source:
        parser.error("Review the source before executing instructor code.")
    result = compare(args.source)
    print(json.dumps(result, indent=2))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
