"""Sync the generated Updates feed from independent article pages.
Default: dry run. --write applies only the feed and its baseline hash.
No network, no credentials, no deployment. Run only with reviewed editor drafts.
"""
from pathlib import Path
from bs4 import BeautifulSoup as BS
from datetime import datetime,date
from copy import deepcopy
import argparse, hashlib, json, re, os, tempfile
HERE=Path(__file__).resolve().parent
CATEGORIES={'Science & Research','Teaching & Projects','Society & Culture'}
def digest(node):return hashlib.sha256(str(node).encode()).hexdigest()
def need(node, selector):
    matches=node.select(selector)
    if len(matches)!=1:raise ValueError(f'Expected one {selector}, found {len(matches)}')
    return matches[0]
def read_article(path):
    s=BS(path.read_text(encoding='utf-8'),'html.parser'); main=need(s,'main'); head=need(main,'header.article-head'); title=need(head,'h1').get_text(' ',strip=True); meta=need(head,'.article-meta'); date_text=need(meta,'p.entry-date').get_text(' ',strip=True); kind=meta.get('data-date-kind'); cat=need(meta,'p.entry-category').get_text(' ',strip=True)
    if kind not in {'archive','event'} or cat not in CATEGORIES:raise ValueError(f'{path.name}: invalid date kind/category')
    dt=datetime.strptime(date_text,'%B %d, %Y').date() # visible text is authoritative; editor may strip time markup
    if dt>date(2026,12,7) and kind=='archive':raise ValueError(f'{path.name}: archive date exceeds launch date')
    if path.name=='update-u01.html' and (dt!=date(2026,10,25) or kind!='event'):raise ValueError('Confirmed competition event date changed; review explicitly.')
    return title,dt,kind,cat,need(main,'article.reading > div.prose')
def sync(root=HERE,write=False,site_root=None):
    root=Path(root);site=Path(site_root) if site_root is not None else root/'site';p=site/'updates.html'; state=root/'archive-state.json'; original=p.read_text(encoding='utf-8');s=BS(original,'html.parser');feed=need(s,'section.feed');expected=json.loads(state.read_text())['feed_sha256']
    if digest(feed)!=expected:raise ValueError('Archive feed differs from last generated baseline. Review any direct feed edits before synchronising.')
    if any('nth-of-type' in st.get_text() and 'main' in st.get_text() for st in s.select('style')):raise ValueError('Positional page styles detected. Reordering could affect unrelated elements; review first.')
    entries=feed.find_all('article',recursive=False); routes=json.loads((root/'routes.json').read_text()); expected_routes={r['route'] for r in routes if r['route']!='updates.html'}; seen=set(); ordered=[]
    for i,entry in enumerate(entries):
        route=need(entry,'header h2 a')['href']; key=entry.get('id')
        if route not in expected_routes or route in seen or key!=route.replace('update-','').replace('.html','').upper():raise ValueError('Unexpected, duplicate or mismatched route')
        seen.add(route); title,dt,kind,cat,prose=read_article(site/route)
        entry['data-category']=cat;entry['data-date-kind']=kind
        head=need(entry,'header');m=need(head,'p.meta');m.clear();t=s.new_tag('time',datetime=dt.isoformat());t.string=f'{dt:%B} {dt.day}, {dt.year}';m.append(t);m.append(' · '+cat);a=need(head,'h2 a');a.string=title
        target=need(entry,'div.prose');target.clear()
        if 'brief' in entry.get('class',[]):
            for node in prose.contents:
                # The competition event date is already in the header; don't duplicate it in the feed.
                if key=='U01' and getattr(node,'name',None)=='p' and node.get_text(strip=True)==f'{dt:%B} {dt.day}, {dt.year}':continue
                target.append(deepcopy(node))
        else:
            first=prose.find('p',recursive=False)
            if not first:raise ValueError(f'{route}: no leading paragraph')
            target.append(deepcopy(first))
            if key=='U10':
                figure=deepcopy(need(prose,'div.moon-format:has(img[src$="scatter.svg"])'));figure['class']=['moon-format','feed-figure'];target.append(figure)
        ordered.append((dt,i,entry.extract()))
    if seen!=expected_routes:raise ValueError('Archive missing route(s)')
    for _,_,entry in sorted(ordered,key=lambda item:(-item[0].toordinal(),item[1])):feed.append(entry)
    output=str(s); newhash=digest(feed)
    if write:
        if output!=original:
            old_state=state.read_bytes()
            # Recheck both files before making a guarded two-file update.
            if p.read_text(encoding='utf-8')!=original or json.loads(old_state)['feed_sha256']!=expected:raise ValueError('Concurrent archive change; review and retry')
            def replace_bytes(path,data):
                fd,name=tempfile.mkstemp(prefix='.'+path.name+'.',dir=path.parent)
                try:
                    with os.fdopen(fd,'wb') as f:f.write(data)
                    os.chmod(name,path.stat().st_mode & 0o777)
                    os.replace(name,path)
                finally:
                    if os.path.exists(name):os.unlink(name)
            replace_bytes(p,output.encode('utf-8'))
            try:replace_bytes(state,(json.dumps({'feed_sha256':newhash},indent=2)+'\n').encode('utf-8'))
            except BaseException:
                replace_bytes(p,original.encode('utf-8'));raise
    return output,[(dt.isoformat(),e['id']) for dt,_,e in sorted(ordered,key=lambda item:(-item[0].toordinal(),item[1]))]
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group();mode.add_argument('--write',action='store_true');mode.add_argument('--check',action='store_true',help='exit 1 if the archive needs rebuilding')
    cli.add_argument('--site-root',type=Path,help='path to website root; default detects installed repository layout or package site directory')
    args=cli.parse_args()
    site=args.site_root or (HERE.parent.parent if HERE.name=='updates' and HERE.parent.name=='scripts' else HERE/'site')
    output,order=sync(write=args.write,site_root=site)
    print('\n'.join(f'{d}  {k}' for d,k in order))
    if args.check and output!=(site/'updates.html').read_text(encoding='utf-8'):
        print('Archive is stale. Review changes and run --write.');raise SystemExit(1)
    print('Archive checked.' if args.check else 'Updated archive.' if args.write else 'Dry run; no files changed.')
