"""Quick course onboarding and data boundaries. No network or speech packages required."""

import json

import pytest

from course_kit import lesson_builder, quick_course
from course_kit.narration.tts import TTSSettings

EXAMPLE = {
    "title": "Steady speed",
    "goal": "Find distance from a steady speed and travel time.",
    "question": "How far does a train travel at 2 m/s for 3 s?",
    "answer": "6 m",
    "alternative": "5 m",
    "feedback": "Multiply speed by time: 2 m/s for 3 s gives 6 m.",
}


def reviewed():
    return dict(EXAMPLE, cues=[{"text": "The train travels six metres.", "pause": 0.5}])


def test_quick_draft(monkeypatch):
    def respond(prompt, model, *, schema):
        assert model == "test" and "teacher notes" in prompt
        assert schema["additionalProperties"] is False
        return json.dumps(dict(reviewed(), scenes=["One.", "Two.", "Three."], code="untrusted"))

    monkeypatch.setattr(lesson_builder, "request_text", respond)
    draft = quick_course.outline("teacher notes", "test")
    assert set(draft) == set(lesson_builder.FIELDS) | {"cues"}
    assert len(draft["cues"]) == 3
    with pytest.raises(ValueError, match="downloaded"):
        quick_course.outline("teacher notes", "model:cloud")
    monkeypatch.setattr(lesson_builder, "request_text", lambda *a, **kw: "{}")
    with pytest.raises(ValueError, match="incomplete"):
        quick_course.outline("teacher notes", "test")


def test_preview_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(quick_course, "runtime", lambda: None)
    monkeypatch.setattr(quick_course, "install", lambda: pytest.fail("unexpected installation"))
    with pytest.raises(ValueError, match="download"):
        quick_course.preview(reviewed(), "Heart")
    monkeypatch.setattr(quick_course, "runtime", lambda: True)
    monkeypatch.setattr(quick_course.kokoro_engine, "verify_assets", lambda *a: ["missing"])
    runs = []

    def command(root, action, *args, online=False):
        runs.append((root, action, online))
        assert TTSSettings.load(root).voice == "am_michael"
        if action == "Voice preview":
            out = root / "build/narration_preview"
            out.mkdir(parents=True)
            (out / "preview.wav").write_bytes(b"sample")

    monkeypatch.setattr(quick_course, "command", command)
    with pytest.raises(ValueError, match="download"):
        quick_course.preview(reviewed(), "Michael")
    assert not runs
    assert quick_course.preview(reviewed(), "Michael", allow_setup=True) == b"sample"
    assert [(a, b) for _, a, b in runs] == [("Voice setup", True), ("Voice preview", False)]
    assert not runs[0][0].exists()


def test_failed_build_keeps_project(tmp_path, monkeypatch):
    seen = []

    def command(root, action, *args):
        seen.append((root, action))
        if action == "Video rendering":
            raise RuntimeError("no renderer")

    monkeypatch.setattr(quick_course, "command", command)
    with pytest.raises(RuntimeError, match="no renderer"):
        quick_course.generate(reviewed(), "Bella", tmp_path, lambda *_: None)
    root = seen[0][0]
    assert [a for _, a in seen] == ["Narration", "Video rendering"]
    assert TTSSettings.load(root).voice == "af_bella"
    assert (root / "content/course.json").exists() and not (root / "site.zip").exists()
