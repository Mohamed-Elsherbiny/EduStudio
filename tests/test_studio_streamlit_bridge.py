"""Tests for multilingual voices, coding exercise verification, and My courses -> Streamlit app export."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

from course_kit import quick_course
from course_kit.studio import dashboard, planner, streamlit_export, videos
from course_kit.validate import validate_course

pytest_plugins = ("test_dashboard",)

SAMPLE_EXERCISE = {
    "id": "dist_calc",
    "title": "Compute robot distance",
    "prompt": "Implement distance(speed, time) returning speed * time.",
    "starter": "def distance(speed, time):\n    # TODO\n    return 0\n",
    "solution": "def distance(speed, time):\n    return speed * time\n",
    "tests": "def test_distance():\n    assert distance(2, 3) == 6\n    assert distance(0, 5) == 0\n",
    "packages": [],
}

SAMPLE_COURSE = {
    "title": "Robots in motion",
    "lessons": [
        {
            "chapter": "Measuring motion",
            "title": "How far will the robot go?",
            "goal": "Predict distance from speed and time.",
            "scenes": [
                "A robot travels at a steady 2 metres per second.",
                "Multiply speed by time to find the total distance.",
            ],
            "question": "How far does it travel in 3 seconds?",
            "answer": "6 metres",
            "alternative": "5 metres",
            "feedback": "2 metres per second times 3 seconds equals 6 metres.",
            "exercises": [SAMPLE_EXERCISE],
        },
        {
            "chapter": "",
            "title": "Average speed",
            "goal": "Find speed from distance and time.",
            "scenes": [
                "Divide distance by elapsed time to find average speed.",
                "Ten metres in two seconds gives five metres per second.",
            ],
            "question": "What is the speed for 12 metres in 4 seconds?",
            "answer": "3 m/s",
            "alternative": "8 m/s",
            "feedback": "12 divided by 4 is 3 metres per second.",
            "exercises": [],
        },
    ],
}


def test_french_voice_project_configuration(tmp_path: Path):
    draft = {
        "title": "Mouvement",
        "goal": "Calculer la distance.",
        "question": "Quelle distance en 3 secondes ?",
        "answer": "6 m",
        "alternative": "5 m",
        "feedback": "2 fois 3 font 6.",
        "cues": [{"text": "Le robot avance à deux mètres par seconde.", "pause": 0.5}],
    }
    root = quick_course.make_project(draft, tmp_path, "Siwis (French)")
    tts_data = json.loads((root / "content/narration_tts.json").read_text(encoding="utf-8"))
    course_data = json.loads((root / "content/course.json").read_text(encoding="utf-8"))
    assert tts_data["voice"]["name"] == "ff_siwis"
    assert tts_data["voice"]["lang_code"] == "f"
    assert tts_data["g2p"]["engine"] == "espeak-ng"
    assert course_data["language"] == "fr"
    assert validate_course(root) == []


def test_verify_exercise_passes_and_rejects_broken():
    ok = streamlit_export.verify_exercise(SAMPLE_EXERCISE)
    assert ok["ok"] is True
    assert ok["solution"]["passed"] is True
    assert ok["solution"]["score"] == 1
    assert ok["starter"]["passed"] is False

    # Starter that already passes all tests must fail verification.
    broken = {**SAMPLE_EXERCISE, "starter": SAMPLE_EXERCISE["solution"]}
    res = streamlit_export.verify_exercise(broken)
    assert res["ok"] is False
    assert any("starter" in p.lower() for p in res["problems"])

    # Invalid Python syntax must fail before execution.
    bad_syntax = {**SAMPLE_EXERCISE, "solution": "def distance(:\n"}
    res_syn = streamlit_export.verify_exercise(bad_syntax)
    assert res_syn["ok"] is False
    assert res_syn["solution"] is None


def test_build_streamlit_course_includes_exercises_and_videos(tmp_path: Path):
    # Stage a pre-rendered video for lesson 0 in the expected Studio video cache layout.
    video_root = tmp_path / "video"
    key = videos.lesson_key(SAMPLE_COURSE["lessons"][0])
    src = video_root / key / "course"
    (src / "assets/video/part01").mkdir(parents=True)
    (src / "assets/captions/part01").mkdir(parents=True)
    (src / "assets/video/part01/S01.mp4").write_bytes(b"fake-mp4")
    (src / "assets/captions/part01/S01.vtt").write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nHi\n", encoding="utf-8")
    (src / "assets/video/part01/S01_timing.json").write_text(
        json.dumps({"chapter_id": "S01", "duration": 1.0, "cues": []}), encoding="utf-8"
    )

    dest = tmp_path / "exported_course"
    summary = streamlit_export.build_streamlit_course(SAMPLE_COURSE, dest, video_root=video_root, language="en")
    assert summary["chapters"] == 2
    assert summary["videos"] == 1
    assert summary["exercises"] == 1
    assert validate_course(dest) == []
    assert (dest / "streamlit_app.py").is_file()
    assert (dest / "assets/video/part01/S01.mp4").read_bytes() == b"fake-mp4"
    lesson = json.loads((dest / "content/part01/lesson.json").read_text(encoding="utf-8"))
    assert lesson["chapters"][0]["exercises"][0]["id"] == "dist_calc"
    assert "exercises" not in lesson["chapters"][1]

    # Reuse the same cached video in another part and check playback metadata.
    moved = {**SAMPLE_COURSE["lessons"][0], "chapter": "Later"}
    first = {**SAMPLE_COURSE["lessons"][1], "chapter": "Earlier"}
    streamlit_export.build_streamlit_course({**SAMPLE_COURSE, "lessons": [first, moved]}, dest, video_root=video_root)
    timing = json.loads((dest / "assets/video/part02/S02_timing.json").read_text(encoding="utf-8"))
    assert (timing["part_id"], timing["chapter_id"], timing["scene_class"]) == ("part02", "S02", "GuidedLessonS02")


def test_dashboard_exercise_check_and_streamlit_export(tmp_path: Path, studio):
    from urllib.request import Request, urlopen

    url, ws = studio
    headers = {"origin": url, "x-studio": ws.token, "content-type": "application/json"}

    def post(path, payload):
        request = Request(url + path, data=json.dumps(payload).encode(), headers=headers)
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    created = post("/create", {"course": {**SAMPLE_COURSE, "language": "fr"}})
    course_id = created["id"]

    checked = post("/exercise-check", {"exercise": SAMPLE_EXERCISE})
    assert checked["ok"] is True

    exported = post("/streamlit-export", {"id": course_id})
    assert exported["chapters"] == 2
    assert exported["exercises"] == 1
    assert exported["download"].startswith("/download/")

    archive = tmp_path / "downloaded.zip"
    with urlopen(url + exported["download"], timeout=30) as resp:
        assert resp.status == 200
        archive.write_bytes(resp.read())
    with zipfile.ZipFile(archive) as zf:
        names = set(zf.namelist())
        assert "streamlit_app.py" in names
        assert "content/course.json" in names
        assert "content/part01/lesson.json" in names
        assert b"manim-course-kit @ git+https://" in zf.read("requirements.txt")
        assert json.loads(zf.read("content/course.json"))["language"] == "fr"


def test_preview_survives_an_export_and_another_studio(tmp_path: Path, monkeypatch):
    running = set()
    monkeypatch.setattr(
        streamlit_export.learner, "start", lambda root: running.add(root) or {"url": "http://localhost"}
    )
    monkeypatch.setattr(streamlit_export.learner, "stop", running.discard)
    monkeypatch.setattr(streamlit_export.learner, "status", lambda root: {"url": ""} if root in running else None)
    key = {"id": "a" * 32}
    first, second = (streamlit_export.StreamlitApps(tmp_path, lambda _: SAMPLE_COURSE, {}) for _ in range(2))
    first.action("streamlit-preview", key)
    first.action("streamlit-export", key)
    second.close()
    assert first.action("streamlit-status", key)["running"]
    first.close()
    assert not first.action("streamlit-status", key)["running"]


def test_closing_another_studio_keeps_rendering(tmp_path: Path, monkeypatch):
    stopped = []
    first, second = (videos.Videos(tmp_path, lambda _: SAMPLE_COURSE, {}) for _ in range(2))
    monkeypatch.setattr(videos.Videos, "stop", lambda self, folder: stopped.append(folder))
    monkeypatch.setattr(videos, "setup_needed", lambda voice: False)
    monkeypatch.setattr(videos, "worker_command", lambda job: [sys.executable, "-c", ""])
    first.action("video-make", {"id": "a" * 32, "lessons": [0], "voice": "Heart", "quality": "draft"})
    second.close()
    assert not stopped
    first.close()
    assert stopped == [tmp_path / "Studio/video" / ("a" * 32)]


def test_planned_course_language():
    chapter = dict(
        title="La vitesse", objective="Calculer la distance", key_idea="Multiplier par le temps.", example=""
    )
    plan = dict(title="Le mouvement", parts=[dict(title="", chapters=[chapter])])
    assert planner.to_course(plan, {})["language"] == "fr"
    assert planner.to_course(plan, {}, "en")["language"] == "en"
    english = dict(chapter, title="Speed", objective="Find the distance", key_idea="Multiply by the time.")
    assert planner.to_course(dict(title="Motion", parts=[dict(title="", chapters=[english])]), {})["language"] == "en"


def test_planner_check_lesson_handles_coding_exercises():
    raw = {
        "scenes": ["Scene one explains speed.", "Scene two multiplies speed by time."],
        "question": "Distance for 2 m/s over 3 s?",
        "answer": "6 m",
        "alternative": "5 m",
        "feedback": "2 times 3 equals 6.",
        "exercises": [SAMPLE_EXERCISE, {"id": "bad", "title": "Broken", "tests": "not python("}],
    }
    cleaned = planner.check_lesson(raw)
    assert len(cleaned["exercises"]) == 1
    assert cleaned["exercises"][0]["id"] == "dist_calc"
    assert planner.Options().exercises == "auto"


def test_dashboard_bind_port_falls_back_when_busy():
    import socket

    with socket.socket() as holder, socket.socket() as contender:
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        busy_port = holder.getsockname()[1]
        chosen = dashboard._bind_port(contender, busy_port)
        assert chosen != busy_port
        assert chosen > 0


def test_dashboard_bind_port_at_the_end_of_the_range():
    import socket

    with socket.socket() as holder, socket.socket() as contender:
        try:
            holder.bind(("127.0.0.1", 65535))
        except OSError:
            pass  # Already in use, which is what this test needs.
        assert 0 < dashboard._bind_port(contender, 65535) < 65535


def test_multi_part_export_launches_with_unique_chapters(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    second = {**SAMPLE_COURSE["lessons"][1], "chapter": "Part two"}
    course = {**SAMPLE_COURSE, "lessons": [SAMPLE_COURSE["lessons"][0], second]}
    dest = tmp_path / "course"
    streamlit_export.build_streamlit_course(course, dest)
    assert validate_course(dest) == []
    assert (dest / "content/part02/narration/S02.json").is_file()
    monkeypatch.setenv("COURSE_ROOT", str(dest))
    app = AppTest.from_file(str(dest / "streamlit_app.py")).run(timeout=30)
    assert not app.exception


def test_pdf_fallback_without_markitdown(tmp_path, monkeypatch):
    from course_kit.factory import ingest

    monkeypatch.setitem(sys.modules, "markitdown", None)
    monkeypatch.setattr(ingest.shutil, "which", lambda tool: "pdftotext")

    def convert(command, **kwargs):
        assert command[-2:] == [str(tmp_path / "lecture.pdf"), "-"]
        assert kwargs["check"] and kwargs["timeout"] == 60
        return ingest.subprocess.CompletedProcess(command, 0, stdout="Lesson 1 · مقدمة".encode())

    monkeypatch.setattr(ingest.subprocess, "run", convert)
    assert ingest._convert_markitdown(tmp_path / "lecture.pdf") == "Lesson 1 · مقدمة"
