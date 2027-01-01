import pytest

from course_kit.lesson_builder import create
from course_kit.studio import class_setup as setup

EXAMPLE = {
    "title": "Steady speed",
    "goal": "Find distance from a steady speed and travel time.",
    "question": "How far does a train travel at 2 m/s for 3 s?",
    "answer": "6 m",
    "alternative": "5 m",
    "feedback": "Multiply speed by time: 2 m/s for 3 s gives 6 m.",
}


def lesson(tmp_path):
    return create(dict(EXAMPLE, alternative="14 m", cues=[dict(text="Look.", pause=0.5)]), tmp_path)


def test_upgrade(tmp_path, monkeypatch):
    root = lesson(tmp_path)
    old = (root / "content/course.json").read_bytes()
    plan = setup.proposal(root)

    def lock(*args, cwd, **kwargs):
        (cwd / "uv.lock").write_text("locked")

    monkeypatch.setattr(setup.subprocess, "run", lock)
    setup.apply(root, plan)
    assert not setup.proposal(root)
    assert old == (root / "content/course.json").read_bytes()
    assert "classroom_hooks" in (root / "streamlit_app.py").read_text()
    with pytest.raises(ValueError):
        setup.apply(root, plan)


def test_lock_failure(tmp_path, monkeypatch):
    root = lesson(tmp_path)
    plan = setup.proposal(root)

    def fail(*a, **kw):
        raise OSError()

    monkeypatch.setattr(setup.subprocess, "run", fail)
    with pytest.raises(ValueError, match="lock dependencies"):
        setup.apply(root, plan)
    assert setup.proposal(root) == plan
