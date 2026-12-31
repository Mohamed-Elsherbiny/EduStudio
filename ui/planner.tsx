import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { FullOptions } from "./full";
import { WriterPicker, writerReady, type Writer } from "./writer";

type Chapter = {
  title: string;
  objective: string;
  key_idea: string;
  example: string;
  sources: string[];
};
type Part = { title: string; summary: string; chapters: Chapter[] };
type Plan = { title: string; parts: Part[]; open_questions: string[] };
type Options = Writer & {
  audience: string;
  notes: string;
  length: string;
  language: string;
  exercises: string;
};
type Written = {
  scenes: string[];
  question: string;
  answer: string;
  alternative: string;
  feedback: string;
  doubts: string[];
};
type Info = {
  id: string;
  status: string;
  task: "plan" | "lessons";
  lessons: ("written" | "writing" | "failed" | "waiting")[];
  texts: (Written | null)[];
  coverage: { used: number; total: number } | null;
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
  animated,
}: {
  start: string;
  back: () => void;
  created: (course: string) => void;
  animated: (course: string) => void;
}) {
  const [info, show] = useState<Info | null>(null),
    [plan, edit] = useState<Plan | null>(null),
    [options, choose] = useState<Options>({
      audience: "",
      notes: "",
      length: "medium",
      language: "source",
      exercises: "auto",
      provider: "copilot",
      model: "",
      endpoint: "",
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
      api("material-edit", { id: id.current, plan }).then(show, (e) =>
        report([text(e)]),
      );
    }, 800);
    return () => clearTimeout(timer);
  }, [plan]);

  const write = (again?: number) =>
    attempt("Starting…", async () => {
      accept(
        await api("material-write", {
          id: id.current,
          approval: info!.digest,
          options,
          plan,
          ...(again === undefined ? {} : { again }),
        }),
      );
    });
  const send = () =>
    attempt("Starting…", async () => {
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
            <small>
              {info.task === "plan" ? "STEP 2 OF 4" : "STEP 4 OF 4"}
            </small>
            <h1>
              {info.task === "plan"
                ? "Reading your material"
                : "Writing the lessons"}
            </h1>
            <p>
              {info.task === "plan"
                ? "Working out sections, lessons and examples."
                : `${info.lessons.filter((s) => s === "written").length} of ${info.lessons.length} written. Finished lessons are kept if you stop.`}{" "}
              You can leave this page and come back, but keep Studio running.
            </p>
            {info.task === "lessons" && info.plan && (
              <ol className="progress">
                {info.plan.parts
                  .flatMap((p) => p.chapters)
                  .map((c, i) => (
                    <li key={i} className={info.lessons[i]}>
                      {c.title} <span>{states[info.lessons[i]]}</span>
                    </li>
                  ))}
              </ol>
            )}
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
            lessons={info?.lessons || []}
            texts={info?.texts || []}
            coverage={info?.coverage || null}
            write={write}
            canWrite={!!info?.digest && writerReady(options, !!info?.copilot)}
            picker={
              <WriterPicker
                value={options}
                change={(w) => choose((o) => ({ ...o, ...w }))}
                copilot={!!info?.copilot}
              />
            }
            provider={options.provider}
            animate={(strategy, model) =>
              attempt("Preparing the course folder…", async () =>
                animated(
                  (
                    await api("full-create", {
                      plan_id: id.current,
                      plan,
                      strategy,
                      model,
                      exercises: options.exercises || "auto",
                    })
                  ).id,
                ),
              )
            }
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
            <small>STEP 1 OF 4</small>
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
              <label>
                Interactive coding exercises
                <select
                  value={options.exercises || "auto"}
                  onChange={(e) =>
                    choose({ ...options, exercises: e.target.value })
                  }
                >
                  <option value="auto">
                    Auto · when a lesson teaches code or a method
                  </option>
                  <option value="always">Include in every lesson</option>
                  <option value="never">No coding exercises</option>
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
            <WriterPicker
              value={options}
              change={(w) => choose((o) => ({ ...o, ...w }))}
              copilot={info ? info.copilot : true}
            />
            <div className="consent">
              <button
                className="primary"
                disabled={
                  !info?.readable ||
                  !info.digest ||
                  !writerReady(options, info.copilot)
                }
                onClick={send}
              >
                {options.provider === "copilot"
                  ? "Send to Copilot and suggest a plan"
                  : "Suggest a plan on this computer"}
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

const states = {
  written: "✓ Written",
  writing: "Writing…",
  failed: "Not finished",
  waiting: "",
};

function Review({
  plan,
  edit,
  again,
  lessons: status,
  texts,
  coverage,
  write,
  canWrite,
  picker,
  provider,
  animate,
  create,
}: {
  plan: Plan;
  edit: (plan: Plan) => void;
  again: () => void;
  lessons: Info["lessons"];
  texts: Info["texts"];
  coverage: Info["coverage"];
  write: (again?: number) => void;
  canWrite: boolean;
  picker: React.ReactNode;
  provider: string;
  animate: (strategy: string, model: string) => void;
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
  const done = status.filter((s) => s === "written").length;
  const left = lessons.length - done;
  const doubtful = texts.flatMap((t, i) => (t?.doubts.length ? [i + 1] : []));
  const [kind, pick] = useState<"animated" | "quick">(
      done ? "quick" : "animated",
    ),
    [strategy, teach] = useState("pwer"),
    [model, name] = useState(""),
    [full, offer] = useState<FullOptions | null>(null);
  useEffect(() => {
    api("full-list").then(offer, () => {});
  }, []);
  let number = 0;
  return (
    <>
      <small>STEP 3 OF 4</small>
      <h1>{done ? "Review the course" : "Review the plan"}</h1>
      <p>
        {lessons.length} {lessons.length === 1 ? "lesson" : "lessons"} in{" "}
        {plan.parts.length} {plan.parts.length === 1 ? "section" : "sections"}.
        Rename, reorder or remove anything. Your edits are saved.
        {done > 0 &&
          " Changing a written lesson's title, goal, idea or example means writing it again."}
      </p>
      {done > 0 && (
        <p>
          Read each lesson and check its answer before students see it. The
          automatic check only finds some calculation mistakes.
        </p>
      )}
      {doubtful.length > 0 && (
        <div className="empty check warn">
          <strong>
            Possible mistakes in {doubtful.length === 1 ? "lesson" : "lessons"}{" "}
            {doubtful.join(", ")}
          </strong>
          <p>
            Read the notes under each one. Write it again, or correct it after
            creating the course.
          </p>
        </div>
      )}
      {coverage && coverage.used < coverage.total && (
        <p>
          The local model read excerpts: {coverage.used.toLocaleString()} of{" "}
          {coverage.total.toLocaleString()} characters, spread across your
          files. Check that nothing important is missing.
        </p>
      )}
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
                {texts[n - 1] && (
                  <>
                    {texts[n - 1]!.doubts.map((d) => (
                      <p className="bad" key={d}>
                        ⚠ {d}
                      </p>
                    ))}
                    <details>
                      <summary>Read the written lesson</summary>
                      {texts[n - 1]!.scenes.map((s, i) => (
                        <p key={i}>{s}</p>
                      ))}
                      <p>
                        <strong>{texts[n - 1]!.question}</strong>
                        <br />
                        Correct answer: {texts[n - 1]!.answer}
                        <br />
                        Other choice: {texts[n - 1]!.alternative}
                        <br />
                        {texts[n - 1]!.feedback}
                      </p>
                    </details>
                  </>
                )}
                <p className="sources">
                  {status[n - 1] === "written" && (
                    <>
                      <strong>✓ Written</strong>{" "}
                      <button
                        aria-label={"Write lesson " + n + " again"}
                        disabled={!canWrite}
                        onClick={() => write(n - 1)}
                      >
                        Write again
                      </button>{" "}
                    </>
                  )}
                  {status[n - 1] === "failed" && (
                    <strong className="bad">Not finished. </strong>
                  )}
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
      <h2>What do you want to make?</h2>
      <div className="kinds" role="radiogroup" aria-label="Kind of course">
        <label>
          <input
            type="radio"
            name="kind"
            checked={kind === "animated"}
            onChange={() => pick("animated")}
          />
          <div>
            Animated course
            <span>
              Manim animations made for each topic, with narration, interactive
              activities and questions. You check the first chapter before the
              rest is built. A whole course can take hours.
            </span>
          </div>
        </label>
        <label>
          <input
            type="radio"
            name="kind"
            checked={kind === "quick"}
            onChange={() => pick("quick")}
          />
          <div>
            Quick lessons
            <span>
              Text lessons with a practice question that you edit here. Videos
              are narrated slides of the text, without drawings.
            </span>
          </div>
        </label>
      </div>
      {kind === "animated" ? (
        <>
          <div className="writer">
            <label>
              Teaching approach
              <select value={strategy} onChange={(e) => teach(e.target.value)}>
                {full?.strategies.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Copilot model (optional)
              <input
                maxLength={120}
                placeholder="Your Copilot default"
                value={model}
                onChange={(e) => name(e.target.value)}
              />
            </label>
            <p>
              Animated courses are written by GitHub Copilot.
              {provider !== "copilot" &&
                " Your plan was made on this computer. Building it sends your files to Copilot."}{" "}
              The build starts only when you approve it on the next page.
            </p>
            {!!full?.missing.length && (
              <p className="bad">
                Install these first, then restart Studio:{" "}
                {full.missing.join("; ")}.
              </p>
            )}
          </div>
          <div className="consent">
            <button
              className="primary"
              disabled={!named || !full || full.missing.length > 0}
              onClick={() => animate(strategy, model)}
            >
              Continue to the animated course
            </button>
            <button onClick={again}>Change files or suggest again</button>
          </div>
        </>
      ) : (
        <>
          {picker}
          <div className="consent">
            <p>
              {left
                ? `Next, write the explanations, worked example and practice question for ${left === lessons.length ? "each lesson" : `the ${left} remaining ${left === 1 ? "lesson" : "lessons"}`}. This takes one request per lesson, or two when a calculation needs correcting. You can make narrated videos from the finished course.`
                : "Every lesson is written. Create the course to check the text and answers, then make narrated videos."}
            </p>
            {left > 0 && (
              <button
                className="primary"
                disabled={!named || !canWrite}
                onClick={() => write()}
              >
                {left === lessons.length
                  ? "Write the lessons"
                  : `Write ${left} remaining`}
              </button>
            )}
            <button
              className={left ? "" : "primary"}
              disabled={!named}
              onClick={create}
            >
              {left ? "Create course as it is" : "Create course"}
            </button>
            <button onClick={again}>Change files or suggest again</button>
          </div>
        </>
      )}
    </>
  );
}
