"""The course factory's ``new``, ``revise`` and ``build`` commands as an approved job.

The course folder exists before the plan is built: ``new`` continues a scaffolded course whose material
is already in ``sources/raw``. ``inputs`` fingerprints what the agent will read, so a plan approved for one
set of files and one outline cannot run on another. Standard library only on import.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from course_kit.orchestration.model import ExecutionPlan, Limits

OPERATION = "factory_run"
STEP_ID = f"01-{OPERATION}"
ACTIONS = ("new", "revise", "build")
TITLES = {
    "new": "Plan the course and build the first chapter",
    "revise": "Apply the requested changes",
    "build": "Build the course",
}
# A whole course takes hours. The author can stop it at any time, and finished steps are kept.
LIMITS = Limits(step_timeout_s=48 * 3600, job_timeout_s=48 * 3600)
MAX_FEEDBACK = 4000
TOOLS = ("git", "uv", "copilot", "latex", "dvisvgm")
_KEYS = {"action", "inputs", "model", "strategy", "exercises", "feedback", "limit", "quality", "progress"}
_FILES = ("sources/index.json", "sources/raw/brief.md", "docs/course_outline.json")


def missing_tools() -> list[str]:
    return [tool for tool in TOOLS if not shutil.which(tool)]


def factory_state(root: Path) -> dict:
    """``build/factory/state.json`` (retried while the factory rewrites it), or an empty state."""
    from course_kit.factory.pipeline import STATE_FILE
    from course_kit.orchestration.jobs import read_json

    path = root / STATE_FILE
    state = read_json(path) if path.is_file() else {}
    return {"steps": {}, "config": {}, "revisions": 0, **state}


def fingerprint(root: Path) -> str:
    """Digest of the converted material (its index lists every file's SHA-256), brief, outline and settings."""
    digest = hashlib.sha256(json.dumps(factory_state(root)["config"], sort_keys=True).encode())
    for name in _FILES:
        path = root / name
        digest.update(name.encode() + b"\0" + (path.read_bytes() if path.is_file() else b""))
    return digest.hexdigest()


def _argument_problems(arguments: dict) -> list[str]:
    from course_kit.content_schema import STRATEGIES
    from course_kit.factory.pipeline import EXERCISE_MODES, STRATEGY_AUTO

    action, model = arguments.get("action"), arguments.get("model", "")
    if set(arguments) - _KEYS or action not in ACTIONS:
        return ["Invalid course request."]
    if not isinstance(model, str) or (model and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", model)):
        return ["Enter a model name without spaces, or leave it empty."]
    if arguments.get("strategy", STRATEGY_AUTO) not in (*STRATEGIES, STRATEGY_AUTO):
        return ["Choose a teaching approach from the list."]
    if arguments.get("exercises", "auto") not in EXERCISE_MODES or arguments.get("quality", "draft") not in (
        "draft",
        "final",
    ):
        return ["Choose the exercise and video settings from the list."]
    feedback, limit = arguments.get("feedback", ""), arguments.get("limit")
    if limit is not None and (type(limit) is not int or limit < 0):
        return ["Choose how many chapters to build."]
    if not isinstance(feedback, str) or len(feedback) > MAX_FEEDBACK or (action == "revise") != bool(feedback.strip()):
        return [f"Describe what to change in at most {MAX_FEEDBACK} characters."]
    return []


def check(root: Path, arguments: dict) -> list[str]:
    from course_kit.lesson_builder import chat_mode

    if problems := _argument_problems(arguments):
        return problems
    if chat_mode() != "standard":
        return ["COURSE_KIT_CHAT_MODE does not allow Copilot, which writes the animated course."]
    if missing := missing_tools():
        return [f"Install {', '.join(missing)} first, then restart Studio."]
    config = factory_state(root)["config"]
    if config.get("agent") not in (None, "copilot") or config.get("agent_command"):
        return ["This course uses a custom agent. Run course-kit in a terminal."]
    if (arguments["action"] == "new") == bool(config.get("preview_done")):
        return ["The first chapter is already built." if config.get("preview_done") else "Build the first chapter."]
    if arguments.get("inputs") != fingerprint(root):
        return ["The course changed. Review the request again."]
    return []


def plan(root: Path, arguments: dict) -> ExecutionPlan:
    from course_kit.orchestration.plans import plan_operation

    return plan_operation(
        root,
        OPERATION,
        {**arguments, "inputs": fingerprint(root)},
        title=TITLES[arguments["action"]],
        limits=LIMITS,
    )


def command(root: Path, arguments: dict, feedback: Path) -> list[str]:
    action = arguments["action"]
    argv = [sys.executable, "-m", "course_kit.cli", action]
    if action == "new":
        argv += [str(root / "sources" / "raw"), str(root), "--no-open"]
        argv += [f"--{key}={arguments[key]}" for key in ("strategy", "exercises") if arguments.get(key)]
    elif action == "revise":
        argv += ["--course", str(root), "--file", str(feedback), "--no-open"]
    else:
        argv += ["--course", str(root), "--quality", arguments.get("quality", "draft")]
        argv += ["--limit", str(arguments["limit"])] if arguments.get("limit") is not None else []
    return [*argv, f"--model={arguments['model']}"] if arguments.get("model") else argv


def failure(log: str) -> str:
    """The factory's own explanation (``stopped: ...``) at the end of its output."""
    found = re.findall(r"stopped: (.+?)(?=\nFix the cause|\n\[\d\d:|\ntime by phase|\Z)", log, re.S)
    return found[-1].strip()[:1500] if found else ""


def run(ctx) -> dict:
    from course_kit.orchestration.commands import environment

    if problems := check(ctx.root, ctx.arguments):
        return {"ok": False, "message": " ".join(problems)}
    feedback = ctx.folder / "feedback.md"
    feedback.write_text(ctx.arguments.get("feedback", ""), encoding="utf-8")
    env = {**environment(ctx.root), "PYTHONUNBUFFERED": "1"}
    env.pop("COURSE_ROOT", None)
    start = ctx.log_path.stat().st_size if ctx.log_path.is_file() else 0
    code = ctx.run(command(ctx.root, ctx.arguments, feedback), cwd=ctx.root, env=env)
    log = ctx.log_path.read_bytes()[start:].decode("utf-8", errors="replace")
    message = "" if code == 0 else failure(log) or f"The course factory stopped (exit {code})."
    return {"ok": code == 0, "exit_code": code, "message": message}
