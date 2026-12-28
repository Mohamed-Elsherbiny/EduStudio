"""Local React workspace. No remote access or provider credentials."""

import json
import secrets
import socket
import sqlite3
import webbrowser
from contextlib import closing
from pathlib import Path
from typing import Annotated
from urllib.parse import unquote

import uvicorn
from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from course_kit.studio import command_api, job_api, planner, videos
from course_kit.studio.web import ASSETS, Workspace, quick_course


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


class Course(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(max_length=160)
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
        **ASSETS,
        "/editor": ASSETS["/"],
        "/": ("dashboard.html", "text/html") if ws.info["edit"] else ASSETS["/"],
        **({"/commands": ("dashboard.html", "text/html")} if ws.info["edit"] else {}),
        "/studio.js": ("studio.js", "text/javascript"),
        "/studio.css": ("studio.css", "text/css"),
    }
    frames = ws.tools.origin if ws.tools else "'none'"
    jobs = job_api.JobAPI(ws.tools.courses if ws.tools else ())
    commands = command_api.CommandAPI(jobs.roots)
    plans = app.state.planner = planner.Planner(ws.parent)
    films = app.state.videos = videos.Videos(
        ws.parent, lambda key: projects(ws.parent, "open", dict(id=key))["course"], ws.outputs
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
            if action in videos.ACTIONS:
                return await run_in_threadpool(films.action, action, json.loads(raw))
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


def serve(courses, edit, port, no_browser):
    ws = Workspace(courses, edit, Path.home() / "Course Kit")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
        port = sock.getsockname()[1]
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
            if ws.tools:
                ws.tools.close()
    return 0
