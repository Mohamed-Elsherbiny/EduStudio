import React, { useEffect, useState } from "react";
import { api } from "./api";

type Course = { id: string; name: string };
type Field = {
  name: string;
  label: string;
  kind: "flag" | "switch" | "list" | "choice" | "text";
  choices: string[];
  required: boolean;
  help: string;
  default: string;
};
type Command = {
  name: string;
  summary: string;
  terminal: string;
  fields: Field[];
};
type Values = Record<string, string | string[] | true>;
type Preview = { folder: string; argv: string[] } & (
  | { terminal: string; shell: string }
  | { terminal: ""; digest: string; approvals: string[]; notice: string }
);
type Job = { id: string; title: string; status: string; active: boolean };
type Result = Job & {
  digest: string;
  exit_code: number | null;
  message: string;
  output: string;
  truncated: boolean;
};

const problem = (e: unknown) =>
  e instanceof Error ? e.message : "The command request failed.";

export function Commands() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [course, setCourse] = useState("");
  const [catalog, setCatalog] = useState<Command[]>([]);
  const [name, setName] = useState("validate");
  const [entries, setEntries] = useState<Record<string, string | boolean>>({});
  const [review, setReview] = useState<Preview | null>(null);
  const [history, setHistory] = useState<Job[]>([]);
  const [jobId, setJobId] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const command = catalog.find((c) => c.name === name);

  useEffect(() => {
    api("job-courses")
      .then(({ courses }: { courses: Course[] }) => {
        setCourses(courses);
        setCourse(courses[0]?.id ?? "");
      })
      .catch((e) => setError(problem(e)));
  }, []);

  useEffect(() => {
    let current = true;
    api("command-catalog", { course })
      .then(({ commands }: { commands: Command[] }) => {
        if (current)
          setCatalog(commands.sort((a, b) => a.name.localeCompare(b.name)));
      })
      .catch((e) => {
        if (current) setError(problem(e));
      });
    if (course) {
      api("command-history", { course })
        .then(({ jobs }: { jobs: Job[] }) => {
          if (current) setHistory(jobs);
        })
        .catch((e) => {
          if (current) setError(problem(e));
        });
    }
    return () => {
      current = false;
    };
  }, [course]);

  useEffect(() => {
    if (!course || !jobId) return;
    let current = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const next: Result = await api("command-result", {
          course,
          job: jobId,
        });
        if (!current) return;
        setResult(next);
        setHistory((jobs) =>
          jobs.map((job) => (job.id === next.id ? next : job)),
        );
        if (next.active) timer = setTimeout(poll, 1000);
      } catch (e) {
        if (current) setError(problem(e));
      }
    }
    void poll();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [course, jobId]);

  function changeForm() {
    setReview(null);
    setError("");
    setCopied(false);
  }

  async function request(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError(problem(e));
    } finally {
      setBusy(false);
    }
  }

  function prepare() {
    if (!command) return;
    const values: Values = {};
    for (const field of command.fields) {
      const value = entries[field.name];
      if (value === true) values[field.name] = true;
      if (typeof value === "string" && value.trim()) {
        values[field.name] =
          field.kind === "list"
            ? value.split(/\r?\n/).filter((line) => line.trim())
            : value;
      }
    }
    changeForm();
    return request(async () => {
      setReview(await api("command-preview", { course, name, values }));
    });
  }

  return (
    <>
      <header>
        <nav>
          <a href="/" className="brand">
            <b>◩</b> EduStudio
          </a>
          <a href="/">My courses</a>
          <span>Local workspace</span>
        </nav>
      </header>
      <main className="commands" aria-busy={busy}>
        <h1>Course-kit tools</h1>
        <p>
          Run commands on trusted full course folders. Dashboard drafts aren’t
          course folders.
        </p>
        {!courses.length && (
          <p className="empty">
            Open Studio with <code>course-kit studio --edit --course PATH</code>
            . Repeat <code>--course</code> for more folders, or start Studio
            from a full course folder.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void prepare();
          }}
        >
          <fieldset disabled={busy}>
            <div className="command-pickers">
              <label>
                Course folder
                <select
                  aria-label="Course folder"
                  value={course}
                  onChange={(e) => {
                    changeForm();
                    setEntries({});
                    setHistory([]);
                    setJobId("");
                    setResult(null);
                    setCourse(e.target.value);
                  }}
                >
                  {!courses.length && (
                    <option value="">No registered course</option>
                  )}
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Command
                <select
                  aria-label="Command"
                  value={name}
                  onChange={(e) => {
                    changeForm();
                    setName(e.target.value);
                    setEntries({});
                  }}
                >
                  {catalog.map((c) => (
                    <option key={c.name}>{c.name}</option>
                  ))}
                </select>
              </label>
            </div>
            {command && (
              <article>
                <h2>
                  <code>course-kit {name}</code>
                </h2>
                <p>{command.summary}</p>
                {command.terminal && <p>{command.terminal}</p>}
                {command.fields.map((field) => {
                  const value = entries[field.name];
                  const text = typeof value === "string" ? value : "";
                  const change = (entry: boolean | string) => {
                    changeForm();
                    setEntries((old) => ({ ...old, [field.name]: entry }));
                  };
                  return (
                    <label
                      key={field.name}
                      className={field.kind === "flag" ? "choice" : ""}
                    >
                      {field.kind === "flag" && (
                        <input
                          type="checkbox"
                          checked={value === true}
                          onChange={(e) => change(e.target.checked)}
                        />
                      )}
                      <code>{field.label}</code>
                      {field.required && " (required)"}
                      {(field.kind === "choice" || field.kind === "switch") && (
                        <select
                          required={field.required}
                          value={text}
                          onChange={(e) => change(e.target.value)}
                        >
                          <option value="">
                            {field.default
                              ? `Default: ${field.default}`
                              : "Choose…"}
                          </option>
                          {field.choices.map((choice) => (
                            <option key={choice}>{choice}</option>
                          ))}
                        </select>
                      )}
                      {field.kind === "text" && (
                        <input
                          required={field.required}
                          value={text}
                          placeholder={field.default}
                          onChange={(e) => change(e.target.value)}
                        />
                      )}
                      {field.kind === "list" && (
                        <textarea
                          required={field.required}
                          rows={3}
                          value={text}
                          placeholder="One value per line"
                          onChange={(e) => change(e.target.value)}
                        />
                      )}
                      {field.help && (
                        <span className="field-help">{field.help}</span>
                      )}
                    </label>
                  );
                })}
                <button className="primary" disabled={!course}>
                  Review command
                </button>
              </article>
            )}
          </fieldset>
        </form>
        {review && (
          <article className="command-result" aria-label="Command review">
            <h2>Command review</h2>
            <p>
              Working folder: <code>{review.folder}</code>
            </p>
            <pre>
              {review.argv
                .map((arg) => (/\s|["']/.test(arg) ? JSON.stringify(arg) : arg))
                .join(" ")}
            </pre>
            {"shell" in review ? (
              <>
                <p>{review.terminal}</p>
                <label>
                  Terminal command
                  <textarea readOnly rows={3} value={review.shell} />
                </label>
                <button
                  onClick={() =>
                    request(async () => {
                      await navigator.clipboard.writeText(review.shell);
                      setCopied(true);
                    })
                  }
                >
                  {copied ? "Copied" : "Copy terminal command"}
                </button>
              </>
            ) : (
              <>
                {review.notice && <p>{review.notice}</p>}
                {review.approvals.length > 0 && (
                  <ul>
                    {review.approvals.map((approval) => (
                      <li key={approval}>{approval}</li>
                    ))}
                  </ul>
                )}
                <p>
                  Arguments and output are saved in the local job log. Don’t
                  enter passwords or tokens.
                </p>
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() =>
                    request(async () => {
                      setReview(null);
                      const job: Job = await api("command-run", {
                        course,
                        digest: review.digest,
                      });
                      setHistory((jobs) => [job, ...jobs]);
                      setResult(null);
                      setJobId(job.id);
                    })
                  }
                >
                  Approve and run
                </button>
              </>
            )}
          </article>
        )}
        {history.length > 0 && (
          <article className="command-result">
            <h2>Command history</h2>
            <label>
              Job
              <select
                aria-label="Job"
                value={jobId}
                onChange={(e) => {
                  setResult(null);
                  setJobId(e.target.value);
                }}
              >
                <option value="">Choose a job</option>
                {history.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.title} · {job.status} · {job.id}
                  </option>
                ))}
              </select>
            </label>
            {result && (
              <>
                <p role="status">
                  {result.status}
                  {result.exit_code != null && ` · exit ${result.exit_code}`}
                </p>
                {result.message && <p>{result.message}</p>}
                {result.truncated && (
                  <p>
                    Showing the last 64 KiB. Use <code>jobs log</code> for the
                    full output.
                  </p>
                )}
                {result.output && (
                  <pre aria-label="Command output">{result.output}</pre>
                )}
                <details>
                  <summary>Job ID and approval digest</summary>
                  <code>{result.id}</code>
                  <pre>{result.digest}</pre>
                </details>
              </>
            )}
          </article>
        )}
      </main>
    </>
  );
}
