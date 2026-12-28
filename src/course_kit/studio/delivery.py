"""Publish a reviewed Quick course to an empty GitHub repository."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import streamlit as st

from course_kit.registry import load_course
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

    from course_kit.deploy_cli import ENTRY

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
            "manim-course-kit[classroom] @ git+https://github.com/Mohamed-Elsherbiny/manim-course-kit.git@v2.0.1\n",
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


def package_panel(root):
    with st.expander("Download a Streamlit app"):
        st.caption("Includes the lesson and answer keys. Keep restricted material in a private repository.")
        if st.checkbox("Prepare Streamlit ZIP", key="portable_" + str(root)):
            access = st.selectbox(
                "Who can open the lesson?",
                ["guest", "signed_in", "enrolled"],
                format_func={
                    "guest": "Anyone with the link",
                    "signed_in": "Signed-in users",
                    "enrolled": "Enrolled learners and reviewers",
                }.get,
                key="zip_access_" + str(root),
            )
            try:
                payload = package(root, access)
            except (OSError, ValueError, KeyError, TypeError):
                st.warning("Check the Quick lesson structure and media. Use external hosting for MP4s over 100 MB.")
                return
            st.download_button("Download Streamlit app", payload, "streamlit-course.zip", "application/zip")
            st.write("Extract to a repository root. In Community Cloud select Python 3.12 and this file.")
            st.code("cloud/streamlit_app.py")
            if access == "guest":
                st.caption("Leave Secrets empty for guest practice. Configure Classroom to save submissions.")
            else:
                st.caption("Configure sign-in and classroom storage before opening the app. See the included README.")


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


def account(root, url, codes, *, full=False):
    st.subheader("2 · Connect sign-in and storage")
    st.markdown(
        "[Create a Supabase project](https://supabase.com/dashboard/new) or use a separate test project. "
        "Review pricing there. In Connect, copy the PostgreSQL session pooler URI privately."
    )
    from course_kit.studio.connections import supabase_panel

    supabase_panel(root, url)
    created = st.session_state.get("created_project_" + str(root))
    if created:
        st.info("New project reference: " + created + ". Use it below after the provider reports readiness.")
    project = st.text_input("Supabase project reference (optional)", key="provider_" + str(root)).strip()
    if project and not re.fullmatch("[a-z0-9]{20}", project):
        st.warning("Use the 20-character project reference only.")
        return
    if project:
        st.link_button("Open project", f"https://supabase.com/dashboard/project/{project}")
    cid = json.dumps(load_course(root).course_id)
    if codes:
        from course_kit.studio.connections import private_settings_panel

        private_settings_panel(root, project, quick=not full)
    if codes:
        st.caption(
            "Provision test users first. Set the email template to show the code. Use the teacher’s Auth user ID."
        )
        ref = project or "PROJECT_REF"
        auth = ""
        provider = f'[classroom.email_codes]\nproject = "{ref}"\npublishable_key = "REPLACE_WITH_PUBLISHABLE_KEY"\n'
        issuer = f"https://{ref}.supabase.co/auth/v1"
    else:
        issuer = "https://accounts.google.com"
        provider = ""
        st.markdown(
            "[Register a Google web client](https://console.cloud.google.com/apis/credentials) with this redirect URI."
        )
        st.code(url + "/oauth2callback")
        auth = f'''[auth]
redirect_uri = "{url}/oauth2callback"
cookie_secret = "REPLACE_WITH_RANDOM_SECRET"
client_id = "REPLACE_WITH_CLIENT_ID"
client_secret = "REPLACE_WITH_CLIENT_SECRET"
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
'''
    st.caption(
        "Replace placeholders privately in .streamlit/secrets.toml outside version control. "
        "Copy settings into Streamlit Secrets separately. Use the verified teacher subject, never an email."
    )
    st.code(
        auth
        + f'''[classroom]
database_url = "REPLACE_WITH_POSTGRES_URI"
{provider}
[[classroom.reviewers.{cid}]]
issuer = "{issuer}"
subject = "REPLACE_WITH_INSTRUCTOR_SUBJECT"

[classroom.courses.{cid}]
save_progress = true
save_drafts = true
navigation_bar = true
pass_percent = 70
edition = "1"'''
        + (
            ""
            if full
            else f"""\n
[classroom.courses.{cid}.weights]
"part01/S01/reflection" = 100"""
        ),
        language="toml",
    )
    if full:
        st.caption("Enrolled mode requires verified student identities; add one entry per student in private settings.")
        st.code(
            f'''[[classroom.courses.{cid}.students]]
issuer = "{issuer}"
subject = "REPLACE_WITH_LEARNER_SUBJECT"
cohort = "Lab A"''',
            language="toml",
        )
        grading_panel(root, cid)
    else:
        st.warning("Quick classrooms allow signed-in learners. Restrict provider access before inviting students.")


def grading_panel(root, cid):
    """Generate an explicit private grading policy; never treat practice quizzes as assessment."""
    from course_kit.classroom.results import policy
    from course_kit.studio.full_delivery import assessment_items, equal_weights

    with st.expander("Configure grades and completion records"):
        try:
            items = assessment_items(root)
        except (ValueError, KeyError, OSError, TypeError):
            st.info("Finish building the course before choosing graded activities.")
            return
        if not items:
            st.info("Add written submissions or coding exercises to enable grading and completion records.")
            return
        selected = st.multiselect(
            "Required graded activities", list(items), format_func=items.get, key=f"assess_{root}"
        )
        if not selected:
            st.caption("No graded activities selected. Learners can still practice and receive feedback.")
            return
        identity = hashlib.sha256(json.dumps([str(root), selected]).encode()).hexdigest()
        weights = {}
        for item, initial in equal_weights(selected).items():
            weights[item] = st.number_input(
                items[item] + " · weight (%)",
                min_value=0.01,
                max_value=100.0,
                value=initial,
                step=0.01,
                key=f"weight_{identity}_{item}",
            )
        threshold = st.slider("Passing grade (%)", 0, 100, 70, key=f"pass_{root}")
        edition = st.text_input("Certificate edition", "1", key=f"edition_{root}").strip()
        try:
            policy({"weights": weights, "pass_percent": threshold})
            if not edition:
                raise ValueError("Enter a nonempty certificate edition.")
        except ValueError as exc:
            st.warning(str(exc))
            return
        st.caption("Replace pass_percent and edition in the course settings above. Append this weights table once.")
        st.code(f"pass_percent = {threshold}\nedition = {json.dumps(edition)}", language="toml")
        st.code(
            f"[classroom.courses.{cid}.weights]\n"
            + "\n".join(f"{json.dumps(item)} = {weight:.2f}" for item, weight in weights.items()),
            language="toml",
        )
        st.caption(
            "A learner receives a printable completion record only after all required items have numeric grades "
            "and the passing threshold is met. This is not a public certificate verification registry."
        )


def deliver(root, url):
    st.subheader("4 · Publish and verify")
    with st.expander("Host large public videos separately"):
        st.caption("Use the AWS CLI on your computer. Video URLs are public. Keep restricted media private.")
        st.code("course-kit media host --bucket YOUR_BUCKET --base https://your-cdn.example --apply")
        st.caption("Run from the course folder. The verified manifest replaces the MP4 in the first upload.")
    st.markdown(
        "For a first Quick classroom, [create an empty GitHub repository](https://github.com/new). "
        "Check its visibility and sign in to Git locally. For updates use the [connected branch guide]"
        "(https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/main/docs/streamlit-cloud.md)."
    )
    repo = st.text_input("GitHub repository", placeholder="owner/course-name", key="repo_" + str(root)).strip()
    from course_kit.studio.connections import github_panel

    github_panel(root, repo)
    if not repo:
        return
    try:
        base = destination(repo)
        if url and st.checkbox("Review first upload", key="review_" + str(root) + repo):
            digest, data = snapshot(root, repo)
            st.caption(
                "This creates main with the listed files, including questions and feedback. "
                "Anyone with repository access can read them. Your local folder stays independent."
            )
            for name, value in data.items():
                with st.expander(f"{name} · {len(value):,} bytes"):
                    if name.endswith(".mp4"):
                        st.video(value)
                    else:
                        st.code(value.decode())
            if st.button("Publish these files to " + repo, key="first_" + digest):
                head = upload(root, repo, digest, require_private=True)
                remember_revision(root, url, repo, "classroom", head)
                st.success("GitHub verified revision " + head)
        st.write("In Community Cloud, choose Create app → Paste GitHub URL. Choose Python 3.12.")
        st.code(base + "/blob/main/cloud/streamlit_app.py")
        st.link_button("Deploy on Streamlit", "https://share.streamlit.io/")
        if url:
            verification_panel(root, url, repo)
    except (ValueError, OSError, subprocess.TimeoutExpired, KeyError) as exc:
        st.warning(
            str(exc)
            if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError)
            else "Check local files and Git access."
        )


def verification_key(root, url, repo, access, *, shared=False):
    return hashlib.sha256(f"{root.resolve()}|{url}|{repo}|{access}|{shared}".encode()).hexdigest()


def remember_revision(root, url, repo, access, head, *, shared=False):
    if url:
        st.session_state["expected_" + verification_key(root, url, repo, access, shared=shared)] = head


def verification_panel(root, url, repo, *, access="classroom", shared=False):
    """Owner-guided hosting handoff. No claim of automated hosting verification."""
    from course_kit.deployment_wizard import CLASSROOM_CHECKS, GUEST_CHECKS, receipt

    st.subheader("5 · Verify before sharing")
    st.caption("Use the test link first. Confirm only checks you performed on the actual hosted revision.")
    st.link_button("Open app for testing", url)
    key = verification_key(root, url, repo, access, shared=shared)
    branch = st.text_input("Deployed GitHub branch", value="main", key="verify_branch_" + key)
    expected = st.text_input("Expected GitHub commit SHA", key="expected_" + key).strip()
    observed = st.text_input("Observed hosted commit SHA", key="observed_" + key).strip()
    identity = hashlib.sha256(f"{key}|{branch}|{expected}|{observed}".encode()).hexdigest()
    if shared and not st.checkbox(
        "Both courses verified at this revision, including access and course isolation", key=identity + "shared"
    ):
        st.info("Check both courses before completing the shared portal receipt.")
        return
    labels = GUEST_CHECKS + (CLASSROOM_CHECKS if access == "classroom" else ())
    checks = {label: st.checkbox(label, key=identity + label) for label in labels}
    if not expected or not observed:
        st.info("Enter the full expected and observed Git SHA to prepare the verification receipt.")
        return
    try:
        result = receipt(
            access=access,
            url=url,
            repository=repo,
            branch=branch,
            expected_sha=expected,
            observed_sha=observed,
            checks=checks,
        )
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.download_button(
        "Download redacted deployment receipt",
        json.dumps(result, indent=2),
        "deployment-receipt.json",
        "application/json",
    )
    if result["status"] == "owner_confirmed":
        st.success("All required hosting checks confirmed by you. Ready to share.")
        st.link_button("Share student link", url)
    else:
        st.warning("Deployment verification pending. Resolve the revision or unchecked items before sharing.")


def deliver_full(root, url, *, classroom):
    """Review a complete generated course, then export or publish the same bytes."""
    from course_kit.studio.full_delivery import package as full_package
    from course_kit.studio.full_delivery import snapshot as full_snapshot

    st.subheader("4 · Publish the complete course")
    st.caption("This includes all built chapters, runtime Python labs and required data. Videos are optional.")
    st.caption("Direct upload requires authenticated Git and GitHub CLI (gh); ZIP export works without them.")
    if classroom:
        access = st.radio(
            "Course access", ["enrolled", "signed_in"], key="full_access_" + str(root),
            format_func={"enrolled": "Only enrolled learners and reviewers", "signed_in": "All signed-in users"}.get,
        )  # fmt: skip
    else:
        access = "guest"
        st.caption("Guest practice requires no account. No classroom records are collected.")
    repo = st.text_input("GitHub repository", key="full_repo_" + str(root), placeholder="owner/course-name").strip()
    from course_kit.studio.connections import github_panel

    github_panel(root, repo)
    if not repo:
        st.markdown("[Create an empty private GitHub repository](https://github.com/new).")
        return
    try:
        base = destination(repo)
        shared = st.checkbox("Create a new shared portal with another generated course", key="full_shared_" + str(root))
        roots = [root]
        if shared:
            st.caption(
                "Use a new private repository for trusted courses with the same runtime dependencies. "
                "Existing hosted portals are not changed by this first-publication flow."
            )
            other = st.text_input("Other generated course folder", key="full_other_" + str(root)).strip()
            if not other:
                return
            roots.append(Path(other).expanduser().resolve())

        def reviewed_snapshot():
            if shared:
                from course_kit.studio.full_delivery import shared_snapshot

                return shared_snapshot(roots, access, repo)
            return full_snapshot(root, access, repo)

        if st.checkbox("Review runtime files for this repository", key="full_review_" + str(root) + repo + access):
            from course_kit.deploy_cli import profile
            from course_kit.validate import validate_course

            problems = [
                problem
                for course in roots
                for problem in validate_course(course) + profile(course, "check", allow_text=True)
            ]
            if problems:
                st.error("Complete the course validation checks before publishing.")
                for problem in problems:
                    st.text(problem)
                return
            digest, payload = reviewed_snapshot()
            st.caption("Only the following files will be exported. Review private content and data before publishing.")
            st.text("\n".join(f"{name} · {len(value):,} bytes" for name, value in sorted(payload.items())))
            st.caption(f"Reviewed snapshot · {digest[:12]}")
            if st.checkbox("Prepare ZIP for manual publication", key="full_zip_" + digest):
                st.download_button(
                    "Download complete Streamlit course ZIP",
                    full_package(payload),
                    "full-course.zip",
                    "application/zip",
                )
            approved = st.checkbox(
                "I reviewed these files and confirmed the destination is a private, empty repository",
                key="full_private_" + digest,
            )
            if st.button("Publish reviewed course to GitHub", key="full_upload_" + digest, disabled=not approved):
                from course_kit.orchestration import active_job

                if any(active_job(str(course)) for course in roots):
                    st.warning("Wait for the running course job to finish and review the files again.")
                    return
                current, data = reviewed_snapshot()
                if current != digest:
                    raise ValueError("Files changed. Review the upload again.")
                head = upload_reviewed(repo, data, require_private=True)
                remember_revision(root, url, repo, "classroom" if classroom else "guest", head, shared=shared)
                st.success("GitHub verified revision " + head)
        st.write("In Community Cloud, select Create app, Python 3.12 and the following entry point.")
        st.code(base + ("/blob/main/streamlit_app.py" if shared else "/blob/main/cloud/streamlit_app.py"))
        if classroom:
            st.caption(
                "Copy the private classroom settings into Community Cloud Secrets before deploying. "
                "For a shared portal, configure course-specific reviewer and enrollment grants for each course."
            )
        st.link_button("Open Streamlit Community Cloud", "https://share.streamlit.io/")
        if url:
            verification_panel(root, url, repo, access="classroom" if classroom else "guest", shared=shared)
    except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as exc:
        st.warning(str(exc) if isinstance(exc, ValueError) and not isinstance(exc, UnicodeError) else
                   "Check the complete course, runtime dependencies and Git access.")  # fmt: skip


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
