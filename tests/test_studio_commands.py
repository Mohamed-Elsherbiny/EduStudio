"""The dashboard uses the real CLI parser and runs approved commands as course jobs."""

import json
import shutil

import pytest

from course_kit import orchestration
from course_kit.orchestration import cli_commands
from course_kit.studio.command_api import CommandAPI


def test_catalog_and_cli_arguments(course_root):
    commands = {c["name"]: c for c in cli_commands.catalog(course_root)}
    assert commands.keys() == cli_commands.POLICIES.keys()
    assert "demo" in next(f for f in commands["render"]["fields"] if f["name"] == "part")["choices"]
    frames = cli_commands.prepare(course_root, "frames", {"file": "film with spaces.mp4", "times": ["0", "2.9"]})
    assert frames.arguments == ["frames", "--", "film with spaces.mp4", "0", "2.9"]
    assert cli_commands.prepare(course_root, "build", {"media": "--no-media"}).arguments == ["build", "--no-media"]
    with pytest.raises(ValueError, match="not allowed with"):
        cli_commands.prepare(course_root, "site", {"preview": True, "plan": True})
    with pytest.raises(ValueError, match="unknown field"):
        cli_commands.prepare(course_root, "validate", {"argv": ["anything"]})
    with pytest.raises(ValueError, match="not a path"):
        cli_commands.prepare(course_root, "jobs log", {"job_id": "some-job", "step": "../secrets"})
    assert cli_commands.prepare(course_root, "probe", {"file": "../other.mp4"}).terminal
    assert cli_commands.prepare(course_root, "build", {"agent_command": "custom-agent"}).terminal


def test_approval_is_bound_to_course_and_content(course_root):
    api = CommandAPI({"fixture": course_root})
    values = {"course": "fixture", "name": "scripts", "values": {}}
    with pytest.raises(ValueError, match="unavailable"):
        api.action("command-preview", {**values, "course": str(course_root)})
    with pytest.raises(ValueError, match="approve"):
        api.action("command-run", {"course": "fixture", "digest": "unreviewed"})
    preview = api.action("command-preview", values)
    manifest = course_root / "content/course.json"
    manifest.write_text(manifest.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no longer valid"):
        api.action("command-run", {"course": "fixture", "digest": preview["digest"]})
    assert not orchestration.list_jobs(course_root)
    terminal = api.action("command-preview", {**values, "name": "studio", "values": {"port": "9000"}})
    assert "digest" not in terminal and "--port=9000" in terminal["shell"]


def test_cross_course_inputs_require_a_registered_folder(course_root):
    other = course_root.with_name("other course")
    shutil.copytree(course_root, other)
    manifest = {"french": "../other course", "review": "review.json"}
    assert cli_commands.prepare(course_root, "editions", manifest).terminal
    allowed = cli_commands.prepare(course_root, "editions", manifest, related={other})
    assert not allowed.terminal and allowed.related == (other,)
    output = {"lesson": [str(other)], "action": "package", "output": str(other / "course.zip")}
    assert cli_commands.prepare(course_root, "deploy", output, related={other}).terminal


def test_nested_cli_approval_runs_without_holding_the_course_lock(course_root):
    roots = {"fixture": course_root}
    api = CommandAPI(roots)

    def run(values):
        preview = api.action("command-preview", {"course": "fixture", "name": "tools run", "values": values})
        job = api.action("command-run", {"course": "fixture", "digest": preview["digest"]})
        orchestration.wait_job(course_root, job["id"], timeout_s=15, poll_s=0.1)
        with pytest.raises(ValueError, match="approve"):
            api.action("command-run", {"course": "fixture", "digest": preview["digest"]})
        return CommandAPI(roots).action("command-result", {"course": "fixture", "job": job["id"]})

    tool = {"name": "write_scripts", "arg": ["part=demo"], "json": True}
    preview = run(tool)
    assert preview["exit_code"] == 3
    assert preview["status"] == "succeeded"
    digest = json.loads(preview["output"])["digest"]
    result = run({**tool, "approve": digest})
    assert result["status"] == "succeeded", result
    assert result["exit_code"] == 0
    assert "job " in result["output"] and "_script.md" in result["output"]
    assert {job["id"] for job in api.action("command-history", {"course": "fixture"})["jobs"]} == {
        result["id"], preview["id"]
    }  # fmt: skip
