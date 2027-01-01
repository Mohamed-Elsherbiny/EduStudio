import React, { useEffect, useState } from "react";
import { api } from "./api";

type PreviewState = {
  running: boolean;
  url: string;
  chapters?: number;
  videos?: number;
  exercises?: number;
};

export function StreamlitPanel({
  id,
  complete,
  save,
}: {
  id: string;
  complete: boolean;
  save: () => Promise<void>;
}) {
  const [state, setState] = useState<PreviewState>({ running: false, url: "" });
  const [download, setDownload] = useState<{
    url: string;
    chapters: number;
    videos: number;
    exercises: number;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setDownload(null);
    setError("");
    api("streamlit-status", { id })
      .then((res: PreviewState) => setState(res))
      .catch(() => {});
  }, [id]);

  async function runAction(kind: "preview" | "stop" | "export") {
    setBusy(true);
    setError("");
    try {
      if (kind !== "stop") await save();
      if (kind === "preview") {
        const res: PreviewState = await api("streamlit-preview", { id });
        setState(res);
      } else if (kind === "stop") {
        const res: PreviewState = await api("streamlit-stop", { id });
        setState(res);
      } else {
        const res = await api("streamlit-export", { id });
        setDownload({
          url: res.download,
          chapters: res.chapters,
          videos: res.videos,
          exercises: res.exercises,
        });
      }
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not build Streamlit app.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="streamlit-panel" aria-label="Streamlit app">
      <small>STREAMLIT APP</small>
      <p>
        Launch or download a complete Streamlit course with your narrated
        videos, captions, questions and interactive Python coding sessions.
      </p>
      {error && <p className="bad">{error}</p>}
      {state.running ? (
        <>
          <p role="status">
            Running locally:{" "}
            <a href={state.url} target="_blank" rel="noopener">
              Open Streamlit app ↗
            </a>
          </p>
          <button disabled={busy} onClick={() => void runAction("stop")}>
            Stop Streamlit preview
          </button>
        </>
      ) : (
        <button
          className="primary"
          disabled={busy || !complete}
          onClick={() => void runAction("preview")}
        >
          {busy ? "Building…" : "Preview Streamlit app"}
        </button>
      )}
      <button
        disabled={busy || !complete}
        onClick={() => void runAction("export")}
      >
        Export Streamlit app (.zip)
      </button>
      {download && (
        <p role="status">
          <a href={download.url} download="streamlit-course.zip">
            Download streamlit-course.zip
          </a>{" "}
          · {download.chapters} chapter(s), {download.videos} video(s),{" "}
          {download.exercises} coding exercise(s). Its README explains how to
          put it online.
        </p>
      )}
    </section>
  );
}
