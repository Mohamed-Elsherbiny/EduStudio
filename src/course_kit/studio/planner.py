"""Suggest a course plan from the teacher's own files, then write its lessons.

Files are copied to a private folder and converted on this computer. Nothing is sent until the
teacher approves that exact set of files. The chosen model (see ``writers``) can only read and reply.
Its replies are checked here and stay editable until a course is created from them.
"""

import hashlib
import json
import os
import re
import secrets
import shutil
import threading
import time
from importlib import resources
from pathlib import Path
from string import Template
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from course_kit import lesson_builder
from course_kit.factory import ingest
from course_kit.studio import writers
from course_kit.studio.checks import doubts

ACTIONS = frozenset(
    "material-" + name for name in "list new file remove read status plan write cancel edit create discard".split()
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
    provider: str = "copilot"
    model: str = Field("", max_length=200)
    endpoint: str = Field("", max_length=300)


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


def find_plan(reply, field="parts"):
    """The JSON object with ``field`` in a reply. Models may write a sentence or a code fence around it."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", reply):
        try:
            value, _ = decoder.raw_decode(reply, match.start())
        except ValueError:
            continue
        if field in value:
            return value
    raise ValueError("No plan in the reply.")


def to_course(plan, written):
    """A My courses project. Lessons without written text start from the plan's idea and example."""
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
                | written.get(lesson_key(c), {})
            )
    return dict(title=plan["title"], lessons=lessons)


def _object(**properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def _list(items, low, high):
    return dict(type="array", items=items, minItems=low, maxItems=high)


_TEXT = {"type": "string"}
PLAN_SCHEMA = _object(
    title=_TEXT,
    parts=_list(
        _object(
            title=_TEXT,
            summary=_TEXT,
            chapters=_list(
                _object(title=_TEXT, objective=_TEXT, key_idea=_TEXT, example=_TEXT, sources=_list(_TEXT, 1, 4)), 1, 12
            ),
        ),
        1,
        8,
    ),
    open_questions=_list(_TEXT, 0, 5),
)
LESSON_SCHEMA = _object(scenes=_list(_TEXT, 4, 8), question=_TEXT, answer=_TEXT, alternative=_TEXT, feedback=_TEXT)


def check_lesson(value):
    """The written half of a My courses lesson: scenes of at most 300 characters and one question."""
    if not isinstance(value, dict) or not isinstance(value.get("scenes"), list):
        raise ValueError("The lesson is incomplete.")
    scenes = []
    for scene in value["scenes"]:
        scene = re.sub(r"\s+", " ", scene).strip() if isinstance(scene, str) else ""
        while len(scene) > 300:  # split at a sentence instead of cutting narration short
            cut = max(scene.rfind(mark, 0, 300) for mark in (". ", "? ", "! "))
            cut = cut + 1 if cut > 60 else scene.rfind(" ", 0, 300)
            cut = cut if cut > 0 else 300
            scenes.append(scene[:cut].strip())
            scene = scene[cut:].strip()
        if scene:
            scenes.append(scene)
    lesson = dict(scenes=scenes)
    for key in ("question", "answer", "alternative", "feedback"):
        text = value.get(key)
        lesson[key] = re.sub(r"\s+", " ", text).strip() if isinstance(text, str) else ""
        if not 0 < len(lesson[key]) <= 300:
            raise ValueError("The lesson is incomplete.")
    if not 2 <= len(scenes) <= 12 or lesson["answer"].casefold() == lesson["alternative"].casefold():
        raise ValueError("The lesson is incomplete.")
    return lesson


def lesson_key(chapter):
    """Written text belongs to one version of a planned lesson. Editing the plan retires it."""
    return hashlib.sha256(json.dumps(chapter, sort_keys=True).encode()).hexdigest()[:24]


HEADING = re.compile(r"^(#{1,6} .+|<!-- Slide number.*)$", re.M)


def condense(text, limit):
    """Shorten converted material by keeping the start of every section, not only the first pages."""
    if len(text) <= limit:
        return text
    starts = [0, *(m.start() for m in HEADING.finditer(text) if m.start())]
    sections = [text[a:b].strip() for a, b in zip(starts, [*starts[1:], len(text)], strict=True)]
    keep = max(1, min(len(sections), limit // 200))
    sections = [sections[i * len(sections) // keep] for i in range(keep)]
    each = limit // keep
    return "\n".join(x if len(x) < each else x[: each - 2] + "…" for x in sections)


def passage(text, section):
    """The named section with its subsections, or the whole text when the heading is unknown."""
    headings = list(HEADING.finditer(text))
    wanted = section.strip(" #").casefold()
    for i, match in enumerate(headings):
        if wanted and match[0].strip(" #").casefold() == wanted:
            level = len(match[0]) - len(match[0].lstrip("#"))
            end = next(
                (m.start() for m in headings[i + 1 :] if 0 < len(m[0]) - len(m[0].lstrip("#")) <= level), len(text)
            )
            return text[match.start() : end]
    return text


def excerpts(folder, wanted, budget):
    """Prompt text for a model without file access, and how much of the material it covers."""
    texts = [
        (f["markdown"], passage((folder / f["markdown"]).read_text(encoding="utf-8"), section)) for f, section in wanted
    ]
    total, used, blocks = sum(len(t) for _, t in texts), 0, {}
    # Short files fit whole. What they leave is shared by the longer ones.
    for n, (name, text) in enumerate(sorted(texts, key=lambda x: len(x[1]))):
        part = condense(text, max(200, (budget - used) // (len(texts) - n)))
        used += len(part)
        blocks[f"{name}\0{n}"] = f"===== FILE {name} =====\n{part}"
    return "\n\n".join(blocks[k] for k in sorted(blocks)), dict(used=used, total=total)


class Planner:
    def __init__(self, parent):
        self.root = parent / "Studio" / "material"
        self.lock = threading.RLock()
        self.running = {}  # plan id -> the writer at work
        self.current = {}  # plan id -> key of the lesson being written
        self.stopped = set()

    # ------------------------------------------------------------------ storage

    def _folder(self, key):
        folder = self.root / key if isinstance(key, str) and re.fullmatch(r"[a-f0-9]{32}", key) else None
        if folder is None or not (folder / "state.json").is_file():
            raise ValueError("This material is no longer available. Return to My courses.")
        return folder

    def _load(self, folder):
        saved = json.loads((folder / "state.json").read_text(encoding="utf-8"))
        state = {**self._new(), **saved}
        return {**state, "options": {**Options().model_dump(), **state["options"]}}

    def _new(self):
        return dict(
            created=time.time(),
            started=0,
            status="files",
            message="",
            digest="",
            options=Options().model_dump(),
            plan=None,
            course="",
            task="plan",
            coverage=None,
            written={},
            failed={},
        )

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
        # The lock keeps a finishing thread from ending the run between the two reads.
        with self.lock:
            return self._snapshot(folder)

    def _snapshot(self, folder):
        state = self._load(folder)
        status = state["status"]
        if status == "running" and folder.name not in self.running:
            status = "interrupted"
        files = self._files(folder) if state["digest"] else []
        lessons, texts = [], []
        for chapter in [c for p in (state["plan"] or {"parts": []})["parts"] for c in p["chapters"]]:
            key = lesson_key(chapter)
            if status == "running" and self.current.get(folder.name) == key:
                lessons.append("writing")
            else:
                written, failed = key in state["written"], key in state["failed"]
                lessons.append("written" if written else "failed" if failed else "waiting")
            text = state["written"].get(key)
            texts.append({**text, "doubts": doubts(text)} if text else None)
        return dict(
            id=folder.name,
            status=status,
            task=state["task"],
            lessons=lessons,
            texts=texts,
            coverage=state["coverage"],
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
            copilot=writers.copilot_ready(),
        )

    # ------------------------------------------------------------------ requests

    def action(self, action, data):
        if action == "material-list":
            return self._list()
        if action == "material-new":
            folder = self.root / secrets.token_hex(16)
            (folder / "materials").mkdir(mode=0o700, parents=True)
            self._save(folder, self._new())
            return self._describe(folder)
        folder = self._folder(data["id"])
        if action == "material-status":
            return self._describe(folder)
        if action == "material-cancel":
            return self._cancel(folder)
        with self.lock:
            if folder.name in self.running:
                raise ValueError("The model is still working on this plan. Wait or stop it first.")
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
                # Rebuild the converted copies so a removed file is never readable by the model.
                shutil.rmtree(folder / "sources", ignore_errors=True)
                self._save(folder, {**state, "digest": ""})
            elif action == "material-read":
                self._read(folder, state)
            elif action == "material-plan":
                self._start_plan(folder, state, data)
            elif action == "material-write":
                self._start_lessons(folder, state, data)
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
            return to_course(plan, state["written"])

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

    # ------------------------------------------------------------------ models

    def _approved(self, folder, state, data):
        options = Options.model_validate(data["options"])
        if options.length not in LENGTHS or options.language not in LANGUAGES:
            raise ValueError("Choose a course length and language from the list.")
        if options.provider not in writers.PROVIDERS:
            raise ValueError("Choose who prepares the course.")
        if not state["digest"] or data["approval"] != state["digest"]:
            raise ValueError("The files changed. Review the list again before sending it.")
        if not self._describe(folder)["readable"]:
            raise ValueError("None of these files could be read. Add another file.")
        if options.provider == "copilot":
            if lesson_builder.chat_mode() != "standard":
                raise ValueError("COURSE_KIT_CHAT_MODE does not allow Copilot. Choose a local model.")
            if not writers.copilot_ready():
                raise ValueError("Install the GitHub Copilot CLI and run copilot login, or choose a local model.")
        elif not options.model.strip():
            raise ValueError("Choose a local model first.")
        elif not any(f["chars"] for f in self._files(folder)):
            raise ValueError("Local models read text only, and these files contain only pictures.")
        if self.running:
            raise ValueError("Another plan is being prepared. Wait for it to finish.")
        (folder / "plan").mkdir(exist_ok=True)
        return options

    def _writer(self, folder, options, template, schema, wanted, **values):
        """Fill a prompt template and start the chosen model. Returns the writer and its coverage."""
        coverage = None
        if options.provider == "copilot":
            reading = (
                "Read `sources/digest.md`, which lists every converted file. Then read the files under `sources/md/`. "
                "In long files, start with the headings and read the sections you need. Look at pictures in "
                "`sources/images/` when the text depends on a figure. You can only read files. Do not try to create, "
                "change or run anything."
            )
            material = ""
        else:
            material, coverage = excerpts(folder, wanted, writers.LOCAL_CHARS)
            reading = "The converted files are at the end of this message. Long files are shortened to excerpts."
            material = "\n<material>\n" + material + "\n</material>\n"
        text = resources.files("course_kit.factory").joinpath("prompts", template).read_text(encoding="utf-8")
        text = Template(text).substitute(
            values,
            reading=reading,
            audience=options.audience.strip() or "not specified; infer it from the material",
            notes=options.notes.strip() or "none",
            language=LANGUAGES[options.language],
        )
        name = "plan/" + template.replace("library_", "")
        (folder / name).write_text(text + material, encoding="utf-8")
        if options.provider == "copilot":
            return writers.Copilot(folder, name), None
        return (
            writers.LocalModel(options.provider, options.model, options.endpoint, text + material, schema),
            coverage,
        )

    def _begin(self, folder, state, options, task, writer, target):
        self.stopped.discard(folder.name)
        self.running[folder.name] = writer
        changes = dict(status="running", message="", started=time.time(), options=options.model_dump(), task=task)
        self._save(folder, {**state, **changes})
        threading.Thread(target=target, args=(folder, options), daemon=True).start()

    def _start_plan(self, folder, state, data):
        options = self._approved(folder, state, data)
        previous = "This is the first plan."
        if state["plan"]:
            previous = (
                "The teacher edited the earlier plan below and asked for another version. Keep their edits unless "
                "the teacher's notes ask for a change.\n\n" + json.dumps(state["plan"], ensure_ascii=False)
            )
        writer, coverage = self._writer(
            folder,
            options,
            "library_plan.md",
            PLAN_SCHEMA,
            [(f, "") for f in self._files(folder) if f["chars"]],
            length=LENGTHS[options.length],
            previous=previous,
        )
        self._begin(folder, {**state, "coverage": coverage}, options, "plan", writer, self._finish_plan)

    def _finish_plan(self, folder, options):
        change = dict(status="failed", message="")
        try:
            reply = self.running[folder.name].reply()
            try:
                change = dict(status="planned", message="", plan=check_plan(find_plan(reply), self._files(folder)))
            except ValueError:
                change["message"] = "The model replied without a usable plan. Try again, or use fewer files."
        except ValueError as exc:
            change["message"] = str(exc)
        except Exception:  # noqa: BLE001 - a background thread must always report an outcome
            change["message"] = "The plan could not be prepared. Check the available disk space and try again."
        self._end(folder, change)

    def _end(self, folder, change):
        with self.lock:
            self.running.pop(folder.name, None)
            self.current.pop(folder.name, None)
            state = self._load(folder)
            if folder.name in self.stopped:
                change = dict(status="planned" if state["task"] == "lessons" else "cancelled", message="")
            self._save(folder, {**state, **change})

    def _start_lessons(self, folder, state, data):
        plan = check_plan(data["plan"], self._files(folder))
        options = self._approved(folder, state, data)
        written, chapters = dict(state["written"]), [c for p in plan["parts"] for c in p["chapters"]]
        if data.get("again") is not None:
            if type(data["again"]) is not int or not 0 <= data["again"] < len(chapters):
                raise ValueError("Choose a lesson from the plan.")
            written.pop(lesson_key(chapters[data["again"]]), None)
        if all(lesson_key(c) in written for c in chapters):
            raise ValueError("Every lesson is written. Create the course or choose one to write again.")
        state = {**state, "plan": plan, "written": written, "failed": {}, "coverage": None}
        self._begin(folder, state, options, "lessons", None, self._write_lessons)

    def _write_lessons(self, folder, options):
        plan, message, failures = self._load(folder)["plan"], "", 0
        order = [(p, c) for p in plan["parts"] for c in p["chapters"]]
        try:
            for i, (part, chapter) in enumerate(order):
                key = lesson_key(chapter)
                if key in self._load(folder)["written"]:
                    continue
                values = dict(
                    course=plan["title"],
                    section=part["title"],
                    lesson=json.dumps(chapter, ensure_ascii=False, indent=2),
                    before="; ".join(c["title"] for _, c in order[:i]) or "none, this is the first lesson",
                    after="; ".join(c["title"] for _, c in order[i + 1 :]) or "none, this is the last lesson",
                )
                try:
                    lesson = self._write_one(folder, options, chapter, values, "")
                    if found := doubts(lesson):
                        # One correction. What is still wrong afterwards is shown to the teacher.
                        note = "Your last version had these mistakes. Fix them and check every other number:\n- "
                        note += "\n- ".join(found) + "\n\n" + json.dumps(lesson, ensure_ascii=False)
                        try:
                            second = self._write_one(folder, options, chapter, values, note)
                            lesson = min(lesson, second, key=lambda x: len(doubts(x)))
                        except ValueError:
                            pass  # keep the complete first version
                    result = dict(written={key: lesson})
                except writers.WriterFailed:
                    raise
                except ValueError:
                    failures += 1
                    result = dict(failed={key: True})
                with self.lock:
                    state = self._load(folder)
                    for field, value in result.items():
                        state[field] = state[field] | value
                    self._save(folder, state)
        except ValueError as exc:
            message = str(exc)
        except Exception:  # noqa: BLE001 - a background thread must always report an outcome
            message = "The lessons could not be finished. Check the available disk space and try again."
        if failures and not message:
            message = f"{failures} of {len(order)} lessons came back incomplete. Write the missing lessons again."
        self._end(folder, dict(status="planned", message=message))

    def _write_one(self, folder, options, chapter, values, correction):
        with self.lock:
            if folder.name in self.stopped:
                raise writers.WriterFailed("Stopped.")
            self.current[folder.name] = lesson_key(chapter)
            writer, _ = self._writer(
                folder,
                options,
                "library_lesson.md",
                LESSON_SCHEMA,
                self._wanted(folder, chapter),
                correction=correction,
                **values,
            )
            self.running[folder.name] = writer
        return check_lesson(find_plan(writer.reply(), "scenes"))

    def _wanted(self, folder, chapter):
        """The lesson's own source sections, or all readable files when the plan names none."""
        files = {f["path"]: f for f in self._files(folder) if f["chars"]}
        found = []
        for ref in chapter["sources"]:
            path = next((k for k in sorted(files, key=len, reverse=True) if ref == k or ref.startswith(k + "#")), None)
            if path:
                found.append((files[path], ref[len(path) + 1 :]))
        return found or [(f, "") for f in files.values()]

    def _cancel(self, folder):
        with self.lock:
            working = folder.name in self.running
            writer = self.running.get(folder.name)
            if working:
                self.stopped.add(folder.name)
        if writer:
            writer.stop()
        deadline = time.monotonic() + 5
        while working and folder.name in self.running and time.monotonic() < deadline:
            time.sleep(0.02)
        return self._describe(folder)

    def close(self):
        for key in list(self.running):
            self._cancel(self.root / key)
