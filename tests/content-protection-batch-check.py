"""Phase 4A checks: three exact-source article pilots and their special content.

Run on the isolated feature branch, with no remote writes or live page requests.
The Phase 2 fixture and U02 checks remain separate, unchanged suites.
"""
import base64
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import unittest
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("u02_checks", ROOT / "tests/content-protection-u02-check.py")
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
ENGINE = os.environ.get("CONTENT_PROTECTION_ENGINE", "chromium")
SPECS = {
    "U01": ("f84641dc51ddfc8b1bb333b952e823b5a3df285a", 4, "2026-10-25"),
    "U13": ("052e91ce88e049535db934fa9f33f02dd4b914a8", 14, "2026-11-18"),
    "U17": ("cfb091342d347cdcd0c6983f923a1956f88eb0df", 5, "2026-11-29"),
}
MAP_PATH = "assets/updates/colour-map.html"
MAP_BLOB = "7f39234584246c89121b1ca3a20acc24c2e27d43"
ACTIVE, PROSE = common.ACTIVE, common.PROSE
AXE = ROOT / "node_modules/axe-core/axe.min.js"

def path_for(article):
    return "update-" + article.lower() + ".html"

def sources(article):
    blob, count, _ = SPECS[article]
    pilot = (ROOT / path_for(article)).read_bytes()
    assert pilot.count(common.PAGE_MARKER) == 1
    assert pilot.count(common.TEXT_MARKER) == count
    assert pilot.count(common.ASSETS) == 1
    baseline = pilot.replace(common.PAGE_MARKER, b"").replace(common.TEXT_MARKER, b"").replace(common.ASSETS, b"")
    assert common.blob_hash(baseline) == blob, article + " original HTML mismatch"
    return pilot, baseline

def select_copy(page, selector, blocked):
    common.select_range(page, selector)
    assert not page.evaluate("getSelection().isCollapsed"), selector
    assert common.prevented(page) == blocked, selector

def wait_article(page, article):
    page.evaluate("document.fonts.ready")
    if article == "U17":
        frame = page.frame_locator(".colour-frame")
        expect(frame.locator(".swatch")).to_have_count(22)
        frame.locator("main").evaluate("() => document.fonts.ready")


# The article's existing iframe load handler and ResizeObserver update its
# height asynchronously. A fonts/swatch readiness check alone does not
# prove the parent's geometry has settled. Preserve exact equality and
# require the iframe to agree with its own existing sizing formula.
ENLARGE_TEXT = """()=>{
  const els=[...document.querySelectorAll('main h1,main h2,main p,main a,main th,main td')];
  const sizes=els.map(e=>parseFloat(getComputedStyle(e).fontSize));
  els.forEach((e,i)=>e.style.fontSize=(sizes[i]*2)+'px');
  return [document.documentElement.scrollWidth,...els.map(e=>{const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height]})];
}"""

U17_STABLE_GEOMETRY = """async()=>{
  const f=document.querySelector('.colour-frame'), d=f.contentDocument;
  await Promise.all([document.fonts.ready,d.fonts.ready]);
  const rect=e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]};
  const capture=()=>{
    const b=d.body,cs=f.contentWindow.getComputedStyle(b),outer=getComputedStyle(f);
    const marginTop=parseFloat(cs.marginTop),marginBottom=parseFloat(cs.marginBottom);
    const expected=Math.ceil(b.getBoundingClientRect().height+marginTop+marginBottom+4);
    const attr=Number(f.getAttribute('height'));
    const iframe=rect(f);
    return {
      ready:document.readyState==='complete'&&d.readyState==='complete'&&
        document.fonts.status==='loaded'&&d.fonts.status==='loaded'&&
        d.querySelectorAll('.swatch').length===22,
      sizingMatches:attr===expected&&iframe[3]===Math.max(expected,parseFloat(outer.minHeight)),
      heightAttr:attr,expectedHeight:expected,iframe,
      childBody:rect(b),childMargins:[marginTop,marginBottom],
      childViewport:[f.contentWindow.innerWidth,f.contentWindow.innerHeight],
      childScroll:[d.documentElement.scrollWidth,d.documentElement.scrollHeight,b.scrollHeight],
      figure:rect(f.closest('figure')),resource:rect(document.querySelector('.resource-link')),
      geometry:[document.documentElement.scrollWidth,
        ...[...document.querySelectorAll('main h1,main h2,main p,main a,main th,main td')].map(rect)]
    };
  };
  return await new Promise(resolve=>{
    const start=performance.now();
    let latest=null,previous=null,stableFrames=0,stableSince=start,samples=0,trace=[];
    const finish=ok=>{clearTimeout(timer);cancelAnimationFrame(raf);
      resolve({ok,samples,stableFrames,stableMs:Math.round(performance.now()-stableSince),
        latest,trace});};
    let raf=0;
    const timer=setTimeout(()=>finish(false),5000);
    const step=()=>{
      const now=performance.now();
      latest=capture();samples++;
      const signature=JSON.stringify(latest);
      if(signature!==previous){
        previous=signature;stableFrames=1;stableSince=now;
        const {geometry,...detail}=latest;
        trace.push({ms:Math.round(now-start),...detail});
      }else{
        stableFrames++;
      }
      if(latest.ready&&latest.sizingMatches&&stableFrames>=5&&now-stableSince>=200){
        finish(true);return;
      }
      raf=requestAnimationFrame(step);
    };
    step();
  });
}"""

def stable_u17_geometry(page, label):
    result = page.evaluate(U17_STABLE_GEOMETRY)
    print(f"U17 sizing {label}: {json.dumps(result,sort_keys=True)}",flush=True)
    assert result["ok"], f"U17 did not reach exact stable geometry: {label}: {result}"
    # No geometry tolerance, fixed sleep, resize mutation, or retry-on-failure.
    return result["latest"]

class BatchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = {article: sources(article) for article in SPECS}
        cls.server = common.local_server()
        cls.origin = cls.server.__enter__()
        cls.pw = sync_playwright().start()
        cls.browser = getattr(cls.pw, ENGINE).launch(headless=True)
        print(f"Phase 4A: {ENGINE} {cls.browser.version}", flush=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.__exit__(None, None, None)

    @contextmanager
    def page(self, article, *, baseline=False, width=1280, theme="light", editor=False, disabled=False):
        options = dict(viewport={"width": width, "height": 900}, java_script_enabled=not disabled)
        if ENGINE == "chromium":
            options["permissions"] = ["clipboard-read", "clipboard-write"]
        context = self.browser.new_context(**options)
        context.add_init_script("try{localStorage.setItem('moon-notes-appearance'," + json.dumps(theme) + ")}catch(e){}")
        page = context.new_page()
        requests, writes, errors = [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        primary = self.source[article][1 if baseline else 0]

        def route_request(route):
            req = route.request
            url = urlsplit(req.url)
            if url.netloc == urlsplit(self.origin).netloc:
                if req.method != "GET":
                    writes.append(req.method)
                    return route.abort()
                if url.path == "/" + path_for(article):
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
                if unquote(url.path) == "/repos/gmoon-code/gmoon-code.github.io/contents/" + path_for(article) and url.query == "ref=main":
                    requests.append(url.path)
                    return route.fulfill(status=200, content_type="application/json", headers=headers,
                        body=json.dumps({"type": "file", "sha": common.blob_hash(primary), "encoding": "base64",
                                         "content": base64.b64encode(primary).decode()}))
                return route.fulfill(status=404, content_type="application/json", headers=headers, body="{}")
            if editor and url.netloc == "gmoon-code.github.io" and req.method == "GET":
                asset = (ROOT / unquote(url.path).lstrip("/")).resolve()
                if asset.is_relative_to(ROOT) and asset.is_file():
                    return route.fulfill(path=str(asset), headers={"access-control-allow-origin":"*"})
            if req.method not in ("GET", "OPTIONS"):
                writes.append(req.method)
            return route.abort()

        context.route("**/*", route_request)
        try:
            yield page, requests
            self.assertEqual([], writes, article + " remote writes")
            self.assertEqual([], errors, article + " page errors")
        finally:
            context.close()

    def open(self, page, article, disabled=False):
        page.goto(self.origin + "/" + path_for(article), wait_until="load")
        if not disabled:
            wait_article(page, article)

    def test_01_exact_original_sources_and_figure_asset(self):
        for article, (blob, count, _) in SPECS.items():
            with self.subTest(article=article):
                pilot, baseline = self.source[article]
                self.assertEqual(blob, common.blob_hash(baseline))
                self.assertEqual(count, pilot.count(common.TEXT_MARKER))
                print(f"{article}: exact original Git blob {blob}; {count} opt-ins", flush=True)
        self.assertEqual(MAP_BLOB, common.blob_hash((ROOT / MAP_PATH).read_bytes()))

    def test_02_selection_boundaries_and_exemptions(self):
        selectors = {
            "U01": [".related-update a", ".article-head h1", ".entry-date"],
            "U13": [".table-number", ".table-title", ".table-note", "table th", "table td", ".prose h2:last-of-type + p", ".prose a"],
            "U17": [".prose > p:first-child", ".figure-number", ".figure-title", ".resource-link a", ".prose ul li a"],
        }
        for article, (_, count, date) in SPECS.items():
            with self.subTest(article=article), self.page(article) as (page, _):
                self.open(page, article)
                expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active", "true")
                expect(page.locator(ACTIVE)).to_have_count(count)
                expect(page.locator(PROSE)).to_have_count(count)
                expect(page.locator(".entry-date time")).to_have_attribute("datetime", date)
                for loc in page.locator(PROSE).all():
                    self.assertEqual("none", common.select_style(loc))
                    self.assertEqual("active", loc.get_attribute("data-moon-protection-unit"))
                for loc in page.locator("main a, main h1, main h2, main header p, .moon-format, .moon-format *, .prose ul li").all():
                    self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                    if loc.evaluate("el=>el.matches('iframe')"):
                        continue
                    self.assertIn(common.select_style(loc), ("auto", "text", "all"))
                for selector in selectors[article] + [".entry-date", ".article-head h1", ".article-end a"]:
                    select_copy(page, selector, False)
                select_copy(page, PROSE, True)
                page.evaluate("""() => {
                  const r=document.createRange();r.selectNodeContents(document.querySelector('main'));
                  const s=getSelection();s.removeAllRanges();s.addRange(r);
                }""")
                self.assertTrue(common.prevented(page))
                # Real mouse drag on the first protected paragraph, then on the title.
                for selector, should_select in ((PROSE, False), (".article-head h1", True)):
                    loc=page.locator(selector).first
                    loc.scroll_into_view_if_needed()
                    page.evaluate("getSelection().removeAllRanges()")
                    box=loc.evaluate("""el=>{
                      const t=el.firstChild,r=document.createRange();r.setStart(t,0);r.setEnd(t,Math.min(8,t.length));
                      const b=r.getBoundingClientRect();return [b.left+1,b.top+b.height/2,b.right+1];
                    }""")
                    page.mouse.move(box[0],box[1]);page.mouse.down()
                    page.mouse.move(box[2],box[1],steps=10);page.mouse.up()
                    self.assertEqual(should_select,bool(page.evaluate("getSelection().toString().trim()")), selector)
                print(f"{article}: selective copy, mixed selection, date, references and mouse selection", flush=True)

    @unittest.skipUnless(ENGINE == "chromium", "actual clipboard via Chromium")
    def test_03_real_clipboard(self):
        exemptions = {"U01": (".related-update a", "Pungmul"), "U13": (".table-note", "fictional students"),
                      "U17": (".figure-title", "Comparison of two scientific colour maps")}
        for article, (selector, excerpt) in exemptions.items():
            with self.subTest(article=article), self.page(article) as (page, _):
                self.open(page, article)
                page.bring_to_front()
                page.evaluate("navigator.clipboard.writeText('existing clipboard')")
                common.select_range(page, PROSE)
                page.keyboard.press("Control+c")
                self.assertEqual("existing clipboard", page.evaluate("navigator.clipboard.readText()"))
                common.select_range(page, selector)
                page.keyboard.press("Control+c")
                self.assertIn(excerpt, page.evaluate("navigator.clipboard.readText()"))

    def test_04_responsive_appearance_and_accessibility_tree(self):
        snapshot = """() => ({
          text:document.querySelector('main').innerText, title:document.title,
          theme:document.documentElement.dataset.moonTheme, width:document.documentElement.scrollWidth,
          links:[...document.querySelectorAll('a')].map(a=>[a.textContent,a.getAttribute('href')]),
          boxes:[...document.querySelectorAll('header,nav,main,footer,h1,h2,p,a,table,th,td,figure,iframe')].map(e=>{
            const b=e.getBoundingClientRect(),s=getComputedStyle(e);
            return [b.x,b.y,b.width,b.height,s.fontFamily,s.fontSize,s.color,s.backgroundColor,s.lineHeight];
          })
        })"""
        for article in SPECS:
            for width in (320,390,768,1280):
                for theme in ("light","dark"):
                    with self.subTest(article=article,width=width,theme=theme):
                        results=[]
                        for baseline in (True, False):
                            with self.page(article, baseline=baseline, width=width, theme=theme) as (page,_):
                                self.open(page,article)
                                expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                                data=page.evaluate(snapshot)
                                tree=page.locator("main").aria_snapshot()
                                picture=page.screenshot(full_page=True,animations="disabled")
                                results.append((data,tree,picture))
                        self.assertEqual(results[0][0],results[1][0])
                        self.assertEqual(results[0][1],results[1][1])
                        self.assertTrue(results[0][2]==results[1][2],"Screenshot bytes changed")
                        print(f"{article}: identical layout, screenshot and main accessibility tree at {width}px {theme}; scroll width {results[1][0]['width']}",flush=True)

    def test_05_table_and_caption_exempt_and_scrollable(self):
        results=[]
        for baseline in (True,False):
            with self.page("U13",baseline=baseline,width=320) as (page,_):
                self.open(page,"U13")
                table=page.locator("table.interaction-contributions")
                expect(table.locator("thead th")).to_have_count(3)
                expect(table.locator("tbody tr")).to_have_count(4)
                expect(table.locator("tbody td")).to_have_count(12)
                region=page.locator(".table-scroll")
                region.focus();expect(region).to_be_focused()
                scroll=region.evaluate("""el=>{const d=[el.clientWidth,el.scrollWidth];el.scrollLeft=el.scrollWidth;return [...d,el.scrollLeft]}""")
                self.assertGreater(scroll[1],scroll[0]);self.assertGreater(scroll[2],0)
                select_copy(page,".table-note",False)
                select_copy(page,"table td",False)
                select_copy(page,".prose h2:last-of-type + p",False)
                results.append((table.inner_text(),scroll,region.get_attribute("aria-label")))
        self.assertEqual(*results)
        print("U13: table headings, 12 cells, caption/note, citation, focus and narrow-screen horizontal scrolling unchanged",flush=True)

    def test_06_colour_map_controls_and_frame_exemption(self):
        results=[]
        for baseline in (True,False):
            with self.page("U17",baseline=baseline,width=390) as (page,_):
                self.open(page,"U17")
                frame=page.frame_locator(".colour-frame")
                expect(frame.locator("html")).not_to_have_attribute("data-moon-content-protection-active","true")
                expect(frame.locator(ACTIVE)).to_have_count(0)
                expect(frame.locator(".value")).to_have_count(22)
                swatches=frame.locator(".swatch")
                def colours():
                    return swatches.evaluate_all("els=>els.map(e=>[e.style.background,e.getAttribute('aria-label')])")
                initial=colours()
                frame.locator("#grey").focus()
                frame.locator("#grey").press("Enter")
                expect(frame.locator("#grey")).to_have_attribute("aria-pressed","true")
                grey=colours()
                self.assertNotEqual(initial,grey)
                frame.locator("#values").uncheck()
                expect(frame.locator(".value")).to_have_count(0)
                frame.locator("#values").check()
                expect(frame.locator(".value")).to_have_count(22)
                frame.locator("#colour").click()
                expect(frame.locator("#colour")).to_have_attribute("aria-pressed","true")
                self.assertEqual(initial,colours())
                paragraph=frame.locator("main > p").first
                self.assertIn(common.select_style(paragraph),("auto","text","all"))
                self.assertTrue(paragraph.evaluate("""el=>{
                  const r=document.createRange();r.selectNodeContents(el);
                  const s=getSelection();s.removeAllRanges();s.addRange(r);
                  const e=new ClipboardEvent('copy',{bubbles:true,cancelable:true});document.dispatchEvent(e);
                  return !s.isCollapsed&&!e.defaultPrevented;
                }"""))
                results.append((initial,grey,frame.locator(".value").all_text_contents(),frame.locator("#explanation").inner_text()))
                page.locator(".resource-link a").click()
                self.assertTrue(page.url.endswith(MAP_PATH))
                expect(page.locator(".swatch")).to_have_count(22)
                expect(page.locator(ACTIVE)).to_have_count(0)
        self.assertEqual(*results)
        print("U17: 22 swatches, 2°C value labels, keyboard greyscale, colour restore, checkbox, selectable frame text and direct resource link unchanged",flush=True)

    def test_07_fail_open_navigation_and_text_enlargement(self):
        for article in SPECS:
            with self.subTest(article=article):
                with self.page(article,disabled=True) as (page,_):
                    self.open(page,article,disabled=True)
                    expect(page.locator(ACTIVE)).to_have_count(0)
                    self.assertIn(common.select_style(page.locator(PROSE).first),("auto","text","all"))
                with self.page(article) as (page,_):
                    self.open(page,article)
                    page.locator("html").evaluate("el=>el.removeAttribute('data-moon-content-protection')")
                    expect(page.locator(ACTIVE)).to_have_count(0)
                    select_copy(page,PROSE,False)
                    page.locator("a.back").click()
                    self.assertTrue(page.url.endswith("updates.html#"+article))
                    expect(page.locator(ACTIVE)).to_have_count(0)
                for width in (390,1280):
                    if article != "U17":
                        results=[]
                        for baseline in (True,False):
                            with self.page(article,baseline=baseline,width=width) as (page,_):
                                self.open(page,article)
                                results.append(page.evaluate(ENLARGE_TEXT))
                        self.assertEqual(*results)
                        continue

                    # Four independent pairs per width, reversing order on
                    # alternating pairs. Compare both versions to each other
                    # and to their own previous settled measurements.
                    reference={}
                    for pair in range(4):
                        with self.subTest(width=width,pair=pair+1):
                            results={}
                            for baseline in ((True,False) if pair%2==0 else (False,True)):
                                version="baseline" if baseline else "pilot"
                                label=f"{ENGINE}/{width}px/pair-{pair+1}/{version}"
                                with self.page(article,baseline=baseline,width=width) as (page,_):
                                    self.open(page,article)
                                    before=stable_u17_geometry(page,label+"/before")
                                    # Keep original doubling and immediate
                                    # measurement as diagnostic evidence.
                                    immediate=page.evaluate(ENLARGE_TEXT)
                                    after=stable_u17_geometry(page,label+"/after")
                                    print(f"U17 immediate {label}: {json.dumps(immediate)}; "
                                          f"matches settled={immediate==after['geometry']}",flush=True)
                                    state=(before,after)
                                    if version in reference:
                                        self.assertEqual(reference[version],state,
                                                         label+" same-version repeat mismatch")
                                    else:
                                        reference[version]=state
                                    results[version]=state
                            # Exact comparison at both original and doubled
                            # size, including all prior text rectangles and
                            # actual iframe, body, figure and resource geometry.
                            self.assertEqual(results["baseline"],results["pilot"],
                                             f"U17 exact settled parity mismatch at {width}px pair {pair+1}")
                            print(f"U17 exact settled parity: {width}px pair {pair+1}/4",flush=True)
                print(f"{article}: fail-open, feed navigation and 200% simulated text enlargement parity",flush=True)

    @unittest.skipUnless(ENGINE == "chromium", "axe accessibility checker in Chromium")
    def test_08_automated_accessibility_parity(self):
        self.assertTrue(AXE.is_file())
        for article in SPECS:
            for width,theme in ((390,"light"),(1280,"dark")):
                with self.subTest(article=article,width=width,theme=theme):
                    results=[]
                    for baseline in (True,False):
                        with self.page(article,baseline=baseline,width=width,theme=theme) as (page,_):
                            self.open(page,article)
                            page.add_script_tag(path=str(AXE))
                            results.append(page.evaluate("""async()=>{
                              const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
                              return r.violations.map(v=>({id:v.id,targets:v.nodes.map(n=>JSON.stringify(n.target)).sort()})).sort((a,b)=>a.id.localeCompare(b.id));
                            }"""))
                    self.assertEqual(*results)
                    print(f"{article}: axe parity at {width}px {theme}, {len(results[1])} violation categories: {results[1]}",flush=True)

    def test_09_editor_v2_edit_preview_undo(self):
        for article in SPECS:
            with self.subTest(article=article), self.page(article,editor=True) as (page,requests):
                page.goto(self.origin+"/editor-v2.html?page="+path_for(article),wait_until="domcontentloaded")
                expect(page.locator("#liveAssetStatus")).to_contain_text("GitHub main source verified",timeout=35000)
                self.assertTrue(requests)
                live=page.frame_locator("#livePageFrame")
                para=live.locator(PROSE).nth(1 if article=="U01" else 0)
                expect(para).to_be_visible()
                expect(live.locator(ACTIVE)).to_have_count(0)
                original=para.text_content()
                para.click();expect(page.locator("#editLiveText")).to_be_enabled()
                page.locator("#editLiveText").click()
                expect(para).to_have_attribute("contenteditable","true")
                self.assertIn(common.select_style(para),("auto","text","all"))
                replacement=original+" Isolated editor check."
                para.fill(replacement);page.locator("#saveLiveText").click()
                expect(para).to_have_text(replacement)
                page.locator("#preview").click();expect(page.locator("#previewDialog")).to_be_visible()
                preview=page.frame_locator("#previewFrame")
                expect(preview.locator(PROSE).nth(1 if article=="U01" else 0)).to_have_text(replacement)
                expect(preview.locator(ACTIVE)).to_have_count(0)
                if article=="U01":
                    expect(preview.locator(".prose > p").first.locator("em")).to_have_count(3)
                elif article=="U13":
                    expect(preview.locator("table tbody td")).to_have_count(12)
                    expect(preview.locator(".table-note")).to_contain_text("fictional students")
                else:
                    expect(preview.locator(".colour-frame")).to_have_count(1)
                    expect(preview.locator(".prose ul li")).to_have_count(3)
                page.locator("#closePreview").click();page.locator("#undo").click()
                expect(para).to_have_text(original)
                print(f"{article}: actual Editor V2 source/edit/preview/undo and special content verified",flush=True)

if __name__ == "__main__":
    unittest.main(verbosity=2)
