"""Public sample without settings. Configured classrooms require explicit enrollment."""

from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from course_kit.classroom.ui import classroom_session
from course_kit.registry import course_context, load_course
from course_kit.ui.app import run
from course_kit.ui.catalog import Course, run_catalog
from course_kit.ui.extensions import AppHooks


def activity(activity_id):
    st.text_area("Write your reasoning here for practice.", key=activity_id)


root = Path(__file__).resolve().parent
try:
    configured = "classroom" in st.secrets
except StreamlitSecretNotFoundError:
    configured = False

if configured:
    if not classroom_session()[0]:
        st.error("Classroom sign-in is incomplete. Contact your instructor.")
        st.stop()
    run_catalog([Course(root, activity, access="enrolled")], title="Robot classroom")
else:
    with course_context(root):
        course = load_course()
        run(activity, hooks=AppHooks(classroom_access=(course.course_id, None, "anonymous")))
