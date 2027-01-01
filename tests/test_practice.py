"""Practice written by a model for My courses lessons. Stand-ins replace every model, so nothing is sent."""

import json
import time

import pytest

practice = pytest.importorskip("course_kit.studio.practice")
from test_dashboard import page, studio  # noqa: E402, F401
from test_planner import agent, server  # noqa: E402, F401

from course_kit.studio import streamlit_export, writers  # noqa: E402

KEY = "a" * 32
REPLY = {
    "question": "How far does it go in 4 seconds at 2 m/s?",
    "answer": "8 m",
    "alternative": "6 m",
    "feedback": "2 * 4 = 8, so 8 m. Adding gives 6.",
    "exercises": [
        {
            "id": "distance",
            "title": "Compute the distance",
            "prompt": "Write distance(speed, time).",
            "starter": "def distance(speed, time):\n    return 0  # TODO\n",
            "solution": "def distance(speed, time):\n    return speed * time\n",
            "tests": "def test_distance():\n    assert distance(2, 4) == 8\n",
            "packages": [],
        }
    ],
}


def lesson(**changes):
    empty = dict(question="", answer="", alternative="", feedback="")
    return {"title": "Speed", "goal": "Find distance.", "scenes": ["Multiply speed by time."], **empty, **changes}


def replying(*replies):
    """A stand-in for Copilot that gives each reply in turn, then repeats the last one."""
    return f"""
import json, pathlib, sys
log = pathlib.Path(sys.argv[1]).resolve().parents[2] / "calls.json"
calls = json.loads(log.read_text()) if log.exists() else []
log.write_text(json.dumps(calls + [open(sys.argv[1], encoding="utf-8").read()]))
replies = {list(replies)!r}
print(json.dumps(replies[min(len(calls), len(replies) - 1)]))
"""


@pytest.fixture
def writing(tmp_path):
    """Run the writer on lessons and return its final status and the prompts it sent."""

    def run(*lessons, chosen=None, replace=False, **options):
        helper = practice.Practice(tmp_path, lambda key: dict(title="Robots", lessons=list(lessons)))
        chosen = list(range(len(lessons))) if chosen is None else chosen
        helper.action("practice-write", dict(id=KEY, options=options, lessons=chosen, replace=replace))
        for _ in range(500):
            status = helper.action("practice-status", {"id": KEY})
            if not status["running"]:
                break
            time.sleep(0.02)
        assert not status["running"]
        assert not (helper.root / KEY).exists()
        log = helper.root / "calls.json"
        return status, json.loads(log.read_text()) if log.exists() else [], helper

    return run


def test_fills_only_what_is_missing_and_keeps_the_teachers_text(writing, agent):  # noqa: F811
    agent(replying(REPLY))
    done = {k: REPLY[k] for k in ("question", "answer", "alternative", "feedback")}
    status, prompts, helper = writing(
        lesson(),
        lesson(title="Mine", question="My own question?", answer="8 m"),
        lesson(title="Finished", **done, exercises=REPLY["exercises"]),
    )
    first, second = status["results"]
    assert first["question"] == done and first["exercises"][0]["id"] == "distance" and not first["problems"]
    assert second["question"] == {**done, "question": "My own question?"}
    assert len(prompts) == 2 and "Multiply speed by time." in prompts[0] and "My own question?" in prompts[1]
    # Replies wait until the editor has stored them.
    left = helper.action("practice-applied", {"id": KEY, "results": [first["id"]]})
    assert [r["id"] for r in left["results"]] == [second["id"]]


def test_mistakes_are_corrected_once_and_bad_code_is_never_applied(writing, agent):  # noqa: F811
    wrong = {**REPLY, "feedback": "2 * 4 = 9, so 8 m."}
    broken = {**REPLY, "exercises": [{**REPLY["exercises"][0], "solution": "def distance(:"}]}
    agent(replying(wrong, REPLY))
    status, prompts, _ = writing(lesson())
    assert status["results"][0]["question"]["feedback"] == REPLY["feedback"]
    assert len(prompts) == 2 and "should be 8" in prompts[1]
    agent(replying(broken))
    status, _, _ = writing(lesson())
    result = status["results"][0]
    assert result["question"]["answer"] == "8 m" and result["exercises"] == []
    assert "coding exercise could not be used" in result["problems"][0]


def test_a_lesson_without_a_suitable_exercise_says_so(writing, agent):  # noqa: F811
    agent(replying({**REPLY, "exercises": []}))
    status, prompts, _ = writing(lesson())
    assert "no coding exercise that suits" in status["results"][0]["problems"][0] and len(prompts) == 1
    assert not writing(lesson(), exercises="never")[0]["results"][0]["problems"]


def test_written_code_is_not_run(writing, agent, tmp_path):  # noqa: F811
    marker = tmp_path / "ran"
    code = f"open({str(marker)!r}, 'w')\n" + REPLY["exercises"][0]["solution"]
    agent(replying({**REPLY, "exercises": [{**REPLY["exercises"][0], "solution": code}]}))
    status, _, _ = writing(lesson())
    assert status["results"][0]["exercises"][0]["solution"] == code
    assert not marker.exists()


def test_problems_are_explained(writing, agent, monkeypatch):  # noqa: F811
    agent("print('Sorry.')")
    assert writing(lesson())[0]["failed"] == [0]
    agent("import sys; sys.exit('No authentication information found')")
    status, _, _ = writing(lesson(), lesson())
    assert "copilot login" in status["message"] and not status["failed"]
    with pytest.raises(ValueError, match="at least one scene"):
        writing(lesson(scenes=[" "]))
    with pytest.raises(ValueError, match="Choose a lesson"):
        writing(lesson(), chosen=[1])
    monkeypatch.setattr(writers, "copilot_ready", lambda: False)
    with pytest.raises(ValueError, match="copilot login"):
        writing(lesson())


def test_local_model_gets_the_lesson_and_can_be_stopped(tmp_path, monkeypatch, server, writing):  # noqa: F811
    monkeypatch.setattr(writers, "OLLAMA", server["url"] + "/api/chat")
    monkeypatch.setattr(writers, "copilot_command", lambda *_: pytest.fail("Copilot must not be used"))
    server["texts"] = [json.dumps({**REPLY, "exercises": []}), None]
    status, _, _ = writing(lesson(), provider="ollama", model="open-model", exercises="never")
    assert status["results"][0]["question"]["answer"] == "8 m"
    assert "Multiply speed by time." in server["requests"][0][1]["messages"][0]["content"]
    helper = practice.Practice(tmp_path, lambda key: dict(title="Robots", lessons=[lesson()]))
    options = dict(provider="ollama", model="open-model")
    helper.action("practice-write", dict(id=KEY, options=options, lessons=[0]))
    while len(server["requests"]) < 2:
        time.sleep(0.02)
    status = helper.action("practice-cancel", {"id": KEY})
    assert not status["running"] and not status["message"] and not status["results"]


def test_verifying_an_endless_loop_ends(monkeypatch):
    monkeypatch.setattr(streamlit_export, "VERIFY_TIMEOUT_S", 3)
    loop = {**REPLY["exercises"][0], "solution": "while True:\n    pass\n"}
    checked = streamlit_export.verify_exercise(loop)
    assert not checked["ok"] and "endless loop" in checked["problems"][0]


def test_fill_practice_in_the_editor(page, studio, agent):  # noqa: F811
    agent(replying(REPLY))
    page.get_by_text("Try a sample").click()
    panel = page.get_by_role("region", name="Fill practice with AI")
    for title in ("Braking", "Turning"):
        page.get_by_text("＋ Add lesson").click()
        page.get_by_label("Lesson title").fill(title)
        page.get_by_label("Learning goal").fill("Find distance.")
        assert panel.get_by_role("button", name="Fill this lesson").is_disabled()
        page.get_by_role("textbox", name="Scene 1").fill("Multiply speed by time.")
    # The sample lesson has a question but no coding exercise.
    panel.get_by_role("button", name="Fill all 3 unfinished lessons").click()
    panel.get_by_role("button", name="Write new practice").wait_for(timeout=20000)
    assert page.get_by_label("Correct answer").input_value() == "8 m"
    assert page.get_by_label("Exercise title").input_value() == "Compute the distance"
    page.get_by_text("Not verified.", exact=False).wait_for()
    page.get_by_role("button", name="Verify exercise").click()
    page.get_by_text("✓ Verified", exact=False).wait_for(timeout=20000)
    page.get_by_text("Saved locally").wait_for()
    page.reload()
    page.get_by_text("LESSON 3 OF 3").wait_for()
    assert page.get_by_label("Correct answer").input_value() == "8 m"
    page.get_by_role("button", name="1. How far", exact=False).click()
    assert page.get_by_label("Correct answer").input_value() == "6 metres"
    assert page.get_by_label("Exercise title").input_value() == "Compute the distance"
    page.get_by_text("Not verified.", exact=False).wait_for()


def test_editing_during_the_run_is_never_overwritten(page, studio, agent):  # noqa: F811
    agent("import time; time.sleep(2)\n" + replying(REPLY))
    page.get_by_text("New blank course").click()
    page.get_by_label("Lesson title").fill("Braking")
    page.get_by_role("textbox", name="Scene 1").fill("Multiply speed by time.")
    page.get_by_role("button", name="Fill this lesson").click()
    page.get_by_role("button", name="Stop writing").wait_for()
    page.get_by_label("Question", exact=True).fill("My own question?")
    page.get_by_text("you changed this lesson", exact=False).wait_for(timeout=20000)
    assert page.get_by_label("Question", exact=True).input_value() == "My own question?"
    assert page.get_by_label("Correct answer").input_value() == ""
    page.get_by_role("button", name="Fill this lesson").click()
    sync_api = pytest.importorskip("playwright.sync_api")
    sync_api.expect(page.get_by_label("Correct answer")).to_have_value("8 m", timeout=20000)
    assert page.get_by_label("Question", exact=True).input_value() == "My own question?"
    page.get_by_text("Undo", exact=True).click()
    assert page.get_by_label("Correct answer").input_value() == ""
