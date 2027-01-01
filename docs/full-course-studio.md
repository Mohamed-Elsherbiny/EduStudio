# Complete courses · from teaching material to a hosted course

Use this workflow for a course folder with interactive labs, custom animations, sign-in, submissions or grades. For lessons with practice, coding exercises and narrated videos, [My courses](course-library.md) is quicker and its [Streamlit export](course-library.md#publish-the-streamlit-app) can also be hosted.

**Start with one chapter.** Pick one learning objective and one question that shows whether students met it. Preview it locally before setting up hosting. You can stop at the preview and return to publishing later.

| Access | Prepare before publishing |
| --- | --- |
| `guest` for open practice | A new empty private GitHub repository and a Streamlit Community Cloud account. Skip the database and classroom settings. |
| `signed_in` or `enrolled` for submissions and results | The same hosting setup, plus an isolated Supabase or PostgreSQL project, sign-in settings and test accounts for each role. |

You create the provider accounts, enter secrets privately and launch the app in Community Cloud. Keep the teaching source checkout separate from the learner deployment repository. Never point a pilot at a production database.

## Build and preview

Prefer a browser? [My courses](course-library.md#animated-course) creates, revises and builds the same kind of course without a terminal. Continue below at **Package and publish**.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and extract the [development ZIP](https://github.com/Mohamed-Elsherbiny/EduStudio/archive/refs/heads/main.zip). The factory needs the GitHub Copilot CLI (`copilot login`).

1. In the extracted folder create the course and its first chapter. To continue from **My courses**, choose **Download course material** there and put the Markdown file in the materials folder.

   ```bash
   uv run --extra factory edustudio new /path/to/materials ../my-course
   ```

2. Open the course folder. Check the outline, the questions and the answer keys, ask for changes, then build the rest. Commit before `revise` and `build`: they edit the course directly.

   ```bash
   cd ../my-course
   uv run edustudio revise "Use shorter scenes in chapter 1"
   uv run edustudio build
   uv run edustudio progress
   ```

3. Check the content and preview the learner app. Videos are optional, but a chapter needs its video, captions and timing together.

   ```bash
   uv run edustudio validate
   uv run edustudio media plan
   uv run streamlit run streamlit_app.py
   ```

You can also run these commands from **Tools** in Studio. Start it with `--edit --course ../my-course`.

## Package and publish

Before enabling sign-in, follow the [Supabase security recommendations](supabase-security.md). Test the login and recovery flows on staging first.

4. For a classroom, configure sign-in, reviewers, enrollment and grading in private settings first. Follow [classroom setup](classroom.md), then preview and apply the database migrations.

   ```bash
   uv run edustudio deploy guide --classroom https://my-course.streamlit.app
   uv run edustudio deploy database --classroom https://my-course.streamlit.app
   ```

5. Export the locked runtime requirements. If `uv.lock` refers to a local editable dependency, change it to a released package or an accessible Git revision first.

   ```bash
   uv run edustudio deploy prepare
   ```

6. Create the deployment ZIP. The command validates the course and lists every included file. Use `--access guest`, `signed_in` or `enrolled`.

   ```bash
   uv run edustudio deploy package --access guest --output ../my-course.zip
   ```

   To publish several courses as one portal, repeat `--lesson FOLDER`. They need distinct course IDs and the same locked requirements.

7. Review the list. Extract the ZIP at the root of a new, empty, **private** GitHub repository and push it.
8. In [Community Cloud](https://share.streamlit.io/) create an app from that repository with Python 3.12 and the main file printed by the command: `cloud/streamlit_app.py`, or `streamlit_app.py` for a portal. Copy classroom settings into its private Secrets.
9. Check the hosted app in a signed-out window. For a classroom also test one reviewer and two synthetic learners before inviting students.

To publish later changes from a connected course repository, use the [reviewed update workflow](streamlit-cloud.md).

## Runtime publication boundary

The snapshot includes content JSON, allowed runtime files in src/data, images, local
MP4s with matching captions/timing (or approved externally hosted media), the locked
runtime requirements and a generated catalog entry with the selected access policy.
It excludes authoring Git history, raw source documents, narration audio caches,
private settings and external grading plans. Review all included data and code:
automated credential checks are not a guarantee of confidentiality. Local media may
not exceed GitHub's file limit; the bounded package is at most 250 MB of input files.
Only public media is supported by the existing external hosting workflow.

## Acceptance and release gate

- [ ] From a fresh installation, build a two-part course with at least two chapters and a lab.
- [ ] Export and unpack the runtime package; install only its runtime requirements and launch it.
- [ ] Verify guest opens a course and enrolled denies an anonymous/non-enrolled identity.
- [ ] Provision isolated storage; test submissions, persistence, grading, feedback and certificates
  with one instructor and two synthetic learners, including denial of cross-learner access.
- [ ] Publish to a new private repository; Community Cloud starts on the verified revision.
- [ ] Verify caption playback, restart, backup and rollback.

See [deployment pilot](deployment-wizard-pilot.md) for the staging checklist and
[roadmap](../ROADMAP.md) for release priorities. A passing package unit test is not a hosted pilot.
