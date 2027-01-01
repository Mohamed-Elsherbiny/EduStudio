"""Animated courses: the course factory for teachers who do not use a terminal.

A reviewed plan becomes a course folder in the library. Creating that folder is local: it copies the
converted files and writes the plan as the author's brief. Everything that calls Copilot or renders is one
``factory_run`` job, reviewed first and approved by its digest. The job runs detached, so it survives a
closed browser or Studio, and progress is read from the factory's own state.
"""

import json
import re
import secrets
import shutil
import socket
import stat
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from threading import Lock

from course_kit import orchestration
from course_kit.content_schema import STRATEGIES, STRATEGY_SPECS
from course_kit.factory import ingest
from course_kit.factory.commands import scaffold, slugify
from course_kit.factory.pipeline import EXERCISE_MODES, OUTLINE_FILE, STRATEGY_AUTO, duration
from course_kit.orchestration import factory_runs
from course_kit.orchestration.jobs import read_json, read_log, write_json
from course_kit.studio import learner
from course_kit.studio.planner import course_language

ACTIONS = frozenset("full-" + name for name in "list create status review run stop open close delete".split())
RECORD = Path("build") / "studio" / "plan.json"
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
MAX_LOG = 12000
HELP = {
    "git": "Git (git-scm.com)",
    "uv": "uv (docs.astral.sh/uv)",
    "copilot": "the GitHub Copilot CLI, then run copilot login once",
    "latex": "LaTeX (MacTeX, TeX Live or MiKTeX)",
    "dvisvgm": "dvisvgm (included in full LaTeX installations)",
}
PHASES = {
    "outline": "Planning the course from your material",
    "spec": "Designing the section",
    "chapter": "Writing the lesson, animation and activity",
    "media": "Recording the narration and making the video",
    "review": "Checking the video frames",
    "wrapup": "Finishing the section",
    "revise": "Applying your changes",
    "final": "Making the 1080p videos",
}
NOTICE = (
    "Your files and this course are sent to GitHub Copilot and use your Copilot allowance. Copilot can edit files "
    "and run programs with your user account. It is told to stay in the course folder, but this is not a sandbox."
)


def brief(plan, files, options, own=""):
    """The approved plan in the form the factory reads first and follows over its own inferences."""
    where = {f["path"]: f["markdown"] or f["path"] for f in files}

    def source(ref):
        path = next((p for p in sorted(where, key=len, reverse=True) if ref == p or ref.startswith(p + "#")), "")
        return f"`{where[path]}{ref[len(path) :]}`" if path else ""

    lines = [
        f"# {plan['title']}",
        "",
        "The author reviewed and approved the plan below. Follow it: keep its title, its parts, and its chapters "
        "with their order, titles and objectives, even when a general rule suggests another number of chapters.",
        "",
        f"Audience: {options['audience'].strip() or 'not specified; infer it from the material'}",
    ]
    if options["notes"].strip():
        lines += ["", "## Wishes", "", options["notes"].strip()]
    lines += ["", "## Approved plan"]
    for n, part in enumerate(plan["parts"], 1):
        lines += ["", f"### Part {n}: {part['title']}", "", *([part["summary"], ""] if part["summary"] else [])]
        for i, chapter in enumerate(part["chapters"], 1):
            lines.append(f"{i}. **{chapter['title']}**")
            for label, key in (("Objective", "objective"), ("Key idea", "key_idea"), ("Example", "example")):
                lines += [f"   - {label}: {chapter[key]}"] if chapter[key] else []
            sources = [s for s in map(source, chapter["sources"]) if s]
            lines += [f"   - Sources: {', '.join(sources)}"] if sources else []
    if plan["open_questions"]:
        lines += ["", "## Assumptions shown to the author", "", *(f"- {q}" for q in plan["open_questions"])]
    if own.strip():
        lines += ["", "## The author's own brief", "", own.strip()]
    return "\n".join(lines) + "\n"


def _outline(root, record):
    """Sections and chapters from the factory's outline, or from the approved plan until it exists."""
    try:
        outline = json.loads((root / OUTLINE_FILE).read_text(encoding="utf-8"))
        parts = [
            dict(
                id=part["id"],
                title=str(part["title"]),
                chapters=[
                    dict(id=c["id"], title=str(c["title"]), objective=str(c.get("objective", "")))
                    for c in part["chapters"]
                ],
            )
            for part in outline["parts"]
        ]
        ids = [part["id"] for part in parts] + [c["id"] for part in parts for c in part["chapters"]]
        # The agent writes these IDs, and they become part of file paths.
        if parts and all(isinstance(i, str) and SAFE_ID.fullmatch(i) for i in ids):
            questions = outline.get("open_questions")
            return parts, [str(q) for q in questions] if isinstance(questions, list) else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    plan = record.get("plan") or {"parts": [], "open_questions": []}
    parts = [
        dict(
            id="",
            title=part["title"],
            chapters=[dict(id="", title=c["title"], objective=c["objective"]) for c in part["chapters"]],
        )
        for part in plan["parts"]
    ]
    return parts, plan["open_questions"]


def _writable(function, path, _):
    """Git marks its object files read-only, which stops Windows from deleting them."""
    Path(path).chmod(stat.S_IWRITE)
    function(path)


class FullCourses:
    def __init__(self, parent, planner, outputs, roots, register):
        """``register`` lists a course folder under **Tools**; ``roots`` are the folders listed there."""
        self.root = Path(parent).resolve() / "Courses"
        self.planner, self.outputs, self.roots, self.register = planner, outputs, roots, register
        self.tickets, self.pending = {}, {}
        self.started = set()  # learner apps of this Studio; another one may use the same library
        self.lock = Lock()
        for folder in self._folders():
            register(folder)

    def _folders(self):
        found = self.root.glob("*/content/course.json") if self.root.is_dir() else []
        return [p.parent.parent for p in found if SAFE_ID.fullmatch(p.parent.parent.name)]

    def _folder(self, key):
        folder = self.root / key if isinstance(key, str) and SAFE_ID.fullmatch(key) else None
        if folder is None or folder.resolve() != folder or not (folder / "content/course.json").is_file():
            raise ValueError("Course unavailable. Return to My courses.")
        return folder

    def action(self, action, data):
        if action == "full-list":
            folders = sorted(self._folders(), key=lambda f: (f / "content/course.json").stat().st_mtime, reverse=True)
            return dict(
                items=[self._card(f) for f in folders],
                strategies=[dict(id=s.id, name=s.name) for s in STRATEGY_SPECS.values()]
                + [dict(id=STRATEGY_AUTO, name="Let Copilot choose for each section")],
                missing=[HELP[tool] for tool in factory_runs.missing_tools()],
            )
        if action == "full-create":
            with self.lock:
                return self._status(self._create(data))
        folder = self._folder(data["id"])
        if action == "full-review":
            with self.lock:
                return self._review(folder, data)
        if action == "full-run":
            with self.lock:
                self._run(folder, data)
        elif action == "full-stop":
            job = orchestration.active_job(folder)
            if job:
                orchestration.cancel_job(folder, job.job_id)
        elif action == "full-open":
            self._open(folder)
        elif action == "full-close":
            learner.stop(folder)
            self.started.discard(folder)
        elif action == "full-delete":
            with self.lock:
                return self._delete(folder)
        elif action != "full-status":
            raise ValueError("Unknown action.")
        return self._status(folder)

    # ------------------------------------------------------------------ creating

    def _create(self, data):
        chosen = dict(strategy=data["strategy"], exercises=data["exercises"], model=data["model"].strip())
        if chosen["strategy"] not in (*STRATEGIES, STRATEGY_AUTO) or chosen["exercises"] not in EXERCISE_MODES:
            raise ValueError("Choose the teaching approach and exercises from the list.")
        if missing := factory_runs.missing_tools():
            raise ValueError("Install " + "; ".join(HELP[t] for t in missing) + ". Then restart Studio.")
        material, plan, files, options = self.planner.reviewed(data["plan_id"], data["plan"])
        texts = [plan["title"], *(t for p in plan["parts"] for c in p["chapters"] for t in (c["title"], c["key_idea"]))]
        language = course_language(options["language"], " ".join(texts))
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        stem = slugify(plan["title"])[:50].strip("-")
        name = stem if not (self.root / stem).exists() else f"{stem}-{secrets.token_hex(3)}"
        with tempfile.TemporaryDirectory(dir=self.root, prefix=".new-", ignore_cleanup_errors=True) as work:
            # Same depth as the final folder, because the course refers to a source checkout by relative path.
            root = Path(work)
            scaffold(root, plan["title"], language, log=lambda *_: None, strategy=chosen["strategy"])
            shutil.copytree(material / "sources", root / "sources", dirs_exist_ok=True)
            raw = root / "sources" / "raw"
            raw.mkdir(exist_ok=True)
            own = ingest.find_brief(raw)
            text = brief(plan, files, options, own.read_text(encoding="utf-8", errors="replace") if own else "")
            if own:
                own.unlink()
            (raw / "brief.md").write_text(text, encoding="utf-8")
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True, capture_output=True)
            write_json(root / RECORD, dict(plan=plan, options=chosen))
            root.rename(self.root / name)
        folder = self.root / name
        self.planner.link(data["plan_id"], "full:" + name)
        self.register(folder)
        return folder

    def _delete(self, folder):
        if orchestration.active_job(folder):
            raise ValueError("Stop the work on this course before deleting it.")
        learner.stop(folder)
        self.started.discard(folder)
        started = bool(self._jobs(folder))
        for key in [k for k, root in self.roots.items() if root == folder]:
            del self.roots[key]
        shutil.rmtree(folder, onexc=_writable)
        if not started:
            return dict(plan=self.planner.release("full:" + folder.name))
        self.planner.forget("full:" + folder.name)
        return dict(plan="")

    # ------------------------------------------------------------------ jobs

    def _jobs(self, folder):
        """Factory jobs, newest first. Job names only tell seconds apart, so the approved plan's time decides."""
        jobs = [j for j in orchestration.list_jobs(folder) if j.steps and j.steps[0].step_id == factory_runs.STEP_ID]
        return sorted(jobs, key=lambda j: (j.folder / "plan.json").stat().st_mtime_ns, reverse=True)

    def _continue(self, folder, state):
        """The interrupted request again, without repeating or exceeding what the teacher approved."""
        jobs = self._jobs(folder)
        if not jobs or jobs[0].active or jobs[0].status == "succeeded":
            raise ValueError("There is nothing to continue.")
        last = dict(orchestration.job_plan(folder, jobs[0].job_id).steps[0].arguments)
        before = last.get("progress", 0)
        if last["action"] == "revise" and state["revisions"] > before:
            # The changes are written. Only the videos that depend on them are missing.
            return dict(action="build", limit=0)
        if last["action"] == "build" and last.get("limit") is not None:
            last["limit"] = max(0, last["limit"] - (_built(state) - before))
        return {k: v for k, v in last.items() if k not in ("inputs", "progress")}

    def _review(self, folder, data):
        self.pending.pop(folder, None)
        state, action = factory_runs.factory_state(folder), data["action"]
        options = _record(folder).get("options", {})
        if action == "continue":
            arguments = self._continue(folder, state)
        elif action == "start":
            arguments = dict(action="new", **{k: v for k, v in options.items() if v})
        elif action == "revise":
            arguments = dict(action="revise", feedback=data.get("feedback", ""))
        elif action in ("next", "build", "final"):
            extra = dict(next=dict(limit=1), build={}, final=dict(quality="final"))[action]
            arguments = dict(action="build", **extra)
        else:
            raise ValueError("Unknown action.")
        arguments["progress"] = state["revisions"] if arguments["action"] == "revise" else _built(state)
        try:
            plan = factory_runs.plan(folder, arguments)
        except orchestration.PlanError as exc:
            raise ValueError(str(exc).removeprefix(factory_runs.OPERATION + ": ")) from None
        self.pending[folder] = plan
        return dict(
            digest=plan.digest,
            title=plan.title,
            approvals=[orchestration.APPROVALS[key] for key in plan.approvals],
            notice=NOTICE,
            estimate=self._estimate(folder, arguments, state),
        )

    def _estimate(self, folder, arguments, state):
        """What finished chapters took on this computer. There is no figure before the first one."""
        if arguments["action"] == "new":
            return (
                "Copilot works in about four steps, usually 2 to 10 minutes each. The first time, video and voice "
                "tools are downloaded too, which can take several GB."
            )
        built = _built(state)
        chapter = [e for s, e in state["steps"].items() if s.split(":")[0] in ("chapter", "media", "review")]
        if not built or arguments["action"] == "revise" or arguments.get("quality") == "final":
            return ""
        parts, _ = _outline(folder, {})
        left = sum(len(p["chapters"]) for p in parts) - built
        count = min(left, arguments.get("limit", left))
        seconds = sum(e.get("wall_seconds", e.get("seconds", 0)) for e in chapter) / built
        requests = sum(e.get("premium_requests", 0) for e in chapter) / built
        if not count or not seconds:
            return ""
        cost = f" and {requests * count:.0f} premium requests" if requests else ""
        return (
            f"{count} {'chapter' if count == 1 else 'chapters'}: about {duration(seconds * count)}{cost}, "
            f"judging by the {built} already built."
        )

    def _run(self, folder, data):
        plan = self.pending.get(folder)
        if plan is None or data["digest"] != plan.digest:
            raise ValueError("Review the request again before starting it.")
        self.pending.pop(folder)
        try:
            orchestration.submit_job(folder, plan, approve=plan.digest)
        except orchestration.ApprovalError:
            raise ValueError("The course changed. Review the request again.") from None
        except orchestration.JobError:
            raise ValueError("Other work is running on this course. Wait for it or stop it first.") from None
        # The course has its own copy of the material now.
        self.planner.forget("full:" + folder.name)

    # ------------------------------------------------------------------ status

    def _card(self, folder):
        try:
            info = self._status(folder)
        except (OSError, ValueError, KeyError, TypeError):  # one damaged course must not hide the others
            info = dict(id=folder.name, title=folder.name, status="stopped", ready=0, total=0)
        return {key: info[key] for key in ("id", "title", "status", "ready", "total")}

    def _status(self, folder):
        # A worker can finish between reads. Observe activity first so an idle result
        # uses the final job and factory state, never a stale running snapshot.
        active = orchestration.active_job(folder)
        state, record = factory_runs.factory_state(folder), _record(folder)
        jobs = self._jobs(folder)
        job = jobs[0] if jobs else None
        steps = state["steps"]
        running = [(e.get("updated", ""), s) for s, e in steps.items() if e["status"] == "running"] if active else []
        current = max(running)[1] if running else ""
        try:
            course = read_json(folder / "content/course.json")
        except ValueError:  # the agent is editing it
            course = dict(title=folder.name)
        parts, questions = _outline(folder, record)
        for part in parts:
            for chapter in part["chapters"]:
                chapter.update(self._chapter(folder, part["id"], chapter["id"], steps, current, bool(active)))
        chapters = [c for p in parts for c in p["chapters"]]
        ready = sum(c["status"] == "ready" for c in chapters)
        finished = ready == len(chapters) and all(_done(steps, f"wrapup:{p['id']}") for p in parts)
        if active:
            status = "running"
        elif not job:
            status = "new"
        elif job.status != "succeeded":
            status = "stopped"
        else:
            status = "complete" if finished else "review"
        app = learner.status(folder)
        log = read_log(folder, job.job_id, factory_runs.STEP_ID)[0][-MAX_LOG:] if job else ""
        if status == "stopped":
            failed = [e["error"] for e in steps.values() if e["status"] == "failed" and e.get("error")]
            log += "".join(f"\nWhat failed:\n{error[-3000:]}\n" for error in failed)
        return dict(
            id=folder.name,
            title=course["title"],
            language=course.get("language", "en"),
            folder=str(folder),
            status=status,
            parts=parts,
            questions=questions,
            ready=ready,
            total=len(chapters),
            final=bool(chapters) and all(c["quality"] == "final" for c in chapters),
            preview=bool(state["config"].get("preview_done")),
            phase=_phase(active, current, parts, steps),
            seconds=_age(active.started or active.created) if active else 0,
            reason=_explain(job) if status == "stopped" else "",
            log=log,
            requests=round(sum(e.get("premium_requests", 0) for e in steps.values()), 1),
            url=app["url"] if app else "",
        )

    def _chapter(self, folder, part, chapter, steps, current, active):
        written, filmed = (_done(steps, f"{kind}:{part}:{chapter}") for kind in ("chapter", "media"))
        status = "ready" if filmed else "written" if written else "waiting"
        if current.split(":")[1:3] == [part, chapter] and chapter:
            status = "working"
        elif not active and any(
            steps.get(f"{kind}:{part}:{chapter}", {}).get("status") == "failed"
            for kind in ("chapter", "media", "review")
        ):
            status = "failed"
        video = folder / "assets" / "video" / part / f"{chapter}.mp4"
        captions = folder / "assets" / "captions" / part / f"{chapter}.vtt"
        files, quality = {}, ""
        if chapter and filmed and video.is_file() and captions.is_file():
            # A re-made video keeps its path, so the address also depends on the file.
            ticket = self.tickets.setdefault((video, video.stat().st_mtime_ns), secrets.token_urlsafe())
            for name, path, mime in (("video.mp4", video, "video/mp4"), ("captions.vtt", captions, "text/vtt")):
                files[name] = f"/download/{ticket}/{name}"
                self.outputs[files[name]] = (path, mime)
            try:
                timing = json.loads(captions.with_name(f"{chapter}_timing.json").read_text(encoding="utf-8"))
                quality = str(timing.get("quality", ""))
            except (OSError, ValueError, AttributeError):
                pass
        return dict(status=status, files=files, quality=quality)

    def _open(self, folder):
        if not factory_runs.factory_state(folder)["config"].get("preview_done"):
            raise ValueError("Build the first chapter before opening the course.")
        info = learner.start(folder)
        self.started.add(folder)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and learner.status(folder):
            try:
                socket.create_connection(("localhost", info["port"]), timeout=1).close()
                return
            except OSError:
                time.sleep(0.2)
        learner.stop(folder)
        raise ValueError("The course could not be opened. Open Tools and run validate on it.")

    def close(self):
        for folder in self.started:
            learner.stop(folder)


def _record(folder):
    path = folder / RECORD
    return read_json(path) if path.is_file() else {}


def _done(steps, step):
    return steps.get(step, {}).get("status") == "done"


def _built(state):
    return sum(s.startswith("chapter:") and e["status"] == "done" for s, e in state["steps"].items())


def _age(stamp):
    return max(0, int((datetime.now() - datetime.fromisoformat(stamp)).total_seconds()))


def _phase(active, current, parts, steps):
    if not active:
        return ""
    if not current:
        ready = _done(steps, "environment")
        return "Preparing the next step" if ready else "Installing the course tools. The first time is the slowest"
    kind, _, rest = current.partition(":")
    titles = {p["id"]: p["title"] for p in parts} | {
        f"{p['id']}:{c['id']}": c["title"] for p in parts for c in p["chapters"]
    }
    subject = titles.get(":".join(rest.split(":")[:2]), "")
    return PHASES.get(kind, "Working") + (f": {subject}" if subject else "")


def _explain(job):
    if job.status == "cancelled":
        return "Stopped. Finished steps were kept."
    if job.status == "interrupted":
        return "The work stopped when the computer restarted or shut down. Finished steps were kept."
    message = job.steps[0].message or job.error
    if "copilot login" in message:
        return "Copilot is not signed in. Open a terminal, run copilot login, then continue."
    lines = [line.strip() for line in message.splitlines() if line.strip()]
    if not lines:
        return "The work stopped. Open the details below, then continue."
    # A traceback's last line says what went wrong. The details show the rest.
    return " ".join([lines[0], lines[-1]] if len(lines) > 1 else lines)[:600]
