"""One trusted Streamlit entry point for several independently authored courses."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

import streamlit as st

from course_kit.classroom.service import Classroom, Database, Identity
from course_kit.classroom.ui import classroom_hooks, classroom_session, reviewers
from course_kit.registry import course_context, load_course, load_part
from course_kit.ui.app import run


@dataclass(frozen=True)
class Course:
    root: str | Path
    render_lab: Callable[[str], None]
    access: Literal["guest", "signed_in", "enrolled"] = "enrolled"


def _allowed(access, course_id, config, viewer):
    if access == "guest":
        return True
    if viewer is None:
        return False
    if access == "signed_in" or viewer in reviewers(config.get("reviewers", {}), course_id):
        return True
    students = config.get("courses", {}).get(course_id, {}).get("students", [])
    return any(Identity(row["issuer"], row["subject"]) == viewer for row in students)


def _switch(course_id=None, viewer=None, destination=None):
    # Reusing a chapter ID must never revive another course's editor, progress or review state.
    state = st.session_state
    session = state.get("_email_session")
    state.clear()
    if session:
        state["_email_session"] = session
    if course_id is not None:
        state["_catalog_course"] = course_id
        state["_catalog_viewer"] = viewer
        if destination:
            part, chapter = destination
            state["nav_part"] = part
            state[f"nav_page_{part}"] = chapter


def run_catalog(courses: Iterable[Course], *, title: str = "Course catalog") -> None:
    """Render a trusted list of course folders. Recheck enrollment before every lesson render."""
    entries = catalog_entries(courses)
    session = classroom_session()
    config, provider, viewer = session
    visible = {key: pair for key, pair in entries.items() if _allowed(pair[1].access, key, config, viewer)}
    selected = st.session_state.get("_catalog_course")
    if selected in visible and st.session_state.get("_catalog_viewer") == viewer:
        spec, entry = visible[selected]
        with course_context(spec.root):
            hooks = classroom_hooks(spec, session=session)
            if not config:
                hooks = replace(hooks, classroom_access=(spec.course_id, None, "anonymous"))

            def account(course):
                st.button("All courses", key="catalog_home", on_click=_switch, icon=":material/school:")
                st.sidebar.caption("Switching clears unsaved work.")
                return bool(hooks.account_page and hooks.account_page(course))

            run(entry.render_lab, hooks=replace(hooks, account_page=account))
        return
    if selected is not None:
        _switch()
    st.set_page_config(page_title=title, layout="wide")
    st.title(title)
    if config:
        if viewer:
            st.sidebar.button("Sign out", on_click=provider.logout if provider else st.logout)
        elif provider:
            provider.login()
        else:
            st.button("Sign in", on_click=st.login, type="primary")
    if not visible:
        if viewer:
            st.info(
                "This account has no courses yet. Ask your instructor to add you, or sign out to use another account."
            )
        elif config:
            st.info("Sign in to see your courses and saved work.")
        else:
            st.info("This classroom requires sign-in. Ask the instructor to finish setting up access.")
    for key, (spec, _entry) in visible.items():
        with st.container(border=True):
            st.subheader(spec.title)
            st.caption(" · ".join(spec.parts.values()))
            label, destination = "Open course", None
            if viewer and viewer in reviewers(config.get("reviewers", {}), key):
                label = "Review submissions"
            elif viewer and config.get("courses", {}).get(key, {}).get("save_progress"):
                room = Classroom(Database(config["database_url"]), key)
                saved = room.progress(viewer)
                with course_context(spec.root):
                    chapters = [ch for part in spec.parts for ch in load_part(part).chapters]
                remaining = [ch for ch in chapters if not saved.get(ch.completion_key)]
                done = len(chapters) - len(remaining)
                if chapters:
                    st.progress(done / len(chapters), text=f"{done} of {len(chapters)} chapters complete")
                if remaining:
                    policy = config.get("courses", {}).get(key, {})
                    last = room.draft(viewer, "@last")[0] if policy.get("save_drafts") else ""
                    target = next((ch for ch in remaining if f"{ch.part_id}/{ch.id}" == last), remaining[0])
                    destination = (target.part_id, target.id)
                    label = "Continue learning" if done or last else "Start learning"
                    st.write(target.title)
                else:
                    label = "Review course"
            st.button(
                label,
                key=f"catalog_open_{key}",
                on_click=_switch,
                args=(key, viewer, destination),
                type="primary",
                icon=":material/arrow_forward:",
            )


def load_catalog(path: str | Path):
    """Read trusted author configuration. Resolve course roots relative to the manifest."""
    import tomllib
    from importlib import import_module

    manifest = Path(path).resolve()
    with manifest.open("rb") as stream:
        data = tomllib.load(stream)
    courses = []
    for row in data.get("courses", []):
        if set(row) - {"root", "labs", "access"}:
            raise ValueError("Unknown catalog field. Use root, labs and access.")
        root = (manifest.parent / row["root"]).resolve()
        if not root.is_relative_to(manifest.parent):
            raise ValueError("Course roots must be within the catalog folder.")
        with course_context(root):
            renderer = import_module(row["labs"]).render_lab
        courses.append(Course(root, renderer, row.get("access", "enrolled")))
    return data.get("title", "Course catalog"), courses


def run_manifest(path: str | Path) -> None:
    """Start a catalog from a trusted local TOML file."""
    title, courses = load_catalog(path)
    run_catalog(courses, title=title)


def catalog_entries(courses: Iterable[Course]):
    entries = {}
    for entry in courses:
        spec = load_course(Path(entry.root).resolve())
        if not isinstance(spec.course_id, str) or not spec.course_id.strip() or spec.course_id in entries:
            raise ValueError("Each catalog course needs a distinct, nonempty course_id.")
        if entry.access not in ("guest", "signed_in", "enrolled") or not callable(entry.render_lab):
            raise ValueError("Invalid catalog access mode or lab renderer.")
        entries[spec.course_id] = (spec, entry)
    if not entries:
        raise ValueError("Add at least one course to the catalog.")
    return entries
