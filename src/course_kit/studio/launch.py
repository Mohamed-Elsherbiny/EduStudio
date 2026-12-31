"""Launch EduStudio (local React + FastAPI authoring workspace)."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_PORT = 8601
LIBRARY_ENV = "COURSE_KIT_STUDIO_LIBRARY"


def _default_courses(args) -> list[Path]:
    if args.course:
        return [Path(c).resolve() for c in args.course]
    here = Path.cwd().resolve()
    for folder in (here, *here.parents):
        if (folder / "content" / "course.json").is_file():
            return [folder]
    return []


def default_library(library: str | None = None) -> Path:
    configured = library or os.environ.get(LIBRARY_ENV, "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path.home() / "Course Kit"


def cmd_studio(args) -> int:
    courses = _default_courses(args)
    missing = [c for c in courses if not (c / "content" / "course.json").is_file()]
    if missing:
        print(f"not a course folder (no content/course.json): {', '.join(map(str, missing))}")
        return 2
    try:
        from course_kit.studio.dashboard import serve
    except ModuleNotFoundError as exc:
        if exc.name not in {"fastapi", "uvicorn"}:
            raise
        print("EduStudio needs the studio extra (install with: uv sync --extra studio or --extra factory)")
        return 2

    return serve(
        courses,
        args.edit,
        args.port,
        args.no_browser,
        library=default_library(getattr(args, "library", None)),
    )


def add_parsers(sub) -> None:
    p = sub.add_parser("studio", help="start EduStudio, the local React + FastAPI authoring app")
    p.add_argument("--course", action="append", help="course folder (repeatable); default: the current course")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT} (course apps use 8501)")
    p.add_argument("--edit", action="store_true", help="allow creating and editing projects")
    p.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    p.add_argument(
        "--library",
        help=f"workspace folder for My courses (default: ${LIBRARY_ENV} or ~/Course Kit)",
    )
    p.set_defaults(func=cmd_studio)
