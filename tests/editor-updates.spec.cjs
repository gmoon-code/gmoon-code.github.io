// Proposed real-Editor V2 integration test, to run in a private repository checkout.
// Copy to tests/ after staging the package and registering routes. No GitHub writes.
const {test,expect}=require('@playwright/test');
const {readFileSync,existsSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const ROOT=join(__dirname,'..');
const BASE=process.env.UPDATES_TEST_BASE||'http://127.0.0.1:8765';
const ROUTES=['updates.html',...Array.from({length:17},(_,i)=>`update-u${String(i+1).padStart(2,'0')}.html`)];
const source=new Map(ROUTES.map(n=>[n,readFileSync(join(ROOT,n))]));
const sha=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
test.setTimeout(90000);
async function open(page,name,writes){
 await page.route(/^https:\/\/api\.github\.com\/repos\/gmoon-code\/gmoon-code\.github\.io\//,async r=>{
  const req=r.request();if(req.method()!=='GET'){writes.push(req.method());return r.abort()}
  const u=new URL(req.url());const filename=decodeURIComponent(u.pathname.split('/contents/')[1]||'');const b=source.get(filename);
  if(!b||u.searchParams.get('ref')!=='main')return r.fulfill({status:404,headers:{'access-control-allow-origin':'*'},body:'{}'});
  await r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({type:'file',name:filename,sha:sha(b),encoding:'base64',content:b.toString('base64')})});
 });
 await page.goto(BASE+'/editor-v2.html?page='+name,{waitUntil:'domcontentloaded'});
 await expect(page.locator('#liveAssetStatus')).toContainText('GitHub main source verified',{timeout:35000});
 return page.frameLocator('#livePageFrame');
}
test('Updates routes registered without removing existing editor pages',async({page})=>{
 const writes=[];await open(page,'updates.html',writes);
 const all=await page.locator('#page option').evaluateAll(nodes=>nodes.map(n=>n.value));
 expect(new Set(all).size).toBe(all.length);
 expect(all).toHaveLength(35);
 expect(all).not.toContain('update-u18.html');
 for(const n of ROUTES){expect(all).toContain(n);expect(existsSync(join(ROOT,n))).toBe(true)}
 for(const n of ['index.html','research.html','projects.html','teaching.html','interests.html','cv.html','contact.html','pungmul.html','research-action.html','research-scoping.html','writing-biological-classification.html','research-methods-studio.html','story-method.html','teaching-ap-biology.html','teaching-ap-chemistry.html','teaching-ap-evolution.html','teaching-osmosis-practice.html'])expect(all).toContain(n);
 expect(writes).toEqual([]);
});
for(const name of ROUTES)test('Verified preview retains heading and main content: '+name,async({page})=>{
 const writes=[];const live=await open(page,name,writes);const h=await live.locator('main h1').textContent();
 expect(h.trim().length).toBeGreaterThan(0);await page.locator('#preview').click();await expect(page.locator('#previewDialog')).toBeVisible();await expect(page.frameLocator('#previewFrame').locator('main h1')).toHaveText(h);await page.locator('#closePreview').click();expect(writes).toEqual([]);
});
test('Independent date edit, verified preview, separate page draft and reload',async({page})=>{
 const writes=[];const name='update-u07.html';const live=await open(page,name,writes);
 const date=live.locator('p.entry-date'),title=await live.locator('h1').textContent(),cat=await live.locator('p.entry-category').textContent(),prose=await live.locator('.prose').textContent();
 await expect(date).toHaveText('August 23, 2026');await date.click();await expect(page.locator('#editLiveText')).toBeEnabled();await page.locator('#editLiveText').click();await expect(date).toHaveAttribute('contenteditable','true');await date.fill('August 24, 2026');await page.locator('#saveLiveText').click();
 await expect(date).toHaveText('August 24, 2026');await expect(live.locator('h1')).toHaveText(title);await expect(live.locator('p.entry-category')).toHaveText(cat);await expect(live.locator('.prose')).toHaveText(prose);
 await page.locator('#undo').click();await expect(date).toHaveText('August 23, 2026');await page.locator('#redo').click();await expect(date).toHaveText('August 24, 2026');await page.locator('#save').click();
 await page.locator('#preview').click();await expect(page.frameLocator('#previewFrame').locator('p.entry-date')).toHaveText('August 24, 2026');await page.locator('#closePreview').click();
 await page.locator('#page').selectOption('update-u15.html');await expect(live.locator('p.entry-date')).toHaveText('August 25, 2026');
 await page.locator('#page').selectOption(name);await expect(date).toHaveText('August 24, 2026');await page.reload({waitUntil:'domcontentloaded'});await expect(date).toHaveText('August 24, 2026');expect(writes).toEqual([]);
});

test('Actual public archive navigation, filter and standalone interactive figure',async({page})=>{
 await page.goto(BASE+'/updates.html',{waitUntil:'domcontentloaded'});
 await expect(page.locator('section.feed > article:visible')).toHaveCount(17);
 await page.locator('[data-filter="Teaching & Projects"]').click();
 await expect(page.locator('section.feed > article[data-category="Science & Research"]:visible')).toHaveCount(0);
 await expect(page.locator('section.feed > article[data-category="Teaching & Projects"]:visible')).toHaveCount(5);
 await page.locator('#U17 h2 a').click();
 await expect(page).toHaveURL(/update-u17\.html$/);
 const resource=page.frameLocator('iframe.colour-frame');
 await resource.locator('#grey').click();
 await expect(resource.locator('#grey')).toHaveAttribute('aria-pressed','true');
 await resource.locator('#values').uncheck();
 await expect(resource.locator('#values')).not.toBeChecked();
 await page.locator('p.article-end a').click();
 await expect(page).toHaveURL(/updates\.html#U17$/);
});

test('Actual editor follows an article link without changing another page draft',async({page})=>{
 const writes=[];const live=await open(page,'updates.html',writes);
 await live.locator('#U07 h2 a').scrollIntoViewIfNeeded();
 // Editor source navigation is intercepted on clicks to registered pages.
 await live.locator('#U07 h2 a').click();
 await expect(page.locator('#page')).toHaveValue('update-u07.html');
 await expect(live.locator('main h1')).toHaveText('Visualising Statistical Data');
 await expect(live.locator('p.entry-date')).toHaveText('August 23, 2026');
 expect(writes).toEqual([]);
});

test('Resize one scientific figure without changing the other figure source or size',async({page})=>{
 const writes=[];const live=await open(page,'update-u10.html',writes);
 const first=live.locator('main .prose img[src$="scatter.svg"]'), second=live.locator('main .prose img[src$="sensitivity.svg"]');
 await first.scrollIntoViewIfNeeded();await expect.poll(()=>first.evaluate(img=>img.naturalWidth)).toBeGreaterThan(0);
 const originalSecond=await second.evaluate(img=>({src:img.getAttribute('src'),width:img.getBoundingClientRect().width,height:img.getBoundingClientRect().height}));
 await first.click();const oldWidth=Number(await page.locator('#liveOriginalWidth').inputValue());expect(oldWidth).toBeGreaterThan(100);
 const wanted=Math.round(oldWidth-40);await page.locator('#liveOriginalWidth').fill(String(wanted));await page.locator('#liveOriginalWidth').dispatchEvent('change');
 await expect.poll(async()=>Number(await page.locator('#liveOriginalWidth').inputValue())).toBe(wanted);
 const after=await second.evaluate(img=>({src:img.getAttribute('src'),width:img.getBoundingClientRect().width,height:img.getBoundingClientRect().height}));
 expect(after.src).toBe(originalSecond.src);expect(Math.abs(after.width-originalSecond.width)).toBeLessThan(2);expect(Math.abs(after.height-originalSecond.height)).toBeLessThan(2);
 await page.locator('#undo').click();expect(writes).toEqual([]);
});


// Full collection, actual shared portfolio CSS and appearance system.
for (const width of [375,768,1280]) {
 test('Actual Updates pages: light/dark responsive shared theme '+width+'px',async({page})=>{
  test.setTimeout(180000);
  await page.setViewportSize({width,height:900});
  await page.route('**/*',route=>new URL(route.request().url()).hostname==='127.0.0.1'?route.continue():route.abort());
  for (const mode of ['light','dark']) {
   await page.goto(BASE+'/updates.html',{waitUntil:'domcontentloaded'});
   await page.evaluate(m=>localStorage.setItem('moon-notes-appearance',m),mode);
   for (const name of ROUTES) {
    await page.goto(BASE+'/'+name,{waitUntil:'domcontentloaded'});
    await expect(page.locator('html')).toHaveAttribute('data-moon-theme',mode);
    await expect(page.locator('main h1')).toBeVisible();
    const nav=page.locator('.site-nav');
    await expect(nav.locator('a')).toHaveCount(8);
    await expect(nav.getByRole('link',{name:'Updates',exact:true})).toBeVisible();
    await expect(nav.getByRole('link',{name:'Updates',exact:true})).toHaveCSS('background-color','rgb(102, 245, 102)');
    expect(await nav.getByRole('link',{name:'Contact',exact:true}).evaluate(n=>n.style.getPropertyValue('--nav-highlight').trim())).toBe('var(--section-blue)');
    const metrics=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,images:[...document.querySelectorAll('main img')].map(i=>({src:i.getAttribute('src'),alt:i.alt}))}));
    expect(metrics.scroll,`${name} ${mode} ${width}: document overflow`).toBeLessThanOrEqual(metrics.width+2);
    for (const f of metrics.images)expect(f.alt.trim().length,`${name} image ${f.src}`).toBeGreaterThan(0);
    if (mode==='dark') for (const fig of await page.locator('.moon-format').all()) await expect(fig).toHaveCSS('background-color','rgb(255, 255, 255)');
   }
  }
 });
}
