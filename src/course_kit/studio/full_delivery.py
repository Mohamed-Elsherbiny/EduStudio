"""Reviewed runtime-only publication plans for standard factory-generated courses."""

import ast
import hashlib
import io
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

MAX_FILE = 100_000_000  # GitHub's file limit; use external hosting for larger MP4s.
MAX_TOTAL = 250_000_000  # Bound memory for review, ZIP and first upload.
ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]*")
LAB = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\.ui\.labs")
PRIVATE = re.compile(r"(?i)(^\.env(?:\.|$)|^secrets?\.toml$|^grading-plan\.json$|\.(?:sqlite3?|db|pem|key|p12)$)")
SECRET = re.compile(
    rb"(?i)(postgres(?:ql)?://|https?://[^/\s]+@|sb_secret_|gh[pousr]_[a-z0-9]{20,}|"
    rb"github_pat_|BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY)"
)
TEXT = {".py", ".json", ".toml", ".txt", ".csv", ".tsv", ".md", ".yaml", ".yml", ".svg", ".vtt"}
DATA = TEXT | {".npy", ".npz", ".mat", ".parquet", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf"}


def _regular(root, name):
    path = root / name
    if not path.is_file() or path.resolve() != root / name:
        raise ValueError(f"Missing or nonregular runtime file: {name}")
    return path


def _json(root, name):
    return json.loads(_regular(root, name).read_text(encoding="utf-8"))


def _identity(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid part or chapter ID.")
    return value


def chapters(root):
    """Check that all planned chapters exist. Return ordered (part, chapter) IDs."""
    root = root.resolve()
    course = _json(root, "content/course.json")
    parts = course.get("parts")
    if not isinstance(parts, dict) or not parts or not course.get("course_id"):
        raise ValueError("Course needs a stable ID and at least one part.")
    built = []
    for part in parts:
        _identity(part)
        lesson = _json(root, f"content/{part}/lesson.json")
        if not lesson.get("chapters"):
            raise ValueError(f"Complete the outline for {part} first.")
        built.extend((part, _identity(ch["id"])) for ch in lesson["chapters"])
    if len(set(built)) != len(built):
        raise ValueError("Duplicate chapter IDs within a part.")
    if (root / "docs/course_outline.json").exists():
        outline = _json(root, "docs/course_outline.json")
        planned = [(_identity(part["id"]), _identity(ch["id"])) for part in outline["parts"] for ch in part["chapters"]]
        if planned != built:
            raise ValueError("The course outline is incomplete or changed. Build the remaining chapters first.")
    return built


def assessment_items(root):
    """Only real, submit-enabled activities; practice quizzes are not graded submissions."""
    root = Path(root).resolve()
    reflections = {}
    if (root / "content/submissions.json").exists():
        reflections = _json(root, "content/submissions.json")["chapters"]
    items = {}
    for part in _json(root, "content/course.json")["parts"]:
        for ch in _json(root, f"content/{_identity(part)}/lesson.json")["chapters"]:
            chapter = _identity(ch["id"])
            base = f"{part}/{chapter}"
            title = ch.get("title", chapter)
            if reflections.get(chapter, {}).get("prompt"):
                items[base + "/reflection"] = title + " · Reflection"
            for ex in ch.get("exercises", []):
                items[base + "/code/" + _identity(ex["id"])] = title + " · " + ex.get("title", ex["id"])
    return items


def equal_weights(items):
    """Distribute 10000 basis points without a rounding remainder."""
    if not items or len(items) > 10000 or len(set(items)) != len(items):
        raise ValueError("Select distinct assessed activities.")
    weight, remainder = divmod(10000, len(items))
    return {item: (weight + (index < remainder)) / 100 for index, item in enumerate(items)}


def renderer(root):
    """Recognize the generated template; never import or rewrite arbitrary custom apps."""
    tree = ast.parse(_regular(root, "streamlit_app.py").read_text(encoding="utf-8"))
    body = tree.body
    if ast.get_docstring(tree):
        body = body[1:]
    modules = []
    allowed = {
        ("course_kit.classroom.ui", "classroom_hooks"),
        ("course_kit.registry", "load_course"),
        ("course_kit.ui.app", "run"),
    }
    for node in body[:-1]:
        if not isinstance(node, ast.ImportFrom) or node.level or len(node.names) != 1 or node.names[0].asname:
            raise ValueError("Custom entry point needs the advanced deployment guide.")
        name = node.names[0].name
        if name == "render_lab" and LAB.fullmatch(node.module or ""):
            modules.append(node.module)
        elif (node.module, name) not in allowed:
            raise ValueError("Custom entry point needs the advanced deployment guide.")
    accepted = (
        "run(render_lab)",
        "run(render_lab, hooks=classroom_hooks(load_course()))",
    )
    if (
        len(modules) != 1
        or not body
        or ast.dump(body[-1]) not in {ast.dump(ast.parse(call).body[0]) for call in accepted}
    ):
        raise ValueError("Use the standard generated course entry point or advanced deployment guide.")
    _regular(root, "src/" + modules[0].replace(".", "/") + ".py")
    return modules[0]


def _walk(root, folder, allowed):
    base = root / folder
    if not base.exists() and not base.is_symlink():
        return []
    if not base.is_dir() or base.resolve() != root / folder:
        raise ValueError(f"Use a regular {folder} directory.")
    names = []
    for path in sorted(base.rglob("*")):
        relative = path.relative_to(root)
        if path.is_symlink():
            raise ValueError(f"Remove symlink from runtime files: {relative.as_posix()}")
        if any(part in {"__pycache__", ".git", ".streamlit"} for part in relative.parts):
            if ".streamlit" in relative.parts or ".git" in relative.parts:
                raise ValueError("Private settings or nested Git found in runtime files.")
            continue
        if path.is_dir():
            continue
        if PRIVATE.search(path.name):
            raise ValueError(f"Private file in runtime folder: {relative.as_posix()}")
        if path.suffix.lower() in allowed:
            names.append(relative.as_posix())
    return names


def _media(root, pairs):
    manifest = root / "content/hosted-videos.json"
    hosted = _json(root, "content/hosted-videos.json") if manifest.exists() else None
    if hosted is not None and set(hosted) != {f"{p}/{c}" for p, c in pairs}:
        raise ValueError("Hosted video manifest must cover the complete course.")
    names = []
    for part, chapter in pairs:
        video = f"assets/video/{part}/{chapter}.mp4"
        vtt = f"assets/captions/{part}/{chapter}.vtt"
        timing = f"assets/captions/{part}/{chapter}_timing.json"
        if hosted is not None:
            entry = hosted[f"{part}/{chapter}"]
            url = urlsplit(entry["url"])
            if (
                url.scheme != "https"
                or not url.hostname
                or url.username is not None
                or url.query
                or url.fragment
                or any(c.isspace() for c in entry["url"])
            ):
                raise ValueError("Use a public HTTPS video URL without credentials or signed parameters.")
            files = [(vtt, "captions"), (timing, "timing")]
            if (root / video).exists():
                files.append((video, "video"))
            for name, key in files:
                with _regular(root, name).open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != entry[key]:
                        raise ValueError("Video manifest is stale. Republish media before uploading.")
            names.extend([vtt, timing])
        elif any((root / p).exists() for p in (video, vtt, timing)):
            # An entirely text-only chapter is valid, an incomplete video is not.
            for name in (video, vtt, timing):
                if not _regular(root, name).stat().st_size:
                    raise ValueError(f"Empty media file: {name}")
            names.extend([video, vtt, timing])
    return names


def snapshot(root, access, repository=None):
    """Read/scan a bounded runtime package, bind it to an access policy and, for an upload, a destination."""
    root = Path(root).resolve()
    if access not in {"guest", "signed_in", "enrolled"}:
        raise ValueError("Choose guest, signed-in or enrolled access.")
    if repository is not None and not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Use owner/repository.")
    pairs = chapters(root)
    module = renderer(root)
    names = set(_walk(root, "content", {".json"}) + _walk(root, "src", DATA) + _walk(root, "data", DATA))
    names.update(_walk(root, "assets", {".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp"}))
    names.update(_media(root, pairs))
    names.add("cloud/requirements.txt")
    data = {}
    total = 0
    for name in sorted(names):
        path = _regular(root, name)
        size = path.stat().st_size
        if size >= MAX_FILE or total + size > MAX_TOTAL:
            raise ValueError(
                "Runtime package is too large. Host videos externally or use the advanced publication guide."
            )
        with path.open("rb") as stream:
            value = stream.read(MAX_FILE + 1)
        if len(value) != size:
            raise ValueError("Runtime file changed during review. Preview again.")
        if path.suffix.lower() in TEXT and SECRET.search(value):
            raise ValueError(f"Possible credential in {name}. Review and remove it before publication.")
        total += len(value)
        data[name] = value
    requirements = data["cloud/requirements.txt"].decode("utf-8")
    if not requirements.startswith("# Generated by course-kit deploy prepare from uv.lock"):
        raise ValueError("Prepare the managed runtime requirements from the lock file first.")
    if any(line.startswith(("-e ", ".", "/")) or "file://" in line for line in requirements.splitlines()):
        raise ValueError("Runtime requirements cannot point to local files.")
    if not re.search(r"^manim-course-kit(?:[= @\[])", requirements, re.M | re.I):
        raise ValueError("Runtime dependencies must include the course kit.")
    if access != "guest" and not all(
        re.search(rf"^{name}(?:==|\[)", requirements, re.M | re.I) for name in ("psycopg", "authlib")
    ):
        raise ValueError("Restricted courses need the classroom runtime dependencies. Refresh the lock and profile.")
    data["cloud/streamlit_app.py"] = (
        "from pathlib import Path\n"
        "import sys\n"
        "root = Path(__file__).resolve().parents[1]\n"
        "sys.path[:0] = [str(root / 'src'), str(root)]\n"
        "from course_kit.registry import course_context\n"
        "from course_kit.ui.catalog import Course, run_catalog\n"
        "with course_context(root):\n"
        f"    from {module} import render_lab\n"
        f"    run_catalog([Course(root, render_lab, access={access!r})])\n"
    ).encode()
    data["README.md"] = (
        "# Course deployment\n\n"
        "Select cloud/streamlit_app.py and Python 3.12 in Community Cloud.\n"
        f"Course has {len(pairs)} chapters; access: {access}.\n"
        "Keep this repository private. Course practice tests/answers are not confidential exams.\n"
        "For restricted access, configure the classroom database, identity provider and enrollment "
        "in Streamlit Secrets.\n"
        "Never add private settings, student records, or external grading plans here.\n"
    ).encode()
    data[".gitignore"] = b".streamlit/\n.env*\n*.sqlite*\n*.db*\n.venv/\n__pycache__/\n"
    digest = hashlib.sha256(json.dumps([repository, access], separators=(",", ":")).encode())
    for name, value in sorted(data.items()):
        digest.update(name.encode())
        digest.update(hashlib.sha256(value).digest())
    return digest.hexdigest(), data


def package(data):
    """The reviewed byte snapshot, no extra authoring or private files."""
    output = io.BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=1) as archive:
        for name, value in data.items():
            archive.writestr(name, value)
    return output.getvalue()


def shared_snapshot(roots, access, repository=None):
    """Build a new trusted-team catalog with one shared, exactly matching runtime profile.

    No existing catalog or database is modified. Reuse snapshot's allowlist and scan
    for each course, retain distinct course identities, and isolate module namespaces.
    """
    if len(roots) < 2:
        raise ValueError("Select at least two generated course folders.")
    payload = {}
    seen = set()
    requirements = None
    entries = []
    total = 0
    for index, root in enumerate(roots, 1):
        root = Path(root).resolve()
        _, data = snapshot(root, access, repository)
        cid = json.loads(data["content/course.json"])["course_id"]
        if not isinstance(cid, str) or not cid.strip() or cid in seen:
            raise ValueError("Each course must have a distinct course ID.")
        seen.add(cid)
        current = data["cloud/requirements.txt"]
        if requirements is not None and current != requirements:
            raise ValueError("Courses must have the same locked runtime requirements. Reconcile them first.")
        requirements = current
        folder = f"courses/course_{index:04}"
        modules = folder.replace("/", ".") + ".src." + renderer(root)
        entries.append(
            f"[[courses]]\nroot = {json.dumps(folder)}\nlabs = {json.dumps(modules)}\naccess = {json.dumps(access)}"
        )
        for name, value in data.items():
            if name.startswith(("content/", "src/", "assets/", "data/")):
                total += len(value)
                if total > MAX_TOTAL:
                    raise ValueError("Shared runtime package is too large. Host eligible videos separately.")
                payload[f"{folder}/{name}"] = value
    payload["requirements.txt"] = requirements
    payload["catalog.toml"] = ('title = "My courses"\n\n' + "\n\n".join(entries) + "\n").encode()
    payload["streamlit_app.py"] = (
        b"from pathlib import Path\n"
        b"from course_kit.ui.catalog import run_manifest\n"
        b"run_manifest(Path(__file__).with_name('catalog.toml'))\n"
    )
    payload[".gitignore"] = b".streamlit/\n.env*\n*.sqlite*\n*.db*\n.venv/\n__pycache__/\n"
    payload["README.md"] = (
        b"# Shared classroom portal\n\nDeploy streamlit_app.py with Python 3.12. "
        b"Only use trusted course code; all labs share the server process.\n"
        b"For restricted access, configure course-scoped identities in private Streamlit Secrets once. "
        b"Do not commit private settings or student records.\n"
        b"Verify both courses and their lab imports locally before deployment.\n"
    )
    digest = hashlib.sha256(json.dumps([repository, access, "shared"], separators=(",", ":")).encode())
    for name, value in sorted(payload.items()):
        digest.update(name.encode())
        digest.update(hashlib.sha256(value).digest())
    return digest.hexdigest(), payload
