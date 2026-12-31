# Optional classroom setup

## Connected classroom navigation and drafts

Connected classrooms now determine the teaching view from verified reviewer grants. Instructors land in review with counts for students, attempts and unanswered submissions. Learners can return to the first incomplete chapter in a progress-enabled catalog. Standalone preview retains the role switch.

Use the existing classroom course settings for each course. Set `save_progress = true` for completion and `save_drafts = true` for draft storage after applying database migration 4. Both options default to off for existing deployments. New Quick settings enable both. Reflections save when the field commits an edit. Code saves when an editor event reaches the server, including Run, Check and submission preview. Unsent keystrokes can be lost when closing a tab. A draft never counts as a submission. Conflicting saves preserve the local editor and show **Download my unsaved draft** and **Load newer saved draft**. Download or copy local edits privately before replacing them: explicitly loading the newer draft resets the editor and cancels an unconfirmed submission preview, not any saved submission. A temporary save failure offers retry without replacing the current text. Include drafts in privacy, retention and backup procedures.

Use the Instructor review checkbox to return to teaching material. Removing a reviewer grant resets the connected view on rerun. Course access still depends on catalog enrollment or provider restrictions. A public standalone preview exposes teaching materials.

## Publish a classroom

1. Build the course and prepare its files with the [complete course guide](full-course-studio.md).
2. Create an isolated Supabase or PostgreSQL project. Decide on Google or email codes, print the settings template and keep the completed file private.

   ```sh
   course-kit deploy guide --classroom https://my-course.streamlit.app
   ```

3. [Preview and initialize the storage](#preview-and-initialize-storage). Confirm the target and a backup before applying changes.
4. Package the course with `--access enrolled` or `--access signed_in` and push the reviewed files to a private repository.
5. In Community Cloud select Python 3.12 and the generated entry point, and enter the private settings in Secrets before deploying. Test the live link with separate accounts. A current schema and a successful upload alone cannot prove hosted access.

## Configure the app

Use the classroom extra of the kit on this branch. Leave the existing run(render_lab) call in anonymous courses. To enable account controls in a course entry point, import your existing activity renderer and call

```python
from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course
from course_kit.ui.app import run

run(render_lab, hooks=classroom_hooks(load_course()))
```

Set the following in local .streamlit/secrets.toml or the hosting provider's secret settings. Replace all examples. Register the exact callback URI in Google Cloud. Use HTTPS on a deployed host. See [Streamlit authentication](https://docs.streamlit.io/develop/api-reference/user/st.login).

```toml
[auth]
redirect_uri = "http://localhost:8501/oauth2callback"
cookie_secret = "replace-with-a-random-secret"
client_id = "replace-with-client-id"
client_secret = "replace-with-client-secret"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[classroom]
database_url = "/absolute/private/path/classroom.sqlite"

[[classroom.reviewers.example_course_id]]
issuer = "https://accounts.google.com"
subject = "replace-with-reviewer-subject"
```

Replace example_course_id with the course_id from content/course.json. Use paired issuer and subject claims for each reviewer. The teacher display mode has no authority over the database. Missing auth or classroom settings leave the default app available.

For hosted storage set database_url to the PostgreSQL connection URI in secret settings. Use a dedicated schema and a trusted server role. The app expects the table owner to access the tables when PostgreSQL row-level security is enabled. Keep the database outside the course checkout. Before using a new schema, back up existing data.

## Preview and initialize storage

In a trusted checkout, verify `.streamlit/secrets.toml` is ignored and untracked. Put the intended deployment settings there privately. Replace the sample address with the app being configured.

```sh
course-kit deploy database --classroom https://my-course.streamlit.app
```

Check the target in your private settings and review the pending versions. The preview checks required fields, the exact redirect URI, the course reviewer list and the schema ledger. It does not initialize tables or test a live login. To apply pending versions after a backup, run

```sh
course-kit deploy database --classroom https://my-course.streamlit.app --apply
```

Repeat the preview to verify the ledger is current. For local practice omit `--classroom URL` from both commands, use the localhost callback above and an absolute SQLite path outside the course. Hosted mode requires PostgreSQL. The CLI only uses local settings and does not upload them to Streamlit. Remove temporary local credentials when finished.

For applications with custom identity providers or configuration, the equivalent Python migration in the configured environment is

```python
import streamlit as st
from course_kit.classroom.service import Database

Database(st.secrets["classroom"]["database_url"]).migrate()
```

This applies versioned DDL in a single transaction and can be repeated. For rollback after a committed upgrade restore the backup to a separate database, verify its version with the previous kit, then point the app to the restored database. The kit tables use the kit_ prefix. Existing course-specific submission tables need a separate data migration.

## Submitting work

With classroom hooks installed and migrations applied, authenticated learners can select Submit in the editor. It captures the current text independently of Run and Check. Confirm saves exactly the previewed text. A new preview creates another attempt. Repeating the same confirmation cannot insert a duplicate. If a submission response fails, the preview remains available; retry that same confirmation rather than creating a new attempt. My submissions lists saved attempts and the question version.

For written responses, add content/submissions.json with a chapter map. Example:

```json
{
  "chapters": {
    "S01": {
      "prompt": "Explain how measurement noise affects the gain.",
      "criteria": ["Describe the change in gain", "Connect it to the updated estimate"]
    }
  }
}
```

Preview the response again after editing to replace an earlier preview. Only confirmed work persists across sessions.

## Review and progress

Run migrate() after upgrading. The instructor review page filters by student, cohort, question and pending feedback. Saving feedback appends a revision. The learner sees the full history. The course-wide CSV includes the latest grade and comment per attempt. Grades are free text unless an item has a rubric. Configure these optional policies under the same course ID used for reviewers.

A student entry needs the verified issuer and subject; `cohort` is optional. The instructor-only Enrollment roster includes configured learners with no submissions and historical submitters from the current course. It is not a directory of Auth accounts. The weighted results export counts missing work separately from work awaiting a grade and an earned zero; missing and pending scores never become zero automatically. Store roster and exports privately.

```toml
[classroom.courses.example_course_id]
save_progress = true

[[classroom.courses.example_course_id.students]]
issuer = "https://accounts.google.com"
subject = "replace-with-learner-subject"
cohort = "2026"

[classroom.courses.example_course_id.rubrics]
"part01/S01/reflection" = ["Revise", "Meets criteria", "Exceeds criteria"]

[classroom.courses.example_course_id.deadlines]
"part01/S01/code/fit" = "2027-03-01T17:00:00+01:00"
```

Deadlines use the server clock at confirmation and require an explicit time zone. Previously saved confirmations remain safe to retry. Course progress stores chapter completion checkboxes for signed-in accounts. Anonymous courses and classrooms with save_progress disabled use session state.

## Experimental Supabase email codes

Use this option on a staging copy with synthetic users first. It removes the Google client setup for a new classroom. Existing OIDC classrooms keep their current behavior unless you explicitly add the email configuration.

1. Run `course-kit deploy guide --classroom https://my-course.streamlit.app --email-codes`.
2. In [Supabase Auth](https://supabase.com/docs/guides/auth/auth-email-passwordless), enable email sign-in and include `{{ .Token }}` in the Magic Link template. Configure [SMTP](https://supabase.com/docs/guides/auth/auth-smtp) and rate limits for the class. Disable public signup for invitation-only projects. Provision the intended test accounts in advance. Anyone with a confirmed email account in this project can act as a learner. Use a dedicated project when the roster needs to be restricted.
3. Put the generated classroom block in private settings. Replace both project references with the same 20-character project ref. Use an `sb_publishable_` key, never a secret or service-role key. Set the reviewer subject to the Supabase Auth user ID, not an email address. Configure PostgreSQL separately using the private database URI and run the preview above. Email mode takes precedence over any Google configuration.
4. Sign in with two learners and a separate reviewer. Verify incorrect and expired codes, actual email delivery, learner isolation, saved work after sign-out and reviewer privileges. Sign-in clears unsaved session state. The server checks the current user on each rerun, retains no refresh token and requires another code after session expiry. Local logout clears session state even if the provider is unavailable.

Switching providers changes identity keys. Existing Google records remain under their original issuer and subject. Do not switch a live course until a verified mapping and rollback have been rehearsed on a copy. Never merge accounts solely by matching email addresses. To restore Google sign-in remove the email_codes table and restore the prior OIDC settings.
