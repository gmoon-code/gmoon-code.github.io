#!/usr/bin/env python3
"""Portfolio reflow through intermediate CSS viewport widths and theme changes.

Viewport-width simulations exercise the same responsive breakpoints as page
zoom; they are not native browser Ctrl+plus tests or a WCAG certificate.
"""
import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8765"
OUT = Path("accessibility-reflow-output/zoom")
PAGES = (
    "index.html", "research.html", "research-action.html", "research-scoping.html",
    "writing-biological-classification.html", "projects.html", "story-method.html",
    "research-methods-studio.html", "teaching.html", "teaching-ap-biology.html",
    "teaching-ap-chemistry.html", "teaching-ap-evolution.html",
    "teaching-osmosis-practice.html", "interests.html", "pungmul.html",
    "about.html", "contact.html", "cv.html", "updates.html",
) + tuple(p.name for p in sorted(Path(".").glob("update-u*.html")))
WIDTHS = (1440, 1281, 1280, 1200, 1141, 1140, 1100, 1025, 1024, 900, 640, 320, 1440)
DARK_WIDTHS = (1141, 1100, 1024, 320)
MEASURE = r"""() => {
  const main=document.querySelector('main'), header=document.querySelector('.topbar');
  const box=e=>e.getBoundingClientRect();
  const visible=e=>{const r=box(e),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.display!=='none'&&s.visibility!=='hidden'};
  const overlap=(a,b)=>Math.min(a.right,b.right)-Math.max(a.left,b.left)>3&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>3;
  const label=e=>e.tagName.toLowerCase()+':'+(e.innerText||e.alt||'').trim().slice(0,90);
  const errors=[];
  if(document.documentElement.scrollWidth>innerWidth+3)errors.push('document horizontal overflow');
  if(!main)return {errors:['main missing']};
  const insideScroller=e=>{for(let p=e.parentElement;p&&p!==main;p=p.parentElement){
    if(/auto|scroll/.test(getComputedStyle(p).overflowX)&&p.scrollWidth>p.clientWidth+2)return true;
  }return false};
  const walker=document.createTreeWalker(main,NodeFilter.SHOW_TEXT);
  const lines=[];let node;
  while((node=walker.nextNode())){
    const e=node.parentElement;
    if(!node.nodeValue.trim()||!e||e.closest('script,style,svg,canvas,template,[hidden],[aria-hidden="true"],.sr-only,.moon-free-placeholder')||!visible(e)||insideScroller(e))continue;
    const range=document.createRange();range.selectNodeContents(node);
    for(const r of range.getClientRects()){
      if(r.width<3||r.height<3)continue;
      if(r.left< -3||r.right>innerWidth+3)errors.push('text outside viewport: '+label(e));
      if(header&&visible(header)&&overlap(r,box(header)))errors.push('text intersects header: '+label(e));
      lines.push({r,e});
    }
  }
  if(main.classList.contains('home-page')){
    const intro=main.querySelector('.home-intro'), outside=main.querySelector('.home-outside-grid');
    const photos=[main.querySelector('img[data-moon-v2-added-id="c2e948d6-fbe2-4cef-96df-725095eb0139"]'),main.querySelector('img[data-moon-v2-added-id="10954918-6ea3-4b9e-b6b1-b86e4ac50f97"]')];
    if(!photos[0]||!intro?.contains(photos[0])||!photos[1]||!outside?.contains(photos[1]))errors.push('Home photos not in their respective sections');
    for(const photo of photos.filter(Boolean)){
      if(!visible(photo)||getComputedStyle(photo).position==='absolute')errors.push('Home photo not in visible document flow');
      if(lines.some(x=>overlap(x.r,box(photo))))errors.push('Home photograph overlaps reader text: '+photo.alt.slice(0,70));
    }
    const lead=intro?.querySelector('.home-lead'),actions=intro?.querySelector('.controls');
    if(!lead||!actions||box(lead).bottom>box(actions).top+2)errors.push('Home introduction overlaps action links');
    const next=main.querySelector('#teaching-research');
    if(next&&intro&&box(intro).bottom>box(next).top+2)errors.push('Home introduction overlaps next section');
  }
  const fixed=[...new Set(errors)];
  return {width:innerWidth,documentWidth:document.documentElement.scrollWidth,errors:fixed.slice(0,15),errorCount:fixed.length,theme:document.documentElement.dataset.moonTheme};
}"""

async def main():
    OUT.mkdir(parents=True,exist_ok=True)
    cases=[]
    async with async_playwright() as pw:
        browser=await pw.chromium.launch()
        for name in PAGES:
            page=await browser.new_page(viewport={"width":1440,"height":900},reduced_motion="reduce")
            captured=False
            try:
                response=await page.goto(BASE+"/"+name,wait_until="domcontentloaded",timeout=20000)
                if not response or response.status!=200:
                    raise RuntimeError("HTTP response is not 200")
                await page.evaluate("document.fonts.ready")
                for width in WIDTHS:
                    await page.set_viewport_size({"width":width,"height":900})
                    for theme in (("light","dark") if width in DARK_WIDTHS else ("light",)):
                        select=page.locator(".moon-appearance-select")
                        if await select.count():
                            await select.select_option(theme)
                        await page.evaluate("() => new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                        await page.evaluate("window.scrollTo(0,0)")
                        result=await page.evaluate(MEASURE)
                        result.update(page=name,requestedTheme=theme)
                        cases.append(result)
                        if result["errors"] and not captured:
                            await page.screenshot(path=str(OUT/(name.replace(".html","")+f"-{width}-{theme}.jpg")),type="jpeg",quality=75)
                            captured=True
                print(name, "PASS" if not any(c["errors"] for c in cases if c["page"]==name) else "CHECK", flush=True)
            except Exception as exc:
                cases.append({"page":name,"errors":[str(exc)[:400]]})
            finally:
                await page.close()
        await browser.close()
    failures=[c for c in cases if c["errors"]]
    result={"pages":len(PAGES),"cases":len(cases),"failedCases":len(failures),"failures":failures,"results":cases}
    (OUT/"summary.json").write_text(json.dumps(result,indent=2))
    print(f"Reflow: {len(PAGES)} pages, {len(cases)} cases, {len(failures)} failed")
    return bool(failures)

if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
