"""Animated courses in Studio: the real commands and jobs, with a scripted agent and renderer (never Copilot)."""

import json
import sys
import threading
import time
from pathlib import Path

import pytest

full_courses = pytest.importorskip("course_kit.studio.full_courses")
from test_dashboard import page, studio  # noqa: E402, F401
from test_planner import PLAN, agent, prepared, start, wait  # noqa: E402, F401

from course_kit.orchestration import factory_runs, jobs, worker  # noqa: E402
from course_kit.studio import planner  # noqa: E402

# Runs ``course-kit new|revise|build`` with stand-ins for Copilot, the renderer and the installation.
FACTORY = f"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, {str(Path(__file__).parent)!r})
from test_factory import OUTLINE, FakeMedia, _script
from course_kit import cli
from course_kit.factory import commands
from course_kit.factory.agent import ScriptedAgent
from course_kit.factory.pipeline import Factory, State

class Media(FakeMedia):
    def __init__(self, course):
        super().__init__()
        self.course = course
    def render(self, part, chapter, quality="draft"):
        if (self.course / "build/slow").exists():
            time.sleep(60)
        if (self.course / "build/broken").exists():
            return False, "LaTeX error"
        captions = f"captions/{{part}}/{{chapter}}"
        timing = json.dumps(dict(quality=quality, duration=1))
        files = {{f"video/{{part}}/{{chapter}}.mp4": quality}}
        files |= {{captions + ".vtt": "WEBVTT", captions + "_timing.json": timing}}
        for path, text in files.items():
            (self.course / "assets" / path).parent.mkdir(parents=True, exist_ok=True)
            (self.course / "assets" / path).write_text(text)
        return True, ""

def script(step, prompt, course):
    if step.startswith("revise"):
        with (course / "animations/part01.py").open("a") as f:
            f.write("# revised\\n")
    return _script()(step, prompt, course)

def factory(args, course):
    settings = commands._settings(args, State(course))
    settings.max_fix_rounds = 0
    return Factory(course, ScriptedAgent(script), settings, gate=lambda _: [], media=Media(course))

commands._factory = factory
commands.sync_environment = lambda *args: None
sys.exit(cli.main(sys.argv[1:]))
"""


@pytest.fixture
def factory(monkeypatch):
    """Run jobs in this process, so the stand-ins apply to the worker too."""
    real = factory_runs.command

    def command(root, arguments, feedback):
        argv = real(root, arguments, feedback)
        assert argv[1:3] == ["-m", "course_kit.cli"]
        return [sys.executable, "-c", FACTORY, *argv[3:]]

    def launch(folder):
        threading.Thread(target=worker.run_job, args=(folder,), daemon=True).start()

    monkeypatch.setattr(factory_runs, "command", command)
    monkeypatch.setattr(factory_runs, "missing_tools", lambda: [])
    monkeypatch.setattr(jobs, "default_launcher", launch)


@pytest.fixture
def made(tmp_path, agent, factory):  # noqa: F811
    """The service with one course created from a reviewed plan."""
    plans, outputs, roots = planner.Planner(tmp_path), {}, {}
    full = full_courses.FullCourses(tmp_path, plans, outputs, roots, lambda f: roots.update({f.name: f}))
    key, info = prepared(plans, {"lab.md": b"# Averaging\nTake the mean.", "brief.md": b"# Mine\nUse the robot."})
    start(plans, key, info, audience="Beginners", language="en")
    plan = wait(plans, key)["plan"]
    data = dict(plan_id=key, plan=plan, strategy="poe", exercises="never", model="")
    course = full.action("full-create", data)["id"]
    yield full, course, key
    full.close()


def finish(full, course):
    for _ in range(1500):
        info = full.action("full-status", {"id": course})
        if info["status"] != "running":
            return info
        time.sleep(0.02)
    raise AssertionError("The job did not finish.")


def launch(full, course, action, **data):
    review = full.action("full-review", {"id": course, "action": action, **data})
    full.action("full-run", {"id": course, "digest": review["digest"]})
    return review


def test_worker_finishes_during_status_poll(made, monkeypatch):
    from types import SimpleNamespace

    full, course, _ = made
    finished = False

    def observe_exit(folder):
        nonlocal finished
        finished = True
        return None

    def snapshot(folder):
        status = "succeeded" if finished else "running"
        return [SimpleNamespace(status=status, job_id="sample", error="", steps=[SimpleNamespace(message="")])]

    monkeypatch.setattr(full_courses.orchestration, "active_job", observe_exit)
    monkeypatch.setattr(full, "_jobs", snapshot)
    monkeypatch.setattr(full_courses, "read_log", lambda *args: ("", 0))
    assert full._status(full.root / course)["status"] == "review"


def test_plan_to_complete_course(made):
    full, course, key = made
    root = full.root / course
    text = (root / "sources/raw/brief.md").read_text(encoding="utf-8")
    assert "Audience: Beginners" in text and "1. **Noisy distances**" in text and "Use the robot." in text
    info = full.action("full-status", {"id": course})
    assert info["status"] == "new" and [len(p["chapters"]) for p in info["parts"]] == [2, 1]

    review = full.action("full-review", {"id": course, "action": "start"})
    assert any("GitHub Copilot" in text for text in review["approvals"])
    with pytest.raises(ValueError, match="Review the request"):
        full.action("full-run", {"id": course, "digest": "0" * 64})
    (root / "sources/raw/brief.md").write_text(text + "changed", encoding="utf-8")
    full.action("full-run", {"id": course, "digest": review["digest"]})
    assert "changed" in finish(full, course)["reason"]  # the approval covered other files
    launch(full, course, "continue")
    info = finish(full, course)
    assert info["status"] == "review" and (info["ready"], info["total"]) == (1, 3), info["log"]
    config = factory_runs.factory_state(root)["config"]
    assert config["strategy"] == "poe" and config["exercises"] == "never"
    assert not (full.planner.root / key).exists()  # the course keeps the only copy

    video = info["parts"][0]["chapters"][0]["files"]["video.mp4"]
    assert full.outputs[video][0].read_text() == "draft"
    assert "2 chapters: about" in full.action("full-review", {"id": course, "action": "build"})["estimate"]
    launch(full, course, "next")
    assert finish(full, course)["ready"] == 2
    launch(full, course, "final")
    info = finish(full, course)
    assert info["status"] == "complete" and info["final"]

    # A change after the final render makes drafts again, and the final button works a second time.
    launch(full, course, "revise", feedback="--shorter")
    info = finish(full, course)
    assert info["status"] == "complete" and not info["final"], info["log"]
    launch(full, course, "final")
    assert finish(full, course)["final"]


def test_failed_revision_continues_with_every_changed_video(made):
    full, course, _ = made
    root = full.root / course
    launch(full, course, "start")
    finish(full, course)
    launch(full, course, "next")
    finish(full, course)
    (root / "build/broken").touch()
    launch(full, course, "revise", feedback="Shorter")
    info = finish(full, course)
    assert info["status"] == "stopped" and "LaTeX error" in info["reason"]
    assert [c["status"] for c in info["parts"][0]["chapters"]] == ["failed", "written"]
    (root / "build/broken").unlink()
    launch(full, course, "continue")
    info = finish(full, course)
    assert [c["status"] for p in info["parts"] for c in p["chapters"]] == ["ready", "ready", "waiting"]
    assert factory_runs.factory_state(root)["revisions"] == 1


def test_stop_keeps_the_approved_number_of_chapters(made):
    full, course, _ = made
    root = full.root / course
    launch(full, course, "start")
    finish(full, course)
    (root / "build/slow").touch()
    launch(full, course, "next")
    for _ in range(1500):
        info = full.action("full-status", {"id": course})
        if info["phase"].startswith("Recording"):
            break
        time.sleep(0.02)
    assert info["phase"].endswith(": Update")
    with pytest.raises(ValueError, match="Stop the work"):
        full.action("full-delete", {"id": course})
    assert full.action("full-stop", {"id": course})["status"] == "stopped"
    (root / "build/slow").unlink()
    launch(full, course, "continue")
    assert finish(full, course)["ready"] == 2  # not a third chapter nobody approved
    assert full.action("full-delete", {"id": course}) == {"plan": ""}
    assert not root.exists() and not full.roots


def test_unstarted_course_returns_to_its_plan(made):
    full, course, key = made
    assert full.action("full-delete", {"id": course}) == {"plan": key}
    assert full.planner.action("material-status", {"id": key})["plan"]["title"] == PLAN["title"]
    for bad in ("..", "../Studio", ".new-x", None):
        with pytest.raises(ValueError, match="unavailable"):
            full.action("full-delete", {"id": bad})


def test_agent_written_ids_cannot_leave_the_course(made):
    full, course, _ = made
    outline = {"parts": [{"id": "../..", "title": "X", "chapters": [{"id": "S01", "title": "Y"}]}]}
    (full.root / course / "docs/course_outline.json").write_text(json.dumps(outline), encoding="utf-8")
    assert full.action("full-status", {"id": course})["parts"][0]["title"] == "Measuring"


def test_animated_course_in_the_browser(page, studio, agent, factory):  # noqa: F811
    broken = studio[1].parent / "Courses/robots/build/broken"
    page.get_by_text("＋ Create from my material").click()
    note = dict(name="lab.md", mimeType="text/markdown", buffer=b"# Averaging\nTake the mean.")
    page.get_by_label("Course material").set_input_files([note])
    page.get_by_role("button", name="Send to Copilot and suggest a plan").click()
    page.get_by_role("button", name="Continue to the animated course").click(timeout=15000)
    page.get_by_role("button", name="Back to the plan").click(timeout=30000)
    page.get_by_label("Course title").fill("Robots")
    page.get_by_role("button", name="Continue to the animated course").click()
    page.get_by_role("button", name="Build the first chapter").click(timeout=30000)
    page.get_by_text("Check the first chapter before building the rest").wait_for(timeout=30000)
    page.get_by_role("button", name="Watch video 1").click()
    page.locator("video").wait_for()
    broken.touch()
    page.get_by_role("button", name="Build all 2 remaining chapters").click()
    page.get_by_role("button", name="Start", exact=True).click()
    page.get_by_text("LaTeX error").first.wait_for(timeout=30000)
    broken.unlink()
    page.get_by_role("button", name="Continue where it stopped").click()
    page.get_by_role("button", name="Start", exact=True).click()
    page.get_by_text("Every chapter is built").wait_for(timeout=30000)
    page.get_by_text("← My courses").click()
    page.get_by_role("button", name="3 OF 3 CHAPTERS", exact=False).click()
    page.reload()
    page.get_by_text("Every chapter is built").wait_for()
    page.set_viewport_size({"width": 360, "height": 800})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.on("dialog", lambda dialog: dialog.accept())
    page.get_by_text("Details and course folder").click()
    page.get_by_role("button", name="Delete this course").click()
    page.get_by_role("heading", name="My courses").wait_for()
    assert not page.get_by_text("ANIMATED COURSE", exact=False).count()
