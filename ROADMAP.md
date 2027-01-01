# EduStudio development roadmap

## January integration and instructor pilot

Track radar parity in #70 and #35, and Studio integration in #71. Before tagging, verify the integrated revision under #31. The #18 pilot has three separate checks.

- [ ] PILOT.1 Import a real lecture and review the plan.
- [ ] PILOT.2 Correct generated solutions and recover interrupted work. Arithmetic warnings cannot certify a lesson.
- [ ] PILOT.3 Render, export and launch the course without editing files.

Record independent instructor results in #18. Hosted sign-in and recovery still require separate staging evidence under #11 and #17.

[Resume work](docs/progress.md) · [Reference course](https://github.com/Mohamed-Elsherbiny/rls-to-kalman-course) · [Current capabilities](README.md)

[Stable core 1.0.0](https://github.com/Mohamed-Elsherbiny/EduStudio/releases/tag/v1.0.0) covers local production, playback, classroom tools and exports. The owner deferred hosted and live provider verification to 1.1 on 2026-12-17. [Release evidence](docs/progress.md)

Baseline 0.3.0 at 456a9d1. Versions below are proposed milestones. A checked item means implemented and tested on the working branch. Record published tags separately. Keep the offline, anonymous course usable with no cloud credentials. Use the reference course in a disposable checkout, with synthetic submissions and an isolated database. Keep estimation algorithms, recordings, instructor identities and course-specific prompts in that repository.

## PDF to classroom · working order from 19 December 2026

Keep earlier task IDs and evidence. A local pass alone cannot close a hosted task.

- [x] P0.1 Prepare a standard Quick lesson for classroom publishing. Preview managed files, lock the classroom runtime, preserve media and add a written response. Check repeated setup and lock failure.
- [x] P0.2 Rehearse locally with two fictional learners and a teacher. Persist responses and feedback in SQLite outside the project. Export a gradebook.
- [x] P0.3a Add Publish my course, guided provider setup, a reversible storage check, a reviewed first upload to an empty GitHub repository and a manual verification checklist. Rehearsed the public [guest app](https://course-kit-robot-demo.streamlit.app) separately from the isolated Supabase database.
- [x] P0.3b Implement optional private sign-in alongside guest practice for the [robot demo](examples/classroom/README.md). Add verified teacher mapping, enrollment, learner submissions, completion and feedback. Tested the UI with simulated Auth and REST responses and the PostgreSQL policies with synthetic identities in a rolled-back transaction.
### Next decision · can an instructor run a small class independently?

The local workflow is ready for instructor testing. The hosted classroom is ready for a controlled
rehearsal. Keep guest practice available and use synthetic submissions until the private checks pass.
The order below takes precedence over version numbering. Record the revision, environment, result
and first failure for each trial in the [checkpoint](docs/progress.md). Omit identities and secrets.

#### 1. Verify the hosted robot lesson first

- [ ] P0.3c Follow the [hosted rehearsal](examples/classroom/README.md#try-the-hosted-classroom)
  with one confirmed teacher and two confirmed learners on staging. Confirm the deployed revision
  and check playback, seeking and captions as a guest. Provision any missing test accounts privately.
  Verify the teacher role and deny private submissions before enrollment.
  **Partial hosted result (19 December 2026):** public lesson startup, playback, keyboard seeking
  and loaded captions verified. Teacher display did not grant review access. Exact deployed commit
  and private flows remain unverified; staging had zero Auth accounts. Teacher animated slides reported
  a media-load error. See the [checkpoint](docs/progress.md#resume-here) for the next actions.
- [ ] Enroll both learners. Have A submit an answer and save completion. Return teacher feedback.
  Verify B cannot read A’s record or feedback. Sign out on the same browser and check that guest
  practice still works without exposing saved work.
- [ ] Restart the app and confirm A can retrieve the answer, completion and feedback. Restore a backup
  to an isolated copy and compare those records. Record any failure before expanding the pilot.

#### 2. Make the first lesson repeatable in parallel

- [ ] UX.3 / 13.2 Test installation, repair and relaunch on clean Windows and macOS machines.
  After initial downloads, disconnect the network. Create, revise, narrate, render and play a lesson
  with local AI and again with AI off. Investigate the [voice telemetry observation](docs/progress.md)
  and record any network attempts. Interrupt editing and rendering to test autosave and recovery.
- [ ] UX.2 Give five instructors a lecture PDF. On a prepared machine, time each person from import
  to an edited, narrated lesson with an exercise that a learner can open. Target **4 of 5 within
  30 minutes without help**. Log setup time separately, then editing time, render time and every
  point where assistance was needed. Fix the most frequent blocker and repeat the failed task.

#### 3. Test publishing beyond the prepared demo

- [ ] P0.3 / 09.1 Guide repository creation, callback and reviewer setup. Reuse the database preview
  (06.5). Show uploads, visibility and costs before explicit publication approval. Verify the deployed
  revision and media, then rehearse rollback to the known-good version with compatible data.
- [ ] After P0.3c passes, ask the same five instructors to publish a test class, enroll a learner and
  return feedback visible after sign-in. Target **4 of 5 independent setups**. Document the steps
  in MkDocs with synthetic accounts. Report this result separately from the 30-minute lesson test.
- [ ] Before wider rollout, repeat with two courses sharing chapter IDs (08.4, 10.4). Check access,
  submissions and feedback after switching courses. Complete the six-chapter migration rehearsal
  (04.7) before upgrading the reference deployment.

#### 4. Expand after the pilot

- [ ] P1 Start with a two-lesson outline approved before rendering. Edit one cue, rebuild only
  affected outputs and preserve learner attempts. Use a representative large course to verify
  external video delivery, captions, seeking and missing-file handling without committing video
  to Git (08.3, 15.2). Move delivery earlier if upload size blocks the pilot.
- [ ] Use observed instructor difficulties to prioritize provider choice (12.1), artwork search
  (14.1) and timeline editing (16.1). Keep live Canva and vision checks independent. Revisit
  the frontend decision (20.1) only after comparing the same tasks with instructors.

## Full Course Studio · deployment completion track (#35, #40)

- [ ] **LP.6a — integrated local workflow.** Build the approved multi-part outline through Studio, review
  labs and render media, prepare the locked runtime profile, and export a private runtime-only
  snapshot. Acceptance: unpack a two-part course with at least two chapters and run its labs.
- [ ] **LP.6b — isolated classroom setup.** Depends on runtime profile and database target confirmation.
  Verify provider identities, enrollment, persistence, grading and certificates with synthetic users.
  Never reuse the EKF production target.
- [ ] **LP.6c — GitHub and Community Cloud.** Depends on a reviewed runtime snapshot and (for classroom)
  isolated storage. Verify private empty repository, explicit access policy, hosted revision,
  playback/captions, sign-in isolation and owner receipt; test restart and rollback.
- [ ] **LP.6d — repeatable publishing.** Persist nonsecret wizard targets, publish controlled updates
  to an existing course branch, support external grading worker setup and surface actionable failures.
  Acceptance: revise one chapter, preserve existing learner records and roll back the runtime.
- [ ] **LP.6e — Release gate.** Clean Windows/macOS setup and end-to-end hosted instructor rehearsal, including
  two synthetic learners and one reviewer. Do not equate unit tests or an owner receipt with a
  verified live provider run. See [Full Course Studio](docs/full-course-studio.md).

## Teacher experience · implementation checklist

- [x] UX.1 Give a new teacher an editable example and an offline self-study exercise to download without an account.
- [ ] UX.2 Guide teachers through material import, course planning, generation and review. Test the first chapter with real files and a signed-in provider. Let teachers edit the generated outline before rendering. Keep the full Studio available.
- [ ] UX.3 Verify the setup wizard from 13.1 on clean machines. Test a desktop launcher on Windows and macOS with missing dependencies, progress, repair and a clean uninstall that preserves courses.
- [x] UX.4 Simplify natural-language revisions. Show what changes, preview affected cues, approve or undo, and verify recovery after interruption.
- [ ] UX.5 Complete provider choice and offline authoring (12.1–13.2), then simplify sharing (15.1–15.2). Describe hosting requirements and costs before publishing.
- [ ] UX.6 Offer reusable teaching templates with sample lessons and illustrations (14.1–14.2). Use pilot results to decide whether to invest in the timeline and web frontend (1.6–2.0).

### Guided course preview · [Usage and evidence](docs/guided.md)

- [x] Import a PDF passage into editable scenes, review a local model proposal, and save a validated
  lesson with a fixed Manim template. No generated Python runs on this path.
- [x] Download and restore scripts, adjust holds, reorder scenes, undo structural edits and
  reuse rights-labelled PNG and SVG artwork.
- [x] Export static practice pages with bundled media or text alone. Test seeking and captions under
  a project subpath. A separate local HTTPS origin passed the external checks. Public hosting is unverified.
- [ ] Verify the signed-in path, native setup, provider-specific tasks, disconnected voice setup and
  instructor pilot below. A user study is still needed before the frontend decision.

## Working through a milestone

Start at the first open ID in the [checkpoint](docs/progress.md). Read the relevant code and tests on the current branch. Verify the baseline, implement one vertical slice, test both default and enabled paths, and update the checkpoint in the same commit. Record failed checks and the precise next action even if a slice is unfinished. Use one reviewable PR per coherent change. After each merge, resume from the merged branch. If interrupted before merge, resume on the PR branch. A weekly usage reset requires no reconstruction of chat history.

At each release, verify a newly generated course and an upgraded course. Run Ruff, pytest, content validation, exercise checks, a draft render, caption playback and a browser smoke test. Use the six reference chapters across both teaching strategies. Record tools, versions, skipped checks and migration instructions. Update changelog, version and release notes together. After publication record the actual tag, date, migration results and next ID. Keep old checkpoint entries. Release and production rollout are distinct from implementation.

## 0.4 · Classroom infrastructure and Canva pilot

- [x] 04.1 Public UI hooks. Support account navigation, additional pages, chapter reflections and exercise actions. Preserve run(render_lab), prevent cross-session leakage, respect locked chapters and test callback order. Replace runtime patching in a disposable reference-course adapter.
- [x] 04.2 Deployment profile. Separate runtime, render, dev and narration dependencies. Generate a Community Cloud entry point, runtime requirements from the lock file and example secrets. Audit factory sync commands before changing defaults. Add deploy init/check/prepare with idempotent output, missing media checks and actionable errors. Smoke-test a clean Python 3.12 runtime without Cairo or Torch.
- [x] 04.3 Identity and storage. Define anonymous, learner and instructor roles. Add optional Streamlit OIDC with Google configuration, SQLite for local use and PostgreSQL/Supabase for hosted use. Version migrations, test rollback on a copy, scope queries by course and account, and enforce review privileges in the service. Test two learners, a reviewer and an unconfigured app.
- [x] 04.4 Submissions. Port the reference course's editor snapshot, confirmation, reflection criteria, question versions, attempts and My submissions. Preserve unsaved edits after Check. Test duplicate clicks, interrupted saves, reloads and simultaneous submissions. Keep learner code in the browser.
- [x] 04.5 Instructor review. Provide student and question views, pending filters, feedback history, rubrics, deadlines, cohorts and gradebook CSV. Add optional persisted progress with local fallback. Test feedback isolation, revisions, safe CSV output and restart recovery.
- [x] 04.6 Experimental Canva import. Use a course-local PNG manifest with design/page IDs, dimensions, hashes, source and reuse rights. Register each used file via record_input. Reproduce the vehicle pilot, replace one asset and verify only affected chapters render. Keep manual exports usable offline.

## 0.5 · Hybrid production

- [x] 05.1 Define validated visual style and per-cue storyboard schemas. Specify palette roles, typography, caption bounds, layout, anchor points, motion, narration, data source, native/hybrid mode and fallbacks. Reject missing cue IDs and incompatible dimensions.
- [x] 05.3 Compose independent PNG layers and compatible local SVGs in Manim. Support timed clips with regenerated timing, WebVTT and teacher slides. Preview and approve designs in Studio. Keep equations, trajectories and data transforms in code.
- [x] 05.4 Extract tested scientific primitives for densities, covariance ellipses, uncertainty bands, plots, paths, matrices, block diagrams and sensor geometry. Verify axis scaling, units and degenerate cases. Use shared experiment fingerprints in videos and labs.
- [x] 05.5 Benchmark all six lessons. Pair arm art with LS residuals, sensor acquisition with RLS updates, gyro with state prediction, IMU with fusion, radar with range/Jacobian and robot art with landmark dropouts. Compare render time, asset reuse, legibility and numerical agreement.

- [x] 05.6 Add a Publish wizard to Course Studio. Support personal preview, guest lessons and classroom setup. Preview file changes, require explicit approval, check Git media and show the callback and hosting settings. Test read-only mode and course switching.

## 0.6 · Quality and Course Studio

- [x] 06.1 Sample start, motion and end frames per cue. Check clipping, unintended overlap, font size, contrast, caption clearance, resolution, pace, speech alignment and data fingerprints. Provide timestamped evidence and intentional exceptions.
- [x] 06.3 Add storyboard, design, voice, assessment, quality and deployment workspaces to the existing planner. Preview individual cues, change voice/speed/pronunciation, show downstream rebuild costs and support cancel/resume. Test a one-cue edit through final packaging.
- [x] 06.4 Exercise agent presets for local and OpenAI-compatible backends through the existing agent loop. Report time, usage and failures on the same small course fixture.

- [x] 06.5 Validate classroom settings without displaying credentials. Preview pending database versions, initialize explicitly and test repeated runs, failed migrations and rollback.

## 0.7 · Learning and feedback

- [x] 07.1 Pause video at designated cue boundaries for predictions and hints. Preserve seek, replay, caption access and resume behavior. Verify keyboard navigation and teacher mode.
- [x] 07.2 Ground tutoring in authorized transcripts, notes and activity parameters. Cite chapter and timestamp, handle missing evidence and avoid disclosing restricted solutions. Require instructor review for generated grading suggestions.
- [x] 07.3 Add scientific rubric callbacks for RMSE, stability, covariance and innovation checks using trusted reference computations. Test known correct, incorrect and borderline submissions. Keep a human override trail.
- [x] 07.4 Aggregate completion, attempts, misconceptions and review queues by cohort. Document retention, export and deletion. Check counts against synthetic events and enforce course-level access.

- [x] 07.5 Add optional Supabase email codes alongside OIDC. Verify email delivery, expiry, logout, account mapping and reviewer isolation on staging. Preserve existing identities and the anonymous path.

## 0.8 · Publishing and languages

- [x] 08.1 Generate PDF notes, PPTX slides, revision summaries, exercise sheets, solution keys and notebooks from shared content. Extend existing notebook and teacher-slide support. Test equations, figures, page breaks and learner/instructor separation.
- [x] 08.2 Build parallel English and French editions with stable cue IDs, terminology, independent audio/timings, translated visual labels and shared numerical data. Flag stale translations and verify both editions after a source edit.
- [x] 08.3 Add local, GitHub Releases, Supabase, S3-compatible and external media adapters with checksums, captions and range playback checks. Validate an LMS export against a selected target platform and document supported interactions.

- [x] 08.4 Host a catalog of courses under one login and database. Scope navigation, media, sessions, enrollment, submissions, feedback and reviewer grants by course. Test switching between two courses with identical chapter IDs.

## 0.9 · Deployment automation

Local planning and recovery are implemented. See 09.1 below for hosted verification.


## 1.0 · Stable release

- [x] 10.1 Freeze the public API, extension contracts, schemas and CLI after compatibility tests. Provide versioned migrations, dry runs, backups, rollback and deprecation guidance from 0.3 onward.
- [x] 10.2 Automate clean installs, template upgrades, browser tests, reference renders, accessibility checks, database recovery and hosted smoke tests. Establish measured performance and cost budgets.
- [x] 10.3 Publish instructor, contributor and migration guides plus a reproducible example. Verify the release candidate from a built wheel, document known limitations and record the stable tag and maintenance backlog.

## 1.1 · Experimental hosted and provider checks

Retain the original IDs for continuity. Verify each integration before promoting it to stable support.

- [ ] 04.7 Reference migration. Compare all six chapters, submission snapshots, feedback, CSV and Cloud startup against the deployed course's documented checks. Ship a migration guide and a rollback path before upgrading the live app.
- [ ] 05.2 Add a provider interface for local art, Canva and optional generated illustrations. Use MCP for design creation and review where available. Use authenticated REST jobs for supported template autofill and export. Verify account capabilities, poll with bounds, retry transient failures, download atomically, cache by revision and verify hashes. Keep credentials and temporary URLs out of Git. Test provider failure and offline replay.
- [ ] 06.2 Add optional multimodal teaching review after deterministic checks. Bound repair rounds and spend, show before/after frames, preserve approvals and report unresolved issues. Verify with seeded layout and numerical defects.
- [ ] 09.1 Generate a reviewed publication plan for the connected branch. Run checks before push, verify the hosted revision and media, and record a known-good revision. Rehearse rollback with compatible database backups. Require explicit approval for external changes.
- [ ] 10.4 Verify Create → Preview → Publish from a clean installation for personal, guest and classroom use. Repeat with a second course sharing the deployment and document provider steps that still need an owner.

## 1.2 · AI provider choice and local generation

- [ ] 12.1 Let teachers choose a provider and model for planning, code generation and visual review in Studio and the CLI. Keep existing Copilot and command configurations working. Support Ollama first, then an OpenAI-compatible endpoint. Check model capabilities before each task and never switch to a cloud service without approval.
- [ ] 12.2 Give local models a controlled way to read approved sources, propose course edits and repair failed renders. Restrict writes to the course workspace, isolate generated code, cap retries and show the teacher the changes before final rendering.
- [x] 12.3 Build a small lesson with a real, openly licensed local model and no Copilot login. Test a failed render and recovery. Record model licence, hardware, runtime, output quality and unresolved errors. Report vision results separately from the simulated review checks in 06.4.

## 1.3 · Subscription-free setup and authoring

- [x] 13.1 Add a setup wizard with manual, local AI and hosted AI options. Check dependencies, available memory and model downloads. Explain which steps need internet access and which may incur charges.
- [ ] 13.2 After initial setup, disconnect the network and create, revise, narrate, render and play a lesson with Manim, Kokoro and Streamlit. Repeat with AI disabled. Verify that neither path needs Copilot, Canva or cloud credentials.

## 1.4 · Reusable illustrations

- [ ] 14.1 Build a searchable library on the existing artwork manifest and provider work in 05.2. Support local PNG and SVG files, manual Canva exports and optional connected providers. Preserve attribution, reuse rights and revision hashes across courses.
- [x] 14.2 Reuse one illustration in two courses, update it in one and verify that only dependent scenes rebuild. Confirm both courses still render offline without a Canva account.

## 1.5 · Static HTML publishing and video delivery

- [x] 15.1 Export a learner-only site with navigation, videos, captions and browser-compatible exercises. Keep Streamlit for Python simulations. List unsupported activities before export and provide a snapshot or link for each. Exclude answer keys, credentials and classroom records.
- [ ] 15.2 Reuse the media adapters from 08.3. Test bundled and externally hosted video, seeking, captions and missing media on a static server under a project subpath. Document deployment to GitHub Pages or Netlify without committing large videos to Git.

## 1.6 · Visual editing in Course Studio

- [ ] 16.1 Add a storyboard and timeline for moving scenes, adjusting cue timing and previewing synchronized narration, captions and artwork. Support undo and preserve hand-written Manim code. Verify that a single cue edit rebuilds only affected outputs.

## 2.0 · Streamlit learning platform

[Classroom edition scope and upgrade](docs/v2.md). Keep full acceptance items open where classroom trials, account verification, external services or parity checks remain. The shipped workflow includes account routing, draft restoration, numeric grade policies and a personal completion record. The EKF adapter, Docker grading and public media delivery are pilots.

Keep standalone courses usable offline, offer a single-course classroom and extend the [shared catalog](docs/catalog.md) for trusted teaching teams. Build on [classroom storage](docs/classroom.md) and [exercise hooks](docs/ui-hooks.md). This track can proceed independently of the editor evaluation. Existing hosted checks #11 and #17 still apply.

- [ ] LP.1 Adapt the EKF labs as a staging reference course [#35](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/35)
- [ ] LP.2 Unify sign-in, enrollment and course roles [#36](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/36)
- [ ] LP.3 Save drafts and resume learning across courses [#37](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/37)
- [ ] LP.4 Generate Python labs and verify grades in isolation [#38](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/38)
- [ ] LP.5 Build a course-scoped instructor dashboard [#39](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/39)
- [ ] LP.6 Unified Course Deployment Wizard (Supabase, GitHub, Streamlit) and external media [#40](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/40)
- [ ] LP.7 Configure assignments, deadlines and weighted grades [#41](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/41)
- [ ] LP.8 Course certificates, consent and public verification [#42](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/42)
- [ ] LP.9 Suggest teaching improvements from learning analytics [#43](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/43)

**First integrated milestone.** Publish the [EKF reference](https://github.com/Mohamed-Elsherbiny/ekf_streamlit_app_cu) and a second course in staging after LP.1–LP.6. Demonstrate all four sessions, 14 exercises, narrated playback, restored work, verified results and instructor analytics. Switch courses under one login and prove enrollment and grades stay separate. Use synthetic learners and leave production untouched.

## Post-v2.0.1 · EKF parity and material-to-deployment plan (27 December 2026)

**Baseline:** [Classroom edition v2.0.1](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/v2.0.1/docs/v2.md), [classroom configuration](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/v2.0.1/docs/classroom.md), [catalog](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/v2.0.1/docs/catalog.md), [Cloud deployment](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/v2.0.1/docs/streamlit-cloud.md) and [EKF reference repository](https://github.com/Mohamed-Elsherbiny/ekf_streamlit_app_cu). Audit of documentation and source, not a live system test. All work remains on existing issues; no duplicate tracker or new release claim. Use synthetic learners, a fresh staging project and app, and a separate private branch/repository. **Do not connect to, modify, migrate, or deploy the existing production EKF database or application.**

### Parity inventory

| Capability | EKF reference | Course Kit v2.0.1 baseline and remaining gap | Ticket |
| --- | --- | --- | --- |
| Interactive engineering coursework | Four labs, 14 exercises, real/uploaded phone data, radius handoff, numerical diagnostics | Experimental four-chapter importer, synthetic probes and local handoff; restore authorized real data workflows and compare reference results, render/review media | #35 |
| Identity and enrollment | Email/password, full name, confirmation codes, resend, recovery; GitHub-verified instructor certificate access | OIDC and experimental Supabase email codes; immutable issuer/subject grants and scoped catalog enrollment; live auth, enrollment administration/revocation and recovery need proof; optional password compatibility should be a deliberate decision | #36 #11 |
| Learner workflow | Submitted code/progress restored on login; unsubmitted session edits may be lost | Optional progress/drafts, immutable attempts and next-task navigation; prove cross-device restore, save/conflict states and student usability | #37 |
| Trusted grading | Separate self-reported and verified columns, check results, regrade; optional server verification | Browser practice plus separate experimental Docker operator batch appending feedback; full numerical equivalence, distinct verified provenance tied to attempt/version, safe regrade and isolation remain | #38 #41 |
| Instructor review | Gradebook, independent metrics dashboard and confirmed roster including non-submitters | Course-scoped review, weighted results and CSV; add full roster, cohort/verification coverage, drilldown and audit trail | #39 |
| Assessment rules | Latest exercise submission and verified average over 14 items | Weighted assessments, deadlines, attempt caps and pending grades; document equivalence mode, extensions and explicit grade breakdown | #41 |
| Course credentials | Instructor-approved award levels, PDF, student opt-in exact-ID verification, revocation, LinkedIn actions, private draft email export | Printable private completion record only; separate persistent awards, explicit issuer approval, scoped authorization, consent and public verification | #42 |
| Deployment | GitHub → Streamlit with project-specific Supabase migrations, auth settings and secrets | Quick ZIP, local migration preview/apply, guided empty-repo upload, custom lab catalog and manual Streamlit setup; unify target checks, safe publish, actual hosted verification and recovery | #40 #11 #17 |
| Media | Interactive labs; videos not a prerequisite | Optional offline render and experimental public hosted-video workflow; actual large transfer, access, captions and recovery remain unverified | #40 |

Source pointers for future implementation: kit `scripts/ekf/build.py`, `src/course_kit/classroom/service.py` (versioned kit_work/feedback/progress/drafts and server-mediated course scoping), `src/course_kit/classroom/ui.py`, `src/course_kit/classroom/grader.py`; EKF `core/auth_progress.py`, `core/regrade.py`, `core/sandbox.py` and `supabase/migrations/20261227002412_008_scoped_certificate_reads.sql`. Preserve the kit's immutable attempts and draft separation rather than copying the reference's mutable submission storage. Do not copy reference secrets, identity allowlists, production URLs or grading records.


**Foundation development increment:** [pilot guide](docs/deployment-wizard-pilot.md) adds explicit database target confirmation, owner-attested hosted revision receipts and offline EKF inventory/official-grader baseline. Local focused tests passed; full Studio/hosted tests, numerical equivalence and publication resume remain pending.

### Delivery order and acceptance gates

| Order | Priority / owner | Dependencies and measurable acceptance |
| --- | --- | --- |
| A · Core wizard foundation + reference inventory | P0 #40 (core), #35 | Implement local wizard plan, target guards, safe package profiles and idempotent retry with simulated services; inventory all four labs/14 IDs, validate instructor solutions and compare numerical outputs. Guest course works with no credentials. |
| B · Classroom storage and identity | P0 #36, #37 | A's target/profile; verified provider issuer/subject, enrollment independent of signup, role routing without selector; transactional migrations with separate runtime privileges, two students/two courses with duplicate IDs, draft/attempt isolation, restore/revocation and no privileged secrets in Git/client/logs. |
| C · Trusted assessment | P0 #38; P1 #39, #41 | #35–#37; all 14 graders exercised with correct/partial/wrong/timeouts; trusted check/score provenance tied to immutable attempt and pinned grader version; no untrusted Python on Streamlit; verified vs pending/manual grade distinctions, roster includes non-submitters and weighted CSV matches fixtures. |
| D · Fresh hosted pilot | P0 #40, #11, #17; #18 instructor trial | A–C for full classroom readiness; guest and basic classroom wizard pilots may precede C. Allocate separate Supabase project/private GitHub repo/new Streamlit staging app; reviewed migrations, remote SHA, actual hosted revision/build, correct callback and one teacher/two students with explicit approval. Demonstrate enrollment, submissions, feedback and restart, retry failed deploy and restore compatible backup separately. 4/5 instructors independently publish a test class and enroll a learner. |
| E · Credentials | P1 #42 | #36, #38, #39, #41 and stable wizard URL; synthetic teacher explicitly issues awards; student alone enables sharing; private PDF, exact-ID public verification/QR and LinkedIn path; revoke award/consent and prove denial; no public roster or private grades. |
| F · Advanced media and wider learning platform | P1 #40 media; P2 #43 | D, with #28 cost/provider UX; 5–7 GB representative fixture on authorized staging, resumable transfer, range seeking/captions and private/public link policy; analytics privacy and approved republishing. |

### Unified wizard UX contract (#40)

One Publish flow for Quick, trusted custom multi-chapter and catalog apps; resume after interruption. Guest mode skips classroom steps.

1. **Course readiness** — choose access mode, target, validated runtime/entry point, optional media and grading; review files, cost and visibility.
2. **Connect Supabase** — create/select isolated project through supported documented interfaces or a guided dashboard handoff; confirm target, configure auth/SMTP/callbacks, reviewer/enrollment, preview migrations/backup and apply only after approval. Recheck schema and least-privilege access. Never expose DB URI, service key or OAuth secrets in Git, logs, exported packages or client.
3. **Connect GitHub** — authenticate, approve private repo and file list, scan outgoing content/history, push reviewed revision (no force) and verify remote SHA. Reuse existing publisher for updates.
4. **Connect Streamlit** — create/select app using supported interfaces; guided owner handoff if provisioning/secrets cannot be automated through documented APIs. Show exact repository, branch, entry point and Python version, provide private secrets copy step and verify actual URL, callbacks and build. Never claim deployment from Git success alone.
5. **Verify and share** — show redacted receipt, migration version, expected/observed revision, auth/access/media checks, unresolved tasks and rollback path. Mark Ready only after checks pass; do not mark live sign-in/persistence/recovery on simulated evidence. Reuse #11 and #17 rather than creating duplicate hosted tickets.

### Zero-configuration teacher acceptance (existing #40, #28, #18)

The standard teacher path is **Import → Review outline → Build → Preview → Classroom → Publish → Share**.
No terminal commands, SQL editor, manual TOML edits or Git workflows should be required for the routine
path. Provider registration/consent, pricing approvals, secure first-time credential entry and documented
Community Cloud dashboard actions are legitimate handoffs; Studio must return to the same course and stage.
Do not implement undocumented deployment APIs or claim that a Git push proves a running classroom.

- [ ] LP.6a Separate teacher-facing decisions from advanced technical controls; preserve stage/target across reruns and restarts.
- [ ] LP.6b Reuse scoped provider authorization; new-project preview and cost approval, private settings creation,
  auth/SMTP and verified enrollment setup, migration/backup checks, least-privilege separation. Durable credential
  storage must use platform security facilities, with explicit disconnect; never store tokens in course files.
- [ ] LP.6c Create only the approved empty private GitHub repo, verify identity/visibility and remote SHA, provide
  exact Community Cloud entry point/Python/private secrets handoff. No unsupported hosting automation.
- [ ] LP.6d Offer a shared trusted-team classroom portal with multiple distinct course IDs and one login/database;
  add/update individual courses through reviewed fast-forward publication without replacing prior student work.
- [ ] LP.6e On isolated staging, prove both initial publication and restart/rollback of two courses. #18 requires
  4/5 teachers to finish independently without terminal/SQL/config editing; record unavoidable provider
  handoffs separately. #11 live sign-in remains deferred until authorized.

Initial implementation slice: provider connection/provisioning controls, ignored first-time email-code settings,
retained preview/revision, and new shared-portal runtime package. Mock and local tests are not live evidence;
existing portal updates, persistent connections, verified auth/SMTP and automated deployment recovery remain open.

Release gate: #31 remains the release readiness owner. Report local/CI, staging and hosted evidence separately. The owner previously deferred live sign-in testing; require new authorization and separate staging accounts before closing #11 or claiming full live parity. Keep previous release, standalone guest/offline and update/rollback paths functional. No production changes or release are authorized by this roadmap.

## Post-deployment · Smart Teacher & Adaptive Learning (28 December 2026)

Parent [#49](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/49). Optional track after the existing classroom and deployment milestones, not a prerequisite for LP.6a–e, the EKF parity plan, hosted gates #11/#17, instructor trials #18 or release readiness #31. P2 work starts when it does not divert unblocked P0/P1 work; isolated mock prototypes can proceed independently. P3 simulation/voice experiments do not gate the initial tutor release. This is planning, not implementation or a release commitment.

### Architecture and delivery

The tutoring runtime is independent of the course-generation/authoring agent (#15). Extend the existing Full Course Studio, runtime-only snapshot, Streamlit hooks and course-scoped classroom service; do not introduce a second publisher, login or grading system. Proposed versioned per-course configuration defaults off, with server-only private credentials, optional pinned runtime extra, chat and embedding adapter protocols, instructor-approved content index, and course/student-scoped data and usage controls. Support local/open-weight inference (Ollama or compatible endpoints), hosted open-weight routes and commercial providers; verify adapter-specific capabilities, terms and costs before use. No automatic provider fallback, paid probes or external data transfer. Community Cloud calls a reachable external inference endpoint; no model weights or training on the app host.

- [ ] ST.0 Track the optional Smart Teacher and adaptive-learning epic and integration acceptance [#49](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/49).
- [ ] ST.1 Provider adapters, model selection, streaming and mock contract tests [#52](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/52).
- [ ] ST.2 Approved course knowledge, scoped retrieval, versioned indexing and lesson/cue citations [#50](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/50).
- [ ] ST.3 Authenticated student profiles, optional Supabase migrations and institutional privacy review [#51](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/51).
- [ ] ST.4 Teaching/assessment policy, answer-key protection, injection resistance and atomic budgets [#54](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/54).
- [ ] ST.5 Studio configuration, accessible learner chat and optional hosted integration [#56](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/56).
- [ ] ST.6 Adaptive formative practice and evidence-based learner guidance [#55](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/55).
- [ ] ST.7 Future approved simulation tools and validated interactive visualizations [#53](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/53).
- [ ] ST.8 Future opt-in speech input/output and text fallback [#57](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/57).

| Phase | Dependencies | Acceptance gate |
| --- | --- | --- |
| A · Contracts | #52; coordinate #15/#28 | Disabled means zero new dependencies/calls; deterministic fake, explicit open-weight and commercial endpoint probes with approval; streaming/cancel/timeout/redaction tests. |
| B · Grounding and private storage | #50/#51 after contracts; #36/#37 for connected readiness | Approved student-visible excerpts only, math-aware retrieval, versioned citation anchors; at least 18/20 seeded relevant queries in top 5, no private keys/answers or cross-course retrieval; two learners/two courses with duplicate IDs, export/delete/retention, migration rerun and rollback. Supabase PostgreSQL with reviewed optional pgvector; local rehearsal without cloud. |
| C · Safe tutoring | #54 after A/B, #38/#41 assessment policy | Server-derived graded context, deterministic retrieval exclusion and restricted hints; no grade writes or arbitrary execution. Test injection, canaries, revoked access, concurrent quota reservations, estimated vs actual usage, provider outage and emergency disable. |
| D · Optional MVP | #56 after A–C; #40 core, #11/#17 for hosted evidence | Existing Studio build/review/Publish flow adds tutor toggle, model, lesson sources, teaching language/style, assessment/retention/budget controls, approved preflight and private Secrets handoff. Learner opens chat in main lesson without role selector; accessible streaming/citations/reset and graceful offline/outage fallback. Fresh/upgrade Quick, multi-chapter and catalog; exact revision, external endpoint, restart, sign-out, isolation and disable on separate approved Cloud staging. 4/5 instructors independently configure/preview after existing publishing trials. |
| E · Adaptive follow-on | #55 after MVP; #37/#39/#43/#20/#21 | Use consented, course-scoped learning evidence with provenance and uncertainty; explain recommendations, let learners correct/reset/override; verified practice only, no grade changes; reuse aggregate analytics and evaluation tickets. No effectiveness claim without evidence. |
| F · Future experiments | #53/#57 after MVP | Teacher-approved typed simulation tools with bounded parameters, outputs checked against deterministic EKF fixtures and no generated code execution; opt-in microphone, transcript preview, provider privacy/budget, no raw-audio retention by default, text fallback. |

**Safety and release:** guest/offline/static and existing signed-in courses remain functional with tutor off or unavailable. MVP is enrolled/authenticated by default, with no privileged tutor writes, secret leakage or unreviewed sources. Keep tutor history separate from academic work. Before real student use, obtain institutional review of lawful basis, notice, DPA, provider terms, residency/transfers, data minimization, retention/deletion, accessibility/minors and DPIA as applicable; do not claim compliance based on tests. Reuse #39/#43 for aggregate instructor analytics, #20/#21 for learning-evidence research (no duplicate analytics or research issue). Record simulated, CI and actual hosted evidence separately; previous live auth remains deferred until separate approval. Use disposable synthetic accounts and staging only; never modify production databases/deployments, or authorize spend/release from this roadmap.

## Studio migration · React and FastAPI

The [course library](docs/course-library.md) covers local authoring, practice, ordering, persistence and Streamlit export. The Streamlit authoring workspace was removed on 31 December. The Streamlit player stays. Its guided classroom setup, provider connections and first upload have no screen in the React app yet; `course-kit deploy` covers packaging and publishing.

The merged local FastAPI job-controller increment ([#66](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/66), [CI](https://github.com/Mohamed-Elsherbiny/EduStudio/actions/runs/52320043942)) exposes status, cancellation and digest-bound review, submission and resume for validation and draft factory builds in explicitly supplied course folders. It reuses the detached worker; custom agent plans and detailed logs stay in the `course-kit jobs` commands. Next, verify interrupted builds and recovery in real instructor sessions, then add classroom settings, credential connections and publishing to the React app. Preserve explicit approvals and test rollback with isolated fixtures. Evaluate desktop packaging after the browser workflow passes instructor trials.

### Create a course from material

This comes before the remaining usability work. Teachers should correct a draft built from their own files, not fill in every field. See [ADR 0011](docs/adr/0011-course-plans-from-material.md).

- [x] GEN.1 Accept slides, documents, notebooks, data, code and ZIP files in **My courses**. Convert them locally, send only an approved set to Copilot with read-only tools, and show an editable plan with sources that becomes a course.
- [ ] GEN.2 Carry equations, code and figures from the material into lessons and videos. Do this with UI.3. Written lessons are plain text until then.
- [x] GEN.3 Write each planned lesson with explanations, worked examples and practice questions. Show progress per lesson, keep finished lessons after a stop or failure, and let teachers rewrite one lesson. Report source passages and mark content that has none.
- [x] GEN.4 Let teachers choose Copilot, Ollama or another server on their computer for planning and writing, with no fallback between them. Recalculate simple sums, ask for one correction and show remaining doubts until the lesson is fixed.
- [x] GEN.5 Make narrated, captioned Manim videos for one or all lessons from **My courses** with the offline voice. Allow a stop and retire a video when its lesson changes.
- [ ] GEN.6 Replace text-only video scenes with drawings, plots and equation animations that fit each scene. Prefer checked templates over generated code. Offer interactive labs by passing the reviewed plan to the course factory.
- [ ] GEN.7 Compare Copilot and several open models on real lectures. Record wrong answers, missed content, time and memory. Choose a recommended local model from the results.

### Course library usability

A walkthrough on 28 December found problems that would distract from the instructor comparison in #18. Work in this order.

- [x] UI.1 Repair undo, refresh, the export page header and early answer reveal. Add autosave, a link to each unfinished field, a preview beside the editor, and duplicate and delete in **My courses**.
- [x] UI.2 Export the full guide inside **My courses** and retire the separate single-lesson editor.
- [ ] UI.3 Support equations, images and code in scenes, then more than two choices and more than one question per lesson. Version the saved format, keep existing projects and JSON files readable, and carry the content through the HTML guide, Markdown and narration.

### Instructor comparison

The [local prototype and browser measurements](https://github.com/Mohamed-Elsherbiny/EduStudio/blob/75e06fd/experiments/studio/README.md) cover scene editing,
export and an automated accessibility check. The React app replaced the Streamlit editor on 31 December, before instructor testing.

- [ ] 20.1 Compare the React editor with release 2.0.1 using the same editing and publishing tasks. Measure teacher task completion, timeline responsiveness, accessibility and maintenance cost. Keep the Python core, CLI, existing course files and Streamlit player usable independently.

## Ticket queue and evidence

Use the first unblocked P0 ticket, then P1 integration, P2 development and P3 studies. These are scheduling priorities. The original P1 outline is a feature name. Keep the working order above. Each time work starts, stalls, passes checks or merges, update this table and the [checkpoint](docs/progress.md) with the issue, revision or PR, evidence and next action. Link new work to an issue before implementation. Put each ID as a separate token in the scope column. Run `python -m unittest discover -s tests -p test_roadmap_tickets.py` to check coverage. Leave parent tasks open until their own acceptance checks pass.

This index includes pending work from PRs #4–#6. CI success alone does not mean a change has merged or reached a live classroom.

| Ticket | Priority | Roadmap scope | Evidence and next step |
| --- | --- | --- | --- |
| [#11](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/11) | P0 | P0.3b P0.3c ED.1 | Pending authorized classroom testing. See #11 for the acceptance checklist. |
| [#25](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/25) | P0 | P0.3 09.1 | [PR #33](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/33) in review. Four local checks passed. Follow-up in #17. |
| [#8](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/8) | P0 | 13.2 | PR #23 passed CI. Synthetic narration diagnostics only. |
| [#12](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/12) | P0 | UX.3 13.1 13.2 | Needs clean Windows and macOS hosts. Verify interrupted setup, offline voice and repair after #8. |
| [#72](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/72) | P0 | PILOT.1 | Import and review real lecture materials. |
| [#73](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/73) | P0 | PILOT.2 | Check solutions and preserve reviewed work through retry. |
| [#74](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/74) | P0 | PILOT.3 | Render and export a complete learner app. |
| [#18](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/18) | P0 | UX.2 ED.5 20.1 UI.1 UI.2 UI.3 GEN.1 GEN.2 GEN.3 GEN.4 GEN.5 GEN.6 GEN.7 | React library, FastAPI and scoped job controls available for comparison. UI.1, GEN.1 and GEN.3 to GEN.5 passed local checks with synthetic files, one live Copilot plan, a local Qwen3 8B run and real narrated renders. Next GEN.2 with UI.3, then GEN.6. Connect job controls to the React UI, then test with five instructors. Use observed friction to prioritize provider, art, timeline and frontend work. |
| [#17](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/17) | P0 | P0.3 09.1 10.4 08.4 | After #11 and #25, rehearse shared publishing, enrollment and rollback. Verify two courses with overlapping IDs. |
| [#7](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/7) | P1 | 04.7 | PR #22 passed CI for frozen SQLite comparisons. |
| [#10](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/10) | P1 | 04.7 09.1 | Needs private six-chapter rehearsal after #7 and before wider rollout. |
| [#9](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/9) | P1 | P1 09.1 09.1a 08.3 | PR #24 passed CI. Local 6 GiB transfer only. Check actual deployment in #17. |
| [#26](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/26) | P1 | 14.1 14.2 | Verify library integration after PR #5. |
| [#27](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/27) | P1 | 15.2 | Verify nested playback after PR #5. |
| [#28](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/28) | P1 | UX.5 12.1 12.2 12.3 13.1 13.2 15.1 15.2 | Combine offline authoring, provider choice and cost-aware sharing after #12, #15 and #27. |
| [#31](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/31) | P1 | Release | Add explicit installed-wheel React browser checks and the EduStudio CLI alias; keep fresh/upgrade and reference-course rehearsal gates. Record published evidence separately; no release authorized. |
| [#13](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/13) | P2 | 05.2 | Needs authorized Canva test environment. Verify failure and offline replay. |
| [#14](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/14) | P2 | 06.2 | Independent synthetic defect checks can start before live provider evaluation. |
| [#15](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/15) | P2 | 12.1 12.1a 12.2 | After PR #6, extend beyond text probes to controlled code and vision tasks. |
| [#16](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/16) | P2 | P1 16.1 16.1a | After PRs #5 and #6, verify selective rebuilding and learner history. |
| [#19](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/19) | P2 | ED.2 ED.3 ED.2–3 ED.3a ED.8 | Needs independent technical and teaching reviews, reuse evidence and measured data. |
| [#29](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/29) | P2 | UX.6 | Bundle reusable examples. Base editor decisions on #18 and #19. |
| [#20](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/20) | P3 | ED.4 ED.4a ED.7 | Begin with synthetic events after PR #6. Require privacy review, calibration and transfer evidence before wider use. |
| [#21](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/21) | P3 | ED.6 | Needs reviewed materials, study approval and participants. |
| [#35](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/35) | P0 | LP.1 | [2.0 scope](docs/v2.md) · Inventory and synthetic practice available; [#60](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/60) safeguards import retries, [#62](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/62) corrects radius source. Full numerical and hosted parity pending. |
| [#59](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/59) | P0 | EKF retry | Closed by [#60](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/60); CI passed, exclusive plan and handled failure/retry tests. |
| [#36](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/36) | P0 | LP.2 | [2.0 scope](docs/v2.md) · Generated email-code settings now accept learners without a cohort; local synthetic regression. Remaining self-registration, recovery, administrator and real provider/role verification gates stay open. |
| [#37](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/37) | P0 | LP.3 | [2.0 scope](docs/v2.md) · Learner recovery: conflicting drafts preserve local copy and offer explicit latest-draft reload; ambiguous submission response can retry the same immutable snapshot. Broader cross-device, mobile and hosted acceptance pending. |
| [#38](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/38) | P0 | LP.4 | [2.0 scope](docs/v2.md) · Full acceptance pending. Import notebook or lecture exercises into a reusable schema with starter code, numerical checks, points, thresholds and attempt limits. Require teacher review of solutions and tests. |
| [#39](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/39) | P1 | LP.5 | [2.0 scope](docs/v2.md) · Instructor roster now includes configured learners without submissions; weighted metrics distinguish missing, awaiting grade and earned zero. Local SQLite evidence; verified grade provenance, full dashboard and staging acceptance remain open. |
| [#40](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/40) | P0 core / P1 media | LP.6 LP.6a LP.6b LP.6c LP.6d LP.6e | [#61](https://github.com/Mohamed-Elsherbiny/EduStudio/pull/61): merged: explicit provider setup, private settings and new shared portal packaging; local/CI checks only. Local job API now adds a reviewed build/resume boundary; teacher UI integration pending. Core first; #11 #17 hosted gate, #18 instructor trial; existing portal update and external media later. |
| [#41](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/41) | P1 | LP.7 | [2.0 scope](docs/v2.md) · Full acceptance pending. Add cohort schedules, time zones, extensions, attempt policies and assessment weights with validation and student previews. |
| [#42](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/42) | P1 | LP.8 | Private completion record shipped; scoped explicit awards, PDF, consent, exact-ID verification, revocation and LinkedIn after #36 #38 #39 #41. |
| [#43](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/43) | P2 | LP.9 | [2.0 scope](docs/v2.md) · Full acceptance pending. Use aggregate exercise outcomes to identify difficult concepts and link evidence to lesson revisions in Studio. Coordinate with #20 and #21. |
| [#49](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/49) | P2 | ST.0 | Planning only; MVP after existing P0/P1 milestones, no reverse dependency. |
| [#52](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/52) | P2 | ST.1 | Provider contracts/mock, approved local/open-weight and commercial tests; coordinate #15 #28. |
| [#50](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/50) | P2 | ST.2 | Approved index, retrieval/citations and injection/cross-course tests; integrate #52 #51. |
| [#51](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/51) | P2 | ST.3 | Scoped tutor data and optional Supabase migrations; #36 #37 identity/progress; privacy review. |
| [#54](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/54) | P2 | ST.4 | After #52 #50 #51 and #38 #41; hints, red-team and atomic budget checks. |
| [#56](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/56) | P2 | ST.5 | After #52 #50 #51 #54; reuse #40 #11 #17, optional Studio and hosted tutor MVP. |
| [#55](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/55) | P2 | ST.6 | After #56; reuse #37 #39 #43 #20 #21; evidence-based practice, not grading. |
| [#53](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/53) | P3 | ST.7 | After MVP and #35; bounded approved tools, deterministic numerical tests. |
| [#57](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/57) | P3 | ST.8 | After MVP and #51; optional speech, consent, deletion, text fallback. |
| [#30](https://github.com/Mohamed-Elsherbiny/EduStudio/issues/30) | Archive | P0.1 P0.2 P0.3a P0.3b UX.1 UX.4 04.1 04.2 04.3 04.4 04.5 04.6 05.1 05.3 05.4 05.5 05.6 06.1 06.3 06.4 06.5 07.1 07.2 07.3 07.4 07.5 08.1 08.2 08.3 08.4 10.1 10.2 10.3 12.3 13.1 14.2 15.1 | All 40 checked items on main at d33e5c3. The closed import preserves scope and does not certify later rollout. |
