"""Write the practice question and coding exercise of My courses lessons with the teacher's model.

The model receives the text of the chosen lessons and can only reply (see ``writers``). Replies are
checked here, wait in memory and never change a course: the open editor applies them, so they can be
undone and never overwrite text the teacher changed meanwhile. Written code is parsed, never run.
"""

import json
import re
import secrets
import shutil
import threading
import time
from importlib import resources
from string import Template

from pydantic import BaseModel, ConfigDict, Field

from course_kit.studio import planner, writers
from course_kit.studio.checks import doubts
from course_kit.studio.streamlit_export import written_exercise

ACTIONS = frozenset({"practice-status", "practice-write", "practice-applied", "practice-cancel"})
SCHEMA = planner._object(
    **{key: planner._TEXT for key in planner.QUESTION},
    exercises=planner._list(planner._EXERCISE_SCHEMA, 0, 1),
)


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exercises: str = "auto"
    provider: str = "copilot"
    model: str = Field("", max_length=200)
    endpoint: str = Field("", max_length=300)


def missing(lesson, exercises, replace=False):
    """The question texts to keep and whether a coding exercise is wanted."""
    keep = {} if replace else {k: lesson[k].strip() for k in planner.QUESTION if lesson[k].strip()}
    if keep.get("answer", "").casefold() == keep.get("alternative", "-").casefold():
        keep.pop("alternative", None)
    return keep, exercises != "never" and (replace or not lesson.get("exercises"))


class Practice:
    def __init__(self, parent, course):
        """``course`` returns a stored course by id."""
        self.root, self.course = parent / "Studio" / "practice", course
        self.lock = threading.RLock()
        self.jobs = {}  # course id -> the latest run and its replies

    def action(self, action, data):
        key = data["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("Course unavailable. Return to My courses.")
        if action == "practice-write":
            self._start(key, data)
        elif action == "practice-cancel":
            self._cancel(key)
        elif action == "practice-applied":
            with self.lock:
                if job := self.jobs.get(key):
                    job["results"] = [r for r in job["results"] if r["id"] not in data["results"]]
        elif action != "practice-status":
            raise ValueError("Unknown action.")
        return self._describe(key)

    def _describe(self, key):
        with self.lock:
            job = self.jobs.get(key) or dict(
                running=False, total=0, done=0, current=None, results=[], failed=[], message="", started=0
            )
            shown = ("running", "total", "done", "current", "message")
            return dict(
                {k: job[k] for k in shown},
                results=list(job["results"]),
                failed=list(job["failed"]),
                seconds=int(time.time() - job["started"]) if job["running"] else 0,
                copilot=writers.copilot_ready(),
            )

    def _start(self, key, data):
        options, replace = Options.model_validate(data["options"]), data.get("replace") is True
        if options.exercises not in planner.EXERCISE_MODES:
            raise ValueError("Choose a coding exercise setting from the list.")
        writers.require(options.provider, options.model)
        course, chosen = self.course(key), data["lessons"]
        lessons = course["lessons"]
        if (
            not isinstance(chosen, list)
            or not chosen
            or not all(type(i) is int and 0 <= i < len(lessons) for i in chosen)
        ):
            raise ValueError("Choose a lesson from the course.")
        work = []
        for i in sorted(set(chosen)):
            if not any(s.strip() for s in lessons[i]["scenes"]):
                raise ValueError(f"Write at least one scene in lesson {i + 1} first. The practice is based on it.")
            keep, coding = missing(lessons[i], options.exercises, replace)
            if len(keep) < len(planner.QUESTION) or coding:
                work.append((i, lessons[i], keep, coding))
        if not work:
            raise ValueError("The practice is already complete.")
        with self.lock:
            if any(job["running"] for job in self.jobs.values()):
                raise ValueError("Practice is already being written. Wait for it to finish or stop it.")
            job = self.jobs[key] = dict(
                running=True,
                stopped=False,
                writer=None,
                total=len(work),
                done=0,
                current=work[0][0],
                results=self.jobs.get(key, {}).get("results", []),
                failed=[],
                message="",
                started=time.time(),
            )
        threading.Thread(
            target=self._work, args=(self.root / key, job, course["title"], work, options, replace), daemon=True
        ).start()

    def _work(self, folder, job, title, work, options, replace):
        message = ""
        try:
            (folder / "plan").mkdir(mode=0o700, parents=True, exist_ok=True)
            for index, lesson, keep, coding in work:
                job["current"] = index
                try:
                    question, exercises, problems = self._write(folder, job, title, lesson, keep, coding, options)
                except writers.WriterFailed:
                    raise
                except ValueError:
                    with self.lock:
                        job["failed"].append(index)
                        job["done"] += 1
                    continue
                if coding and not exercises and not problems:
                    problems = [
                        "The model found no coding exercise that suits this lesson. "
                        "Choose “Include in every lesson” to ask for one."
                    ]
                before = {k: lesson[k] for k in ("title", "goal", "scenes", *planner.QUESTION)}
                before["exercises"] = len(lesson.get("exercises") or [])
                result = dict(
                    id=secrets.token_hex(8),
                    index=index,
                    before=before,
                    question=question,
                    exercises=exercises,
                    problems=problems,
                )
                with self.lock:
                    job["results"].append(result)
                    job["done"] += 1
        except writers.WriterFailed as exc:
            message = str(exc)
        except Exception:  # noqa: BLE001 - a background thread must always report an outcome
            message = "The practice could not be finished. Check the available disk space and try again."
        shutil.rmtree(folder, ignore_errors=True)
        with self.lock:
            job.update(running=False, writer=None, message="" if job["stopped"] else message)

    def _write(self, folder, job, title, lesson, keep, coding, options):
        """The best of at most two replies. Remaining problems are shown to the teacher."""
        best, correction = None, ""
        for _ in range(2):
            reply = self._ask(folder, job, title, lesson, keep, coding, options, correction)
            try:
                value = planner.find_plan(reply, "question")
                question = planner.check_question({**value, **keep})
            except ValueError:
                correction = "Your last reply was incomplete. Give every text, and two different answers."
                continue
            # Text the teacher wrote is not the model's to correct.
            problems = [] if len(keep) == len(planner.QUESTION) else doubts({**question, "scenes": []})
            exercises = []
            raw = value.get("exercises") if coding else None
            if isinstance(raw, list) and raw and isinstance(raw[0], dict):
                exercise, found = written_exercise(raw[0], 1)
                exercises = [] if found else [exercise]
                problems += [f"The coding exercise could not be used: {found[0]}"] if found else []
            elif coding and options.exercises == "always":
                problems.append("No coding exercise was written.")
            if best is None or len(problems) < len(best[2]):
                best = question, exercises, problems
            if not problems:
                break
            correction = "Your last version had these mistakes. Fix them and check everything else:\n- "
            correction += "\n- ".join(problems) + "\n\n" + json.dumps(value, ensure_ascii=False)
        if best is None:
            raise ValueError("The practice is incomplete.")
        return best

    def _ask(self, folder, job, title, lesson, keep, coding, options, correction):
        text = resources.files("course_kit.factory").joinpath("prompts", "library_practice.md")
        text = Template(text.read_text(encoding="utf-8")).substitute(
            course=title.strip() or "untitled",
            lesson=json.dumps({k: lesson[k] for k in ("title", "goal", "scenes")}, ensure_ascii=False, indent=2),
            keep=json.dumps(keep, ensure_ascii=False, indent=2) if keep else "none",
            exercises=planner.EXERCISE_MODES[options.exercises if coding else "never"],
            correction=correction,
        )
        with self.lock:
            if job["stopped"]:
                raise writers.WriterFailed("Stopped.")
            if options.provider == "copilot":
                (folder / "plan" / "practice.md").write_text(text, encoding="utf-8")
                writer = writers.Copilot(folder, "plan/practice.md")
            else:
                writer = writers.LocalModel(options.provider, options.model, options.endpoint, text, SCHEMA)
            job["writer"] = writer
        return writer.reply()

    def _cancel(self, key):
        with self.lock:
            job = self.jobs.get(key)
            if not job or not job["running"]:
                return
            job["stopped"] = True
            writer = job["writer"]
        if writer:
            writer.stop()
        deadline = time.monotonic() + 5
        while job["running"] and time.monotonic() < deadline:
            time.sleep(0.02)

    def forget(self, key):
        self._cancel(key)
        with self.lock:
            self.jobs.pop(key, None)

    def close(self):
        for key in list(self.jobs):
            self._cancel(key)
