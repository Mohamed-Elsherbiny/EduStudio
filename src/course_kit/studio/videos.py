"""Narrated Manim videos for lessons in My courses.

A separate worker process renders one lesson after another with the trusted lesson template and the
offline Kokoro voice, so a render can be stopped and never blocks Studio. A video belongs to the exact
text it was made from: after an edit it no longer matches and must be made again.
"""

import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from course_kit import lesson_builder, quick_course
from course_kit.narration import kokoro_engine
from course_kit.orchestration import _proc
from course_kit.studio.checks import doubts

ACTIONS = frozenset({"video-status", "video-make", "video-cancel"})
QUALITIES = ("draft", "final")
FILES = {
    "video.mp4": (quick_course.VIDEO, "video/mp4"),
    "captions.vtt": (quick_course.CAPTIONS, "text/vtt"),
    "website.zip": ("site.zip", "application/zip"),
}


def draft(lesson):
    """The lesson builder's input. Raises when the lesson is not finished."""
    value = {key: lesson[key] for key in lesson_builder.FIELDS}
    value["cues"] = [dict(text=text, pause=0.5) for text in lesson["scenes"]]
    lesson_builder.check(value)
    return value


def lesson_key(lesson):
    return hashlib.sha256(json.dumps(draft(lesson), sort_keys=True).encode()).hexdigest()[:32]


def setup_needed(voice):
    """Whether the first download is still needed. Full hashes are checked by the worker."""
    folder = kokoro_engine.shared_model_dir()
    files = (folder / "kokoro-v1_0.pth", folder / "voices" / (quick_course.VOICES[voice][0] + ".pt"))
    return not quick_course.runtime() or not all(f.is_file() for f in files)


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    os.replace(temporary, path)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def worker_command(job):
    return [sys.executable, "-m", "course_kit.studio.videos", str(job)]


class Videos:
    def __init__(self, parent, course, outputs):
        """``course`` returns a stored course by id. ``outputs`` maps download addresses to files."""
        self.root = parent / "Studio" / "video"
        self.course, self.outputs = course, outputs
        self.tickets = {}
        self.started = set()  # another Studio may use the same library

    def _folder(self, key):
        if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("Course unavailable. Return to My courses.")
        return self.root / key

    def _status(self, folder):
        """The worker's last report. A worker that died without finishing is reported as stopped."""
        status = read_json(folder / "status.json")
        running = not status.get("ended", True) and _proc.alive(status.get("pid"), status.get("token"))
        if status and not running and not status.get("ended"):
            status["error"] = "The video job stopped unexpectedly. Finished videos were kept. Try again."
        return {**status, "running": running}

    def action(self, action, data):
        folder = self._folder(data["id"])
        lessons = self.course(data["id"])["lessons"]
        if action == "video-make":
            self._make(folder, lessons, data)
        elif action == "video-cancel":
            self.stop(folder)
        elif action != "video-status":
            raise ValueError("Unknown action.")
        status, rows = self._status(folder), []
        for lesson in lessons:
            try:
                key = lesson_key(lesson)
            except ValueError:
                rows.append(dict(status="incomplete"))
                continue
            meta = read_json(folder / key / "video.json")
            row = dict(status="none")
            if meta:
                row = dict(status="ready", voice=meta["voice"], quality=meta["quality"], files=self._links(folder, key))
            if status["running"] and key in status["keys"] and key not in status["done"]:
                row["status"] = "making" if status["current"] == key else "queued"
            elif key in status.get("failed", {}):
                row.update(status="failed", message=status["failed"][key])
            rows.append({**row, "doubts": doubts(lesson)})
        return dict(
            lessons=rows,
            running=status["running"],
            phase=status.get("phase", ""),
            seconds=int(time.time() - status["started"]) if status["running"] else 0,
            error=status.get("error", ""),
            voices={voice: setup_needed(voice) for voice in quick_course.VOICES},
        )

    def _links(self, folder, key):
        project = folder / key / "course"
        # Re-made videos keep the same key, so the ticket also depends on the file.
        stamp = (key, (project / quick_course.VIDEO).stat().st_mtime_ns)
        ticket = self.tickets.setdefault(stamp, secrets.token_urlsafe())
        links = {}
        for name, (relative, mime) in FILES.items():
            links[name] = f"/download/{ticket}/{name}"
            self.outputs[links[name]] = (project / relative, mime)
        return links

    def _make(self, folder, lessons, data):
        voice, quality = data["voice"], data["quality"]
        if voice not in quick_course.VOICES or quality not in QUALITIES:
            raise ValueError("Choose a voice and quality from the list.")
        chosen = data["lessons"]
        if (
            not isinstance(chosen, list)
            or not chosen
            or any(type(i) is not int or not 0 <= i < len(lessons) for i in chosen)
        ):
            raise ValueError("Choose at least one lesson.")
        if setup_needed(voice) and data.get("setup") is not True:
            raise ValueError("Allow the first download to prepare the video tools and voice.")
        if any(self._status(f.parent)["running"] for f in self.root.glob("*/status.json")):
            raise ValueError("Videos are already being made. Wait for them to finish or stop them.")
        try:
            drafts = {lesson_key(lessons[i]): draft(lessons[i]) for i in chosen}
        except ValueError:
            raise ValueError("Finish each chosen lesson before making its video.") from None
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        job = dict(voice=voice, quality=quality, setup=data.get("setup") is True, drafts=drafts)
        write_json(folder / "job.json", job)
        (folder / "go").unlink(missing_ok=True)
        with (folder / "worker.log").open("wb") as log:
            proc = subprocess.Popen(
                worker_command(folder / "job.json"),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                **_proc.group_flags(),
            )
        report = _report(job, proc.pid)
        write_json(folder / "status.json", report)
        self.started.add(folder)
        # The worker waits for this file, so its own reports always come after the first one.
        (folder / "go").touch()

    def stop(self, folder):
        status = self._status(folder)
        if status["running"]:
            _proc.kill_tree(status["pid"], status["token"])
            write_json(folder / "status.json", {**status, "ended": True, "current": "", "phase": ""})

    def forget(self, key):
        folder = self._folder(key)
        self.stop(folder)
        shutil.rmtree(folder, ignore_errors=True)

    def close(self):
        for folder in self.started:
            self.stop(folder)


def _report(job, pid):
    return dict(
        pid=pid,
        token=_proc.start_token(pid),
        started=time.time(),
        ended=False,
        keys=list(job["drafts"]),
        current="",
        phase="Starting…",
        done=[],
        failed={},
        error="",
    )


def work(path):
    """The worker process: render every lesson of ``job.json`` and report after each step."""
    folder, job = path.parent, read_json(path)
    for _ in range(500):
        if (folder / "go").exists():
            break
        time.sleep(0.02)
    (folder / "go").unlink(missing_ok=True)
    report = _report(job, os.getpid())

    def tell(**changes):
        report.update(changes)
        write_json(folder / "status.json", report)

    try:
        with tempfile.TemporaryDirectory() as temporary:
            tell(phase="Preparing the video tools and voice…")
            first = next(iter(job["drafts"].values()))
            quick_course.ensure_tools(quick_course.make_project(first, Path(temporary), job["voice"]), job["setup"])
        for key, lesson in job["drafts"].items():
            tell(current=key, phase="Preparing the lesson…")
            with tempfile.TemporaryDirectory(dir=folder) as temporary:
                try:
                    root = quick_course.generate(
                        lesson,
                        job["voice"],
                        Path(temporary),
                        lambda label, _: tell(phase=label + "…"),
                        quality=job["quality"],
                    )
                except (ValueError, RuntimeError, OSError) as exc:
                    tell(failed={**report["failed"], key: str(exc)[-400:]})
                    continue
                shutil.rmtree(folder / key, ignore_errors=True)
                (folder / key).mkdir()
                root.rename(folder / key / "course")
                write_json(folder / key / "video.json", dict(voice=job["voice"], quality=job["quality"]))
                tell(done=[*report["done"], key])
        tell(ended=True, current="", phase="")
    except (ValueError, RuntimeError, OSError) as exc:
        tell(ended=True, current="", phase="", error=str(exc)[-400:])


if __name__ == "__main__":
    work(Path(sys.argv[1]))
