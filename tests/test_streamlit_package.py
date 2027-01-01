import io
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from course_kit.classroom.service import Database
from course_kit.distribution import digest
from course_kit.hosting import MANIFEST
from course_kit.lesson_builder import PLAYER, create
from course_kit.registry import course_context, load_part
from course_kit.studio.delivery import package
from course_kit.ui.app import media_timing

EXAMPLE = {
    "title": "Steady speed",
    "goal": "Find distance from a steady speed and travel time.",
    "question": "How far does a train travel at 2 m/s for 3 s?",
    "answer": "6 m",
    "alternative": "5 m",
    "feedback": "Multiply speed by time: 2 m/s for 3 s gives 6 m.",
}


@pytest.fixture
def lesson(tmp_path):
    root = tmp_path / "robot"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples/classroom", root)
    (root / "streamlit_app.py").write_text(PLAYER)
    (root / ".streamlit").mkdir()
    (root / ".streamlit/secrets.toml").write_text("private")
    (root / "answers.sqlite").write_text("private")
    return root


def extract(root, tmp_path):
    out = tmp_path / "deployed"
    with ZipFile(io.BytesIO(package(root))) as archive:
        assert not any(n.startswith(".streamlit") or "sqlite" in n for n in archive.namelist())
        assert b"@v2.0.1" in archive.read("cloud/requirements.txt")
        archive.extractall(out)
    return out / "cloud/streamlit_app.py"


def test_package_without_video(tmp_path, monkeypatch):
    root = create(dict(EXAMPLE, alternative="14 m", cues=[dict(text="Look.", pause=0.5)]), tmp_path)
    entry = extract(root, tmp_path)
    monkeypatch.setattr(st, "secrets", {})
    monkeypatch.setenv("COURSE_ROOT", str(tmp_path / "wrong-course"))
    app = AppTest.from_file(str(entry), default_timeout=15).run()
    assert not app.exception
    assert not any(r.key == "course_role" for r in app.radio)
    app.radio(key="nav_page_part01").set_value("S01").run()
    assert not app.exception and app.text_area


def test_hosted_teacher_and_student(lesson, tmp_path, monkeypatch):
    url = "https://cdn.example.org/video.mp4"
    with course_context(lesson):
        ch = load_part("part01").chapter("S01")
        record = dict(
            video=digest(ch.video_path), captions=digest(ch.caption_path), timing=digest(ch.timing_path), url=url
        )
        (lesson / MANIFEST).write_text(json.dumps({"part01/S01": record}))
        ch.video_path.unlink()
        assert media_timing(ch)["duration"] > 0
    entry = extract(lesson, tmp_path)
    db = Database(tmp_path / "test.sqlite")
    db.migrate()
    settings = {
        "database_url": str(db.location),
        "reviewers": {"robot_staging": [dict(issuer="issuer", subject="teacher")]},
    }
    monkeypatch.setattr(st, "secrets", dict(auth={}, classroom=settings))
    for role in ("teacher", "student"):
        monkeypatch.setattr(
            st, "user", SimpleNamespace(to_dict=lambda role=role: dict(is_logged_in=True, iss="issuer", sub=role))
        )
        app = AppTest.from_file(str(entry), default_timeout=15).run()
        assert not app.exception
        if role == "teacher":
            app.checkbox(key="review_home").uncheck().run()
        app.radio(key="nav_page_part01").set_value("S01").run()
        assert not app.exception
        if role == "teacher":
            assert any(url in str(el.proto) for el in app.get("iframe"))
        else:
            assert app.get("video")[0].proto.url == url


def test_reject_incomplete_media_and_custom_app(lesson):
    (lesson / "assets/video/part01/S01.mp4").unlink()
    with pytest.raises(ValueError):
        package(lesson)
    (lesson / "streamlit_app.py").write_text("custom")
    with pytest.raises(ValueError, match="Custom"):
        package(lesson)


def test_package_catalog(lesson, tmp_path, monkeypatch):
    from course_kit.cli import main

    second = create(dict(EXAMPLE, alternative="14 m", cues=[dict(text="Look.", pause=0.5)]), tmp_path)
    archive = tmp_path / "app.zip"
    args = [
        "deploy",
        "package",
        "--lesson",
        str(lesson),
        "--lesson",
        str(second),
        "--access",
        "enrolled",
        "--output",
        str(archive),
    ]
    assert main(args) == 0
    assert main(args) == 1
    dest = tmp_path / "extracted"
    with ZipFile(archive) as z:
        z.extractall(dest)
    entry = dest / "cloud/streamlit_app.py"
    monkeypatch.setattr(st, "secrets", {})
    app = AppTest.from_file(str(entry), default_timeout=15).run()
    assert not app.exception and not app.button and not app.get("video")
    db = Database(tmp_path / "db.sqlite")
    db.migrate()
    student = dict(issuer="issuer", subject="learner", cohort="A")
    config = {"database_url": str(db.location), "courses": {"robot_staging": {"students": [student]}}}
    monkeypatch.setattr(st, "secrets", dict(auth={}, classroom=config))
    monkeypatch.setattr(
        st, "user", SimpleNamespace(to_dict=lambda: dict(is_logged_in=True, iss="issuer", sub="learner"))
    )
    app.run()
    assert not app.exception
    assert [b.key for b in app.button if (b.key or "").startswith("catalog_open_")] == ["catalog_open_robot_staging"]
    app.button(key="catalog_open_robot_staging").click().run()
    assert not app.exception and not any(r.key == "course_role" for r in app.radio)
    archive.unlink()
    args[5] = str(lesson)
    assert main(args) == 1 and not archive.exists()
