# Robot position estimation · Course Kit 2.0

This standalone Streamlit Community Cloud sample contains a video, captions, a prediction, practice, a reflection and a knowledge check. It uses the public robot example and the v2 runtime. No accounts or database credentials are bundled.

## Launch

Select repository Mohamed-Elsherbiny/manim-course-kit, branch deploy/robot-v2, main file streamlit_app.py and Python 3.12. Leave Secrets empty for guest practice. Open the first chapter to play the video. For a local preview install requirements.txt and run streamlit run streamlit_app.py.

## Optional enrolled classroom

Follow the [classroom guide](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v2.0.0/docs/classroom.md) to initialize a separate database and configure the provider. Add the following settings alongside the classroom database URL and authentication settings. Use real verified provider identifiers. Keep all private settings in Streamlit Secrets.

```toml
[[classroom.reviewers.robot_staging]]
issuer = "https://accounts.google.com"
subject = "REPLACE_WITH_TEACHER_SUBJECT"

[[classroom.courses.robot_staging.students]]
issuer = "https://accounts.google.com"
subject = "REPLACE_WITH_STUDENT_SUBJECT"
cohort = "Lab A"

[classroom.courses.robot_staging]
save_progress = true
save_drafts = true
navigation_bar = true
pass_percent = 70
edition = "2"

[classroom.courses.robot_staging.weights]
"part01/S01/reflection" = 100
```

A student submits a reflection for a percentage grade. Reviewers return feedback and the learner can open Grades to download a personal completion record. The example uses explicit enrollment. The repository itself is public, so use only public lesson content.
