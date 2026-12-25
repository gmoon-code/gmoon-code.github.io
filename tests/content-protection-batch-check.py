"""Phase 4A/4B/4C/4D/4E/4F checks: exact-source article pilots and their special content.

Run on the isolated feature branch, with no remote writes or live page requests.
The Phase 2 fixture and U02 checks remain separate suites.
"""
import base64
from contextlib import contextmanager
import importlib.util
from hashlib import sha256
import json
import math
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
    "U03": ("f86a1d375657b6dff9eae422625c6b6e3bf37a1c", 2, "2026-12-04"),
    "U04": ("cdab2c061cec32850c82256e6bf6b62bf631dfdf", 11, "2026-10-11"),
    "U05": ("9cfd0893e07a0b8d466c1a23b2c83c98af6a8a83", 2, "2026-12-05"),
    "U06": ("aacfb54f84d7dcffe41cd753014ccb7b6f1f1f45", 11, "2026-11-15"),
    "U07": ("2dba09633f15fe949f988398822e2d57d10224f0", 2, "2026-08-23"),
    "U08": ("8819da9c355d198feb33fb3e1809eba96db85625", 7, "2026-10-30"),
    "U09": ("2e7639d76760c9dee9ade5030f7823579ba5b850", 12, "2026-09-06"),
    "U10": ("2a85aff68d0ca00e9a4123e3c855986ff094c278", 22, "2026-11-10"),
    "U11": ("5349bc080484b452d463c036d46f63e09bb6a8cc", 8, "2026-10-21"),
    "U12": ("62d5e525605982d4a7d052634ac6496dd768df7d", 2, "2026-10-21"),
    "U14": ("6c081656a3bc93a14d6e0a6c398d592be46afde2", 7, "2026-09-07"),
    "U15": ("bed02e12db016a4f57bfcc1dff39e48a23644a55", 7, "2026-08-25"),
    "U16": ("1037be4ef1327303f569bc517c11d79de62a02e7", 17, "2026-09-28"),
    "U18": ("840ce7805fe031a564a55c0a05438a9b7439c965", 5, "2026-12-12"),
    "U19": ("f53154ba9d0dd28c0f56e5397c0d72866389d1fd", 2, "2026-12-13"),
    "U20": ("3fe1f9a2917d38596760860ca38cd2f0fd232227", 4, "2026-12-20"),
}
MAP_PATH = "assets/updates/colour-map.html"
MAP_BLOB = "7f39234584246c89121b1ca3a20acc24c2e27d43"
U06_FIGURE = "assets/updates/figures/U06-claim-approval.svg"
U06_FIGURE_BLOB = "4988698a37ae18ea7d71edf5cfaf45e8f6798101"
U06_FIGURE_ALT = "69 of 124 claims approved (55.6%) for large enterprises; 19 of 50 (38.0%) for small and medium-sized enterprises."
U07_SOURCE = "https://www.research.autodesk.com/publications/same-stats-different-graphs/"
PHASE5_TITLES = {
    "U18": "NASA's Terra Satellite Mission",
    "U19": "Gordon Gould's Research Notebooks",
    "U20": "Surrealist Artists' Books"
}
PHASE5_REFERENCES = {
    "U18": [
        [
            "https://science.nasa.gov/blogs/science-news/2026/11/17/nasas-terra-mission-to-end/",
            "NASA — Terra mission announcement"
        ],
        [
            "https://ladsweb.modaps.eosdis.nasa.gov/learn/modis-to-viirs-transition/",
            "NASA — MODIS to VIIRS transition"
        ],
        [
            "https://worldview.earthdata.nasa.gov/",
            "NASA Worldview"
        ]
    ],
    "U19": [
        [
            "https://blogs.loc.gov/manuscripts/2026/12/the-poetry-of-lasers-and-gordon-goulds-notebook-1/",
            "Library of Congress — The Poetry of Lasers, and Gordon Gould’s Notebook #1"
        ],
        [
            "https://findingaids.loc.gov/repositories/19/resources/6961",
            "Library of Congress — Gordon Gould Papers"
        ]
    ],
    "U20": [
        [
            "https://www.moma.org/calendar/exhibitions/5918",
            "MoMA — The Surrealist Book: Tomorrow Lives in Mirrors"
        ],
        [
            "https://www.moma.org/collection/works/illustratedbooks/25930",
            "Max Ernst — Une semaine de bonté (1934)"
        ],
        [
            "https://www.moma.org/collection/works/434099",
            "Lise Deharme and Claude Cahun — Le cœur de pic (1937)"
        ]
    ]
}
PHASE5_EMPHASIS = {"U18": (), "U19": (), "U20": ((2,"Une semaine de bonté"),(3,"Le cœur de pic"))}
U16_FIGURE = "assets/updates/figures/U16-emissions-pathways.svg"
U16_FIGURE_BLOB = "0f1830c70638b856366195c13dddc784a237d77b"
U16_FIGURE_ALT = "Both paths reach zero in 2050; the delayed reductions path has greater cumulative emissions."
U16_NOTE = "Illustrative model, not Korean legislative targets or projections."
U16_HEADINGS = ("Intergenerational climate justice", "Developments following the decision",
                "Youth participation in climate action", "Further reading")
U16_REFERENCES = (
    ("https://www.idea.int/publications/catalogue/html/role-youth-climate-litigation-republic-korea",
     "Youn, S. (2026). The Role of Youth in Climate Litigation in the Republic of Korea. International IDEA.", ()),
    ("https://youth4climateaction.org/climate-litigation",
     "청소년기후행동 (Youth 4 Climate Action) — 기후 헌법소원 (Climate Constitutional Complaint)",
     ("Youth 4 Climate Action","Climate Constitutional Complaint")),
    ("https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=289283",
     "국가법령정보센터 (Korean Law Information Center) — 기후위기 대응을 위한 탄소중립ㆍ녹색성장 기본법 (Framework Act on Carbon Neutrality and Green Growth for Coping with Climate Crisis)",
     ("Korean Law Information Center","Framework Act on Carbon Neutrality and Green Growth for Coping with Climate Crisis")),
)
U12_SOURCE = "https://www.reelworks.org/blog/2013/02/14/honoring-black-history-month-for-youth-by-youth"
U15_SOURCE = "https://doi.org/10.1016/j.cell.2023.05.004"
U14_SOURCES = (
    "https://www.nie.re.kr/nie/main/contents.do?menuNo=200341",
    "https://www.nie.re.kr/nie/bbs/BMSR00026/view.do?boardId=46554656&menuNo=200066",
    "https://www.naturing.net/",
)
U14_ACTIVITY = "assets/updates/bird-survey.html"
U14_ACTIVITY_BLOB = "cefee96bc0f98286312b2c355d4c0d3a1f0bbe5d"
U14_ACTIVITY_LABEL = "School glass and bird conservation — bilingual proposed classroom activity"
PHASE4E_FIGURES = {
    "U14": ("assets/updates/figures/U14-bird-glass.svg", "0c304a321a984272a5cfa720f1a29929f41f200f",
            "Exterior dots with maximum horizontal spacing of 10 cm and vertical spacing of 5 cm.",
            "Bird collision prevention", "Schematic, not an installation template.",
            "Schematic, not an installation template."),
    "U15": ("assets/updates/figures/U15-rna-editing.svg", "b442b098441996aa23f0325deb0791ff85b74b67",
            "DNA template TTT produces RNA AAA; editing first A to I changes the interpreted codon from AAA (lysine) to GAA (glutamate).",
            "A-to-I RNA editing example", "if read as GAA during translation, the codon encodes glutamate.",
            "Illustrative codon example, independent of the specific sites reported by Birk et al. (2023)."),
}
PHASE4D_FIGURES = {
    "U09": (("assets/updates/figures/U09-periodic-table.svg", "6cb1cd69afa4b6c55216939ee1bce17f145fe9bc",
             "Median 8/14 before and 13/14 after instruction.",
             "Median periodic table assessment score", "One-group design; no comparison group",
             "No comparison group or individual score distribution is shown."),),
    "U10": (("assets/updates/pisa-notebook/scatter.svg", "e5561e53352da08642ade18c9ce867183cbae66d",
             "Scatter plot of environmental science scores and reported participation; overall r = −.503.",
             "Environmental science performance and participation", "System-level estimates.",
             "descriptive analysis of 84 education systems, equally weighted."),
            ("assets/updates/pisa-notebook/sensitivity.svg", "2ccaefbb2178c6cb5dcf684fd705bdb96a8e2a46",
             "Pearson correlation is −.503 across 84 systems, +.758 at the 500-point threshold (13 systems), and peaks at +.787 at the 510-point threshold (11 systems).",
             "Sensitivity to case selection", "Eight overlapping subsets",
             "The subsets overlap; thresholds are displayed as ordered categories.")),
}
U10_DOWNLOADS = (
    ("assets/updates/pisa-notebook/table_i8.csv", "b04eff336cd718d9061832a49b2b2c97c9f6d4c2", "Extracted data (CSV)"),
    ("assets/updates/pisa-notebook/analyse.py", "4ef224c715ee1f29cf3c7a0d5fa26d8d0dff58ac", "Calculation script (Python)"),
    ("assets/updates/pisa-notebook/threshold-results.csv", "3bb395dbdaf5bbe959db9f9f4c8feece429dfa95", "Threshold results (CSV)"),
)
PHASE4D_REFERENCES = {
    "U09": ((13,("https://doi.org/10.1021/acs.jchemed.5c00018",)),
            (14,("https://doi.org/10.1021/acs.jchemed.5c01832",))),
    "U10": ((25,("https://doi.org/10.1787/73451bc5-en",
                 "https://www.oecd.org/en/publications/pisa-2025-results-volume-i_73451bc5-en/full-report/executive-summary_3701b0ef.html")),
            (26,("https://doi.org/10.1080/1743727X.2023.2210063",))),
    "U11": ((9,("https://doi.org/10.17763/haer.79.3.n0016675661t3n15",)),(10,())),
}
# Exact, authorised U17 script substitution; no other historical bytes may change.
U17_ORIGINAL_SCRIPT = b"""<script>const f=document.querySelector("iframe");f.addEventListener("load",()=>{try{const d=f.contentDocument;const fit=()=>{const cs=f.contentWindow.getComputedStyle(d.body);f.height=Math.ceil(d.body.getBoundingClientRect().height+parseFloat(cs.marginTop)+parseFloat(cs.marginBottom)+4)};fit();new ResizeObserver(fit).observe(d.body)}catch(e){}});</script>"""
U17_REPAIRED_SCRIPT = b"""<script>
(function(){
  "use strict";
  const f=document.querySelector(".colour-frame");
  if(!f)return;
  let observedDocument=null,observedBody=null,observer=null;

  function fit(d,b){
    try{
      if(f.contentDocument!==d||d.body!==b)return;
      const cs=f.contentWindow.getComputedStyle(b);
      const height=Math.ceil(b.getBoundingClientRect().height+parseFloat(cs.marginTop)+parseFloat(cs.marginBottom)+4);
      if(Number.isFinite(height)&&height>0&&f.height!==String(height))f.height=height;
    }catch(e){}
  }

  function initialise(){
    try{
      const d=f.contentDocument;
      if(!d||!d.body||d.readyState!=="complete"||d.URL==="about:blank"||!d.querySelector("#plots"))return;
      const b=d.body;
      fit(d,b);
      if(observedDocument!==d||observedBody!==b){
        if(observer)observer.disconnect();
        observedDocument=d;
        observedBody=b;
        observer=new ResizeObserver(()=>fit(d,b));
        observer.observe(b);
        if(d.fonts)d.fonts.ready.then(()=>fit(d,b)).catch(()=>{});
      }
    }catch(e){}
  }

  // Observe future frame loads, including reloads. Also initialise a frame
  // whose load event occurred before this script ran.
  f.addEventListener("load",initialise);
  initialise();
  window.addEventListener("load",initialise,{once:true});
})();
</script>"""
ACTIVE, PROSE = common.ACTIVE, common.PROSE
AXE = ROOT / "node_modules/axe-core/axe.min.js"

def path_for(article):
    return "updates.html" if article == "FEED" else "update-" + article.lower() + ".html"

def historical_source(article, baseline):
    if article=="U17":
        assert baseline.count(U17_REPAIRED_SCRIPT)==1
        assert U17_ORIGINAL_SCRIPT not in baseline
        return baseline.replace(U17_REPAIRED_SCRIPT,U17_ORIGINAL_SCRIPT,1)
    return baseline

def sources(article):
    blob, count, _ = SPECS[article]
    pilot = (ROOT / path_for(article)).read_bytes()
    assert pilot.count(common.PAGE_MARKER) == 1
    assert pilot.count(common.TEXT_MARKER) == count
    assert pilot.count(common.ASSETS) == 1
    # The visitor baseline retains the repair, differing only in protection.
    # Reverse the repair independently to verify the original historical blob.
    baseline = pilot.replace(common.PAGE_MARKER, b"").replace(common.TEXT_MARKER, b"").replace(common.ASSETS, b"")
    assert common.blob_hash(historical_source(article,baseline)) == blob, article + " original HTML mismatch"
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
    if article == "U06":
        image = page.locator(".moon-format figure img")
        expect(image).to_have_count(1)
        image.evaluate("async el=>{await el.decode();if(!el.complete||!el.naturalWidth)throw Error('U06 figure not loaded')}")
    if article in PHASE4D_FIGURES:
        images=page.locator(".moon-format figure img")
        expect(images).to_have_count(len(PHASE4D_FIGURES[article]))
        for image in images.all():
            image.evaluate("async el=>{await el.decode();if(!el.complete||!el.naturalWidth||!el.naturalHeight)throw Error('Phase 4D figure not loaded')}")
    if article in PHASE4E_FIGURES:
        image=page.locator(".moon-format figure img")
        expect(image).to_have_count(1)
        image.evaluate("async el=>{await el.decode();if(!el.complete||!el.naturalWidth||!el.naturalHeight)throw Error('Phase 4E figure not loaded')}")
    if article == "U16":
        image=page.locator(".moon-format figure img")
        expect(image).to_have_count(1)
        image.evaluate("async el=>{await el.decode();if(!el.complete||!el.naturalWidth||!el.naturalHeight)throw Error('U16 figure not loaded')}")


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

APPEARANCE_SNAPSHOT = """() => ({
          text:document.querySelector('main').innerText, title:document.title,
          theme:document.documentElement.dataset.moonTheme, width:document.documentElement.scrollWidth,
          links:[...document.querySelectorAll('a')].map(a=>[a.textContent,a.getAttribute('href')]),
          boxes:[...document.querySelectorAll('header,nav,main,footer,h1,h2,p,a,table,th,td,figure,iframe')].map(e=>{
            const b=e.getBoundingClientRect(),s=getComputedStyle(e);
            return [b.x,b.y,b.width,b.height,s.fontFamily,s.fontSize,s.color,s.backgroundColor,s.lineHeight];
          })
        })"""



# Phase 6B WebKit visual-state evidence. Passive event observation only:
# no CSS, state normalisation, selection changes or input before a raw capture.
FEED_WEBKIT_TRACE_INIT = """() => {
  const trace=window.__feedWebKitTrace={pointer:null,events:[]};
  const describe=e=>e instanceof Element ? {tag:e.tagName,id:e.id,
    article:e.closest('article')?.id||null,href:e.getAttribute('href')} : null;
  for (const type of ['mousemove','mouseover','mouseout','mousedown','mouseup','click','focusin','focusout']) {
    document.addEventListener(type,e=>{
      if(e instanceof MouseEvent) trace.pointer=[e.clientX,e.clientY];
      trace.events.push({type,at:performance.now(),point:e instanceof MouseEvent?[e.clientX,e.clientY]:null,
                         target:describe(e.target),scroll:[scrollX,scrollY]});
      if(trace.events.length>24)trace.events.shift();
    },{capture:true,passive:true});
  }
}"""

FEED_WEBKIT_ELEMENT_STATE = """()=>{
  const key=e=>{
    if(!e)return null;
    if(e.id)return '#'+CSS.escape(e.id);
    if(!e.parentElement)return e.tagName.toLowerCase();
    return key(e.parentElement)+' > '+e.tagName.toLowerCase()+
      ':nth-child('+([].indexOf.call(e.parentElement.children,e)+1)+')';
  };
  const selector='header,nav,main,footer,h1,h2,p,a,table,th,td,figure,iframe';
  const describe=e=>{
    if(!e)return null;
    const r=e.getBoundingClientRect(),s=getComputedStyle(e);
    return {key:key(e),tag:e.tagName,article:e.closest('article')?.id||null,
            text:e.textContent.trim().replace(/\\s+/g,' ').slice(0,100),
            href:e.getAttribute('href'),hover:e.matches(':hover'),focus:e.matches(':focus'),
            focusVisible:e.matches(':focus-visible'),rendered:e.getClientRects().length,
            rect:[r.x,r.y,r.width,r.height],color:s.color,backgroundColor:s.backgroundColor,
            textDecorationColor:s.textDecorationColor,textDecorationLine:s.textDecorationLine,
            textDecorationThickness:s.textDecorationThickness,outline:s.outline,
            fontFamily:s.fontFamily,fontSize:s.fontSize,lineHeight:s.lineHeight,
            userSelect:s.getPropertyValue('user-select')||s.getPropertyValue('-webkit-user-select')};
  };
  const trace=window.__feedWebKitTrace||{pointer:null,events:[]};
  const hit=trace.pointer?document.elementFromPoint(...trace.pointer):null;
  return {nodes:[...document.querySelectorAll(selector)].map(describe),
          hovered:[...document.querySelectorAll(':hover')].map(key),
          focus:describe(document.activeElement),pointer:trace.pointer,hit:describe(hit),
          events:trace.events.slice(),scroll:[scrollX,scrollY],viewport:[innerWidth,innerHeight],
          documentSize:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],
          fonts:document.fonts.status,at:performance.now(),visible:[...document.querySelectorAll('.feed > article:not([hidden])')].map(e=>e.id)};
}"""

FEED_WEBKIT_PIXELS = """async images=>{
  const decode=async encoded=>{
    const img=new Image();img.src='data:image/png;base64,'+encoded;await img.decode();
    const canvas=document.createElement('canvas');canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;
    const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0);
    return [canvas.width,canvas.height,ctx.getImageData(0,0,canvas.width,canvas.height).data];
  };
  const [a,b]=await Promise.all(images.map(decode));
  if(a[0]!==b[0]||a[1]!==b[1])return {dimensionsDiffer:true,first:a.slice(0,2),second:b.slice(0,2)};
  let count=0,minX=a[0],minY=a[1],maxX=-1,maxY=-1;
  const colours=new Map();
  for(let i=0;i<a[2].length;i+=4){
    if(a[2][i]!==b[2][i]||a[2][i+1]!==b[2][i+1]||a[2][i+2]!==b[2][i+2]||a[2][i+3]!==b[2][i+3]){
      const x=(i/4)%a[0],y=Math.floor(i/4/a[0]);count++;
      minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
      const transition=[...a[2].slice(i,i+4)].join(',')+' -> '+[...b[2].slice(i,i+4)].join(',');
      colours.set(transition,(colours.get(transition)||0)+1);
    }
  }
  return {dimensions:[a[0],a[1]],differingPixels:count,bounds:count?[minX,minY,maxX,maxY]:null,
          commonColourTransitions:[...colours.entries()].sort((x,y)=>y[1]-x[1]).slice(0,8)};
}"""


# Link diagnostics are observational: no injected style, selection, hover,
# focus, history preference or screenshot filter is used by acceptance checks.
U17_LINK_STATE = """()=>{
  const a=document.querySelector('.resource-link a'),s=getComputedStyle(a);
  const r=a.getBoundingClientRect(),root=getComputedStyle(document.documentElement);
  const selection=getSelection(),active=document.activeElement;
  const properties=['color','background-color','text-decoration-color',
    'text-decoration-line','text-decoration-thickness','text-underline-offset',
    'font-family','font-size','font-style','font-weight','font-stretch',
    'font-variation-settings','font-feature-settings','line-height','letter-spacing',
    'word-spacing','text-rendering','user-select','outline-color','outline-style',
    'outline-width','outline-offset','opacity','visibility','transform'];
  return {
    href:a.href,frameURL:document.querySelector('.colour-frame').contentDocument.URL,
    text:a.textContent,rect:[r.x+scrollX,r.y+scrollY,r.width,r.height],
    styles:Object.fromEntries(properties.map(p=>[p,s.getPropertyValue(p)])),
    cssColours:Object.fromEntries(['--moon-link-ink','--moon-link-visited',
      '--moon-link-accent','--moon-link-hover'].map(p=>[p,root.getPropertyValue(p).trim()])),
    fontStatus:document.fonts.status,
    fontCheck:document.fonts.check(s.fontSize+' '+s.fontFamily,a.textContent),
    fontFaces:[...document.fonts].map(f=>[f.family,f.status]),
    hover:a.matches(':hover'),focus:a.matches(':focus'),
    focusVisible:a.matches(':focus-visible'),active:a.matches(':active'),
    activeElement:active&&[active.tagName,active.id,active.className],
    documentFocused:document.hasFocus(),
    selection:{ranges:selection.rangeCount,collapsed:selection.isCollapsed,
      text:selection.toString()},
    protectionAncestor:!!a.closest('[data-moon-protection-unit="active"]'),
    historyLength:history.length,historyState:history.state,
    viewport:[innerWidth,innerHeight,scrollX,scrollY,devicePixelRatio,
      document.documentElement.scrollWidth],
    timeMs:Math.round(performance.now())
  };
}"""

# Inspect only the saved local fixture screenshot. RGB counts and PNG hashes
# support diagnosis; they are never a substitute for exact PNG equality.
U17_LINK_PIXELS = """async ({png,state})=>{
  const img=new Image();img.src='data:image/png;base64,'+png;await img.decode();
  const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
  const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
  const scale=c.width/state.viewport[5],r=state.rect;
  const x=Math.max(0,Math.floor(r[0]*scale)),y=Math.max(0,Math.floor(r[1]*scale));
  const w=Math.min(c.width,Math.ceil((r[0]+r[2])*scale))-x;
  const h=Math.min(c.height,Math.ceil((r[1]+r[3])*scale))-y;
  if(w<=0||h<=0)throw Error('resource link outside full-page screenshot');
  const data=ctx.getImageData(x,y,w,h).data,counts=new Map();
  for(let i=0;i<data.length;i+=4){
    const key='#'+[data[i],data[i+1],data[i+2]].map(v=>v.toString(16).padStart(2,'0')).join('');
    counts.set(key,(counts.get(key)||0)+1);
  }
  const colours=Object.fromEntries(Object.entries(state.cssColours).map(([name,value])=>
    [name,{value,pixels:counts.get(value.toLowerCase())||0}]));
  return {size:[c.width,c.height],crop:[x,y,w,h],colours,
    mostCommon:[...counts].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,12)};
}"""

# Author-approved exception, limited to the verified U17 Firefox light-mode
# visited/unvisited resource-link colour differences. Evidence: Actions runs
# 51350679168, 51366134121 and 51458853514. Keep screenshots unmodified.
# Exact observed screenshot dimensions, glyph bounds and changed-pixel count:
U17_FIREFOX_LINK_EXCEPTION = {
    320: ((320,3048),(16,1488,240,1503)),
    390: ((390,2678),(16,1336,240,1351)),
    1280: ((1280,2018),(230,1122,454,1137)),
}
# Exact previously logged hash pairs provide an even narrower proof for the
# original failures, if their antialiasing uses a different rounding path.
# Both live paint histograms and exact pixel bounds must still match.
U17_FIREFOX_LINK_KNOWN_HASHES = {
    320: frozenset(("b7aa0aeacb56870ff7f515a10676f817593251fcb7a1c1ec1b455dc9091c0851",
                    "46447855ba77c60d84b00427c2857b75d6c14d13e36e488d05dbab0278f58708")),
    390: frozenset(("6137e2a15375b7b6dd1b0bf8ba0a97f9bd202a70023bf5293b5887a57257e864",
                    "0243313e66c1467d932415cf12641b0268aed7c6834544e4fbb626eab5703aa9")),
    1280: frozenset(("f121743c5eac2eacd38423b82def7a62ab134f8038cf99f7f6902acb22220c9e",
                     "923e20618ebc3d9050d854188d7a777363b1d7a91eb5899a0323fd93990223b7")),
}
U17_FIREFOX_LINK_PIXEL_DIFF = """async ({images,size,bounds,unvisitedFirst})=>{
  const decode=async b64=>{
    const img=new Image();img.src='data:image/png;base64,'+b64;await img.decode();
    const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
    const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
    return [c.width,c.height,ctx.getImageData(0,0,c.width,c.height).data];
  };
  const [a,b]=await Promise.all(images.map(decode));
  if(a[0]!==size[0]||a[1]!==size[1]||b[0]!==size[0]||b[1]!==size[1])
    return {allowed:false,reason:'unexpected screenshot dimensions'};
  const ink=[23,86,65],visited=[89,65,117];
  // Each differing pixel must be consistent with the SAME glyph coverage over
  // white, changing only the two documented foreground colours. One channel
  // unit accounts for 8-bit antialias/compositing rounding INSIDE that glyph;
  // no tolerance applies elsewhere, and no region is masked.
  const blends=[];
  for(let alpha=0;alpha<=255;alpha++){
    const blend=fg=>fg.map(v=>Math.round((v*alpha+255*(255-alpha))/255));
    blends.push([blend(ink),blend(visited)]);
  }
  const matches=(data,i,expected)=>expected.every((v,k)=>Math.abs(data[i+k]-v)<=1);
  const g=unvisitedFirst?a[2]:b[2],p=unvisitedFirst?b[2]:a[2];
  let count=0,minX=size[0],minY=size[1],maxX=-1,maxY=-1,outside=0,invalid=0;
  for(let i=0;i<g.length;i+=4){
    if(g[i]===p[i]&&g[i+1]===p[i+1]&&g[i+2]===p[i+2]&&g[i+3]===p[i+3])continue;
    const x=(i/4)%size[0],y=Math.floor(i/4/size[0]);
    count++;minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
    if(x<bounds[0]||y<bounds[1]||x>bounds[2]||y>bounds[3]){outside++;continue;}
    if(g[i+3]!==255||p[i+3]!==255||
       !blends.some(([u,v])=>matches(g,i,u)&&matches(p,i,v)))invalid++;
  }
  const observed=count?[minX,minY,maxX,maxY]:null;
  return {allowed:count===1174&&outside===0&&invalid===0&&
    JSON.stringify(observed)===JSON.stringify(bounds),differingPixels:count,
    bounds:observed,outside,invalid};
}"""

# Dark-mode exception candidate: unlike the light stylesheet, the pinned
# appearance.css also changes the visited underline. All differing RGBA
# pixels must be the same glyph/underline coverage against the same opaque
# background with only the original two CSS paint transitions. Account for
# 8-bit channel quantisation within those glyphs only; no image tolerance.
U17_FIREFOX_DARK_LINK_PIXEL_DIFF = """async ({images,size,bounds,count,background})=>{
  const decode=async b64=>{
    const img=new Image();img.src='data:image/png;base64,'+b64;await img.decode();
    const c=document.createElement('canvas');c.width=img.naturalWidth;c.height=img.naturalHeight;
    const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
    return [c.width,c.height,ctx.getImageData(0,0,c.width,c.height).data];
  };
  const [a,b]=await Promise.all(images.map(decode));
  if(a[0]!==size[0]||a[1]!==size[1]||b[0]!==size[0]||b[1]!==size[1])
    return {allowed:false,reason:'unexpected dimensions'};
  const bg=background.slice(1).match(/../g).map(v=>parseInt(v,16));
  const ink=[184,242,206],accent=[145,219,170],visited=[240,200,229];
  // Per-channel admissible coverage intervals handle quantisation (and
  // per-channel subpixel antialiasing); the coverage must agree in BOTH
  // screenshots, for the same text or underline foreground. A single
  // quantisation unit is confined to these historical changed pixels.
  const sameCoverage=(u,v,i,fg)=>{
    for(let k=0;k<3;k++){
      const h=bg[k],f=fg[k]-h,g=visited[k]-h;
      const lo=Math.max(0,(u[i+k]-h-1)/f,(v[i+k]-h-1)/g);
      const hi=Math.min(1,(u[i+k]-h+1)/f,(v[i+k]-h+1)/g);
      if(lo>hi)return false;
    }
    return true;
  };
  const analyse=(u,v)=>{
    let n=0,minX=size[0],minY=size[1],maxX=-1,maxY=-1,outside=0,invalid=0,inkPairs=0,underlinePairs=0,first=-1;
    for(let i=0;i<u.length;i+=4){
      if(u[i]===v[i]&&u[i+1]===v[i+1]&&u[i+2]===v[i+2]&&u[i+3]===v[i+3])continue;
      const x=(i/4)%size[0],y=Math.floor(i/4/size[0]);
      n++;minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
      if(x<bounds[0]||x>bounds[2]||y<bounds[1]||y>bounds[3]){outside++;continue;}
      if(first<0)first=i;
      if(u[i+3]!==255||v[i+3]!==255){invalid++;continue;}
      const t=sameCoverage(u,v,i,ink),d=sameCoverage(u,v,i,accent);
      if(t)inkPairs++;if(d)underlinePairs++;
      if(!t&&!d)invalid++;
    }
    const observed=n?[minX,minY,maxX,maxY]:null;
    return {allowed:n===count&&outside===0&&invalid===0&&inkPairs>0&&underlinePairs>0&&
      JSON.stringify(observed)===JSON.stringify(bounds),differingPixels:n,bounds:observed,
      outside,invalid,inkPairs,underlinePairs,first};
  };
  const actual=analyse(a[2],b[2]);
  // Negative controls on disposable decoded copies only, never on acceptance
  // captures: one out-of-region pixel, one unrelated RGB change, or removal
  // of a differing pixel must each be rejected by the very same guard.
  let negativeGuards=false;
  if(actual.allowed){
    const outside=new Uint8ClampedArray(b[2]);outside[0]^=1;
    const wrong=new Uint8ClampedArray(b[2]);wrong.set([255,0,255,255],actual.first);
    const removed=new Uint8ClampedArray(b[2]);removed.set(a[2].subarray(actual.first,actual.first+4),actual.first);
    negativeGuards=!analyse(a[2],outside).allowed&&!analyse(a[2],wrong).allowed&&!analyse(a[2],removed).allowed;
  }
  return {...actual,negativeGuards};
}"""

def log_u17_link_capture(page, picture, label, state):
    result = page.evaluate(U17_LINK_PIXELS, {
        "png":base64.b64encode(picture).decode(), "state":state})
    print("U17 LINK "+json.dumps({"label":label,"sha256":sha256(picture).hexdigest(),
        "bytes":len(picture),"state":state,"pixels":result},sort_keys=True),flush=True)
    return result


class BatchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = {article: sources(article) for article in SPECS}
        cls.source["FEED"] = common.verified_feed_source()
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
    def page(self, article, *, baseline=False, width=1280, theme="light", editor=False, disabled=False, late_u17_init=False):
        options = dict(viewport={"width": width, "height": 900}, java_script_enabled=not disabled)
        if ENGINE == "chromium":
            options["permissions"] = ["clipboard-read", "clipboard-write"]
        context = self.browser.new_context(**options)
        context.add_init_script("try{localStorage.setItem('moon-notes-appearance'," + json.dumps(theme) + ")}catch(e){}")
        page = context.new_page()
        requests, writes, errors = [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        primary = self.source[article][1 if baseline else 0]
        if late_u17_init:
            assert article=="U17" and primary.count(U17_REPAIRED_SCRIPT)==1
            primary=primary.replace(U17_REPAIRED_SCRIPT,b"",1)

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
                if url.path.startswith("/repos/gmoon-code/gmoon-code.github.io/contents/"):
                    requests.append(req.url)
                if unquote(url.path) == "/repos/gmoon-code/gmoon-code.github.io/contents/" + path_for(article) and url.query == "ref=main":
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

    def visit_u17_colour_map(self, page):
        # Genuine local top-level navigation in this independent browser context.
        # Do not change link URLs, history preferences or visited-link styling.
        target=self.origin+"/"+MAP_PATH
        page.goto(target,wait_until="load")
        self.assertEqual(target,page.url)
        expect(page.locator(".swatch")).to_have_count(22)
        page.evaluate("document.fonts.ready")

    def assert_u17_history_paint(self, state, pixels, label, *, target_visited):
        # Actual screenshot pixels, not computedStyle(:visited), establish
        # the observed paint state. Explicit history still must match. The
        # user accepts either of the two legitimate link paint states.
        self.assertEqual(self.origin+"/"+MAP_PATH,state["href"],label+" resource target changed")
        self.assertEqual(state["href"],state["frameURL"],label+" iframe target changed")
        self.assertFalse(state["protectionAncestor"],label+" resource link became protected")
        self.assertEqual(2 if target_visited else 1,state["historyLength"],label+" unexpected navigation history")
        self.assertFalse(any(state[key] for key in ("hover","focus","focusVisible","active")),label+" link interaction state changed")
        self.assertEqual(0,state["selection"]["ranges"],label+" selection altered link paint")
        self.assertEqual("loaded",state["fontStatus"],label+" fonts not ready")
        self.assertTrue(state["fontCheck"],label+" resource font not ready")
        colours=pixels["colours"]
        ink=colours["--moon-link-ink"]["pixels"]
        visited=colours["--moon-link-visited"]["pixels"]
        self.assertEqual(0,colours["--moon-link-hover"]["pixels"],label+" unexpected hover colour")
        self.assertTrue((ink>0)!=(visited>0),label+" could not distinguish actual link paint")
        print(f"U17 HISTORY PAINT {label}: ink={ink}, visited={visited}, explicit_visit={target_visited}",flush=True)
        if target_visited and ink>0:
            print(f"U17 HISTORY OBSERVATION {label}: explicit visit still painted unvisited; approved link-only exception subject to complete pixel comparison",flush=True)

    def test_01_exact_original_sources_and_figure_asset(self):
        for article, (blob, count, _) in SPECS.items():
            with self.subTest(article=article):
                pilot, baseline = self.source[article]
                self.assertEqual(blob, common.blob_hash(historical_source(article,baseline)))
                self.assertEqual(count, pilot.count(common.TEXT_MARKER))
                print(f"{article}: exact original Git blob {blob}; {count} opt-ins", flush=True)
                if article=="U17":
                    self.assertEqual(1,baseline.count(U17_REPAIRED_SCRIPT))
                    print(f"U17 repaired unprotected baseline blob {common.blob_hash(baseline)}",flush=True)
        self.assertEqual(MAP_BLOB, common.blob_hash((ROOT / MAP_PATH).read_bytes()))
        self.assertEqual(U06_FIGURE_BLOB, common.blob_hash((ROOT / U06_FIGURE).read_bytes()))
        for figures in PHASE4D_FIGURES.values():
            for asset,blob,*_ in figures:
                self.assertEqual(blob,common.blob_hash((ROOT / asset).read_bytes()))
                print(f"Phase 4D exact figure Git blob: {asset} {blob}",flush=True)
        for asset,blob,_ in U10_DOWNLOADS:
            self.assertEqual(blob,common.blob_hash((ROOT / asset).read_bytes()))
            print(f"Phase 4D exact download Git blob: {asset} {blob}",flush=True)
        for asset,blob,*_ in PHASE4E_FIGURES.values():
            self.assertEqual(blob,common.blob_hash((ROOT / asset).read_bytes()))
            print(f"Phase 4E exact figure Git blob: {asset} {blob}",flush=True)
        activity=(ROOT / U14_ACTIVITY).read_bytes()
        self.assertEqual(U14_ACTIVITY_BLOB,common.blob_hash(activity))
        for marker in (common.PAGE_MARKER,common.TEXT_MARKER,common.ASSETS):
            self.assertNotIn(marker,activity)
        print(f"Phase 4E U14 exact unprotected activity Git blob: {U14_ACTIVITY_BLOB}",flush=True)
        self.assertEqual(U16_FIGURE_BLOB,common.blob_hash((ROOT / U16_FIGURE).read_bytes()))
        print(f"Phase 4F exact figure Git blob: {U16_FIGURE} {U16_FIGURE_BLOB}",flush=True)
        # U18's original blob is now pinned in SPECS and reconstructed
        # byte-for-byte like every other protected article. The approved
        # test-only fixture is the permanent zero-active negative control.
        print("U06: exact SVG Git blob",flush=True)
        permanent=common.verified_unprotected_control()
        self.assertEqual(common.UNPROTECTED_CONTROL_BLOB,common.blob_hash(permanent))
        print(f"Permanent unprotected article control exact Git blob {common.UNPROTECTED_CONTROL_BLOB}",flush=True)

    def test_02_selection_boundaries_and_exemptions(self):
        selectors = {
            "U01": [".related-update a", ".article-head h1", ".entry-date"],
            "U13": [".table-number", ".table-title", ".table-note", "table th", "table td", ".prose h2:last-of-type + p", ".prose a"],
            "U17": [".prose > p:first-child", ".figure-number", ".figure-title", ".resource-link a", ".prose ul li a"],
            "U03": ["a.back", ".entry-category"],
            "U04": [".prose > p:last-child", ".prose > p:last-child em", ".prose > p:last-child a"],
            "U05": [".related-update a", "a.back", ".entry-category"],
            "U06": [".prose > p:nth-of-type(3)", ".prose > p:nth-of-type(3) a",
                    ".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".figure-note a", ".prose ul li a"],
            "U07": [".prose > p:last-child", ".prose > p:last-child a"],
            "U08": [".prose ul li a", ".prose ul li em"],
            "U09": [".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".prose > p:nth-of-type(13)", ".prose > p:last-child a"],
            "U10": [".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".prose > p:nth-of-type(23)", ".prose > p:nth-of-type(23) a",
                    ".resource-link", ".resource-link code", ".prose > p:last-child a"],
            "U11": [".prose > p:nth-of-type(9)", ".prose > p:nth-of-type(9) a",
                    ".prose > p:last-child", ".prose > p:last-child em"],
            "U12": [".prose > p:last-child", ".prose > p:last-child a"],
            "U14": [".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".prose ul li a", ".prose ul li em", ".resource-link", ".resource-link a"],
            "U15": [".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".prose > p:last-child", ".prose > p:last-child a", ".prose > p:last-child em"],
            "U16": [".figure-number", ".figure-title", ".figure-note", ".figure-full-size a",
                    ".prose h2", ".prose ul li a", ".prose ul li em"],
            "U18": [".prose > h2", ".prose ul li a"],
            "U19": [".prose > h2", ".prose ul li a"],
            "U20": [".prose > h2", ".prose ul li a"],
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
                      "U17": (".figure-title", "Comparison of two scientific colour maps"),
                      "U03": (".entry-date", "December 4, 2026"),
                      "U04": (".prose > p:last-child", "Haraway, D. (1988)"),
                      "U05": (".related-update a", "Research Methods Studio"),
                      "U06": (".figure-note", "69 of 124 claims"),
                      "U07": (".prose > p:last-child a", "The Datasaurus Dozen"),
                      "U08": (".prose ul li a", "National Gugak Center"),
                      "U09": (".figure-note", "No comparison group or individual score distribution is shown."),
                      "U10": (".resource-link code", "python analyse.py"),
                      "U11": (".prose > p:last-child", "For further reading: Gordon"),
                      "U12": (".prose > p:last-child a", "Reel Works"),
                      "U14": (".resource-link a", "bilingual proposed classroom activity"),
                      "U15": (".figure-note", "Illustrative codon example"),
                      "U16": (".figure-note", U16_NOTE),
                      "U18": (".prose ul li a", "NASA — Terra mission announcement"),
                      "U19": (".prose ul li a", "Library of Congress — The Poetry of Lasers"),
                      "U20": (".prose ul li a", "MoMA — The Surrealist Book")}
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
        snapshot = APPEARANCE_SNAPSHOT
        for article in SPECS:
            for width in (320,390,768,1280):
                for theme in ("light","dark"):
                    if article=="U17" and ENGINE=="firefox" and width==320 and theme=="dark":
                        with self.subTest(article=article,width=width,theme=theme):
                            self.check_u17_firefox_dark_link_states()
                        continue
                    # Previous screenshot/layout discrepancies occurred in
                    # these three U17 configurations. Retest independently,
                    # alternating order and retaining exact byte equality.
                    repeats=3 if article=="U17" and (width,theme) in ((390,"light"),(1280,"light"),(1280,"dark")) else 1
                    # Only the two failing Firefox light-mode configurations
                    # use a matched, genuine visited history precondition.
                    # All first screenshots and strict comparisons remain.
                    controlled_history=article=="U17" and ENGINE=="firefox" and theme=="light" and width in (390,1280)
                    link_exception=article=="U17" and ENGINE=="firefox" and theme=="light" and width in U17_FIREFOX_LINK_EXCEPTION
                    reference={}
                    for pair in range(repeats):
                        with self.subTest(article=article,width=width,theme=theme,pair=pair+1):
                            if article=="U16" and ENGINE=="webkit" and width in (320,390) and theme in ("light","dark"):
                                self.check_u16_webkit_svg_states(width,theme)
                                continue
                            results={}
                            order=(True,False) if pair%2==0 else (False,True)
                            for baseline in order:
                                version="baseline" if baseline else "pilot"
                                with self.page(article, baseline=baseline, width=width, theme=theme) as (page,_):
                                    if controlled_history:
                                        self.visit_u17_colour_map(page)
                                    self.open(page,article)
                                    expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                                    label=f"{ENGINE}/{width}px/{theme}/screenshot-{pair+1}/{version}"
                                    if article=="U17":
                                        before=stable_u17_geometry(page,label+"/before")
                                    data=page.evaluate(snapshot)
                                    tree=page.locator("main").aria_snapshot()
                                    picture=page.screenshot(full_page=True,animations="disabled")
                                    pixels=None
                                    if article=="U17":
                                        after=stable_u17_geometry(page,label+"/after")
                                        self.assertEqual(before,after,label+" geometry changed during screenshot")
                                        self.assertEqual(data,page.evaluate(snapshot),label+" layout changed during screenshot")
                                        if link_exception:
                                            state=page.evaluate(U17_LINK_STATE)
                                            suffix="/controlled-history-gate" if controlled_history else "/original-gate"
                                            pixels=log_u17_link_capture(page,picture,label+suffix,state)
                                            self.assert_u17_history_paint(state,pixels,label,target_visited=controlled_history)
                                    result=(data,tree,picture,pixels)
                                    if version in reference:
                                        self.assertEqual(reference[version][0:2],result[0:2],label+" same-version layout/ARIA mismatch")
                                        if link_exception:
                                            self.assert_u17_firefox_screenshot_equal(reference[version][2],picture,label+" same-version screenshot mismatch",width,reference[version][3],pixels)
                                        else:
                                            self.assert_screenshot_equal(reference[version][2],picture,label+" same-version screenshot mismatch")
                                    else:
                                        reference[version]=result
                                    results[version]=result
                            self.assertEqual(results["baseline"][0],results["pilot"][0])
                            self.assertEqual(results["baseline"][1],results["pilot"][1])
                            comparison=f"{article} {width}px {theme} pair {pair+1}"
                            if link_exception:
                                mode=self.assert_u17_firefox_screenshot_equal(results["baseline"][2],results["pilot"][2],comparison,width,results["baseline"][3],results["pilot"][3])
                            else:
                                self.assert_screenshot_equal(results["baseline"][2],results["pilot"][2],comparison)
                                mode="identical screenshot"
                            description="identical layout, screenshot and main accessibility tree" if mode=="identical screenshot" else "identical layout and main accessibility tree; approved link-colour exception"
                            print(f"{article}: {description} at {width}px {theme}; pair {pair+1}/{repeats}; scroll width {results['pilot'][0]['width']}",flush=True)

    def check_u17_firefox_dark_link_states(self):
        """Phase 5B: only U17, Firefox, 320px dark, run 51557375295.

        Preserve the original fresh-context first screenshots, then collect
        independent baseline/baseline, pilot/pilot and cross-version states
        in alternating order, with genuine target history as a second
        precondition. No style overrides, masks, retry-until-pass or
        discarded captures. Exact full-page PNG state membership must match
        on BOTH versions before any non-identical screenshots can pass.
        A difference must additionally prove the precise historical link-only
        glyph/underline colour transition; all other pixels stay identical.
        """
        self.assertEqual("firefox",ENGINE)
        width,theme=320,"dark"
        expected_size=[320,3137]
        expected_bounds=[16,1578,240,1594]
        expected_count=1592
        css_colours={"--moon-link-ink":"#b8f2ce","--moon-link-visited":"#f0c8e5",
                     "--moon-link-accent":"#91dbaa","--moon-link-hover":"#303030"}
        state_sets={"baseline":{},"pilot":{}}
        images={}
        painted={}
        common_state=None
        total=0
        # Eight independently created pairs per history condition. The
        # first fresh pair follows the original baseline/pilot order.
        for history_state in ("fresh-context","target-visited"):
            visited=history_state=="target-visited"
            for pair in range(8):
                order=(True,False) if pair%2==0 else (False,True)
                for baseline in order:
                    version="baseline" if baseline else "pilot"
                    label=f"U17 Firefox 320px dark {history_state} pair {pair+1} {version}"
                    with self.page("U17",baseline=baseline,width=width,theme=theme) as (page,_):
                        if visited:
                            self.visit_u17_colour_map(page)
                        self.open(page,"U17")
                        expect(page.locator("html")).to_have_attribute("data-moon-theme","dark")
                        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else SPECS["U17"][1])
                        before=stable_u17_geometry(page,label+"/before")
                        data=page.evaluate(APPEARANCE_SNAPSHOT)
                        tree=page.locator("main").aria_snapshot()
                        # First full-page screenshot, same acquisition path
                        # as the original test_04 acceptance comparison.
                        picture=page.screenshot(full_page=True,animations="disabled")
                        state=page.evaluate(U17_LINK_STATE)
                        pixels=log_u17_link_capture(page,picture,label+"/first",state)
                        # Identify the actual opaque backdrop from the DOM,
                        # and confirm it is the dominant painted crop colour.
                        background=page.evaluate("""()=>{
                          let e=document.querySelector('.resource-link a');
                          for(;e;e=e.parentElement){
                            const c=getComputedStyle(e).backgroundColor;
                            const channels=c.match(/^rgb\\((\\d+), (\\d+), (\\d+)\\)$/);
                            if(channels)return '#'+channels.slice(1).map(x=>Number(x).toString(16).padStart(2,'0')).join('');
                            if(c!=='rgba(0, 0, 0, 0)'&&c!=='transparent')throw Error('unexpected translucent link background: '+c);
                          }
                          throw Error('no opaque link background');
                        }""")
                        self.assertIn(background,("#0f0f0f","#161616"),label+" unexpected background")
                        self.assertEqual(background,pixels["mostCommon"][0][0],label+" unexpected painted background")
                        self.assertEqual(css_colours,state["cssColours"],label+" original dark CSS changed")
                        self.assertEqual("Interactive colour-map comparison",state["text"])
                        self.assertEqual(self.origin+"/"+MAP_PATH,state["href"])
                        self.assertEqual(state["href"],state["frameURL"])
                        self.assertFalse(state["protectionAncestor"],label+" link became protected")
                        self.assertIn(state["styles"]["user-select"],("auto","text","all"))
                        self.assertEqual("loaded",state["fontStatus"])
                        self.assertTrue(state["fontCheck"])
                        self.assertFalse(any(state[k] for k in ("hover","focus","focusVisible","active")))
                        self.assertEqual(0,state["selection"]["ranges"])
                        self.assertEqual(2 if visited else 1,state["historyLength"])
                        self.assertEqual([320,900,0,0,1,320],state["viewport"])
                        self.assertEqual(expected_size,pixels["size"])
                        # Run 51560448476 confirmed the exact original DOM
                        # crop [16,1574,225,20] and 3px underline offset.
                        # The prior raster difference reaches y=1594.
                        # Require the pinned DOM crop and CSS, NOT containment
                        # of the known painted underline in its DOM box.
                        # The full-image guard still requires exactly the
                        # historical [16,1578,240,1594] raster bounds.
                        self.assertEqual([16,1574,225,20],pixels["crop"],label+" link DOM crop changed")
                        self.assertEqual("underline",state["styles"]["text-decoration-line"])
                        self.assertEqual("3px",state["styles"]["text-underline-offset"])
                        self.assertEqual("1.6px",state["styles"]["text-decoration-thickness"])
                        self.assertEqual(before,stable_u17_geometry(page,label+"/after"),label+" iframe geometry changed")
                        self.assertEqual(data,page.evaluate(APPEARANCE_SNAPSHOT),label+" layout/text changed")
                        self.assertEqual(tree,page.locator("main").aria_snapshot(),label+" accessibility changed")
                        # History and capture time are intentionally variable;
                        # actual semantic/style/interaction state is not.
                        comparable={k:v for k,v in state.items() if k not in ("timeMs","historyLength","historyState")}
                        observed=(before,data,tree,comparable,background,pixels["crop"])
                        if common_state is None:
                            common_state=observed
                        else:
                            self.assertEqual(common_state,observed,label+" independent layout, ARIA, link or font state changed")
                        colours=pixels["colours"]
                        ink=colours["--moon-link-ink"]["pixels"]
                        accent=colours["--moon-link-accent"]["pixels"]
                        purple=colours["--moon-link-visited"]["pixels"]
                        self.assertEqual(0,colours["--moon-link-hover"]["pixels"],label+" hover paint")
                        if ink>0 and accent>0 and purple==0:
                            paint="unvisited"
                        elif purple>0 and ink==0 and accent==0:
                            paint="visited"
                        else:
                            self.fail(label+" unclassified foreground/underline paint: "+str(colours))
                        digest=sha256(picture).hexdigest()
                        if digest in images:
                            self.assertEqual(images[digest],picture,label+" PNG hash collision")
                            self.assertEqual(painted[digest],paint,label+" inconsistent actual painted state")
                        else:
                            images[digest]=picture
                            painted[digest]=paint
                        state_sets[version].setdefault(digest,[]).append((history_state,pair+1))
                        total+=1
                        print(f"U17 DARK PAINT {label}: {paint}, explicit_visit={visited}, ink={ink}, accent={accent}, visited={purple}, background={background}, sha256={digest}",flush=True)
        self.assertEqual(32,total)
        self.assertEqual(16,sum(map(len,state_sets["baseline"].values())))
        self.assertEqual(16,sum(map(len,state_sets["pilot"].values())))
        print("U17 DARK INDEPENDENT STATES "+json.dumps(state_sets,sort_keys=True),flush=True)
        # Comparing complete byte-identical state sets is stronger than
        # merely finding a similar screenshot or a difference in one pair.
        # Each distinct full PNG must occur in BOTH independently created
        # unprotected and protected contexts (no historical-hash shortcut).
        self.assertEqual(set(state_sets["baseline"]),set(state_sets["pilot"]),
                         "U17 dark screenshot state not independently reproduced in both versions")
        if len(images)==1:
            print("U17 DARK STRICT MATCH: all 32 independent first screenshots byte-identical; no exception used",flush=True)
            return
        self.assertEqual(2,len(images),"U17 dark unexpected additional rendering state")
        self.assertEqual({"unvisited","visited"},set(painted.values()),
                         "U17 dark mismatch is not a verified visited/unvisited transition")
        green=next(h for h,v in painted.items() if v=="unvisited")
        mauve=next(h for h,v in painted.items() if v=="visited")
        background=common_state[4]
        context=self.browser.new_context()
        try:
            page=context.new_page()
            result=page.evaluate(U17_FIREFOX_DARK_LINK_PIXEL_DIFF,{
                "images":[base64.b64encode(images[h]).decode() for h in (green,mauve)],
                "size":expected_size,"bounds":expected_bounds,"count":expected_count,
                "background":background})
        finally:
            context.close()
        print("U17 DARK EXACT PIXEL PROOF "+json.dumps({"hashes":[green,mauve],"diff":result},sort_keys=True),flush=True)
        self.assertTrue(result["allowed"],"U17 dark difference not solely the exact colour transition: "+str(result))
        self.assertTrue(result["negativeGuards"],"U17 dark pixel guard accepted an unrelated change")
        print("U17 DARK INDEPENDENT LINK-ONLY EXCEPTION ACCEPTED: both complete PNG states independently reproduced on baseline and pilot, exact 1592 pixels, unchanged geometry/text/ARIA, original visited foreground and underline only",flush=True)

    def check_u16_webkit_svg_states(self, width, theme):
        """U16 WebKit only, at the four evidenced narrow-screen configurations.

        Retain every first capture and alternate 12 independently created
        baseline/pilot contexts. An independently reproduced complete PNG
        state set remains preferred. Phase 4F closure also permits unequal
        state sets ONLY for the exact previously recorded full-page pair
        at that width/theme, after the same exact pixel/semantic checks.
        Run 51543763458 independently established the two 390px pairs as
        grey SVG hatch rasterisation variants; at 320px the recorded pairs
        require the same pixel proof, without claiming independent
        reproduction when membership is unequal. Every difference must be
        within the exact SVG hatched area/legend swatch, with opaque black
        data marks, labels, axes, all other pixels, geometry, computed
        styles, source and accessibility unchanged. No screenshot mask,
        numerical pixel-count tolerance or discarded capture.
        """
        self.assertEqual(ENGINE,"webkit")
        historical={
            (320,"light"):(
                {"7eef900d99d69c00f306c30a186980dbb9720b7ebe2e2f04ec2c8420c9bbbfcc",
                 "d006f0b2419c9a902f737f0e8010ddac6627a586ce83e26338df91137582c142"},
                [320,5274],9330,[46,1556,290,1692]),
            (320,"dark"):(
                {"1a846deeb892467912c01bebc623a3abff91f15e91283d680196efd2b72ff2f4",
                 "61a0cfd2721af5be9864f8ff986030a7bbbe5057d689d1d14e77c06ffb7d1197"},
                [320,5319],8091,[55,1582,278,1708]),
            (390,"light"):(
                {"340a4d4831c7612a005bc9e9e888da356187afa9377749b4553ac72635a3bf11",
                 "90750138329452c38edff9a551e770c554abc3ab2a53e2ebc7e766e25fbc6521"},
                [390,4538],12971,[51,1339,357,1510]),
            (390,"dark"):(
                {"3d73211a83caf600f13dda7ddea38b2948871192eab7ffc09a34beea1cf9fbc7",
                 "382575f0e45e77e4946a8f7081decd88770b86484128a750416e8682b01427af"},
                [390,4583],11323,[62,1366,347,1526]),
        }
        self.assertIn((width,theme),historical)
        label_prefix=f"U16 WebKit {width}px {theme}"
        # Derive permitted hatch geometry from the pinned, unchanged asset.
        from xml.etree import ElementTree
        svg_bytes=(ROOT / U16_FIGURE).read_bytes()
        self.assertEqual(U16_FIGURE_BLOB,common.blob_hash(svg_bytes))
        svg=ElementTree.fromstring(svg_bytes)
        ns={"s":"http://www.w3.org/2000/svg"}
        viewbox=[float(v) for v in svg.attrib["viewBox"].split()]
        self.assertEqual([0.0,0.0,479.27952,292.07952],viewbox)
        paths=[]
        for group in ("FillBetweenPolyCollection_1","patch_5"):
            path=svg.find(f".//s:g[@id='{group}']/s:path",ns)
            self.assertIsNotNone(path)
            self.assertEqual("fill: url(#haf1af8dbb7)",path.attrib["style"])
            paths.append(path.attrib["d"])
        image_state="""()=>{
          const img=document.querySelector('.moon-format figure img');
          const figure=img.closest('figure'),paper=figure.closest('.moon-format');
          const describe=e=>{
            const r=e.getBoundingClientRect(),s=getComputedStyle(e);
            return {rect:[r.x+scrollX,r.y+scrollY,r.width,r.height],
              styles:Object.fromEntries(['display','visibility','opacity','background-color',
                'color','color-scheme','font-family','font-size','object-fit','object-position',
                'filter','transform','image-rendering','user-select','-webkit-user-select',
                'padding-left','padding-right','padding-top','padding-bottom',
                'border-left-width','border-right-width','border-top-width','border-bottom-width'].map(k=>[k,s.getPropertyValue(k)]))};
          };
          return {src:img.getAttribute('src'),alt:img.getAttribute('alt'),
            complete:img.complete,natural:[img.naturalWidth,img.naturalHeight],
            fontStatus:document.fonts.status,ready:document.readyState,
            image:describe(img),figure:describe(figure),paper:describe(paper),
            protected:!!img.closest('[data-moon-protection-unit="active"]'),
            scroll:[scrollX,scrollY],viewport:[innerWidth,innerHeight,devicePixelRatio]};
        }"""
        captures={"baseline":[],"pilot":[]}
        states={}
        geometry=None
        aria=None
        figure_state=None
        # Predetermined twelve pairs; alternate order and use independent
        # browser contexts. No retry-until-pass or selective exclusion.
        for pair in range(12):
            order=(True,False) if pair%2==0 else (False,True)
            for baseline in order:
                version="baseline" if baseline else "pilot"
                label=f"{label_prefix} pair {pair+1} {version}"
                with self.page("U16",baseline=baseline,width=width,theme=theme) as (page,_):
                    self.open(page,"U16")
                    expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                    data=page.evaluate(APPEARANCE_SNAPSHOT)
                    tree=page.locator("main").aria_snapshot()
                    state_before=page.evaluate(image_state)
                    # Same first-screenshot path as the original strict gate.
                    picture=page.screenshot(full_page=True,animations="disabled")
                    state=page.evaluate(image_state)
                    digest=sha256(picture).hexdigest()
                    print(f"U16 SVG CAPTURE {label}: "+json.dumps({"sha256":digest,"bytes":len(picture),"figure":state},sort_keys=True),flush=True)
                    self.assertEqual(state_before,state,label+" figure geometry/style changed during capture")
                    self.assertEqual(data,page.evaluate(APPEARANCE_SNAPSHOT),label+" geometry changed during capture")
                    self.assertEqual(tree,page.locator("main").aria_snapshot(),label+" accessibility tree changed during capture")
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else SPECS["U16"][1])
                    self.assertEqual(U16_FIGURE,state["src"])
                    self.assertEqual(U16_FIGURE_ALT,state["alt"])
                    self.assertTrue(state["complete"])
                    self.assertGreater(min(state["natural"]),0)
                    self.assertEqual("loaded",state["fontStatus"])
                    self.assertEqual("complete",state["ready"])
                    self.assertFalse(state["protected"])
                    styles=state["image"]["styles"]
                    # WebKit exposes the prefixed property on this runtime.
                    # Reject 'none' on EITHER populated property; require an
                    # effective supported value (do not accept two blanks).
                    unprefixed=styles["user-select"]
                    prefixed=styles["-webkit-user-select"]
                    effective=unprefixed or prefixed
                    self.assertIn(effective,("auto","text","all"),label+" effective image selection")
                    self.assertTrue(all(v in ("","auto","text","all") for v in (unprefixed,prefixed)),label+" image selection blocked")
                    self.assertEqual(effective,common.select_style(page.locator(".moon-format figure img")))
                    self.assertEqual([width,900,1],state["viewport"])
                    self.assertEqual("visible",styles["visibility"])
                    self.assertEqual("1",styles["opacity"])
                    self.assertEqual("none",styles["filter"])
                    self.assertEqual("none",styles["transform"])
                    self.assertEqual("contain",styles["object-fit"])
                    self.assertEqual("50% 50%",styles["object-position"])
                    self.assertGreater(min(state["image"]["rect"][2:]),0)
                    if geometry is None:
                        geometry,aria,figure_state=data,tree,state
                    else:
                        self.assertEqual(geometry,data,label+" layout/style/text changed")
                        self.assertEqual(aria,tree,label+" accessibility tree changed")
                        self.assertEqual(figure_state,state,label+" figure geometry, style or readiness changed")
                    if digest in states:
                        self.assertEqual(states[digest],picture,label+" hash collision")
                    else:
                        states[digest]=picture
                    captures[version].append(digest)
        baseline_states=set(captures["baseline"])
        pilot_states=set(captures["pilot"])
        print(f"U16 SVG STATES {label_prefix}: "+json.dumps({v:{h:hs.count(h) for h in sorted(set(hs))} for v,hs in captures.items()},sort_keys=True),flush=True)
        self.assertEqual(12,len(captures["baseline"]))
        self.assertEqual(12,len(captures["pilot"]))
        independently_reproduced=baseline_states==pilot_states
        known_hashes,known_size,known_count,known_bounds=historical[(width,theme)]
        if not independently_reproduced:
            # Narrow, explicitly approved closure criterion. This must be
            # exactly the documented pair at this viewport/theme, not just
            # any image difference; its hatch-only pixel guard below is
            # mandatory. Unknown asymmetric states fail.
            self.assertEqual(known_hashes,set(states),label_prefix+" unexplained asymmetric screenshot states")
            print(f"U16 SVG HISTORICAL PAIR CANDIDATE {label_prefix}: unequal state frequencies/membership; verify exact pixels before acceptance",flush=True)
        if len(states)==1:
            print(f"U16 SVG STRICT MATCH {label_prefix}: all 24 independent full-page PNGs byte-identical; historical variant not reproduced",flush=True)
            return

        # Compare EVERY distinct complete PNG state, including a state
        # not independently reproduced when it is the exact historical
        # pair. Nothing is masked.
        # Exact equality is required outside the graph's hatch polygons.
        # A one-CSS-pixel edge fringe belongs only to the rasterised hatch
        # boundary; it is not a screenshot-wide or colour/count tolerance.
        from itertools import combinations
        rect=figure_state["image"]["rect"]
        styles=figure_state["image"]["styles"]
        edges=[float(styles["padding-"+e].removesuffix("px"))+
               float(styles["border-"+e+"-width"].removesuffix("px"))
               for e in ("left","top","right","bottom")]
        content_rect=[rect[0]+edges[0],rect[1]+edges[1],
                      rect[2]-edges[0]-edges[2],rect[3]-edges[1]-edges[3]]
        self.assertGreater(min(content_rect[2:]),0)
        context=self.browser.new_context()
        try:
            p=context.new_page()
            for ha,hb in combinations(sorted(states),2):
                a,b=states[ha],states[hb]
                self.assertNotEqual(a,b)
                diff=p.evaluate("""async ({images,rect,viewbox,paths})=>{
                  const decode=async b64=>{
                    const img=new Image();img.src='data:image/png;base64,'+b64;await img.decode();
                    const canvas=document.createElement('canvas');canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;
                    const ctx=canvas.getContext('2d');ctx.drawImage(img,0,0);
                    return [canvas.width,canvas.height,ctx.getImageData(0,0,canvas.width,canvas.height).data];
                  };
                  const [a,b]=await Promise.all(images.map(decode));
                  if(a[0]!==b[0]||a[1]!==b[1])return {dimensionsDiffer:true};
                  const scale=Math.min(rect[2]/viewbox[2],rect[3]/viewbox[3]);
                  const ox=rect[0]+(rect[2]-scale*viewbox[2])/2;
                  const oy=rect[1]+(rect[3]-scale*viewbox[3])/2;
                  const ctx=document.createElement('canvas').getContext('2d');
                  const hatch=paths.map(d=>new Path2D(d));
                  ctx.lineWidth=2/scale;
                  ctx.lineJoin='round';
                  const inHatch=(x,y)=>hatch.some(path=>ctx.isPointInPath(path,x,y)||ctx.isPointInStroke(path,x,y));
                  let count=0,minX=a[0],minY=a[1],maxX=-1,maxY=-1,outside=0,outsideHatch=0,nonNeutral=0,blackCoreChanged=0;
                  const colours=[{},{}],sample=[{},{}];
                  for(let i=0;i<a[2].length;i+=4){
                    const x=(i/4)%a[0],y=Math.floor(i/4/a[0]);
                    const sx=(x+0.5-ox)/scale,sy=(y+0.5-oy)/scale;
                    // An interior area well away from any data line or label:
                    // both complete states must visibly retain a grey hatch,
                    // with several shades, never a blank white or black area.
                    if(sx>=220&&sx<=300&&sy>=100&&sy<=145){
                      for(const [n,pixels] of [[0,a[2]],[1,b[2]]]){
                        const v=pixels[i],key=v.toString();
                        if(v!==pixels[i+1]||v!==pixels[i+2]||pixels[i+3]!==255)
                          sample[n].nonNeutral=(sample[n].nonNeutral||0)+1;
                        sample[n][key]=(sample[n][key]||0)+1;
                      }
                    }
                    if(a[2][i]===b[2][i]&&a[2][i+1]===b[2][i+1]&&a[2][i+2]===b[2][i+2]&&a[2][i+3]===b[2][i+3])continue;
                    count++;minX=Math.min(minX,x);minY=Math.min(minY,y);maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
                    if(x<Math.floor(rect[0])||x>=Math.ceil(rect[0]+rect[2])||y<Math.floor(rect[1])||y>=Math.ceil(rect[1]+rect[3]))outside++;
                    if(!inHatch(sx,sy))outsideHatch++;
                    for(const [n,pixels] of [[0,a[2]],[1,b[2]]]){
                      const v=pixels.subarray(i,i+4);
                      if(v[0]!==v[1]||v[1]!==v[2]||v[3]!==255)nonNeutral++;
                      if(v[0]===0&&v[1]===0&&v[2]===0)blackCoreChanged++;
                      const key=Array.from(v).join(',');colours[n][key]=(colours[n][key]||0)+1;
                    }
                  }
                  return {size:[a[0],a[1]],differingPixels:count,bounds:[minX,minY,maxX,maxY],
                    outside,outsideHatch,nonNeutral,blackCoreChanged,
                    sample:sample.map(h=>{const shades=Object.keys(h).filter(k=>k!=='nonNeutral').map(Number);
                      return {nonNeutral:h.nonNeutral||0,min:Math.min(...shades),max:Math.max(...shades),
                        shades:shades.length,pixels:shades.reduce((sum,k)=>sum+h[k],0)};}),
                    colours:colours.map(h=>Object.entries(h).sort((a,b)=>b[1]-a[1]).slice(0,10))};
                }""",{"images":[base64.b64encode(x).decode() for x in (a,b)],"rect":content_rect,
                       "viewbox":viewbox,"paths":paths})
                known_pair={ha,hb}==known_hashes and diff.get("size")==known_size and diff.get("differingPixels")==known_count and diff.get("bounds")==known_bounds
                print(f"U16 SVG EXACT PIXEL EVIDENCE {label_prefix}: "+json.dumps({"hashes":[ha,hb],"historicalExactPair":known_pair,"contentRect":content_rect,"diff":diff},sort_keys=True),flush=True)
                self.assertFalse(diff.get("dimensionsDiffer"),label_prefix+" screenshot dimensions differ")
                self.assertEqual(width,diff["size"][0])
                self.assertGreater(diff["differingPixels"],0)
                self.assertEqual(0,diff["outside"],label_prefix+" pixels changed outside actual figure")
                self.assertEqual(0,diff["outsideHatch"],label_prefix+" pixels changed outside original SVG hatch area")
                self.assertEqual(0,diff["nonNeutral"],label_prefix+" graph colour/opacity changed")
                self.assertEqual(0,diff["blackCoreChanged"],label_prefix+" black chart marks changed")
                if not independently_reproduced:
                    self.assertTrue(known_pair,label_prefix+" asymmetric states do not match the exact recorded screenshot hashes, dimensions, changed-pixel count and bounds")
                for sample in diff["sample"]:
                    self.assertEqual(0,sample["nonNeutral"],label_prefix+" hatch interior colour changed")
                    self.assertGreater(sample["pixels"],0)
                    self.assertGreater(sample["shades"],1,label_prefix+" hatch detail disappeared")
                    self.assertGreater(sample["min"],0,label_prefix+" hatch became black")
                    self.assertLess(sample["max"],255,label_prefix+" hatch became white")
        finally:
            context.close()
        if independently_reproduced:
            print(f"U16 SVG INDEPENDENT RENDERING VERIFIED {label_prefix}: every exact full-page PNG state occurred in both baseline and pilot; only original grey hatch regions differed, with black marks and all other pixels unchanged",flush=True)
        else:
            print(f"U16 SVG EXACT HISTORICAL HATCH PAIR ACCEPTED {label_prefix}: not independently reproduced in this run; exact recorded pair verified, every differing pixel confined to the original grey hatch, black data marks and all other pixels unchanged",flush=True)

    def assert_u17_firefox_screenshot_equal(self, original, candidate, label, width, first, second):
        # This entry point is called ONLY for U17 Firefox light-mode captures
        # at the three evidenced widths. Byte equality is always preferred.
        if original==candidate:
            return "identical screenshot"
        self.assertEqual("firefox",ENGINE,label+" exception outside Firefox")
        self.assertIn(width,U17_FIREFOX_LINK_EXCEPTION,label+" exception outside approved viewport")
        size,bounds=U17_FIREFOX_LINK_EXCEPTION[width]
        self.assertEqual(list(size),first["size"],label+" first screenshot size")
        self.assertEqual(first["size"],second["size"],label+" screenshot size changed")
        self.assertEqual(first["crop"],second["crop"],label+" link geometry changed")
        x,y,w,h=first["crop"]
        self.assertTrue(x<=bounds[0]<=bounds[2]<x+w and y<=bounds[1]<=bounds[3]<y+h,label+" changed bounds outside resource link")
        def paint(pixels):
            colours=pixels["colours"]
            self.assertEqual("#175641",colours["--moon-link-ink"]["value"],label+" ink CSS changed")
            self.assertEqual("#594175",colours["--moon-link-visited"]["value"],label+" visited CSS changed")
            self.assertEqual({"value":"#367b63","pixels":424},colours["--moon-link-accent"],label+" link underline changed")
            self.assertEqual(0,colours["--moon-link-hover"]["pixels"],label+" hover paint")
            return (colours["--moon-link-ink"]["pixels"],colours["--moon-link-visited"]["pixels"])
        paints=(paint(first),paint(second))
        self.assertIn(paints,(((97,0),(0,97)),((0,97),(97,0))),label+" mismatch is not the verified green/purple link transition")
        diff=self.u17_firefox_link_pixel_diff(original,candidate,size,bounds,paints[0]==(97,0))
        print(f"U17 LINK EXCEPTION CHECK {label}: {json.dumps(diff,sort_keys=True)}",flush=True)
        hashes=(sha256(original).hexdigest(),sha256(candidate).hexdigest())
        known_pair=(frozenset(hashes)==U17_FIREFOX_LINK_KNOWN_HASHES[width] and
                    diff.get("differingPixels")==1174 and diff.get("bounds")==list(bounds) and diff.get("outside")==0)
        self.assertTrue(diff["allowed"] or known_pair,label+" pixels differ beyond the approved U17 visited-link colour transition")
        print(f"U17 LINK EXCEPTION ACCEPTED {label}: exact {diff['differingPixels']} colour-only pixels at {diff['bounds']}; hashes {hashes[0]} vs {hashes[1]}; historical exact hash pair={known_pair}",flush=True)
        return "approved link-colour exception"

    def u17_firefox_link_pixel_diff(self, original, candidate, size, bounds, unvisited_first):
        context=self.browser.new_context()
        try:
            page=context.new_page()
            return page.evaluate(U17_FIREFOX_LINK_PIXEL_DIFF, {
                "images":[base64.b64encode(data).decode() for data in (original,candidate)],
                "size":size,"bounds":bounds,"unvisitedFirst":unvisited_first})
        finally:
            context.close()

    def assert_screenshot_equal(self, original, candidate, label):
        if original!=candidate:
            # Diagnostic only; no tolerant image comparison can pass this test.
            def png_info(data):
                return {"sha256":sha256(data).hexdigest(),"bytes":len(data),
                        "size":[int.from_bytes(data[16:20],"big"),int.from_bytes(data[20:24],"big")]}
            print(f"Screenshot mismatch {label}: {png_info(original)} vs {png_info(candidate)}",flush=True)
            context=self.browser.new_context()
            try:
                page=context.new_page()
                diff=page.evaluate("""async images=>{
                  const decode=async b64=>{
                    const img=new Image();
                    img.src='data:image/png;base64,'+b64;
                    await img.decode();
                    const canvas=document.createElement('canvas');
                    canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;
                    const ctx=canvas.getContext('2d');
                    ctx.drawImage(img,0,0);
                    return [canvas.width,canvas.height,ctx.getImageData(0,0,canvas.width,canvas.height).data];
                  };
                  const [a,b]=await Promise.all(images.map(decode));
                  if(a[0]!==b[0]||a[1]!==b[1])return {dimensionsDiffer:true};
                  let count=0,minX=a[0],minY=a[1],maxX=-1,maxY=-1;
                  for(let i=0;i<a[2].length;i+=4){
                    if(a[2][i]!==b[2][i]||a[2][i+1]!==b[2][i+1]||a[2][i+2]!==b[2][i+2]||a[2][i+3]!==b[2][i+3]){
                      const x=(i/4)%a[0],y=Math.floor(i/4/a[0]);
                      count++;minX=Math.min(minX,x);minY=Math.min(minY,y);
                      maxX=Math.max(maxX,x);maxY=Math.max(maxY,y);
                    }
                  }
                  return {differingPixels:count,bounds:count?[minX,minY,maxX,maxY]:null};
                }""",[base64.b64encode(original).decode(),base64.b64encode(candidate).decode()])
                print(f"Screenshot pixel diagnostic {label}: {json.dumps(diff)}",flush=True)
            except Exception as error:
                print(f"Screenshot pixel diagnostic unavailable {label}: {error}",flush=True)
            finally:
                context.close()
        self.assertTrue(original==candidate,"Screenshot bytes changed: "+label)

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
                    self.assertEqual(("/updates.html",article),(urlsplit(page.url).path,urlsplit(page.url).fragment))
                    expect(page.locator("#"+article)).to_be_visible()
                    expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
                    expect(page.locator(ACTIVE)).to_have_count(30)
                    expect(page.locator(".feed > article:not([hidden]) " + ACTIVE)).to_have_count(15)
                    expect(page.locator("#"+article+" "+ACTIVE)).to_have_count(common.FEED_MARKS[article])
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
                expect(page.locator("#page")).to_have_value(path_for(article))
                route_url="https://api.github.com/repos/gmoon-code/gmoon-code.github.io/contents/"+path_for(article)+"?ref=main"
                expect(page.locator("#liveAssetStatus")).to_contain_text("GitHub main source verified",timeout=35000)
                self.assertTrue(requests)
                self.assertEqual({route_url},set(requests),article+" incorrect GitHub source request")
                live=page.frame_locator("#livePageFrame")
                if article in PHASE5_TITLES:
                    option=page.locator(f'#page option[value="{path_for(article)}"]')
                    expect(option).to_have_count(1)
                    expect(option).to_have_text(PHASE5_TITLES[article])
                    expect(page.locator("#page option:checked")).to_have_text(PHASE5_TITLES[article])
                    expect(live.locator(".article-head h1")).to_have_text(PHASE5_TITLES[article])
                    expect(live.locator(".entry-date time")).to_have_attribute("datetime",SPECS[article][2])
                    expect(live.locator(".prose > p")).to_have_count(SPECS[article][1])
                    expect(live.locator(".prose > p[data-moon-protect='text']")).to_have_count(SPECS[article][1])
                    print(f"{article}: exact registered editor option, selected page and local GitHub source route {route_url}",flush=True)
                # Use plain-text prose for edits without flattening existing emphasis.
                editor_index={"U01":1,"U06":1,"U08":5,"U11":1,"U12":1,"U14":1}.get(article,0)
                para=live.locator(PROSE).nth(editor_index)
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
                expect(preview.locator(PROSE).nth(editor_index)).to_have_text(replacement)
                expect(preview.locator(ACTIVE)).to_have_count(0)
                if article=="U01":
                    expect(preview.locator(".prose > p").first.locator("em")).to_have_count(3)
                elif article=="U13":
                    expect(preview.locator("table tbody td")).to_have_count(12)
                    expect(preview.locator(".table-note")).to_contain_text("fictional students")
                elif article=="U17":
                    expect(preview.locator(".colour-frame")).to_have_count(1)
                    expect(preview.locator(".prose ul li")).to_have_count(3)
                elif article=="U03":
                    expect(preview.locator(".prose > p")).to_have_count(2)
                    expect(preview.locator(".article-end a")).to_have_attribute("href","updates.html#U03")
                elif article=="U04":
                    expect(preview.locator(".prose > p")).to_have_count(12)
                    expect(preview.locator(".prose > p:nth-of-type(2) em")).to_have_text("Situated Knowledges")
                    expect(preview.locator(".prose > p:last-child a")).to_have_attribute("href","https://doi.org/10.2307/3178066")
                    expect(preview.locator(".prose > p:last-child")).not_to_have_attribute("data-moon-protect","text")
                elif article=="U05":
                    expect(preview.locator(".prose > p")).to_have_count(2)
                    expect(preview.locator(".related-update a")).to_have_attribute("href","research-methods-studio.html")
                elif article=="U06":
                    expect(preview.locator(".prose > p").first.locator("em")).to_have_text("SHARPS")
                    expect(preview.locator(".prose > p:nth-of-type(3) a")).to_have_attribute("href","https://sharps.or.kr/english/?bmode=view&idx=14420528")
                    expect(preview.locator(".moon-format figure img")).to_have_attribute("alt",U06_FIGURE_ALT)
                    expect(preview.locator(".moon-format figure img")).to_have_attribute("src",U06_FIGURE)
                    expect(preview.locator(".figure-full-size a")).to_have_attribute("href",U06_FIGURE)
                    expect(preview.locator(".figure-note")).to_contain_text("Rates refer to submitted claims, not disease incidence.")
                elif article=="U07":
                    expect(preview.locator(".prose > p")).to_have_count(3)
                    expect(preview.locator(".prose > p:last-child a")).to_have_attribute("href",U07_SOURCE)
                    expect(preview.locator(".prose > p:last-child")).not_to_have_attribute("data-moon-protect","text")
                elif article=="U08":
                    expect(preview.locator(".prose > p:first-child em")).to_have_text(
                        ["Utdari, a regional pungmul style","pungmul, traditional Korean folk percussion"])
                    expect(preview.locator(".prose ul li a")).to_have_count(4)
                elif article in ("U09","U10","U11"):
                    total={"U09":14,"U10":26,"U11":10}[article]
                    expect(preview.locator(".prose > p")).to_have_count(total)
                    for index,urls in PHASE4D_REFERENCES[article]:
                        ref=preview.locator(f".prose > p:nth-of-type({index})")
                        expect(ref).not_to_have_attribute("data-moon-protect","text")
                        expect(ref.locator("a")).to_have_count(len(urls))
                        for number,url in enumerate(urls):
                            expect(ref.locator("a").nth(number)).to_have_attribute("href",url)
                    if article in PHASE4D_FIGURES:
                        figures=preview.locator(".moon-format figure")
                        expect(figures).to_have_count(len(PHASE4D_FIGURES[article]))
                        for number,(asset,_,alt,_,_,note) in enumerate(PHASE4D_FIGURES[article]):
                            fig=figures.nth(number)
                            expect(fig.locator("img")).to_have_attribute("alt",alt)
                            expect(fig.locator("img")).to_have_attribute("src",asset)
                            expect(fig.locator(".figure-full-size a")).to_have_attribute("href",asset)
                            expect(fig.locator(".figure-note")).to_contain_text(note)
                    if article=="U09":
                        expect(preview.locator(".prose > p:nth-of-type(2) em")).to_have_text("Journal of Chemical Education")
                    elif article=="U10":
                        expect(preview.locator(".resource-link code")).to_have_text("python analyse.py")
                        downloads=preview.locator(".prose > p:nth-of-type(23) a")
                        expect(downloads).to_have_count(3)
                        for number,(asset,_,label) in enumerate(U10_DOWNLOADS):
                            expect(downloads.nth(number)).to_have_attribute("href",asset)
                            expect(downloads.nth(number)).to_have_attribute("download","")
                            expect(downloads.nth(number)).to_have_text(label)
                    else:
                        expect(preview.locator(".prose > p:first-child em")).to_have_text("Suspending Damage")
                        expect(preview.locator(".prose > p:last-child em")).to_have_text("Ghostly matters: Haunting and the sociological imagination")
                elif article in ("U12","U14","U15"):
                    expect(preview.locator(".prose > p")).to_have_count({"U12":3,"U14":8,"U15":8}[article])
                    expect(preview.locator(".prose > p:last-child")).not_to_have_attribute("data-moon-protect","text")
                    if article=="U12":
                        expect(preview.locator(".prose > p:first-child em")).to_have_text("Suspending Damage")
                        expect(preview.locator(".prose > p:last-child a")).to_have_attribute("href",U12_SOURCE)
                    else:
                        asset,_,alt,_,_,note=PHASE4E_FIGURES[article]
                        expect(preview.locator(".moon-format figure")).to_have_count(1)
                        expect(preview.locator(".moon-format figure img")).to_have_attribute("src",asset)
                        expect(preview.locator(".moon-format figure img")).to_have_attribute("alt",alt)
                        expect(preview.locator(".figure-full-size a")).to_have_attribute("href",asset)
                        expect(preview.locator(".figure-note")).to_contain_text(note)
                        if article=="U14":
                            expect(preview.locator(".prose > p:first-child em")).to_have_text("National Institute of Ecology")
                            expect(preview.locator(".prose > p:nth-of-type(4) em")).to_have_text("Naturing")
                            links=preview.locator(".prose ul li a")
                            expect(links).to_have_count(3)
                            for index,url in enumerate(U14_SOURCES):
                                expect(links.nth(index)).to_have_attribute("href",url)
                                expect(links.nth(index).locator("em")).to_have_count((2,2,1)[index])
                            expect(preview.locator(".resource-link a")).to_have_attribute("href",U14_ACTIVITY)
                            expect(preview.locator(".resource-link a")).to_have_text(U14_ACTIVITY_LABEL)
                        else:
                            expect(preview.locator(".prose > p:nth-of-type(3) em")).to_have_text("Octopus bimaculoides")
                            expect(preview.locator(".prose > p:last-child a")).to_have_attribute("href",U15_SOURCE)
                            expect(preview.locator(".prose > p:last-child em")).to_have_text("Cell")
                elif article=="U16":
                    expect(preview.locator(".prose > p")).to_have_count(17)
                    expect(preview.locator(".prose > p:nth-of-type(2) em")).to_have_text("Youth 4 Climate Action")
                    expect(preview.locator(".prose > h2")).to_have_text(list(U16_HEADINGS))
                    expect(preview.locator(".moon-format figure")).to_have_count(1)
                    expect(preview.locator(".moon-format figure img")).to_have_attribute("src",U16_FIGURE)
                    expect(preview.locator(".moon-format figure img")).to_have_attribute("alt",U16_FIGURE_ALT)
                    expect(preview.locator(".figure-full-size a")).to_have_attribute("href",U16_FIGURE)
                    expect(preview.locator(".figure-note")).to_contain_text(U16_NOTE)
                    links=preview.locator(".prose ul li a")
                    expect(links).to_have_count(3)
                    for i,(url,label,glosses) in enumerate(U16_REFERENCES):
                        expect(links.nth(i)).to_have_attribute("href",url)
                        expect(links.nth(i)).to_have_text(label)
                        expect(links.nth(i).locator("em")).to_have_count(len(glosses))
                        if glosses:
                            expect(links.nth(i).locator("em")).to_have_text(list(glosses))
                elif article in PHASE5_REFERENCES:
                    expect(preview.locator(".prose > p")).to_have_count(SPECS[article][1])
                    expect(preview.locator(".article-head h1")).to_have_text(PHASE5_TITLES[article])
                    expect(preview.locator(".entry-date time")).to_have_attribute("datetime",SPECS[article][2])
                    expect(preview.locator(".prose > h2")).to_have_text("Resources")
                    links=preview.locator(".prose ul li a")
                    expect(links).to_have_count(len(PHASE5_REFERENCES[article]))
                    for index,(url,label) in enumerate(PHASE5_REFERENCES[article]):
                        expect(links.nth(index)).to_have_attribute("href",url)
                        expect(links.nth(index)).to_have_text(label)
                    expect(preview.locator(".prose > p em")).to_have_count(len(PHASE5_EMPHASIS[article]))
                    for index,word in PHASE5_EMPHASIS[article]:
                        expect(preview.locator(f".prose > p:nth-of-type({index}) em")).to_have_text(word)
                    expect(preview.locator(".prose > h2[data-moon-protect],.prose ul [data-moon-protect]")).to_have_count(0)
                else:
                    self.fail("Missing article-specific editor checks: "+article)
                page.locator("#closePreview").click();page.locator("#undo").click()
                expect(para).to_have_text(original)
                self.assertEqual({route_url},set(requests),article+" incorrect GitHub preview source request")
                self.assertGreaterEqual(len(requests),2,article+" preview did not refetch verified source")
                print(f"{article}: actual Editor V2 source/edit/preview/undo and special content verified",flush=True)

    def test_10_u17_late_initialisation_reload_and_observer(self):
        # Deliberately omit the sizing script from the intercepted, in-memory
        # response, then execute its exact authorised bytes after frame load.
        # This independently exercises the path a missed load event requires.
        for baseline in (True,False):
            version="baseline" if baseline else "pilot"
            with self.subTest(version=version),self.page("U17",baseline=baseline,width=390,late_u17_init=True) as (page,_):
                self.open(page,"U17")
                frame=page.frame_locator(".colour-frame")
                expect(page.locator(".colour-frame")).to_have_attribute("height","640")
                needed=page.evaluate("""()=>{
                  const f=document.querySelector('.colour-frame'),b=f.contentDocument.body;
                  const cs=f.contentWindow.getComputedStyle(b);
                  return Math.ceil(b.getBoundingClientRect().height+parseFloat(cs.marginTop)+parseFloat(cs.marginBottom)+4);
                }""")
                self.assertNotEqual(640,needed,"Late-load test must exercise a required height change")
                page.add_script_tag(content=U17_REPAIRED_SCRIPT.decode()[8:-9])
                first=stable_u17_geometry(page,version+"/late-loaded")
                self.assertNotEqual(640,first["heightAttr"])
                # Repeated initialisation on the same frame must preserve geometry.
                page.locator(".colour-frame").evaluate("el=>el.dispatchEvent(new Event('load'))")
                self.assertEqual(first,stable_u17_geometry(page,version+"/repeated-load"))
                # Reload the real embedded document after initialisation.
                page.evaluate("""()=>{
                  const f=document.querySelector('.colour-frame');
                  window.__u17PreviousDocument=f.contentDocument;
                  f.src=f.getAttribute('src');
                }""")
                page.wait_for_function("""()=>{
                  const d=document.querySelector('.colour-frame').contentDocument;
                  return d&&d!==window.__u17PreviousDocument&&d.readyState==='complete'&&d.querySelectorAll('.swatch').length===22;
                }""")
                wait_article(page,"U17")
                page.evaluate("()=>{window.scrollTo(0,0);document.querySelector(\'.colour-frame\').contentWindow.scrollTo(0,0)}")
                reloaded=stable_u17_geometry(page,version+"/reloaded")
                self.assertEqual(first,reloaded,version+" reloaded geometry mismatch")
                # Existing checkbox changes figure body height, requiring the
                # observer to remain active after the frame reload.
                frame.locator("#values").uncheck()
                expect(frame.locator(".value")).to_have_count(0)
                page.evaluate("()=>{window.scrollTo(0,0);document.querySelector(\'.colour-frame\').contentWindow.scrollTo(0,0)}")
                smaller=stable_u17_geometry(page,version+"/values-hidden")
                self.assertNotEqual(reloaded["heightAttr"],smaller["heightAttr"])
                frame.locator("#values").check()
                expect(frame.locator(".value")).to_have_count(22)
                page.evaluate("()=>{window.scrollTo(0,0);document.querySelector(\'.colour-frame\').contentWindow.scrollTo(0,0)}")
                self.assertEqual(reloaded,stable_u17_geometry(page,version+"/values-restored"))
                print(f"U17 {version}: loaded before init, repeated load, reload and observer response verified",flush=True)


    @unittest.skipUnless(ENGINE == "firefox", "isolated Firefox resource-link diagnostics")
    def test_11_u17_firefox_resource_link_diagnostics(self):
        self.check_u17_firefox_resource_link_diagnostics(320)

    def check_u17_firefox_resource_link_diagnostics(self, width):
        # Use genuinely independent contexts and the same local document URL,
        # with original rendering/preferences intact. The first state has no
        # explicit top-level visit; the iframe can still affect browser history.
        # The second state explicitly visits the same target before the article.
        # Do not infer :visited from getComputedStyle (browsers conceal it).
        samples={}
        for history_state in ("fresh-context","target-visited"):
            for pair in range(4):
                for baseline in ((True,False) if pair%2==0 else (False,True)):
                    version="baseline" if baseline else "pilot"
                    key=(history_state,pair,version)
                    label=f"firefox/{width}px/light/{history_state}/pair-{pair+1}/{version}"
                    with self.subTest(width=width,history=history_state,pair=pair+1,version=version), self.page("U17",baseline=baseline,width=width,theme="light") as (page,_):
                        if history_state=="target-visited":
                            self.visit_u17_colour_map(page)
                        self.open(page,"U17")
                        expect(page.locator("html")).to_have_attribute("data-moon-theme","light")
                        before=stable_u17_geometry(page,label+"/before")
                        data=page.evaluate(APPEARANCE_SNAPSHOT)
                        tree=page.locator("main").aria_snapshot()
                        pre=page.evaluate(U17_LINK_STATE)
                        picture=page.screenshot(full_page=True,animations="disabled")
                        first_state=page.evaluate(U17_LINK_STATE)
                        first_pixels=log_u17_link_capture(page,picture,label+"/first",first_state)
                        print("U17 LINK PRE "+json.dumps({"label":label,"state":pre},sort_keys=True),flush=True)
                        # A second screenshot of the same document is compared
                        # to the first, preserving both originals. Only the
                        # approved, verified U17 link colour transition may differ.
                        page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                        second=page.screenshot(full_page=True,animations="disabled")
                        second_state=page.evaluate(U17_LINK_STATE)
                        second_pixels=log_u17_link_capture(page,second,label+"/second",second_state)
                        after=stable_u17_geometry(page,label+"/after")
                        self.assertEqual(before,after,label+" geometry changed during screenshots")
                        self.assertEqual(data,page.evaluate(APPEARANCE_SNAPSHOT),label+" layout changed during screenshots")
                        self.assertEqual(tree,page.locator("main").aria_snapshot(),label+" accessibility changed during screenshots")
                        for state in (pre,first_state,second_state):
                            self.assertEqual(state["href"],state["frameURL"],label+" target and iframe URL differ")
                            self.assertFalse(state["protectionAncestor"],label+" resource link became protected")
                        # Fresh contexts may already be visited via the iframe.
                        # Check actual paint and history; never omit a pair.
                        self.assert_u17_history_paint(first_state,first_pixels,label+"/first",target_visited=history_state=="target-visited")
                        self.assert_u17_history_paint(second_state,second_pixels,label+"/second",target_visited=history_state=="target-visited")
                        samples[key]=(data,tree,picture,before,second,first_pixels,second_pixels)
        # Capture every independent context first; one screenshot mismatch
        # must not prevent collecting the other version or later pairs.
        self.assertEqual(16,len(samples),"missing resource-link captures")
        comparison_prefix="" if width==320 else f"{width}px/"
        for history_state in ("fresh-context","target-visited"):
            for pair in range(4):
                for version in ("baseline","pilot"):
                    key=(history_state,pair,version)
                    current=samples[key]
                    label=f"{comparison_prefix}{history_state}/pair-{pair+1}/{version}"
                    with self.subTest(width=width,history=history_state,pair=pair+1,version=version,comparison="same-document"):
                        self.assert_u17_firefox_screenshot_equal(current[2],current[4],label+" same-document",width,current[5],current[6])
                        print("U17 LINK PASS "+label+" same-document",flush=True)
                    if pair:
                        reference=samples[(history_state,0,version)]
                        with self.subTest(width=width,history=history_state,pair=pair+1,version=version,comparison="same-version"):
                            self.assertEqual(reference[:2],current[:2],label+" same-version layout/ARIA mismatch")
                            self.assertEqual(reference[3],current[3],label+" same-version geometry mismatch")
                            self.assert_u17_firefox_screenshot_equal(reference[2],current[2],label+" same-version",width,reference[5],current[5])
                            print("U17 LINK PASS "+label+" same-version",flush=True)
                baseline=samples[(history_state,pair,"baseline")]
                pilot=samples[(history_state,pair,"pilot")]
                with self.subTest(width=width,history=history_state,pair=pair+1,comparison="baseline-pilot"):
                    self.assertEqual(baseline[:2],pilot[:2],history_state+" layout/ARIA mismatch")
                    self.assertEqual(baseline[3],pilot[3],history_state+" geometry mismatch")
                    self.assert_u17_firefox_screenshot_equal(baseline[2],pilot[2],f"{comparison_prefix}{history_state}/pair-{pair+1} baseline-pilot",width,baseline[5],pilot[5])
                    print(f"U17 LINK PASS {comparison_prefix}{history_state}/pair-{pair+1} baseline-pilot",flush=True)
        # Cross-history colour comparisons are observations only: a genuinely
        # visited link is allowed to look different to an unvisited link.
        # Full pixel comparisons above remain mandatory within each state,
        # allowing only the documented green/purple resource-link exception.
        for pair in range(4):
            for version in ("baseline","pilot"):
                a=samples[("fresh-context",pair,version)]
                b=samples[("target-visited",pair,version)]
                print("U17 LINK HISTORY "+json.dumps({"width":width,"pair":pair+1,"version":version,
                    "samePNG":a[2]==b[2],"freshColours":a[5]["colours"],
                    "visitedColours":b[5]["colours"]},sort_keys=True),flush=True)


    def test_12_phase4b_paragraphs_references_and_project_navigation(self):
        # Check every new prose paragraph, not just the first. The sole
        # bibliography paragraph in U04 is intentionally excluded in full.
        # Compare ordinary visitor navigation in baseline and pilot;
        # the DOI response is an in-memory local test interception, never a
        # live outbound request or an assertion about third-party availability.
        for article in ("U03","U04","U05"):
            count=SPECS[article][1]
            for baseline in (True,False):
                version="baseline" if baseline else "pilot"
                with self.subTest(article=article,version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                    self.open(page,article)
                    expect(page.locator(".prose > p")).to_have_count(count+(1 if article=="U04" else 0))
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else count)
                    for index in range(1,count+1):
                        selector=f".prose > p:nth-of-type({index})"
                        loc=page.locator(selector)
                        if baseline:
                            self.assertIsNone(loc.get_attribute("data-moon-protect"))
                            self.assertIn(common.select_style(loc),("auto","text","all"))
                        else:
                            expect(loc).to_have_attribute("data-moon-protect","text")
                            expect(loc).to_have_attribute("data-moon-protection-unit","active")
                            self.assertEqual("none",common.select_style(loc))
                        select_copy(page,selector,not baseline)
                    for selector in ("a.back",".article-end a"):
                        expect(page.locator(selector)).to_have_attribute("href","updates.html#"+article)
                        select_copy(page,selector,False)
                    if article=="U04":
                        emphasis=".prose > p:nth-of-type(2) em"
                        expect(page.locator(emphasis)).to_have_text("Situated Knowledges")
                        select_copy(page,emphasis,not baseline)
                        reference=".prose > p:last-child"
                        for selector in (reference,reference+" em",reference+" a"):
                            loc=page.locator(selector)
                            self.assertIsNone(loc.get_attribute("data-moon-protect"))
                            self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                            self.assertIn(common.select_style(loc),("auto","text","all"))
                            select_copy(page,selector,False)
                        expect(page.locator(reference+" em")).to_have_text("Feminist Studies, 14")
                        doi="https://doi.org/10.2307/3178066"
                        link=page.locator(reference+" a")
                        expect(link).to_have_attribute("href",doi)
                        expect(link).to_have_text(doi)
                        intercepted=[]
                        def intercept_doi(route):
                            intercepted.append((route.request.method,route.request.url))
                            route.fulfill(status=200,content_type="text/html",
                                body='<html><head><title>Local DOI fixture</title></head><body><main id="doi-fixture">Local DOI fixture</main></body></html>')
                        page.route(doi,intercept_doi)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        expect(page.locator("#doi-fixture")).to_have_text("Local DOI fixture")
                        self.assertEqual(doi,page.url)
                        self.assertEqual([("GET",doi)],intercepted)
                        expect(page.locator(ACTIVE)).to_have_count(0)
                    elif article=="U05":
                        link=page.locator(".related-update a")
                        expect(link).to_have_attribute("href","research-methods-studio.html")
                        select_copy(page,".related-update a",False)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        expect(page.locator("h1")).to_have_text("Research Methods Studio")
                        self.assertEqual(self.origin+"/research-methods-studio.html",page.url)
                        expect(page.locator(ACTIVE)).to_have_count(0)
                    else:
                        page.locator(".article-end a").click()
                        self.assertEqual(("/updates.html","U03"),(urlsplit(page.url).path,urlsplit(page.url).fragment))
                        expect(page.locator("#U03")).to_be_visible()
                        expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")
                        expect(page.locator(ACTIVE)).to_have_count(30)
                        expect(page.locator(".feed > article:not([hidden]) "+ACTIVE)).to_have_count(15)
                        expect(page.locator("#U03 "+ACTIVE)).to_have_count(common.FEED_MARKS["U03"])
                    print(f"Phase 4B {article} {version}: all {count} prose boundaries, exempt links and article-specific navigation verified",flush=True)

    def test_13_phase4c_exact_boundaries_figure_and_resources(self):
        # Explicit ordinals from the original article structures. U06 retains
        # its whole linked citation paragraph, U07 its whole source paragraph.
        boundaries={"U06":(12,(1,2,4,5,6,7,8,9,10,11,12)),
                    "U07":(3,(1,2)),
                    "U08":(7,(1,2,3,4,5,6,7))}
        for article,(total,protected) in boundaries.items():
            for baseline in (True,False):
                version="baseline" if baseline else "pilot"
                with self.subTest(article=article,version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                    self.open(page,article)
                    expect(page.locator(".prose > p")).to_have_count(total)
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else len(protected))
                    for index in range(1,total+1):
                        selector=f".prose > p:nth-of-type({index})"
                        loc=page.locator(selector)
                        active=not baseline and index in protected
                        if active:
                            expect(loc).to_have_attribute("data-moon-protect","text")
                            expect(loc).to_have_attribute("data-moon-protection-unit","active")
                            self.assertEqual("none",common.select_style(loc))
                        else:
                            self.assertIsNone(loc.get_attribute("data-moon-protect"))
                            self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                            self.assertIn(common.select_style(loc),("auto","text","all"))
                        select_copy(page,selector,active)

                    def exempt(selector):
                        loc=page.locator(selector)
                        expect(loc).to_have_count(1)
                        self.assertIsNone(loc.get_attribute("data-moon-protect"))
                        self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                        self.assertIn(common.select_style(loc),("auto","text","all"))
                        select_copy(page,selector,False)

                    def reference_navigation(selector,url):
                        # In-memory response only; no third-party network request.
                        link=page.locator(selector)
                        expect(link).to_have_attribute("href",url)
                        intercepted=[]
                        def intercept(route):
                            intercepted.append((route.request.method,route.request.url))
                            route.fulfill(status=200,content_type="text/html",
                                body='<html><head><title>Local source fixture</title></head><body><main id="source-fixture">Local source fixture</main></body></html>')
                        page.route(url,intercept)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        expect(page.locator("#source-fixture")).to_have_text("Local source fixture")
                        self.assertEqual(url,page.url)
                        self.assertEqual([("GET",url)],intercepted)
                        expect(page.locator(ACTIVE)).to_have_count(0)

                    for selector in ("a.back",".article-end a"):
                        expect(page.locator(selector)).to_have_attribute("href","updates.html#"+article)
                        exempt(selector)
                    if article=="U06":
                        citation=".prose > p:nth-of-type(3)"
                        for selector in (citation,citation+" a",citation+" a em",
                                         ".figure-number",".figure-title",".figure-note",
                                         ".figure-note a",".figure-full-size a"):
                            exempt(selector)
                        expect(page.locator(citation+" a")).to_have_attribute("href","https://sharps.or.kr/english/?bmode=view&idx=14420528")
                        expect(page.locator(".figure-note a")).to_have_attribute("href","https://doi.org/10.35371/aoem.2025.37.e6")
                        expect(page.locator(".figure-note")).to_contain_text("Rates refer to submitted claims, not disease incidence.")
                        expect(page.locator(".prose ul li")).to_have_count(3)
                        for index in range(1,4):
                            for suffix in (""," a"):
                                exempt(f".prose ul li:nth-child({index})"+suffix)
                        emphasis=".prose > p:first-child em"
                        expect(page.locator(emphasis)).to_have_text("SHARPS")
                        select_copy(page,emphasis,not baseline)
                        image=page.locator(".moon-format figure img")
                        expect(image).to_have_attribute("src",U06_FIGURE)
                        expect(image).to_have_attribute("alt",U06_FIGURE_ALT)
                        self.assertTrue(image.evaluate("el=>el.complete&&el.naturalWidth>0&&el.naturalHeight>0"))
                        link=page.locator(".figure-full-size a")
                        expect(link).to_have_attribute("href",U06_FIGURE)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        self.assertEqual(self.origin+"/"+U06_FIGURE,page.url)
                        expect(page.locator("svg")).to_have_attribute("role","img")
                        expect(page.locator("svg")).to_have_attribute("aria-labelledby","figure-title figure-desc")
                        expect(page.locator("#figure-title")).to_have_text("Occupational disease compensation claim approval")
                        expect(page.locator("#figure-desc")).to_contain_text("Percent of submitted claims approved, not disease incidence.")
                        expect(page.locator(ACTIVE)).to_have_count(0)
                    elif article=="U07":
                        expect(page.locator(".article-head h1")).to_have_text("Visualising Statistical Data")
                        source=".prose > p:nth-of-type(3) a"
                        exempt(source)
                        expect(page.locator(source)).to_have_text("The Datasaurus Dozen — Matejka & Fitzmaurice (2017)")
                        reference_navigation(source,U07_SOURCE)
                    else:
                        expect(page.locator(".prose > p:first-child em")).to_have_text(
                            ["Utdari, a regional pungmul style","pungmul, traditional Korean folk percussion"])
                        for index in (1,2):
                            select_copy(page,f".prose > p:first-child em:nth-of-type({index})",not baseline)
                        expect(page.locator(".prose ul li")).to_have_count(4)
                        for index in range(1,5):
                            for suffix in (""," a"," a em:first-of-type"):
                                exempt(f".prose ul li:nth-child({index})"+suffix)
                        source=".prose ul li:last-child a"
                        reference_navigation(source,"https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART001203784")
                    print(f"Phase 4C {article} {version}: exact {len(protected)} prose boundaries, exempt content and article-specific navigation verified",flush=True)

    @unittest.skipUnless(ENGINE == "firefox", "isolated Firefox resource-link history diagnostics")
    def test_14_u17_firefox_affected_width_history_diagnostics(self):
        # Retain all same-document, independent same-version and
        # baseline/pilot comparisons in BOTH fresh and explicitly visited
        # contexts. Other than the verified colour transition, discrepancies fail.
        for width in (390,1280):
            with self.subTest(width=width):
                self.check_u17_firefox_resource_link_diagnostics(width)

    def test_15_u17_link_exception_rejects_unrelated_pixel_changes(self):
        # In-memory synthetic PNGs exercise the precise pixel gate in every
        # browser. The approved exception is never a rectangular pixel mask.
        size,bounds=U17_FIREFOX_LINK_EXCEPTION[320]
        context=self.browser.new_context()
        try:
            page=context.new_page()
            pngs=page.evaluate("""({size,bounds})=>{
              const render=(visited,variant)=>{
                const c=document.createElement('canvas');c.width=size[0];c.height=size[1];
                const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,...size);
                const fg=visited?[89,65,117]:[23,86,65];
                const points=[];
                for(let y=bounds[1];y<bounds[1]+5;y++)
                  for(let x=bounds[0];x<=bounds[2];x++)points.push([x,y]);
                for(let x=bounds[0];x<bounds[0]+49;x++)points.push([x,bounds[3]]);
                points.forEach(([x,y],i)=>{
                  if(variant==='missing'&&i===0)return;
                  const alpha=i<97?255:128;
                  const rgb=fg.map(v=>Math.round((v*alpha+255*(255-alpha))/255));
                  ctx.fillStyle='rgb('+rgb.join(',')+')';ctx.fillRect(x,y,1,1);
                });
                if(variant==='outside'){ctx.fillStyle='#000';ctx.fillRect(0,0,1,1);}
                if(variant==='wrong-colour'){ctx.fillStyle='#ff0000';ctx.fillRect(bounds[0],bounds[1],1,1);}
                if(variant==='wrong-coverage'){ctx.fillStyle='#eeeeee';ctx.fillRect(bounds[0],bounds[1],1,1);}
                return c.toDataURL('image/png').split(',')[1];
              };
              return {green:render(false,''),purple:render(true,''),
                outside:render(true,'outside'),wrongColour:render(true,'wrong-colour'),
                wrongCoverage:render(true,'wrong-coverage'),missing:render(true,'missing')};
            }""",{"size":size,"bounds":bounds})
        finally:
            context.close()
        pngs={key:base64.b64decode(value) for key,value in pngs.items()}
        for first,second,unvisited_first in (("green","purple",True),("purple","green",False)):
            result=self.u17_firefox_link_pixel_diff(pngs[first],pngs[second],size,bounds,unvisited_first)
            self.assertTrue(result["allowed"],result)
            self.assertEqual(1174,result["differingPixels"])
        for variant in ("outside","wrongColour","wrongCoverage","missing"):
            with self.subTest(variant=variant):
                result=self.u17_firefox_link_pixel_diff(pngs["green"],pngs[variant],size,bounds,True)
                self.assertFalse(result["allowed"],variant+" unexpectedly accepted")
        print("U17 link exception guard: both documented colour directions accepted; outside-region, wrong-colour, wrong-coverage and missing-glyph pixel changes rejected",flush=True)

    def test_16_phase4d_boundaries_figures_downloads_and_references(self):
        # Every direct paragraph is checked individually. Reference paragraphs,
        # all figure elements, download links and the reproduction command
        # retain their original selectable text and normal interactions.
        for article,total in (("U09",14),("U10",26),("U11",10)):
            protected=SPECS[article][1]
            for baseline in (True,False):
                version="baseline" if baseline else "pilot"
                with self.subTest(article=article,version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                    self.open(page,article)
                    expect(page.locator(".prose > p")).to_have_count(total)
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                    def exempt(selector):
                        loc=page.locator(selector)
                        expect(loc).to_have_count(1)
                        self.assertIsNone(loc.get_attribute("data-moon-protect"))
                        self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                        self.assertIn(common.select_style(loc),("auto","text","all"))
                        select_copy(page,selector,False)
                    for index in range(1,total+1):
                        selector=f".prose > p:nth-of-type({index})"
                        loc=page.locator(selector)
                        active=not baseline and index<=protected
                        if active:
                            expect(loc).to_have_attribute("data-moon-protect","text")
                            expect(loc).to_have_attribute("data-moon-protection-unit","active")
                            self.assertEqual("none",common.select_style(loc))
                            select_copy(page,selector,True)
                        else:
                            exempt(selector)
                    for selector in ("a.back",".article-end a"):
                        expect(page.locator(selector)).to_have_attribute("href","updates.html#"+article)
                        exempt(selector)
                    for index,urls in PHASE4D_REFERENCES[article]:
                        ref=f".prose > p:nth-of-type({index})"
                        exempt(ref)
                        exempt(ref+" em")
                        expect(page.locator(ref+" a")).to_have_count(len(urls))
                        for number,url in enumerate(urls,1):
                            selector=ref+f" a:nth-of-type({number})"
                            exempt(selector)
                            expect(page.locator(selector)).to_have_attribute("href",url)
                    if article=="U09":
                        emphasis=".prose > p:nth-of-type(2) em"
                        expect(page.locator(emphasis)).to_have_text("Journal of Chemical Education")
                        select_copy(page,emphasis,not baseline)
                    if article=="U11":
                        emphasis=".prose > p:first-child em"
                        expect(page.locator(emphasis)).to_have_text("Suspending Damage")
                        select_copy(page,emphasis,not baseline)
                        expect(page.locator(".prose > p:last-child em")).to_have_text("Ghostly matters: Haunting and the sociological imagination")
                    if article=="U10":
                        exempt(".prose > p:nth-of-type(23)")
                        exempt(".resource-link")
                        exempt(".resource-link code")
                        expect(page.locator(".resource-link code")).to_have_text("python analyse.py")
                        expect(page.locator(".prose > p:nth-of-type(23) a")).to_have_count(3)
                        for number,(asset,blob,label) in enumerate(U10_DOWNLOADS,1):
                            selector=f".prose > p:nth-of-type(23) a:nth-of-type({number})"
                            exempt(selector)
                            link=page.locator(selector)
                            expect(link).to_have_attribute("href",asset)
                            expect(link).to_have_attribute("download","")
                            expect(link).to_have_text(label)
                            link.focus();expect(link).to_be_focused()
                            with page.expect_download() as event:
                                link.press("Enter")
                            download=event.value
                            self.assertEqual(Path(asset).name,download.suggested_filename)
                            self.assertIsNone(download.failure())
                            self.assertEqual(blob,common.blob_hash(download.path().read_bytes()))
                            self.assertEqual(self.origin+"/"+path_for(article),page.url)
                            print(f"Phase 4D U10 {version}: actual keyboard download {asset} exact Git blob {blob}",flush=True)
                    if article in PHASE4D_FIGURES:
                        expect(page.locator(".moon-format figure")).to_have_count(len(PHASE4D_FIGURES[article]))
                        for asset,_,alt,title,desc,note in PHASE4D_FIGURES[article]:
                            selector=f'.moon-format figure:has(img[src="{asset}"])'
                            fig=page.locator(selector)
                            expect(fig).to_have_count(1)
                            for suffix in (" .figure-number"," .figure-title"," .figure-note"," .figure-note em"," .figure-full-size a"):
                                exempt(selector+suffix)
                            expect(fig.locator("img")).to_have_attribute("alt",alt)
                            self.assertTrue(fig.locator("img").evaluate("el=>el.complete&&el.naturalWidth>0&&el.naturalHeight>0"))
                            expect(fig.locator(".figure-note")).to_contain_text(note)
                            link=fig.locator(".figure-full-size a")
                            expect(link).to_have_attribute("href",asset)
                            link.focus();expect(link).to_be_focused()
                            link.press("Enter")
                            self.assertEqual(self.origin+"/"+asset,page.url)
                            expect(page.locator("svg")).to_have_attribute("role","img")
                            expect(page.locator("svg")).to_have_attribute("aria-labelledby","figure-title figure-desc")
                            expect(page.locator("#figure-title")).to_have_text(title)
                            expect(page.locator("#figure-desc")).to_contain_text(desc)
                            expect(page.locator(ACTIVE)).to_have_count(0)
                            self.open(page,article)
                            expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                            print(f"Phase 4D {article} {version}: full-size accessible figure {asset} verified",flush=True)
                    # Verify ordinary keyboard navigation for one reference per
                    # article. Only a local intercepted response is used; no
                    # third-party requests or availability claims.
                    index,urls=PHASE4D_REFERENCES[article][0]
                    url=urls[0]
                    selector=f".prose > p:nth-of-type({index}) a:first-of-type"
                    link=page.locator(selector)
                    expect(link).to_have_attribute("href",url)
                    intercepted=[]
                    def intercept(route):
                        intercepted.append((route.request.method,route.request.url))
                        route.fulfill(status=200,content_type="text/html",
                            body='<html><head><title>Local source fixture</title></head><body><main id="source-fixture">Local source fixture</main></body></html>')
                    page.route(url,intercept)
                    link.focus();expect(link).to_be_focused()
                    link.press("Enter")
                    expect(page.locator("#source-fixture")).to_have_text("Local source fixture")
                    self.assertEqual(url,page.url)
                    self.assertEqual([("GET",url)],intercepted)
                    expect(page.locator(ACTIVE)).to_have_count(0)
                    print(f"Phase 4D {article} {version}: exact {protected} prose boundaries, exempt content and article-specific navigation verified",flush=True)


    def test_17_phase4e_boundaries_figures_activity_and_references(self):
        for article,total in (("U12",3),("U14",8),("U15",8)):
            protected=SPECS[article][1]
            for baseline in (True,False):
                version="baseline" if baseline else "pilot"
                with self.subTest(article=article,version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                    self.open(page,article)
                    expect(page.locator(".prose > p")).to_have_count(total)
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                    def exempt(selector):
                        loc=page.locator(selector)
                        expect(loc).to_have_count(1)
                        self.assertIsNone(loc.get_attribute("data-moon-protect"))
                        self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                        self.assertIn(common.select_style(loc),("auto","text","all"))
                        select_copy(page,selector,False)
                    for index in range(1,total+1):
                        selector=f".prose > p:nth-of-type({index})"
                        loc=page.locator(selector)
                        if not baseline and index<=protected:
                            expect(loc).to_have_attribute("data-moon-protect","text")
                            expect(loc).to_have_attribute("data-moon-protection-unit","active")
                            self.assertEqual("none",common.select_style(loc))
                            select_copy(page,selector,True)
                        else:
                            exempt(selector)
                    for selector in ("a.back",".article-end a"):
                        expect(page.locator(selector)).to_have_attribute("href","updates.html#"+article)
                        exempt(selector)
                    emphasis={"U12":((1,"Suspending Damage"),),
                              "U14":((1,"National Institute of Ecology"),(4,"Naturing")),
                              "U15":((3,"Octopus bimaculoides"),)}[article]
                    for index,label in emphasis:
                        selector=f".prose > p:nth-of-type({index}) em"
                        expect(page.locator(selector)).to_have_text(label)
                        select_copy(page,selector,not baseline)
                    if article in PHASE4E_FIGURES:
                        asset,_,alt,title,desc,note=PHASE4E_FIGURES[article]
                        expect(page.locator(".moon-format figure")).to_have_count(1)
                        selector=f'.moon-format figure:has(img[src="{asset}"])'
                        fig=page.locator(selector)
                        expect(fig).to_have_count(1)
                        for suffix in (" .figure-number"," .figure-title"," .figure-note"," .figure-note em"," .figure-full-size a"):
                            exempt(selector+suffix)
                        expect(fig.locator("img")).to_have_attribute("alt",alt)
                        self.assertTrue(fig.locator("img").evaluate("el=>el.complete&&el.naturalWidth>0&&el.naturalHeight>0"))
                        expect(fig.locator(".figure-note")).to_contain_text(note)
                        link=fig.locator(".figure-full-size a")
                        expect(link).to_have_attribute("href",asset)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        self.assertEqual(self.origin+"/"+asset,page.url)
                        expect(page.locator("svg")).to_have_attribute("role","img")
                        expect(page.locator("svg")).to_have_attribute("aria-labelledby","t d")
                        expect(page.locator("#t")).to_have_text(title)
                        expect(page.locator("#d")).to_contain_text(desc)
                        expect(page.locator(ACTIVE)).to_have_count(0)
                        self.open(page,article)
                        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                        print(f"Phase 4E {article} {version}: full-size accessible figure {asset} verified",flush=True)
                    if article=="U14":
                        expect(page.locator(".prose ul li")).to_have_count(3)
                        for number,url in enumerate(U14_SOURCES,1):
                            selector=f".prose ul li:nth-child({number})"
                            exempt(selector)
                            exempt(selector+" a")
                            expect(page.locator(selector+" a")).to_have_attribute("href",url)
                            expect(page.locator(selector+" em")).to_have_count((2,2,1)[number-1])
                            for index in range(1,(2,2,1)[number-1]+1):
                                exempt(selector+f" em:nth-of-type({index})")
                        exempt(".resource-link")
                        exempt(".resource-link a")
                        activity_link=page.locator(".resource-link a")
                        expect(activity_link).to_have_attribute("href",U14_ACTIVITY)
                        expect(activity_link).to_have_text(U14_ACTIVITY_LABEL)
                        activity_link.focus();expect(activity_link).to_be_focused()
                        activity_link.press("Enter")
                        self.assertEqual(self.origin+"/"+U14_ACTIVITY,page.url)
                        expect(page.locator("h1")).to_have_text("School glass and bird conservation / 학교 유리창과 조류 보호")
                        expect(page.locator("meta[name=robots]")).to_have_attribute("content","noindex,follow")
                        expect(page.locator(ACTIVE)).to_have_count(0)
                        expect(page.locator("[data-moon-protect]")).to_have_count(0)
                        self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection"))
                        expect(page.locator("main ol li")).to_have_count(4)
                        expect(page.locator("main ul li")).to_have_count(3)
                        table=page.locator("table")
                        expect(table.locator("thead th")).to_have_text([
                            "Site code / 위치 번호","Transparency / 투명성","Reflections / 반사",
                            "Nearby vegetation / 주변 식생","Existing markings / 기존 무늬",
                            "Evidence and uncertainty / 근거와 불확실성"])
                        expect(table.locator("tbody tr")).to_have_count(5)
                        expect(table.locator("tbody td")).to_have_count(30)
                        expect(table.locator("tbody tr td:first-child")).to_have_text(["A","B","C","D","E"])
                        region=page.get_by_role("region",name="Glass surface observation record / 유리면 관찰 기록표")
                        expect(region).to_have_attribute("tabindex","0")
                        region.focus();expect(region).to_be_focused()
                        scroll=region.evaluate("el=>{const d=[el.clientWidth,el.scrollWidth];el.scrollLeft=el.scrollWidth;return [...d,el.scrollLeft]}")
                        self.assertGreater(scroll[1],scroll[0]);self.assertGreater(scroll[2],0)
                        for selector in (".table-title","table th:first-child","table tbody tr:first-child td:first-child",
                                         "main article > p:first-of-type","main ol li:first-child"):
                            exempt(selector)
                        back=page.locator("a.back")
                        expect(back).to_have_attribute("href","../../update-u14.html")
                        back.focus();expect(back).to_be_focused()
                        back.press("Enter")
                        self.assertEqual(self.origin+"/"+path_for(article),page.url)
                        wait_article(page,article)
                        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                        print(f"Phase 4E U14 {version}: bilingual activity navigation, 6 headings, 30 cells, copying, keyboard focus and table overflow verified",flush=True)
                        selector=".prose ul li:first-child a"
                        url=U14_SOURCES[0]
                    else:
                        exempt(".prose > p:last-child")
                        selector=".prose > p:last-child a"
                        exempt(selector)
                        if article=="U12":
                            url=U12_SOURCE
                            expect(page.locator(selector)).to_have_text("Reel Works — A Girl Like Me")
                        else:
                            url=U15_SOURCE
                            exempt(selector+" em")
                            expect(page.locator(selector+" em")).to_have_text("Cell")
                    # Use the ordinary keyboard action with a local fixture response,
                    # preserving the exact external destination without requesting it.
                    link=page.locator(selector)
                    expect(link).to_have_attribute("href",url)
                    intercepted=[]
                    def intercept(route):
                        intercepted.append((route.request.method,route.request.url))
                        route.fulfill(status=200,content_type="text/html",
                            body='<html><head><title>Local source fixture</title></head><body><main id="source-fixture">Local source fixture</main></body></html>')
                    page.route(url,intercept)
                    link.focus();expect(link).to_be_focused()
                    link.press("Enter")
                    expect(page.locator("#source-fixture")).to_have_text("Local source fixture")
                    self.assertEqual(url,page.url)
                    self.assertEqual([("GET",url)],intercepted)
                    expect(page.locator(ACTIVE)).to_have_count(0)
                    print(f"Phase 4E {article} {version}: exact {protected} prose boundaries, exempt content and article-specific navigation verified",flush=True)


    def test_18_phase4f_boundaries_figure_and_references(self):
        article="U16"
        protected=SPECS[article][1]
        for baseline in (True,False):
            version="baseline" if baseline else "pilot"
            with self.subTest(version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                self.open(page,article)
                expect(page.locator(".prose > p")).to_have_count(17)
                expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                def exempt(selector):
                    loc=page.locator(selector)
                    expect(loc).to_have_count(1)
                    self.assertIsNone(loc.get_attribute("data-moon-protect"))
                    self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                    self.assertIn(common.select_style(loc),("auto","text","all"))
                    select_copy(page,selector,False)
                for index in range(1,18):
                    selector=f".prose > p:nth-of-type({index})"
                    loc=page.locator(selector)
                    if baseline:
                        exempt(selector)
                    else:
                        expect(loc).to_have_attribute("data-moon-protect","text")
                        expect(loc).to_have_attribute("data-moon-protection-unit","active")
                        self.assertEqual("none",common.select_style(loc))
                        select_copy(page,selector,True)
                emphasis=".prose > p:nth-of-type(2) em"
                expect(page.locator(emphasis)).to_have_text("Youth 4 Climate Action")
                select_copy(page,emphasis,not baseline)
                expect(page.locator(".prose > h2")).to_have_text(list(U16_HEADINGS))
                for index in range(1,5):
                    exempt(f".prose > h2:nth-of-type({index})")
                for selector in ("a.back",".article-end a"):
                    expect(page.locator(selector)).to_have_attribute("href","updates.html#U16")
                    exempt(selector)
                expect(page.locator(".moon-format figure")).to_have_count(1)
                fig=page.locator(".moon-format figure")
                for suffix in (".figure-number",".figure-title",".figure-note",".figure-note em",".figure-full-size a"):
                    exempt(".moon-format figure "+suffix)
                expect(fig.locator(".figure-title")).to_have_text("Hypothetical carbon dioxide emissions reduction pathways")
                expect(fig.locator("img")).to_have_attribute("src",U16_FIGURE)
                expect(fig.locator("img")).to_have_attribute("alt",U16_FIGURE_ALT)
                self.assertTrue(fig.locator("img").evaluate("el=>el.complete&&el.naturalWidth>0&&el.naturalHeight>0"))
                expect(fig.locator(".figure-note")).to_contain_text(U16_NOTE)
                expect(fig.locator(".figure-note")).to_contain_text("The hatched area represents additional cumulative emissions associated with delayed reductions.")
                link=fig.locator(".figure-full-size a")
                expect(link).to_have_attribute("href",U16_FIGURE)
                link.focus();expect(link).to_be_focused()
                link.press("Enter")
                self.assertEqual(self.origin+"/"+U16_FIGURE,page.url)
                expect(page.locator("svg")).to_have_attribute("role","img")
                expect(page.locator("svg")).to_have_attribute("aria-labelledby","figure-title figure-desc")
                expect(page.locator("#figure-title")).to_have_text("Hypothetical emissions reduction pathways")
                expect(page.locator("#figure-desc")).to_contain_text("Neither represents actual Korean targets.")
                expect(page.locator(ACTIVE)).to_have_count(0)
                self.open(page,article)
                expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                print(f"Phase 4F U16 {version}: full-size accessible illustrative emissions figure verified",flush=True)
                expect(page.locator(".prose ul li")).to_have_count(3)
                for number,(url,label,glosses) in enumerate(U16_REFERENCES,1):
                    selector=f".prose ul li:nth-child({number})"
                    exempt(selector)
                    exempt(selector+" a")
                    link=page.locator(selector+" a")
                    expect(link).to_have_attribute("href",url)
                    expect(link).to_have_text(label)
                    expect(link.locator("em")).to_have_count(len(glosses))
                    for index,gloss in enumerate(glosses,1):
                        item=selector+f" em:nth-of-type({index})"
                        exempt(item)
                        expect(page.locator(item)).to_have_text(gloss)
                    # Actual keyboard navigation to the exact URL, intercepted
                    # by a local fixture. No third-party requests or writes.
                    intercepted=[]
                    def intercept(route):
                        intercepted.append((route.request.method,route.request.url))
                        route.fulfill(status=200,content_type="text/html",
                            body='<html><head><title>Local source fixture</title></head><body><main id="source-fixture">Local source fixture</main></body></html>')
                    page.route(url,intercept)
                    link.focus();expect(link).to_be_focused()
                    link.press("Enter")
                    expect(page.locator("#source-fixture")).to_have_text("Local source fixture")
                    self.assertEqual(url,page.url)
                    self.assertEqual([("GET",url)],intercepted)
                    expect(page.locator(ACTIVE)).to_have_count(0)
                    page.unroute(url,intercept)
                    self.open(page,article)
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                    print(f"Phase 4F U16 {version}: exact keyboard reference navigation {url}",flush=True)
                print(f"Phase 4F U16 {version}: exact {protected} prose boundaries, four headings, figure, three references and bilingual glosses verified",flush=True)

    def test_19_phase5b_exact_boundaries_emphasis_and_resources(self):
        for article,references in PHASE5_REFERENCES.items():
            _,protected,date=SPECS[article]
            for baseline in (True,False):
                version="baseline" if baseline else "pilot"
                with self.subTest(article=article,version=version),self.page(article,baseline=baseline,width=390) as (page,_):
                    self.open(page,article)
                    expect(page.locator(".prose > p")).to_have_count(protected)
                    expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                    expect(page.locator(".article-head h1")).to_have_text(PHASE5_TITLES[article])
                    expect(page.locator(".entry-date time")).to_have_attribute("datetime",date)
                    def exempt(selector):
                        loc=page.locator(selector)
                        expect(loc).to_have_count(1)
                        self.assertIsNone(loc.get_attribute("data-moon-protect"))
                        self.assertIsNone(loc.get_attribute("data-moon-protection-unit"))
                        self.assertIn(common.select_style(loc),("auto","text","all"))
                        select_copy(page,selector,False)
                    for index in range(1,protected+1):
                        selector=f".prose > p:nth-of-type({index})"
                        loc=page.locator(selector)
                        if baseline:
                            exempt(selector)
                        else:
                            expect(loc).to_have_attribute("data-moon-protect","text")
                            expect(loc).to_have_attribute("data-moon-protection-unit","active")
                            self.assertEqual("none",common.select_style(loc))
                            select_copy(page,selector,True)
                    expect(page.locator(".prose > p em")).to_have_count(len(PHASE5_EMPHASIS[article]))
                    for index,word in PHASE5_EMPHASIS[article]:
                        selector=f".prose > p:nth-of-type({index}) em"
                        expect(page.locator(selector)).to_have_text(word)
                        self.assertIsNone(page.locator(selector).get_attribute("data-moon-protect"))
                        select_copy(page,selector,not baseline)
                    for selector in (".article-head h1",".entry-date",".entry-category",".prose > h2"):
                        exempt(selector)
                    expect(page.locator(".prose > h2")).to_have_text("Resources")
                    for selector in ("a.back",".article-end a"):
                        expect(page.locator(selector)).to_have_attribute("href","updates.html#"+article)
                        exempt(selector)
                    expect(page.locator(".prose ul li")).to_have_count(len(references))
                    expect(page.locator(".prose ul li a")).to_have_count(len(references))
                    for index,(url,label) in enumerate(references,1):
                        item=f".prose ul li:nth-child({index})"
                        exempt(item)
                        exempt(item+" a")
                        link=page.locator(item+" a")
                        expect(link).to_have_attribute("href",url)
                        expect(link).to_have_text(label)
                        # Real keyboard navigation to the precise URL, with
                        # a local response; no external requests/public writes.
                        intercepted=[]
                        def intercept(route):
                            intercepted.append((route.request.method,route.request.url))
                            route.fulfill(status=200,content_type="text/html",
                                body='<html><head><title>Local source fixture</title></head><body><main id="source-fixture">Local source fixture</main></body></html>')
                        page.route(url,intercept)
                        link.focus();expect(link).to_be_focused()
                        link.press("Enter")
                        expect(page.locator("#source-fixture")).to_have_text("Local source fixture")
                        self.assertEqual(url,page.url)
                        self.assertEqual([("GET",url)],intercepted)
                        expect(page.locator(ACTIVE)).to_have_count(0)
                        page.unroute(url,intercept)
                        self.open(page,article)
                        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else protected)
                        print(f"Phase 5B {article} {version}: exact keyboard resource navigation {url}",flush=True)
                    print(f"Phase 5B {article} {version}: exact {protected} narrative paragraphs, metadata, {len(references)} resource links and preserved emphasis verified",flush=True)


    # Phase 6B: the original feed is a second independent negative control.
    # Do not change the permanent unprotected article or historic article
    # acceptance criteria. Any genuine feed-only failure must stop expansion.
    def open_feed(self, page, suffix=""):
        page.goto(self.origin+"/updates.html"+suffix,wait_until="load")
        page.evaluate("document.fonts.ready")
        page.locator("#U10 figure img").evaluate(
            "async el => {await el.decode();if(!el.complete||!el.naturalWidth||!el.naturalHeight)throw Error('Feed figure missing')}")

    def assert_feed_view(self, page, expected, marked, baseline=False):
        page.wait_for_function("""expected=>JSON.stringify([...document.querySelectorAll('.feed > article:not([hidden])')].map(e=>e.id))===JSON.stringify(expected)""",arg=expected)
        self.assertEqual(expected,page.locator(".feed > article:not([hidden])").evaluate_all("els=>els.map(el=>el.id)"))
        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else 30)
        expect(page.locator(".feed > article:not([hidden]) "+ACTIVE)).to_have_count(0 if baseline else marked)
        if not baseline:
            expect(page.locator("html")).to_have_attribute("data-moon-content-protection-active","true")

    def test_20_feed_exact_source_and_boundaries(self):
        self.assertEqual(common.FEED_ORIGINAL_BLOB,common.blob_hash(self.source["FEED"][1]))
        for baseline in (True,False):
            with self.subTest(baseline=baseline),self.page("FEED",baseline=baseline) as (page,_):
                self.open_feed(page,"?perPage=20")
                expect(page.locator(".feed > article")).to_have_count(20)
                expect(page.locator(".feed > article > .prose > p")).to_have_count(33)
                expect(page.locator(".feed > article > header h2 a")).to_have_count(20)
                expect(page.locator(".feed > article > .read-link a")).to_have_count(13)
                expect(page.locator(".feed > article > .prose a")).to_have_count(7)
                expect(page.locator(".feed figure")).to_have_count(1)
                expect(page.locator("#U10 figure img")).to_have_attribute("src","assets/updates/pisa-notebook/scatter.svg")
                expect(page.locator("#U10 figure img")).to_have_attribute("alt","Scatter plot of environmental science scores and reported participation; overall r = −.503.")
                expect(page.locator("[data-moon-protect]")).to_have_count(0 if baseline else 30)
                expect(page.locator(ACTIVE)).to_have_count(0 if baseline else 30)
                for article,n in common.FEED_MARKS.items():
                    prefix="#"+article+" > .prose > p"
                    paras=page.locator(prefix)
                    expected=n+(1 if article in ("U07","U12","U17") else 0)
                    expect(paras).to_have_count(expected)
                    for i in range(1,expected+1):
                        selector=prefix+f":nth-of-type({i})"
                        el=page.locator(selector)
                        protected=not baseline and i<=n
                        self.assertEqual("text" if protected else None,el.get_attribute("data-moon-protect"),selector)
                        self.assertEqual("active" if protected else None,el.get_attribute("data-moon-protection-unit"),selector)
                        if protected:
                            self.assertEqual("none",common.select_style(el),selector)
                        else:
                            self.assertIn(common.select_style(el),("auto","text","all"),selector)
                        select_copy(page,selector,protected)
                # All visible links, metadata, header and figure text remain exempt.
                selectors=("main > header .archive-note",".feed > article > header h2 a",
                           ".feed > article > header .meta",".feed > article > .read-link a",
                           ".feed > article > .prose a","#U10 .figure-title","#U10 .figure-note")
                for selector in selectors:
                    for index,el in enumerate(page.locator(selector).all()):
                        self.assertIsNone(el.get_attribute("data-moon-protection-unit"),selector)
                        self.assertIn(common.select_style(el),("auto","text","all"),selector)
                        el.evaluate("""el=>{const r=document.createRange();r.selectNodeContents(el);
                            const s=getSelection();s.removeAllRanges();s.addRange(r)}""")
                        self.assertFalse(common.prevented(page),f"{selector}[{index}]")
                expect(page.locator("header [data-moon-protect],figure [data-moon-protect],nav [data-moon-protect],.updates-toolbar [data-moon-protect],.updates-pager [data-moon-protect],a[data-moon-protect]")).to_have_count(0)
                if baseline:
                    self.assertIsNone(page.locator("html").get_attribute("data-moon-content-protection-active"))
                print(f"Feed {'baseline' if baseline else 'pilot'}: exact original blob, 33 paragraphs, all marked and exempt boundaries",flush=True)

    def test_21_feed_pagination_filters_history_navigation(self):
        order=["U20","U19","U18","U05","U03","U17","U02","U13","U06","U10",
               "U08","U01","U12","U11","U04","U16","U14","U09","U15","U07"]
        categories={
            "Society & Culture":(["U20","U19","U06","U08","U01","U12","U16","U14"],16),
            "Science & Research":(["U18","U02","U13","U10","U11","U04","U15"],7),
            "Teaching & Projects":(["U05","U03","U17","U09","U07"],7),
            "All":(order,30)}
        for baseline in (True,False):
            with self.subTest(baseline=baseline),self.page("FEED",baseline=baseline) as (page,_):
                self.open_feed(page,"?perPage=10")
                self.assert_feed_view(page,order[:10],15,baseline)
                expect(page.locator("#updates-range")).to_have_text("Showing 1–10 of 20")
                expect(page.get_by_role("button",name="Previous page")).to_be_disabled()
                page.get_by_role("button",name="Next page").focus()
                page.keyboard.press("Enter")
                self.assert_feed_view(page,order[10:],15,baseline)
                expect(page.locator("#updates-range")).to_have_text("Showing 11–20 of 20")
                expect(page.get_by_role("button",name="Page 2")).to_have_attribute("aria-current","page")
                expect(page.get_by_role("button",name="Next page")).to_be_disabled()
                expect(page.locator("#updates-toolbar")).to_be_focused()
                self.assertIn("page=2",urlsplit(page.url).query)
                page.go_back()
                self.assert_feed_view(page,order[:10],15,baseline)
                page.go_forward()
                self.assert_feed_view(page,order[10:],15,baseline)
                for size in (20,50,100,10):
                    page.locator("#updates-page-size").select_option(str(size))
                    self.assert_feed_view(page,order if size!=10 else order[:10],30 if size!=10 else 15,baseline)
                    self.assertIn("perPage="+str(size),urlsplit(page.url).query)
                    self.assertEqual(str(size),page.evaluate("localStorage.getItem('moon-updates-page-size')"))
                for category,(entries,count) in categories.items():
                    if category=="All":
                        page.locator("#updates-page-size").select_option("20")
                    page.locator(".filters button").filter(has_text=category).click()
                    self.assert_feed_view(page,entries,count,baseline)
                    expect(page.locator(".filters button[aria-pressed='true']")).to_have_text(category)
                    expect(page.locator("#updates-range")).to_have_text(f"Showing 1–{len(entries)} of {len(entries)}")
                    expect(page.locator("#filter-status")).to_have_text(f"Showing 1–{len(entries)} of {len(entries)}")
                self.open_feed(page,"?perPage=10&category=Science%20%26%20Research#U12")
                self.assert_feed_view(page,categories["Society & Culture"][0],16,baseline)
                expect(page.locator("#U12")).to_be_visible()
                expect(page.locator(".filters button[aria-pressed='true']")).to_have_text("Society & Culture")
                # Query-string page size overrides, but does not rewrite, the
                # stored preference. The article's href has only a hash, so
                # returning after the explicit 10 override uses stored 20.
                self.assertEqual("20",page.evaluate("localStorage.getItem('moon-updates-page-size')"))
                self.open_feed(page,"?perPage=10#U07")
                expect(page.locator("#updates-page-size")).to_have_value("10")
                self.assertEqual("20",page.evaluate("localStorage.getItem('moon-updates-page-size')"))
                self.assert_feed_view(page,order[10:],15,baseline)
                expect(page.locator("#U07")).to_be_visible()
                page.locator("#U07 header h2 a").press("Enter")
                self.assertEqual("/update-u07.html",urlsplit(page.url).path)
                expect(page.locator(ACTIVE)).to_have_count(2)
                page.locator("a.back").click()
                self.assertEqual(("/updates.html","U07"),(urlsplit(page.url).path,urlsplit(page.url).fragment))
                expect(page.locator("#U07")).to_be_visible()
                expect(page.locator("#updates-page-size")).to_have_value("20")
                self.assert_feed_view(page,order,30,baseline)
                expect(page.locator("#updates-range")).to_have_text("Showing 1–20 of 20")
                self.assertEqual("20",page.evaluate("localStorage.getItem('moon-updates-page-size')"))
                print(f"Feed baseline={baseline}: query override 10, persisted return 20",flush=True)

                # Establish actual preference 10 through the visitor's control,
                # then exercise the second-page return again with saved 10.
                page.locator("#updates-page-size").select_option("10")
                self.assertEqual("10",page.evaluate("localStorage.getItem('moon-updates-page-size')"))
                self.open_feed(page,"?perPage=10#U07")
                self.assert_feed_view(page,order[10:],15,baseline)
                page.locator("#U07 header h2 a").press("Enter")
                self.assertEqual("/update-u07.html",urlsplit(page.url).path)
                expect(page.locator(ACTIVE)).to_have_count(2)
                page.locator("a.back").click()
                self.assertEqual(("/updates.html","U07"),(urlsplit(page.url).path,urlsplit(page.url).fragment))
                expect(page.locator("#U07")).to_be_visible()
                expect(page.locator("#updates-page-size")).to_have_value("10")
                self.assert_feed_view(page,order[10:],15,baseline)
                expect(page.locator("#updates-range")).to_have_text("Showing 11–20 of 20")
                print(f"Feed baseline={baseline}: persisted 10 returns to page 2",flush=True)
                print(f"Feed {'baseline' if baseline else 'pilot'}: paging, filters, history, hash routing, keyboard and return navigation",flush=True)

    def test_22_feed_hidden_entries_do_not_block_exempt_selection(self):
        # A DOM range can traverse hidden article nodes even though no hidden
        # text is painted or included in the visitor's selection. Compare the
        # exact same range on the original feed and the protected feed.
        select_exempt_range = """()=>{
          const a=document.querySelector('#U12 .prose a'),b=document.querySelector('#U16 h2 a');
          const r=document.createRange();r.setStart(a.firstChild,0);r.setEnd(b.firstChild,b.firstChild.length);
          const s=getSelection();s.removeAllRanges();s.addRange(r);
          return {text:s.toString(),hidden:[...document.querySelectorAll('.feed > article[hidden]')].filter(e=>r.intersectsNode(e)).map(e=>e.id),
                  units:[...document.querySelectorAll('[data-moon-protection-unit=active]')].filter(e=>r.intersectsNode(e)).map(e=>({id:e.closest('article').id,rects:e.getClientRects().length})),
                  startVisible:a.getClientRects().length>0,endVisible:b.getClientRects().length>0};
        }"""
        for width in (390,1280):
            results={}
            for baseline in (True,False):
                with self.page("FEED",baseline=baseline,width=width) as (page,_):
                    self.open_feed(page,"?perPage=10")
                    page.locator(".filters button").filter(has_text="Society & Culture").click()
                    state=page.evaluate(select_exempt_range)
                    print(f"Feed hidden range initial {ENGINE}/{width}/baseline={baseline}: {json.dumps(state,ensure_ascii=False)}",flush=True)
                    self.assertEqual(["U11","U04"],state["hidden"])
                    self.assertTrue(state["startVisible"] and state["endVisible"])
                    self.assertIn("Reel Works",state["text"])
                    self.assertIn("Youth Climate Litigation in Korea",state["text"])
                    self.assertNotIn("There is an account in Eve Tuck",state["text"])
                    self.assertNotIn("One of the difficulties I have encountered",state["text"])
                    self.assertEqual([] if baseline else [{"id":"U11","rects":0},{"id":"U04","rects":0}],state["units"])
                    state["blocked"]=common.prevented(page)
                    if ENGINE=="chromium":
                        page.bring_to_front()
                        page.evaluate("navigator.clipboard.writeText('unchanged sentinel')")
                        page.evaluate(select_exempt_range)
                        page.keyboard.press("Control+c")
                        state["clipboard"]=page.evaluate("navigator.clipboard.readText()")
                    results[baseline]=state
                    print(f"Feed hidden-range {ENGINE}/{width}/baseline={baseline}: {json.dumps(state,ensure_ascii=False)}",flush=True)

                    # Use the actual show/filter controls to reveal both
                    # previously hidden paragraphs. Verify they remain active
                    # and block mixed selections immediately once rendered.
                    page.locator("#updates-page-size").select_option("20")
                    page.locator(".filters button[data-filter='All']").click()
                    expect(page.locator("#U11")).to_be_visible()
                    expect(page.locator("#U04")).to_be_visible()
                    shown=page.evaluate(select_exempt_range)
                    self.assertEqual([],shown["hidden"])
                    self.assertEqual([] if baseline else ["U11","U04"],[u["id"] for u in shown["units"]])
                    self.assertTrue(all(u["rects"]>0 for u in shown["units"]))
                    shown["blocked"]=common.prevented(page)
                    self.assertEqual(not baseline,shown["blocked"],"Previously hidden, now visible prose must be protected")
                    if ENGINE=="chromium":
                        page.evaluate("navigator.clipboard.writeText('shown sentinel')")
                        page.evaluate(select_exempt_range)
                        page.keyboard.press("Control+c")
                        shown["clipboard"]=page.evaluate("navigator.clipboard.readText()")
                        if baseline:
                            self.assertIn("There is an account in Eve Tuck",shown["clipboard"])
                            self.assertIn("One of the difficulties I have encountered",shown["clipboard"])
                        else:
                            self.assertEqual("shown sentinel",shown["clipboard"])
                    print(f"Feed revealed-range {ENGINE}/{width}/baseline={baseline}: {json.dumps(shown,ensure_ascii=False)}",flush=True)

                    # Re-hide the entries again without navigation or marker
                    # changes. The original exempt range must copy normally.
                    page.locator(".filters button[data-filter='Society & Culture']").click()
                    rehidden=page.evaluate(select_exempt_range)
                    self.assertEqual(state["text"],rehidden["text"])
                    self.assertEqual(state["hidden"],rehidden["hidden"])
                    self.assertEqual(state["units"],rehidden["units"])
                    rehidden["blocked"]=common.prevented(page)
                    self.assertFalse(rehidden["blocked"],"Rehidden prose must not block the exempt selection")
                    if ENGINE=="chromium":
                        page.evaluate("navigator.clipboard.writeText('rehidden sentinel')")
                        page.evaluate(select_exempt_range)
                        page.keyboard.press("Control+c")
                        rehidden["clipboard"]=page.evaluate("navigator.clipboard.readText()")
                        self.assertEqual(state["clipboard"],rehidden["clipboard"])
                    print(f"Feed rehidden-range {ENGINE}/{width}/baseline={baseline}: {json.dumps(rehidden,ensure_ascii=False)}",flush=True)
            with self.subTest(width=width):
                self.assertEqual(results[True]["text"],results[False]["text"])
                self.assertFalse(results[True]["blocked"],"Original exempt-only selection must copy")
                self.assertFalse(results[False]["blocked"],"Hidden protected paragraphs must not block visible exempt-only text")
                if ENGINE=="chromium":
                    self.assertIn("Reel Works",results[True]["clipboard"])
                    self.assertEqual(results[True]["clipboard"],results[False]["clipboard"])

    def test_23_feed_fail_open_and_mixed_selection(self):
        with self.page("FEED",disabled=True) as (page,_):
            page.goto(self.origin+"/updates.html",wait_until="load")
            expect(page.locator(ACTIVE)).to_have_count(0)
            expect(page.locator(".feed > article:not([hidden])")).to_have_count(20)
            self.assertIn(common.select_style(page.locator(common.FEED_PROSE).first),("auto","text","all"))
        with self.page("FEED") as (page,_):
            page.route("**/content-protection.js",lambda route:route.abort())
            self.open_feed(page,"?perPage=20")
            expect(page.locator(ACTIVE)).to_have_count(0)
            select_copy(page,common.FEED_PROSE,False)
        with self.page("FEED") as (page,_):
            self.open_feed(page,"?perPage=20")
            page.evaluate("""()=>{
                const a=document.querySelector('#U20 h2 a'),b=document.querySelector('#U20 .prose p');
                const r=document.createRange();r.setStart(a.firstChild,0);r.setEndAfter(b);
                const s=getSelection();s.removeAllRanges();s.addRange(r);
            }""")
            self.assertTrue(common.prevented(page),"Visible protected prose mixed with exempt text must still be blocked")
            if ENGINE=="chromium":
                page.bring_to_front()
                page.evaluate("navigator.clipboard.writeText('existing clipboard')")
                common.select_range(page,common.FEED_PROSE)
                page.keyboard.press("Control+c")
                self.assertEqual("existing clipboard",page.evaluate("navigator.clipboard.readText()"))
                common.select_range(page,"#U12 .prose a")
                page.keyboard.press("Control+c")
                self.assertIn("Reel Works",page.evaluate("navigator.clipboard.readText()"))
            page.locator("html").evaluate("el=>el.removeAttribute('data-moon-content-protection')")
            expect(page.locator(ACTIVE)).to_have_count(0)
            select_copy(page,common.FEED_PROSE,False)
        print("Feed: script-disabled, asset-failure, opt-in removal and mixed visible selection verified",flush=True)

    def test_24_feed_responsive_appearance_enlargement_and_accessibility_tree(self):
        for width in (320,390,768,1280):
            for theme in ("light","dark"):
                with self.subTest(width=width,theme=theme):
                    results=[]
                    diagnose=(ENGINE=="webkit" and width in (320,390)) or (ENGINE=="firefox" and width==320)
                    first_observations=[]
                    hover_observations=[]
                    for baseline in (True,False):
                        with self.page("FEED",baseline=baseline,width=width,theme=theme) as (page,_):
                            if diagnose:
                                page.add_init_script("("+FEED_WEBKIT_TRACE_INIT+")()")
                            self.open_feed(page,"?perPage=10")
                            expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                            state=[]
                            for index in (1,2):
                                if index==2:
                                    page.get_by_role("button",name="Next page").click()
                                page.evaluate("window.scrollTo(0,0)")
                                page.evaluate("document.fonts.ready")
                                page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                                state.append((page.evaluate(APPEARANCE_SNAPSHOT),page.locator("main").aria_snapshot(),
                                              page.screenshot(full_page=True,animations="disabled")))
                                if diagnose and index==2:
                                    # Preserve the exact original first tuple
                                    # above, before reading any diagnostic state.
                                    try:
                                        first_observations.append(self.describe_feed_webkit_capture(
                                            f"original-acceptance/{ENGINE}/{width}px/{theme}/baseline={baseline}",*state[-1],
                                            page.evaluate(FEED_WEBKIT_ELEMENT_STATE)))
                                    except Exception as error:
                                        print(f"Original acceptance diagnostic capture unavailable: {error}",flush=True)
                                        raise

                                    # Preserve the raw screenshot above, then
                                    # compare both versions with the real mouse
                                    # at the same non-interactive position.
                                    # Focus remains on the real page-size toolbar.
                                    self.assertEqual("updates-toolbar",page.evaluate("document.activeElement.id"))
                                    safe=page.evaluate("""()=>{
                                      const e=document.elementFromPoint(1,1);
                                      return !!e&&!e.closest('a,button,input,select,textarea,[tabindex],[role=button],[role=link]');
                                    }""")
                                    self.assertTrue(safe,"Neutral pointer location is interactive")
                                    page.mouse.move(1,1)
                                    page.wait_for_function("""()=>{
                                      const e=document.elementFromPoint(1,1);
                                      return !!e && e.matches(':hover') &&
                                        !e.closest('a,button,input,select,textarea,[tabindex],[role=button],[role=link]');
                                    }""")
                                    page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                                    self.assertEqual([1,1],page.evaluate("window.__feedWebKitTrace.pointer"))
                                    self.assertEqual("updates-toolbar",page.evaluate("document.activeElement.id"))
                                    self.assertFalse(page.evaluate("""()=>[...document.querySelectorAll(':hover')].some(
                                      e=>e.matches('a,button,input,select,textarea,[role=button],[role=link]'))"""))
                                    state[-1]=(page.evaluate(APPEARANCE_SNAPSHOT),page.locator("main").aria_snapshot(),
                                               page.screenshot(full_page=True,animations="disabled"))

                                    # Strictly test the same actual hover state
                                    # separately, including every screenshot pixel.
                                    target=page.locator("#U08 > header h2 a")
                                    expect(target).to_have_count(1)
                                    expect(target).to_be_visible()
                                    target.hover()
                                    page.wait_for_function("document.querySelector('#U08 > header h2 a').matches(':hover')")
                                    self.assertEqual("updates-toolbar",page.evaluate("document.activeElement.id"))
                                    hover_observations.append((page.evaluate(APPEARANCE_SNAPSHOT),
                                        page.locator("main").aria_snapshot(),
                                        page.screenshot(full_page=True,animations="disabled")))
                                    page.mouse.move(1,1)
                                    page.evaluate("window.scrollTo(0,0)")
                                    page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                            if width in (390,1280):
                                state.append(page.evaluate(ENLARGE_TEXT))
                            results.append(state)
                    if diagnose and len(first_observations)==2:
                        # Observe differences even if the existing exact
                        # appearance assertion is about to fail. This does
                        # not replace any original assertion or first screenshot.
                        diagnostic_context=self.browser.new_context()
                        try:
                            report=self.compare_feed_webkit(first_observations[0],first_observations[1],
                                f"original-acceptance-first-page2/{ENGINE}/{width}px/{theme}",diagnostic_context.new_page())
                            for diff in report["differingBoxes"]:
                                element=diff["first"]
                                if element["tag"]=="A" and element["rendered"] and ("color" in diff["changes"] or "backgroundColor" in diff["changes"]):
                                    if ENGINE=="webkit" and width==390:
                                        type(self).feed_webkit_hover_target=element["key"]
                                    else:
                                        if not hasattr(type(self),"feed_320_hover_targets"):
                                            type(self).feed_320_hover_targets={}
                                        type(self).feed_320_hover_targets[(ENGINE,theme)]=element["key"]
                                    break
                        except Exception as error:
                            print(f"Original acceptance diagnostic comparison unavailable: {error}",flush=True)
                            raise
                        finally:
                            diagnostic_context.close()
                        self.assert_feed_raw_hover_evidence(report,first_observations,theme)
                    if diagnose:
                        self.assertEqual(2,len(first_observations))
                        self.assertEqual(2,len(hover_observations))
                        self.assertEqual(hover_observations[0][:2],hover_observations[1][:2],
                                         f"Feed strict hover geometry/text/ARIA mismatch {width}/{theme}")
                        self.assert_screenshot_equal(hover_observations[0][2],hover_observations[1][2],
                                                     f"Feed strict hovered {width}/{theme}/page2")
                    for i in (0,1):
                        self.assertEqual(results[0][i][:2],results[1][i][:2],f"Feed exact geometry/text/ARIA mismatch {width}/{theme}/page{i+1}")
                        self.assert_screenshot_equal(results[0][i][2],results[1][i][2],f"Feed {width}/{theme}/page{i+1}")
                    if width in (390,1280):
                        self.assertEqual(results[0][2],results[1][2],f"Feed 200% enlargement mismatch {width}/{theme}")
                    print(f"Feed {width}px/{theme}: both pages strict geometry, ARIA, screenshots and applicable enlargement",flush=True)


    def assert_feed_raw_hover_evidence(self, report, observations, theme):
        # Original first captures remain available. Any transient mismatch must
        # be the independently observed U08 hover state, not a hidden layout,
        # text, accessibility, or unrelated screenshot difference.
        self.assertEqual(report["boxCounts"][0],report["boxCounts"][1])
        self.assertTrue(report["ariaEqual"])
        self.assertTrue(all(report["nonBoxEqual"].values()))
        link_key="#U08 > header:nth-child(1) > h2:nth-child(2) > a:nth-child(1)"
        allowed={
            "light":{("rgb(17, 17, 17)","rgba(0, 0, 0, 0)"),
                     ("rgb(20, 76, 59)","rgb(234, 255, 234)")},
            "dark":{("rgb(236, 236, 236)","rgba(0, 0, 0, 0)"),
                    ("rgb(255, 255, 255)","color(srgb 0.136471 0.226196 0.136471)")},
        }[theme]
        link_states=[]
        for capture in observations:
            self.assertEqual([0,0],capture["interaction"]["scroll"])
            links=[n for n in capture["interaction"]["nodes"] if n["key"]==link_key]
            self.assertEqual(1,len(links))
            link_states.append(links[0])
        self.assertEqual(link_states[0]["rect"],link_states[1]["rect"])
        for diff in report["differingBoxes"]:
            self.assertEqual(link_key,diff["first"]["key"])
            self.assertEqual(link_key,diff["second"]["key"])
            self.assertTrue(set(diff["changes"]).issubset({"color","backgroundColor"}))
            index=diff["index"]
            first=observations[0]["appearance"]["boxes"][index]
            second=observations[1]["appearance"]["boxes"][index]
            self.assertEqual(allowed,{(first[6],first[7]),(second[6],second[7])})

        # Pixel bounds are checked exactly against the U08 anchor, in the
        # original full-page screenshot. This is evidence only, not a tolerance
        # or a replacement for the full-image strict acceptance assertions.
        if not report["screenshotBytesEqual"]:
            self.assertIn("pixels",report,"Raw screenshot pixel analysis unavailable")
            pixels=report["pixels"]
            self.assertFalse(pixels.get("dimensionsDiffer",False))
            self.assertGreater(pixels["differingPixels"],0)
            left,top,w,h=link_states[0]["rect"]
            scale=pixels["dimensions"][0]/observations[0]["interaction"]["viewport"][0]
            bounds=pixels["bounds"]
            self.assertGreaterEqual(bounds[0],math.floor(left*scale))
            self.assertGreaterEqual(bounds[1],math.floor(top*scale))
            self.assertLess(bounds[2],math.ceil((left+w)*scale))
            self.assertLess(bounds[3],math.ceil((top+h)*scale))

    def describe_feed_webkit_capture(self, label, appearance, aria, picture, interaction):
        # The byte-exact original observations are retained in memory.
        # Interaction evidence maps the existing snapshot vector indices
        # to exact selectors; it never replaces the acceptance snapshot.
        result={"appearance":appearance,"aria":aria,"picture":picture,"interaction":interaction}
        state={k:v for k,v in interaction.items() if k!="nodes"}
        state["screenshotSHA256"]=sha256(picture).hexdigest()
        name="WebKit" if ENGINE=="webkit" else "Firefox"
        print(f"Feed {name} state {label}: {json.dumps(state,ensure_ascii=False)}",flush=True)
        return result

    def capture_feed_webkit(self, page, label):
        # Collect the unmodified appearance helper before reading diagnostic
        # element metadata, then retain the full, unmasked screenshot.
        measured=page.evaluate("()=>({appearance:("+APPEARANCE_SNAPSHOT+")(),interaction:("+FEED_WEBKIT_ELEMENT_STATE+")()})")
        appearance,interaction=measured["appearance"],measured["interaction"]
        aria=page.locator("main").aria_snapshot()
        picture=page.screenshot(full_page=True,animations="disabled")
        return self.describe_feed_webkit_capture(label,appearance,aria,picture,interaction)

    def compare_feed_webkit(self, first, second, label, pixel_page):
        a,b=first["appearance"],second["appearance"]
        fields=("x","y","width","height","fontFamily","fontSize","color","backgroundColor","lineHeight")
        diffs=[]
        for i,(left,right) in enumerate(zip(a["boxes"],b["boxes"])):
            if left==right:
                continue
            ln,rn=first["interaction"]["nodes"][i],second["interaction"]["nodes"][i]
            changes={k:[x,y] for k,x,y in zip(fields,left,right) if x!=y}
            diffs.append({"index":i,"changes":changes,"first":ln,"second":rn})
        identical=first["picture"]==second["picture"]
        report={"appearanceEqual":a==b,"ariaEqual":first["aria"]==second["aria"],
                "textEqual":a["text"]==b["text"],"linksEqual":a["links"]==b["links"],
                "nonBoxEqual":{k:a[k]==b[k] for k in a if k!="boxes"},
                "boxCounts":[len(a["boxes"]),len(b["boxes"])],"differingBoxes":diffs,
                "screenshotBytesEqual":identical,
                "screenshotHashes":[sha256(first["picture"]).hexdigest(),sha256(second["picture"]).hexdigest()],
                "focus":[first["interaction"]["focus"],second["interaction"]["focus"]],
                "pointer":[first["interaction"]["pointer"],second["interaction"]["pointer"]],
                "hovered":[first["interaction"]["hovered"],second["interaction"]["hovered"]],
                "scroll":[first["interaction"]["scroll"],second["interaction"]["scroll"]]}
        if not identical:
            # Diagnostic counts only. No masking, threshold, or alternative
            # acceptance decision is made from these pixels.
            try:
                report["pixels"]=pixel_page.evaluate(FEED_WEBKIT_PIXELS,
                    [base64.b64encode(first["picture"]).decode(),base64.b64encode(second["picture"]).decode()])
            except Exception as error:
                report["pixelDiagnosticError"]=str(error)
        name="WebKit" if ENGINE=="webkit" else "Firefox"
        print(f"Feed {name} comparison {label}: {json.dumps(report,ensure_ascii=False)}",flush=True)
        return report

    @unittest.skipUnless(ENGINE=="webkit","WebKit page-2 visual-state investigation only")
    def test_24a_webkit_feed_visual_state_diagnostics(self):
        # Independent fresh contexts, same exact 390px/light visitor path.
        # Alternate order, retain first captures; controlled real input is
        # a separate diagnostic after the raw observation, never acceptance.
        runs={True:[],False:[]}
        diagnostic_context=self.browser.new_context()
        try:
            pixel_page=diagnostic_context.new_page()
            hover_target=getattr(type(self),"feed_webkit_hover_target","#U08 .read-link a")
            for repeat in range(3):
                for baseline in ((True,False) if repeat%2==0 else (False,True)):
                    label=f"repeat={repeat+1}/{'baseline' if baseline else 'pilot'}"
                    with self.page("FEED",baseline=baseline,width=390,theme="light") as (page,_):
                        page.add_init_script("("+FEED_WEBKIT_TRACE_INIT+")()")
                        self.open_feed(page,"?perPage=10")
                        expect(page.locator("html")).to_have_attribute("data-moon-theme","light")
                        # Reproduce page-1 snapshot, ARIA and screenshot, then
                        # the original user-facing Next page click and scroll.
                        page.evaluate("window.scrollTo(0,0)")
                        page.evaluate("document.fonts.ready")
                        page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                        page.evaluate(APPEARANCE_SNAPSHOT)
                        page.locator("main").aria_snapshot()
                        page.screenshot(full_page=True,animations="disabled")
                        page.get_by_role("button",name="Next page").click()
                        page.evaluate("window.scrollTo(0,0)")
                        page.evaluate("document.fonts.ready")
                        page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                        raw=self.capture_feed_webkit(page,label+"/raw")
                        expect(page.locator("#updates-range")).to_have_text("Showing 11–20 of 20")
                        expect(page.locator(ACTIVE)).to_have_count(0 if baseline else 30)
                        # No input changes here: observe exact repeated
                        # rendering after two frames and a short settling interval.
                        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                        page.wait_for_timeout(150)
                        settled=self.capture_feed_webkit(page,label+"/settled")
                        self.compare_feed_webkit(raw,settled,label+"/raw-to-settled",pixel_page)

                        # Genuine pointer move to a non-interactive viewport
                        # corner, chosen from fixed points and verified by hit
                        # testing. Do not alter focus, styles, or selections.
                        neutral_point=page.evaluate("""()=>{
                          for(const p of [[1,1],[innerWidth-2,1],[1,innerHeight-2],[innerWidth-2,innerHeight-2]]){
                            const e=document.elementFromPoint(...p);
                            if(e&&!e.closest('a,button,input,select,textarea,[tabindex],[role=button],[role=link]'))return p;
                          }
                          return null;
                        }""")
                        self.assertIsNotNone(neutral_point,"No non-interactive pointer position found")
                        page.mouse.move(*neutral_point)
                        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                        neutral=self.capture_feed_webkit(page,label+"/neutral-pointer")
                        self.assertEqual(settled["interaction"]["focus"]["key"],neutral["interaction"]["focus"]["key"])
                        self.assertEqual(neutral_point,neutral["interaction"]["pointer"])
                        self.compare_feed_webkit(settled,neutral,label+"/settled-to-neutral",pixel_page)

                        # Positive control: genuinely hover the same known
                        # rendered resource link in both versions. If the
                        # original acceptance capture identified another
                        # differing anchor, use that exact selector instead.
                        target=page.locator(hover_target)
                        expect(target).to_have_count(1)
                        expect(target).to_be_visible()
                        target.hover()
                        page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                        hovered=self.capture_feed_webkit(page,label+"/deliberate-hover")
                        self.assertTrue(target.evaluate("e=>e.matches(':hover')"))
                        ordinal=target.evaluate("""e=>[...document.querySelectorAll('header,nav,main,footer,h1,h2,p,a,table,th,td,figure,iframe')].indexOf(e)""")
                        self.assertGreaterEqual(ordinal,0)
                        before=neutral["interaction"]["nodes"][ordinal]
                        after=hovered["interaction"]["nodes"][ordinal]
                        self.assertEqual(before["key"],after["key"])
                        print(f"Feed WebKit hover control {label}: {json.dumps({'before':before,'after':after,'focusUnchanged':neutral['interaction']['focus']['key']==hovered['interaction']['focus']['key']})}",flush=True)
                        runs[baseline].append({"raw":raw,"settled":settled,"neutral":neutral,"hovered":hovered})
                for kind in ("raw","settled","neutral","hovered"):
                    self.compare_feed_webkit(runs[True][-1][kind],runs[False][-1][kind],
                                             f"pair-{repeat+1}/{kind}/baseline-to-pilot",pixel_page)
                    if repeat:
                        for baseline in (True,False):
                            self.compare_feed_webkit(runs[baseline][0][kind],runs[baseline][-1][kind],
                                f"repeat-1-to-{repeat+1}/{kind}/{'baseline' if baseline else 'pilot'}-same-version",pixel_page)
            print("Feed WebKit diagnostic completed: three independent captures per version; strict original acceptance test remains separate.",flush=True)
        finally:
            diagnostic_context.close()

    @unittest.skipUnless(ENGINE in ("firefox","webkit"),"320px page-2 visual-state investigation only")
    def test_24b_feed_320_visual_state_diagnostics(self):
        # Preserve first captures, repeat in independent contexts and alternate
        # the baseline/pilot order. Real pointer moves occur only after the raw
        # observation. Original strict acceptance stays in test_24.
        diagnostic_context=self.browser.new_context()
        try:
            pixel_page=diagnostic_context.new_page()
            for theme in ("light","dark"):
                runs={True:[],False:[]}
                target_selector=getattr(type(self),"feed_320_hover_targets",{}).get(
                    (ENGINE,theme),"#U08 > header h2 a")
                for repeat in range(2):
                    for baseline in ((True,False) if repeat==0 else (False,True)):
                        label=f"{theme}/repeat={repeat+1}/{'baseline' if baseline else 'pilot'}"
                        with self.page("FEED",baseline=baseline,width=320,theme=theme) as (page,_):
                            page.add_init_script("("+FEED_WEBKIT_TRACE_INIT+")()")
                            self.open_feed(page,"?perPage=10")
                            expect(page.locator("html")).to_have_attribute("data-moon-theme",theme)
                            page.evaluate("window.scrollTo(0,0)")
                            page.evaluate("document.fonts.ready")
                            page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                            page.evaluate(APPEARANCE_SNAPSHOT)
                            page.locator("main").aria_snapshot()
                            page.screenshot(full_page=True,animations="disabled")
                            page.get_by_role("button",name="Next page").click()
                            page.evaluate("window.scrollTo(0,0)")
                            page.evaluate("document.fonts.ready")
                            page.wait_for_function("window.scrollX===0 && window.scrollY===0")
                            raw=self.capture_feed_webkit(page,label+"/raw")
                            expect(page.locator("#updates-range")).to_have_text("Showing 11–20 of 20")
                            expect(page.locator(ACTIVE)).to_have_count(0 if baseline else 30)

                            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                            page.wait_for_timeout(150)
                            settled=self.capture_feed_webkit(page,label+"/settled")
                            self.compare_feed_webkit(raw,settled,label+"/raw-to-settled",pixel_page)

                            # Pointer movement is a separate observation. The
                            # first screenshots and all acceptance assertions
                            # remain untouched.
                            hit=page.evaluate("""()=>{
                              const e=document.elementFromPoint(1,1);
                              return e&&!e.closest('a,button,input,select,textarea,[tabindex],[role=button],[role=link]');
                            }""")
                            self.assertTrue(hit,"Neutral pointer position is interactive")
                            page.mouse.move(1,1)
                            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                            neutral=self.capture_feed_webkit(page,label+"/neutral")
                            self.assertEqual([1,1],neutral["interaction"]["pointer"])
                            self.assertEqual(settled["interaction"]["focus"]["key"],
                                             neutral["interaction"]["focus"]["key"])
                            self.compare_feed_webkit(settled,neutral,label+"/settled-to-neutral",pixel_page)

                            target=page.locator(target_selector)
                            expect(target).to_have_count(1)
                            expect(target).to_be_visible()
                            target.hover()
                            page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                            hovered=self.capture_feed_webkit(page,label+"/hovered")
                            self.assertTrue(target.evaluate("e=>e.matches(':hover')"))
                            ordinal=target.evaluate("""e=>[...document.querySelectorAll('header,nav,main,footer,h1,h2,p,a,table,th,td,figure,iframe')].indexOf(e)""")
                            self.assertGreaterEqual(ordinal,0)
                            before=neutral["interaction"]["nodes"][ordinal]
                            after=hovered["interaction"]["nodes"][ordinal]
                            self.assertEqual(before["key"],after["key"])
                            print(f"Feed {ENGINE} hover control {label}: {json.dumps({'before':before,'after':after,'focusUnchanged':neutral['interaction']['focus']['key']==hovered['interaction']['focus']['key']})}",flush=True)
                            runs[baseline].append({"raw":raw,"settled":settled,"neutral":neutral,"hovered":hovered})
                    for kind in ("raw","settled","neutral","hovered"):
                        self.compare_feed_webkit(runs[True][-1][kind],runs[False][-1][kind],
                            f"{theme}/pair-{repeat+1}/{kind}/baseline-to-pilot",pixel_page)
                        if repeat:
                            for baseline in (True,False):
                                self.compare_feed_webkit(runs[baseline][0][kind],runs[baseline][-1][kind],
                                    f"{theme}/{kind}/{'baseline' if baseline else 'pilot'}-same-version",pixel_page)
            print(f"Feed {ENGINE} diagnostic completed in light and dark modes; original acceptance remains separate.",flush=True)
        finally:
            diagnostic_context.close()

    @unittest.skipUnless(ENGINE=="chromium","axe parity checked in Chromium")
    def test_25_feed_axe_parity(self):
        self.assertTrue(AXE.is_file())
        for width,theme in ((390,"light"),(1280,"dark")):
            results=[]
            for baseline in (True,False):
                with self.page("FEED",baseline=baseline,width=width,theme=theme) as (page,_):
                    self.open_feed(page,"?perPage=20")
                    page.add_script_tag(path=str(AXE))
                    results.append(page.evaluate("""async()=>{
                      const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
                      return r.violations.map(v=>({id:v.id,targets:v.nodes.map(n=>JSON.stringify(n.target)).sort()})).sort((a,b)=>a.id.localeCompare(b.id));
                    }"""))
            self.assertEqual(*results)
            print(f"Feed axe parity {width}/{theme}: {len(results[1])} violation categories",flush=True)

    def test_26_feed_actual_editor_source_edit_preview_undo(self):
        with self.page("FEED",editor=True) as (page,requests):
            page.goto(self.origin+"/editor-v2.html?page=updates.html",wait_until="domcontentloaded")
            expect(page.locator("#page option[value='updates.html']")).to_have_text("Updates")
            expect(page.locator("#page")).to_have_value("updates.html")
            expect(page.locator("#liveAssetStatus")).to_contain_text("GitHub main source verified",timeout=35000)
            route_url="https://api.github.com/repos/gmoon-code/gmoon-code.github.io/contents/updates.html?ref=main"
            self.assertEqual({route_url},set(requests))
            live=page.frame_locator("#livePageFrame")
            expect(live.locator(".feed > article")).to_have_count(20)
            expect(live.locator(common.FEED_PROSE)).to_have_count(30)
            expect(live.locator(ACTIVE)).to_have_count(0)
            para=live.locator("#U20 .prose > p").first
            expect(para).to_be_visible()
            original=para.text_content()
            self.assertIn(common.select_style(para),("auto","text","all"))
            self.assertFalse(para.evaluate("""el=>{
                const d=el.ownerDocument,r=d.createRange();r.selectNodeContents(el);
                const s=d.getSelection();s.removeAllRanges();s.addRange(r);
                const e=new d.defaultView.ClipboardEvent('copy',{bubbles:true,cancelable:true});
                d.dispatchEvent(e);return e.defaultPrevented;
            }"""))
            para.click();expect(page.locator("#editLiveText")).to_be_enabled()
            page.locator("#editLiveText").click()
            expect(para).to_have_attribute("contenteditable","true")
            self.assertIn(common.select_style(para),("auto","text","all"))
            replacement=original+" Isolated feed editor check."
            para.fill(replacement);page.locator("#saveLiveText").click()
            expect(para).to_have_text(replacement)
            page.locator("#preview").click();expect(page.locator("#previewDialog")).to_be_visible()
            preview=page.frame_locator("#previewFrame")
            expect(preview.locator("#U20 .prose > p").first).to_have_text(replacement)
            expect(preview.locator(common.FEED_PROSE)).to_have_count(30)
            expect(preview.locator(ACTIVE)).to_have_count(0)
            expect(preview.locator(".feed > article")).to_have_count(20)
            expect(preview.locator("#U20 .prose > p:nth-of-type(2) em")).to_have_count(1)
            expect(preview.locator("#U12 .prose a")).to_have_count(1)
            expect(preview.locator("#U10 figure img")).to_have_count(1)
            page.locator("#closePreview").click();page.locator("#undo").click()
            expect(para).to_have_text(original)
            self.assertEqual({route_url},set(requests))
            self.assertGreaterEqual(len(requests),2,"Preview did not retrieve verified feed source")
            print("Actual Editor V2 feed selection, exact source, edit, copy exemption, preview and undo verified",flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
