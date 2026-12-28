# EduStudio · Full Course Studio · from teaching material to a hosted course

Use Full Course Studio when you want students to open a course link and work through chapters. For a single lesson or an offline reading guide, [try the sample in Course Studio](../README.md#try-your-first-lesson).

**Start with one chapter.** Pick one learning objective and one question that shows whether students met it. Preview both locally before setting up hosting. You can stop at the preview and return to publishing later.

### Choose how students will access the course

| Access | Prepare before publishing |
| --- | --- |
| **Guest course** for open practice | A new empty private GitHub repository and a Streamlit Community Cloud account. Skip the database and classroom settings. |
| **Classroom** for individual submissions and results | The same hosting setup, plus an isolated Supabase project, sign-in settings and test accounts for each role. |

Studio prepares the files and guides the checks. You create the provider accounts and repository, enter secrets privately and launch the app in Community Cloud.

This workflow is for standard factory-generated, single-course repositories with one or
more parts and chapters. Keep your teaching source checkout separate from the learner
deployment repository. Never point a pilot at the existing EKF production database.

## Start

From [My courses](course-library.md), choose **Cloud publishing** then **Open advanced tools**. This opens the Streamlit workspace. To reuse a guide, select **Download course material** in the library and add the resulting Markdown to the new project’s materials. This starts a new build. Check the generated questions and answer keys separately. For a direct launch, follow the steps below.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and extract the [development ZIP](https://github.com/Mohamed-Elsherbiny/EduStudio/archive/refs/heads/main.zip). Keep the launcher window open during your session.

Open `Full Course Studio.command` on macOS, `Full Course Studio.cmd` on Windows, or run the following command from the extracted folder.

```bash
uv run --locked --no-dev --extra factory --extra classroom course-kit studio --full --edit
```

### Build and preview

1. Select the course workspace or create a course from PDFs, slides, notebooks and data
   using the factory workflow. Confirm the course settings, learning objectives and outline.
2. In Build, choose **Prepare full course build**, review the plan, and approve.
   This runs the standard factory build; use Jobs to inspect results or resume failures.
   Review the generated content, labs, quizzes and media before publishing.
3. Preview the course locally. Build media if required; text-only chapters are permitted
   but partially generated video/caption sets are not.
### Publish and verify

4. Open **Publish my course**. Select Guest course (no database) or Classroom.
   For Classroom, choose a new isolated Supabase project and planned Streamlit URL.
   Follow the sign-in configuration, create test identities, copy secrets privately,
   preview migrations and confirm the exact isolated database target before applying.
   Use the rollback-only storage check. Never include a database URI in the package.
5. For classroom access, choose Enrolled (default) or Signed in; set reviewer and
   student identities in the private settings. Expand **Configure grades and completion records** to select actual submit-enabled
   work, adjust weights, set the passing grade and edition, and copy the private policy.
   See [classroom configuration](classroom.md) for additional options.
   External graders still need their own trusted worker and private grading plan.
6. Preview the managed cloud profile from the course's `uv.lock`. If it refers to a local
   editable dependency, change it to a released package or accessible Git revision,
   refresh the lock and preview again.
7. Enter a new, empty, private GitHub repository. Review the exact runtime file list
   and snapshot fingerprint. Export the ZIP or publish the reviewed bytes via Git.
   Direct upload requires working Git credentials and authenticated [GitHub CLI](https://cli.github.com/).
   Studio checks the repository's private visibility and refuses a nonempty destination.
8. In Community Cloud, create an app from `main`, with main file
   `cloud/streamlit_app.py` and Python 3.12. Copy classroom secrets into its private
   Secrets settings. Provider account creation and cloud deployment remain owner actions.
9. Confirm the deployed revision and all guest or classroom checks using synthetic
   accounts. Download the redacted verification receipt before inviting real students.
   The receipt is owner attestation, not automatic remote verification.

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
- [ ] Verify caption playback, revision mismatch, restart, backup and rollback, then save the receipt.

See [deployment pilot](deployment-wizard-pilot.md) for the staging checklist and
[roadmap](../ROADMAP.md) for release priorities. A passing package unit test is not a hosted pilot.
