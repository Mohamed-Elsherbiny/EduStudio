"""Generated classroom settings and instructor roster include learners with no work."""

import csv
import io
import tomllib
from types import SimpleNamespace

import pytest

from course_kit.classroom.results import report
from course_kit.classroom.service import Classroom, Identity
from course_kit.classroom.ui import classroom_hooks
from course_kit.studio.private_settings import email_settings

PROJECT = "abcdefghijklmnopqrst"
ISSUER = f"https://{PROJECT}.supabase.co/auth/v1"
TEACHER = Identity(ISSUER, "12345678-1234-1234-1234-123456789abc")
LEARNER = Identity(ISSUER, "abcdefab-1234-1234-1234-123456789abc")
EMPTY = Identity(ISSUER, "abcdefab-1234-1234-1234-abcdefabcdef")
PRIOR = Identity(ISSUER, "prior")
OTHER = Identity(ISSUER, "other-course")


def _room(tmp_path):
    # Exercise the actual settings generator without connecting to a provider.
    uri = f"postgresql://postgres.{PROJECT}:test-only@aws-0-eu.pooler.supabase.com/postgres"
    config = tomllib.loads(
        email_settings(
            "demo", PROJECT, uri, "sb_publishable_fake", TEACHER.subject, [LEARNER.subject, EMPTY.subject]
        ).decode()
    )["classroom"]
    config["courses"]["demo"]["students"][0]["cohort"] = "lab"
    config["database_url"] = str(tmp_path / "classroom.sqlite")
    hooks = classroom_hooks(SimpleNamespace(course_id="demo"), session=(config, None, TEACHER))
    room = hooks.account_page.args[0]
    room.database.migrate()
    return room


def test_generated_enrollment_without_cohort_and_roster_scope(tmp_path):
    room = _room(tmp_path)
    assert room.students == {LEARNER, EMPTY}
    assert room.cohorts == {LEARNER: "lab"}
    assert room.roster(TEACHER) == {LEARNER, EMPTY}
    room.submit(LEARNER, "1", "lab", "v", "answer")
    room.add_feedback(TEACHER, LEARNER, "1", "0", "Reviewed")
    room.submit(PRIOR, "2", "lab", "v", "awaiting feedback")
    Classroom(room.database, "other", frozenset({TEACHER})).submit(OTHER, "1", "lab", "v", "private")
    assert room.roster(TEACHER) == {LEARNER, EMPTY, PRIOR}
    with pytest.raises(PermissionError):
        room.roster(LEARNER)
    with pytest.raises(PermissionError):
        room.roster(None)
    with pytest.raises(PermissionError):
        Classroom(room.database, "demo").roster(TEACHER)
    with pytest.raises(PermissionError):
        report(room, LEARNER, {"lab": 100})
    metrics, export = report(room, TEACHER, {"lab": 100})
    assert metrics == [
        {"Activity": "lab", "Graded": 1, "Outstanding": 2, "Missing": 1, "Awaiting grade": 1, "Mean (%)": 0.0}
    ]
    rows = {row["student"]: row for row in csv.DictReader(io.StringIO(export))}
    assert rows[LEARNER.subject]["score"] == "0.0"
    assert rows[EMPTY.subject]["status"] == "Missing" and rows[EMPTY.subject]["score"] == ""
    assert rows[PRIOR.subject]["status"] == "Awaiting grade"
    assert OTHER.subject not in rows


def test_instructor_roster_can_select_a_learner_without_submissions(tmp_path):
    from streamlit.testing.v1 import AppTest

    room = _room(tmp_path)
    app = AppTest.from_string(
        "from course_kit.classroom.service import Classroom, Database, Identity\n"
        "from course_kit.classroom.review import instructor_page\n"
        f"teacher = Identity({ISSUER!r}, {TEACHER.subject!r})\n"
        f"learner = Identity({ISSUER!r}, {EMPTY.subject!r})\n"
        f"room = Classroom(Database({str(room.database.location)!r}), 'demo', frozenset({{teacher}}), "
        "students=frozenset({learner}))\n"
        "instructor_page(room, teacher, weights={'lab': 100})"
    ).run()
    assert not app.exception
    roster = next(metric for metric in app.metric if metric.label == "Configured learners")
    assert roster.value == "1"
    students = next(box for box in app.selectbox if box.label == "Student")
    assert any(EMPTY.subject in option for option in students.options)
