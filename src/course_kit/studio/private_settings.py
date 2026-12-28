"""Generate first-time email-code classroom settings without editing TOML by hand."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from uuid import UUID

from course_kit.deployment_wizard import PROJECT, database_target


def _subject(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Use the verified Supabase Auth user ID, not an email address.") from None


def email_settings(course_id, project, location, publishable_key, teacher, students=(), *, weights=None):
    """Build private TOML; the caller must never log or publish its bytes."""
    if not isinstance(course_id, str) or not course_id.strip() or not PROJECT.fullmatch(project):
        raise ValueError("Choose a course and exact Supabase project.")
    database_target(location, project)
    if not re.fullmatch(r"sb_publishable_[\w-]+", publishable_key):
        raise ValueError("Use the project's publishable key, never a service or management token.")
    teacher = _subject(teacher)
    learners = [_subject(value) for value in students]
    if teacher in learners or len(set(learners)) != len(learners):
        raise ValueError("Use distinct instructor and learner identities.")
    if weights:
        from course_kit.classroom.results import policy

        policy({"weights": weights, "pass_percent": 70})
    cid = json.dumps(course_id)
    issuer = json.dumps(f"https://{project}.supabase.co/auth/v1")
    lines = [
        "[classroom]",
        "database_url = " + json.dumps(location),
        "[classroom.email_codes]",
        "project = " + json.dumps(project),
        "publishable_key = " + json.dumps(publishable_key),
        f"[[classroom.reviewers.{cid}]]",
        f"issuer = {issuer}",
        "subject = " + json.dumps(teacher),
        f"[classroom.courses.{cid}]",
        "save_progress = true",
        "save_drafts = true",
        "navigation_bar = true",
        "pass_percent = 70",
        'edition = "1"',
    ]
    for learner in learners:
        lines.extend(
            [f"[[classroom.courses.{cid}.students]]", f"issuer = {issuer}", "subject = " + json.dumps(learner)]
        )
    if weights:
        lines.append(f"[classroom.courses.{cid}.weights]")
        lines.extend(f"{json.dumps(item)} = {weight}" for item, weight in weights.items())
    return ("\n".join(lines) + "\n").encode()


def settings_digest(root, value):
    return hashlib.sha256(str(Path(root).resolve()).encode() + b"\0" + value).hexdigest()


def save_settings(root, value, approval):
    """Create only an ignored, nonexistent file with owner-only permissions (POSIX)."""
    root = Path(root).resolve()
    if approval != settings_digest(root, value):
        raise ValueError("Private settings changed. Review again.")
    folder = root / ".streamlit"
    path = folder / "secrets.toml"
    if folder.is_symlink() or path.exists() or path.is_symlink():
        raise ValueError("Existing private settings are preserved. Use the existing configuration.")
    try:
        check = subprocess.run(
            ["git", "check-ignore", "-q", "--", ".streamlit/secrets.toml"],
            cwd=root,
            capture_output=True,
            timeout=10,
        )
        if check.returncode:
            raise ValueError("Initialize local Git with ignored private settings before saving.")
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink():
            raise ValueError("Use a regular private settings folder.")
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(value)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Could not save private settings. Check the course folder locally.") from None
    return path
