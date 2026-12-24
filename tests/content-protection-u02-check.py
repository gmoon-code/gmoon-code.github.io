"""Branch-only browser checks against the actual U02 article and Editor V2.

No live-site requests, GitHub writes, publication, or persistent user drafts.
The baseline is reconstructed reversibly from the pilot and checked against
the independently verified original Git blob hash before any browser runs.
"""
import base64
from contextlib import contextmanager
from functools import partial
from hashlib import sha1
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import os
import unittest
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "update-u02.html"
ORIGINAL_BLOB = "7474c45d58b2d20dd0da8927ebb24d32b8858734"
PAGE_MARKER = b' data-moon-content-protection="on"'
TEXT_MARKER = b' data-moon-protect="text"'
ASSETS = b'<link href="content-protection.css" rel="stylesheet"/><script defer src="content-protection.js"></script>'
ACTIVE = '[data-moon-protection-unit="active"]'
PROSE = '.prose > p[data-moon-protect="text"]'
REFERENCE = '.prose > h2:last-of-type ~ p'
ENGINE = os.environ.get("CONTENT_PROTECTION_ENGINE", "chromium")
AXE = ROOT / "node_modules/axe-core/axe.min.js"
UNPROTECTED_CONTROL_PATH = "tests/fixtures/content-protection/unprotected-article.html"
UNPROTECTED_CONTROL_BLOB = "f948ab2ed2f8bbf5a332ba91eb0af0d1f0002a33"
UNPROTECTED_CONTROL_TEXT = "Unrestricted sample prose for the permanent negative control."
FEED_ORIGINAL_BLOB = "4627e234985699f965425ca980fb1862f9dd9f49"
FEED_MARKS = {"U01":4,"U02":1,"U03":2,"U04":1,"U05":2,"U06":1,"U07":2,"U08":1,"U09":1,"U10":1,
              "U11":1,"U12":2,"U13":1,"U14":1,"U15":1,"U16":1,"U17":0,"U18":1,"U19":2,"U20":4}
FEED_PROSE = ".feed > article > .prose > p[data-moon-protect='text']"


def blob_hash(data):
    return sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verified_unprotected_control():
    # The negative control is a permanent synthetic article, never a release
    # candidate. Pin the actual stored source, without any protection assets
    # or dormant opt-in markers (including runtime unit markers).
    control = (ROOT / UNPROTECTED_CONTROL_PATH).read_bytes()
    assert blob_hash(control) == UNPROTECTED_CONTROL_BLOB, "Unprotected control source changed"
    for marker in (b"data-moon-content-protection", b"data-moon-protect", b"content-protection.css", b"content-protection.js"):
        assert marker not in control, "Unexpected protection marker/asset in permanent control"
    return control


def verified_feed_source():
    pilot = (ROOT / "updates.html").read_bytes()
    assert pilot.count(PAGE_MARKER) == 1
    assert pilot.count(TEXT_MARKER) == sum(FEED_MARKS.values()) == 30
    assert pilot.count(ASSETS) == 1
    baseline = pilot.replace(PAGE_MARKER, b"").replace(TEXT_MARKER, b"").replace(ASSETS, b"")
    assert blob_hash(baseline) == FEED_ORIGINAL_BLOB, "Original feed must be restored byte for byte"
    return pilot, baseline


def verified_source():
    pilot = ARTICLE.read_bytes()
    assert pilot.count(PAGE_MARKER) == 1
    assert pilot.count(TEXT_MARKER) == 16
    assert pilot.count(ASSETS) == 1
    baseline = pilot.replace(PAGE_MARKER, b"").replace(TEXT_MARKER, b"").replace(ASSETS, b"")
    assert blob_hash(baseline) == ORIGINAL_BLOB, "Original HTML must be restored byte for byte"
    assert TEXT_MARKER not in pilot.split(b"<h2>References</h2>", 1)[1]
    return pilot, baseline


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


def select_range(page, selector):
    page.evaluate("""selector => {
      const range=document.createRange();
      range.selectNodeContents(document.querySelector(selector));
      const selection=getSelection(); selection.removeAllRanges(); selection.addRange(range);
    }""", selector)


def prevented(page):
    return page.evaluate("""() => {
      const event=new ClipboardEvent('copy',{bubbles:true,cancelable:true});
      document.dispatchEvent(event); return event.defaultPrevented;
    }""")


def select_style(locator):
    return locator.evaluate("""el => {
      const style = getComputedStyle(el);
      return style.getPropertyValue('user-select') ||
             style.getPropertyValue('-webkit-user-select');
    }""")


class ArticlePilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pilot, cls.baseline = verified_source()
        cls.server = local_server()
        cls.origin = cls.server.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = getattr(cls.pw, ENGINE).launch(headless=True)
        print(f"Article pilot: {ENGINE} {cls.browser.version}; baseline blob {ORIGINAL_BLOB}", flush=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.__exit__(None, None, None)

    @contextmanager
    def page(self, *, baseline=False, width=1280, theme="light", editor=False, disabled=False):
        options = dict(viewport={"width": width, "height": 900}, java_script_enabled=not disabled)
        if ENGINE == "chromium":
            options["permissions"] = ["clipboard-read", "clipboard-write"]
        context = self.browser.new_context(**options)
        requests = []
        writes = []
        primary = self.baseline if baseline else self.pilot
        context.add_init_script("try{localStorage.setItem('moon-notes-appearance'," + json.dumps(theme) + ")}catch(e){}")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def route_request(route):
            req = route.request
            url = urlsplit(req.url)
            if url.netloc == urlsplit(self.origin).netloc:
                if req.method != "GET":
                    writes.append(req.method)
                    return route.abort()
                if url.path == "/update-u02.html" and baseline:
                    return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=primary)
                return route.continue_()
            if editor and url.netloc == "api.github.com":
                headers = {"access-control-allow-origin": "*", "access-control-allow-methods": "GET, OPTIONS",
                           "access-control-allow-headers": "*"}
                if req.method == "OPTIONS":
                    return route.fulfill(status=204, headers=headers)
                if req.method != "GET":
                    writes.append(req.method)
                    return route.abort()
                if unquote(url.path) == "/repos/gmoon-code/gmoon-code.github.io/contents/update-u02.html" and url.query == "ref=main":
                    requests.append(url.path)
                    return route.fulfill(status=200, content_type="application/json", headers=headers,
                        body=json.dumps({"type":"file","sha":blob_hash(self.pilot),"encoding":"base64",
                            "content":base64.b64encode(self.pilot).decode()}))
                return route.fulfill(status=404, content_type="application/json", headers=headers, body="{}")
            # Preview assembler may make site asset URLs absolute. Serve the
            # checked-out bytes locally rather than reaching the deployed site.
            if editor and url.netloc == "gmoon-code.github.io" and req.method == "GET":
                asset = (ROOT / unquote(url.path).lstrip("/")).resolve()
                if asset.is_relative_to(ROOT) and asset.is_file():
                    return route.fulfill(path=str(asset), headers={"access-control-allow-origin":"*"})
            if req.method not in ("GET", "OPTIONS"):
                writes.append(req.method)
            return route.abort()

        context.route("**/*", route_request)
        try:
            yield page, requests, writes, errors
        finally:
            context.close()

    def open_article(self, page):
        page.goto(self.origin + "/update-u02.html", wait_until="load")
        page.evaluate("document.fonts.ready")

    def test_01_exact_source_integrity(self):
        self.assertEqual(ORIGINAL_BLOB, blob_hash(self.baseline))
        self.assertNotEqual(self.baseline, self.pilot)
        self.assertEqual(16, self.pilot.count(TEXT_MARKER))
        self.assertEqual(1, self.pilot.count(PAGE_MARKER))
        print("Reversed pilot exactly to original Git blob; 16 paragraph opt-ins.", flush=True)

    def test_02_selective_prose_references_and_links(self):
        with self.page() as (page, _, writes, errors):
            self.open_article(page)
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active", "true")
            expect(page.locator(ACTIVE)).to_have_count(16)
            expect(page.locator(REFERENCE)).to_have_count(3)
            for unit in page.locator(PROSE).all():
                self.assertEqual("none", select_style(unit))
                self.assertEqual("active", unit.get_attribute("data-moon-protection-unit"))
            for element in page.locator(REFERENCE + ", .prose h2, .article-head h1, .article-meta p, .prose a, a.back, .site-nav a, .article-end a, .site-footer a").all():
                self.assertIn(select_style(element), ("auto", "text", "all"))
                self.assertIsNone(element.get_attribute("data-moon-protection-unit"))
            for selector, expected in ((PROSE, True), (REFERENCE, False), (".prose a", False),
                                       (".article-head h1", False), (".entry-date", False)):
                select_range(page, selector)
                self.assertEqual(expected, prevented(page), selector)
            page.evaluate("""() => {
              const r=document.createRange(), p=document.querySelector('.prose');
              r.setStart(p.querySelector('p'),0);r.setEndAfter(p.lastElementChild);
              const s=getSelection();s.removeAllRanges();s.addRange(r);
            }""")
            self.assertTrue(prevented(page))
            self.assertEqual([], writes)
            self.assertEqual([], errors)

    def test_03_mouse_selection_on_actual_article(self):
        with self.page() as (page, _, writes, errors):
            self.open_article(page)
            def drag(selector):
                loc = page.locator(selector).first
                loc.scroll_into_view_if_needed()
                page.evaluate("getSelection().removeAllRanges()")
                box = loc.evaluate("""el => {
                  const text=el.firstChild, r=document.createRange();
                  r.setStart(text,0);r.setEnd(text,Math.min(10,text.length));
                  const b=r.getBoundingClientRect();
                  return {x:b.left+1,y:b.top+b.height/2,end:b.right+1};
                }""")
                page.mouse.move(box["x"], box["y"])
                page.mouse.down()
                page.mouse.move(box["end"], box["y"], steps=12)
                page.mouse.up()
                return page.evaluate("getSelection().toString()")
            self.assertEqual("", drag(PROSE))
            self.assertTrue(drag(REFERENCE).strip(), "References must remain mouse-selectable")
            self.assertEqual([], writes)
            self.assertEqual([], errors)

    @unittest.skipUnless(ENGINE == "chromium", "native clipboard permission verified in Chromium")
    def test_04_native_clipboard(self):
        with self.page() as (page, _, writes, errors):
            self.open_article(page)
            page.bring_to_front()
            page.evaluate("navigator.clipboard.writeText('existing clipboard')")
            select_range(page, PROSE)
            page.keyboard.press("Control+c")
            self.assertEqual("existing clipboard", page.evaluate("navigator.clipboard.readText()"))
            select_range(page, REFERENCE)
            page.keyboard.press("Control+c")
            self.assertIn("Carlone", page.evaluate("navigator.clipboard.readText()"))
            select_range(page, ".prose a")
            page.keyboard.press("Control+c")
            self.assertEqual("https://doi.org/10.1002/tea.20237", page.evaluate("navigator.clipboard.readText()").strip())
            self.assertEqual([], writes)
            self.assertEqual([], errors)

    def test_05_layout_appearance_and_accessible_structure(self):
        snapshot = """() => ({
          title:document.title,
          text:document.querySelector('main').innerText,
          links:[...document.querySelectorAll('a')].map(a=>[a.textContent,a.getAttribute('href')]),
          theme:document.documentElement.dataset.moonTheme,
          width:document.documentElement.scrollWidth,
          boxes:[...document.querySelectorAll('header,nav,main,footer,h1,h2,p,a')].map(el=>{
            const b=el.getBoundingClientRect(),s=getComputedStyle(el);
            return [b.x,b.y,b.width,b.height,s.fontFamily,s.fontSize,s.lineHeight,s.color,s.backgroundColor];
          })
        })"""
        for width in (320,390,768,1280):
            for theme in ("light","dark"):
                with self.subTest(width=width,theme=theme):
                    results = []
                    for baseline in (True, False):
                        with self.page(baseline=baseline,width=width,theme=theme) as (page, _, writes, errors):
                            self.open_article(page)
                            expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                            result = page.evaluate(snapshot)
                            aria = page.locator("main").aria_snapshot()
                            picture = page.screenshot(full_page=True,animations="disabled")
                            self.assertEqual([],writes)
                            self.assertEqual([],errors)
                            results.append((result,aria,picture))
                    self.assertEqual(results[0][0],results[1][0],f"Layout/text/style mismatch {width}/{theme}")
                    self.assertEqual(results[0][1],results[1][1],f"Accessible structure mismatch {width}/{theme}")
                    self.assertTrue(results[0][2]==results[1][2],f"Rendered pixels mismatch {width}/{theme}")
                    print(f"Layout, visible rendering and main ARIA snapshot identical: {width}px {theme}; scroll width {results[1][0]['width']}",flush=True)

    def test_06_emulated_200_percent_text_enlargement(self):
        for width in (390,1280):
            results = []
            for baseline in (True,False):
                with self.page(baseline=baseline,width=width) as (page, _, writes, errors):
                    self.open_article(page)
                    result=page.evaluate("""() => {
                      const texts=[...document.querySelectorAll('main h1,main h2,main p,main a')];
                      const sizes=texts.map(e=>parseFloat(getComputedStyle(e).fontSize));
                      texts.forEach((e,i)=>e.style.fontSize=(sizes[i]*2)+'px');
                      return {scrollWidth:document.documentElement.scrollWidth,
                        mainHeight:document.querySelector('main').getBoundingClientRect().height,
                        bounds:texts.map(e=>{const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height]})};
                    }""")
                    results.append(result)
                    self.assertEqual([],writes)
                    self.assertEqual([],errors)
            self.assertEqual(results[0],results[1],f"200% CSS text enlargement baseline mismatch: {width}")
            print(f"200% CSS text enlargement unchanged at {width}px; scroll width {results[1]['scrollWidth']}",flush=True)

    @unittest.skipUnless(ENGINE == "chromium", "axe parity checked in Chromium")
    def test_07_axe_accessibility_parity(self):
        self.assertTrue(AXE.is_file(), "Install pinned axe-core before running")
        for width,theme in ((390,"light"),(1280,"dark")):
            results=[]
            for baseline in (True,False):
                with self.page(baseline=baseline,width=width,theme=theme) as (page, _, writes, errors):
                    self.open_article(page)
                    page.add_script_tag(path=str(AXE))
                    violations=page.evaluate("""async () => {
                      const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
                      return r.violations.map(v=>({id:v.id,targets:v.nodes.map(n=>JSON.stringify(n.target)).sort()})).sort((a,b)=>a.id.localeCompare(b.id));
                    }""")
                    results.append(violations)
                    self.assertEqual([],writes)
                    self.assertEqual([],errors)
            self.assertEqual(results[0],results[1],f"Added or changed axe violations: {width}/{theme}")
            print(f"axe baseline/pilot equal at {width}px {theme}: {len(results[1])} violation categories; {results[1]}",flush=True)

    def test_08_keyboard_appearance_navigation_and_opted_in_feed(self):
        with self.page() as (page, _, writes, errors):
            self.open_article(page)
            page.locator(".skip-link").focus()
            expect(page.locator(".skip-link")).to_be_focused()
            page.keyboard.press("Enter")
            self.assertTrue(page.url.endswith("#main"))
            page.locator(".moon-appearance-select").select_option("dark")
            expect(page.locator("html")).to_have_attribute("data-moon-theme","dark")
            page.locator(".moon-appearance-select").select_option("light")
            expect(page.locator("html")).to_have_attribute("data-moon-theme","light")
            page.locator("a.back").click()
            self.assertEqual(("/updates.html","U02"),(urlsplit(page.url).path,urlsplit(page.url).fragment))
            expect(page.locator("#U02")).to_be_visible()
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(30)
            expect(page.locator(".feed > article:not([hidden]) " + ACTIVE)).to_have_count(15)
            expect(page.locator("#U02 " + ACTIVE)).to_have_count(1)
            # U03 is explicitly opted in by Phase 4B. Keep the original
            # zero-active assertion on a verified, still-unprotected article.
            page.goto(self.origin+"/update-u03.html",wait_until="load")
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(2)
            # U07 is now explicitly opted in. Move the unchanged zero-active
            # assertion to U09, verified unprotected before Phase 4C.
            page.goto(self.origin+"/update-u07.html",wait_until="load")
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(2)
            expect(page.locator(".prose > p[data-moon-protect='text']")).to_have_count(2)
            for index in (1,2):
                expect(page.locator(f".prose > p:nth-of-type({index})")).to_have_attribute("data-moon-protection-unit","active")
            self.assertIsNone(page.locator(".prose > p:nth-of-type(3)").get_attribute("data-moon-protect"))
            self.assertIsNone(page.locator(".prose > p:nth-of-type(3) a").get_attribute("data-moon-protection-unit"))
            # U09 is explicitly opted in by Phase 4D. Phase 4E opts U12 in
            # and replaces it with the verified, still-unprotected U16 control.
            page.goto(self.origin+"/update-u09.html",wait_until="load")
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(12)
            expect(page.locator(".prose > p[data-moon-protect='text']")).to_have_count(12)
            for index in range(1,13):
                expect(page.locator(f".prose > p:nth-of-type({index})")).to_have_attribute("data-moon-protection-unit","active")
            for index in (13,14):
                self.assertIsNone(page.locator(f".prose > p:nth-of-type({index})").get_attribute("data-moon-protect"))
                self.assertIsNone(page.locator(f".prose > p:nth-of-type({index}) a").get_attribute("data-moon-protection-unit"))
            page.goto(self.origin+"/update-u12.html",wait_until="load")
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(2)
            expect(page.locator(".prose > p[data-moon-protect='text']")).to_have_count(2)
            for index in (1,2):
                expect(page.locator(f".prose > p:nth-of-type({index})")).to_have_attribute("data-moon-protection-unit","active")
            self.assertIsNone(page.locator(".prose > p:nth-of-type(3)").get_attribute("data-moon-protect"))
            self.assertIsNone(page.locator(".prose > p:nth-of-type(3) a").get_attribute("data-moon-protection-unit"))
            # Phase 4F opts U16 in, retaining the exact boundary test.
            page.goto(self.origin+"/update-u16.html",wait_until="load")
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
            expect(page.locator(ACTIVE)).to_have_count(17)
            expect(page.locator(".prose > p[data-moon-protect='text']")).to_have_count(17)
            for index in range(1,18):
                expect(page.locator(f".prose > p:nth-of-type({index})")).to_have_attribute("data-moon-protection-unit","active")
            expect(page.locator(".prose > h2[data-moon-protect],.prose ul [data-moon-protect],.moon-format [data-moon-protect]")).to_have_count(0)
            # The permanent synthetic article passed the preceding CI gate.
            # U18, U19 and U20 now have their own exact positive boundaries.
            for article,count in (("U18",5),("U19",2),("U20",4)):
                page.goto(self.origin+"/update-"+article.lower()+".html",wait_until="load")
                expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
                expect(page.locator(ACTIVE)).to_have_count(count)
                expect(page.locator(PROSE)).to_have_count(count)
                for index in range(1,count+1):
                    expect(page.locator(f".prose > p:nth-of-type({index})")).to_have_attribute("data-moon-protection-unit","active")
                expect(page.locator(".prose > h2[data-moon-protect],.prose ul [data-moon-protect],.article-head [data-moon-protect]")).to_have_count(0)
            # Transfer the unchanged strict zero-active and copy/select gate
            # to the verified permanent control, not another published article.
            verified_unprotected_control()
            page.goto(self.origin+"/"+UNPROTECTED_CONTROL_PATH,wait_until="load")
            self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection-active"))
            expect(page.locator(ACTIVE)).to_have_count(0)
            self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection"))
            expect(page.locator("[data-moon-protect]")).to_have_count(0)
            select_range(page,".prose > p:first-child")
            self.assertFalse(prevented(page))
            self.assertIn(select_style(page.locator(".prose > p:first-child")),("auto","text","all"))
            self.assertEqual([],writes)
            self.assertEqual([],errors)

    def test_09_javascript_disabled_and_page_rollback(self):
        with self.page(disabled=True) as (page, _, writes, errors):
            page.goto(self.origin+"/update-u02.html",wait_until="load")
            self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection-active"))
            self.assertNotEqual("none",select_style(page.locator(PROSE).first))
            self.assertEqual([],writes)
            self.assertEqual([],errors)
        with self.page() as (page, _, writes, errors):
            self.open_article(page)
            page.locator("html").evaluate("el=>el.removeAttribute('data-moon-content-protection')")
            expect(page.locator(ACTIVE)).to_have_count(0)
            self.assertNotEqual("none",select_style(page.locator(PROSE).first))
            select_range(page,PROSE)
            self.assertFalse(prevented(page))
            self.assertEqual([],writes)
            self.assertEqual([],errors)

    @unittest.skipUnless(ENGINE == "chromium", "actual Editor V2 edit/preview exercised in Chromium")
    def test_10_actual_editor_v2_source_edit_and_preview(self):
        with self.page(editor=True) as (page, requests, writes, errors):
            page.goto(self.origin+"/editor-v2.html?page=update-u02.html",wait_until="domcontentloaded")
            expect(page.locator("#liveAssetStatus")).to_contain_text("GitHub main source verified",timeout=35000)
            self.assertTrue(requests,"Editor must load the mock, exact branch source")
            live=page.frame_locator("#livePageFrame")
            para=live.locator(PROSE).first
            expect(para).to_be_visible()
            self.assertIsNone(live.locator("html").get_attribute("data-moon-content-protection-active"))
            expect(live.locator(ACTIVE)).to_have_count(0)
            original=para.text_content()
            para.click()
            expect(page.locator("#editLiveText")).to_be_enabled()
            page.locator("#editLiveText").click()
            expect(para).to_have_attribute("contenteditable","true")
            self.assertNotEqual("none",select_style(para))
            replacement=original+" Isolated editor test."
            para.fill(replacement)
            page.locator("#saveLiveText").click()
            expect(para).to_have_text(replacement)
            page.locator("#preview").click()
            expect(page.locator("#previewDialog")).to_be_visible()
            preview=page.frame_locator("#previewFrame")
            expect(preview.locator(PROSE).first).to_have_text(replacement)
            self.assertIsNone(preview.locator("html").get_attribute("data-moon-content-protection-active"))
            expect(preview.locator(ACTIVE)).to_have_count(0)
            expect(preview.locator(REFERENCE)).to_have_count(3)
            page.locator("#closePreview").click()
            page.locator("#undo").click()
            expect(para).to_have_text(original)
            self.assertEqual([],writes,"No remote writes permitted during the editor test")
            self.assertEqual([],errors)
            print("Actual Editor V2: source mocked from exact branch bytes; local text edit, preview, undo, references and no remote writes verified.",flush=True)

    def test_11_permanent_unprotected_article_control(self):
        control = verified_unprotected_control()
        self.assertEqual(UNPROTECTED_CONTROL_BLOB,blob_hash(control))
        selectors = (".article-head h1", ".prose > p:first-child",
                     ".prose > p:nth-of-type(2)", ".prose > p:nth-of-type(2) em",
                     ".prose h2", ".prose ul li", ".prose ul li a", ".article-end a")
        for width,theme in ((390,"light"),(1280,"dark")):
            with self.subTest(width=width,theme=theme),self.page(width=width,theme=theme) as (page,_,writes,errors):
                # Navigate directly from a protected real article, so any
                # accidental protection leakage is exercised as well.
                self.open_article(page)
                expect(page.locator(ACTIVE)).to_have_count(16)
                response=page.goto(self.origin+"/"+UNPROTECTED_CONTROL_PATH,wait_until="load")
                self.assertIsNotNone(response)
                self.assertEqual(200,response.status)
                page.evaluate("document.fonts.ready")
                expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection"))
                self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection-active"))
                expect(page.locator(ACTIVE)).to_have_count(0)
                expect(page.locator("[data-moon-protect],[data-moon-protection-unit]")).to_have_count(0)
                expect(page.locator(".prose > p")).to_have_count(2)
                for selector in selectors:
                    loc=page.locator(selector)
                    expect(loc).to_have_count(1)
                    self.assertIn(select_style(loc),("auto","text","all"),selector)
                    select_range(page,selector)
                    self.assertFalse(page.evaluate("getSelection().isCollapsed"),selector)
                    self.assertFalse(prevented(page),selector)
                # Actual drag selection on the first narrative paragraph.
                para=page.locator(".prose > p:first-child")
                para.scroll_into_view_if_needed()
                page.evaluate("getSelection().removeAllRanges()")
                box=para.evaluate("""el=>{
                  const t=el.firstChild,r=document.createRange();r.setStart(t,0);r.setEnd(t,8);
                  const b=r.getBoundingClientRect();return [b.left+1,b.top+b.height/2,b.right+1];
                }""")
                page.mouse.move(box[0],box[1]);page.mouse.down()
                page.mouse.move(box[2],box[1],steps=10);page.mouse.up()
                self.assertTrue(page.evaluate("getSelection().toString().trim()"),"Permanent control mouse selection failed")
                if ENGINE=="chromium":
                    page.bring_to_front()
                    page.evaluate("navigator.clipboard.writeText('control sentinel')")
                    select_range(page,".prose > p:first-child")
                    page.keyboard.press("Control+c")
                    self.assertEqual(UNPROTECTED_CONTROL_TEXT,page.evaluate("navigator.clipboard.readText()").strip())
                link=page.locator(".prose ul li a")
                expect(link).to_have_attribute("href","#fixture-resource")
                link.focus();expect(link).to_be_focused()
                link.press("Enter")
                expect(page).to_have_url(self.origin+"/"+UNPROTECTED_CONTROL_PATH+"#fixture-resource")
                expect(page.locator("#fixture-resource")).to_have_text("Local fixture destination.")
                expect(page.locator(ACTIVE)).to_have_count(0)
                self.assertEqual([],writes)
                self.assertEqual([],errors)
                print(f"Permanent unprotected article control: exact blob {UNPROTECTED_CONTROL_BLOB}, zero-active, mouse selection, copy and local keyboard navigation at {width}px {theme}",flush=True)


if __name__=="__main__":
    unittest.main(verbosity=2)
