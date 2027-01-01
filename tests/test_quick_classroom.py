import tempfile
from pathlib import Path
from types import SimpleNamespace

import streamlit as st
from streamlit.testing.v1 import AppTest

from course_kit import quick_course
from course_kit.classroom.service import Database
from course_kit.deploy_cli import ENTRY
from course_kit.registry import load_course
from course_kit.studio.class_setup import proposal

EXAMPLE = {
    "title": "Steady speed",
    "goal": "Find distance from a steady speed and travel time.",
    "question": "How far does a train travel at 2 m/s for 3 s?",
    "answer": "6 m",
    "alternative": "5 m",
    "feedback": "Multiply speed by time: 2 m/s for 3 s gives 6 m.",
}


def test_quick_classroom(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        parent = Path(d)
        root = quick_course.generate(
            dict(EXAMPLE, alternative="14 m", cues=[dict(text="The estimate is eleven metres.", pause=0.5)]),
            "Bella",
            parent,
            lambda *_: None,
            video=False,
        )
        assert (root / "site.zip").is_file()
        for path, body in proposal(root).items():
            if path != "uv.lock":
                (root / path).write_text(body)
        (root / "cloud").mkdir()
        entry = root / "cloud/streamlit_app.py"
        entry.write_text(ENTRY)
        db = Database(parent / "class.db")
        db.migrate()
        cid = load_course(root).course_id
        monkeypatch.setattr(
            st,
            "secrets",
            {
                "auth": {},
                "classroom": {
                    "database_url": str(db.location),
                    "courses": {
                        cid: {
                            "save_progress": True,
                            "save_drafts": True,
                            "navigation_bar": True,
                            "weights": {"part01/S01/reflection": 100},
                        }
                    },
                    "reviewers": {cid: [dict(issuer="issuer", subject="teacher")]},
                },
            },
        )
        monkeypatch.setenv("COURSE_ROOT", str(root))

        def login(subject):
            monkeypatch.setattr(
                st, "user", SimpleNamespace(to_dict=lambda: dict(iss="issuer", sub=subject, is_logged_in=True))
            )
            app = AppTest.from_file(str(entry), default_timeout=15).run()
            assert not app.exception and not any(r.key == "course_role" for r in app.radio)
            if subject != "teacher":
                app.radio(key="nav_page_part01").set_value("S01").run()
                assert not app.exception
            return app

        a = login("a")
        next(b for b in a.button if b.label == "Grades").click().run()
        a.button(key="assignment_part01/S01/reflection").click().run()
        assert a.radio(key="nav_page_part01").value == "S01" and not a.exception
        a.text_area[-1].set_value("first answer").run()
        next(b for b in a.button if b.label == "Preview reflection").click().run()
        next(b for b in a.button if b.label == "Confirm submission").click().run()
        assert not a.exception
        assert login("b").text_area[-1].value == ""
        assert login("a").text_area[-1].value == "first answer"
        t = login("teacher")
        assert t.title[0].value == "Instructor review"
        assert t.code[0].value == "first answer"
        t.text_input[0].set_value("80")
        t.text_area[0].set_value("Check units")
        next(b for b in t.button if b.label == "Save feedback").click().run()
        a = login("a")
        a.checkbox(key="mine_" + cid).check().run()
        assert any("Check units" in x.value for x in a.text)
        next(b for b in a.button if b.label == "Grades").click().run()
        assert not a.exception and a.metric[0].value == "80.00%"
        assert any(b.label == "Download completion record" for b in a.get("download_button"))
