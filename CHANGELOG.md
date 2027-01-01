# Changelog

## Unreleased

- Videos draw the things the narration names. A lesson video shows up to three pictures per scene, each when its word is
  spoken. Animated courses use `self.picture("ship")` from a library of 268 pictures (`course-kit pictures`), and a course
  can add its own in `assets/pictures`. Common objects such as a car, a ship or a person are drawn from Manim shapes
  with parts that move. The rest use ready-made artwork. Make a lesson video again, or use `revise` on a course, to get them.

- The factory measures each rendered scene and sends overlapping labels, arrows through text and clipped content back to
  Copilot before the chapter is finished. What remains is listed in the factory report. `quality` reports lines through
  text as `crossed` and text on a picture as `covered`. A visual review starts from new notes and must describe every frame.
- `self.picture("ship", view="above")` and `view="behind"` show a ship, and an airplane, for heading and roll.

## 3.0.0rc1 · Instructor preview

Back up the course workspace before switching. In a separate checkout with Python 3.12, run
`uv run --locked --no-dev --extra factory --extra classroom edustudio studio --edit`.
Use My courses in place of the old authoring launchers. To roll back, reopen the backup with the previous installation.
Keep existing hosted classrooms on their current revision until staging and recovery checks pass.

- Lesson review checks explicit calculations in answers as well as narration, prompts and explanations.
  Review the mathematics before publication. Symbolic expressions and general proofs require instructor review.

- EduStudio is one React and FastAPI app. The Streamlit authoring workspace, `studio --full`, `studio --legacy` and
  the **Full Course Studio** launchers are gone, with `studio_command`, `studio_environment`, `COURSES_ENV`,
  `EDIT_ENV` and `APP` of `course_kit.studio.launch`. Course folders and learner apps are unchanged.
- **My courses** builds animated courses with the course factory: plan, first chapter, change requests, remaining
  chapters and 1080p videos, without a terminal ([guide](docs/course-library.md#animated-course)).
- New courses install PyTorch below 2.16, which removed a function that Kokoro's dependencies need. In an existing
  course set `"torch>=2.6,<2.16"` in `pyproject.toml` and run `uv lock`.
- `revise` no longer fails its checks when narration changes: the template's media test skips a video that is out of
  date until the factory renders it again. Copy `tests/test_content.py` to existing courses with `copier update`.
- After `revise`, `build --quality final` renders the changed parts in 1080p again. A stopped revision or visual review
  no longer leaves an outdated video marked as done.
- Guided publishing is replaced by `deploy package`, which now accepts complete multi-chapter courses and portals.
- **My courses** writes practice and coding exercises, sets a course language (English or French) with a French
  voice, and previews and exports a Streamlit app that is ready to host.
- The new `studio` extra installs Studio with document conversion. `factory` includes it.
- `studio --library DIR` or `COURSE_KIT_STUDIO_LIBRARY` selects the library folder. Without `--edit`, Studio lists
  the supplied courses.
- A busy port no longer stops Studio. Closing one Studio leaves the previews and videos of another running.

## 2.0.1 · Streamlit deployment

- Download a ready-to-extract Quick lesson app in Studio or combine several courses with `course-kit deploy package`.
- Restrict guest catalog navigation to learner activities. Keep sign-in and assignment shortcuts in the main view.
- Retain timing and instructor slides for external videos. Keep the current identity and course when resetting practice.
- [Setup and migration](docs/v2.md).

## 2.0.0 · Classroom edition

- Route connected courses by verified account. Add draft recovery, main-page navigation, grading rules, weighted CSV and printable completion records.
- Introduce the EKF importer, isolated numerical grading pilot and public video hosting. See [setup, migration and limitations](docs/v2.md).

## 1.1.0rc2 · Classroom preview

Connected classrooms now determine the teaching view from verified reviewer grants. Instructors land in review with counts for students, attempts and unanswered submissions. Learners can return to the first incomplete chapter in a progress-enabled catalog. Standalone preview retains the role switch. See [upgrade steps](docs/preview.md).

## 1.1.0rc1 · GitHub preview

Try Guided Studio with manual chat mode, reusable illustrations, scene duplication and undo, caption previews and recording review. Explore the learning cards and practice prompts. The source archive includes read-only checks for migration, publication, offline narration and external media. See [installation and limitations](docs/preview.md).

## 1.0.0 · Stable core on GitHub

- Pin newly generated courses to the GitHub release. See [installation and migration](docs/v1.md).
- Align caption geometry, add a separate instructor submission export and freeze the v1 compatibility contract.
- Verify six paired drafts, Moodle import, the upgrade render, browser playback and disposable Supabase Auth.
- Track experimental hosted and provider integrations under 1.1.

## 1.0.0rc1 · GitHub prerelease

- Optional classroom and catalog support, deployment planning and recovery.
- Canva and Manim storyboards, scientific figures, frame review and Studio controls.
- Learner predictions, transcript evidence, instructor metrics and distribution tools.
- See the [release guide](docs/release.md) for migration steps and outstanding verification.

## 0.3.0

- Coding exercises (ADR 0010): an optional chapter field `exercises`, available in every strategy,
  adds a **Code it** step. Learners write Python that runs in their browser (Pyodide), see its
  output and plots, and check it against exercise tests, with hints and a solution after the first
  check. Each chapter's exercises also download as a Jupyter notebook.
- New commands: `course-kit exercises check` (every solution passes, every starter fails) and
  `course-kit exercises notebooks`.
- `course.json` gains an optional `pyodide_url`; `validate` checks exercises without running them.
- Factory: `--exercises auto|always|never`. The template has a `build-exercise` skill, an example
  exercise and `tests/test_exercises.py`, and its `dev` group adds Matplotlib and pandas.
- The app shell's scroll-to-top script no longer shifts the page's elements, which recreated
  embedded components on the first rerun after a page change, and no longer fails when it runs a
  second time.

## 0.2.0

First public release, on PyPI as `manim-course-kit` (import `course_kit`, command `course-kit`).

- Engine: content registry, offline narration (Kokoro-82M), scene timing, video packaging and the
  Streamlit lesson app shell with pedagogical strategies.
- Course factory (`course-kit new | revise | build`), the authoring services, the educational tool
  registry, orchestration (plans, jobs, change sets) and Course Studio.
- The Copier template can depend on the engine from PyPI (`course_kit_source: pypi`), a local
  checkout (`path`) or a Git repository (`git`).
- Breaking: courses that depend on `course-kit` by path or Git need to rename the dependency to
  `manim-course-kit` (see "Installation" in README.md).
