"""Publish public videos under content-addressed keys. Keep captions and timing in Git."""

import json
import re
import subprocess
from urllib.parse import urlsplit

from .distribution import digest, verify
from .registry import available_parts, load_part, project_root

MANIFEST = "content/hosted-videos.json"


def public_url(base):
    url = urlsplit(base)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or any(c.isspace() for c in base)
    ):
        raise ValueError("Provide a public HTTPS base URL without credentials or query parameters.")
    return base.rstrip("/")


def remote(root, ch, *, check=False):
    path = root / MANIFEST
    if not path.exists():
        return None
    if path.resolve() != root.resolve() / MANIFEST:
        raise ValueError("Use a regular media manifest.")
    entry = json.loads(path.read_text(encoding="utf-8"))[f"{ch.part_id}/{ch.id}"]
    url = public_url(entry["url"])
    if check and (
        digest(ch.caption_path) != entry["captions"]
        or digest(ch.timing_path) != entry["timing"]
        or (ch.video_path.exists() and digest(ch.video_path) != entry["video"])
    ):
        raise ValueError("Media changed. Publish the new video revision first.")
    return url


def publish(root, bucket, base, apply=False):
    from .deploy_cli import _write

    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket):
        raise ValueError("Use a bucket name without a path.")
    base = public_url(base)
    entries = {}
    for part in available_parts(root):
        for ch in load_part(part, root).chapters:
            paths = ch.video_path, ch.caption_path, ch.timing_path
            if any(
                not p.is_file() or not p.stat().st_size or not p.resolve().is_relative_to(root.resolve()) for p in paths
            ):
                raise ValueError("Render videos, captions and timings inside the course first.")
            sha = digest(ch.video_path)
            key = f"course-kit/{sha}.mp4"
            url = f"{base}/{key}"
            entries[f"{part}/{ch.id}"] = dict(
                url=url, video=sha, captions=digest(ch.caption_path), timing=digest(ch.timing_path)
            )
            print(f"{part}/{ch.id} · {ch.video_path.stat().st_size:,} bytes → s3://{bucket}/{key}")
            if apply:
                target = f"s3://{bucket}/{key}"
                subprocess.run(
                    [
                        "aws",
                        "s3",
                        "cp",
                        str(ch.video_path),
                        target,
                        "--content-type",
                        "video/mp4",
                        "--no-follow-symlinks",
                        "--only-show-errors",
                    ],
                    check=True,
                )
                verify(ch.video_path, url)
                if digest(ch.video_path) != sha:
                    raise ValueError("Video changed during upload.")
    if apply:
        _write(root / MANIFEST, json.dumps(entries, indent=2) + "\n")
    else:
        print("Preview only. Use --apply to upload public videos and verify by downloading them.")


def command(args):
    publish(project_root(), args.bucket, args.base, args.apply)
    return 0
