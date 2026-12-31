# Development checkpoint

[Roadmap](../ROADMAP.md) · Working branch `develop` · Baseline 0.3.0

## Resume here

**28 December · Lesson writing, open models and videos (GEN.3 to GEN.5, #18).** **My courses** writes each planned lesson, keeps finished ones after a stop or failure and can rewrite one. Teachers choose Copilot, Ollama or another loopback server. Studio recalculates simple sums, requests one correction and keeps showing remaining doubts in the editor. A worker process makes narrated, captioned Manim videos per lesson. Checked on an M4 Mac with 24 GB: Qwen3 8B (Apache 2.0, 5.2 GB) in Ollama 0.40.26 planned and wrote three or four short lessons from two synthetic files in about two minutes. In three runs it produced several wrong calculations. The check was added after the first and flagged those in the third, where the automatic correction did not remove them. Two 1080p videos of 7 seconds rendered in 17 seconds. Copilot lesson writing was tested only with a stand-in. Real lectures, LM Studio, French output, Windows and a first-time voice download were not tested. Next: GEN.2 with UI.3, then GEN.6.

**28 December · Course plans from material (GEN.1, #18).** **My courses** accepts slides, documents, notebooks, data, code, images and ZIP files. Studio converts them locally with the factory's converter, then sends an approved set to Copilot with read-only tools and shows an editable plan with sources. The plan becomes a course without practice questions. Tests cover real PowerPoint, notebook and ZIP conversion, stale approval, removed files, unsafe names, failed and malformed replies, stop, restart and the complete browser flow with a stand-in agent. One live run on three small synthetic files returned a valid plan in 18 seconds for one premium request. Large real lectures, protected Office files and Windows were not tested.

**28 December · Course library usability (UI.1, #18).** Undo now restores a whole edit in the lesson where it was made. Refresh, Back and Forward keep the open course and lesson. Edits autosave with the existing revision check, so a stale tab reports a conflict instead of overwriting. The preview opens beside the editor from 1100 pixels and withholds the explanation until the answer is correct. **Share** links each unfinished lesson to its first missing field. **My courses** can duplicate and delete projects and reuses an existing sample. The export page header no longer stretches. Browser tests cover these flows in Chromium with disposable workspaces. `test_delivery.py::test_first_upload` fails on the development Mac with or without this change. No instructor sessions, media builds or hosted checks were run. UI.2, guide preview and export inside **My courses**, follows the GEN items.

**28 December · Local job API (#18, #40).** The teacher-first publishing changes in [#61](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/61) were reconciled with the renamed repository and React library; the combined [CI run](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/52317908023) passed, and the PR merged. The next local Studio increment adds a scoped FastAPI review, submit, status, cancel and resume interface for the existing worker. Source/outline/config changes invalidate build review; arbitrary paths/commands, custom agents and raw logs are excluded. API tests exercise synthetic queued/cancelled/resumed jobs and stale approval. [#66](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/66) passed [CI](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/52320043942) after correcting two Ruff formatting findings and merged. React controls and live provider/hosted tests remain open. No production changes.

**28 December · EKF fixes.** [#60](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/60) and [#62](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/62) passed CI and merged. #59 closed; handled write/rename failures can be retried without overwriting an existing private grading plan. Session 4 reports the correct radius source for matching or fallback synthetic data. #35 remains open for numerical parity, phone data, account switching and hosted rehearsal.

**28 December · Teacher-first publishing (#40, #28, #18).** Local development increment:
GitHub CLI connection/approved private repository creation, scoped session Supabase token and
approved fresh project creation, no-overwrite private email-code settings, retained cloud preview
and expected revision, plus new two-course shared portal packaging. No provider calls against
live accounts, real project provisioning or production EKF changes. Tests use fictional provider
responses and local files. Local Python 3.12.16 clean full suite: 467 passed, 10 skipped, 5 subtests
passed (14 shallow-clone warnings); Ruff source/test/script checks and formatting passed. The first
full run encountered Copier errors from test-generated nested Git directories in the checkout;
removed them and reran with a separate TMPDIR and pytest basetemp. Keep the zero-configuration
acceptance items and #11/#17/#18 open:
native credential storage, provider setup, existing portal updates and real hosted recovery remain
unverified.

**28 December · [Local course library](course-library.md)** · #18. Browser checks cover the robot sample, practice, ordering, save and reopen, HTML download at 360 and 1280 pixels, draft import, undo, redo, Markdown export, simulated model review and handoff for narration. API checks cover invalid origin, token, read-only access and stale writes. Real instructor comparisons, media generation and live publishing remain separate.

**28 December · Enrollment/roster (#36, #39, #40).** Fixed an integration defect in generated email-code settings: a cohort is optional, so learner entries without one must not crash the classroom loader. Configured enrollment and historical submitters appear to scoped instructors, including learners without work; weighted exports separate missing, pending and zero. Disposable SQLite smoke passed for course isolation, unauthorized roster denial and distinct grade states. First PR CI unit suites passed on Linux (480 passed, 8 skipped) and Windows (475 passed, 13 skipped); [Combined-main CI](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/52321261272) passed, and [#67](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/67) merged. No hosted provider verification.

**28 December · Smart Teacher planning** · [#49](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/49), ST.1–ST.8 (#52 #50 #51 #54 #56 #55 #53 #57). Optional provider-independent course tutor, grounded retrieval, scoped profiles/privacy, assessment/budget controls, Studio/Cloud integration and future adaptive/simulation/voice features. See [roadmap](../ROADMAP.md#post-deployment--smart-teacher--adaptive-learning-28-december-2026). No implementation, release, provider calls, DB changes or deployment. Existing P0 classroom/LP.6 and hosted gates remain unchanged; live sign-in still deferred. Next: continue the existing P0/P1 order; optional offline mock prototype only when capacity permits.

**27 December · Browser Studio.** The default editor now creates a single English lesson from a draft, notes or a PDF. Use `--legacy` for the older workflows. The standalone [robot classroom deployment](https://github.com/Mohamed-Elsherbiny/EduStudio/tree/08e12b6014cc2e070cd0ecee5f541c9eb6f3bace) is retained in the merge history. Its deployment files must stay separate from the toolkit root.

**28 December · Learner recovery (#37).** A draft conflict preserves the unsaved editor, offers a private text download and explicit reload of the latest saved draft. A failed submission response keeps the exact reviewed answer/ID available for retry. Synthetic tests simulate two tabs and loss of a response after commit; combined CI pending. No new persistence schema or live database changes.

**27 December · 2.0.1** · #36, #37, #40 and #41. [Quick classroom packaging](v2.md) supports guest and restricted catalogs. The workflow checks fresh Manim output, captions and the extracted Streamlit player. Hosted sign-in remains deferred. Keep #11 and #17 open until the deployment and restoration checks have run.

**26 December · [2.0 classroom edition](v2.md).** The local reference import validated four chapters, 14 starter/solution pairs and 28 extra numerical reference probes. The Quick classroom rehearsal uses simulated users and SQLite. Live sign-in remains deferred. Continue with private migration, two-account hosted isolation and recovery before institutional rollout. Open platform issues include extension work beyond the release scope.

**26 December · Classroom preview candidate.** Integrate #34 with role routing (#36), first-incomplete navigation and optional draft persistence (#37), submission guidance (#38), reviewer counts (#39), classroom runtime updates (#40) and due times (#41). See [preview](preview.md). SQLite and Streamlit tests use synthetic learners. Staging had zero accounts on inspection. Keep #11 and #17 open for live identity and rollback checks. The EKF pilot, verified grader, weighted marks, certificates and analytics suggestions remain outstanding.

**Independent work on PR #6.** [Guided controls and publishing checks](independent-tools.md) can be tested separately from the PR #5 pilot. A local size-only trial with two sparse 3 GiB files returned 6,442,450,944 bytes and flagged both absent caption and timing pairs. No large files were uploaded. Synthetic ratings exercised the practice and group prompts. Rehearse a real course with rendered media before claiming synchronized classroom use. Keep the existing P0.3c sequence.

**28 December · Release CI (#18, #31).** The installed-wheel job now installs the factory extra, verifies the EduStudio CLI alias, locates Chrome and exercises the React course library API/browser tests explicitly. The historical branch-only release guard follows the renamed repository; no branch/tag release was pushed. CI pending; the six private lesson and hosted release gates remain open.

**19 December · Guest and education checks.** Continue with P0.3c. The public robot chapter played in Chrome (16.53 seconds) with a loaded caption track in showing mode. The read-only staging count was zero confirmed users. Keyboard seeking moved the paused playhead from 16.53 to 16.37 seconds, then Home returned to zero and Right advanced to 0.165 seconds. Exact deployment revision, private access, restart and restore remain unverified.

[Chrome build on 9b3436d](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50541483956/job/155950103653) passed bundled and separate HTTPS media under nested paths, including a seek into the second caption, missing-video transcript fallback and export refusal after a 404. This uses synthetic media and loopback servers. The first attempt reused a cached TLS opener. The retest pins a temporary certificate in the test process. See [static publishing](guided.md). A production CDN and large-course migration are separate checks.

[Learning cards](../examples/learning_cards/README.md) include a motor gain task and a robot measurement update. Notebook arithmetic, the cached artwork revision test and [pilot scoring](pilot.md) were checked locally with synthetic examples. Human review and live Canva are outstanding.

**19 December 2026 · P0.3c partial hosted rehearsal (blocked on confirmed test accounts)** —
Repository main at [d33e5c3](https://github.com/Mohamed-Elsherbiny/EduStudio/commit/d33e5c3edcb99532538eaf34c61171dae0563d9e);
[CI passed](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50487148264) on that commit.
The [public robot app](https://course-kit-robot-demo.streamlit.app) opened without sign-in in Chrome.
This is the repository revision inspected, not a confirmed deployed revision.

| Hosted check | Evidence / result |
| --- | --- |
| Guest startup and media | Pass: opened S01; native video played to 16.53 s; Home/End seeking reached 0 and 16.53 s; caption track readyState 2 (loaded), mode showing; transcript and practice visible. |
| Guest / teacher distinction | Pass for UI: Teacher display explicitly says it is not access control; private review remained behind dedicated test-account sign-in. Returned to guest learner mode. |
| Teacher animated slides | Observed error: “The video could not be loaded” in the teacher iframe. Learner video worked. Reproduced twice. The teacher iframe requested root `/media/...`; the working learner video requested `/~/+/media/...`. Candidate patch keeps the unprefixed teacher URL relative, with a regression test for root, Cloud mount and configured base. CI and hosted retest pending. The example's engine pin still needs a reviewed update after CI. |
| Deployed revision | Open: no exact deployed commit displayed in the inspected app. The example requirements pin the engine separately. Confirm app branch and deployment in the owner dashboard. |
| Staging preflight | Healthy; all five public tables have RLS enabled; three schema-version rows; zero Auth accounts, members, work, feedback and progress. Reviewed scoped policies; the security advisor returned only an informational no-policy finding on the schema-version table. This is inspection, not an authenticated isolation test. |
| Private account and enrollment | Blocked: no confirmed teacher or learner accounts. Owner will create and confirm three dedicated accounts privately. |
| Submissions, feedback, isolation, sign-out, restart, restore | Not run. Require confirmed test accounts, then synthetic records and an isolated restore destination. Do not mark the milestone complete. |

No database writes, app restart, production changes, paid services or deployment changes were made. A candidate teacher-media code fix and regression test are on the PR branch only.
Next: privately provision and confirm the teacher matching the existing reservation and two learners;
use secure browser sign-in, test pre-enrollment denial, enroll both, submit and save completion as A,
return feedback as teacher, test B's isolation, sign out, restart staging and restore to a separate
compatible database. Recheck guest mode and the teacher media issue. Do not commit credentials or
account identifiers.

**19 December 2026 · Pilot plan** — [Start with P0.3c](../ROADMAP.md#1-verify-the-hosted-robot-lesson-first).
CI passed on [a6838b7](https://github.com/Mohamed-Elsherbiny/EduStudio/commit/a6838b7b9ab93700b601792cfb3f492b8f27c1cc).
Check the deployed revision and confirmed staging accounts first. Record guest access, enrollment,
learner isolation, feedback, restart and isolated restore separately. In parallel, prepare clean
Windows and macOS trials. The five-instructor targets are proposed measures. No new hosted or
instructor results were recorded in this planning update.

**19 December 2026 · P0.3b** — The [robot classroom](../examples/classroom/README.md) now supports private test accounts through Supabase Auth and row-level access rules alongside the public lesson. The private teacher reservation stays in the test database. Next run P0.3c with confirmed test users. Keep production separate.

**19 December 2026 · PDF to classroom.** Standard Quick lesson upgrade and local rehearsal are available in Studio. Seventeen focused tests passed. A disposable robot lesson passed real uv lock, cloud export and local Git checks. Next verify [private settings and hosted deployment](classroom.md) on staging. No hosted database changes, login checks or recovery trial have been performed in this step.

**2026-12-18 · Setup, artwork and static export** — Added loopback model inventory and an
optional Copilot model choice. Ten focused tests passed. Verified selective rerendering and
[a separate test media origin](guided.md#independent-media-origin-and-selective-renders).
No public site or production classroom changed. Next check a staging deployment and the
native desktop launchers. See the [open tasks](../ROADMAP.md) for provider and pilot checks.

**2026-12-18 · UX.4 and 20.1** — The guided draft now shows changes scene by scene before
acceptance, supports undo and restores downloaded scripts after a session restart. Nine focused
tests passed. The [local React comparison](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/75e06fd/experiments/studio/README.md) found faster scene
insertion in the smaller prototype. The teacher comparison remains open. See the [CI run for
the preceding guided build](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50255414478).

**2026-12-18 · [Guided course rehearsal](guided.md)** — Verified 12.3 with a local Qwen GGUF,
manual edits, a failed render, recovery and two narrated sample lessons. Eight focused tests passed.
A repeat voice run was stopped over telemetry. Continue with the remaining checks in the guide.
The static site and guided Studio use the existing course schema and artifact checks.

**2026-12-18 · Teacher experience preview** — UX.1 and the first part of UX.2 are on PR #2.
The standalone exercise, approval boundary and isolated factory launch passed three focused tests
using a simulated process. A Chromium check exercised the offline download, answer reveal,
file upload and unavailable-provider state. The first Ubuntu run exposed seven failures when
the new sidebar toggle displaced the editing control. Replaced that toggle with a keyed button
and added a return-to-course test. The launchers still need native Windows and macOS checks.
Next verify a signed-in build from a lecture PDF and measure time to
an editable lesson. The generated outline still needs a review step before rendering. Continue the
hosted checks below independently.

**[Stable core v1.0.0](https://github.com/Mohamed-Elsherbiny/EduStudio/releases/tag/v1.0.0)** · Published on GitHub on 2026-12-17 from [8daffc4](https://github.com/Mohamed-Elsherbiny/EduStudio/commit/8daffc48cc0a7bbdfb95715407cd6268d34a3dce). [Release workflow](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50172710303) · [Install and upgrade](v1.md). PyPI and production remain unchanged.

The release tag matches the tested commit. Both published digests matched an independent local build. The release includes SHA256SUMS.

- Wheel SHA-256 `9002aa55f7a19f554b5e1903f299f963be55f383199126b8e06369f5f856ff3a`
- Source archive SHA-256 `431cd9805a84d1dba7db6d2849956abd0959247d3b55e68ab2973b8189e7c617`

**1.1 experimental** · Begin with 04.7 on an isolated hosted course. The supplied link reached a Community Cloud access screen. Verify startup, playback, account mapping, reviewer isolation and rollback with synthetic accounts. Continue 05.2 with authorized Canva REST jobs and 06.2 with a general vision endpoint and approved budget. Complete 09.1 and 10.4 with the hosted revision and a second course. See the [roadmap](../ROADMAP.md) and [migration guide](classroom-migration.md).

## Previous candidate

[1.0.0rc1](https://github.com/Mohamed-Elsherbiny/EduStudio/releases/tag/v1.0.0rc1) · 2026-12-17 · [17d7203](https://github.com/Mohamed-Elsherbiny/EduStudio/commit/17d720380ddaff4f679b1b8b1285c88da47aaa27) · [Release CI](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50157903169)

GitHub prerelease only. The stable PyPI channel and production course remain unchanged. The tag points to the tested commit. Use the wheel and SHA256SUMS attached to that release. Wheel SHA256 is `58addc0d0b3f8a77c7f54cf82d0afebf25d9f0dcd9e1452016a31ddf3bf412d4`.

## History

- 2026-12-17 · 10.3 Published stable core v1.0.0 after seven passing jobs. Ubuntu passed 377 tests with one skip and Windows passed 373 with five skips. Both reported 12 warnings. Reinstalled the wheel in a separate Python 3.12.16 environment, checked migration and recovery in 1.39 seconds, switched two generated courses and verified the v1.0.0 Git pin. Resume at 04.7 for 1.1.

- 2026-12-17 · Owner approved the tested core for GitHub and deferred hosted and provider verification to 1.1. Generated courses now use the stable GitHub tag. Release automation waits for all seven test jobs. Local regression checks passed 29 tests.


- 2026-12-17 · 05.5 Verified 12 draft renders and 354 samples. Repeating the first pair at the same caption boundary showed 22 findings on each side. Unified the default geometry and added a regression test. Local tests passed 36 with four PostgreSQL tests reserved for CI. 07.5 [Seven CI jobs passed](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50168018468), including real Supabase Auth delivery to a temporary mailbox, expiry, logout and reviewer isolation.


- 2026-12-17 · 07.5 The stack started, but the mailbox reader failed on an unexpected message. Match the configured subject and read both MIME alternatives. Pin CLI 2.75.0 with its inbucket setting after latest resolution hit a rate limit.

- 2026-12-17 · 04.7 Added a separate instructor CSV with answers and latest feedback. Twelve classroom tests passed. 07.5 Updated the local SMTP configuration after the CLI rejected the old inbucket section.

- 2026-12-17 · 04.7 Private rehearsal passed on both the original and RC1 wheel. Verified six MP4s, 59 cues, original browser editor flow, captions and seek. Two disposable PostgreSQL databases preserved 24 synthetic submissions and 12 comments with matching CSV identities and feedback, access isolation and unchanged rollback source. Deployment still needs hosted checks. 10.2 [All six jobs passed](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50165567866), including guest revision, playback, captions and seek. Upgraded example took 8.07 s and retained three small-type flags during cue three. Added an isolated Supabase email test for 07.5. Verify the staging job before closing it.

- 2026-12-17 · 08.3 Real Moodle 4.5 File resource import passed twice with the generated ZIP. [Evidence](distribution.md#moodle-import-evidence). PostgreSQL health probe now names the test role. 09.1 Guest rehearsal timed out on a repeated chapter title. Scoped the action to the sidebar. The reference repository lists only main and shows URL placeholders in docs/deployment.md. No separate staging URL was found.

- 2026-12-17 · 09.1 and 10.2. [Upgraded Manim template](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50164427961) rendered in 11.06 seconds including checks, 12 frames and three warnings. Added detailed findings, a 60-second draft budget and a guest browser rehearsal against a real temporary Streamlit server. Hosted identity, provider and rollback tests still need staging.

- 2026-12-17 · 08.3 Added a disposable Moodle 4.5 File resource import check with synthetic video, captions and checksums. Local ZIP integrity passed. Confirm the Moodle CI result before closing the export check.

- 2026-12-17 · 10.1 [v1 compatibility baseline](COMPATIBILITY_CONTRACT.md#frozen-v1-entry-points) pinned 359 command, schema and Python interface records. 121 targeted tests passed. A real Copier upgrade from v0.3.0 retained a customized README, lesson and local notes. Added the upgraded reference render to Linux CI for 10.2. Verify CI before relying on the render.

- 2026-12-17 · 06.2 and 06.4 [Teaching review benchmark](quality.md#reproduce-the-numerical-review-check). Both local and compatible endpoint runs detected 0.96 versus 0.69 and a geometry overlap, cleared the correction and logged a deliberate 404. Preserved hash-addressed samples and fixed comparison across reordered cues. Seven targeted tests passed. No external model or paid account was used.

- 2026-12-17 · Published GitHub prerelease v1.0.0rc1. Release run passed Ubuntu (372 passed, one skipped), Windows (368 passed, five skipped), Chrome keyboard playback, clean wheel, SQLite recovery and two generated courses. Both suites reported 11 warnings. Verified tag and three assets. Clean local wheel rehearsal took 1.30 s then 0.83, 0.78 and 0.80 s on repeated runs. No paid calls. The reference app still redirected signed-out viewers to an access screen. Resume at 04.7 with authorized staging access. Do not republish the same tag.

- 2026-12-17 · Prepared [1.0.0rc1](rc1.md) with public storage profiles, a handouts extra and generated courses pinned to the candidate tag. The release branch runs both OS suites, wheel, browser and catalog checks before GitHub prerelease publication. Verify the release assets and tag on GitHub. Leave the stable channel and production unchanged until the open checks pass.

- 2026-12-17 · 10.4 Installed Copier and Plotly after the clean runtime check. Generated two temporary courses from the packaged template, initialized Cloud profiles, verified that incomplete courses fail preflight and switched between both S01 chapters in the guest catalog. Added the rehearsal to CI. Hosted publication, classroom and rollback remain open.

- 2026-12-17 · 07.1, 08.2, 10.2. [CI run](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/50144610267) at 49dd579 passed Linux (370 passed, one skip), Windows (366 passed, five skips), clean wheel and a dedicated Chrome test for keyboard hints, resume, replay and captions. Both test jobs reported ten warnings. Paired English and French Kalman lessons passed terminology, timing, WebVTT and experiment checks. Changing the English objective invalidated review. Reverting restored it. Added video, timing and caption digests and rechecked both editions. Continue with 08.3 storage and Moodle evidence while awaiting the earlier staging checks.

- 2026-12-17 · 10.1–10.4 Manifest dry run, backup, guarded restore, extension and CLI contract checks, wheel smoke script and operator guide. 96 isolated tests passed with one browser skip. Chromium download returned 403. A clean Python 3.12.16 install of the development wheel passed the fixture in 1.24 s, restored synthetic SQLite progress, loaded Kalman metrics (0.69, 28.15 m, 1.66 m) and passed deploy check. GitHub CI passed Windows, Linux and build on 85cf185. No stable freeze, production changes or tag.

- 2026-12-17 · 09.1 Added [guest smoke and SQLite recovery](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery). Verified recovery to a separate file and rejection of wrong hashes and existing targets. 136 targeted checks passed after fixing an import-order dependency. No known-good hosted revision recorded.

- 2026-12-17 · 08.1–08.3 [Distribution](distribution.md). Seven export and registry tests passed. Kalman export produced seven slides and PDF pages, a revision sheet, exercise files and a ZIP that passed integrity checks. Fixed documentation formatting caught by CI. Two full language renders, translated labels, storage providers and Moodle import still need verification.

- 2026-12-17 · 07.1–07.4 [Learning and feedback](learning.md). 46 isolated tests passed including app, numeric thresholds, instructor access and cohort isolation. Predictions use a separate opt-in player. Chromium binary missing. Run the keyboard test with KIT_BROWSER_VIDEO and Playwright installed. 07.5 awaits staging.

- 2026-12-17 · 06.2–06.4 Studio evidence, voice/speed/pronunciation controls and scene time estimates. One storyboard edit triggered one final render and reused five files. H.264 1080p30, four captions, 12 samples, two review flags. 33 isolated tests passed including simulated local and compatible review, failure and reservation limits. Live vision model evaluation, billing and numerical defect recognition remain unverified.

- 2026-12-17 · 06.1 [Visual checks](quality.md) with 12 real Kalman evidence frames, one pace warning and a possible crossfade overlap. 22 isolated tests passed including seeded layout defects. Baseline test result collection rejected for unexpected telemetry. Use offline local checks and CI.

- 2026-12-17 · 05.5 Added course-kit benchmark and scene timing. Measured two Kalman draft variants with matching playback duration and experiment metadata. Verified six reference scripts, 59 cues, six WebVTT tracks, slides and fingerprints. Full paired rendering blocked at S01 MathTex. The copy has no audio or packaged videos and some source hashes differ. Full suite 353 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.4 [Scientific primitives](science.md). Checked distributions, bands, singular contours, unit conversions, sensor bearings, scaled axes and experiment changes. Instantiated Manim paths, matrix and block chain. Radar and robot fingerprints matched the reference helpers. A draft Kalman render and Streamlit AppTest agreed on the default experiment with gain 0.69, position 28.15 m and standard deviation 1.66 m. Full suite 352 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.3 Completed local SVG and timed MP4 composition. Real draft test combined a cached PNG, SVG circle and a moving two-second test clip with a six-second hold window. Corrected fade stacking and checked frames at 0.6, 1.6, 3 and 5 seconds. Cue two and slide two began at 6 s, WebVTT matched. Full suite 348 passed, four socket skips and ten Copier warnings. Ruff passed.

- 2026-12-17 · 05.3 PNG layers, Studio review receipts and selective rebuilds. The Kalman pilot rendered with a Canva opener and three native Manim cues. Final H.264 video 1920 × 1080 at 30 fps, 30.833 s, AAC, four cues, matching WebVTT and four teacher slides. Reviewed frames and moved the takeaway above the caption area. Media plan current. Full suite 346 passed, four socket skips and ten Copier warnings. Ruff passed. SVG and timed video layers remain.

- 2026-12-17 · 05.2 [Provider sync](canva.md) and offline resolution for Canva, local and generated art. Canva connector confirmed the pilot page dimensions. Validated the cached 596 × 336 PNG with one hybrid and three native cues. Tested bounded polling, denied access, corrupt downloads, revision caching, template fields and offline replay with simulated API responses. No REST token available for live jobs. Ruff passed. Full suite 344 passed, four socket skips and ten Copier warnings.

- 2026-12-17 · 05.1 [Storyboards](storyboards.md) and style version 1. Validated the four-cue Kalman copy before and after initialization. Tests cover compatibility, preserved edits, cue order, dimensions, data sources and caption clearance. Full suite 341 passed, four socket skips and ten Copier warnings. Ruff passed. Prior publication CI passed both platforms and wheel build.

- 2026-12-17 · 09.1 [Reviewed publication](streamlit-cloud.md#publish-updates-to-a-connected-branch) for single courses and catalogs. A disposable Git remote verified preview, stale approval rejection, push, revision check, reverts restoring the original tree and detection of a removed private file in outgoing history. Catalog checks detected missing and uncommitted second-course assets. Full suite 325 passed, four socket skips and ten Copier warnings. Ruff passed. Catalog commit passed Ubuntu, Windows and wheel build. No live course push, hosted verification or database rollback.

- 2026-12-17 · 08.4 [Shared catalog](catalog.md) with manifest, guest, signed-in and enrolled access, a shared login and per-course reviewer checks. AppTest covered duplicate chapter IDs, feedback, submissions, revocation, navigation and email session expiry. Concurrent contexts resolved independent media paths. Ruff passed. Full suite 323 passed, four socket skips and ten Copier warnings. The preceding email commit passed both CI platforms and wheel build. No hosted catalog deployed.

- 2026-12-17 · 07.5 Experimental Supabase email provider, CLI and Studio settings. Simulated Streamlit sign-in, failed code, expiry, logout, learner and reviewer tests passed. Full suite 318 passed, four socket skips and ten Copier warnings. Ruff passed. No messages sent or live services changed. Wizard commit passed both CI platforms and wheel build. Database commit passed Ubuntu and wheel build. Check Windows and the newest CI run.

- 2026-12-17 · 06.5 Added [database preview and initialization](classroom.md) to the deployment workstream. Tested callback and placeholder rejection, redacted errors, SQLite preview, repeat application and rollback. Full suite 315 passed, four socket skips and ten Copier warnings. Ruff passed. The preceding wizard commit passed Ubuntu CI and wheel build. Check this commit on both platforms. Hosted database verification still belongs to 04.7. Next deployment item is 07.5 with synthetic accounts and a staging email provider.

- 2026-12-17 · Approved deployment workstream. A second signed-out attempt reached the same Streamlit access page. While 04.7 awaits staging, added the 05.6 Studio Publish tab and scheduled database setup, optional email codes, a shared catalog, publishing and rollback through 1.0. Streamlit AppTest verified read-only controls, stale previews, file approval, classroom configuration and course switching. Ruff passed. Full suite 314 passed, four socket skips and ten Copier warnings. No production changes.

- 2026-12-17 · 04.7 [guided deployment](streamlit-cloud.md). Added `course-kit deploy guide` for guest courses and `--classroom APP_URL` for a course-specific Google callback and settings example. Tested ignored videos, local commits, configuration parsing and invalid domains. Full suite passed with 313 tests, four PostgreSQL socket skips and ten Copier warnings. Ruff and formatting passed. The hosted access screen appeared before the course loaded, so playback and account flows remain unverified. No live changes.

- 2026-12-16 · 04.7 local rehearsal. Six validated chapters, six passing exercise checks, six interactive lab runs, 59 matching cue IDs and six VTT headers. Added a transactional legacy importer with synthetic migration tests. Full suite including importer 311 passed, four PostgreSQL socket tests skipped, ten Copier warnings. Ruff, formatting and lock checks passed. Hosted URL absent from the deployment guide. GitHub binary download failed for the first MP4.
- 2026-12-16 · 04.6 Added [offline Canva PNG import](canva.md). The Kalman pilot rendered through the importer in 30.733 s of video with four cues. The planner detected one affected chapter after a manifest edit. Tests verified same-file reuse, selective replacement, invalid PNGs and corruption.
- 2026-12-16 · 04.5 Added instructor filters, feedback revisions, gradebook, cohorts, deadlines, rubrics and opt-in completion persistence. Classroom and shell tests passed (42 passed, 4 socket skips). AppTest verified feedback and completion across sessions. Apply database migrations before using this revision.
- 2026-12-16 · 04.4 Added confirmed code and reflection snapshots, question hashes, retries and My submissions. Classroom, exercise and app tests passed (48 passed, 3 PostgreSQL socket skips). AppTest verified an edited reflection retained the preview on reload. Live browser editor and hosted account checks remain in 04.7.
- 2026-12-16 · 04.3 Implemented [classroom identity and storage](classroom.md). Ruff and the suite passed with two PostgreSQL socket tests skipped by sandbox. SQLite isolation, rollback and guest tests passed. PostgreSQL single-user SQL verified the schema and rollback. Linux CI includes pgserver. Live Google login, Supabase and legacy data migration remain unverified.
- 2026-12-16 · 04.2 implemented. [Deployment profile](streamlit-cloud.md) uses uv export with default groups excluded. The factory relies on default dev/render groups for uv run, so local defaults are preserved. Five deployment tests, Ruff and the full suite passed. A standalone Kalman pilot with kit 0.3.0 and a render default group passed prepare/check and started via AppTest in a clean Python 3.12 runtime without cairo, manim or torch. Hosted verification remains in 04.7.
- 2026-12-16 · 04.1 implemented on the PR branch. See [UI hooks](ui-hooks.md). Ruff, git diff --check and the full pytest suite passed on Python 3.12 with a temporary directory outside the checkout. Copier warned about the working tree. A temporary adapter using the reference submission modules rendered guest navigation, the editor component and written reflection in Streamlit AppTest on a fixture course. Full reference clone required authentication. Live login, browser submission and database checks remain in 04.3–04.7. No release or live migration.
- 2026-12-16 · Planning checkpoint. Compared the engine template with the RLS course. Prioritize UI extension points and runtime packaging. No milestone released.

## Ticket ledger · 19 December 2026

[Priority queue](../ROADMAP.md#ticket-queue-and-evidence) reconciled with 22 issues. #11 awaits classroom testing. Four synthetic local tests passed for #25 in PR #33. Keep #7–#9 in review until their PRs merge.

The coverage check found no unmapped entries on main or in the three pending roadmap variants when paired with the index. It rejected a deliberately unmapped item. Continue with the first unblocked P0. Record the ticket, PR, verification and remaining work here when status changes.
