# ADR 0011: Courses from the teacher's material

Status: accepted (awaiting review) · 2026-12-28

## Context

The factory already converts slides, notebooks and documents and plans a course from them, but only
for a complete course repository. **My courses** accepted one PDF at a time and left the teacher to
fill in every field. Teachers need a suggested plan they can correct before any lesson is written.

Uploaded files are untrusted. They may contain private data, and text that reads as instructions.

## Decision

1. **Reuse the factory's converter and outline vocabulary.** `studio/planner.py` runs `ingest` on a
   private copy of the files. A plan uses the outline's `parts`, `chapters`, `objective`, `key_idea`,
   `example`, `sources` and `open_questions`, so later steps can hand it to the factory.
2. **Nothing is sent before approval.** Conversion is local. The approval is the digest of the
   converted file list, so adding or removing a file requires another review. Removing a file
   rebuilds the converted copies.
3. **The agent can only read.** `CopilotAgent` allows every tool because it writes a course in Git.
   Planning needs none of that. The CLI gets `view`, `grep` and `glob`, no shell, write, web or MCP
   tools and no custom instructions. The plan is its reply, and Studio writes it.
4. **The reply is data.** It must match the plan schema, lengths are clipped and only sources that
   match an uploaded file are kept. The interface marks lessons without one.
5. **No job worker.** ADR 0005 jobs belong to a course folder, which does not exist yet. One plan runs
   at a time as a child of Studio and can be stopped. A plan cut short by closing Studio is reported
   as interrupted.
6. **The material belongs to the course.** It stays under `~/Course Kit/Studio/material` for lesson
   writing, and is deleted with the plan or the course.
7. **The teacher chooses the model, and nothing falls back.** `studio/writers.py` runs Copilot, Ollama
   or a chat completions server. Local addresses must be loopback HTTP, and Ollama cloud models are
   refused. A local model has no tools, so excerpts that cover every section go into its prompt.
   Ollama gets an explicit context size, because it otherwise drops the start of a long prompt.
8. **One request per lesson.** Written text is stored under a hash of the planned lesson. Finished
   lessons survive a stop, moving a lesson keeps its text and editing the plan retires it.
9. **Sums are recalculated, not trusted.** `studio/checks.py` parses plain arithmetic without `eval`.
   A mistake triggers one correction. What remains is shown in the plan and in the editor.
10. **Videos use the trusted lesson template.** `studio/videos.py` runs `quick_course` in a worker
    process that can be stopped. No model writes Manim code here. A video is stored under a hash of
    its lesson text, so an edited lesson never shows an old video.

## Consequences

- Tests replace the command with a script and never call Copilot.
- `--available-tools` is a restriction of the CLI, not a sandbox. Teachers are still told to remove
  private data.
- Lessons are plain text and videos show that text. Equations, figures and drawings are GEN.2 and GEN.6.
- The arithmetic check misses mistakes in units, reasoning and facts. Teacher review stays required.
