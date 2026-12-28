"""Suggest a course plan from the teacher's own files, before any lesson is written.

Files are copied to a private folder and converted on this computer. Nothing is sent until the
teacher approves that exact set of files. Copilot then runs with read-only tools in that folder and
only replies with a plan, which is checked here and stays editable until a course is created from it.
"""

import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from importlib import resources
from pathlib import Path
from string import Template
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from course_kit.factory import ingest
from course_kit.factory.agent import TASK
from course_kit.orchestration import _proc

ACTIONS = frozenset(
    "material-" + name
    for name in ("list", "new", "file", "remove", "read", "status", "plan", "cancel", "edit", "create", "discard")
)
TYPES = (
    ingest.MARKITDOWN
    | ingest.OFFICE_COM
    | ingest.NOTEBOOKS
    | set(ingest.TABLES)
    | ingest.TEXT
    | set(ingest.CODE)
    | ingest.IMAGES
    | ingest.ARCHIVES
)
MAX_FILE = 200 * 1024**2
MAX_TOTAL = 1024**3
MAX_FILES = 60
MAX_LESSONS = 100
TIMEOUT_S = 1800
LENGTHS = {
    "short": "Plan three to five lessons in one or two sections. Keep only the central ideas.",
    "medium": "Plan six to twelve lessons in two to four sections.",
    "full": "Cover the material completely, with at most forty lessons.",
}
LANGUAGES = {"source": "the main language of the source material", "en": "English", "fr": "French"}


def _clip(size):
    def clip(value):
        if not isinstance(value, str):
            return value
        value = re.sub(r"\s+", " ", value).strip()
        return value if len(value) <= size else value[: size - 1].rsplit(" ", 1)[0] + "…"

    return BeforeValidator(clip)


class Chapter(BaseModel):
    title: Annotated[str, _clip(300)]
    objective: Annotated[str, _clip(300)] = ""
    key_idea: Annotated[str, _clip(300)] = ""
    example: Annotated[str, _clip(300)] = ""
    sources: list[str] = Field(default=[], max_length=50)


class Part(BaseModel):
    title: Annotated[str, _clip(100)]
    summary: Annotated[str, _clip(600)] = ""
    chapters: list[Chapter] = Field(max_length=MAX_LESSONS)


class Plan(BaseModel):
    title: Annotated[str, _clip(160)]
    parts: list[Part] = Field(max_length=MAX_LESSONS)
    open_questions: list[Annotated[str, _clip(400)]] = Field(default=[], max_length=50)


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audience: str = Field("", max_length=300)
    notes: str = Field("", max_length=4000)
    length: str = "medium"
    language: str = "source"


def check_plan(value, files, complete=True):
    """A plan with known sources only. ``complete`` also requires titles and at least one lesson."""
    try:
        plan = Plan.model_validate(value)
    except ValidationError as exc:
        raise ValueError("The plan is incomplete.") from exc
    known = {}
    for f in files:
        for key in (f["path"], "sources/raw/" + f["path"], f["markdown"], *f["images"]):
            if key:
                known[key] = f["path"]
    longest = sorted(known, key=len, reverse=True)
    for part in plan.parts:
        for chapter in part.chapters:
            found = []
            for ref in chapter.sources:
                key = next((k for k in longest if ref == k or ref.startswith(k + "#")), None)
                if key:
                    section = ref[len(key) + 1 :]
                    found.append(known[key] + (f"#{section[:200]}" if section not in ("", known[key]) else ""))
            chapter.sources = list(dict.fromkeys(found))
    lessons = [c for p in plan.parts for c in p.chapters]
    if len(lessons) > MAX_LESSONS:
        raise ValueError(f"Keep the plan within {MAX_LESSONS} lessons.")
    if complete:
        plan.parts = [p for p in plan.parts if p.chapters]
        if not lessons or not all(x.title for x in (plan, *plan.parts, *lessons)):
            raise ValueError("Give the course, every section and every lesson a title.")
    return plan.model_dump()


def find_plan(reply):
    """The plan object in a reply. Models may write a sentence or a code fence around it."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", reply):
        try:
            value, _ = decoder.raw_decode(reply, match.start())
        except ValueError:
            continue
        if "parts" in value:
            return value
    raise ValueError("No plan in the reply.")


def to_course(plan):
    """A My courses project with the plan filled in. Practice questions are left to write."""
    lessons = []
    for part in plan["parts"]:
        for i, c in enumerate(part["chapters"]):
            lessons.append(
                dict(
                    title=c["title"],
                    chapter="" if i else part["title"],
                    goal=c["objective"],
                    scenes=[s for s in (c["key_idea"], c["example"]) if s] or [""],
                    question="",
                    answer="",
                    alternative="",
                    feedback="",
                )
            )
    return dict(title=plan["title"], lessons=lessons)


def copilot_ready():
    return bool(shutil.which("copilot"))


def copilot_command(folder):
    """Read-only: uploaded files may contain instructions, so no shell, writes, network or MCP tools."""
    return [
        shutil.which("copilot") or "copilot",
        "-p",
        TASK.format(rel="plan/prompt.md"),
        "--silent",
        "--no-color",
        "--no-ask-user",
        "--no-auto-update",
        "--no-custom-instructions",
        "--disable-builtin-mcps",
        "--disallow-temp-dir",
        "--available-tools=view,grep,glob",
        "--allow-tool=read",
        "--deny-tool=write",
        "--deny-tool=shell",
        "--usage-output-file",
        str(folder / "plan" / "usage.json"),
    ]


class Planner:
    def __init__(self, parent):
        self.root = parent / "Studio" / "material"
        self.lock = threading.RLock()
        self.running = {}  # plan id -> process
        self.stopped = set()

    # ------------------------------------------------------------------ storage

    def _folder(self, key):
        folder = self.root / key if isinstance(key, str) and re.fullmatch(r"[a-f0-9]{32}", key) else None
        if folder is None or not (folder / "state.json").is_file():
            raise ValueError("This material is no longer available. Return to My courses.")
        return folder

    def _load(self, folder):
        return json.loads((folder / "state.json").read_text(encoding="utf-8"))

    def _save(self, folder, state):
        temporary = folder / "state.tmp"
        temporary.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, folder / "state.json")

    def _files(self, folder):
        index = folder / "sources" / "index.json"
        return json.loads(index.read_text(encoding="utf-8"))["files"] if index.is_file() else []

    def _names(self, folder):
        return sorted(p.name for p in (folder / "materials").iterdir())

    def _describe(self, folder):
        state = self._load(folder)
        status = state["status"]
        if status == "running" and folder.name not in self.running:
            status = "interrupted"
        files = self._files(folder) if state["digest"] else []
        return dict(
            id=folder.name,
            status=status,
            message=state["message"],
            seconds=int(time.time() - state["started"]) if status == "running" else 0,
            names=self._names(folder),
            files=[
                dict(name=f["path"], kind=f["kind"], chars=f["chars"], images=len(f["images"]), note=f["note"])
                for f in files
            ],
            readable=any(f["chars"] or f["images"] for f in files),
            digest=state["digest"],
            options=state["options"],
            plan=state["plan"],
            course=state["course"],
            copilot=copilot_ready(),
        )

    # ------------------------------------------------------------------ requests

    def action(self, action, data):
        if action == "material-list":
            return self._list()
        if action == "material-new":
            folder = self.root / secrets.token_hex(16)
            (folder / "materials").mkdir(mode=0o700, parents=True)
            self._save(
                folder,
                dict(
                    created=time.time(),
                    started=0,
                    status="files",
                    message="",
                    digest="",
                    options=Options().model_dump(),
                    plan=None,
                    course="",
                ),
            )
            return self._describe(folder)
        folder = self._folder(data["id"])
        if action == "material-status":
            return self._describe(folder)
        if action == "material-cancel":
            return self._cancel(folder)
        with self.lock:
            if folder.name in self.running:
                raise ValueError("Copilot is still working on this plan. Wait or cancel it first.")
            state = self._load(folder)
            if action == "material-discard":
                shutil.rmtree(folder)
                return {}
            if state["course"]:
                raise ValueError("A course was already created from this plan. Open it in My courses.")
            if action == "material-remove":
                if data["name"] not in self._names(folder):
                    raise ValueError("This file was already removed.")
                (folder / "materials" / data["name"]).unlink()
                # Rebuild the converted copies so a removed file is never readable by the agent.
                shutil.rmtree(folder / "sources", ignore_errors=True)
                self._save(folder, {**state, "digest": ""})
            elif action == "material-read":
                self._read(folder, state)
            elif action == "material-plan":
                self._start(folder, state, data)
            elif action == "material-edit":
                self._save(folder, {**state, "plan": check_plan(data["plan"], self._files(folder), complete=False)})
            else:
                raise ValueError("Unknown action.")
            return self._describe(folder)

    def upload(self, key, name, content):
        name = re.sub(r'[\x00-\x1f<>:"|?*]', "_", re.split(r"[\\/]", name)[-1]).strip(" .")
        path = Path(name)
        if not name or name.startswith("~$") or path.suffix.lower() not in TYPES:
            raise ValueError(f"{name or 'This file'}: use slides, documents, notebooks, data, code, images or a ZIP.")
        if not content:
            raise ValueError(f"{name} is empty.")
        with self.lock:
            folder = self._folder(key)
            state = self._load(folder)
            if folder.name in self.running or state["course"]:
                raise ValueError("This plan can no longer take new files.")
            existing = list((folder / "materials").iterdir())
            if len(existing) >= MAX_FILES or sum(p.stat().st_size for p in existing) + len(content) > MAX_TOTAL:
                raise ValueError(f"Use at most {MAX_FILES} files and 1 GB in total. A ZIP counts as one file.")
            stem, taken, n = path.stem[:120], {p.name.lower() for p in existing}, 1
            name = stem + path.suffix
            while name.lower() in taken:
                n += 1
                name = f"{stem} ({n}){path.suffix}"
            (folder / "materials" / name).write_bytes(content)
            self._save(folder, {**state, "digest": ""})
        return dict(name=name)

    def course(self, key, value):
        """The course for a reviewed plan. Call ``link`` once it is stored."""
        with self.lock:
            folder = self._folder(key)
            state = self._load(folder)
            if state["course"] or folder.name in self.running:
                raise ValueError("A course was already created from this plan. Open it in My courses.")
            plan = check_plan(value, self._files(folder))
            self._save(folder, {**state, "plan": plan})
            return to_course(plan)

    def link(self, key, course):
        with self.lock:
            folder = self._folder(key)
            self._save(folder, {**self._load(folder), "course": course})

    def forget(self, course):
        """Delete the private material behind a deleted course."""
        with self.lock:
            for folder in self._folders():
                if self._load(folder)["course"] == course:
                    shutil.rmtree(folder)

    def _folders(self):
        return [p.parent for p in self.root.glob("*/state.json")] if self.root.is_dir() else []

    def _list(self):
        items = []
        for folder in self._folders():
            info, created = self._describe(folder), self._load(folder)["created"]
            if not info["course"] and (info["names"] or info["plan"]):
                title = (info["plan"] or {}).get("title") or ", ".join(info["names"][:3])
                items.append((created, dict(id=info["id"], status=info["status"], title=title)))
        return dict(items=[item for _, item in sorted(items, key=lambda x: x[0], reverse=True)])

    def _read(self, folder, state):
        records = ingest.ingest(folder / "materials", folder, log=lambda *_: None)
        digest = hashlib.sha256(json.dumps([[r.path, r.sha256, r.kind] for r in records]).encode()).hexdigest()
        self._save(folder, {**state, "digest": digest})

    # ------------------------------------------------------------------ agent

    def _start(self, folder, state, data):
        options = Options.model_validate(data["options"])
        if options.length not in LENGTHS or options.language not in LANGUAGES:
            raise ValueError("Choose a course length and language from the list.")
        if not state["digest"] or data["approval"] != state["digest"]:
            raise ValueError("The files changed. Review the list again before sending it to Copilot.")
        if not self._describe(folder)["readable"]:
            raise ValueError("None of these files could be read. Add another file.")
        if not copilot_ready():
            raise ValueError("Install the GitHub Copilot CLI and run copilot login, then try again.")
        if self.running:
            raise ValueError("Another plan is being prepared. Wait for it to finish.")
        work = folder / "plan"
        work.mkdir(exist_ok=True)
        previous = "This is the first plan."
        if state["plan"]:
            (work / "previous.json").write_text(json.dumps(state["plan"], ensure_ascii=False), encoding="utf-8")
            previous = (
                "The teacher edited an earlier plan in `plan/previous.json` and asked for another version. "
                "Keep their edits unless the teacher's notes ask for a change."
            )
        prompt = resources.files("course_kit.factory").joinpath("prompts", "library_plan.md").read_text("utf-8")
        (work / "prompt.md").write_text(
            Template(prompt).substitute(
                audience=options.audience.strip() or "not specified; infer it from the material",
                notes=options.notes.strip() or "none",
                length=LENGTHS[options.length],
                language=LANGUAGES[options.language],
                previous=previous,
            ),
            encoding="utf-8",
        )
        with (work / "reply.txt").open("wb") as out, (work / "errors.txt").open("wb") as err:
            try:
                proc = subprocess.Popen(
                    copilot_command(folder),
                    cwd=folder,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    **_proc.group_flags(),
                )
            except OSError as exc:
                raise ValueError("Copilot could not be started. Check its installation.") from exc
        self.stopped.discard(folder.name)
        self.running[folder.name] = proc
        self._save(
            folder, {**state, "status": "running", "message": "", "started": time.time(), "options": dict(options)}
        )
        threading.Thread(target=self._finish, args=(folder, proc), daemon=True).start()

    def _finish(self, folder, proc):
        status, message, plan = "failed", "", None
        try:
            code = proc.wait(timeout=TIMEOUT_S)
            reply = (folder / "plan" / "reply.txt").read_text(encoding="utf-8", errors="replace")
            errors = (folder / "plan" / "errors.txt").read_text(encoding="utf-8", errors="replace")
            if code:
                login = "No authentication information" in errors + reply
                message = (
                    "Copilot is not signed in. Run copilot login in a terminal, then try again."
                    if login
                    else "Copilot stopped before finishing. " + (errors.strip() or reply.strip())[-300:]
                )
            else:
                try:
                    plan = check_plan(find_plan(reply), self._files(folder))
                    status = "planned"
                except ValueError:
                    message = "Copilot replied without a usable plan. Try again or send fewer files."
        except subprocess.TimeoutExpired:
            _proc.kill_tree(proc.pid)
            message = "Copilot took more than 30 minutes and was stopped. Try fewer files or a shorter course."
        except OSError:
            message = "The reply could not be read from disk. Check the available space."
        with self.lock:
            self.running.pop(folder.name, None)
            if folder.name in self.stopped:
                status, message, plan = "cancelled", "", None
            state = self._load(folder)
            self._save(folder, {**state, "status": status, "message": message, "plan": plan or state["plan"]})

    def _cancel(self, folder):
        with self.lock:
            proc = self.running.get(folder.name)
            if proc:
                self.stopped.add(folder.name)
        if proc:
            _proc.kill_tree(proc.pid)
            deadline = time.monotonic() + 5
            while folder.name in self.running and time.monotonic() < deadline:
                time.sleep(0.02)
        return self._describe(folder)

    def close(self):
        for key in list(self.running):
            self._cancel(self.root / key)
