import React from "react";
import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api";
import { Commands } from "./commands";
import {
  ExerciseEditor,
  ExercisePreview,
  type CodingExercise,
} from "./exercises";
import { FullCourse, cardStatus, type FullCard } from "./full";
import { Planner } from "./planner";
import { PracticeWriter, target, type PracticeResult } from "./practice";
import { StreamlitPanel } from "./streamlit";
import { VideoPlayer, Videos, type VideoInfo } from "./videos";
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
  exercises?: CodingExercise[];
};
type Course = { title: string; language?: "en" | "fr"; lessons: Lesson[] };
type Summary = { title: string; parts: string[]; folder: string };
type Project = { id: string; rev: number; course: Course };
type Draft = { id: string; status: string; title: string };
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
  title: "Motion at steady speed",
  lessons: [
    {
      chapter: "Measuring motion",
      title: "How far will the train go?",
      goal: "Predict distance from speed and time.",
      scenes: [
        "A train travels at a steady 2 metres per second. Imagine marking its position each second.",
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
const labels: Record<string, string> = {
  title: "Lesson title",
  goal: "Learning goal",
  scenes: "Scenes",
  question: "Question",
  answer: "Correct answer",
  alternative: "Other choice",
  feedback: "Explanation",
};
function missing(l: Lesson) {
  const keys = Object.keys(labels).filter((k) =>
    k === "scenes"
      ? !l.scenes.every((s) => s.trim())
      : !l[k as (typeof fields)[number]].trim(),
  );
  return keys.length || ready(l)
    ? keys.map((key) => ({ key, text: labels[key] }))
    : [{ key: "alternative", text: "Two different answers" }];
}
const address = (id: string, index: number) => `#course=${id}/${index + 1}`;
const wideScreen = window.matchMedia("(min-width: 1100px)");
function download(course: Course) {
  const data = {
    format: "studio-guide-1",
    title: course.title,
    language: course.language || "en",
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
function escapeHtml(text: string) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
const guideText = {
  en: {
    contents: "Contents",
    goal: "Learning goal:",
    check: "Check:",
    answer: "Show answer",
  },
  fr: {
    contents: "Sommaire",
    goal: "Objectif :",
    check: "Vérifiez :",
    answer: "Afficher la réponse",
  },
};
function exportGuide(course: Course) {
  const language = course.language || "en";
  const words = guideText[language];
  const toc = course.lessons
    .map(
      (l, i) =>
        `<li><a href="#lesson-${i + 1}">${i + 1}. ${escapeHtml(l.title)}</a></li>`,
    )
    .join("");
  const body = course.lessons
    .map((l, i) => {
      const choices = [l.answer, l.alternative]
        .sort((a, b) => a.localeCompare(b))
        .map((c) => `<li>${escapeHtml(c)}</li>`)
        .join("");
      const scenes = l.scenes.map((s) => `<p>${escapeHtml(s)}</p>`).join("");
      return [
        l.chapter ? `<h2>${escapeHtml(l.chapter)}</h2>` : "",
        `<section id="lesson-${i + 1}">`,
        `<h3>${i + 1}. ${escapeHtml(l.title)}</h3>`,
        `<p><strong>${words.goal}</strong> ${escapeHtml(l.goal)}</p>`,
        scenes,
        `<div class="check"><p><strong>${words.check}</strong> ${escapeHtml(l.question)}</p><ul>${choices}</ul>`,
        `<details><summary>${words.answer}</summary><p><strong>${escapeHtml(l.answer)}</strong> — ${escapeHtml(l.feedback)}</p></details></div>`,
        `</section>`,
      ].join("\n");
    })
    .join("\n");
  const html = `<!doctype html>
<html lang="${language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>${escapeHtml(course.title)}</title>
<style>body{font-family:system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;line-height:1.6;color:#111}section{margin:2rem 0;padding-top:1rem;border-top:1px solid #ddd}.check{background:#f6f7f9;padding:1rem;border-radius:.5rem}summary{cursor:pointer;font-weight:600}</style>
</head>
<body>
<h1>${escapeHtml(course.title)}</h1>
<nav aria-label="${words.contents}"><ol>${toc}</ol></nav>
${body}
</body>
</html>`;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  a.download = "student-guide.html";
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
function Preview({
  lesson,
  choice,
  choose,
  video,
}: {
  lesson: Lesson;
  choice: string;
  choose: (answer: string) => void;
  video?: VideoInfo["lessons"][number];
}) {
  const correct = choice === lesson.answer;
  return (
    <>
      <small>{lesson.chapter}</small>
      <h2>{lesson.title || "Untitled lesson"}</h2>
      <strong>{lesson.goal}</strong>
      <VideoPlayer row={video} />
      {lesson.scenes.map((s, i) => (
        <p key={i}>{s}</p>
      ))}
      <h3>{lesson.question}</h3>
      {ready(lesson) ? (
        <>
          <div className="choices">
            {[lesson.answer, lesson.alternative].sort().map((a) => (
              <button
                key={a}
                aria-pressed={a === choice}
                className={a !== choice ? "" : correct ? "right" : "wrong"}
                onClick={() => choose(a)}
              >
                {a}
              </button>
            ))}
          </div>
          <p role="status">
            {!choice
              ? ""
              : correct
                ? "✓ Correct. " + lesson.feedback
                : "Not quite. Try again."}
          </p>
        </>
      ) : (
        <p>Complete this lesson to test the question.</p>
      )}
      <ExercisePreview exercises={lesson.exercises} />
    </>
  );
}
function App() {
  const [cards, list] = useState<Card[]>([]),
    [drafts, listDrafts] = useState<Draft[]>([]),
    // null: not planning. "": a new plan. Otherwise the id of a stored plan.
    [planning, plan] = useState<string | null>(null),
    [fulls, listFull] = useState<FullCard[]>([]),
    [animated, showFull] = useState(""),
    [films, showFilms] = useState<VideoInfo | null>(null),
    [loaded, load] = useState(false),
    [summaries, summarize] = useState<Summary[] | null>(null),
    [project, set] = useState<Project | null>(null),
    [index, select] = useState(0),
    [message, error] = useState(""),
    [busy, wait] = useState(false),
    [stored, keep] = useState<Course | null>(null),
    [failed, fail] = useState(false),
    [preview, view] = useState(false),
    [wide, widen] = useState(wideScreen.matches),
    [search, filter] = useState(""),
    [choice, choose] = useState("");
  const dragged = useRef(-1);
  // Refs let the autosave timer and window listeners read the latest edits.
  const live = useRef<Project | null>(null),
    disk = useRef<Course | null>(null),
    saving = useRef<Promise<void> | null>(null),
    typing = useRef({ tag: "", at: 0 }),
    position = useRef(0);
  position.current = index;
  const saved = !project || project.course === stored;
  function put(p: Project | null) {
    live.current = p;
    set(p);
  }
  function persisted(c: Course | null) {
    disk.current = c;
    keep(c);
    fail(false);
  }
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
  function open(p: Project, at = 0, push = true) {
    const i = Math.max(0, Math.min(at, p.course.lessons.length - 1));
    if (push) window.history.pushState(null, "", address(p.id, i));
    history([]);
    redo([]);
    typing.current.tag = "";
    plan(null);
    showFull("");
    showFilms(null);
    put(p);
    persisted(p.course);
    select(i);
    choose("");
    window.scrollTo(0, 0);
  }
  async function create(course: Course) {
    open({ ...(await api("create", { course })), course });
  }
  async function refresh() {
    const info = await api("info");
    if (!info.edit) {
      summarize(info.courses);
      load(true);
      return;
    }
    summarize(null);
    list((await api("list")).items);
    listDrafts((await api("material-list")).items);
    listFull((await api("full-list")).items);
    load(true);
  }
  async function leave() {
    try {
      await save();
      return true;
    } catch {
      return confirm("These changes could not be saved. Leave without them?");
    }
  }
  async function home(push = true) {
    if (!(await leave())) return false;
    await refresh();
    if (push) window.history.pushState(null, "", "/");
    put(null);
    persisted(null);
    plan(null);
    showFull("");
    filter("");
    return true;
  }
  function startPlan(id = "", push = true) {
    if (push) window.history.pushState(null, "", id ? "#plan=" + id : "#plan");
    put(null);
    persisted(null);
    plan(id);
    showFull("");
    window.scrollTo(0, 0);
  }
  function startFull(id: string, push = true) {
    if (push) window.history.pushState(null, "", "#full=" + id);
    put(null);
    persisted(null);
    plan(null);
    showFull(id);
    window.scrollTo(0, 0);
  }
  async function route() {
    const [, id, lesson] =
      location.hash.match(/^#course=([a-f0-9]{32})\/(\d+)$/) || [];
    const planned = location.hash.match(/^#plan(?:=([a-f0-9]{32}))?$/);
    const [, built] = location.hash.match(/^#full=([\w-]+)$/) || [];
    const now = live.current;
    if (now && now.id === id) {
      select(Math.max(0, Math.min(+lesson - 1, now.course.lessons.length - 1)));
      choose("");
      return;
    }
    if (id || planned || built ? !(await leave()) : !(await home(false))) {
      window.history.pushState(null, "", address(now!.id, position.current));
      return;
    }
    if (planned) startPlan(planned[1], false);
    if (built) startFull(built, false);
    if (!id) return;
    try {
      open(await api("open", { id }), +lesson - 1, false);
    } catch (e) {
      put(null);
      persisted(null);
      window.history.replaceState(null, "", "/");
      await refresh();
      throw e;
    }
  }
  useEffect(() => {
    const visit = () => run(route);
    const resize = () => widen(wideScreen.matches);
    const shortcut = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        flush();
      }
    };
    visit();
    window.addEventListener("popstate", visit);
    window.addEventListener("keydown", shortcut);
    wideScreen.addEventListener("change", resize);
    return () => {
      window.removeEventListener("popstate", visit);
      window.removeEventListener("keydown", shortcut);
      wideScreen.removeEventListener("change", resize);
    };
  }, []);
  useEffect(() => {
    if (project)
      window.history.replaceState(null, "", address(project.id, index));
  }, [project?.id, index]);
  useEffect(() => {
    if (saved) return;
    const timer = setTimeout(flush, 1200);
    return () => clearTimeout(timer);
  }, [project?.course, saved]);
  useEffect(() => {
    function check(e: BeforeUnloadEvent) {
      if (!live.current || live.current.course === disk.current) return;
      e.preventDefault();
      e.returnValue = true;
    }
    window.addEventListener("beforeunload", check);
    return () => window.removeEventListener("beforeunload", check);
  }, []);
  const course = project?.course,
    lessons = course?.lessons || [],
    lesson = lessons[index];
  type Step = { course: Course; index: number };
  const [past, history] = useState<Step[]>([]),
    [future, redo] = useState<Step[]>([]);
  function restore(step: Step) {
    typing.current.tag = "";
    put({ ...live.current!, course: step.course });
    select(Math.min(step.index, step.course.lessons.length - 1));
    choose("");
  }
  // Typing in one field without a pause counts as a single undo step.
  function change(part: Partial<Course>, tag = "") {
    const { tag: last, at } = typing.current;
    if (!tag || tag !== last || Date.now() - at > 1000)
      history([...past.slice(-49), { course: course!, index }]);
    typing.current = { tag, at: Date.now() };
    redo([]);
    put({ ...live.current!, course: { ...course!, ...part } });
    choose("");
  }
  function edit(part: Partial<Lesson>, tag = "") {
    change(
      {
        lessons: lessons.map((l, i) => (i === index ? { ...l, ...part } : l)),
      },
      tag && index + tag,
    );
  }
  // Replies arrive while the teacher edits, so this reads the live course.
  function applyPractice(results: PracticeResult[]) {
    const now = live.current;
    if (!now || now.id !== project?.id) throw Error("Open this course again.");
    const lessons = [...now.course.lessons];
    const skipped: string[] = [];
    for (const r of results) {
      const i = target(lessons, r);
      if (i < 0) skipped.push(r.id);
      else
        lessons[i] = {
          ...lessons[i],
          ...r.question,
          ...(r.exercises.length ? { exercises: r.exercises } : {}),
        };
    }
    if (skipped.length < results.length) {
      const step = { course: now.course, index: position.current };
      history((past) => [...past.slice(-49), step]);
      redo([]);
      typing.current.tag = "";
      put({ ...now, course: { ...now.course, lessons } });
      choose("");
    }
    return skipped;
  }
  function move(i: number, j: number) {
    if (i < 0 || j < 0 || i >= lessons.length || j >= lessons.length) return;
    const arr = [...lessons];
    arr.splice(j, 0, ...arr.splice(i, 1));
    change({ lessons: arr });
    select(j);
  }
  async function save() {
    while (saving.current) await saving.current.catch(() => {});
    const p = live.current;
    if (!p || p.course === disk.current) return;
    saving.current = (async () => {
      try {
        const { rev } = await api("save", p);
        if (live.current?.id === p.id) {
          put({ ...live.current, rev });
          persisted(p.course);
        }
      } catch (e) {
        if (live.current?.id === p.id) fail(true);
        throw e;
      }
    })();
    try {
      await saving.current;
    } finally {
      saving.current = null;
    }
  }
  // Saves in the background so the cursor stays in the field being edited.
  async function flush() {
    try {
      await save();
      error("");
    } catch (e) {
      error(e instanceof Error ? e.message : "Try again.");
    }
  }
  function visitField(i: number, key: string) {
    select(i);
    choose("");
    if (!wide) view(false);
    setTimeout(() => document.getElementById("field-" + key)?.focus());
  }
  function field(
    key: Exclude<keyof Lesson, "scenes" | "exercises">,
    name: string,
    hint: string,
  ) {
    return (
      <label>
        {name}
        <input
          id={"field-" + key}
          value={lesson[key]}
          maxLength={key === "chapter" ? 100 : 300}
          placeholder={hint}
          onChange={(e) => edit({ [key]: e.target.value }, key)}
        />
      </label>
    );
  }
  const complete = !!course?.title.trim() && lessons.every(ready);
  const unfinished = lessons.flatMap((l, i) => (ready(l) ? [] : [i]));
  const example = cards.find((c) => c.title === sample.title);
  const found = (c: { title: string }) =>
    c.title.toLowerCase().includes(search.toLowerCase());
  const matches = cards.filter(found),
    animations = fulls.filter(found);
  return (
    <>
      <header>
        <nav>
          <button
            className="brand"
            onClick={() => run(async () => void (await home()))}
            disabled={busy}
          >
            <b>◩</b> EduStudio
          </button>
          <span>Local workspace</span>
          {!summaries && (
            <a href="/commands" target="_blank" rel="noopener">
              Tools ↗
            </a>
          )}
        </nav>
      </header>
      <main aria-busy={busy}>
        {message && <p role="alert">{message}</p>}
        <fieldset disabled={busy}>
          {summaries ? (
            <>
              <h1>EduStudio (read-only)</h1>
              <p>
                To open My courses and create, edit or export courses, restart
                with <code>edustudio studio --edit</code>.
              </p>
              {summaries.map((c) => (
                <section key={c.folder} aria-label={c.title}>
                  <h2>{c.title}</h2>
                  <ol>
                    {c.parts.map((part, i) => (
                      <li key={i}>{part}</li>
                    ))}
                  </ol>
                  <small>{c.folder}</small>
                </section>
              ))}
              {!summaries.length && (
                <div className="empty">
                  <p>
                    No course folder is open. Start in a course folder or add{" "}
                    <code>--course FOLDER</code> to see its outline here.
                  </p>
                </div>
              )}
            </>
          ) : planning !== null ? (
            <Planner
              key={planning}
              start={planning}
              back={() => run(async () => void (await home()))}
              created={(id) => run(async () => open(await api("open", { id })))}
              animated={startFull}
            />
          ) : animated ? (
            <FullCourse
              key={animated}
              id={animated}
              back={() => run(async () => void (await home()))}
              openPlan={startPlan}
            />
          ) : !course ? (
            <>
              {loaded ? (
                <>
                  <div className="hero">
                    <div>
                      <small>TEACHER WORKSPACE</small>
                      <h1>My courses</h1>
                      <p>
                        Turn your slides, notebooks and notes into a course, or
                        write one yourself.
                      </p>
                    </div>
                    <button className="primary" onClick={() => startPlan()}>
                      ＋ Create from my material
                    </button>
                    <button
                      onClick={() =>
                        run(() => create({ title: "", lessons: [blank()] }))
                      }
                    >
                      New blank course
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
                    <button
                      onClick={() =>
                        run(async () =>
                          example
                            ? open(await api("open", { id: example.id }))
                            : create(sample),
                        )
                      }
                    >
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
                                  ...(Array.isArray(l.exercises)
                                    ? { exercises: l.exercises }
                                    : {}),
                                } as Lesson;
                              });
                              await create({
                                title: value.draft
                                  ? value.draft.title.slice(0, 160)
                                  : value.title,
                                language: value.language === "fr" ? "fr" : "en",
                                lessons,
                              });
                            });
                        }}
                      />
                    </label>
                  </div>
                  {drafts.length > 0 && (
                    <section className="drafts" aria-label="Course plans">
                      <small>COURSE PLANS</small>
                      {drafts.map((d) => (
                        <div key={d.id}>
                          <button onClick={() => startPlan(d.id)}>
                            <strong>{d.title}</strong>{" "}
                            {d.status === "running"
                              ? "· In progress"
                              : d.status === "planned"
                                ? "· Ready to review"
                                : "· Not finished"}
                          </button>
                          <button
                            aria-label={"Delete plan " + d.title}
                            disabled={d.status === "running"}
                            onClick={() => {
                              if (
                                confirm(
                                  "Delete this plan and Studio's copy of its files? Your original files stay where they are.",
                                )
                              )
                                run(async () => {
                                  await api("material-discard", { id: d.id });
                                  await refresh();
                                });
                            }}
                          >
                            Delete
                          </button>
                        </div>
                      ))}
                    </section>
                  )}
                  <div className="grid">
                    {animations.map((c) => (
                      <div className="card" key={c.id}>
                        <button
                          className="open"
                          onClick={() => startFull(c.id)}
                        >
                          <small>
                            ANIMATED COURSE · {c.ready} OF {c.total} CHAPTERS
                          </small>
                          <h2>{c.title}</h2>
                          <span>{cardStatus(c)} · Open →</span>
                        </button>
                      </div>
                    ))}
                    {matches.map((c) => (
                      <div className="card" key={c.id}>
                        <button
                          className="open"
                          onClick={() =>
                            run(async () =>
                              open(await api("open", { id: c.id })),
                            )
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
                        <button
                          aria-label={
                            "Duplicate " + (c.title || "Untitled course")
                          }
                          onClick={() =>
                            run(async () => {
                              const { course } = await api("open", {
                                id: c.id,
                              });
                              const title = course.title || "Untitled course";
                              await api("create", {
                                course: {
                                  ...course,
                                  title: title.slice(0, 153) + " (copy)",
                                },
                              });
                              await refresh();
                            })
                          }
                        >
                          Duplicate
                        </button>
                        <button
                          aria-label={
                            "Delete " + (c.title || "Untitled course")
                          }
                          onClick={() => {
                            if (
                              confirm(
                                `Delete “${c.title || "Untitled course"}” from this computer? This cannot be undone. To keep a backup, open it and choose Download JSON first.`,
                              )
                            )
                              run(async () => {
                                await api("delete", { id: c.id });
                                await refresh();
                              });
                          }}
                        >
                          Delete
                        </button>
                      </div>
                    ))}
                  </div>
                  {!matches.length && !animations.length && (
                    <div className="empty">
                      <h2>
                        {cards.length + fulls.length
                          ? "No matching courses"
                          : "Start with your own material"}
                      </h2>
                      <p>
                        {cards.length + fulls.length
                          ? "Try a different title."
                          : "Add your slides, notebooks or documents and review a suggested course plan. To look around first, try the sample course."}
                      </p>
                    </div>
                  )}
                  <p>
                    Saved on this computer. Download JSON for a portable copy,
                    or export a student guide or Streamlit course app from any
                    open project.
                  </p>
                </>
              ) : (
                <p>Opening local library…</p>
              )}
            </>
          ) : (
            <>
              <div className="tools">
                <button onClick={() => run(async () => void (await home()))}>
                  ← My courses
                </button>
                <span role="status">
                  {saved ? "Saved locally" : failed ? "Not saved" : "Saving…"}
                </span>
                <button
                  disabled={!past.length}
                  onClick={() => {
                    const step = past.at(-1)!;
                    redo([...future, { course, index: step.index }]);
                    restore(step);
                    history(past.slice(0, -1));
                  }}
                >
                  Undo
                </button>
                <button
                  disabled={!future.length}
                  onClick={() => {
                    const step = future.at(-1)!;
                    history([...past, { course, index: step.index }]);
                    restore(step);
                    redo(future.slice(0, -1));
                  }}
                >
                  Redo
                </button>
                <button onClick={() => run(() => create(course))}>
                  Save a copy
                </button>
                <button
                  className={saved ? "" : "primary"}
                  title="Changes save automatically. Press Ctrl+S or ⌘S to save now."
                  onClick={flush}
                >
                  Save changes
                </button>
              </div>
              <label>
                Course title
                <input
                  id="field-course"
                  maxLength={160}
                  placeholder="Name your course"
                  value={course.title}
                  onChange={(e) => change({ title: e.target.value }, "course")}
                />
              </label>
              <label>
                Course language
                <select
                  title="Used for the student guide, the Streamlit app and the suggested voice"
                  value={course.language || "en"}
                  onChange={(e) =>
                    change({ language: e.target.value as "en" | "fr" })
                  }
                >
                  <option value="en">English</option>
                  <option value="fr">French</option>
                </select>
              </label>
              <div className={preview && wide ? "layout split" : "layout"}>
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
                      if (!wide) view(false);
                    }}
                  >
                    ＋ Add lesson
                  </button>
                  <hr />
                  <Videos
                    key={project!.id}
                    id={project!.id}
                    rev={project!.rev}
                    index={index}
                    language={course.language || "en"}
                    save={save}
                    info={films}
                    show={showFilms}
                  />
                  <hr />
                  <StreamlitPanel
                    id={project!.id}
                    complete={complete}
                    save={save}
                  />
                  <hr />
                  <small>SHARE</small>
                  <p>
                    {complete
                      ? "Ready for review. The student guide includes answers."
                      : "Finish these before sharing."}
                  </p>
                  {!complete && (
                    <ul className="todo">
                      {!course.title.trim() && (
                        <li>
                          <button onClick={() => visitField(index, "course")}>
                            Course title
                          </button>
                        </li>
                      )}
                      {unfinished.slice(0, 5).map((i) => (
                        <li key={i}>
                          <button
                            onClick={() =>
                              visitField(i, missing(lessons[i])[0].key)
                            }
                          >
                            <strong>Lesson {i + 1}</strong>
                            {" · "}
                            {missing(lessons[i])
                              .map((m) => m.text)
                              .join(", ")}
                          </button>
                        </li>
                      ))}
                      {unfinished.length > 5 && (
                        <li>and {unfinished.length - 5} more lessons</li>
                      )}
                    </ul>
                  )}
                  <button onClick={() => download(course)}>
                    Download JSON
                  </button>
                  <button
                    disabled={!complete}
                    onClick={() => exportMaterial(course)}
                  >
                    Download course material
                  </button>
                  <button
                    className="primary"
                    disabled={!complete}
                    onClick={() => exportGuide(course)}
                  >
                    Download student guide (.html)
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
                      {!preview
                        ? "Student preview"
                        : wide
                          ? "Close preview"
                          : "Edit lesson"}
                    </button>
                  </div>
                  {!!films?.lessons[index]?.doubts?.length && (
                    <div className="empty check warn" role="note">
                      <strong>Check this lesson before sharing</strong>
                      {films.lessons[index].doubts!.map((d) => (
                        <p key={d}>{d}</p>
                      ))}
                    </div>
                  )}
                  {preview && !wide ? (
                    <Preview
                      lesson={lesson}
                      choice={choice}
                      choose={choose}
                      video={films?.lessons[index]}
                    />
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
                              id={
                                i ===
                                Math.max(
                                  0,
                                  lesson.scenes.findIndex((v) => !v.trim()),
                                )
                                  ? "field-scenes"
                                  : undefined
                              }
                              maxLength={300}
                              rows={3}
                              value={s}
                              onChange={(e) =>
                                edit(
                                  {
                                    scenes: lesson.scenes.map((v, j) =>
                                      j === i ? e.target.value : v,
                                    ),
                                  },
                                  "scene" + i,
                                )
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
                      <PracticeWriter
                        key={project!.id}
                        id={project!.id}
                        lessons={lessons}
                        index={index}
                        save={save}
                        apply={applyPractice}
                      />
                      {field("question", "Question", "Check understanding")}
                      {field("answer", "Correct answer", "")}
                      {field("alternative", "Other choice", "")}
                      {field(
                        "feedback",
                        "Explanation",
                        "Why is the answer correct?",
                      )}
                      <ExerciseEditor
                        exercises={lesson.exercises || []}
                        onChange={(exercises) => edit({ exercises })}
                      />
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
                      </div>
                    </>
                  )}
                </article>
                {preview && wide && (
                  <section className="student" aria-label="Student preview">
                    <small>STUDENT PREVIEW</small>
                    <Preview
                      lesson={lesson}
                      choice={choice}
                      choose={choose}
                      video={films?.lessons[index]}
                    />
                  </section>
                )}
              </div>
            </>
          )}
        </fieldset>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  location.pathname === "/commands" ? <Commands /> : <App />,
);
