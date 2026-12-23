"""Run local browser regression checks for the isolated protection fixture.

Uses only the fixture and the two new assets; never contacts or serves the live site.
Run: python tests/content-protection-check.py
Optional: CONTENT_PROTECTION_CHROMIUM_EXECUTABLE=/path/to/chromium
"""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import shutil
import unittest

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = "/tests/fixtures/content-protection/fixture.html"
SCRIPT = ROOT / "content-protection.js"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


@contextmanager
def local_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def select_text(page, selector):
    page.evaluate("""selector => {
      const selection = getSelection();
      selection.removeAllRanges();
      const range = document.createRange();
      range.selectNodeContents(document.querySelector(selector));
      selection.addRange(range);
    }""", selector)


def copy_cancelled(page):
    return page.evaluate("""() => {
      const event = new ClipboardEvent('copy', {bubbles:true, cancelable:true});
      document.dispatchEvent(event);
      return event.defaultPrevented;
    }""")


def user_select(page, selector):
    return page.locator(selector).evaluate("node => getComputedStyle(node).userSelect")


class ProtectionChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = local_server()
        cls.origin = cls.server.__enter__()
        cls.pw = sync_playwright().start()
        bundled = Path(cls.pw.chromium.executable_path)
        executable = os.environ.get("CONTENT_PROTECTION_CHROMIUM_EXECUTABLE")
        if not executable and not bundled.exists():
            executable = shutil.which("chromium") or shutil.which("google-chrome")
        options = {"headless": True}
        if executable:
            options["executable_path"] = executable
        try:
            cls.browser = cls.pw.chromium.launch(**options)
        except Exception:
            cls.pw.stop()
            cls.server.__exit__(None, None, None)
            raise
        print(f"Browser: Chromium {cls.browser.version}", flush=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.__exit__(None, None, None)

    def setUp(self):
        self.context = self.browser.new_context(
            viewport={"width": 1280, "height": 900},
            permissions=["clipboard-read", "clipboard-write"],
        )
        self.page = self.context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))

    def tearDown(self):
        self.context.close()
        self.assertEqual([], self.errors, "Unexpected JavaScript errors")

    def open_fixture(self, suffix=""):
        self.page.goto(self.origin + FIXTURE + suffix)
        self.page.wait_for_load_state("load")

    def expect_active(self, selector):
        expect(self.page.locator(selector)).to_have_attribute("data-moon-protection-unit", "active")
        self.assertEqual("none", user_select(self.page, selector))

    def expect_exempt(self, selector):
        self.assertNotEqual("active", self.page.locator(selector).get_attribute("data-moon-protection-unit"))
        self.assertNotEqual("none", user_select(self.page, selector))

    def test_01_opt_in_is_precise(self):
        self.open_fixture()
        expect(self.page.locator("html")).to_have_attribute("data-moon-content-protection-active", "true")
        for selector in ("#protected", "#protected-span", "#dynamic", "#nested-child"):
            with self.subTest(selector=selector):
                self.expect_active(selector)
        for selector in ("#ordinary", "#mixed", "#inline-link", "#exempt-link",
                         "#invalid-container", "#container-child", "#reference", "#caption",
                         "#table-cell", "#quote", "#header-marked", "#nested-parent",
                         "#editable", "#input", "#area", "#after"):
            with self.subTest(selector=selector):
                self.expect_exempt(selector)
        self.assertEqual(4, self.page.locator('[data-moon-protection-unit="active"]').count())

    def test_02_cancel_copy_only_for_protected_ranges(self):
        self.open_fixture()
        for selector in ("#protected", "#protected em", "#protected-span", "#nested-child"):
            select_text(self.page, selector)
            self.assertTrue(copy_cancelled(self.page), selector)
        for selector in ("#ordinary", "#reference", "#exempt-link", "#table-cell", "#mixed", "#after"):
            select_text(self.page, selector)
            self.assertFalse(copy_cancelled(self.page), selector)
        self.page.evaluate("getSelection().removeAllRanges()")
        self.assertFalse(copy_cancelled(self.page))

    def test_03_mixed_selection_and_adjacent_boundary(self):
        self.open_fixture()
        self.page.evaluate("""() => {
          const r = document.createRange();
          r.setStart(document.querySelector('#ordinary').firstChild, 0);
          r.setEnd(document.querySelector('#after').firstChild, 10);
          getSelection().removeAllRanges(); getSelection().addRange(r);
        }""")
        self.assertTrue(copy_cancelled(self.page))
        self.page.evaluate("""() => {
          const r = document.createRange();
          const mixed = document.querySelector('#mixed');
          r.setStartAfter(document.querySelector('#protected'));
          r.setEnd(mixed.firstChild, 10);
          getSelection().removeAllRanges(); getSelection().addRange(r);
        }""")
        self.assertFalse(copy_cancelled(self.page))
        self.page.evaluate("""() => {
          const r = document.createRange();
          const last = document.querySelector('#protected').lastChild;
          r.setStart(last, last.length);
          r.setEnd(document.querySelector('#mixed').firstChild, 10);
          getSelection().removeAllRanges(); getSelection().addRange(r);
        }""")
        self.assertFalse(copy_cancelled(self.page))

    def test_04_native_clipboard_shortcut(self):
        self.open_fixture()
        self.page.bring_to_front()
        self.page.evaluate("navigator.clipboard.writeText('previous clipboard text')")
        select_text(self.page, "#protected")
        self.page.keyboard.press("Control+c")
        self.assertEqual("previous clipboard text", self.page.evaluate("navigator.clipboard.readText()"))
        select_text(self.page, "#reference")
        self.page.keyboard.press("Control+c")
        self.assertEqual("Citation text remains selectable.", self.page.evaluate("navigator.clipboard.readText()"))
        select_text(self.page, "#ordinary")
        self.page.keyboard.press("Control+c")
        self.assertEqual("Unrestricted paragraph for the baseline copy test.", self.page.evaluate("navigator.clipboard.readText()"))

    def test_05_mouse_selection(self):
        self.open_fixture()
        def drag(selector):
            self.page.evaluate("getSelection().removeAllRanges()")
            rect = self.page.locator(selector).evaluate("""el => {
              const r = document.createRange();
              r.setStart(el.firstChild, 0); r.setEnd(el.firstChild, 10);
              const b = r.getBoundingClientRect();
              return {x:b.left+1, y:b.top+b.height/2, end:b.right+1};
            }""")
            self.page.mouse.move(rect["x"], rect["y"])
            self.page.mouse.down()
            self.page.mouse.move(rect["end"], rect["y"], steps=12)
            self.page.mouse.up()
            return self.page.evaluate("getSelection().toString()")
        self.assertEqual("", drag("#protected"))
        self.assertTrue(drag("#ordinary").strip())

    def test_06_editable_fields_clipboard_and_typing(self):
        self.open_fixture()
        self.page.locator("#input").focus()
        self.page.keyboard.press("Control+a")
        self.page.keyboard.press("Control+c")
        self.assertEqual("Editable field text", self.page.evaluate("navigator.clipboard.readText()"))
        self.page.keyboard.press("Control+x")
        self.assertEqual("", self.page.locator("#input").input_value())
        self.page.keyboard.press("Control+v")
        self.assertEqual("Editable field text", self.page.locator("#input").input_value())
        self.page.locator("#area").fill("Updated textarea")
        self.assertEqual("Updated textarea", self.page.locator("#area").input_value())
        self.page.locator("#editable").fill("Updated editable prose")
        expect(self.page.locator("#editable")).to_have_text("Updated editable prose")
        select_text(self.page, "#editable")
        self.assertFalse(copy_cancelled(self.page))

    def test_07_editor_frame_and_srcdoc_are_exempt(self):
        self.open_fixture()
        embedded = self.page.frame_locator("#preview")
        expect(embedded.locator("#protected")).to_be_visible()
        self.assertNotEqual("none", embedded.locator("#protected").evaluate("el => getComputedStyle(el).userSelect"))
        self.assertIsNone(embedded.locator("html").get_attribute("data-moon-content-protection-active"))
        self.page.evaluate("""() => {
          const iframe = document.createElement('iframe');
          iframe.id = 'srcdoc-editor';
          iframe.srcdoc = '<!doctype html><html data-moon-content-protection="on"><head><link rel="stylesheet" href="/content-protection.css"><script defer src="/content-protection.js"></script></head><body><main><p id="plain" data-moon-protect="text">Ordinary preview text</p><p id="sample" data-moon-protect="text" contenteditable="true">Editor text</p></main></body></html>';
          document.body.append(iframe);
        }""")
        editor = self.page.frame_locator("#srcdoc-editor")
        expect(editor.locator("#sample")).to_be_visible()
        self.assertNotEqual("none", editor.locator("#sample").evaluate("el => getComputedStyle(el).userSelect"))
        self.assertNotEqual("none", editor.locator("#plain").evaluate("el => getComputedStyle(el).userSelect"))
        self.assertIsNone(editor.locator("html").get_attribute("data-moon-content-protection-active"))
        editor.locator("#sample").fill("Edited")
        expect(editor.locator("#sample")).to_have_text("Edited")

    def test_08_no_opt_in_and_global_switch(self):
        fixture = (ROOT / FIXTURE.lstrip("/")).read_text()
        self.page.route("**/fixture.html*", lambda r: r.fulfill(
            content_type="text/html", body=fixture.replace('data-moon-content-protection="on"', 'data-moon-content-protection="off"')))
        self.open_fixture()
        self.expect_exempt("#protected")
        select_text(self.page, "#protected")
        self.assertFalse(copy_cancelled(self.page))
        self.page.unroute("**/fixture.html*")
        self.page.route("**/fixture.html*", lambda r: r.fulfill(
            content_type="text/html", body=fixture.replace(' data-moon-content-protection="on"', '')))
        self.open_fixture()
        self.expect_exempt("#protected")
        self.page.unroute("**/fixture.html*")
        source = SCRIPT.read_text()
        self.assertEqual(1, source.count("const MASTER_ENABLED = true;"))
        self.page.route("**/content-protection.js", lambda r: r.fulfill(
            content_type="application/javascript", body=source.replace("const MASTER_ENABLED = true;", "const MASTER_ENABLED = false;")))
        self.open_fixture()
        self.expect_exempt("#protected")
        self.assertIsNone(self.page.locator("html").get_attribute("data-moon-content-protection-active"))
        select_text(self.page, "#protected")
        self.assertFalse(copy_cancelled(self.page))

    def test_09_excluded_editor_path_even_if_opted_in(self):
        fixture = (ROOT / FIXTURE.lstrip("/")).read_text()
        for path in ("/editor-v2.html", "/editor.html", "/studio/index.html", "/editor-v2-previews/sample.html"):
            with self.subTest(path=path):
                self.page.route(f"**{path}*", lambda r: r.fulfill(content_type="text/html", body=fixture))
                self.page.goto(self.origin + path)
                self.expect_exempt("#protected")
                self.assertIsNone(self.page.locator("html").get_attribute("data-moon-content-protection-active"))

    def test_10_dynamic_eligibility_and_page_disable(self):
        self.open_fixture()
        self.expect_active("#dynamic")
        self.page.locator("#dynamic").evaluate("el => el.setAttribute('contenteditable','true')")
        expect(self.page.locator("#dynamic")).not_to_have_attribute("data-moon-protection-unit", "active")
        self.expect_exempt("#dynamic")
        self.page.locator("#dynamic").evaluate("el => el.removeAttribute('contenteditable')")
        self.expect_active("#dynamic")
        self.page.locator("#dynamic").evaluate("el => el.append(document.createElement('button'))")
        expect(self.page.locator("#dynamic")).not_to_have_attribute("data-moon-protection-unit", "active")
        self.expect_exempt("#dynamic")
        self.page.locator("html").evaluate("el => el.setAttribute('data-moon-content-protection','off')")
        expect(self.page.locator("html")).not_to_have_attribute("data-moon-content-protection-active", "true")
        self.expect_exempt("#protected")
        self.assertEqual(0, self.page.locator('[data-moon-protection-unit="active"]').count())
        select_text(self.page, "#protected")
        self.assertFalse(copy_cancelled(self.page))
        self.page.locator("html").evaluate("el => el.setAttribute('data-moon-content-protection','on')")
        self.expect_active("#protected")

    def test_11_keyboard_links_and_disclosures(self):
        self.open_fixture()
        self.page.locator("#inline-link").focus()
        self.page.keyboard.press("Enter")
        self.assertTrue(self.page.url.endswith("#target"))
        self.page.locator("#details-summary").focus()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#detail")).to_be_visible()
        self.expect_exempt("#detail")
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#detail")).not_to_be_visible()
        expect(self.page.locator("#target")).to_be_enabled()

    def test_12_layout_content_and_colours_unchanged(self):
        for width in (320, 390, 768, 1280):
            for theme in ("light", "dark"):
                with self.subTest(width=width, theme=theme):
                    self.page.set_viewport_size({"width": width, "height": 900})
                    self.page.emulate_media(color_scheme=theme)
                    self.open_fixture()
                    snapshot = """() => ({
                      text:document.querySelector('main').innerText,
                      boxes:[...document.querySelectorAll('main > h1,article > p,article > table')].map(el=> {
                        const b=el.getBoundingClientRect(), s=getComputedStyle(el);
                        return [b.x,b.y,b.width,b.height,s.fontSize,s.color,s.backgroundColor];
                      }),
                      bodyWidth:document.documentElement.scrollWidth
                    })"""
                    before = self.page.evaluate(snapshot)
                    self.page.locator("html").evaluate("el => el.setAttribute('data-moon-content-protection','off')")
                    expect(self.page.locator("html")).not_to_have_attribute("data-moon-content-protection-active", "true")
                    after = self.page.evaluate(snapshot)
                    self.assertEqual(before, after)
                    self.assertLessEqual(after["bodyWidth"], width)

    def test_13_javascript_disabled_fails_open(self):
        context = self.browser.new_context(java_script_enabled=False)
        try:
            page = context.new_page()
            page.goto(self.origin + FIXTURE)
            self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection-active"))
            self.assertNotEqual("none", user_select(page, "#protected"))
        finally:
            context.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
