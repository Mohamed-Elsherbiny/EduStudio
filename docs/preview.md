# Manim Course Kit 1.1.0rc2

Connected classrooms now determine the teaching view from verified reviewer grants. Instructors land in review with counts for students, attempts and unanswered submissions. Learners can return to the first incomplete chapter in a progress-enabled catalog. Standalone preview retains the role switch.

## From materials to Community Cloud

1. Open Quick course, import a PDF or paste notes, review the script and generate a narrated lesson. Check the video and captions locally.
2. Select **Publish my course → Classroom**. Set up a new project or use a staging copy. Review the proposed files and the private settings template. Back up the database and preview the schema changes before applying them.
3. Review the upload list. Use a new empty repository for a standard Quick lesson with a bundled video under 100 MB. Keep restricted course files private. In Streamlit Community Cloud select the generated cloud entry point, Python 3.12 and private Secrets. Confirm the provider callback matches the deployed address.
4. Sign in separately as a student and a reviewer. Confirm the correct landing page, lesson playback, submission, feedback and restored progress. See [classroom setup](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v1.1.0rc2/docs/classroom.md).

## Upgrading classrooms

Run the database migration before enabling draft storage. Schema 4 adds kit_drafts. Existing installations must upgrade their runtime dependency and regenerate the lock and deployment requirements. Keep the earlier environment with its pre-upgrade backup. A previous client may reject a newer schema.

This preview does not certify hosted account isolation, automatic grading, certificates, or multi-gigabyte uploads.

Try Guided Studio with manual chat mode, reusable illustrations, scene duplication and undo, caption previews and recording review. Explore the learning cards and practice prompts. The source archive includes read-only checks for migration, publication, offline narration and external media.

## Try it in an empty folder with uv

```sh
uvx --python 3.12 --from "manim-course-kit[factory] @ https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/download/v1.1.0rc2/manim_course_kit-1.1.0rc2-py3-none-any.whl" course-kit studio --edit
```

Use a copy of an existing course. Back up the course, lockfile, media and database first. Keep the original environment for rollback. Restore the backup and original environment together if needed. Rendering and voice generation need additional dependencies.

This GitHub preview leaves PyPI unchanged. Hosted private classroom recovery, real instructor trials, device certification, private six-chapter migration and live provider checks remain open. See [the guide](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v1.1.0rc2/docs/independent-tools.md).
