# ADR 0012: Animated courses in My courses

Status: accepted (awaiting review) · 2026-12-31

## Context

Only the terminal could create a course with custom animations (`course-kit new`) or change one with
Copilot (`course-kit revise`). Teachers who used Studio got narrated text slides instead.

## Decision

1. **The factory is reused, not copied.** The job operation `factory_run` runs `course-kit new`, `revise`
   and `build` as argument vectors from the engine's environment. Studio reads progress from
   `build/factory/state.json` and `docs/course_outline.json`.
2. **The reviewed plan is the author's brief.** Studio scaffolds `<library>/Courses/<name>`, copies the
   converted files and writes the plan to `sources/raw/brief.md`, which the factory already follows over
   its own inferences. This is local. The folder exists first because plans and jobs belong to a course.
3. **Every build is an approved job** (ADR 0005). The review shows the approvals, a notice that Copilot can
   run programs and is not sandboxed, and an estimate from the chapters already built. The digest covers
   the arguments, the material, the brief, the outline and the factory settings.
4. **One chapter first.** `new` stops after the first chapter. The rest needs another approval.
5. **Continue means the same request.** It never builds more chapters than were approved. After a revision
   whose edits are finished, it only makes the missing videos.
6. **Jobs are detached,** so a build of several hours survives a closed browser or Studio. This differs
   from quick lesson videos, which stop with Studio. Student previews also stop with Studio.
7. **Outline IDs are untrusted.** The agent writes them and they become file paths, so other characters
   than letters, digits, `_` and `-` are refused.

## Consequences

- Animated courses need Copilot. A course planned with a local model says so before anything is sent.
- `revise` edits the course directly, as in the terminal. Each step is a Git commit that can be reverted.
- Putting the course online still uses the `deploy` commands.
