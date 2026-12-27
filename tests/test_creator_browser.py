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
        assert not errors
        browser.close()
