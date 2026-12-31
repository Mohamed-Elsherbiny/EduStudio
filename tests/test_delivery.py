import shutil
import subprocess
from pathlib import Path

import pytest

from course_kit import deploy_cli
from course_kit.studio import delivery


def test_first_upload(tmp_path, monkeypatch):
    root = tmp_path / "lesson"
    shutil.copytree(Path(__file__).resolve().parents[1] / "examples/classroom", root)
    (root / "streamlit_app.py").write_text(delivery.APP, encoding="utf-8")
    (root / "cloud").mkdir()
    (root / "cloud/streamlit_app.py").write_text(deploy_cli.ENTRY, encoding="utf-8")
    shutil.copy(root / "requirements.txt", root / "cloud/requirements.txt")
    (root / ".env").write_text("private")
    with pytest.raises(ValueError):
        delivery.destination("owner/repo?token=private")
    repo = "owner/test"
    remote = tmp_path / "empty.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True)
    monkeypatch.setattr(delivery, "destination", lambda _: str(tmp_path / "empty"))
    digest, data = delivery.snapshot(root, repo)
    assert ".env" not in data
    (root / "content/submissions.json").write_text("{}")
    with pytest.raises(ValueError, match="changed"):
        delivery.upload(root, repo, digest)
    digest, _ = delivery.snapshot(root, repo)
    head = delivery.upload(root, repo, digest)
    assert delivery.git(remote, "rev-parse", "main").decode() == head
    assert set(delivery.git(remote, "ls-tree", "-r", "--name-only", "main").decode().splitlines()) == set(
        delivery.FILES
    )
    with pytest.raises(ValueError, match="branches"):
        delivery.upload(root, repo, digest)


def test_storage_probe_rolls_back(tmp_path):
    from course_kit.classroom.service import Database

    db = Database(tmp_path / "check.sqlite")
    db.migrate()
    delivery.verify_storage(db)
    with db.transaction() as conn:
        for table in ("kit_work", "kit_feedback", "kit_progress"):
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
