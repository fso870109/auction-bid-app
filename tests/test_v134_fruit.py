import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL); OLD=os.environ.get('OLD_URL','http://127.0.0.1:8826/')
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
def head(pg): return pg.evaluate("()=>{const n=document.querySelector('.note-head .num'); return {tag:!!n.querySelector('.zone-tag'), act:n.getAttribute('data-act'), txt:n.textContent.trim(), key:[...document.querySelectorAll('.keypad .key')].pop().textContent.trim()}}")
GEO="()=>[...document.querySelectorAll('.top, .note-head .num, .note-head > div, .prio-toggle, .keypad, .keypad .key, .note-screen .item-pick-wrap, .note-screen .item-btn, .nav')].slice(0,80).map(e=>{const r=e.getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round).join(',')})"
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        # fresh phone + a phone that had 水果 5 區 saved before v134
        for label,extra in (('fresh',{}),('old 水果 5區 saved',{'lotRegionByHalf':{'fruit':'5','morning':'3'}})):
            pg=open_page(b,w,fs,base_state('fruit',**extra),url=URL)
            if label=='fresh': ok(f'{tag} version >=v134', int(pg.evaluate('APP_VERSION')[1:])>=134)
            pg.evaluate("()=>{dismissActionToast(); render();}"); pg.wait_for_timeout(150)
            h=head(pg)
            ok(f'{tag} [{label}] 水果: no 選區 tag, number box not a 選區 button, last key 清除', not h['tag'] and h['act'] is None and h['key']=='清除', h)
            pg.click('.note-head .num'); pg.wait_for_timeout(250)
            ok(f'{tag} [{label}] tapping the number box opens nothing', pg.evaluate("()=>modal")is None and pg.locator('.region-sheet').count()==0)
            pg.evaluate("()=>{openRegionPicker()}"); pg.wait_for_timeout(150)
            ok(f'{tag} [{label}] 選區 picker cannot open for 水果', pg.locator('.region-sheet').count()==0)
            pg.evaluate("()=>{state.autoSave4=false; render();}")
            for d in '9123': pg.click(f'.keypad .key[data-v="{d}"]')
            pg.wait_for_timeout(150)
            ok(f'{tag} [{label}] four digits typed as-is, any first digit (9123)', pg.evaluate("()=>draftNum")=='9123' and head(pg)['txt']=='9123', [pg.evaluate("()=>draftNum"),head(pg)])
            nfr=pg.evaluate("()=>document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-act]').length")
            first=pg.evaluate("()=>document.querySelector('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-act=\"pick-crop\"]').dataset.name")
            pg.click(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{first}"]'); pg.wait_for_timeout(300)
            lots=pg.evaluate("()=>state.lots.map(l=>[l.number,l.half,l.item])")
            ok(f'{tag} [{label}] tap item saves 9123 as 水果 {first}', lots and lots[-1][0]==9123 and lots[-1][1]=='fruit', lots)
            pg.evaluate("()=>{state.lots=[]; render();}")
            for d in '5007': pg.click(f'.keypad .key[data-v="{d}"]')
            pg.wait_for_timeout(100); pg.click('.keypad .key:has-text("⌫")'); pg.wait_for_timeout(100)
            ok(f'{tag} [{label}] ⌫ removes one digit (500)', pg.evaluate("()=>draftNum")=='500')
            pg.evaluate("()=>{clearDraft(); state.lots=[]; state.autoSave4=true; render();}")
            for d in '6042': pg.click(f'.keypad .key[data-v="{d}"]')
            pg.wait_for_timeout(200)
            ok(f'{tag} [{label}] 四碼自動存 still works for 水果 (6042 saved, no 區 prefix)', pg.evaluate("()=>state.lots.map(l=>[l.number,l.half])")==[[6042,'fruit']], pg.evaluate("()=>state.lots.map(l=>[l.number,l.half])"))
            pg.evaluate("()=>{state.lots=[]; render();}")
            if label=='fresh': n_fresh=nfr
            else: ok(f'{tag} all fruit items shown either way ({nfr})', nfr==n_fresh and nfr>20, [nfr,n_fresh])
            ok(f'{tag} [{label}] stored 區 for other 場次 untouched', label=='fresh' or pg.evaluate("()=>state.lotRegionByHalf.morning")=='3')
            # other 場次 unchanged
            for half in ('morning','afternoon'):
                pg.evaluate(f"()=>{{state.currentHalf='{half}'; render();}}"); pg.wait_for_timeout(150)
                h=head(pg)
                ok(f'{tag} [{label}] {half}: 選區 tag still there and opens the picker', h['tag'] and h['act']=='region-open', h)
                pg.click('.note-head .num'); pg.wait_for_timeout(250)
                ok(f'{tag} [{label}] {half}: picker opens', pg.locator('.region-sheet').count()==1)
                pg.evaluate("()=>{modal=null; render();}")
            if label!='fresh':
                pg.evaluate("()=>{state.currentHalf='morning'; render();}"); pg.wait_for_timeout(100)
                ok(f'{tag} morning keeps its saved 3 區 (確認 key, 3 prefix)', head(pg)['key']=='確認' and '3' in head(pg)['txt'], head(pg))
            pg.context.close()
        # old 水果 records still readable
        old=[{"id":"o1","number":5007,"half":"fruit","item":"西瓜","status":"pending","day":base_state()['day'],"machineId":"f1","priority":"watch","createdAt":1},
             {"id":"o2","number":3012,"half":"fruit","item":"香蕉","status":"pending","day":base_state()['day'],"machineId":"f1","priority":"watch","createdAt":2}]
        pg=open_page(b,w,fs,base_state('fruit',lotRegionByHalf={'fruit':'5'}),url=URL)
        pg.evaluate("(old)=>{state.lots=old.map(l=>Object.assign({},l,{day:state.day,qty:1,note:'',size:''})); saveState(); state.tab='live'; render();}", old); pg.wait_for_timeout(300)
        txt=pg.inner_text('body')
        ok(f'{tag} old 水果 lots (5007, 3012) still shown in 拍賣中', '5007' in txt and '3012' in txt and pg.evaluate("()=>state.lots.length")==2)
        pg.context.close()
    # nothing moved/resized vs v133
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for half in ('fruit','morning','afternoon'):
            g=[]
            for url in (OLD,URL):
                pg=open_page(b,w,fs,base_state(half),url=url); pg.evaluate("()=>{dismissActionToast(); render();}"); pg.wait_for_timeout(250)
                g.append(pg.evaluate(GEO)); pg.context.close()
            ok(f'{w}@{int(fs*100)} {half}: layout identical to v133 ({len(g[0])} boxes)', g[0]==g[1] and len(g[0])>20, [x for x in zip(g[0],g[1]) if x[0]!=x[1]][:4])
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
