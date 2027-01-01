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
def studio(tmp_path, request):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        courses = [request.getfixturevalue("course_root")] if getattr(request, "param", False) else []
        workspace = dashboard.Workspace(courses, True, tmp_path)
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
    with pytest.raises(HTTPError, match="403"):
        post("command-run", {"course": "", "digest": ""}, origin="https://example.org")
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
    other = post("create", {"course": course})
    assert post("delete", other) == {"id": other["id"]}
    assert "unavailable" in post("open", other)["error"]
    assert "unavailable" in post("delete", other)["error"]
    assert [item["id"] for item in post("list", {})["items"]] == [data["id"]]
    ws.info["edit"] = False
    with pytest.raises(HTTPError, match="403"):
        post("list", {})
    with pytest.raises(HTTPError, match="403"):
        post("delete", data)
    with pytest.raises(HTTPError, match="403"):
        post("job-courses", {})
    with pytest.raises(HTTPError, match="403"):
        post("command-catalog", {"course": ""})


@pytest.mark.parametrize("studio", [True], indirect=True)
def test_tools_command_form(studio):
    playwright = pytest.importorskip("playwright.sync_api")
    url, _ = studio
    with playwright.sync_playwright() as pw:
        binary = os.getenv("STUDIO_TEST_CHROMIUM", pw.chromium.executable_path)
        if not Path(binary).exists():
            pytest.skip("Install Playwright Chromium")
        browser = pw.chromium.launch(executable_path=binary)
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(url)
        with page.expect_popup() as opened:
            page.get_by_role("link", name="Tools").click()
        tools = opened.value
        tools.set_default_timeout(5000)
        tools.get_by_role("heading", name="Course-kit tools").wait_for()
        tools.get_by_label("Command", exact=True).select_option("tools list")
        tools.get_by_role("checkbox", name="--json").check()
        tools.get_by_role("button", name="Review command").click()
        tools.get_by_text("course-kit tools list --json", exact=True).wait_for()
        tools.get_by_role("button", name="Approve and run").click()
        output = tools.get_by_label("Command output")
        playwright.expect(output).to_contain_text('"narration_status"')
        assert "exit 0" in tools.get_by_role("status").inner_text()
        assert tools.evaluate("document.documentElement.scrollWidth <= innerWidth")
        tools.reload()
        tools.get_by_label("Job", exact=True).select_option(
            label=tools.get_by_role("option").filter(has_text="course-kit tools list · succeeded").inner_text()
        )
        tools.get_by_label("Command output").wait_for()
        tools.get_by_label("Command", exact=True).select_option("studio")
        tools.get_by_role("button", name="Review command").click()
        tools.get_by_role("button", name="Copy terminal command").wait_for()
        assert tools.get_by_role("button", name="Approve and run").count() == 0
        browser.close()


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
        click("Close preview" if width >= 1100 else "Edit lesson")
        click("＋ Add lesson")
        page.get_by_label("Lesson title").fill("More motion")
        page.get_by_role("button", name="Move lesson 2 up").click()
        click("Save changes")
        page.get_by_text("Saved locally").wait_for()
        page.reload()
        page.get_by_text("LESSON 1 OF 2").wait_for()
        assert page.get_by_label("Lesson title").input_value() == "More motion"
        page.on("dialog", lambda dialog: dialog.accept())
        click("Remove lesson")
        with page.expect_download() as download:
            click("Download student guide (.html)")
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
        assert page.get_by_label("Lesson title").input_value() == "Speed"
        browser.close()


@pytest.fixture
def page(studio):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        binary = os.getenv("STUDIO_TEST_CHROMIUM", pw.chromium.executable_path)
        if not Path(binary).exists():
            pytest.skip("Install Playwright Chromium")
        browser = pw.chromium.launch(executable_path=binary)
        page = browser.new_context(viewport={"width": 1280, "height": 800}).new_page()
        page.set_default_timeout(5000)
        page.goto(studio[0])
        yield page
        browser.close()


def test_undo_restores_a_whole_edit_in_its_lesson(page):
    title = page.get_by_label("Lesson title")
    page.get_by_text("Try a sample").click()
    page.get_by_text("＋ Add lesson").click()
    title.press_sequentially("Braking")
    page.get_by_role("button", name="1. How far", exact=False).click()
    page.get_by_text("Undo", exact=True).click()
    page.get_by_text("LESSON 2 OF 2").wait_for()
    assert title.input_value() == ""
    page.get_by_text("Redo", exact=True).click()
    assert title.input_value() == "Braking"


def test_autosave_keeps_focus_and_reload_returns_to_the_lesson(page):
    title = page.get_by_label("Lesson title")
    page.get_by_text("Try a sample").click()
    page.get_by_text("＋ Add lesson").click()
    title.press_sequentially("Brak")
    page.get_by_text("Saved locally").wait_for()
    page.keyboard.type("ing")
    page.keyboard.press("ControlOrMeta+s")
    page.get_by_text("Saved locally").wait_for()
    page.reload()
    page.get_by_text("LESSON 2 OF 2").wait_for()
    assert title.input_value() == "Braking"
    page.go_back()
    page.get_by_role("heading", name="My courses").wait_for()
    page.go_forward()
    page.get_by_text("LESSON 2 OF 2").wait_for()


def test_stale_tab_cannot_overwrite_and_can_save_a_copy(page):
    page.get_by_text("Try a sample").click()
    page.get_by_text("COURSE OUTLINE").wait_for()
    other = page.context.new_page()
    other.goto(page.url)
    other.get_by_label("Learning goal").fill("From the second tab")
    other.get_by_text("Saved locally").wait_for()
    page.get_by_label("Learning goal").fill("From the first tab")
    page.get_by_text("Another tab changed this course", exact=False).wait_for()
    page.get_by_text("Not saved").wait_for()
    page.get_by_text("Save a copy", exact=True).click()
    page.get_by_text("Saved locally").wait_for()
    assert page.get_by_label("Learning goal").input_value() == "From the first tab"
    other.reload()
    assert other.get_by_label("Learning goal").input_value() == "From the second tab"


def test_preview_beside_editor_hides_the_explanation_until_correct(page):
    page.get_by_text("Try a sample").click()
    page.get_by_text("Student preview", exact=True).click()
    preview = page.get_by_role("region", name="Student preview")
    page.get_by_label("Learning goal").fill("Estimate distance")
    preview.get_by_text("Estimate distance").wait_for()
    preview.get_by_text("5 metres").click()
    preview.get_by_text("Not quite. Try again.").wait_for()
    assert "Three groups of two" not in preview.inner_text()
    preview.get_by_text("6 metres").click()
    preview.get_by_text("Three groups of two", exact=False).wait_for()


def test_unfinished_list_opens_the_missing_field(page):
    page.get_by_text("Try a sample").click()
    page.get_by_text("＋ Add lesson").click()
    page.get_by_label("Lesson title").fill("Braking")
    page.get_by_role("button", name="1. How far", exact=False).click()
    page.get_by_role("button", name="Lesson 2 · Learning goal", exact=False).click()
    page.get_by_text("LESSON 2 OF 2").wait_for()
    page.locator("#field-goal:focus").wait_for()


def test_library_reuses_sample_duplicates_and_deletes(page):
    cards = page.locator(".card")
    for _ in range(2):
        page.get_by_text("Try a sample").click()
        page.get_by_text("← My courses").click()
        page.get_by_role("heading", name="My courses").wait_for()
    assert cards.count() == 1
    page.get_by_role("button", name="Duplicate Motion at steady speed").click()
    page.get_by_role("heading", name="Motion at steady speed (copy)").wait_for()
    page.once("dialog", lambda d: d.dismiss())
    page.get_by_role("button", name="Delete Motion at steady speed (copy)").click()
    assert cards.count() == 2
    page.once("dialog", lambda d: d.accept())
    page.get_by_role("button", name="Delete Motion at steady speed (copy)").click()
    page.get_by_role("heading", name="Motion at steady speed (copy)").wait_for(state="detached")
    assert cards.count() == 1


def test_read_only_lists_supplied_courses(page, studio):
    url, ws = studio
    ws.info["edit"] = False
    page.goto(url)
    page.get_by_text("No course folder is open.").wait_for()
    ws.info["courses"] = [dict(title="Estimation", parts=["Filters"], folder="/courses/estimation")]
    page.reload()
    page.get_by_role("heading", name="Estimation").wait_for()
    page.get_by_text("Filters").wait_for()
    assert not page.get_by_text("Tools ↗").count()


def test_exercise_packages_can_be_typed(page):
    page.get_by_text("New blank course").click()
    page.get_by_text("＋ Add coding exercise").click()
    packages = page.get_by_label("Extra Python packages", exact=False)
    packages.press_sequentially("numpy, pandas")
    assert packages.input_value() == "numpy, pandas"
    page.get_by_text("Saved locally").wait_for()
    page.reload()
    assert packages.input_value() == "numpy, pandas"


def test_french_course_guide(page):
    page.get_by_text("Try a sample").click()
    page.get_by_label("Course language").select_option("fr")
    page.get_by_text("Saved locally").wait_for()
    page.reload()
    assert page.get_by_label("Course language").input_value() == "fr"
    assert page.get_by_role("combobox", name="Voice").input_value() == "Siwis (French)"
    with page.expect_download() as download:
        page.get_by_role("button", name="Download student guide (.html)").click()
    html = download.value.path().read_text(encoding="utf-8")
    assert '<html lang="fr">' in html and "Afficher la réponse" in html
