import os

import pytest

from course_kit.classroom import grader
from course_kit.classroom.results import certificate, policy, report, results
from course_kit.classroom.service import Classroom, Database, Identity

A = Identity("test", "alice")
B = Identity("test", "bob")
T = Identity("test", "teacher")
WEIGHTS = {"lab": 60, "quiz": 40}


@pytest.fixture
def room(tmp_path):
    db = Database(tmp_path / "grades.sqlite")
    db.migrate()
    return Classroom(db, "demo", frozenset({T}), {A: "one", B: "two"})


def test_weighted_results_and_reversal(room):
    from streamlit.runtime.secrets import AttrDict

    assert policy(AttrDict({"weights": WEIGHTS})) == (WEIGHTS, 70)
    assert policy({"weights": WEIGHTS}) == (WEIGHTS, 70)
    for bad in [{"q": 99}, {"q": -20, "a": 120}, {"q": float("nan")}]:
        with pytest.raises(ValueError):
            policy({"weights": bad})
    room.submit(A, "1", "lab", "v", "answer")
    room.add_feedback(T, A, "1", "100", "OK")
    room.submit(A, "2", "quiz", "v", "answer")
    assert results(A, room.mine(A), room.feedback(A), WEIGHTS)[1] is None
    room.add_feedback(T, A, "2", "25%", "Partly correct")
    assert results(A, room.mine(A), room.feedback(A), WEIGHTS)[1] == 70
    first = certificate(room, A, "<Test>", "2026", WEIGHTS, 70)
    assert b"&lt;Test&gt;" in first and first == certificate(room, A, "<Test>", "2026", WEIGHTS, 70)
    with pytest.raises(PermissionError):
        certificate(room, B, "Test", 1, WEIGHTS, 70)
    with pytest.raises(PermissionError):
        report(room, A, WEIGHTS)
    metrics, export = report(room, T, WEIGHTS)
    assert len(metrics) == 2 and "70.0" in export and "bob" in export
    room.add_feedback(T, A, "2", "0", "Correction")
    with pytest.raises(PermissionError):
        certificate(room, A, "Test", 1, WEIGHTS, 70)


def test_worker_results(room, monkeypatch):
    room.submit(A, "id", "lab", "v", "source")
    plan = {"course": "demo", "items": {"lab": {"version": "v", "cases": [{"probe": "p", "expected": [[1.0, 2.0]]}]}}}
    monkeypatch.setattr(grader, "run_case", lambda *_: [[1.0, 2.0]])
    assert grader.batch(room, T, plan, "test")["graded"] == 1
    assert not room.feedback(A)
    with pytest.raises(PermissionError):
        grader.batch(room, A, plan, "test", apply=True)
    grader.batch(room, T, plan, "test", apply=True)
    assert room.feedback(A)[A, "id"][0][0] == "100"
    assert grader.batch(room, T, plan, "test", apply=True)["skipped"] == 1
    monkeypatch.setattr(grader, "run_case", lambda *_: [[0.0, 2.0]])
    grader.batch(room, T, plan, "test", apply=True, regrade=True)
    assert room.feedback(A)[A, "id"][-1][0] == "0"

    def fail(*args):
        raise TimeoutError

    monkeypatch.setattr(grader, "run_case", fail)
    assert grader.batch(room, T, plan, "test", apply=True, regrade=True)["pending"] == 1
    assert len(room.feedback(A)[A, "id"]) == 2
    assert not grader.matches([float("nan")], [0])
    assert not grader.matches([[1]], [1])


@pytest.mark.skipif(not os.getenv("KIT_GRADER_IMAGE"), reason="requires a dedicated Docker engine")
def test_real_worker():
    image = os.environ["KIT_GRADER_IMAGE"]
    source = "def square(x): return x*x"
    assert grader.matches(grader.run_case(image, source, "outputs=[square(3)]"), [9])
    with pytest.raises(RuntimeError):
        grader.run_case(image, "raise ValueError()", "outputs=[0]")
    with pytest.raises(RuntimeError):
        grader.run_case(image, "while True: pass", "outputs=[0]")


def test_attempt_limit_retries(room):
    from dataclasses import replace

    capped = replace(room, attempt_limits={"lab": 1})
    assert capped.submit(A, "1", "lab", "v", "first")
    assert not capped.submit(A, "1", "lab", "v", "first")
    with pytest.raises(TimeoutError):
        capped.submit(A, "2", "lab", "v", "another")
    assert capped.submit(B, "1", "lab", "v", "independent")


def test_external_first_upload(tmp_path, monkeypatch):
    import shutil
    from pathlib import Path

    from course_kit import deploy_cli, hosting
    from course_kit.studio import delivery

    root = tmp_path / "course"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples/classroom", root)
    (root / "cloud").mkdir()
    (root / "cloud/requirements.txt").write_text("streamlit")
    (root / "cloud/streamlit_app.py").write_text(deploy_cli.ENTRY)
    (root / "streamlit_app.py").write_text(delivery.APP)
    calls = []
    monkeypatch.setattr(hosting.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    monkeypatch.setattr(hosting, "verify", lambda path, url: calls.append(url))
    hosting.publish(root, "example", "https://cdn.example", False)
    assert not calls and not (root / hosting.MANIFEST).exists()
    hosting.publish(root, "example", "https://cdn.example", True)
    assert calls[1].startswith("https://cdn.example/course-kit/")
    _, data = delivery.snapshot(root, "owner/demo")
    assert hosting.MANIFEST in data and not any(k.endswith(".mp4") for k in data)
    (root / "assets/video/part01/S01.mp4").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Media changed"):
        delivery.snapshot(root, "owner/demo")
