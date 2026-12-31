import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { CodingExercise } from "./exercises";
import { WriterPicker, writerReady, type Writer } from "./writer";

const parts = ["question", "answer", "alternative", "feedback"] as const;
type Question = Record<(typeof parts)[number], string>;
type Lesson = Question & {
  title: string;
  goal: string;
  scenes: string[];
  exercises?: CodingExercise[];
};
export type PracticeResult = {
  id: string;
  index: number;
  before: Question & {
    title: string;
    goal: string;
    scenes: string[];
    exercises: number;
  };
  question: Question;
  exercises: CodingExercise[];
  problems: string[];
};
type Status = {
  running: boolean;
  total: number;
  done: number;
  current: number | null;
  results: PracticeResult[];
  failed: number[];
  message: string;
  seconds: number;
  copilot: boolean;
};
type Options = Writer & { exercises: string };

// The choice lasts until the page is reloaded.
let remembered: Options = {
  provider: "copilot",
  model: "",
  endpoint: "",
  exercises: "auto",
};

const same = (l: Lesson, before: PracticeResult["before"]) =>
  l.title === before.title &&
  l.goal === before.goal &&
  parts.every((k) => l[k] === before[k]) &&
  JSON.stringify(l.scenes) === JSON.stringify(before.scenes) &&
  (l.exercises?.length || 0) === before.exercises;

/** Where a result belongs now, or -1 when its lesson was edited or removed. */
export const target = (lessons: Lesson[], { index, before }: PracticeResult) =>
  lessons[index] && same(lessons[index], before)
    ? index
    : lessons.findIndex((l) => same(l, before));

const asked = (l: Lesson) =>
  parts.every((k) => l[k].trim()) &&
  l.answer.trim().toLowerCase() !== l.alternative.trim().toLowerCase();
const started = (l: Lesson) => l.scenes.some((s) => s.trim());

export function PracticeWriter({
  id,
  lessons,
  index,
  save,
  apply,
}: {
  id: string;
  lessons: Lesson[];
  index: number;
  save: () => Promise<void>;
  /** Puts results into the course and returns the ids that no longer fit. */
  apply: (results: PracticeResult[]) => string[];
}) {
  const [options, pick] = useState(remembered),
    [status, show] = useState<Status | null>(null),
    [busy, wait] = useState(false),
    [problem, report] = useState(""),
    [notes, note] = useState<string[]>([]);
  const applied = useRef(new Set<string>()),
    mounted = useRef(true);
  const latest = useRef({ apply, save });
  latest.current = { apply, save };

  function choose(change: Partial<Options>) {
    pick((o) => (remembered = { ...o, ...change }));
  }
  async function accept(next: Status) {
    if (!mounted.current) return;
    show(next);
    if (!next.results.length) return;
    const fresh = next.results.filter((r) => !applied.current.has(r.id));
    if (fresh.length) {
      const skipped = latest.current.apply(fresh);
      fresh.forEach((r) => applied.current.add(r.id));
      note((old) => [
        ...old,
        ...fresh.flatMap((r) => {
          const name = r.before.title.trim() || `Lesson ${r.index + 1}`;
          return skipped.includes(r.id)
            ? [
                `${name}: you changed this lesson while it was being written, so nothing was replaced. Fill it again.`,
              ]
            : r.problems.map((p) => `${name}: ${p}`);
        }),
      ]);
    }
    // Studio keeps its copy until the course on disk contains the text.
    await latest.current.save();
    await api("practice-applied", {
      id,
      results: next.results.map((r) => r.id),
    });
  }
  async function attempt(work: () => Promise<void>) {
    wait(true);
    report("");
    try {
      await work();
    } catch (e) {
      report(e instanceof Error ? e.message : "Try again.");
    } finally {
      wait(false);
    }
  }
  useEffect(() => {
    mounted.current = true;
    attempt(async () => accept(await api("practice-status", { id })));
    return () => void (mounted.current = false);
  }, []);
  const running = !!status?.running;
  useEffect(() => {
    if (!running) return;
    let timer = 0,
      over = false;
    const poll = async () => {
      try {
        await accept(await api("practice-status", { id }));
      } catch (e) {
        report(e instanceof Error ? e.message : "Try again.");
      }
      if (!over) timer = window.setTimeout(poll, 1500);
    };
    timer = window.setTimeout(poll, 1500);
    return () => {
      over = true;
      clearTimeout(timer);
    };
  }, [running]);

  const write = (chosen: number[], replace = false) =>
    attempt(async () => {
      note([]);
      await latest.current.save();
      await accept(
        await api("practice-write", { id, options, lessons: chosen, replace }),
      );
    });
  const wanted = (l: Lesson) =>
    started(l) &&
    (!asked(l) || (options.exercises !== "never" && !l.exercises?.length));
  const lesson = lessons[index];
  const open = lessons.flatMap((l, i) => (wanted(l) ? [i] : []));
  const able = !busy && writerReady(options, !!status?.copilot);
  const full = started(lesson) && !wanted(lesson);

  return (
    <section className="empty check" aria-label="Fill practice with AI">
      <strong>Fill practice with AI</strong>
      <p>
        Writes the question, both answers, the explanation and a Python coding
        exercise from each lesson's title, goal and scenes. Text you already
        wrote is kept.
      </p>
      {running ? (
        <>
          <p role="status">
            Writing lesson {(status!.current ?? 0) + 1} · {status!.done} of{" "}
            {status!.total} done · {status!.seconds} s. You can keep editing
            other lessons.
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              attempt(async () => accept(await api("practice-cancel", { id })))
            }
          >
            Stop writing
          </button>
        </>
      ) : (
        <>
          <details open={!able && !busy && !!status}>
            <summary>
              {options.provider === "copilot"
                ? "Uses GitHub Copilot"
                : "Uses a model on this computer"}{" "}
              · change
            </summary>
            <WriterPicker
              value={options}
              change={choose}
              copilot={!!status?.copilot}
              material={false}
            />
          </details>
          <label>
            Coding exercise
            <select
              value={options.exercises}
              onChange={(e) => choose({ exercises: e.target.value })}
            >
              <option value="auto">
                Auto · when a lesson teaches code or a method
              </option>
              <option value="always">Include in every lesson</option>
              <option value="never">No coding exercises</option>
            </select>
          </label>
          <div className="tools">
            <button
              type="button"
              className="primary"
              disabled={!able || !started(lesson)}
              onClick={() => {
                if (
                  !full ||
                  confirm(
                    options.exercises === "never"
                      ? "Replace this lesson's question? Undo brings it back."
                      : "Replace this lesson's question and coding exercises? Undo brings them back.",
                  )
                )
                  write([index], full);
              }}
            >
              {full ? "Write new practice" : "Fill this lesson"}
            </button>
            {open.length > 0 && (open.length > 1 || open[0] !== index) && (
              <button
                type="button"
                disabled={!able}
                onClick={() => write(open)}
              >
                Fill all {open.length} unfinished{" "}
                {open.length === 1 ? "lesson" : "lessons"}
              </button>
            )}
          </div>
          {!started(lesson) && (
            <p>Write at least one scene first. The practice is based on it.</p>
          )}
          {options.provider === "copilot" && !!status?.copilot && (
            <p>
              Sends the text of the chosen lessons to GitHub Copilot, with one
              or two requests per lesson.
            </p>
          )}
        </>
      )}
      {!!status?.failed.length && (
        <p role="alert" className="bad">
          {status.failed.length === 1 ? "Lesson" : "Lessons"}{" "}
          {status.failed.map((i) => i + 1).join(", ")} came back incomplete. Try
          again.
        </p>
      )}
      {[problem, status?.message].filter(Boolean).map((text) => (
        <p role="alert" className="bad" key={text}>
          {text}
        </p>
      ))}
      {notes.map((text) => (
        <p className="bad" key={text}>
          ⚠ {text}
        </p>
      ))}
    </section>
  );
}
