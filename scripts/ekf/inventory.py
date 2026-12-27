"""Read-only audit of a reviewed local EKF checkout (no imports or database access)."""

import argparse
import ast
import json
from pathlib import Path

SESSIONS = (
    ("session-1-radar-tracking", "radar_ekf", "", "radar", ("radar_step1", "radar_step2", "radar_step3")),
    ("session-2-robot-localization", "robot_ekf", "ROBOT_", "robot", ("robot_step1", "robot_step2", "robot_step3")),
    ("session-3-radius-ls-rls", "radius_ls_rls", "RADIUS_", "radius", ("s3_ls", "s3_lsb", "s3_rls")),
    ("session-4-circular-motion", "circular_kf", "CIRC_", "circ", ("s4_FQ", "s4_kf", "s4_gyro", "s4_acc", "s4_fused")),
)


def assignments(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    result = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    result[target.id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            result[node.target.id] = node.value
    return result, tree


def mapping(path, name, *, names=False):
    values, _ = assignments(path)
    node = values.get(name)
    if not isinstance(node, ast.Dict) or any(
        not isinstance(key, ast.Constant) or not isinstance(key.value, str) for key in node.keys
    ):
        raise ValueError(f"{name} must be a static mapping.")
    result = {}
    for key, value in zip(node.keys, node.values, strict=True):
        if key.value in result:
            raise ValueError(f"Duplicate exercise in {name}.")
        if names and isinstance(value, ast.Name):
            result[key.value] = value.id
        elif not names and isinstance(value, ast.Constant) and isinstance(value.value, str):
            result[key.value] = value.value
        else:
            raise ValueError(f"Unexpected mapping value in {name}.")
    return result


def audit(source):
    core = source / "core"
    registry = mapping(core / "auth_progress.py", "EXERCISES")
    graders = mapping(core / "regrade.py", "GRADERS", names=True)
    expected_ids = {exercise for _, _, _, _, exercises in SESSIONS for exercise in exercises}
    errors = []
    rows = []
    if set(registry) != expected_ids:
        errors.append("Exercise registry differs from the 14 expected stable IDs.")
    if set(graders) != expected_ids:
        errors.append("Grader registry differs from the expected stable IDs.")
    for session, module, prefix, grader_prefix, exercises in SESSIONS:
        values, tree = assignments(core / f"{module}.py")
        functions = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        for index, exercise in enumerate(exercises, 1):
            grader = f"grade_{grader_prefix}_step{index}"
            fields = [values.get(f"{prefix}STEP{index}_{suffix}") for suffix in ("STARTER", "SOLUTION")]
            literals = all(
                isinstance(field, ast.Constant) and isinstance(field.value, str) and field.value.strip()
                for field in fields
            )
            valid = (
                registry.get(exercise) == session
                and graders.get(exercise) == grader
                and grader in functions
                and literals
            )
            if not valid:
                errors.append(f"{exercise}: session, grader or starter/solution mapping changed.")
            rows.append({"exercise": exercise, "session": session, "grader": grader, "mapped": bool(valid)})
    return {"scope": "static inventory only; no numerical execution", "exercises": rows, "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    result = audit(args.source)
    print(json.dumps(result, indent=2))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
