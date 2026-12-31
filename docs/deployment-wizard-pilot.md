# Deployment wizard: first foundation increment (#40, #35)

> **Release 2.0.1.** These screens belong to the editor of [release 2.0.1](https://github.com/Mohamed-Elsherbiny/EduStudio/releases/tag/v2.0.1). In the development version use [My courses](course-library.md) for lessons and [complete courses](full-course-studio.md) for publishing.

This increment extends the existing Studio Publish interface. It does not create
a second publisher, provision cloud services, or claim hosted verification.

## Classroom target check

In the existing advanced Studio, select Share → Classroom and enter the intended
Streamlit address. Set up private configuration as described in [Classroom](classroom.md).
In the database section confirm the isolated target by entering the exact 20-character
Supabase project ref (direct or session pooler URI) or a dedicated non-Supabase
PostgreSQL hostname. A shared Supabase pooler hostname is not enough. When using
Supabase email codes in this flow, the project refs must match; for independent
identity and database services use the documented configuration/CLI separately.
Review the target and backup before applying migrations. Settings changes require
another preview. The target check is local only; it is not proof of server-side
authorization, data isolation or a secure runtime database role.

## Hosted handoff and evidence

Use the existing reviewed GitHub publication and Community Cloud handoff.
In the verification section enter the full expected GitHub SHA and the observed
hosted SHA, branch and app URL. For a supported staging app, use the existing
[revision probe](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery).
A revision mismatch or incomplete owner-confirmed checks leaves the receipt pending.
Guest checks omit database and identity requirements. The classroom receipt also
requires confirmed database target, auth, separate learner isolation, submission
restoration, feedback and separate recovery rehearsal.

The JSON receipt contains public deployment identifiers and manual check results,
not credentials or student records. Keep it with the private deployment evidence.
It is an **owner attestation**, not an automated proof; checkboxes reset when the
target, branch or revisions change. Download before closing Studio. Durable resume
and provider-backed verification are subsequent work; do not mark a live rollout
complete from local checks or a GitHub upload.

## EKF reference verification

Against a reviewed, local checkout, run from the kit repository:

```sh
uv run python scripts/ekf/inventory.py ../ekf_streamlit_app_cu
uv run python scripts/ekf/check_reference.py ../ekf_streamlit_app_cu --reviewed-source
```

The first command parses the literal registry, grader mapping and instructor
starter/solution fields without importing or executing reference files.
The importer now checks that inventory before generating a course.
The second command imports the trusted numerical modules only, and executes the
reviewed instructor literals using the original official graders. Run on a disposable
local environment, never with untrusted code or production credentials. It does
not call the reference auth or regrade modules or read submissions from Supabase.

Initial local evidence: all 14 IDs mapped, all 14 official solutions passed, all
14 official starters failed. This is a baseline, not a proof of equivalence for
partial/wrong submissions or the kit Docker worker. Detailed numerical equivalence,
real phone data and UI trials remain tracked by #35 and #38.

No production EKF database or deployment was accessed. Full Studio and provider
tests, hosted identity/recovery, durable wizard state, automation and certificate
parity remain open.
