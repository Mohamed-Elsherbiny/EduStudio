"""Explicit, redacted author-side provider provisioning; no network on import."""

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from course_kit.deployment_wizard import PROJECT

REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}")
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")


def fingerprint(*values):
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def _gh(*args):
    try:
        # Never pass tokens via argv, show subprocess output, or allow prompts in Studio.
        result = subprocess.run(
            ["gh", *args],
            env=dict(os.environ, GH_HOST="github.com", GH_PROMPT_DISABLED="1", GH_DEBUG=""),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=60,
            check=True,
        )
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError("GitHub request failed. Check your connection and destination before retrying.") from None


def github_account(run=_gh):
    """Reuse the active official GitHub CLI connection without reading its token."""
    try:
        login = json.loads(run("api", "--hostname", "github.com", "user"))["login"]
        if not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", login):
            raise ValueError
        return login
    except (ValueError, KeyError, TypeError):
        raise ValueError("Connect GitHub using the official GitHub CLI sign-in first.") from None


def repository_plan(login, repository):
    if not REPOSITORY.fullmatch(repository) or repository.lower().endswith(".git"):
        raise ValueError("Enter a GitHub owner/repository name.")
    return fingerprint("github-private-empty", login, repository)


def create_repository(login, repository, approval, *, run=_gh):
    """Create only an approved empty private repository, then verify its identity."""
    if approval != repository_plan(login, repository) or github_account(run) != login:
        raise ValueError("GitHub account or destination changed. Review again.")
    # No --push, clone, README or force. Existing names fail rather than being adopted.
    run("repo", "create", repository, "--private")
    try:
        result = json.loads(run("repo", "view", repository, "--json", "nameWithOwner,visibility"))
        if result["visibility"] != "PRIVATE" or result["nameWithOwner"].lower() != repository.lower():
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError("Repository creation could not be verified. Inspect GitHub before retrying.") from None
    return result["nameWithOwner"]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Do not forward management credentials to another origin.


def management_request(token, method, path, body=None):
    if not token or any(c.isspace() for c in token) or path not in {"/v1/projects", "/v1/organizations"}:
        raise ValueError("Connect a scoped Supabase management token first.")
    request = Request(
        "https://api.supabase.com" + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        method=method,
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=30) as response:
            return json.loads(response.read(2_000_001))
    except (URLError, OSError, ValueError):
        # Provider bodies can contain secrets. Never include them, never retry writes automatically.
        raise ValueError("Supabase request failed. Check the dashboard before retrying; no automatic retry.") from None


def organizations(token, request=management_request):
    try:
        rows = request(token, "GET", "/v1/organizations")
        if not isinstance(rows, list):
            raise ValueError
        return sorted({row["slug"] for row in rows if SLUG.fullmatch(row["slug"])})
    except (ValueError, KeyError, TypeError):
        raise ValueError("Could not verify Supabase organizations. Check token permissions.") from None


@dataclass(frozen=True)
class ProjectPlan:
    organization: str
    name: str
    region: str
    app_url: str

    def digest(self):
        from course_kit.deployment_wizard import APP

        # A new isolated project only; never modify a project selected by a name.
        if not SLUG.fullmatch(self.organization) or not SLUG.fullmatch(self.name):
            raise ValueError("Choose a valid organization and new project name.")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z]+)+-[0-9]", self.region) or not APP.fullmatch(self.app_url):
            raise ValueError("Choose a valid provider region and Community Cloud app URL.")
        return fingerprint("supabase-new-project", self.organization, self.name, self.region, self.app_url)


def create_project(plan, approval, token, password, *, request=management_request):
    """Create a fresh project only after approval. No schema or existing project mutations."""
    if plan.digest() != approval:
        raise ValueError("Project target changed. Review again.")
    if len(password) < 20 or any(c.isspace() for c in password):
        raise ValueError("Choose a unique database password of at least 20 characters.")
    if plan.organization not in organizations(token, request):
        raise ValueError("Organization is no longer available. Review the connection.")
    rows = request(token, "GET", "/v1/projects")
    if not isinstance(rows, list) or not all(
        isinstance(row, dict) and isinstance(row.get("name"), str) and isinstance(row.get("organization_slug"), str)
        for row in rows
    ):
        raise ValueError("Could not check existing project names. Inspect the dashboard.")
    if any(row["organization_slug"] == plan.organization and row["name"] == plan.name for row in rows):
        raise ValueError("A project with this name exists. Inspect it in Supabase; it was not adopted or changed.")
    response = request(
        token,
        "POST",
        "/v1/projects",
        {
            "organization_slug": plan.organization,
            "name": plan.name,
            "region": plan.region,
            "db_pass": password,
            "auth_site_url": plan.app_url,
        },
    )
    try:
        ref = response["ref"]
        if (
            not PROJECT.fullmatch(ref)
            or response["organization_slug"] != plan.organization
            or response["name"] != plan.name
            or response["region"] != plan.region
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise ValueError("Creation could not be verified. Inspect Supabase before retrying.") from None
    return ref
