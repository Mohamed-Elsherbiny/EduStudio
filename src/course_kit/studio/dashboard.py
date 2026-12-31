"""Local React + FastAPI workspace. No remote access or provider credentials."""

import base64
import json
import re
import secrets
import socket
import sqlite3
import threading
import webbrowser
from contextlib import closing
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote

import uvicorn
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from course_kit import lesson_builder, quick_course
from course_kit.studio import command_api, full_courses, job_api, planner, practice, streamlit_export, videos
from course_kit.studio.streamlit_export import CodingExercise

OUTPUTS = {
    "site.zip": ("site.zip", "application/zip"),
    "lesson.mp4": (quick_course.VIDEO, "video/mp4"),
    "lesson.vtt": (quick_course.CAPTIONS, "text/vtt"),
}


def describe(root: Path) -> dict:
    try:
        data = json.loads((root / "content/course.json").read_text(encoding="utf-8"))
        return dict(title=data["title"], parts=list(data["parts"].values()), folder=str(root))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return dict(title="Cannot read course details", parts=[], folder=str(root))


class Workspace:
    def __init__(self, courses, edit: bool, parent: Path):
        self.courses = [Path(c).resolve() for c in courses]
        self.info = dict(courses=[describe(c) for c in self.courses], edit=edit, voices=list(quick_course.VOICES))
        self.parent = Path(parent)
        self.token = secrets.token_urlsafe()
        self.outputs = {}
        self.preview = None
        self.lock = threading.Lock()

    def action(self, path: str, data: dict) -> dict:
        if path == "/models":
            return dict(
                models=[m for m in lesson_builder.local_models() if not m.lower().endswith((":cloud", "-cloud"))]
            )
        if path == "/outline":
            if data["model"] not in self.action("/models", {})["models"]:
                raise ValueError("Refresh the local models and choose one.")
            return quick_course.outline(data["notes"], data["model"])
        if path not in ("/preview", "/generate"):
            raise ValueError("Unknown action.")
        draft = data["draft"]
        lesson_builder.check(draft)
        if any(len(draft[k]) > 300 for k in lesson_builder.FIELDS):
            raise ValueError("Keep each field within 300 characters.")
        numbers = r"\d+(?:[.,]\d+)?"
        values = re.findall(numbers, draft["answer"])
        if values and values == re.findall(numbers, draft["alternative"]) and data.get("checked") is not True:
            raise ValueError("Check that the two choices have different meanings.")
        voice = data["voice"]
        key = (voice, draft["cues"][0]["text"])
        if path == "/preview":
            sound = quick_course.preview(draft, voice, allow_setup=data.get("setup") is True)
            self.preview = key
            return dict(audio=base64.b64encode(sound).decode())
        video = data.get("video") is True
        if video and key != self.preview:
            raise ValueError("Preview the first scene with this voice before creating the video.")
        saved = []

        def progress(label, root):
            saved.append(root)

        try:
            root = quick_course.generate(draft, voice, self.parent, progress, video=video)
        except (ValueError, RuntimeError, OSError) as exc:
            if saved:
                raise ValueError(f"Your project was saved in {saved[0]}. {exc}") from exc
            raise
        ticket = secrets.token_urlsafe()
        files = {}
        for name, (relative, mime) in OUTPUTS.items():
            if (root / relative).is_file():
                url = f"/download/{ticket}/{name}"
                self.outputs[url] = (root / relative, mime)
                files[name] = url
        return dict(folder=str(root), files=files)


class Lesson(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=300)
    title: str
    chapter: str = Field("", max_length=100)
    goal: str
    scenes: list[Annotated[str, Field(max_length=300)]] = Field(min_length=1, max_length=12)
    question: str
    answer: str
    alternative: str
    feedback: str
    exercises: list[CodingExercise] = Field(default_factory=list, max_length=6)


class Course(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(max_length=160)
    language: Literal["en", "fr"] = "en"
    lessons: list[Lesson] = Field(min_length=1, max_length=100)


def projects(parent, action, data):
    root = parent / "Studio"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(root / "library.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, rev INTEGER, modified INTEGER, body TEXT)")
        if action == "list":
            rows = db.execute(
                "SELECT id, modified, json_extract(body,'$.title'),"
                "json_array_length(body,'$.lessons') FROM projects ORDER BY modified DESC"
            )
            return dict(items=[dict(id=i, modified=m, title=t, count=n) for i, m, t, n in rows])
        key = data.get("id")
        if action == "open":
            row = db.execute("SELECT rev,body FROM projects WHERE id=?", (key,)).fetchone()
            if not row:
                raise ValueError("Course unavailable. Return to My courses.")
            return dict(id=key, rev=row[0], course=json.loads(row[1]))
        if action == "delete":
            if not db.execute("DELETE FROM projects WHERE id=?", (key,)).rowcount:
                raise ValueError("Course unavailable. Return to My courses.")
            return dict(id=key)
        body = Course.model_validate(data["course"]).model_dump_json()
        if len(body.encode()) > 3000000:
            raise ValueError("Split this course into smaller projects.")
        if action == "create":
            key = secrets.token_hex(16)
            db.execute("INSERT INTO projects VALUES (?,1,unixepoch(),?)", (key, body))
            return dict(id=key, rev=1)
        if action != "save" or type(data.get("rev")) is not int:
            raise ValueError("Invalid project request.")
        cursor = db.execute(
            "UPDATE projects SET rev=rev+1, modified=unixepoch(),body=? WHERE id=? AND rev=?", (body, key, data["rev"])
        )
        if not cursor.rowcount:
            raise ValueError("Another tab changed this course. Save a copy to keep your edits.")
        return dict(id=key, rev=data["rev"] + 1)


def create_app(ws: Workspace, port: int):
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    assets = {
        "/": ("dashboard.html", "text/html"),
        **({"/commands": ("dashboard.html", "text/html")} if ws.info["edit"] else {}),
        "/studio.js": ("studio.js", "text/javascript"),
        "/studio.css": ("studio.css", "text/css"),
    }
    frames = "'none'"
    jobs = job_api.JobAPI(ws.courses if ws.info["edit"] else ())
    commands = command_api.CommandAPI(jobs.roots)
    plans = app.state.planner = planner.Planner(ws.parent)
    films = app.state.videos = videos.Videos(
        ws.parent, lambda key: projects(ws.parent, "open", dict(id=key))["course"], ws.outputs
    )
    apps = app.state.streamlit_apps = streamlit_export.StreamlitApps(
        ws.parent, lambda key: projects(ws.parent, "open", dict(id=key))["course"], ws.outputs
    )

    helper = app.state.practice = practice.Practice(
        ws.parent, lambda key: projects(ws.parent, "open", dict(id=key))["course"]
    )

    if ws.info["edit"]:
        full = app.state.full_courses = full_courses.FullCourses(
            ws.parent, plans, ws.outputs, jobs.roots, jobs.register
        )

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = request.headers.get("host")
        if host not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
            return Response(status_code=403)
        if request.method == "POST" and (
            request.headers.get("origin") != "http://" + host
            or request.headers.get("x-studio") != ws.token
            or (not ws.info["edit"] and request.url.path != "/info")
        ):
            return Response(status_code=403)
        res = await call_next(request)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = (
            f"default-src 'self'; frame-src {frames}; media-src 'self' data:; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        return res

    @app.get("/{path:path}")
    def get(path: str):
        url = "/" + path
        if url in assets:
            name, mime = assets[url]
            body = Path(__file__).with_name(name).read_bytes()
            if mime == "text/html":
                body = body.replace(b"__TOKEN__", ws.token.encode())
            return Response(body, media_type=mime)
        if url in ws.outputs:
            file, mime = ws.outputs[url]
            if file.is_file() and file.resolve().is_relative_to(ws.parent.resolve()):
                return FileResponse(file, media_type=mime)
        return Response(status_code=404)

    @app.post("/{action}")
    async def post(action: str, request: Request):
        if action == "info":
            return {**ws.info, "dashboard": ws.info["edit"]}
        limits = {"pdf": 25 * 1024**2, "material-file": planner.MAX_FILE, "create": 3200000, "save": 3200000}
        limit = limits.get(action, 512000)
        raw = bytearray()
        async for part in request.stream():
            if len(raw) + len(part) > limit:
                return JSONResponse({"error": "File or project too large. Try a smaller one."}, 413)
            raw.extend(part)
        try:
            if action in ("create", "save", "list", "open", "delete"):
                data = json.loads(raw)
                result = await run_in_threadpool(projects, ws.parent, action, data)
                if action == "delete":
                    await run_in_threadpool(plans.forget, data["id"])
                    await run_in_threadpool(films.forget, data["id"])
                    await run_in_threadpool(apps.forget, data["id"])
                    await run_in_threadpool(helper.forget, data["id"])
                return result
            if action == "material-file":
                key, name = request.headers.get("x-plan", ""), unquote(request.headers.get("x-name", ""))
                return await run_in_threadpool(plans.upload, key, name, bytes(raw))
            if action == "material-create":
                data = json.loads(raw)
                course = await run_in_threadpool(plans.course, data["id"], data["plan"])
                result = await run_in_threadpool(projects, ws.parent, "create", dict(course=course))
                await run_in_threadpool(plans.link, data["id"], result["id"])
                return result
            if action in full_courses.ACTIONS:
                return await run_in_threadpool(full.action, action, json.loads(raw))
            if action in videos.ACTIONS:
                return await run_in_threadpool(films.action, action, json.loads(raw))
            if action in streamlit_export.ACTIONS:
                return await run_in_threadpool(apps.action, action, json.loads(raw))
            if action in practice.ACTIONS:
                return await run_in_threadpool(helper.action, action, json.loads(raw))
            if action in planner.ACTIONS:
                return await run_in_threadpool(plans.action, action, json.loads(raw))
            if action in job_api.ACTIONS:
                return await run_in_threadpool(jobs.action, action, json.loads(raw))
            if action in command_api.FIELDS:
                return await run_in_threadpool(commands.action, action, json.loads(raw))
            if not ws.lock.acquire(False):
                return {"error": "A build is running. Please wait."}
            try:
                if action == "pdf":
                    return dict(notes=await run_in_threadpool(quick_course.pdf_text, bytes(raw), limit_mb=25))
                return await run_in_threadpool(ws.action, "/" + action, json.loads(raw))
            finally:
                ws.lock.release()
        except (sqlite3.Error, OSError):
            return {"error": "Cannot access local files. Check folder permissions and available space."}
        except (TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            return {"error": "Check the course fields and try again."}
        except (ValueError, RuntimeError, ImportError) as exc:
            return {"error": str(exc)[:500]}

    return app


def _bind_port(sock: socket.socket, port: int) -> int:
    """Bind to ``port``, or to another free localhost port when ``port`` is not available."""
    for candidate in (*range(port, min(port + 20, 65536)), 0):
        try:
            sock.bind(("127.0.0.1", candidate))
            break
        except OSError:
            if not candidate:
                raise
    chosen = sock.getsockname()[1]
    if port and chosen != port:
        print(f"Port {port} is not available; using port {chosen} instead.", flush=True)
    return chosen


def serve(courses, edit, port, no_browser, library: Path | None = None):
    ws = Workspace(courses, edit, library or (Path.home() / "Course Kit"))
    with socket.socket() as sock:
        port = _bind_port(sock, port)
        url = f"http://127.0.0.1:{port}/"
        app = create_app(ws, port)
        server = uvicorn.Server(uvicorn.Config(app, proxy_headers=False, access_log=False))
        print(f"EduStudio · {url} · Ctrl+C to stop", flush=True)
        sock.listen()
        try:
            if not no_browser:
                webbrowser.open(url)
            server.run(sockets=[sock])
        finally:
            app.state.planner.close()
            app.state.videos.close()
            app.state.streamlit_apps.close()
            app.state.practice.close()
            if edit:
                app.state.full_courses.close()
    return 0
