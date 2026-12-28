"""Instructor-only review controls."""

from collections import Counter

import streamlit as st

from .assessment import summary
from .results import percentage, report
from .service import Identity


def instructor_page(room, viewer, *, weights=None, threshold=70):
    rows = room.review(viewer)
    history = room.feedback(viewer, all_students=True)
    st.title("Instructor review")
    st.caption(f"Course · {room.course}")
    roster = room.roster(viewer)
    configured = room.students.union(room.cohorts)
    attempts = Counter(Identity(row[0], row[1]) for row in rows)
    active, submitted, waiting = st.columns(3)
    active.metric("Students who submitted", len(attempts))
    submitted.metric("Attempts", len(rows))
    waiting.metric("Awaiting feedback", sum(not history.get((Identity(a, b), work)) for a, b, work, *_ in rows))
    if weights:
        metrics, export = report(room, viewer, weights)
        st.download_button("Download weighted results", export, "results.csv", "text/csv")
        if metrics:
            st.table(metrics)
            for metric in metrics:
                if metric["Graded"] >= 5 and metric["Mean (%)"] < threshold:
                    st.info(
                        f"{metric['Activity']} · Mean below {threshold:g}% across {metric['Graded']} grades. "
                        "Review common errors and consider adding a worked example before this activity."
                    )
    st.download_button("Download all grades", room.gradebook(viewer), "gradebook.csv", "text/csv")
    with st.expander("Export submitted work"):
        st.caption("Includes all submitted answers and feedback for this course. Store the file privately.")
        st.download_button(
            "Download submissions and feedback",
            room.gradebook(viewer, include_answers=True),
            "submissions.csv",
            "text/csv",
        )
    with st.expander("Cohort statistics"):
        st.table(summary(room, viewer))
    cohorts = sorted(set(room.cohorts.values()))
    cohort = st.selectbox("Cohort", cohorts, index=None) if cohorts else None
    filtered = sorted(
        (student for student in roster if not cohort or room.cohorts.get(student) == cohort),
        key=lambda student: (student.issuer, student.subject),
    )
    with st.expander("Enrollment roster", expanded=True):
        st.caption("Configured enrollment and known prior submitters; not a provider account directory.")
        st.metric("Configured learners", sum(student in configured for student in filtered))
        st.table(
            [
                {
                    "Learner": f"{student.subject} ({student.issuer})",
                    "Cohort": room.cohorts.get(student, "Unassigned"),
                    "Enrollment": "Configured" if student in configured else "Prior submissions",
                    "Attempts": attempts[student],
                    "Status": "Submitted" if attempts[student] else "Not submitted",
                }
                for student in filtered
            ]
        )
    pending = st.checkbox("Awaiting feedback only", value=True)
    student = st.selectbox(
        "Student",
        [(student.issuer, student.subject) for student in filtered],
        index=None,
        format_func=lambda pair: f"{pair[1]} ({pair[0]})",
    )
    question = st.selectbox("Question", sorted({row[3] for row in rows}), index=None)
    count = 0
    for issuer, subject, work, item, version, answer, created in rows:
        owner = Identity(issuer, subject)
        notes = history.get((owner, work), [])
        if pending and notes or cohort and room.cohorts.get(owner) != cohort:
            continue
        if student and (issuer, subject) != student or question and question != item:
            continue
        count += 1
        with st.container(border=True):
            st.text(f"{subject} · {item}")
            st.caption(f"{created} · Version {version[:10]}")
            st.code(answer, language=None)
            for grade, comment, date in notes:
                st.text(f"{date} · {grade}\n{comment}")
            suggestion = ""
            if item in room.suggestions:
                try:
                    suggestion = room.suggestions[item](answer)
                except (ValueError, TypeError, ArithmeticError):
                    st.caption("No automatic check available. Review manually.")
                if suggestion:
                    st.text(f"Advisory only · {suggestion}")
            with st.form(f"feedback_{issuer}_{subject}_{work}", clear_on_submit=True):
                rubric = room.rubrics.get(item)
                grade = st.selectbox("Grade", rubric) if rubric else st.text_input("Grade")
                comment = st.text_area("Feedback")
                confirmed = not suggestion or st.checkbox("I reviewed the suggestion and chose the grade")
                if st.form_submit_button("Save feedback"):
                    if not confirmed:
                        st.warning("Review the suggestion first.")
                    elif weights and item in weights and percentage(grade) is None:
                        st.warning("Use a percentage from 0 to 100 for this activity.")
                    elif comment.strip():
                        room.add_feedback(viewer, owner, work, grade, comment)
                        st.rerun()
                    else:
                        st.warning("Enter a comment.")
    if not count:
        st.info("No submissions match these filters.")
