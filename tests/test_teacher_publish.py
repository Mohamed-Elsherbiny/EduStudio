"""Approval-bound provisioning, local settings, and generated shared portal rehearsal."""

import io
import json
import subprocess
import sys
import tomllib
from unittest.mock import Mock
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from course_kit.provider_connections import ProjectPlan, create_project, create_repository, repository_plan
from course_kit.studio import connections, full_delivery
from course_kit.studio.private_settings import email_settings, save_settings, settings_digest

REF = "abcdefghijklmnopqrst"
PASSWORD = "example-test-password-only"
URL = "https://teacher-demo.streamlit.app"
TEACHER = "12345678-1234-1234-1234-123456789abc"
LEARNER = "abcdefab-1234-1234-1234-123456789abc"


def test_github_creation_requires_exact_approval_and_account():
    run = Mock(
        side_effect=[
            '{"login":"teacher"}',
            "",
            '{"nameWithOwner":"teacher/course","visibility":"PRIVATE"}',
        ]
    )
    digest = repository_plan("teacher", "teacher/course")
    with pytest.raises(ValueError, match="changed"):
        create_repository("teacher", "teacher/other", digest, run=run)
    run.assert_not_called()
    assert create_repository("teacher", "teacher/course", digest, run=run) == "teacher/course"
    assert run.call_args_list[1].args == ("repo", "create", "teacher/course", "--private")
    other = Mock(return_value='{"login":"someone-else"}')
    with pytest.raises(ValueError, match="changed"):
        create_repository("teacher", "teacher/course", digest, run=other)
    assert other.call_count == 1
    public = Mock(side_effect=['{"login":"teacher"}', "", '{"nameWithOwner":"teacher/course","visibility":"PUBLIC"}'])
    with pytest.raises(ValueError, match="not be verified"):
        create_repository("teacher", "teacher/course", digest, run=public)


def test_supabase_new_project_only_and_no_retry():
    plan = ProjectPlan("school", "staging-course", "eu-west-1", URL)
    request = Mock(
        side_effect=[
            [{"slug": "school"}],
            [],
            {"ref": REF, "organization_slug": "school", "name": plan.name, "region": plan.region},
        ]
    )
    with pytest.raises(ValueError, match="changed"):
        create_project(plan, "stale", "test-token", PASSWORD, request=request)
    request.assert_not_called()
    assert create_project(plan, plan.digest(), "test-token", PASSWORD, request=request) == REF
    assert request.call_args.args[1:3] == ("POST", "/v1/projects")
    assert request.call_args.args[3]["organization_slug"] == "school"
    assert request.call_args.args[3]["auth_site_url"] == URL
    for existing in ([{"organization_slug": "school", "name": plan.name}], {"unexpected": True}):
        request = Mock(side_effect=[[{"slug": "school"}], existing])
        with pytest.raises(ValueError):
            create_project(plan, plan.digest(), "test-token", PASSWORD, request=request)
        assert request.call_count == 2  # no POST
    failed = Mock(side_effect=[[{"slug": "school"}], [], ValueError("provider unavailable")])
    with pytest.raises(ValueError, match="unavailable"):
        create_project(plan, plan.digest(), "test-token", PASSWORD, request=failed)
    assert failed.call_count == 3  # no write retry


def test_private_settings_exact_target_and_ignored_file(tmp_path):
    location = f"postgresql://postgres.{REF}:private-password@aws-0-eu.pooler.supabase.com/postgres"
    args = ("course.one", REF, location, "sb_publishable_fake", TEACHER, [LEARNER])
    data = email_settings(*args, weights={"part01/S01/reflection": 100})
    parsed = tomllib.loads(data.decode())["classroom"]
    assert parsed["reviewers"]["course.one"][0]["subject"] == TEACHER
    assert parsed["courses"]["course.one"]["students"][0]["subject"] == LEARNER
    assert parsed["courses"]["course.one"]["weights"]["part01/S01/reflection"] == 100
    with pytest.raises(ValueError, match="mismatch"):
        email_settings("course", REF, location.replace(REF, "z" * 20), "sb_publishable_fake", TEACHER)
    with pytest.raises(ValueError, match="publishable"):
        email_settings("course", REF, location, "sb_secret_fake", TEACHER)
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    digest = settings_digest(tmp_path, data)
    with pytest.raises(ValueError, match="ignored"):
        save_settings(tmp_path, data, digest)
    (tmp_path / ".gitignore").write_text(".streamlit/\n", encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        save_settings(tmp_path, data, "stale")
    path = save_settings(tmp_path, data, digest)
    assert path.read_bytes() == data
    with pytest.raises(ValueError, match="preserved"):
        save_settings(tmp_path, data, digest)


def _course(root, identity):
    for name, value in {
        "content/course.json": json.dumps({"course_id": identity, "title": identity, "parts": {"part01": "Part"}}),
        "content/part01/lesson.json": json.dumps({"chapters": [{"id": "S01"}]}),
        "streamlit_app.py": (
            "from example.ui.labs import render_lab\nfrom course_kit.ui.app import run\nrun(render_lab)\n"
        ),
        "src/example/ui/labs.py": "from ..core import marker\ndef render_lab(activity_id): return marker\n",
        "src/example/core.py": "marker = " + repr(identity),
        "cloud/requirements.txt": "# Generated by course-kit deploy prepare from uv.lock\nmanim-course-kit==2.0.1\n",
        ".streamlit/secrets.toml": "password = 'DO-NOT-PUBLISH'",
    }.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(value, encoding="utf-8")


def test_generated_shared_portal_loads_distinct_course_modules(tmp_path, monkeypatch):
    from course_kit.ui.catalog import catalog_entries, load_catalog

    roots = [tmp_path / "first", tmp_path / "second"]
    for root in roots:
        _course(root, root.name)
    digest, payload = full_delivery.shared_snapshot(roots, "guest", "teacher/portal")
    assert full_delivery.shared_snapshot(roots, "guest", "teacher/portal")[0] == digest
    assert not any(b"DO-NOT-PUBLISH" in value for value in payload.values())
    portal = tmp_path / "portal"
    with ZipFile(io.BytesIO(full_delivery.package(payload))) as archive:
        archive.extractall(portal)
    monkeypatch.syspath_prepend(str(portal))
    try:
        _, courses = load_catalog(portal / "catalog.toml")
        assert list(catalog_entries(courses)) == ["first", "second"]
        assert [course.render_lab("same") for course in courses] == ["first", "second"]
    finally:
        for name in list(sys.modules):
            if name == "courses" or name.startswith("courses."):
                sys.modules.pop(name)
    with pytest.raises(ValueError, match="distinct"):
        full_delivery.shared_snapshot([roots[0]] * 2, "guest", "teacher/portal")
    (roots[1] / "cloud/requirements.txt").write_text(
        "# Generated by course-kit deploy prepare from uv.lock\nmanim-course-kit==2.0.2\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="same locked"):
        full_delivery.shared_snapshot(roots, "guest", "teacher/portal")


def test_studio_github_creation_clicks_only_after_approval(tmp_path, monkeypatch):
    check = Mock(return_value="teacher")
    create = Mock(return_value="teacher/course")
    monkeypatch.setattr(connections, "github_account", check)
    monkeypatch.setattr(connections, "create_repository", create)
    app = AppTest.from_string(
        f"from pathlib import Path\nfrom course_kit.studio.connections import github_panel\n"
        f"github_panel(Path({str(tmp_path)!r}), 'teacher/course')"
    ).run()
    check.assert_not_called()
    app.button(key="github_connection_").click().run()
    assert not app.exception
    create.assert_not_called()
    app.checkbox[0].check().run()
    create.assert_not_called()
    next(button for button in app.button if button.label == "Create private repository").click().run()
    assert not app.exception
    create.assert_called_once_with("teacher", "teacher/course", repository_plan("teacher", "teacher/course"))


def test_studio_supabase_no_calls_on_open_and_disconnect(tmp_path, monkeypatch):
    orgs = Mock(return_value=["school"])
    create = Mock(return_value=REF)
    monkeypatch.setattr(connections, "organizations", orgs)
    monkeypatch.setattr(connections, "create_project", create)
    monkeypatch.delenv("SUPABASE_ACCESS_TOKEN", raising=False)
    app = AppTest.from_string(
        f"from pathlib import Path\nfrom course_kit.studio.connections import supabase_panel\n"
        f"supabase_panel(Path({str(tmp_path)!r}), {URL!r})"
    ).run()
    orgs.assert_not_called()
    app.text_input(key="supabase_management_token").input("synthetic-token").run()
    key = "supabase_connection_" + str(tmp_path)
    app.button(key=key).click().run()
    assert not app.exception
    app.text_input(key=key + "name").input("course-test").run()
    app.text_input(key=key + "password").input(PASSWORD).run()
    create.assert_not_called()
    app.checkbox[0].check().run()
    next(button for button in app.button if button.label == "Create isolated Supabase project").click().run()
    assert not app.exception
    create.assert_called_once()
    app.button(key="supabase_disconnect_" + str(tmp_path)).click().run()
    assert not app.exception
    assert app.text_input(key="supabase_management_token").value == ""
    assert not app.selectbox
