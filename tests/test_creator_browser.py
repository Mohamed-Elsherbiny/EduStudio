"""Optional UI checks. Install Playwright and its Chromium browser to run."""

import json
import os
from pathlib import Path

import pytest

ASSETS = Path(__file__).resolve().parents[1] / "src/course_kit/studio"


@pytest.mark.parametrize("width", [1280, 360])
def test_creator_walkthrough(width):
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        channel = os.environ.get("KIT_BROWSER_CHANNEL")
        if not channel and not Path(pw.chromium.executable_path).exists():
            pytest.skip("Install Chromium with playwright install chromium")
        browser = pw.chromium.launch(channel=channel or "chromium")
        page = browser.new_page(viewport={"width": width, "height": 850})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        exports = []

        def respond(route):
            name = route.request.url.split("/")[-1] or "creator.html"
            if name in {"creator.html", "creator.js", "creator.css"}:
                return route.fulfill(path=ASSETS / name)
            if name == "info":
                return route.fulfill(json={"edit": True, "courses": [], "voices": ["test"]})
            if name == "generate":
                exports.append(json.loads(route.request.post_data))
                return route.fulfill(json={"folder": "test", "files": {"site.zip": "/download"}})
            route.abort()

        def fit():
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.route("**/*", respond)
        page.goto("http://127.0.0.1:8601/")
        page.click("#next")
        assert page.is_visible("#error")
        assert page.locator("#title:focus[aria-invalid=true]").count() == 1
        page.fill("#title", "Motion")
        assert page.is_hidden("#error")
        assert page.get_attribute("#title", "aria-invalid") is None
        page.click("#resumeTask")
        assert page.locator("#goal:focus").count() == 1
        page.fill("#goal", "Measure distance")
        assert page.inner_text("#lessonProgress") == "1 of 3 parts complete"
        page.click("#resumeTask")
        assert page.locator("#scenes textarea:focus").count() == 1
        page.fill("#scenes textarea", "One metre")
        page.click("#add")
        page.click("#next")
        assert page.locator("#scenes textarea").last.get_attribute("aria-invalid") == "true"
        assert "scene 2" in page.inner_text("#error")
        page.fill("#scenes label:last-of-type textarea", "Two metres")
        page.click("#resumeTask")
        assert page.locator("#question:focus").count() == 1
        page.fill("#question", "Which distance?")
        page.fill("#answer", "2 m")
        page.fill("#alternative", "2 M")
        page.fill("#feedback", "Two metres")
        assert "different answer" in page.inner_text("#nextTask")
        page.fill("#alternative", "2 km")
        page.click("#resumeTask")
        assert page.locator("#checked:focus").count() == 1
        page.check("#checked")
        assert page.inner_text("#lessonProgress") == "3 of 3 parts complete"
        page.click("#resumeTask")
        assert page.is_visible("#rehearse")
        fit()
        page.locator("nav button").first.click()
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#example")
        fit()
        with page.expect_download() as save:
            page.click("#save")
        page.set_input_files(
            "#file",
            {
                "name": "draft.json",
                "mimeType": "application/json",
                "buffer": save.value.path().read_bytes(),
            },
        )
        page.wait_for_selector("#message:empty", state="attached")
        assert page.is_hidden("#error")
        page.click("#next")
        page.click("#forward")
        assert "After five" in page.input_value(".selected textarea")
        fit()
        page.click("#next")
        page.click("#next")
        fit()
        page.click("#rehearse")
        for _ in range(3):
            page.click("#later")
        page.locator("#reading button").last.click()
        assert "Try again" in page.inner_text("#reading")
        page.locator("#reading button").first.click()
        assert "Correct" in page.inner_text("#reading")
        fit()
        page.click("#earlier")
        page.click("#later")
        page.click("#later")
        page.click("#next")
        page.wait_for_selector("#result")
        assert exports[0]["draft"]["answer"] == "12 m"
        fit()
        page.locator("#review button").first.click()
        page.fill("#title", "Z" * 300)
        fit()
        page.locator("nav button").last.click()
        assert page.is_hidden("#result")
        page.click("#rehearse")
        fit()
        page.keyboard.press("Escape")
        assert page.is_hidden("#reader")
        page.click("#sendLesson")
        assert page.is_disabled("#guideReview")
        page.fill("#bookTitle", "Motion")
        chapters = page.locator("#bookList input")
        chapters.first.fill("Motion <script>1</script>")
        assert "Chapter 1" in page.inner_text("#bookPreview")
        fit()
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#bookList").get_by_text("Edit lesson").click()
        page.fill("#title", "Renamed lesson")
        assert "Update lesson" in page.inner_text("#sendLesson")
        fit()
        page.click("#sendLesson")
        assert page.inner_text("#bookCount") == "1 lesson"
        assert "Renamed lesson" in page.inner_text("#bookPreview")
        assert "Unsaved" in page.inner_text("#bookState")
        page.click("#guideReview")
        page.click("#guidePages #contents a")
        assert "Renamed lesson" in page.inner_text("#guidePages article")
        assert page.is_hidden("#guidePages details strong")
        page.click("#guidePages summary")
        assert page.inner_text("#guidePages details strong") == "12 m"
        page.click("#guidePages article a")
        assert page.url.endswith("/")
        fit()
        with page.expect_download() as guide:
            page.click("#guideDownload")
        assert "Renamed lesson" in guide.value.path().read_text(encoding="utf-8")
        page.click("#closeGuide")
        page.click("#guideReview")
        assert page.is_hidden("#guidePages details strong")
        page.keyboard.press("Escape")
        assert page.is_hidden("#guideDialog")
        page.click("#bookBack")
        page.fill("#title", "Second lesson")
        page.click("#source summary")
        page.fill("#notes", "Private planning notes")
        page.click("#sendLesson")
        page.click("#guideReview")
        assert page.inner_text("#contents h2") == "Chapter 1 · Motion <script>1</script>"
        assert page.locator("#contents script").count() == 0
        assert page.locator("#contents ol li").count() == 2
        page.click('#guidePages a[href="#lesson-2"]')
        assert page.locator("#lesson-2:focus").count() == 1
        assert "Private planning notes" not in page.inner_text("#guidePages")
        with page.expect_download() as complete:
            page.click("#guideDownload")
        html = complete.value.path().read_text(encoding="utf-8")
        assert html.index("Renamed lesson") < html.index("Second lesson")
        assert "Private planning notes" not in html
        page.click("#closeGuide")
        chapters.last.fill("Practice")
        with page.expect_download() as course:
            page.click("#bookSave")
        page.set_input_files(
            "#bookFile",
            {
                "name": "course.json",
                "mimeType": "application/json",
                "buffer": course.value.path().read_bytes(),
            },
        )
        page.get_by_text("Course opened.", exact=True).wait_for()
        assert chapters.last.input_value() == "Practice"
        assert page.is_disabled("#previousLesson")
        page.click("#nextLesson")
        assert page.is_disabled("#nextLesson")
        assert "Chapter 2 · Practice" in page.inner_text("#bookPreview")
        assert page.inner_text("#lessonPosition") == "2 of 2"
        page.select_option("#lessonJump", index=0)
        assert "Renamed lesson" in page.inner_text("#bookPreview")
        assert page.inner_text("#bookState") == "Continue later"
        page.click("#findLesson")
        assert page.locator("#bookList .active input:focus").count() == 1
        fit()
        page.click("#guideReview")
        assert page.inner_text("#contents h2:last-of-type") == "Chapter 2 · Practice"
        assert page.locator("#contents ol").last.get_attribute("start") == "2"
        fit()
        page.click("#closeGuide")
        page.locator("#bookList").get_by_text("Preview", exact=True).last.click()
        chapters.last.fill("")
        assert "Chapter 1" in page.inner_text("#bookPreview")
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#newLesson")
        assert page.input_value("#title") == ""
        assert page.inner_text("#sendLesson") == "Add to course"
        page.click("#sendLesson")
        assert page.is_visible("#error")
        page.click("#courseSpace")
        assert page.inner_text("#bookCount") == "2 lessons"
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#bookList").get_by_text("Copy as draft").first.click()
        assert page.input_value("#title") == ""
        assert page.input_value("#answer") == "12 m"
        assert "Renamed lesson" in page.inner_text("#lessonTarget")
        page.fill("#title", "Extra practice")
        page.click("#sendLesson")
        assert page.inner_text("#bookCount") == "3 lessons"
        assert chapters.last.input_value() == ""
        page.click("#previousLesson")
        assert "Second lesson" in page.inner_text("#bookPreview")
        fit()
        assert not errors
        browser.close()


def test_integrated_studio(tmp_path):
    import threading
    from http.server import ThreadingHTTPServer

    from course_kit.studio.web import Handler, Workspace

    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        channel = os.environ.get("KIT_BROWSER_CHANNEL")
        if not channel and not Path(pw.chromium.executable_path).exists():
            pytest.skip("Install Chromium with playwright install chromium")
        server.workspace = Workspace([], True, tmp_path)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = pw.chromium.launch(channel=channel or "chromium")
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.click("#example")
            page.click("#exerciseSpace")
            page.fill("#exerciseTitle", "Distance")
            page.fill("#promptText", "How far in five seconds at 2 m/s?")
            page.fill("#solution", "10 m <script>bad()</script>")
            with page.expect_download() as download:
                page.click("#exerciseDownload")
            offline = browser.new_page()
            saved = tmp_path / "exercise.html"
            download.value.save_as(saved)
            offline.goto(saved.as_uri())
            offline.click("summary")
            assert "10 m <script>" in offline.inner_text("details")
            assert offline.locator("script").count() == 0
            page.click("#courseSpace")
            assert not page.get_attribute("#courseFrame", "src")
            page.fill("#bookTitle", "Motion <script>bad()</script>")
            page.click("#bookAdd")
            page.click("#bookBack")
            page.click("#source summary")
            page.fill("#notes", "Private planning notes")
            page.fill("#title", "Second lesson")
            page.click("#courseSpace")
            page.click("#bookAdd")
            page.locator("#bookList").get_by_text("Move up", exact=True).last.click()
            assert "Second lesson" in page.inner_text("#bookPreview")
            with page.expect_download() as course:
                page.click("#bookSave")
            draft = tmp_path / "guide.json"
            course.value.save_as(draft)
            assert "Private planning notes" not in draft.read_text(encoding="utf-8")
            page.fill("#bookTitle", "Temporary")
            page.once("dialog", lambda dialog: dialog.accept())
            page.set_input_files("#bookFile", draft)
            page.get_by_text("Course opened.", exact=True).wait_for()
            with page.expect_download() as guide:
                page.click("#bookExport")
            student = tmp_path / "student.html"
            guide.value.save_as(student)
            offline.goto(student.as_uri())
            assert offline.locator("script").count() == 0
            assert "Private planning notes" not in offline.content()
            assert "Second lesson" in offline.inner_text("#lesson-1")
            offline.click("#lesson-2 summary")
            assert "12 m" in offline.inner_text("#lesson-2 details")
            page.click("#advancedCourse summary")
            page.click("#retryTools")
            frame = page.frame_locator("#courseFrame")
            frame.get_by_text("Open a course folder", exact=True).first.wait_for(timeout=45000)
            page.click("#lessonSpace")
            assert page.input_value("#title") == "Second lesson"
            browser.close()
        finally:
            server.shutdown()
            server.workspace.tools.close()
            thread.join()
