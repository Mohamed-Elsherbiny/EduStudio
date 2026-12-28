import React from "react";
import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import "./theme.css";
type Lesson = {
  chapter: string;
  title: string;
  goal: string;
  scenes: string[];
  question: string;
  answer: string;
  alternative: string;
  feedback: string;
};
type Course = { title: string; lessons: Lesson[] };
type Project = { id: string; rev: number; course: Course };
type Card = { id: string; title: string; count: number; modified: number };
const blank = (): Lesson => ({
  chapter: "",
  title: "",
  goal: "",
  scenes: [""],
  question: "",
  answer: "",
  alternative: "",
  feedback: "",
});
const sample: Course = {
  title: "Robots in motion",
  lessons: [
    {
      chapter: "Measuring motion",
      title: "How far will the robot go?",
      goal: "Predict distance from speed and time.",
      scenes: [
        "A robot travels at a steady 2 metres per second. Imagine marking its position each second.",
        "After three seconds it has crossed three equal intervals. Multiply speed by time to find the distance.",
      ],
      question: "How far does it travel in three seconds?",
      answer: "6 metres",
      alternative: "5 metres",
      feedback: "Each second adds two metres. Three groups of two make six.",
    },
  ],
};
const fields = [
  "title",
  "goal",
  "question",
  "answer",
  "alternative",
  "feedback",
] as const;
const ready = (l: Lesson) =>
  fields.every((k) => l[k].trim()) &&
  l.scenes.every((s) => s.trim()) &&
  l.answer.trim().toLowerCase() !== l.alternative.trim().toLowerCase();
async function api(path: string, data: unknown = {}) {
  const result = await fetch("/" + path, {
    method: "POST",
    headers: {
      "X-Studio":
        document.querySelector<HTMLMetaElement>("meta[name=studio]")!.content,
    },
    body: data instanceof File ? data : JSON.stringify(data),
  });
  if (!result.ok)
    throw Error(
      result.status === 413
        ? "This file is too large. Split it into smaller courses."
        : "Reconnect to the launcher. Download a copy before refreshing.",
    );
  const r = await result.json();
  if (r.error) throw Error(r.error);
  return r;
}
function download(course: Course) {
  const data = {
    format: "studio-guide-1",
    title: course.title,
    lessons: course.lessons.map(({ scenes, ...rest }) => ({
      ...rest,
      cues: scenes.map((text) => ({ text })),
    })),
  };
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data)], { type: "application/json" }),
  );
  a.download = "course.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
function exportMaterial(course: Course) {
  const text = [
    "# " + course.title,
    ...course.lessons.flatMap((l, i) => [
      ...(l.chapter ? ["## " + l.chapter] : []),
      "### " + (i + 1) + ". " + l.title,
      "Learning objective: " + l.goal,
      ...l.scenes,
      "Practice: " + l.question,
      ...[l.answer, l.alternative].sort().map((v) => "- " + v),
    ]),
  ].join("\n\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  link.download = "course-material.md";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
function Source({
  apply,
  accept,
}: {
  apply: (lines: string[]) => void;
  accept: (lesson: Lesson) => void;
}) {
  const [models, setModels] = useState<string[]>([]),
    [model, pick] = useState(""),
    [proposal, review] = useState<Lesson | null>(null);
  async function suggest() {
    setBusy(true);
    report(model ? "Drafting on this computer…" : "Checking Ollama…");
    review(null);
    try {
      if (!model) {
        const names: string[] = (await api("models")).models;
        setModels(names);
        pick(names[0] || "");
        report(
          names.length
            ? "Select a downloaded model."
            : "No downloaded models found. You can still use the lines above.",
        );
        return;
      }
      const draft = await api("outline", { notes, model });
      if (fields.some((k) => draft[k].length > 300))
        throw Error("The model wrote too much. Try a shorter passage.");
      review({
        ...blank(),
        ...Object.fromEntries(fields.map((k) => [k, draft[k]])),
        scenes: draft.cues.map((c: { text: string }) => c.text),
        chapter: "",
      });
      report("Review the draft before applying it.");
    } catch (e) {
      report(
        "Could not draft with Ollama. Check the local model or use the lines above.",
      );
    } finally {
      setBusy(false);
    }
  }

  const [notes, write] = useState(""),
    [status, report] = useState(""),
    [busy, setBusy] = useState(false);
  const lines = notes
    .split(/\n/)
    .map((s) => s.trim())
    .filter(Boolean);
  return (
    <details>
      <summary>Start from notes or a PDF</summary>
      <p>
        Choose up to 12 lines, one per scene. Use up to 300 characters per line.
        Apply text before leaving this lesson. Source notes are temporary.
      </p>
      <label>
        Searchable PDF · first 20 pages, up to 25 MB
        <input
          type="file"
          accept=".pdf"
          disabled={busy}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (
              !file ||
              (notes && !confirm("Replace the notes with this PDF?"))
            )
              return;
            if (file.size > 25 * 1024 ** 2) {
              report("Choose a PDF under 25 MB.");
              return;
            }
            setBusy(true);
            report("Reading locally…");
            try {
              review(null);
              write((await api("pdf", file)).notes);
              report(
                "Review the extracted text. Only the first 24,000 characters are available.",
              );
            } catch (e) {
              report(String(e));
            } finally {
              setBusy(false);
            }
          }}
        />
      </label>
      <p role="status">{status}</p>
      <label>
        Source notes
        <textarea
          rows={6}
          disabled={busy}
          maxLength={24000}
          value={notes}
          onChange={(e) => {
            review(null);
            write(e.target.value);
          }}
        />
      </label>
      <button
        disabled={
          busy ||
          !lines.length ||
          lines.length > 12 ||
          lines.some((s) => s.length > 300)
        }
        onClick={() => {
          apply(lines);
        }}
      >
        Use {lines.length} lines as scenes
      </button>
      <hr />
      <strong>Optional local assistant</strong>
      <p>
        Draft a lesson and practice question from the notes above using Ollama.
        Check the answers before sharing.
      </p>
      {models.length > 0 && (
        <label>
          Downloaded model
          <select
            value={model}
            disabled={busy}
            onChange={(e) => {
              pick(e.target.value);
              review(null);
            }}
          >
            {models.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
      )}
      <button disabled={busy || !notes.trim()} onClick={suggest}>
        {model ? "Draft from notes" : "Find local models"}
      </button>
      {proposal && (
        <div>
          <h3>{proposal.title}</h3>
          <p>{proposal.goal}</p>
          {proposal.scenes.map((s, i) => (
            <p key={i}>{s}</p>
          ))}
          <strong>{proposal.question}</strong>
          <p>Correct answer: {proposal.answer}</p>
          <p>Other choice: {proposal.alternative}</p>
          <p>{proposal.feedback}</p>
          <button
            disabled={busy}
            onClick={() => {
              if (confirm("Replace this lesson with the reviewed draft?")) {
                accept(proposal);
                review(null);
                report("Applied. Save changes to keep this lesson.");
              }
            }}
          >
            Apply reviewed draft
          </button>
        </div>
      )}
    </details>
  );
}
function App() {
  const [cards, list] = useState<Card[]>([]),
    [loaded, load] = useState(false),
    [project, set] = useState<Project | null>(null),
    [index, select] = useState(0),
    [message, error] = useState(""),
    [busy, wait] = useState(false),
    [saved, mark] = useState(true),
    [preview, view] = useState(false),
    [search, filter] = useState(""),
    [choice, choose] = useState("");
  const dragged = useRef(-1);
  async function run(work: () => Promise<void>) {
    wait(true);
    error("");
    try {
      await work();
    } catch (e) {
      error(e instanceof Error ? e.message : "Try again.");
    } finally {
      wait(false);
    }
  }
  function open(p: Project) {
    history([]);
    redo([]);
    set(p);
    mark(true);
    select(0);
    view(false);
    choose("");
    window.scrollTo(0, 0);
  }
  async function create(course: Course) {
    open({ ...(await api("create", { course })), course });
  }
  async function home() {
    if (!saved && !confirm("Leave without saving these changes?")) return;
    const data = await api("list");
    list(data.items);
    load(true);
    set(null);
    mark(true);
    filter("");
  }
  useEffect(() => {
    run(home);
  }, []);
  useEffect(() => {
    function check(e: BeforeUnloadEvent) {
      e.preventDefault();
      e.returnValue = true;
    }
    if (!saved) window.addEventListener("beforeunload", check);
    return () => window.removeEventListener("beforeunload", check);
  }, [saved]);
  const course = project?.course,
    lessons = course?.lessons || [],
    lesson = lessons[index];
  const [past, history] = useState<Course[]>([]),
    [future, redo] = useState<Course[]>([]);
  function restore(next: Course) {
    set({ ...project!, course: next });
    select(0);
    mark(false);
    choose("");
    view(false);
  }
  function change(part: Partial<Course>) {
    history([...past.slice(-49), course!]);
    redo([]);
    set({ ...project!, course: { ...course!, ...part } });
    mark(false);
    choose("");
  }
  function edit(part: Partial<Lesson>) {
    change({
      lessons: lessons.map((l, i) => (i === index ? { ...l, ...part } : l)),
    });
  }
  function move(i: number, j: number) {
    if (i < 0 || j < 0 || i >= lessons.length || j >= lessons.length) return;
    const arr = [...lessons];
    arr.splice(j, 0, ...arr.splice(i, 1));
    change({ lessons: arr });
    select(j);
  }
  async function save() {
    const res = await api("save", project);
    set({ ...project!, ...res });
    mark(true);
  }
  function field(
    key: Exclude<keyof Lesson, "scenes">,
    name: string,
    hint: string,
  ) {
    return (
      <label>
        {name}
        <input
          value={lesson[key]}
          maxLength={key === "chapter" ? 100 : 300}
          placeholder={hint}
          onChange={(e) => edit({ [key]: e.target.value })}
        />
      </label>
    );
  }
  const complete = !!course?.title.trim() && lessons.every(ready);
  const matches = cards.filter((c) =>
    c.title.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <>
      <header>
        <nav>
          <button className="brand" onClick={() => run(home)} disabled={busy}>
            <b>◩</b> EduStudio
          </button>
          <span>Local workspace</span>
          <a href="/editor" target="_blank" rel="noopener">
            Lesson studio ↗
          </a>
          <a href="/editor#publish" target="_blank" rel="noopener">
            Cloud publishing ↗
          </a>
        </nav>
      </header>
      <main aria-busy={busy}>
        {message && <p role="alert">{message}</p>}
        <fieldset disabled={busy}>
          {!course ? (
            <>
              {loaded ? (
                <>
                  <div className="hero">
                    <div>
                      <small>TEACHER WORKSPACE</small>
                      <h1>My courses</h1>
                      <p>
                        Build a reading guide with scenes and practice
                        questions.
                      </p>
                    </div>
                    <button
                      className="primary"
                      onClick={() =>
                        run(() => create({ title: "", lessons: [blank()] }))
                      }
                    >
                      ＋ New course
                    </button>
                  </div>
                  <div className="tools">
                    <input
                      type="search"
                      placeholder="Find a course"
                      aria-label="Find a course"
                      value={search}
                      onChange={(e) => filter(e.target.value)}
                    />
                    <button onClick={() => run(() => create(sample))}>
                      Try a sample
                    </button>
                    <label className="file">
                      Import JSON
                      <input
                        type="file"
                        accept=".json"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          e.target.value = "";
                          if (f)
                            run(async () => {
                              if (f.size > 5000000)
                                throw Error("Choose a course under 5 MB.");
                              let value;
                              try {
                                value = JSON.parse(await f.text());
                              } catch {
                                throw Error("Choose an EduStudio JSON file.");
                              }
                              const imported = value?.draft
                                ? [value.draft]
                                : value?.format === "studio-guide-1"
                                  ? value.lessons
                                  : null;
                              if (
                                !Array.isArray(imported) ||
                                !imported.length ||
                                imported.length > 100
                              )
                                throw Error(
                                  "Open a course or lesson draft with 1–100 lessons.",
                                );
                              const lessons = imported.map((l) => {
                                if (!Array.isArray(l?.cues))
                                  throw Error("Each lesson needs scenes.");
                                return {
                                  ...Object.fromEntries(
                                    fields.map((k) => [k, l[k]]),
                                  ),
                                  chapter: l.chapter ?? "",
                                  scenes: l.cues.map(
                                    (c: { text: string }) => c?.text,
                                  ),
                                } as Lesson;
                              });
                              await create({
                                title: value.draft
                                  ? value.draft.title.slice(0, 160)
                                  : value.title,
                                lessons,
                              });
                            });
                        }}
                      />
                    </label>
                  </div>
                  <div className="grid">
                    {matches.map((c) => (
                      <button
                        className="card"
                        key={c.id}
                        onClick={() =>
                          run(async () => open(await api("open", { id: c.id })))
                        }
                      >
                        <small>
                          {c.count} {c.count === 1 ? "LESSON" : "LESSONS"}
                        </small>
                        <h2>{c.title || "Untitled course"}</h2>
                        <span>
                          {new Date(c.modified * 1000).toLocaleDateString()} ·
                          Open →
                        </span>
                      </button>
                    ))}
                  </div>
                  {!matches.length && (
                    <div className="empty">
                      <h2>
                        {cards.length
                          ? "No matching courses"
                          : "Start with one question"}
                      </h2>
                      <p>
                        {cards.length
                          ? "Try a different title."
                          : "Try the robot sample or choose New course to start from notes or a PDF."}
                      </p>
                    </div>
                  )}
                  <p>
                    Saved on this computer. Download JSON for a portable copy.
                    Use Cloud publishing for separate hosted course projects.
                  </p>
                </>
              ) : (
                <p>Opening local library…</p>
              )}
            </>
          ) : (
            <>
              <div className="tools">
                <button onClick={() => run(home)}>← My courses</button>
                <span role="status">
                  {saved ? "Saved locally" : "Unsaved changes"}
                </span>
                <button
                  disabled={!past.length}
                  onClick={() => {
                    redo([...future, course]);
                    restore(past.at(-1)!);
                    history(past.slice(0, -1));
                  }}
                >
                  Undo
                </button>
                <button
                  disabled={!future.length}
                  onClick={() => {
                    history([...past, course]);
                    restore(future.at(-1)!);
                    redo(future.slice(0, -1));
                  }}
                >
                  Redo
                </button>
                <button onClick={() => run(() => create(course))}>
                  Save a copy
                </button>
                <button
                  className="primary"
                  disabled={saved}
                  onClick={() => run(save)}
                >
                  Save changes
                </button>
              </div>
              <label>
                Course title
                <input
                  maxLength={160}
                  placeholder="Name your course"
                  value={course.title}
                  onChange={(e) => change({ title: e.target.value })}
                />
              </label>
              <div className="layout">
                <aside>
                  <small>COURSE OUTLINE</small>
                  {lessons.map((l, i) => (
                    <div
                      className={"row " + (i === index ? "active" : "")}
                      key={i}
                      draggable
                      onDragStart={() => (dragged.current = i)}
                      onDragEnd={() => (dragged.current = -1)}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => {
                        e.preventDefault();
                        move(dragged.current, i);
                      }}
                    >
                      <button
                        aria-pressed={i === index}
                        onClick={() => {
                          select(i);
                          choose("");
                        }}
                      >
                        {i + 1}. {l.title || "Untitled lesson"}{" "}
                        {ready(l) ? "✓" : ""}
                      </button>
                      <button
                        aria-label={"Move lesson " + (i + 1) + " up"}
                        disabled={!i}
                        onClick={() => move(i, i - 1)}
                      >
                        ↑
                      </button>
                      <button
                        aria-label={"Move lesson " + (i + 1) + " down"}
                        disabled={i === lessons.length - 1}
                        onClick={() => move(i, i + 1)}
                      >
                        ↓
                      </button>
                    </div>
                  ))}
                  <button
                    disabled={lessons.length >= 100}
                    onClick={() => {
                      change({ lessons: [...lessons, blank()] });
                      select(lessons.length);
                      view(false);
                    }}
                  >
                    ＋ Add lesson
                  </button>
                  <hr />
                  <small>SHARE</small>
                  <p>
                    {complete
                      ? "Ready for review. The student guide includes answers."
                      : "Name the course and complete every lesson with two different choices to share."}
                  </p>
                  <button
                    disabled={!ready(lesson)}
                    onClick={() =>
                      run(async () => {
                        if (!saved) await save();
                        location.assign(
                          "/editor#lesson=" + project!.id + ":" + index,
                        );
                      })
                    }
                  >
                    Narrate this lesson →
                  </button>
                  <button onClick={() => download(course)}>
                    Download JSON
                  </button>
                  <button
                    disabled={!complete}
                    onClick={() => exportMaterial(course)}
                  >
                    Download course material
                  </button>
                  <p>
                    Use this Markdown file as input in Cloud publishing. Review
                    the generated course separately.
                  </p>
                  <button
                    className="primary"
                    disabled={!complete}
                    onClick={() =>
                      run(async () => {
                        if (!saved) await save();
                        location.assign("/editor#guide=" + project!.id);
                      })
                    }
                  >
                    Review & export HTML →
                  </button>
                </aside>
                <article>
                  <div className="tools">
                    <small>
                      LESSON {index + 1} OF {lessons.length}
                    </small>
                    <button
                      onClick={() => {
                        view(!preview);
                        choose("");
                      }}
                    >
                      {preview ? "Edit lesson" : "Student preview"}
                    </button>
                  </div>
                  {preview ? (
                    <>
                      <small>{lesson.chapter}</small>
                      <h2>{lesson.title}</h2>
                      <strong>{lesson.goal}</strong>
                      {lesson.scenes.map((s, i) => (
                        <p key={i}>{s}</p>
                      ))}
                      <h3>{lesson.question}</h3>
                      {ready(lesson) ? (
                        <>
                          {[lesson.answer, lesson.alternative]
                            .sort()
                            .map((a, i) => (
                              <button key={i} onClick={() => choose(a)}>
                                {a}
                              </button>
                            ))}
                          {choice && (
                            <p role="status">
                              {choice === lesson.answer
                                ? "Correct. "
                                : "Try again. "}
                              {lesson.feedback}
                            </p>
                          )}
                        </>
                      ) : (
                        <p>Complete this lesson to test the question.</p>
                      )}
                    </>
                  ) : (
                    <>
                      {field(
                        "chapter",
                        "Chapter heading (optional)",
                        "Start a new chapter here",
                      )}
                      {field(
                        "title",
                        "Lesson title",
                        "What will students explore?",
                      )}
                      {field(
                        "goal",
                        "Learning goal",
                        "By the end, students can…",
                      )}
                      <h2>Scenes</h2>
                      <Source
                        key={index}
                        accept={(l) => edit({ ...l, chapter: lesson.chapter })}
                        apply={(lines) => {
                          if (
                            !lesson.scenes.some(Boolean) ||
                            confirm("Replace the current scenes?")
                          )
                            edit({ scenes: lines });
                        }}
                      />
                      {lesson.scenes.map((s, i) => (
                        <div className="scene" key={i}>
                          <label>
                            Scene {i + 1}
                            <textarea
                              maxLength={300}
                              rows={3}
                              value={s}
                              onChange={(e) =>
                                edit({
                                  scenes: lesson.scenes.map((v, j) =>
                                    j === i ? e.target.value : v,
                                  ),
                                })
                              }
                            />
                          </label>
                          <button
                            aria-label={"Remove scene " + (i + 1)}
                            disabled={lesson.scenes.length === 1}
                            onClick={() => {
                              if (!s || confirm("Remove this scene?"))
                                edit({
                                  scenes: lesson.scenes.filter(
                                    (_, j) => j !== i,
                                  ),
                                });
                            }}
                          >
                            ×
                          </button>
                        </div>
                      ))}
                      <button
                        disabled={lesson.scenes.length === 12}
                        onClick={() => edit({ scenes: [...lesson.scenes, ""] })}
                      >
                        ＋ Add scene
                      </button>
                      <h2>Practice</h2>
                      {field("question", "Question", "Check understanding")}
                      {field("answer", "Correct answer", "")}
                      {field("alternative", "Other choice", "")}
                      {field(
                        "feedback",
                        "Explanation",
                        "Why is the answer correct?",
                      )}
                      <div className="tools">
                        <button
                          disabled={lessons.length === 1}
                          onClick={() => {
                            if (confirm("Remove this lesson?")) {
                              change({
                                lessons: lessons.filter((_, i) => i !== index),
                              });
                              select(Math.max(0, index - 1));
                            }
                          }}
                        >
                          Remove lesson
                        </button>
                        <button
                          className="primary"
                          disabled={saved}
                          onClick={() => run(save)}
                        >
                          Save changes
                        </button>
                      </div>
                    </>
                  )}
                </article>
              </div>
            </>
          )}
        </fieldset>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
