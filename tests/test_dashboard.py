"""Loopback API and browser acceptance tests for the local course library."""

import json
import os
import socket
import threading
import time
from pathlib import Path

import pytest

uvicorn = pytest.importorskip("uvicorn")
dashboard = pytest.importorskip("course_kit.studio.dashboard")


@pytest.fixture
def studio(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        workspace = dashboard.Workspace([], True, tmp_path)
        server = uvicorn.Server(uvicorn.Config(dashboard.create_app(workspace, port), log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started
            yield f"http://127.0.0.1:{port}", workspace
        finally:
            server.should_exit = True
            thread.join(5)


def test_access_and_conflict(studio):
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    url, ws = studio

    def post(path, data, origin=url, token=ws.token):
        req = Request(url + "/" + path, data=json.dumps(data).encode(), headers={"Origin": origin, "X-Studio": token})
        with urlopen(req, timeout=5) as response:
            return json.load(response)

    with pytest.raises(HTTPError, match="403"):
        post("list", {}, origin="https://example.org")
    with pytest.raises(HTTPError, match="403"):
        post("list", {}, token="wrong")
    with pytest.raises(HTTPError, match="403"):
        post("job-courses", {}, origin="https://example.org")
    assert post("job-courses", {}) == {"courses": []}
    assert "error" in post("job-list", {"course": "not-an-addressable-course"})
    course = {
        "title": "Motion",
        "lessons": [dict(title="Speed", goal="", scenes=[""], question="", answer="", alternative="", feedback="")],
    }
    data = post("create", {"course": course})
    assert post("open", data)["course"]["title"] == "Motion"
    assert post("save", {**data, "course": course})["rev"] == 2
    assert "Another tab" in post("save", {**data, "course": course})["error"]
    assert "error" in post("create", {"course": {**course, "lessons": []}})
    ws.info["edit"] = False
    with pytest.raises(HTTPError, match="403"):
        post("list", {})
    with pytest.raises(HTTPError, match="403"):
        post("job-courses", {})


@pytest.mark.parametrize("width", [360, 1280])
def test_course_to_guide(studio, width):
    playwright = pytest.importorskip("playwright.sync_api")
    url, _ = studio
    with playwright.sync_playwright() as pw:
        binary = os.getenv("STUDIO_TEST_CHROMIUM", pw.chromium.executable_path)
        if not Path(binary).exists():
            pytest.skip("Install Playwright Chromium")
        browser = pw.chromium.launch(executable_path=binary)
        page = browser.new_page(viewport={"width": width, "height": 800})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(5000)

        def click(text):
            page.get_by_text(text, exact=True).first.click()

        def fit():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.goto(url)
        click("Try a sample")
        fit()
        click("Student preview")
        click("6 metres")
        page.get_by_text("Correct.", exact=False).wait_for()
        click("Edit lesson")
        click("＋ Add lesson")
        page.get_by_label("Lesson title").fill("More motion")
        page.get_by_role("button", name="Move lesson 2 up").click()
        click("Save changes")
        page.get_by_text("Saved locally").wait_for()
        page.reload()
        page.get_by_text("Robots in motion").first.click()
        assert page.get_by_label("Lesson title").input_value() == "More motion"
        page.on("dialog", lambda dialog: dialog.accept())
        click("Remove lesson")
        click("Review & export HTML →")
        page.locator("#bookExport").wait_for()
        fit()
        with page.expect_download() as download:
            page.locator("#bookExport").click()
        assert "6 metres" in download.value.path().read_text(encoding="utf-8")
        assert not errors
        browser.close()


def test_import_notes_and_lesson_handoff(studio):
    playwright = pytest.importorskip("playwright.sync_api")
    url, _ = studio
    with playwright.sync_playwright() as pw:
        binary = os.getenv("STUDIO_TEST_CHROMIUM", pw.chromium.executable_path)
        if not Path(binary).exists():
            pytest.skip("Install Playwright Chromium")
        browser = pw.chromium.launch(executable_path=binary)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.goto(url)
        draft = dict(
            title="Speed",
            goal="Compare",
            cues=[dict(text="First")],
            question="Faster?",
            answer="A",
            alternative="B",
            feedback="Compare speeds",
        )
        payload = json.dumps(dict(draft=draft, notes="Private notes")).encode()
        page.locator("input[type=file]").set_input_files(
            dict(name="draft.json", mimeType="application/json", buffer=payload)
        )
        page.get_by_label("Lesson title").wait_for()
        page.get_by_text("Start from notes or a PDF").press("Enter")
        page.get_by_label("Source notes").fill("One\nTwo")
        page.on("dialog", lambda d: d.accept())
        page.get_by_text("Use 2 lines as scenes").click()
        assert page.get_by_role("textbox", name="Scene 2", exact=True).input_value() == "Two"
        page.get_by_text("Undo", exact=True).click()
        assert page.get_by_role("textbox", name="Scene 1", exact=True).input_value() == "First"
        page.get_by_text("Redo", exact=True).click()
        with page.expect_download() as download:
            page.get_by_text("Download JSON").click()
        assert b"Private notes" not in download.value.path().read_bytes()
        with page.expect_download() as material:
            page.get_by_text("Download course material").click()
        text = material.value.path().read_text(encoding="utf-8")
        assert "One" in text and "Faster?" in text and "Private notes" not in text
        page.route("**/models", lambda route: route.fulfill(json={"models": ["fixture"]}))
        page.route("**/outline", lambda route: route.fulfill(json={**draft, "title": "New draft"}))
        page.get_by_text("Find local models").click()
        page.get_by_text("Draft from notes").click()
        page.get_by_text("Apply reviewed draft").wait_for()
        assert page.get_by_label("Lesson title").input_value() == "Speed"
        page.get_by_text("Apply reviewed draft").click()
        assert page.get_by_label("Lesson title").input_value() == "New draft"
        page.get_by_text("Undo", exact=True).click()
        page.get_by_text("Narrate this lesson").click()
        page.locator("#title").wait_for()
        assert page.locator("#title").input_value() == "Speed"
        assert page.locator("#scenes textarea").first.input_value() == "One"
        browser.close()
