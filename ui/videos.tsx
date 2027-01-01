import React, { useEffect, useState } from "react";
import { api } from "./api";

type Row = {
  status: "incomplete" | "none" | "queued" | "making" | "ready" | "failed";
  message?: string;
  doubts?: string[];
  voice?: string;
  quality?: string;
  files?: Record<string, string>;
};
export type VideoInfo = {
  lessons: Row[];
  running: boolean;
  phase: string;
  seconds: number;
  error: string;
  voices: Record<string, boolean>;
};
const clock = (s: number) =>
  Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");

const french = (voice = "") => voice.includes("French");

export function VideoPlayer({ row }: { row?: Row }) {
  if (!row?.files) return null;
  return (
    <video
      key={row.files["video.mp4"]}
      controls
      preload="metadata"
      src={row.files["video.mp4"]}
    >
      <track
        default
        kind="captions"
        srcLang={french(row.voice) ? "fr" : "en"}
        label={french(row.voice) ? "Français" : "English"}
        src={row.files["captions.vtt"]}
      />
    </video>
  );
}

export function Videos({
  id,
  rev,
  index,
  language,
  save,
  info,
  show,
}: {
  id: string;
  rev: number;
  index: number;
  language: string;
  save: () => Promise<void>;
  info: VideoInfo | null;
  show: (info: VideoInfo) => void;
}) {
  const [picked, speak] = useState(""),
    [quality, render] = useState("draft"),
    [setup, allow] = useState(false),
    [busy, wait] = useState(false),
    [problem, report] = useState("");
  async function call(action: string, data = {}) {
    try {
      show(await api(action, { id, ...data }));
      report("");
    } catch (e) {
      report(e instanceof Error ? e.message : "Try again.");
    }
  }
  useEffect(() => {
    call("video-status");
  }, [id, rev]);
  useEffect(() => {
    if (!info?.running) return;
    const timer = setInterval(() => call("video-status"), 2000);
    return () => clearInterval(timer);
  }, [info?.running, id]);
  const row = info?.lessons[index];
  const missing = (info?.lessons || []).flatMap((r, i) =>
    r.status === "none" || r.status === "failed" ? [i] : [],
  );
  const voices = Object.keys(info?.voices || {});
  const voice =
    picked ||
    voices.find((v) => french(v) === (language === "fr")) ||
    voices[0] ||
    "";
  const setupNeeded = !!info?.voices[voice];
  async function make(lessons: number[]) {
    wait(true);
    try {
      await save();
      await call("video-make", { lessons, voice, quality, setup });
    } catch (e) {
      report(e instanceof Error ? e.message : "Try again.");
    } finally {
      wait(false);
    }
  }
  if (!info) return problem ? <p>{problem}</p> : null;
  const finished = info.lessons.filter((r) => r.files).length;
  return (
    <section className="videos" aria-label="Narrated videos">
      <small>NARRATED VIDEOS</small>
      {problem && <p className="bad">{problem}</p>}
      {info.error && <p className="bad">{info.error}</p>}
      {info.running ? (
        <>
          <p role="status">
            {info.phase} {clock(info.seconds)}
            <br />
            {info.lessons.filter((r) => r.status === "queued").length} more
            waiting. You can keep editing.
          </p>
          <button onClick={() => call("video-cancel")}>Stop</button>
        </>
      ) : (
        <>
          <p>
            {finished
              ? `${finished} of ${info.lessons.length} lessons have a video.`
              : "Turn each scene into a narrated, captioned Manim slide. Made on this computer."}
          </p>
          <label>
            Voice
            <select value={voice} onChange={(e) => speak(e.target.value)}>
              {voices.map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            Quality
            <select value={quality} onChange={(e) => render(e.target.value)}>
              <option value="draft">Draft · faster</option>
              <option value="final">Final · 1080p</option>
            </select>
          </label>
          {setupNeeded && (
            <label className="choice">
              <input
                type="checkbox"
                checked={setup}
                onChange={(e) => allow(e.target.checked)}
              />
              Allow the first download of the video tools and voice. It can take
              several GB.
            </label>
          )}
          <button
            disabled={
              busy ||
              !row ||
              row.status === "incomplete" ||
              (setupNeeded && !setup)
            }
            onClick={() => make([index])}
          >
            {row?.files
              ? "Make this video again"
              : "Make video for this lesson"}
          </button>
          {missing.length > 1 && (
            <button
              disabled={busy || (setupNeeded && !setup)}
              onClick={() => make(missing)}
            >
              Make {missing.length} missing videos
            </button>
          )}
          {row?.status === "incomplete" && (
            <p>Finish this lesson to make its video.</p>
          )}
        </>
      )}
      {row?.message && <p className="bad">{row.message}</p>}
      {row?.files && (
        <>
          <VideoPlayer row={row} />
          <p>
            <a href={row.files["video.mp4"]} download="lesson.mp4">
              Video
            </a>{" "}
            ·{" "}
            <a href={row.files["captions.vtt"]} download="lesson.vtt">
              Captions
            </a>{" "}
            ·{" "}
            <a href={row.files["website.zip"]} download="lesson-website.zip">
              Lesson website (.zip)
            </a>
          </p>
        </>
      )}
    </section>
  );
}
