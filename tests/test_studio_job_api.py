"""Local job API: trusted course allowlist, one-time approval, cancellation and recovery."""

import json

import pytest
from test_authoring import _course, _tree

from course_kit import orchestration
from course_kit.orchestration import worker
from course_kit.studio.job_api import JobAPI


def _setup(tmp_path):
    root, other = _course(tmp_path, "first"), _course(tmp_path, "second")
    api = JobAPI([root, other])
    courses = api.action("job-courses", {})["courses"]
    first, second = [course["id"] for course in courses]
    return root, other, api, first, second


def test_preview_is_read_only_scoped_and_one_time(tmp_path, monkeypatch):
    root, other, api, first, second = _setup(tmp_path)
    tree = _tree(root)
    real_submit = orchestration.submit_job
    calls = []

    def queue(root, plan, *, approve):
        calls.append(plan.digest)
        return real_submit(root, plan, approve=approve, launcher=lambda _: None)

    monkeypatch.setattr(orchestration, "submit_job", queue)
    with pytest.raises(ValueError, match="unavailable"):
        api.action("job-list", {"course": str(root)})
    with pytest.raises(ValueError, match="Invalid"):
        api.action("job-preview", {"course": first, "preset": "validate", "command": "external"})
    with pytest.raises(ValueError, match="Choose"):
        api.action("job-preview", {"course": first, "preset": "arbitrary_operation"})
    with pytest.raises(ValueError, match="outline"):
        api.action("job-preview", {"course": first, "preset": "build"})
    preview = api.action("job-preview", {"course": first, "preset": "validate"})
    assert _tree(root) == tree and calls == []
    assert preview["steps"][0]["tool"] == "validate"
    assert not preview["approvals"]
    with pytest.raises(ValueError, match="approve"):
        api.action("job-submit", {"course": second, "approval": preview["digest"]})
    with pytest.raises(ValueError, match="approve"):
        api.action("job-submit", {"course": first, "approval": "stale"})
    result = api.action("job-submit", {"course": first, "approval": preview["digest"]})
    assert result["status"] == "queued" and len(calls) == 1
    assert api.action("job-detail", {"course": first, "job": result["id"]}) == result
    assert api.action("job-list", {"course": second}) == {"jobs": []}
    assert not orchestration.list_jobs(other)
    with pytest.raises(ValueError, match="approve"):
        api.action("job-submit", {"course": first, "approval": preview["digest"]})
    with pytest.raises(orchestration.JobError):
        api.action("job-detail", {"course": second, "job": result["id"]})
    with pytest.raises(ValueError, match="identifier"):
        api.action("job-cancel", {"course": first, "job": "../other"})


def test_build_preview_and_changed_course_needs_new_review(tmp_path):
    root, _, api, first, _ = _setup(tmp_path)
    outline = root / "docs/course_outline.json"
    outline.parent.mkdir(exist_ok=True)
    outline.write_text("{}", encoding="utf-8")
    preview = api.action("job-preview", {"course": first, "preset": "build"})
    assert preview["steps"][0]["tool"] == "factory_build"
    assert preview["build"]["provider"] == "GitHub Copilot"
    outline.write_text("{\"revised\":true}", encoding="utf-8")
    with pytest.raises(ValueError, match="inputs changed"):
        api.action("job-submit", {"course": first, "approval": preview["digest"]})
    preview = api.action("job-preview", {"course": first, "preset": "build"})
    assert preview["steps"][0]["arguments"]["quality"] == "draft"
    assert {"network", "send_to_agent", "git_commits"} <= {a["id"] for a in preview["approvals"]}
    course = root / "content/course.json"
    course.write_text(course.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no longer valid"):
        api.action("job-submit", {"course": first, "approval": preview["digest"]})
    assert orchestration.list_jobs(root) == []
    with pytest.raises(ValueError, match="approve"):
        api.action("job-submit", {"course": first, "approval": preview["digest"]})
    state = root / "build/factory/state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"config": {"agent": "command", "agent_command": "test-command"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="custom agent"):
        api.action("job-preview", {"course": first, "preset": "build"})


def test_cancel_and_resume_after_studio_restart(tmp_path, monkeypatch):
    root, _, api, first, second = _setup(tmp_path)
    real_submit, real_resume, real_cancel = orchestration.submit_job, orchestration.resume_job, orchestration.cancel_job
    monkeypatch.setattr(
        orchestration,
        "submit_job",
        lambda root, plan, approve: real_submit(root, plan, approve=approve, launcher=lambda _: None),
    )
    monkeypatch.setattr(orchestration, "cancel_job", lambda root, job: real_cancel(root, job, wait_s=0))
    monkeypatch.setattr(
        orchestration,
        "resume_job",
        lambda root, job, approve: real_resume(root, job, approve=approve, launcher=worker.run_job),
    )
    preview = api.action("job-preview", {"course": first, "preset": "validate"})
    job = api.action("job-submit", {"course": first, "approval": preview["digest"]})
    with pytest.raises(ValueError, match="unavailable"):
        api.action("job-cancel", {"course": second, "job": job["id"]})
    stopped = api.action("job-cancel", {"course": first, "job": job["id"]})
    assert stopped["status"] == "cancelled"
    reopened = JobAPI([root])
    assert reopened.action("job-list", {"course": first})["jobs"][0]["status"] == "cancelled"
    with pytest.raises(ValueError, match="approve"):
        reopened.action("job-resume", {"course": first, "job": job["id"], "approval": preview["digest"]})
    review = reopened.action("job-resume-preview", {"course": first, "job": job["id"]})
    assert review["digest"] == preview["digest"]
    resumed = reopened.action("job-resume", {"course": first, "job": job["id"], "approval": review["digest"]})
    assert resumed["id"] == job["id"] and resumed["status"] == "succeeded"
    assert "log" not in resumed["steps"][0] and "error" not in resumed
