"""Loopback-only creator workspace. Never serve a user-supplied path."""

import base64
import json
import re
import secrets
import shutil
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from course_kit import lesson_builder, quick_course
from course_kit.studio.course_tools import CourseTools

ASSETS = {
    "/": ("creator.html", "text/html"),
    "/creator.js": ("creator.js", "text/javascript"),
    "/creator.css": ("creator.css", "text/css"),
}
OUTPUTS = {
    "site.zip": ("site.zip", "application/zip"),
    "lesson.mp4": (quick_course.VIDEO, "video/mp4"),
    "lesson.vtt": (quick_course.CAPTIONS, "text/vtt"),
}


def describe(root):
    try:
        data = json.loads((root / "content/course.json").read_text(encoding="utf-8"))
        return dict(title=data["title"], parts=list(data["parts"].values()), folder=str(root))
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return dict(title="Cannot read course details", parts=[], folder=str(root))


class Workspace:
    def __init__(self, courses, edit, parent):
        self.tools = CourseTools(courses) if edit else None
        self.info = dict(courses=[describe(c) for c in courses], edit=edit, voices=list(quick_course.VOICES))
        self.parent = parent
        self.token = secrets.token_urlsafe()
        self.outputs = {}
        self.preview = None
        self.lock = threading.Lock()

    def action(self, path, data):
        if path == "/tools" and self.tools:
            return self.tools.open()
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


class Handler(BaseHTTPRequestHandler):
    def log_request(self, *args, **kwargs):
        pass

    def valid_host(self):
        return self.headers.get("Host") in {f"{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")}

    def headers_for(self, mime, size):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        tools = self.server.workspace.tools
        frames = tools.origin if tools else "'none'"
        self.send_header(
            "Content-Security-Policy",
            f"frame-src {frames}; default-src 'self'; media-src 'self' data:; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'",
        )
        self.end_headers()

    def reply(self, obj):
        body = json.dumps(obj).encode()
        self.headers_for("application/json", len(body))
        self.wfile.write(body)

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        ws = self.server.workspace
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            body = Path(__file__).with_name(name).read_bytes().replace(b"__TOKEN__", ws.token.encode())
            self.headers_for(mime + "; charset=utf-8", len(body))
            self.wfile.write(body)
        elif self.path in ws.outputs:
            path, mime = ws.outputs[self.path]
            if not path.is_file() or not path.resolve().is_relative_to(ws.parent.resolve()):
                return self.send_error(404)
            with path.open("rb") as stream:
                self.headers_for(mime, path.stat().st_size)
                shutil.copyfileobj(stream, self.wfile)
        else:
            self.send_error(404)

    def do_POST(self):
        ws = self.server.workspace
        if (
            not self.valid_host()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
            or self.headers.get("X-Studio") != ws.token
        ):
            return self.send_error(403)
        if self.path == "/info":
            return self.reply(ws.info)
        if not ws.info["edit"]:
            return self.send_error(403)
        if not ws.lock.acquire(False):
            return self.reply(dict(error="Another task is running. Please wait for it to finish."))
        try:
            size = int(self.headers.get("Content-Length", "0"))
            pdf = self.path == "/pdf"
            if not 0 < size <= (25 * 1024**2 if pdf else 512000):
                raise ValueError("Choose a nonempty PDF up to 25 MB or shorten the text.")
            raw = self.rfile.read(size)
            if pdf:
                result = dict(notes=quick_course.pdf_text(raw, limit_mb=25))
            else:
                result = ws.action(self.path, json.loads(raw))
        except (ValueError, RuntimeError, OSError, ImportError) as exc:
            result = dict(error=str(exc))
        except (TypeError, KeyError, AttributeError):
            result = dict(error="Check your lesson fields and try again.")
        finally:
            ws.lock.release()
        self.reply(result)


def serve(courses, edit, port, no_browser):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.workspace = Workspace(courses, edit, Path.home() / "Course Kit")
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Course Studio · {url} · Ctrl+C to stop", flush=True)
        if not no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if server.workspace.tools:
                server.workspace.tools.close()
    return 0
