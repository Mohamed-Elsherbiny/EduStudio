import streamlit as st
from course_kit.ui.app import run


def activity(activity_id):
    st.text_area("Write your reasoning", key="notes_" + activity_id)


from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course

from course_kit.ui.extensions import AppHooks

course = load_course()
hooks = classroom_hooks(course)
if hooks.classroom_access is None:
    hooks = AppHooks(classroom_access=(course.course_id, None, "anonymous"))
run(activity, hooks=hooks)
