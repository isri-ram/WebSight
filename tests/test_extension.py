"""Loads the real extension in Chromium and checks what it does to a page."""

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import png

sync_api = pytest.importorskip("playwright.sync_api")
EXTENSION = Path(__file__).resolve().parent.parent / "extension"

PAGE = """<!DOCTYPE html><title>Test</title>
<img id="missing" src="/red.png">
<img id="decorative" src="/red.png" alt="">
<img id="authored" src="/red.png" alt="Our team">
<img id="labelled" src="/red.png" aria-label="Logo">
<img id="hidden" src="/red.png" role="presentation">
<img id="icon" src="/red.png?icon" width="16">
<img id="broken" src="/gone.png">
<div style="height: 9000px"></div>
<img id="lazy" src="/blue.png?lazy" loading="lazy" width="100" height="100">
"""


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")
        files = {"/": PAGE.encode(), "/red.png": png("red"), "/blue.png": png("blue")}
        body = png("red", size=(16, 16)) if path[-1] == "icon" else files.get(path[0])
        self.send_response(200 if body else 404)
        self.send_header("Content-Type", "text/html" if path[0] == "/" else "image/png")
        self.end_headers()
        self.wfile.write(body or b"")

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    http = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    http.server_close()


@pytest.fixture
def browser(tmp_path):
    # Only the full browser can load extensions, not Playwright's default headless shell.
    path = os.environ.get("CHROMIUM_PATH")
    which = {"executable_path": path} if path else {"channel": "chromium"}
    flags = [f"--disable-extensions-except={EXTENSION}", f"--load-extension={EXTENSION}"]
    with sync_api.sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(tmp_path, headless=True, args=flags, **which)
        if not context.service_workers:
            context.wait_for_event("serviceworker")
        yield context
        context.close()


def alt(page, name):
    return page.get_attribute(f"#{name}", "alt")


def test_fills_in_only_images_that_lack_a_description(server, site, browser):
    page = browser.new_page()
    page.goto(site)
    sync_api.expect(page.locator("#missing")).to_have_attribute("alt", "Red")
    assert page.get_attribute("#missing", "data-websight") == "generated"
    assert (alt(page, "decorative"), alt(page, "authored")) == ("", "Our team")
    assert [alt(page, name) for name in ("labelled", "hidden", "icon", "broken")] == [None] * 4
    assert server.calls == 1


def test_describes_images_that_load_later(server, site, browser):
    page = browser.new_page()
    page.goto(site)
    assert alt(page, "lazy") is None
    page.locator("#lazy").scroll_into_view_if_needed()
    sync_api.expect(page.locator("#lazy")).to_have_attribute("alt", "Blue")
    page.evaluate("document.body.append(Object.assign(new Image(), { id: 'added', src: '/red.png?added' }))")
    sync_api.expect(page.locator("#added")).to_have_attribute("alt", "Red")


def test_updates_the_description_when_the_image_changes(server, site, browser):
    page = browser.new_page()
    page.goto(site)
    sync_api.expect(page.locator("#missing")).to_have_attribute("alt", "Red")
    page.evaluate("document.getElementById('missing').src = '/blue.png'")
    sync_api.expect(page.locator("#missing")).to_have_attribute("alt", "Blue")


def open_popup(browser, page=None):
    """Open the popup in a tab. Playwright cannot attach to the real one, so tell it which page it is over."""
    worker = browser.service_workers[0]
    popup = browser.new_page()
    if page:
        find_tab = "async (url) => (await chrome.tabs.query({})).find((tab) => tab.url === url).id"
        popup.add_init_script(f"chrome.tabs.query = async () => [{{ id: {worker.evaluate(find_tab, page.url)} }}]")
    popup.goto(worker.url.replace("background.js", "popup.html"))
    return popup


def test_popup_reports_a_missing_server(browser):
    popup = open_popup(browser)
    sync_api.expect(popup.get_by_role("status")).to_contain_text("server is not running")
    sync_api.expect(popup.get_by_role("button")).to_be_disabled()


def test_popup_counts_described_images(server, site, browser):
    page = browser.new_page()
    page.goto(site)
    sync_api.expect(page.locator("#missing")).to_have_attribute("alt", "Red")
    popup = open_popup(browser, page)
    sync_api.expect(popup.get_by_role("status")).to_have_text("Images on this page: 1 described.")
    sync_api.expect(popup.get_by_role("button")).to_be_enabled()


def test_scan_retries_images_after_the_server_starts(request, site, browser):
    page = browser.new_page()
    page.goto(site)
    worker = browser.service_workers[0]
    ask = """async (type) => {
        const [tab] = await chrome.tabs.query({ active: true });
        return chrome.tabs.sendMessage(tab.id, { type });
    }"""
    while (counts := worker.evaluate(ask, "status"))["pending"] or not counts["failed"]:
        page.wait_for_timeout(50)
    assert alt(page, "missing") is None
    request.getfixturevalue("server")
    worker.evaluate(ask, "scan")
    sync_api.expect(page.locator("#missing")).to_have_attribute("alt", "Red")
