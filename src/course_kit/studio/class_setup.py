"""Upgrade a standard single lesson to a classroom app."""

import json
import subprocess
import tempfile
from pathlib import Path

from course_kit.lesson_builder import PLAYER

PROJECT = """[project]
name = "classroom-lesson"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "manim-course-kit[classroom] @ git+https://github.com/Mohamed-Elsherbiny/manim-course-kit.git@v2.0.1"
]
"""
APP = PLAYER.replace(
    "run(activity)",
    """from course_kit.classroom.ui import classroom_hooks
from course_kit.registry import load_course

from course_kit.ui.extensions import AppHooks

course = load_course()
hooks = classroom_hooks(course)
if hooks.classroom_access is None:
    hooks = AppHooks(classroom_access=(course.course_id, None, "anonymous"))
run(activity, hooks=hooks)""",
)
IGNORE = """.streamlit/
.env*
*.sqlite*
*.db*
.venv/
__pycache__/
build/
*.zip
assets/audio/
models/
"""


def proposal(root):
    root = Path(root)
    if (root / "content").is_symlink():
        raise ValueError("Choose a regular content directory.")
    lesson = json.loads((root / "content/part01/lesson.json").read_text(encoding="utf-8"))
    question = lesson["chapters"][0]["reflection"]["question"]
    prompt = {
        "chapters": {"S01": {"prompt": question + " Explain your reasoning.", "criteria": ["Justify your answer."]}}
    }
    files = {
        "pyproject.toml": PROJECT,
        ".gitignore": IGNORE,
        "content/submissions.json": json.dumps(prompt, indent=2) + "\n",
        "streamlit_app.py": APP,
    }
    changes = {}
    for name, value in files.items():
        path = root / name
        if path.is_symlink():
            raise ValueError("Use regular project files.")
        if path.exists():
            old = path.read_text(encoding="utf-8")
            if old == value:
                continue
            if name != "streamlit_app.py" or old != PLAYER:
                raise ValueError(f"Custom {name} preserved. Use the advanced deployment guide.")
        changes[name] = value
    lock = root / "uv.lock"
    if lock.is_symlink() or (lock.exists() and changes):
        raise ValueError("Existing lock file preserved. Review this project manually.")
    if not lock.exists():
        changes["uv.lock"] = "Resolve pinned classroom dependencies with uv"
    return changes


def apply(root, expected):
    if not expected or proposal(root) != expected:
        raise ValueError("Project changed. Preview setup again.")
    with tempfile.TemporaryDirectory() as work:
        stage = Path(work)
        (stage / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
        try:
            subprocess.run(["uv", "lock", "--no-config"], cwd=stage, capture_output=True, timeout=180, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Could not lock dependencies. Check uv, Git and internet access, then retry.") from exc
        lock = (stage / "uv.lock").read_text(encoding="utf-8")
    if proposal(root) != expected:
        raise ValueError("Project changed during setup. Preview again.")
    created = []
    try:
        for name, value in expected.items():
            if name == "streamlit_app.py":
                continue
            path = root / name
            with path.open("x", encoding="utf-8") as f:
                created.append(path)
                f.write(lock if name == "uv.lock" else value)
        if "streamlit_app.py" in expected:
            from course_kit.deploy_cli import _write

            _write(root / "streamlit_app.py", APP)
    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise
