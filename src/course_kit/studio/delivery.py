"""Package single-lesson courses for Streamlit and upload a reviewed one to an empty GitHub repository."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from course_kit.studio.class_setup import APP, PLAYER

FILES = (
    "cloud/requirements.txt",
    "cloud/streamlit_app.py",
    "streamlit_app.py",
    "content/course.json",
    "content/submissions.json",
    "content/part01/lesson.json",
    "content/part01/narration/S01.json",
    "assets/video/part01/S01.mp4",
    "assets/captions/part01/S01.vtt",
    "assets/captions/part01/S01_timing.json",
)


def destination(repo):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}", repo) or repo.endswith(
        ".git"
    ):
        raise ValueError("Enter the GitHub owner and repository as owner/course-name.")
    return "https://github.com/" + repo


def snapshot(root, repo):
    data = _files(root)
    digest = hashlib.sha256(destination(repo).encode())
    for name, value in data.items():
        digest.update(name.encode())
        digest.update(hashlib.sha256(value).digest())
    return digest.hexdigest(), data


def _files(root, *, portable=False):
    data = {}
    from course_kit.hosting import MANIFEST, remote
    from course_kit.registry import load_part

    names = FILES
    if (root / MANIFEST).is_file():
        remote(root, load_part("part01", root).chapter("S01"), check=True)
        names = tuple(name for name in FILES if not name.endswith(".mp4")) + (MANIFEST,)
    if portable:
        if not (root / "streamlit_app.py").is_file() or (root / "streamlit_app.py").is_symlink():
            raise ValueError("Select a standard Quick lesson.")
        if (root / "streamlit_app.py").read_text(encoding="utf-8") not in (APP, PLAYER):
            raise ValueError("Custom course players require the full deployment guide.")
        names = tuple(name for name in names if not name.startswith("cloud/") and name != "streamlit_app.py")
        if not (root / "content/submissions.json").exists():
            names = tuple(name for name in names if name != "content/submissions.json")
        if not (root / MANIFEST).exists() and not any(
            (root / name).exists() for name in names if name.startswith("assets/")
        ):
            names = tuple(name for name in names if not name.startswith("assets/"))
    for name in names:
        path = root / name
        if not path.is_file() or path.resolve() != root.resolve() / name or not path.stat().st_size:
            raise ValueError(f"Prepare cloud files and render the lesson first. Check {name}.")
        if path.stat().st_size >= 100_000_000:
            raise ValueError("This file is too large for the small demo upload. Use external media hosting.")
        content = path.read_bytes()
        if name == "streamlit_app.py" and content.decode().replace("\r\n", "\n") != APP:
            raise ValueError("First upload supports a standard Quick classroom only. Use the deployment guide.")
        if name.endswith((".txt", ".py", ".json")) and re.search(
            rb"(?i)(postgres(?:ql)?://|https?://[^/\s]+@|sb_secret_|BEGIN PRIVATE KEY)", content
        ):
            raise ValueError(f"Check {name} for credentials before publication.")
        data[name] = content

    lesson = json.loads(data["content/course.json"])
    if list(lesson["parts"]) != ["part01"] or len(json.loads(data["content/part01/lesson.json"])["chapters"]) != 1:
        raise ValueError("Use the full publication guide for multi-lesson courses.")
    return data


def _lesson_files(root):
    data = _files(root, portable=True)
    lesson = json.loads(data["content/part01/lesson.json"])
    chapter = lesson["chapters"][0]
    if chapter["id"] != "S01" or chapter.get("exercises"):
        raise ValueError("Use the full deployment guide for custom activities and coding exercises.")
    if "content/submissions.json" not in data:
        prompt = chapter["reflection"]["question"] + " Explain your reasoning."
        data["content/submissions.json"] = json.dumps({"chapters": {"S01": {"prompt": prompt}}}).encode()
    return data


CATALOG_ENTRY = """from pathlib import Path

import streamlit as st
from course_kit.ui.catalog import Course, run_catalog


def activity(activity_id):
    st.text_area("Write your reasoning", key="notes_" + activity_id)


base = Path(__file__).resolve().parents[1] / "courses"
courses = [Course(p, activity, access=ACCESS) for p in sorted(base.glob("lesson-*")) if p.is_dir()]
run_catalog(courses, title="My courses")
"""


def write_package(roots, output, access="guest"):
    """Write one allowlisted course at a time. Never include a teacher's private settings."""
    from zipfile import ZIP_DEFLATED, ZipFile

    from course_kit.deploy_cli import CLASSROOM_RUNTIME, ENTRY

    if not roots or access not in ("guest", "signed_in", "enrolled"):
        raise ValueError("Choose at least one lesson and a valid access level.")
    catalog = len(roots) > 1 or access != "guest"
    seen = set()
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
        for index, root in enumerate(roots, 1):
            data = _lesson_files(root.resolve())
            cid = json.loads(data["content/course.json"])["course_id"]
            if not isinstance(cid, str) or not cid.strip() or cid in seen:
                raise ValueError("Each course must have a distinct course ID.")
            seen.add(cid)
            prefix = f"courses/lesson-{index:04}/" if catalog else ""
            for name, value in data.items():
                archive.writestr(prefix + name, value)
            del data
        if catalog:
            archive.writestr("cloud/streamlit_app.py", CATALOG_ENTRY.replace("ACCESS", repr(access)))
        else:
            archive.writestr("cloud/streamlit_app.py", ENTRY)
            archive.writestr("streamlit_app.py", APP)
        archive.writestr(
            "cloud/requirements.txt",
            CLASSROOM_RUNTIME + "\n",
        )
        archive.writestr(
            "README.md",
            "# Streamlit course\n\nExtract this archive into a private repository. "
            "Select cloud/streamlit_app.py and Python 3.12. The files include answer keys.\n\n"
            f"Access mode is {access}. Guest access allows anonymous practice. "
            "Signed-in or enrolled access needs a configured identity provider and classroom database. "
            "Use the following IDs in the private classroom settings.\n\n"
            + "\n".join(f"- {cid}" for cid in sorted(seen))
            + "\n\n[Classroom setup](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v2.0.1/docs/classroom.md)"
            + " · [Enrollment](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v2.0.1/docs/catalog.md)",
        )
        archive.writestr(".gitignore", ".streamlit/\n.env*\n*.sqlite*\n*.db*\n.venv/\n__pycache__/\n")


def package(root, access="guest"):
    import io

    buf = io.BytesIO()
    write_package([root], buf, access)
    return buf.getvalue()


def git(cwd, *args):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
        capture_output=True,
        timeout=120,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        raise ValueError("Git failed. Check your GitHub access and inspect the repository before retrying.")
    return result.stdout.strip()


def upload(root, repo, approval, *, require_private=False):
    digest, data = snapshot(root, repo)
    if approval != digest:
        raise ValueError("Files changed. Review the upload again.")
    return upload_reviewed(repo, data, require_private=require_private)


def upload_reviewed(repo, data, *, require_private=False):
    """First upload from an approved snapshot; never copy the author's Git history."""
    remote = destination(repo) + ".git"
    if require_private:
        # Git transport does not expose visibility. Require an authenticated metadata check.
        try:
            result = subprocess.run(
                ["gh", "repo", "view", repo, "--json", "visibility,nameWithOwner"],
                env=dict(os.environ, GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_DEBUG=""),
                capture_output=True,
                check=True,
                text=True,
                timeout=30,
            )
            identity = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            raise ValueError("Sign in with gh auth login to verify repository privacy, or use the ZIP.") from None
        if identity.get("visibility") != "PRIVATE" or identity.get("nameWithOwner", "").lower() != repo.lower():
            raise ValueError("The destination must be the verified private GitHub repository.")
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        if git(folder, "ls-remote", "--heads", remote):
            raise ValueError("This repository already has branches. Use an empty repository.")
        git(folder, "init", "-b", "main")
        for name, value in data.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        git(folder, "add", "-f", "--", *data)
        git(
            folder,
            "-c",
            "user.name=Course Studio",
            "-c",
            "user.email=studio@example.invalid",
            "commit",
            "-m",
            "Publish reviewed lesson",
        )
        head = git(folder, "rev-parse", "HEAD")
        git(folder, "push", "--force-with-lease=refs/heads/main:", remote, "HEAD:refs/heads/main")
        if git(folder, "ls-remote", remote, "refs/heads/main").split()[:1] != [head]:
            raise ValueError("Inspect GitHub before retrying. Could not confirm the remote revision.")
        return head.decode()


def verify_storage(db):
    """Check all three storage tables and roll back the temporary records."""
    from uuid import uuid4

    class Verified(Exception):
        pass

    key = uuid4().hex
    try:
        with db.transaction() as conn:

            def execute(sql, *args):
                return db.execute(conn, sql, args)

            execute(
                "INSERT INTO kit_work VALUES (?,?,?,?,?,?,?,?)",
                key,
                "test",
                "learner",
                "one",
                "reflection",
                "v1",
                "ok",
                "2026-01-01",
            )
            execute(
                "INSERT INTO kit_feedback VALUES (?,?,?,?,?,?,?,?,?)",
                key,
                "test",
                "learner",
                "one",
                "test",
                "teacher",
                "ok",
                "ok",
                "2026-01-01",
            )
            execute("INSERT INTO kit_progress VALUES (?,?,?,?,?)", key, "test", "learner", "S01", 1)
            row = execute(
                "SELECT count(*) FROM kit_work JOIN kit_feedback USING(course,issuer,subject,work_id) "
                "JOIN kit_progress USING(course,issuer,subject) WHERE course=? AND done=1",
                key,
            ).fetchone()
            if row[0] != 1:
                raise ValueError("Check database permissions.")
            raise Verified
    except Verified:
        return
    raise ValueError("Could not verify storage.")
