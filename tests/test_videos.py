"""Video jobs in My courses. A stand-in replaces the renderer and voice."""

import sys
import time

import pytest

pytest.importorskip("uvicorn")
from test_dashboard import page, studio  # noqa: E402, F401

from course_kit.studio import videos  # noqa: E402

RENDER = """
import sys, time
from pathlib import Path
from course_kit import quick_course
from course_kit.studio import videos
quick_course.ensure_tools = lambda root, allow: None
def generate(lesson, voice, parent, notify, quality):
    notify("Rendering", parent)
    if "slow" in lesson["title"]:
        time.sleep(60)
    if "broken" in lesson["title"]:
        raise RuntimeError("Video rendering failed.")
    root = parent / "lesson"
    for name, _ in videos.FILES.values():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(voice + quality)
    return root
quick_course.generate = generate
videos.work(Path(sys.argv[1]))
"""


def lesson(title, **changes):
    base = dict(title=title, chapter="", goal="Goal", scenes=["One.", "Two."])
    return {**base, "question": "Q?", "answer": "A", "alternative": "B", "feedback": "F", **changes}


@pytest.fixture
def renderer(monkeypatch):
    monkeypatch.setattr(videos, "setup_needed", lambda voice: False)
    monkeypatch.setattr(videos, "worker_command", lambda job: [sys.executable, "-c", RENDER, str(job)])


@pytest.fixture
def films(tmp_path, renderer):
    course = dict(lessons=[lesson("Good"), lesson("broken"), lesson("Draft", question="")])
    made = videos.Videos(tmp_path, lambda key: course, {})
    yield made, course
    made.close()


ID = "a" * 32


def make(made, *lessons, **changes):
    return made.action(
        "video-make", {"id": ID, "lessons": list(lessons), "voice": "Heart", "quality": "draft", **changes}
    )


def finish(made):
    for _ in range(500):
        info = made.action("video-status", {"id": ID})
        if not info["running"]:
            return info
        time.sleep(0.02)
    raise AssertionError("The videos did not finish.")


def test_failed_lesson_does_not_stop_the_others_and_edits_retire_a_video(films):
    made, course = films
    with pytest.raises(ValueError, match="Finish each chosen lesson"):
        make(made, 2)
    make(made, 1, 0, quality="final")
    info = finish(made)
    assert [r["status"] for r in info["lessons"]] == ["ready", "failed", "incomplete"]
    assert info["lessons"][1]["message"] == "Video rendering failed."
    path, mime = made.outputs[info["lessons"][0]["files"]["video.mp4"]]
    assert path.read_text() == "Heartfinal" and mime == "video/mp4"
    course["lessons"][0]["scenes"][0] = "Changed."
    assert made.action("video-status", {"id": ID})["lessons"][0]["status"] == "none"
    course["lessons"][0]["scenes"][0] = "One."
    assert made.action("video-status", {"id": ID})["lessons"][0]["status"] == "ready"


def test_stop_ends_the_worker_and_keeps_finished_videos(films):
    made, course = films
    course["lessons"][1]["title"] = "slow"
    make(made, 0, 1)
    for _ in range(500):
        info = made.action("video-status", {"id": ID})
        if [r["status"] for r in info["lessons"][:2]] == ["ready", "making"]:
            break
        time.sleep(0.02)
    with pytest.raises(ValueError, match="already being made"):
        make(made, 0)
    info = made.action("video-cancel", {"id": ID})
    assert not info["running"] and [r["status"] for r in info["lessons"][:2]] == ["ready", "none"]
    made.forget(ID)
    assert not list(made.root.iterdir())


def test_first_download_needs_permission(films, monkeypatch):
    made, _ = films
    monkeypatch.setattr(videos, "setup_needed", lambda voice: True)
    with pytest.raises(ValueError, match="Allow the first download"):
        make(made, 0)
    make(made, 0, setup=True)
    assert finish(made)["lessons"][0]["status"] == "ready"


def test_video_in_the_editor(page, renderer):  # noqa: F811
    page.get_by_text("Try a sample").click()
    panel = page.get_by_role("region", name="Narrated videos")
    panel.get_by_text("Make video for this lesson").click()
    panel.locator("video").wait_for(timeout=15000)
    page.get_by_text("Student preview", exact=True).click()
    page.get_by_role("region", name="Student preview").locator("video").wait_for()
    page.get_by_role("textbox", name="Scene 1", exact=True).fill("New text.")
    panel.locator("video").wait_for(state="detached")
    panel.get_by_text("Make video for this lesson").wait_for()


def test_calculation_warning_stays_until_the_lesson_is_corrected(page, renderer):  # noqa: F811
    page.get_by_text("Try a sample").click()
    warning = page.get_by_text("3 * 2 = 5 should be 6", exact=False)
    page.get_by_label("Explanation").fill("3 * 2 = 5, so it travels 6 metres.")
    warning.wait_for()
    page.get_by_label("Explanation").fill("3 * 2 = 6, so it travels 6 metres.")
    warning.wait_for(state="detached")
