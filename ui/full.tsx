import React, { useEffect, useRef, useState } from "react";
import { api } from "./api";

type Status = "new" | "running" | "stopped" | "review" | "complete";
export type FullCard = {
  id: string;
  title: string;
  status: Status;
  ready: number;
  total: number;
};
export type FullOptions = {
  strategies: { id: string; name: string }[];
  missing: string[];
};
type Chapter = {
  id: string;
  title: string;
  objective: string;
  status: "waiting" | "working" | "written" | "ready" | "failed";
  files: Record<string, string>;
  quality: string;
};
type Info = FullCard & {
  language: string;
  folder: string;
  parts: { id: string; title: string; chapters: Chapter[] }[];
  questions: string[];
  final: boolean;
  preview: boolean;
  phase: string;
  seconds: number;
  reason: string;
  log: string;
  requests: number;
  url: string;
};
type Request = {
  digest: string;
  title: string;
  approvals: string[];
  notice: string;
  estimate: string;
};

const guide =
  "https://github.com/Mohamed-Elsherbiny/EduStudio/blob/main/docs/full-course-studio.md#package-and-publish";
const marks: Record<Chapter["status"], string> = {
  waiting: "Waiting",
  working: "In progress…",
  written: "Written, no video yet",
  ready: "✓ Ready",
  failed: "Not finished",
};
export const cardStatus = (c: FullCard) =>
  ({
    new: "Ready to start",
    running: "In progress",
    stopped: "Stopped",
    review: "Ready to check",
    complete: "Complete",
  })[c.status];
const time = (s: number) =>
  (s >= 3600 ? Math.floor(s / 3600) + " h " : "") +
  Math.floor((s % 3600) / 60) +
  " min";
const text = (e: unknown) => (e instanceof Error ? e.message : "Try again.");

export function FullCourse({
  id,
  back,
  openPlan,
}: {
  id: string;
  back: () => void;
  openPlan: (plan: string) => void;
}) {
  const [info, show] = useState<Info | null>(null),
    [request, ask] = useState<Request | null>(null),
    [feedback, write] = useState(""),
    [watching, watch] = useState(""),
    [busy, work] = useState(""),
    [problem, report] = useState("");
  const card = useRef<HTMLDivElement>(null);

  async function attempt(label: string, task: () => Promise<void>) {
    work(label);
    report("");
    try {
      await task();
    } catch (e) {
      report(text(e));
    } finally {
      work("");
    }
  }
  const call = async (action: string, data = {}) =>
    show(await api("full-" + action, { id, ...data }));
  const review = (action: string, data = {}) =>
    attempt("Checking…", async () => {
      ask(await api("full-review", { id, action, ...data }));
      setTimeout(() => card.current?.focus());
    });

  useEffect(() => {
    attempt("Opening…", () => call("status"));
  }, []);
  const running = info?.status === "running";
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(
      () =>
        call("status").then(
          () => report(""),
          (e) => report(text(e)),
        ),
      3000,
    );
    return () => clearInterval(timer);
  }, [running]);
  const fresh = info?.status === "new";
  useEffect(() => {
    if (fresh) review("start");
  }, [fresh]);

  const remove = (message: string, next: (plan: string) => void) =>
    confirm(message) &&
    attempt("Deleting…", async () =>
      next((await api("full-delete", { id })).plan),
    );
  const start = () =>
    attempt("Starting…", async () => {
      await call("run", { digest: request!.digest });
      ask(null);
      write("");
    });
  if (!info)
    return (
      <>
        <button onClick={back}>← My courses</button>
        {problem && <p role="alert">{problem}</p>}
      </>
    );
  const left = info.total - info.ready;
  let number = 0;
  return (
    <>
      <div className="tools">
        <button onClick={back}>← My courses</button>
        <span role="status">{busy}</span>
      </div>
      {problem && <p role="alert">{problem}</p>}
      <fieldset disabled={!!busy} className="full">
        <small>ANIMATED COURSE</small>
        <h1>{info.title}</h1>
        <p>
          {info.ready} of {info.total} chapters ready
          {info.requests > 0 && ` · ${info.requests} premium requests used`}
        </p>
        <progress
          aria-label="Chapters ready"
          max={info.total || 1}
          value={info.ready}
        />
        {running && (
          <div className="empty check">
            <strong role="status">{info.phase}</strong>
            <p>
              {time(info.seconds)} so far. You can close this page or Studio.
              Keep the computer on and awake.
            </p>
            <button onClick={() => attempt("Stopping…", () => call("stop"))}>
              Stop
            </button>
          </div>
        )}
        {info.status === "stopped" && !request && (
          <div className="empty check warn">
            <strong>The course is not finished</strong>
            <p className="reason">{info.reason}</p>
            <div className="consent">
              <button className="primary" onClick={() => review("continue")}>
                Continue where it stopped
              </button>
            </div>
          </div>
        )}
        {info.status === "review" && !request && (
          <div className="empty check">
            <strong>
              {info.ready === 1
                ? "Check the first chapter before building the rest"
                : `Check the ${info.ready} finished chapters`}
            </strong>
            <p>
              Watch the video, open the course and try the activity. Check every
              fact and answer. Changes are cheaper now than after the whole
              course is built.
            </p>
            <div className="consent">
              {left > 1 && (
                <button onClick={() => review("next")}>
                  Build one more chapter
                </button>
              )}
              <button className="primary" onClick={() => review("build")}>
                {left > 1
                  ? `Build all ${left} remaining chapters`
                  : "Finish the course"}
              </button>
            </div>
          </div>
        )}
        {info.status === "complete" && !request && (
          <div className="empty check">
            <strong>Every chapter is built</strong>
            <p>
              Check each chapter before students see it.{" "}
              {info.final
                ? "The videos are in 1080p."
                : "The videos are drafts. Make the 1080p versions when you have no more changes."}
            </p>
            <div className="consent">
              {!info.final && (
                <button className="primary" onClick={() => review("final")}>
                  Make 1080p videos
                </button>
              )}
              <a href={guide} target="_blank" rel="noopener">
                How to put the course online ↗
              </a>
            </div>
          </div>
        )}
        {request && !running && (
          <div
            className="empty check"
            ref={card}
            tabIndex={-1}
            role="group"
            aria-label="Review before starting"
          >
            <strong>{request.title}</strong>
            {fresh && (
              <p>
                Copilot plans the course and builds the first chapter
                completely: animation, narration, activity and questions. You
                check it before anything else is built.
              </p>
            )}
            {request.estimate && <p>{request.estimate}</p>}
            <p>{request.notice}</p>
            <details>
              <summary>What this is allowed to do</summary>
              <ul>
                {request.approvals.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </details>
            <div className="consent">
              <button className="primary" onClick={start}>
                {fresh ? "Build the first chapter" : "Start"}
              </button>
              {fresh ? (
                <button
                  onClick={() =>
                    attempt("Opening the plan…", async () => {
                      const { plan } = await api("full-delete", { id });
                      if (plan) openPlan(plan);
                      else back();
                    })
                  }
                >
                  Back to the plan
                </button>
              ) : (
                <button onClick={() => ask(null)}>Cancel</button>
              )}
            </div>
          </div>
        )}
        {info.preview && (
          <section className="part">
            <strong>See it as a student</strong>
            {info.url ? (
              <p>
                <a href={info.url} target="_blank" rel="noopener">
                  Open the course ↗
                </a>{" "}
                <button
                  onClick={() => attempt("Closing…", () => call("close"))}
                >
                  Close the preview
                </button>
              </p>
            ) : (
              <p>
                <button
                  onClick={() =>
                    attempt("Preparing the preview…", () => call("open"))
                  }
                >
                  Prepare the student preview
                </button>
              </p>
            )}
            {!running && (
              <>
                <label>
                  What should change?
                  <textarea
                    rows={3}
                    maxLength={4000}
                    placeholder="In chapter 1, show the cart moving before the equation. Use shorter narration."
                    value={feedback}
                    onChange={(e) => {
                      write(e.target.value);
                      ask(null);
                    }}
                  />
                </label>
                <button
                  disabled={!feedback.trim()}
                  onClick={() => review("revise", { feedback })}
                >
                  Ask Copilot for these changes
                </button>
              </>
            )}
          </section>
        )}
        {info.questions.length > 0 && (
          <div className="empty check">
            <strong>Check these assumptions</strong>
            <ul>
              {info.questions.map((q, i) => (
                <li key={i}>{q}</li>
              ))}
            </ul>
          </div>
        )}
        {info.parts.map((part, p) => (
          <section className="part" key={p}>
            <h2>
              {p + 1}. {part.title}
            </h2>
            {part.chapters.map((c, i) => {
              const n = ++number,
                playing = !!c.files["video.mp4"] && watching === c.id;
              return (
                <div className="lesson" key={i}>
                  <div className="chapter">
                    <div>
                      <strong>
                        {n}. {c.title}
                      </strong>
                      <span className={c.status}>{marks[c.status]}</span>
                    </div>
                    {c.files["video.mp4"] && (
                      <button
                        aria-expanded={playing}
                        aria-label={
                          (playing ? "Hide" : "Watch") + " video " + n
                        }
                        onClick={() => watch(playing ? "" : c.id)}
                      >
                        {playing ? "Hide" : "▶ Watch"}
                      </button>
                    )}
                  </div>
                  {c.objective && <p className="sources">{c.objective}</p>}
                  {playing && (
                    <video
                      key={c.files["video.mp4"]}
                      controls
                      src={c.files["video.mp4"]}
                    >
                      <track
                        default
                        kind="captions"
                        srcLang={info.language}
                        label={info.language === "fr" ? "Français" : "English"}
                        src={c.files["captions.vtt"]}
                      />
                    </video>
                  )}
                </div>
              );
            })}
          </section>
        ))}
        <details>
          <summary>Details and course folder</summary>
          <p>{info.folder}</p>
          {info.log && <pre tabIndex={0}>{info.log}</pre>}
          {!running && !fresh && (
            <button
              onClick={() =>
                remove(
                  `Delete “${info.title}”, its videos and its folder from this computer? This cannot be undone.`,
                  back,
                )
              }
            >
              Delete this course
            </button>
          )}
        </details>
      </fieldset>
    </>
  );
}
