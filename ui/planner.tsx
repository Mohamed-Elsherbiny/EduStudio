import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";

type Chapter = {
  title: string;
  objective: string;
  key_idea: string;
  example: string;
  sources: string[];
};
type Part = { title: string; summary: string; chapters: Chapter[] };
type Plan = { title: string; parts: Part[]; open_questions: string[] };
type Options = {
  audience: string;
  notes: string;
  length: string;
  language: string;
};
type Info = {
  id: string;
  status: string;
  message: string;
  seconds: number;
  names: string[];
  files: {
    name: string;
    kind: string;
    chars: number;
    images: number;
    note: string;
  }[];
  readable: boolean;
  digest: string;
  options: Options;
  plan: Plan | null;
  course: string;
  copilot: boolean;
};

const kinds: Record<string, string> = {
  converted: "Document",
  notebook: "Notebook",
  table: "Data",
  text: "Text",
  code: "Code",
  image: "Image",
  archive: "ZIP",
  duplicate: "Duplicate, used once",
  skipped: "Not used",
  failed: "Could not be read",
};
const clock = (s: number) =>
  Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
const text = (e: unknown) => (e instanceof Error ? e.message : "Try again.");

export function Planner({
  start,
  back,
  created,
}: {
  start: string;
  back: () => void;
  created: (course: string) => void;
}) {
  const [info, show] = useState<Info | null>(null),
    [plan, edit] = useState<Plan | null>(null),
    [options, choose] = useState<Options>({
      audience: "",
      notes: "",
      length: "medium",
      language: "source",
    }),
    [busy, work] = useState(""),
    [problems, report] = useState<string[]>([]),
    [again, revise] = useState(false);
  const id = useRef(start),
    stored = useRef<Plan | null>(null),
    latest = useRef<Plan | null>(null);
  latest.current = plan;

  function accept(next: Info) {
    show(next);
    if (
      next.plan &&
      JSON.stringify(next.plan) !== JSON.stringify(stored.current)
    ) {
      stored.current = next.plan;
      edit(next.plan);
    }
  }
  async function attempt(label: string, task: () => Promise<void>) {
    work(label);
    report([]);
    try {
      await task();
    } catch (e) {
      report([text(e)]);
    } finally {
      work("");
    }
  }
  const read = async () => {
    work("Reading the files on this computer…");
    accept(await api("material-read", { id: id.current }));
  };
  const add = (files: File[]) =>
    files.length &&
    attempt("Adding files…", async () => {
      if (!id.current) {
        id.current = (await api("material-new")).id;
        history.replaceState(null, "", "#plan=" + id.current);
      }
      const failures = [];
      for (const [i, file] of files.entries()) {
        work(`Adding ${i + 1} of ${files.length}: ${file.name}`);
        try {
          await api("material-file", file, {
            "X-Plan": id.current,
            "X-Name": encodeURIComponent(file.name),
          });
        } catch (e) {
          failures.push(text(e));
        }
      }
      await read();
      report(failures);
    });

  useEffect(() => {
    if (start)
      attempt("Opening…", async () => {
        const saved: Info = await api("material-status", { id: start });
        choose(saved.options);
        accept(saved);
        if (!saved.digest && saved.names.length) await read();
      });
  }, []);
  useEffect(
    () => () => {
      // Leaving within the save delay must not lose the last edit.
      if (latest.current && latest.current !== stored.current)
        api("material-edit", { id: id.current, plan: latest.current }).catch(
          () => {},
        );
    },
    [],
  );
  const running = info?.status === "running";
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(
      () =>
        api("material-status", { id: id.current }).then(accept, (e) =>
          report([text(e)]),
        ),
      2000,
    );
    return () => clearInterval(timer);
  }, [running]);
  useEffect(() => {
    if (!plan || plan === stored.current) return;
    const timer = setTimeout(() => {
      stored.current = plan;
      api("material-edit", { id: id.current, plan }).catch((e) =>
        report([text(e)]),
      );
    }, 800);
    return () => clearTimeout(timer);
  }, [plan]);

  const send = () =>
    attempt("Starting Copilot…", async () => {
      if (plan && plan !== stored.current)
        await api("material-edit", { id: id.current, plan });
      accept(
        await api("material-plan", {
          id: id.current,
          approval: info!.digest,
          options,
        }),
      );
      revise(false);
    });
  const alerts = [
    ...problems,
    ...(info?.message ? [info.message] : []),
    ...(info?.status === "interrupted"
      ? ["Studio closed before the plan was ready. Send the files again."]
      : []),
  ];
  const editing = plan && !again && !running;

  return (
    <>
      <div className="tools">
        <button onClick={back}>← My courses</button>
        <span role="status">{busy}</span>
      </div>
      {alerts.map((a) => (
        <p role="alert" key={a}>
          {a}
        </p>
      ))}
      <fieldset disabled={!!busy}>
        {running ? (
          <div className="empty">
            <small>STEP 2 OF 3</small>
            <h1>Copilot is reading your material</h1>
            <p>
              It is working out sections, lessons and examples. You can leave
              this page and come back, but keep Studio running.
            </p>
            <p role="timer">{clock(info.seconds)} elapsed</p>
            <button
              onClick={() =>
                attempt("Stopping…", async () =>
                  accept(await api("material-cancel", { id: id.current })),
                )
              }
            >
              Stop
            </button>
          </div>
        ) : editing ? (
          <Review
            plan={plan}
            edit={edit}
            again={() => revise(true)}
            create={() =>
              attempt("Creating the course…", async () =>
                created(
                  (await api("material-create", { id: id.current, plan })).id,
                ),
              )
            }
          />
        ) : (
          <>
            <small>STEP 1 OF 3</small>
            <h1>{plan ? "Suggest another plan" : "Add your material"}</h1>
            <label
              className="drop"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                add([...e.dataTransfer.files]);
              }}
            >
              <strong>Drop files here or choose them</strong>
              <span>
                PowerPoint, Word, PDF, Jupyter notebooks, Excel, CSV, code,
                LaTeX, Markdown, images or a ZIP of a folder. Up to 200 MB each.
              </span>
              <input
                type="file"
                multiple
                aria-label="Course material"
                onChange={(e) => {
                  const files = [...(e.target.files || [])];
                  e.target.value = "";
                  add(files);
                }}
              />
            </label>
            {info && info.names.length > 0 && (
              <ul className="files">
                {info.names.map((name) => {
                  const file = info.files.find((f) => f.name === name);
                  const inside = info.files.filter((f) =>
                    f.name.startsWith(name + "/"),
                  );
                  return (
                    <li key={name}>
                      <div>
                        <strong>{name}</strong>
                        <span className={file?.kind === "failed" ? "bad" : ""}>
                          {file
                            ? [
                                kinds[file.kind] || file.kind,
                                file.chars &&
                                  file.chars.toLocaleString() + " characters",
                                file.images &&
                                  file.kind !== "image" &&
                                  file.images + " pictures",
                                inside.length &&
                                  inside.filter((f) => f.chars || f.images)
                                    .length +
                                    ` of ${inside.length} files readable`,
                                file.kind === "failed" && file.note,
                              ]
                                .filter(Boolean)
                                .join(" · ")
                            : "Not read yet"}
                        </span>
                      </div>
                      <button
                        aria-label={"Remove " + name}
                        onClick={() =>
                          attempt("Removing…", async () => {
                            accept(
                              await api("material-remove", {
                                id: id.current,
                                name,
                              }),
                            );
                            await read();
                          })
                        }
                      >
                        ×
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
            <div className="pair">
              <label>
                Who is the course for? (optional)
                <input
                  maxLength={300}
                  placeholder="Second-year engineering students"
                  value={options.audience}
                  onChange={(e) =>
                    choose({ ...options, audience: e.target.value })
                  }
                />
              </label>
              <label>
                Length
                <select
                  value={options.length}
                  onChange={(e) =>
                    choose({ ...options, length: e.target.value })
                  }
                >
                  <option value="short">Short · 3 to 5 lessons</option>
                  <option value="medium">Medium · 6 to 12 lessons</option>
                  <option value="full">Cover everything · up to 40</option>
                </select>
              </label>
              <label>
                Language
                <select
                  value={options.language}
                  onChange={(e) =>
                    choose({ ...options, language: e.target.value })
                  }
                >
                  <option value="source">Same as my material</option>
                  <option value="en">English</option>
                  <option value="fr">French</option>
                </select>
              </label>
            </div>
            <label>
              {plan
                ? "What should change?"
                : "Anything to emphasise or leave out? (optional)"}
              <textarea
                rows={3}
                maxLength={4000}
                value={options.notes}
                onChange={(e) => choose({ ...options, notes: e.target.value })}
              />
            </label>
            <div className="consent">
              <p>
                {info && !info.copilot
                  ? "GitHub Copilot is not installed. Install the Copilot CLI and run copilot login, then reopen this page."
                  : "The text and pictures from the files above are sent to GitHub Copilot and use your Copilot allowance. Remove anything private first, such as student names or grades."}
              </p>
              <button
                className="primary"
                disabled={!info?.readable || !info.digest || !info.copilot}
                onClick={send}
              >
                Send to Copilot and suggest a plan
              </button>
              {plan && (
                <button onClick={() => revise(false)}>
                  Keep the current plan
                </button>
              )}
            </div>
          </>
        )}
      </fieldset>
    </>
  );
}

function Review({
  plan,
  edit,
  again,
  create,
}: {
  plan: Plan;
  edit: (plan: Plan) => void;
  again: () => void;
  create: () => void;
}) {
  const parts = (change: (parts: Part[]) => void) => {
    const next = structuredClone(plan.parts);
    change(next);
    edit({ ...plan, parts: next });
  };
  // Moving past the edge of a section continues into the next or previous one.
  const move = (p: number, c: number, by: number) =>
    parts((all) => {
      const [lesson] = all[p].chapters.splice(c, 1);
      const to = c + by;
      if (to < 0) all[p - 1].chapters.push(lesson);
      else if (to > all[p].chapters.length) all[p + 1].chapters.unshift(lesson);
      else all[p].chapters.splice(to, 0, lesson);
    });
  const lessons = plan.parts.flatMap((p) => p.chapters);
  const named =
    plan.title.trim() &&
    lessons.length > 0 &&
    lessons.every((c) => c.title.trim()) &&
    plan.parts.every((p) => !p.chapters.length || p.title.trim());
  let number = 0;
  return (
    <>
      <small>STEP 3 OF 3</small>
      <h1>Review the plan</h1>
      <p>
        {lessons.length} {lessons.length === 1 ? "lesson" : "lessons"} in{" "}
        {plan.parts.length} {plan.parts.length === 1 ? "section" : "sections"}.
        Rename, reorder or remove anything. Your edits are saved.
      </p>
      <label>
        Course title
        <input
          maxLength={160}
          value={plan.title}
          onChange={(e) => edit({ ...plan, title: e.target.value })}
        />
      </label>
      {plan.open_questions.length > 0 && (
        <div className="empty check">
          <strong>Check these assumptions</strong>
          <ul>
            {plan.open_questions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        </div>
      )}
      {plan.parts.map((part, p) => (
        <section className="part" key={p}>
          <div className="scene">
            <label>
              Section {p + 1}
              <input
                maxLength={100}
                value={part.title}
                onChange={(e) =>
                  parts((all) => void (all[p].title = e.target.value))
                }
              />
            </label>
            <button
              aria-label={"Remove section " + (p + 1)}
              onClick={() => {
                if (
                  !part.chapters.length ||
                  confirm("Remove this section and its lessons?")
                )
                  parts((all) => void all.splice(p, 1));
              }}
            >
              ×
            </button>
          </div>
          {part.summary && <p>{part.summary}</p>}
          {part.chapters.map((lesson, c) => {
            const n = ++number;
            const set = (key: keyof Chapter, value: string) =>
              parts(
                (all) =>
                  void (all[p].chapters[c] = {
                    ...all[p].chapters[c],
                    [key]: value,
                  }),
              );
            return (
              <div className="lesson" key={c}>
                <div className="scene">
                  <label>
                    Lesson {n}
                    <input
                      maxLength={300}
                      value={lesson.title}
                      onChange={(e) => set("title", e.target.value)}
                    />
                  </label>
                  <button
                    aria-label={`Move lesson ${n} up`}
                    disabled={!p && !c}
                    onClick={() => move(p, c, -1)}
                  >
                    ↑
                  </button>
                  <button
                    aria-label={`Move lesson ${n} down`}
                    disabled={
                      p === plan.parts.length - 1 &&
                      c === part.chapters.length - 1
                    }
                    onClick={() => move(p, c, 1)}
                  >
                    ↓
                  </button>
                  <button
                    aria-label={"Remove lesson " + n}
                    onClick={() =>
                      parts((all) => void all[p].chapters.splice(c, 1))
                    }
                  >
                    ×
                  </button>
                </div>
                <details>
                  <summary>{lesson.objective || "Add a learning goal"}</summary>
                  {(
                    [
                      ["objective", "Learning goal"],
                      ["key_idea", "Key idea"],
                      ["example", "Example"],
                    ] as const
                  ).map(([key, label]) => (
                    <label key={key}>
                      {label}
                      <textarea
                        rows={2}
                        maxLength={300}
                        value={lesson[key]}
                        onChange={(e) => set(key, e.target.value)}
                      />
                    </label>
                  ))}
                </details>
                <p className="sources">
                  {lesson.sources.length
                    ? "From " +
                      lesson.sources
                        .map((s) => s.replace("#", " · "))
                        .join(", ")
                    : "No source file given. Check this lesson against your material."}
                </p>
              </div>
            );
          })}
          <button
            onClick={() =>
              parts(
                (all) =>
                  void all[p].chapters.push({
                    title: "",
                    objective: "",
                    key_idea: "",
                    example: "",
                    sources: [],
                  }),
              )
            }
          >
            ＋ Add lesson
          </button>
        </section>
      ))}
      <div className="consent">
        <p>
          Creates a course with these sections, goals, key ideas and examples
          filled in. You still write the practice questions in the editor.
        </p>
        <button className="primary" disabled={!named} onClick={create}>
          Create course
        </button>
        <button onClick={again}>Change files or suggest again</button>
      </div>
    </>
  );
}
