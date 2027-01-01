"""Review and run course-kit forms against the local Studio's registered course folders."""

import os
import shlex
from pathlib import Path
from threading import Lock

from course_kit import orchestration
from course_kit.orchestration import cli_commands
from course_kit.orchestration.model import ExecutionPlan, Job
from course_kit.studio.job_api import JOB_ID

FIELDS = {
    "command-catalog": {"course"},
    "command-preview": {"course", "name", "values"},
    "command-run": {"course", "digest"},
    "command-history": {"course"},
    "command-result": {"course", "job"},
}
MAX_OUTPUT = 65536


def _terminal_command(root: Path, arguments: list[str]) -> str:
    argv = ["uv", "run", "course-kit", *arguments]
    if os.name == "nt":

        def quote(value):
            return "'" + value.replace("'", "''") + "'"

        return f"Set-Location -LiteralPath {quote(str(root))}\n& " + " ".join(map(quote, argv))
    return f"cd {shlex.quote(str(root))} && {shlex.join(argv)}"


def _summary(job: Job) -> dict:
    return {"id": job.job_id, "title": job.title, "status": job.status, "active": job.active}


def _result(root: Path, job_id: str) -> dict:
    if not JOB_ID.fullmatch(job_id):
        raise ValueError("Enter a valid job ID.")
    job = orchestration.job_status(root, job_id)
    plan = orchestration.job_plan(root, job_id)
    if (
        plan.root != root
        or len(plan.steps) != 1
        or plan.steps[0].kind != "operation"
        or plan.steps[0].tool != cli_commands.OPERATION
        or len(job.steps) != 1
    ):
        raise ValueError("This job does not belong to the Tools workspace.")
    step = job.steps[0]
    output = ""
    truncated = False
    if step.log:
        log = job.folder / step.log
        if log.resolve() != log or log.parent != job.folder / "steps":
            raise ValueError("The job log is not in its expected location.")
        try:
            with log.open("rb") as handle:
                size = handle.seek(0, os.SEEK_END)
                truncated = size > MAX_OUTPUT
                handle.seek(max(0, size - MAX_OUTPUT))
                output = handle.read(MAX_OUTPUT).decode("utf-8", errors="replace")
                if not truncated and output.startswith("$ "):
                    output = output.partition("\n")[2]
        except FileNotFoundError:
            if not job.active:
                raise ValueError("The job log is missing.") from None
    return {
        **_summary(job),
        "digest": job.plan_digest,
        "exit_code": step.exit_code,
        "message": job.error or step.message,
        "output": output,
        "truncated": truncated,
    }


class CommandAPI:
    def __init__(self, roots: dict[str, Path]):
        self.roots = roots
        self.pending: dict[Path, ExecutionPlan] = {}
        self.lock = Lock()

    def action(self, action: str, data: dict) -> dict:
        if (
            not isinstance(data, dict)
            or set(data) != FIELDS[action]
            or not all(isinstance(value, dict if key == "values" else str) for key, value in data.items())
        ):
            raise ValueError("Invalid command request.")
        course = data["course"]
        if action == "command-catalog" and not course:
            return {"commands": cli_commands.catalog(None)}
        root = self.roots.get(course)
        if root is None or root.resolve() != root or not (root / "content/course.json").is_file():
            raise ValueError("Course unavailable. Restart Studio with the intended course folder.")
        if action == "command-catalog":
            return {"commands": cli_commands.catalog(root)}
        if action == "command-history":
            return {
                "jobs": [
                    _summary(job)
                    for job in orchestration.list_jobs(root)
                    if job.title.startswith(cli_commands.TITLE_PREFIX)
                ][:30]
            }
        if action == "command-result":
            return _result(root, data["job"])
        with self.lock:
            if action == "command-preview":
                return self._preview(root, data["name"], data["values"])
            plan = self.pending.get(root)
            if plan is None or data["digest"] != plan.digest:
                raise ValueError("Review and approve the current command first.")
            self.pending.pop(root)
            try:
                problems = cli_commands.check(root, plan.steps[0].arguments)
                if problems:
                    raise ValueError("; ".join(problems))
                return _summary(orchestration.submit_job(root, plan, approve=plan.digest))
            except orchestration.ApprovalError as exc:
                raise ValueError(f"The reviewed command is no longer valid. {exc}") from None

    def _preview(self, root: Path, name: str, values: dict) -> dict:
        self.pending.pop(root, None)
        invocation = cli_commands.prepare(root, name, values, related=set(self.roots.values()))
        preview = {"folder": str(root), "argv": ["course-kit", *invocation.arguments], "terminal": invocation.terminal}
        if invocation.terminal:
            return {**preview, "shell": _terminal_command(root, invocation.arguments)}
        build = cli_commands.reviewed_build(root, name, values)
        args = {
            "name": name,
            "values": values,
            "build_digest": build["input_digest"] if build else "",
            "related": [str(folder) for folder in invocation.related],
        }
        plan = orchestration.plan_operation(root, cli_commands.OPERATION, args, title=cli_commands.TITLE_PREFIX + name)
        self.pending[root] = plan
        return {
            **preview,
            "digest": plan.digest,
            "approvals": [orchestration.APPROVALS[key] for key in plan.approvals],
            "notice": build["notice"] if build else "",
        }
