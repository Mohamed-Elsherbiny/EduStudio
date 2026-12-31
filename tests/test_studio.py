"""EduStudio launcher and learner-app lifecycle tests."""

from __future__ import annotations

import subprocess
import sys

from test_authoring import _course

from course_kit import cli
from course_kit.orchestration import _proc
from course_kit.studio import learner
from course_kit.studio.launch import LIBRARY_ENV, default_library


def test_learner_app_starts_only_on_request_and_stops(tmp_path):
    root = _course(tmp_path)
    assert learner.status(root) is None and learner.app_file(root) == "app.py"
    assert learner.command(root, 8999)[:4] == [sys.executable, "-m", "streamlit", "run"]

    def launch(argv, cwd):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **_proc.group_flags()).pid

    info = learner.start(root, launcher=launch)
    assert learner.status(root)["pid"] == info["pid"] and info["url"].startswith("http://localhost:")
    learner.stop(root)
    assert learner.status(root) is None and not _proc.alive(info["pid"])


def test_studio_command_line(tmp_path, monkeypatch, capsys):
    root = _course(tmp_path)
    assert cli.main(["studio", "--course", str(tmp_path / "nope")]) == 2
    assert "not a course folder" in capsys.readouterr().out
    args = cli.build_parser().parse_args(
        ["studio", "--course", str(root), "--edit", "--port", "8700", "--library", str(tmp_path / "lib")]
    )
    assert args.func.__name__ == "cmd_studio" and args.edit and args.port == 8700
    assert default_library(args.library) == (tmp_path / "lib").resolve()
    monkeypatch.setenv(LIBRARY_ENV, str(tmp_path / "env_lib"))
    assert default_library() == (tmp_path / "env_lib").resolve()
