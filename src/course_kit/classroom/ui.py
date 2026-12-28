"""Optional OIDC and email sign-in controls for the Streamlit application."""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from uuid import uuid4

import streamlit as st

from course_kit.ui.code_runner import code_runner

from .results import certificate, results
from .results import policy as grade_policy
from .review import instructor_page
from .service import Classroom, Identity, identity


def _activities(course):
    from course_kit.registry import load_part

    catalog = {}
    for part in course.parts:
        for ch in load_part(part, course.root).chapters:
            base = f"{part}/{ch.id}"
            catalog[base + "/reflection"] = (part, ch.id, ch.title + " · Reflection")
            for ex in ch.exercises:
                catalog[base + "/code/" + ex["id"]] = (part, ch.id, ch.title + " · " + ex["title"])
    return catalog


def _open_task(course_id, part, chapter):
    st.session_state["nav_part"] = part
    st.session_state[f"nav_page_{part}"] = chapter
    st.session_state[f"grades_{course_id}"] = False
    st.session_state[f"mine_{course_id}"] = False


def _schedule(course, room, rows):
    activities = _activities(course)
    last = datetime.max.replace(tzinfo=UTC)
    rows.sort(key=lambda row: room.deadlines.get(row["Activity"], last))
    upcoming = []
    for row in rows:
        item = row["Activity"]
        due = room.deadlines.get(item)
        row["Due"] = due.isoformat(timespec="minutes") if due else "Open"
        if item in activities:
            part, cid, title = activities[item]
            row["Activity"] = title
            if row["Status"] == "Missing":
                if due and due < datetime.now(UTC):
                    row["Status"] = "Overdue"
                else:
                    upcoming.append((part, cid, title, item))
    if upcoming:
        st.subheader("To do")
        for part, cid, title, item in upcoming:
            st.button(
                title,
                key=f"assignment_{item}",
                on_click=_open_task,
                args=(course.course_id, part, cid),
                icon=":material/arrow_forward:",
            )
    st.table(rows)


def account_page(room: Classroom, course, *, provider=None, viewer=None, settings=None) -> bool:
    if room.course != course.course_id:
        raise ValueError("Classroom configuration belongs to a different course.")
    if provider is None:
        viewer = identity(st.user.to_dict())
    if viewer is None:
        if provider:
            provider.login()
        else:
            st.button("Sign in", on_click=st.login, type="primary")
    else:
        settings = settings or {}
        weights, threshold = grade_policy(settings)
        st.sidebar.caption(f"Signed in as {room.role(viewer)}")
        st.sidebar.button("Sign out", on_click=provider.logout if provider else st.logout)
        if room.role(viewer) == "instructor" and st.sidebar.checkbox(
            "Instructor review", value=True, key="review_home"
        ):
            instructor_page(room, viewer, weights=weights, threshold=threshold)
            return True
        if settings.get("navigation_bar"):

            def select(destination):
                st.session_state[f"mine_{course.course_id}"] = destination == "feedback"
                if weights:
                    st.session_state[f"grades_{course.course_id}"] = destination == "grades"

            columns = st.columns(3 if weights else 2)
            columns[0].button("Lesson", on_click=select, args=("lesson",), width="stretch")
            columns[1].button("Feedback", on_click=select, args=("feedback",), width="stretch")
            if weights:
                columns[2].button("Grades", on_click=select, args=("grades",), width="stretch")
        if weights and st.sidebar.checkbox("Grades and completion", key=f"grades_{course.course_id}"):
            st.title("Grades and completion")
            rows, total = results(viewer, room.mine(viewer), room.feedback(viewer), weights)
            _schedule(course, room, rows)
            st.caption(f"Your latest attempt counts. Complete every graded activity and earn {threshold:g}% overall.")
            if total is None:
                st.info("Your final grade will appear once every activity has a numeric grade.")
            else:
                st.metric("Course grade", f"{total:.2f}%")
                if total >= threshold:
                    st.success("Course completed")
                    record = certificate(room, viewer, course.title, settings.get("edition", "1"), weights, threshold)
                    st.download_button("Download completion record", record, "completion.html", "text/html")
            return True
        if st.sidebar.checkbox("My submissions", key=f"mine_{course.course_id}"):
            st.title("My submissions")
            rows = room.mine(viewer)
            history = room.feedback(viewer)
            attempts = Counter(row[1] for row in rows)
            activities = _activities(course) if hasattr(course, "parts") else {}
            if not rows:
                st.info("No submissions yet.")
            for work, item, version, answer, created in rows:
                name = activities[item][2] if item in activities else item
                st.subheader(f"{name} · Attempt {attempts[item]}")
                attempts[item] -= 1
                st.caption(f"{created} · Version {version[:10]}")
                st.code(answer, language=None)
                if not history.get((viewer, work)):
                    st.caption("Submitted · Awaiting instructor feedback")
                for grade, comment, date in reversed(history.get((viewer, work), [])):
                    st.text(f"{date} · {grade}\n{comment}")
            return True
    return False


def reviewers(config: dict, course_id: str) -> frozenset[Identity]:
    return frozenset(Identity(entry["issuer"], entry["subject"]) for entry in config.get(course_id, []))


def classroom_session():
    """Resolve one authenticated identity per render, including catalog access checks."""
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        config = st.secrets.get("classroom", {})
    except StreamlitSecretNotFoundError:
        return {}, None, None
    provider = None
    if config and "email_codes" in config:
        from .email_codes import EmailCodes

        settings = config["email_codes"]
        provider = EmailCodes(settings["project"], settings["publishable_key"], settings.get("allow_signup", False))
    if config and not provider and "auth" not in st.secrets:
        raise ValueError("Classroom sign-in settings are incomplete.")
    if not config:
        return {}, None, None
    viewer = provider.viewer() if provider else identity(st.user.to_dict())
    return config, provider, viewer


def classroom_hooks(course, *, session=None, suggestions=None):
    """Call from the course entry point before run(). Missing configuration keeps guest mode."""
    from functools import partial

    from course_kit.ui.extensions import AppHooks

    from .service import Database

    config, provider, viewer = classroom_session() if session is None else session
    if not config:
        return AppHooks()
    db = Database(config["database_url"])
    policy = config.get("courses", {}).get(course.course_id, {})
    enrollment = {Identity(row["issuer"], row["subject"]): row.get("cohort") for row in policy.get("students", [])}
    if any(cohort is not None and not isinstance(cohort, str) for cohort in enrollment.values()):
        raise ValueError("A student cohort must be a name or omitted.")
    cohorts = {student: cohort for student, cohort in enrollment.items() if cohort and cohort.strip()}
    deadlines = {item: datetime.fromisoformat(value) for item, value in policy.get("deadlines", {}).items()}
    if viewer in cohorts:
        extensions = policy.get("cohort_deadlines", {}).get(cohorts[viewer], {})
        deadlines.update({item: datetime.fromisoformat(value) for item, value in extensions.items()})
    if any(deadline.tzinfo is None for deadline in deadlines.values()):
        raise ValueError("Classroom deadlines require a time zone.")
    room = Classroom(
        db,
        course.course_id,
        reviewers(config.get("reviewers", {}), course.course_id),
        cohorts,
        deadlines,
        policy.get("rubrics", {}),
        suggestions or {},
        policy.get("attempt_limits", {}),
        students=frozenset(enrollment),
    )
    account = partial(account_page, room, provider=provider, viewer=viewer, settings=policy)
    access = (course.course_id, viewer, room.role(viewer))
    if viewer is None:
        return AppHooks(account_page=account, classroom_access=access)
    controls = SubmissionControls(room, viewer, save_drafts=policy.get("save_drafts", False))
    return AppHooks(
        classroom_access=access,
        account_page=account,
        editor=controls.editor,
        after_exercise=controls.exercise,
        after_chapter=controls.reflection,
        progress=controls.progress if policy.get("save_progress", False) else None,
    )


class SubmissionControls:
    def __init__(self, room, viewer, *, save_drafts=False):
        self.save_drafts = save_drafts
        self.room = room
        self.viewer = viewer

    def progress(self, course):
        from course_kit.registry import load_part
        from course_kit.ui import state

        cache = self.key("completion")
        if cache not in st.session_state:
            st.session_state[cache] = self.room.progress(self.viewer)
        saved = st.session_state[cache]
        for part in course.parts:
            for chapter in load_part(part).chapters:
                if (
                    self.save_drafts
                    and st.session_state.get("nav_part") == part
                    and st.session_state.get(f"nav_page_{part}") == chapter.id
                    and self.room.role(self.viewer) == "learner"
                ):
                    location = f"{part}/{chapter.id}"
                    if st.session_state.get(self.key("@last")) != location:
                        _, revision = self.room.draft(self.viewer, "@last")
                        try:
                            self.room.save_draft(self.viewer, "@last", location, revision)
                            st.session_state[self.key("@last")] = location
                        except ValueError:
                            pass
                key = chapter.completion_key
                state.init(key, saved.get(key, False))
                done = st.session_state[key]
                if done != saved.get(key, False):
                    self.room.save_progress(self.viewer, key, done)
                    saved[key] = done

    def key(self, item):
        return f"work:{self.room.course}:{self.viewer.issuer}:{self.viewer.subject}:{item}"

    def restore(self, item, default=""):
        if not self.save_drafts:
            return default
        key = self.key(item) + ":saved"
        if key not in st.session_state:
            st.session_state[key] = self.room.draft(self.viewer, item)
        body, revision = st.session_state[key]
        return body if revision else default

    def reload_draft(self, item):
        """Explicitly replace this editor with the latest saved draft, before widgets render."""
        try:
            body, revision = self.room.draft(self.viewer, item)
        except Exception:
            st.session_state[self.key(item) + ":reload_error"] = True
            return
        st.session_state[self.key(item) + ":saved"] = (body, revision)
        draft_key = self.key(item) + ":draft"
        if draft_key in st.session_state:
            st.session_state[draft_key] = body
        generation = self.key(item) + ":editor_generation"
        st.session_state[generation] = st.session_state.get(generation, 0) + 1
        st.session_state.pop(self.key(item) + ":event", None)
        st.session_state.pop(self.key(item), None)  # cancel an unconfirmed snapshot, not any submitted work

    def _preserve_draft(self, item, body):
        st.download_button(
            "Download my unsaved draft", body, "unsaved-draft.txt", "text/plain", key=self.key(item) + ":download"
        )

    def autosave(self, item, body):
        if not self.save_drafts:
            return
        key = self.key(item) + ":saved"
        previous, revision = st.session_state[key]
        if st.session_state.pop(self.key(item) + ":reload_error", False):
            st.warning("Could not load the saved draft. Your current edits are still here.")
        if previous != body:
            try:
                revision = self.room.save_draft(self.viewer, item, body, revision)
            except ValueError:
                st.warning("A newer draft exists. Your current edits have not been saved or overwritten.")
                self._preserve_draft(item, body)
                st.caption(
                    "Keep a copy first. Loading the saved draft replaces local edits "
                    "and cancels an unconfirmed preview."
                )
                st.button(
                    "Load newer saved draft", key=self.key(item) + ":reload", on_click=self.reload_draft, args=(item,)
                )
                return
            except Exception:
                st.warning("Draft could not be saved. Keep this page open and retry.")
                self._preserve_draft(item, body)
                st.button("Retry save", key=self.key(item) + ":retry")
                return
            st.session_state[key] = (body, revision)
        if revision:
            st.caption("Draft saved · Separate from submitted work")

    def preview(self, item, question, answer):
        if not answer.strip():
            st.warning("Enter an answer before submitting.")
            st.session_state.pop(self.key(item), None)
            return
        version = hashlib.sha256(json.dumps(question, sort_keys=True).encode()).hexdigest()
        st.session_state[self.key(item)] = (str(uuid4()), version, answer)

    def confirm(self, item):
        key = self.key(item)
        pending = st.session_state.get(key)
        if not pending:
            return
        work_id, version, answer = pending
        if limit := self.room.attempt_limits.get(item):
            try:
                used = sum(row[1] == item for row in self.room.mine(self.viewer))
                st.caption(f"{max(0, limit - used)} of {limit} submission attempts left")
            except Exception:
                st.caption("Attempts remaining are unavailable; confirmation will still check the limit.")
        st.caption("Review the exact answer that will be saved.")
        st.code(answer, language=None)
        if st.button("Confirm submission", key=f"confirm_{work_id}"):
            try:
                self.room.submit(self.viewer, work_id, item, version, answer)
            except TimeoutError as error:
                st.warning(str(error))
                return
            except ValueError:
                st.warning("The submission conflicts with a saved record. Cancel and review a new submission.")
                return
            except Exception:
                st.warning(
                    "Could not confirm the submission. Your reviewed answer is still here. "
                    "Check access or retry this confirmation; it will not create a duplicate."
                )
                return
            del st.session_state[key]
            st.success("Submission saved. Find your answer and feedback in My submissions.")
        elif st.button("Cancel", key=f"cancel_{work_id}"):
            del st.session_state[key]
            st.rerun()

    def editor(self, course, ch, ex, **kwargs):
        st.caption("Run tests to practice. Submit opens a preview. Only confirmation sends your code for review.")
        kwargs["labels"] = {**kwargs["labels"], "snapshot": "Submit"}
        item = f"{ch.part_id}/{ch.id}/code/{ex['id']}"
        if deadline := self.room.deadlines.get(item):
            st.caption(f"Due {deadline.isoformat(timespec='minutes')}")
        # Never restore another account's sessionStorage after logout.
        scope = st.session_state.setdefault("_editor_scope", str(uuid4()))
        if generation := st.session_state.get(self.key(item) + ":editor_generation", 0):
            scope += f":draft-{generation}"
        kwargs["storage_key"] = scope + ":" + kwargs["storage_key"]
        kwargs["key"] = scope + ":" + kwargs["key"]
        kwargs["code"] = self.restore(item, kwargs["code"])
        value = code_runner(**kwargs)
        if isinstance(value, dict) and value.get("event") and isinstance(value.get("code"), str):
            self.autosave(item, value["code"])
        event_key = self.key(item) + ":event"
        if isinstance(value, dict) and value.get("action") == "submit" and value.get("event"):
            if value["event"] != st.session_state.get(event_key) and isinstance(value.get("code"), str):
                self.preview(item, ex, value["code"])
                st.session_state[event_key] = value["event"]
        return value

    def exercise(self, course, ch, ex):
        self.confirm(f"{ch.part_id}/{ch.id}/code/{ex['id']}")

    def reflection(self, part, ch):
        from course_kit.registry import project_root

        path = project_root() / "content" / "submissions.json"
        if not path.is_file():
            return
        question = json.loads(path.read_text(encoding="utf-8"))["chapters"].get(ch.id)
        if not question:
            return
        item = f"{part.part_id}/{ch.id}/reflection"
        st.subheader("Written reflection")
        if deadline := self.room.deadlines.get(item):
            st.caption(f"Due {deadline.isoformat(timespec='minutes')}")
        for criterion in question.get("criteria", []):
            st.write(criterion)
        draft_key = self.key(item) + ":draft"
        st.session_state.setdefault(draft_key, self.restore(item))
        answer = st.text_area(question["prompt"], key=draft_key)
        self.autosave(item, answer)
        if st.button("Preview reflection", key=self.key(item) + ":preview"):
            self.preview(item, question, answer)
        self.confirm(item)
