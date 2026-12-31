import React, { useState } from "react";
import { api } from "./api";

export type CodingExercise = {
  id: string;
  title: string;
  prompt: string;
  starter: string;
  solution: string;
  tests: string;
  packages: string[];
};

type CheckSummary = {
  ok: boolean;
  problems: string[];
  solution: {
    passed: boolean;
    score: number;
    total: number;
    error: string;
  } | null;
  starter: {
    passed: boolean;
    score: number;
    total: number;
    error: string;
  } | null;
};

export const blankExercise = (n: number): CodingExercise => ({
  id: `ex${n}`,
  title: "",
  prompt: "",
  starter:
    "def solve(x):\n    # TODO: replace with your implementation\n    return 0\n",
  solution: "def solve(x):\n    return x * 2\n",
  tests: "def test_solve():\n    assert solve(3) == 6\n",
  packages: [],
});

const packageNames = (text: string) =>
  text
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);

function PackagesInput({
  packages,
  onChange,
}: {
  packages: string[];
  onChange: (next: string[]) => void;
}) {
  // Keeps commas and spaces while typing, and follows undo and other changes.
  const [text, setText] = useState("");
  const stored = packages.join(", ");
  return (
    <input
      maxLength={200}
      placeholder="numpy, matplotlib"
      value={packageNames(text).join(", ") === stored ? text : stored}
      onChange={(e) => {
        setText(e.target.value);
        onChange(packageNames(e.target.value));
      }}
    />
  );
}

export function ExerciseEditor({
  exercises,
  onChange,
}: {
  exercises: CodingExercise[];
  onChange: (next: CodingExercise[]) => void;
}) {
  // Keyed by content: a check never carries over to edited or other code.
  const [checks, setChecks] = useState<Record<string, CheckSummary>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<Record<string, string>>({});

  function update(index: number, patch: Partial<CodingExercise>) {
    onChange(
      exercises.map((ex, i) => (i === index ? { ...ex, ...patch } : ex)),
    );
  }

  async function verify(exercise: CodingExercise) {
    const key = JSON.stringify(exercise);
    setBusy(key);
    setErr((prev) => ({ ...prev, [key]: "" }));
    try {
      const res: CheckSummary = await api("exercise-check", {
        exercise,
      });
      setChecks((prev) => ({ ...prev, [key]: res }));
    } catch (e) {
      setErr((prev) => ({
        ...prev,
        [key]: e instanceof Error ? e.message : "Could not verify exercise.",
      }));
    } finally {
      setBusy(null);
    }
  }

  return (
    <section className="exercises" aria-label="Interactive coding exercises">
      <h2>Interactive coding</h2>
      <p>
        Python exercises students run in their browser (Pyodide) in the
        Streamlit app. Fill practice with AI writes one for you, or add your
        own.
      </p>
      {exercises.map((ex, i) => {
        const key = JSON.stringify(ex);
        const res = checks[key];
        return (
          <details key={i} open className="exercise-card">
            <summary>
              Exercise {i + 1}: {ex.title || "Untitled coding exercise"}
            </summary>
            <label>
              Exercise title
              <input
                maxLength={160}
                placeholder="Implement distance calculation"
                value={ex.title}
                onChange={(e) => update(i, { title: e.target.value })}
              />
            </label>
            <label>
              Instructions for students
              <textarea
                rows={3}
                maxLength={2000}
                placeholder="Write a function distance(speed, time) that returns distance in metres."
                value={ex.prompt}
                onChange={(e) => update(i, { prompt: e.target.value })}
              />
            </label>
            <label>
              Extra Python packages (optional, comma-separated)
              <PackagesInput
                packages={ex.packages}
                onChange={(packages) => update(i, { packages })}
              />
            </label>
            <label>
              Starter code (what students see first)
              <textarea
                rows={4}
                style={{ fontFamily: "monospace" }}
                value={ex.starter}
                onChange={(e) => update(i, { starter: e.target.value })}
              />
            </label>
            <label>
              Reference solution (must pass all tests)
              <textarea
                rows={4}
                style={{ fontFamily: "monospace" }}
                value={ex.solution}
                onChange={(e) => update(i, { solution: e.target.value })}
              />
            </label>
            <label>
              Automated tests (define at least one def test_...(): function)
              <textarea
                rows={4}
                style={{ fontFamily: "monospace" }}
                value={ex.tests}
                onChange={(e) => update(i, { tests: e.target.value })}
              />
            </label>
            <div className="tools">
              <button
                type="button"
                disabled={busy !== null}
                onClick={() => void verify(ex)}
              >
                {busy === key ? "Verifying…" : "Verify exercise"}
              </button>
              <button
                type="button"
                onClick={() => {
                  onChange(exercises.filter((_, j) => j !== i));
                }}
              >
                Remove exercise
              </button>
            </div>
            {!res && !err[key] && ex.solution.trim() && (
              <p>
                Not verified. Read the code first: verifying runs it on this
                computer.
              </p>
            )}
            {err[key] && <p className="bad">{err[key]}</p>}
            {res &&
              (res.ok ? (
                <p role="status">
                  ✓ Verified: solution passes {res.solution?.score}/
                  {res.solution?.total} tests and starter fails as expected.
                </p>
              ) : (
                <div role="alert" className="bad">
                  {res.problems.map((p, k) => (
                    <p key={k}>{p}</p>
                  ))}
                </div>
              ))}
          </details>
        );
      })}
      <button
        type="button"
        disabled={exercises.length >= 6}
        onClick={() =>
          onChange([...exercises, blankExercise(exercises.length + 1)])
        }
      >
        ＋ Add coding exercise
      </button>
    </section>
  );
}

export function ExercisePreview({
  exercises,
}: {
  exercises?: CodingExercise[];
}) {
  if (!exercises?.length) return null;
  return (
    <section aria-label="Coding exercises preview">
      <h3>Interactive Python coding</h3>
      {exercises.map((ex, i) => (
        <div key={i}>
          <strong>{ex.title || `Exercise ${i + 1}`}</strong>
          <p>{ex.prompt}</p>
          <pre>
            <code>{ex.starter}</code>
          </pre>
        </div>
      ))}
      <small>
        Students edit and run Python live in their browser (Pyodide) in the
        Streamlit app.
      </small>
    </section>
  );
}
