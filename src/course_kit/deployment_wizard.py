"""Read-only deployment target checks and redacted owner-attested receipts."""

import re
from urllib.parse import parse_qsl, unquote, urlsplit

PROJECT = re.compile(r"[a-z0-9]{20}")
HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?")
SHA = re.compile(r"[0-9a-f]{40}")
REPO = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
APP = re.compile(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.streamlit\.app")

GUEST_CHECKS = (
    "Hosted revision and build verified",
    "App visibility and anonymous access verified",
    "Lesson, captions (if present) and practice work",
)
CLASSROOM_CHECKS = (
    "Database schema and target verified",
    "Callback, sign-in, instructor and enrollment verified",
    "Learner A submits and sees saved work after restart",
    "Learner B cannot read A's answers",
    "Reviewer returns feedback and A sees it",
    "Recovery rehearsed on a separate database",
)


def database_target(location: str, expected: str) -> str:
    """Check a direct/pooler Supabase ref or an explicit PostgreSQL hostname.

    Never connect or return credentials. Reject URI options that can silently
    redirect the connection (including libpq service or host overrides).
    """
    try:
        uri = urlsplit(location)
        host = uri.hostname or ""
        if uri.scheme not in ("postgres", "postgresql") or not HOST.fullmatch(host):
            raise ValueError
        if uri.fragment or any(
            key not in {"sslmode", "connect_timeout", "application_name"}
            for key, _value in parse_qsl(uri.query, strict_parsing=True)
        ):
            raise ValueError
        # Reject unescaped multi-host authorities and malformed ports.
        if "," in uri.netloc or uri.port == 0:
            raise ValueError
        if PROJECT.fullmatch(expected):
            direct = host == f"db.{expected}.supabase.co"
            pooler = host.endswith(".pooler.supabase.com") and unquote(uri.username or "").endswith("." + expected)
            if not (direct or pooler):
                raise ValueError
            return expected
        if not HOST.fullmatch(expected) or host != expected:
            raise ValueError
        # A Supabase pooler hostname is shared across projects; a ref is required.
        if host.endswith(".pooler.supabase.com") or (host.startswith("db.") and host.endswith(".supabase.co")):
            raise ValueError
        return host
    except (ValueError, TypeError):
        raise ValueError(
            "Database target mismatch or unsupported connection options. Use the exact project ref "
            "or a dedicated PostgreSQL hostname and check the private connection settings."
        ) from None


def receipt(*, access, url, repository, branch, expected_sha, observed_sha, checks):
    """Produce a receipt for manual owner checks; never assert live verification."""
    if access not in ("guest", "classroom") or not APP.fullmatch(url) or not REPO.fullmatch(repository):
        raise ValueError("Check access mode, app URL and repository.")
    if not SHA.fullmatch(expected_sha) or not SHA.fullmatch(observed_sha):
        raise ValueError("Enter both full 40-character Git commit SHAs.")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}", branch) or ".." in branch:
        raise ValueError("Enter a valid branch name.")
    required = GUEST_CHECKS + (CLASSROOM_CHECKS if access == "classroom" else ())
    completed = {label: checks.get(label) is True for label in required}
    ready = expected_sha == observed_sha and all(completed.values())
    return {
        "format": 1,
        "evidence": "manual_owner_attestation",
        "access": access,
        "url": url,
        "repository": repository,
        "branch": branch,
        "expected_sha": expected_sha,
        "observed_sha": observed_sha,
        "checks": completed,
        "status": "owner_confirmed" if ready else "pending",
    }
