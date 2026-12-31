"""Approval-bound job controls for the local Studio API.

Only course folders supplied when Studio starts and animated courses in its library are
addressable. New plans are fixed, server-built presets; the browser never supplies a plan, command,
path, provider, or arguments. Logs and agent results stay in the ``course-kit jobs`` commands.
"""

import hashlib
import re
import threading
from pathlib import Path

from course_kit import orchestration
from course_kit.orchestration.cli_commands import build_inputs
from course_kit.orchestration.model import RESUMABLE

PRESETS = {"validate": ("validate", {}), "build": ("factory_build", {"quality": "draft"})}
ACTIONS = frozenset(
    {
        "job-courses",
        "job-list",
        "job-detail",
        "job-preview",
        "job-submit",
        "job-cancel",
        "job-resume-preview",
        "job-resume",
    }
)
FIELDS = {
    "job-courses": set(),
    "job-list": {"course"},
    "job-detail": {"course", "job"},
    "job-preview": {"course", "preset"},
    "job-submit": {"course", "approval"},
    "job-cancel": {"course", "job"},
    "job-resume-preview": {"course", "job"},
    "job-resume": {"course", "job", "approval"},
}
JOB_ID = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{6}")


def _summary(job):
    return {
        "id": job.job_id,
        "title": job.title,
        "status": job.status,
        "active": job.active,
        "created": job.created,
        "finished": job.finished,
        "steps": [{"id": s.step_id, "status": s.status, "exit_code": s.exit_code} for s in job.steps],
        "has_error": bool(job.error),
    }


def _preview(root, plan):
    build = build_inputs(root) if plan.steps[0].tool == "factory_build" else None
    digest = hashlib.sha256((plan.digest + build["input_digest"]).encode()).hexdigest() if build else plan.digest
    return {
        "digest": digest,
        "plan_digest": plan.digest,
        "build": build,
        "title": plan.title,
        "steps": [
            {"title": step.title, "tool": step.tool, "arguments": step.arguments, "effects": list(step.effects)}
            for step in plan.steps
        ],
        "approvals": [{"id": key, "description": orchestration.APPROVALS[key]} for key in plan.approvals],
    }


class JobAPI:
    def __init__(self, courses):
        self.roots = {}
        for folder in courses:
            self.register(folder)
        # One current review per course. Replacing a preview invalidates the old one.
        self.pending = {}
        self.lock = threading.Lock()

    def register(self, folder):
        root = Path(folder).resolve()
        self.roots[hashlib.sha256(str(root).encode()).hexdigest()] = root

    def action(self, action, data):
        if (
            not isinstance(data, dict)
            or set(data) != FIELDS[action]
            or not all(isinstance(value, str) for value in data.values())
        ):
            raise ValueError("Invalid job request.")
        if action == "job-courses":
            return {"courses": [{"id": key, "name": root.name} for key, root in self.roots.items()]}
        root = self.roots.get(data["course"])
        if root is None or root.resolve() != root or not (root / "content/course.json").is_file():
            raise ValueError("Course unavailable. Restart Studio with the intended course folder.")
        if "job" in data and not JOB_ID.fullmatch(data["job"]):
            raise ValueError("Invalid job identifier.")
        if action == "job-list":
            return {"jobs": [_summary(job) for job in orchestration.list_jobs(root)[:50]]}
        if action == "job-detail":
            return _summary(orchestration.job_status(root, data["job"]))
        # Serialize review/submit/resume/cancel in this Studio session, independent
        # of the long-running worker and of the existing lesson generator lock.
        with self.lock:
            try:
                return self._control(action, root, data)
            except orchestration.ApprovalError:
                raise ValueError(
                    "The reviewed plan is no longer valid. Review the current course and prepare again."
                ) from None
            except orchestration.JobError:
                raise ValueError("Job unavailable or another job is running. Refresh the job list.") from None

    def _control(self, action, root, data):
        if action == "job-preview":
            self.pending.pop(root, None)
            preset = PRESETS.get(data["preset"])
            if preset is None:
                raise ValueError("Choose Validate or Build remaining chapters.")
            tool, arguments = preset
            plan = orchestration.plan_tools(root, [(tool, dict(arguments))])
            review = _preview(root, plan)
            self.pending[root] = ("job-submit", None, plan, review["digest"])
            return review
        if action == "job-cancel":
            # Never cancel a job in a different course; the worker handles the process tree.
            return _summary(orchestration.cancel_job(root, data["job"]))
        if action == "job-resume-preview":
            self.pending.pop(root, None)
            job = orchestration.job_status(root, data["job"])
            if job.status not in RESUMABLE:
                raise ValueError("Only failed, interrupted or cancelled jobs can resume.")
            plan = orchestration.job_plan(root, job.job_id)
            # Other (including arbitrary agent) plans remain reviewable in a
            # terminal rather than serializing their prompts to the browser.
            if (
                plan.root != root
                or plan.compute_digest() != plan.digest
                or plan.digest != job.plan_digest
                or len(plan.steps) != 1
                or plan.steps[0].kind != "tool"
                or plan.steps[0].tool not in {"validate", "factory_build"}
                or set(plan.steps[0].arguments) - {"quality", "limit"}
            ):
                raise ValueError("Review this job in a terminal with course-kit jobs show and course-kit jobs log.")
            review = _preview(root, plan)
            self.pending[root] = ("job-resume", job.job_id, plan, review["digest"])
            return review
        pending = self.pending.get(root)
        if pending is None or pending[:2] != (action, data.get("job")) or pending[3] != data["approval"]:
            raise ValueError("Review and approve the current plan first.")
        plan = pending[2]
        # Consume approval before starting a worker; on failure the teacher must
        # explicitly review again, instead of silently retrying an expensive job.
        self.pending.pop(root)
        if _preview(root, plan)["digest"] != data["approval"]:
            raise ValueError("The reviewed build inputs changed. Prepare and approve a new preview.")
        if action == "job-submit":
            return _summary(orchestration.submit_job(root, plan, approve=plan.digest))
        return _summary(orchestration.resume_job(root, data["job"], approve=plan.digest))
