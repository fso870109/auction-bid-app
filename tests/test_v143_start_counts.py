# v143: a 台's 起 (set by 起始) in a 號段 counts as its position there even while its 現在 is still
# in another 號段 (5xxx / 2000). Closest 起/現在 ≤ N wins (tie → most recently changed); none → static.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v143'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
def lots(pg): return pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item||''])")
def picker(pg): return pg.evaluate("()=>{const s=document.getElementById('machine-pick-slot'); return {open: !!s && s.classList.contains('is-open'), on:[...document.querySelectorAll('[data-act=\"pick-machine\"].on')].map(b=>b.dataset.id)}}")
def reset(pg, cur, auto=False, region=''):
    pg.wait_for_timeout(500)
    pg.evaluate(f"""()=>{{dismissActionToast(); clearDraft(); if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftMachineId=''; variantPick=null;
      state.lots=[]; state.autoSave4={'true' if auto else 'false'}; state.lotRegionByHalf=Object.assign(state.lotRegionByHalf||{{}},{{afternoon:'{region}'}});
      state.currentNumbers.afternoon={{}}; state.progressAnchors=state.progressAnchors||{{}}; state.progressAnchors.afternoon={{}};
      if(state.seriesPath && state.seriesPath.afternoon) state.seriesPath.afternoon={{}};
      if(state.seriesPlans && state.seriesPlans.afternoon) state.seriesPlans.afternoon={{}};
      state.autoAdvance=false; state.currentHalf='afternoon'; render();}}""")
    for mid,c in cur: pg.evaluate("([m,c])=>setProgress(m,c,'afternoon',{silentAdopt:true})",[mid,c])
    pg.evaluate("()=>{pendingAdopt=null; modal=null; dismissActionToast(); toastMsg=''; render();}")
def start_ui(pg, mid, n):
    # the real 起始 sheet: open, type the number, OK
    pg.evaluate("(m)=>{state.tab='live'; render(); openSetStart(m);}", mid); pg.wait_for_timeout(250)
    pg.evaluate("(n)=>{editStart.value=String(n); editStart.fresh=false; commitSetStart();}", n); pg.wait_for_timeout(250)
    pg.evaluate("()=>{pendingAdopt=null; modal=null; dismissActionToast(); toastMsg=''; state.tab='note'; render();}"); pg.wait_for_timeout(200)
def typ(pg, d):
    for k in d: pg.click(f'.keypad .key[data-v="{k}"]')
    pg.wait_for_timeout(250)
def lock(pg): pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
def det(pg,n): return pg.evaluate(f"()=>leftDefaultMachineId({n},'afternoon')")
def cur(pg,m): return pg.evaluate(f"()=>currentOf('{m}','afternoon')")
BASE=[('a1',5150),('a2',2500),('a3',2000)]
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v143+', int(pg.evaluate('APP_VERSION')[1:])>=143, pg.evaluate('APP_VERSION'))
        # the flagged case: 第一台 現在 5150, 起始 6080 set before 下半場's 6xxx
        reset(pg,BASE); start_ui(pg,'a1',6080)
        ok(f'{tag} 起始 6080 on 第一台 keeps 現在 5150', cur(pg,'a1')==5150 and pg.evaluate("()=>seriesStart('a1','afternoon',seriesOf(6080,'afternoon'))")==6080, [cur(pg,'a1')])
        lock(pg); typ(pg,'6081'); pk=picker(pg)
        ok(f'{tag} 6081 typed: 第一台 lit', pk['open'] and pk['on']==['a1'], pk)
        pg.screenshot(path=f'{SH}/start6080-typed-6081-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 6081 saved -> 第一台', lots(pg)[-1][:2]==[6081,'a1'], lots(pg))
        for n,want in ((6080,'a1'),(6200,'a1'),(6999,'a1'),(6050,'a3'),(6079,'a3'),(6001,'a3'),(5160,'a1'),(5017,'a1')):
            ok(f'{tag} a1 現在5150+起始6080: {n} -> {want}', det(pg,n)==want, det(pg,n))
        reset(pg,BASE); start_ui(pg,'a1',6080); typ(pg,'6050'); pg.screenshot(path=f'{SH}/start6080-typed-6050-{w}-font{int(fs*100)}.png')
        ok(f'{tag} 6050 typed: 第三台 lit', picker(pg)['on']==['a3'], picker(pg))
        # 第三台 現在 2000 with 起始 6300, 第一台 起始 6080
        reset(pg,BASE); start_ui(pg,'a1',6080); start_ui(pg,'a3',6300)
        ok(f'{tag} 第三台 起始 6300 keeps 現在 2000', cur(pg,'a3')==2000, cur(pg,'a3'))
        for n,want in ((6050,'a3'),(6100,'a1'),(6299,'a1'),(6300,'a3'),(6500,'a3')):
            ok(f'{tag} a1 起始6080 a3 起始6300(現在2000): {n} -> {want}', det(pg,n)==want, det(pg,n))
        # 第二台 現在 2500 with 起始 5100 (5xxx shared with 第一台 現在 5150? use a1 現在 6080 to keep 5xxx free)
        reset(pg,[('a1',6080),('a2',2500),('a3',2000)]); start_ui(pg,'a2',5100)
        for n,want in ((5050,'a1'),(5100,'a2'),(5400,'a2')):
            ok(f'{tag} 第二台 起始5100(現在2500): {n} -> {want}', det(pg,n)==want, det(pg,n))
        # mixed: a1 現在 6100 (no 起), a3 起始 6080 現在 2000
        reset(pg,[('a1',6100),('a2',2500),('a3',2000)]); start_ui(pg,'a3',6080)
        for n,want in ((6090,'a3'),(6150,'a1'),(6050,'a3')):
            ok(f'{tag} a1 現在6100, a3 起始6080: {n} -> {want}', det(pg,n)==want, det(pg,n))
        # tie on 起 6080 → most recently changed
        reset(pg,BASE); start_ui(pg,'a1',6080); pg.wait_for_timeout(30); start_ui(pg,'a3',6080)
        ok(f'{tag} tie 起6080: later 第三台 wins', det(pg,6100)=='a3', det(pg,6100))
        reset(pg,BASE); start_ui(pg,'a3',6080); pg.wait_for_timeout(30); start_ui(pg,'a1',6080)
        ok(f'{tag} tie 起6080: later 第一台 wins', det(pg,6100)=='a1', det(pg,6100))
        # nothing set → static
        reset(pg,BASE); ok(f'{tag} no 起 in 6xxx: 6081 -> 第三台', det(pg,6081)=='a3', det(pg,6081))
        # manual pick wins
        reset(pg,BASE); start_ui(pg,'a1',6080); lock(pg); typ(pg,'6082')
        pg.click('[data-act="pick-machine"][data-id="a3"]'); pg.wait_for_timeout(350)
        ok(f'{tag} 6082 then tap 第三台 -> 第三台', lots(pg)[-1][:2]==[6082,'a3'], lots(pg))
        # 四碼自動存 and 選區 6
        reset(pg,BASE,auto=True); start_ui(pg,'a1',6080); lock(pg); typ(pg,'6090')
        ok(f'{tag} 四碼自動存 6090 -> 第一台', lots(pg) and lots(pg)[-1][:2]==[6090,'a1'], lots(pg))
        reset(pg,BASE,auto=True,region='6'); start_ui(pg,'a1',6080); lock(pg); typ(pg,'095')
        ok(f'{tag} 6區 095 -> 第一台', lots(pg) and lots(pg)[-1][:2]==[6095,'a1'], lots(pg))
        # 起 received from another phone (merged seriesPath, no local 起始)
        reset(pg,BASE)
        pg.evaluate("()=>{const t=Date.now(); state.seriesPath=state.seriesPath||{}; state.seriesPath.afternoon=state.seriesPath.afternoon||{}; state.seriesPath.afternoon.a1={segs:[{key:'5xxx',lo:5001,hi:5999,start:5001,at:t-1000,lastCur:null},{key:'6xxx',lo:6001,hi:6999,start:6080,at:t,lastCur:null}],ts:t}; render();}")
        ok(f'{tag} 起 6080 synced from another phone: 6081 -> 第一台, 6050 -> 第三台', det(pg,6081)=='a1' and det(pg,6050)=='a3', [det(pg,6081),det(pg,6050)])
        # single-台 numbers unchanged
        reset(pg,BASE); start_ui(pg,'a1',6080)
        ok(f'{tag} 2017 -> a3, 2600 -> a2', pg.evaluate("()=>detectMachineId(2017,'afternoon')")=='a3' and pg.evaluate("()=>detectMachineId(2600,'afternoon')")=='a2')
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
