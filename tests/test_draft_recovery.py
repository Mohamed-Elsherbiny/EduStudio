"""Learner recovery keeps the current draft and immutable submission snapshot intact."""

from streamlit.testing.v1 import AppTest

from course_kit.classroom.service import Classroom, Database, Identity

LEARNER = Identity("issuer", "learner")


def _script(room):
    return (
        "import streamlit as st\n"
        "from course_kit.classroom.service import Classroom, Database, Identity\n"
        "from course_kit.classroom.ui import SubmissionControls\n"
        f"room = Classroom(Database({str(room.database.location)!r}), 'demo')\n"
        "control = SubmissionControls(room, Identity('issuer', 'learner'), save_drafts=True)\n"
        "item = 'demo/D01/reflection'\n"
    )


def test_draft_conflict_preserves_local_edits_and_loads_only_by_choice(tmp_path):
    db = Database(tmp_path / "drafts.sqlite")
    db.migrate()
    room = Classroom(db, "demo")
    script = _script(room) + (
        "draft_key = control.key(item) + ':draft'\n"
        "st.session_state.setdefault(draft_key, control.restore(item))\n"
        "answer = st.text_area('Reflection', key=draft_key)\n"
        "control.autosave(item, answer)\n"
    )
    first, second = [AppTest.from_string(script).run() for _ in range(2)]
    first.text_area[0].set_value("Saved in first tab").run()
    second.text_area[0].set_value("Unsaved work from second tab").run()
    assert not second.exception
    assert "newer draft" in second.warning[0].value.lower()
    assert second.text_area[0].value == "Unsaved work from second tab"
    assert room.draft(LEARNER, "demo/D01/reflection") == ("Saved in first tab", 1)
    reload_button = next(b for b in second.button if b.label == "Load newer saved draft")
    reload_button.click().run()
    assert not second.exception
    assert second.text_area[0].value == "Saved in first tab"
    assert room.draft(LEARNER, "demo/D01/reflection") == ("Saved in first tab", 1)
    second.text_area[0].set_value("Revised after loading").run()
    assert room.draft(LEARNER, "demo/D01/reflection") == ("Revised after loading", 2)


def test_submission_response_loss_can_retry_the_same_snapshot(tmp_path, monkeypatch):
    db = Database(tmp_path / "work.sqlite")
    db.migrate()
    room = Classroom(db, "demo")
    original = Classroom.submit
    seen = []

    def interrupted(self, viewer, work_id, item, version, answer):
        seen.append((work_id, version, answer))
        result = original(self, viewer, work_id, item, version, answer)
        if len(seen) == 1:
            raise OSError("simulated lost response after commit")
        return result

    monkeypatch.setattr(Classroom, "submit", interrupted)
    app = AppTest.from_string(
        _script(room)
        + (
            "if st.button('Preview'):\n"
            "    control.preview(item, {'prompt': 'Reflect'}, 'Reviewed answer')\n"
            "control.confirm(item)\n"
        )
    ).run()
    app.button[0].click().run()
    confirm = next(b for b in app.button if b.label == "Confirm submission")
    confirm.click().run()
    assert not app.exception
    assert "reviewed answer is still here" in app.warning[0].value
    assert app.code[0].value == "Reviewed answer"
    assert len(room.mine(LEARNER)) == 1
    next(b for b in app.button if b.label == "Confirm submission").click().run()
    assert not app.exception
    assert app.success and "Submission saved" in app.success[0].value
    assert len(room.mine(LEARNER)) == 1
    assert seen[0] == seen[1]
