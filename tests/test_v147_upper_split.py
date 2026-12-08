# v147: 上半場 3xxx split follows today's 起/現在 of the two 水菜 台 (Frank 12/04: 水菜 started at 3300, not 3500).
# Closest 起/現在 ≤ N wins (tie → most recent); none → split (3500 when nothing set). Manual pick wins.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os, time, json
URL=os.environ.get('URL_OVERRIDE',URL)
SYNC=os.environ.get('SYNC','local')   # 'local' = two phones in a room on the local server, '' = skip
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v147'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
def lots(pg): return pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item||''])")
def picker(pg): return pg.evaluate("()=>{const s=document.getElementById('machine-pick-slot'); return {open: !!s && s.classList.contains('is-open'), on:[...document.querySelectorAll('[data-act=\"pick-machine\"].on')].map(b=>b.dataset.id)}}")
def reset(pg, cur=(), auto=False, seed=False):
    pg.wait_for_timeout(300)
    pg.evaluate(f"""()=>{{dismissActionToast(); clearDraft(); if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftMachineId=''; variantPick=null;
      state.lots=[]; state.autoSave4={'true' if auto else 'false'}; state.lotRegionByHalf=Object.assign(state.lotRegionByHalf||{{}},{{morning:''}});
      state.currentNumbers.morning={{}}; state.progressAnchors=state.progressAnchors||{{}}; state.progressAnchors.morning={{}};
      state.seriesPath=state.seriesPath||{{}}; state.seriesPath.morning={{}};
      if(state.seriesPlans && state.seriesPlans.morning) state.seriesPlans.morning={{}};
      state.autoAdvance=false; state.currentHalf='morning'; {'applyFixedStartPrefills();' if seed else ''} render();}}""")
    for mid,c in cur: pg.evaluate("([m,c])=>setProgress(m,c,'morning',{silentAdopt:true})",[mid,c])
    pg.evaluate("()=>{pendingAdopt=null; modal=null; dismissActionToast(); toastMsg=''; render();}")
def start_ui(pg, mid, n, keep_modal=False):
    pg.evaluate("(m)=>{state.tab='live'; render(); openSetStart(m);}", mid); pg.wait_for_timeout(250)
    pg.evaluate("(n)=>{editStart.value=String(n); editStart.fresh=false; commitSetStart();}", n); pg.wait_for_timeout(250)
    if not keep_modal: pg.evaluate("()=>{pendingAdopt=null; modal=null; dismissActionToast(); toastMsg=''; state.tab='note'; render();}"); pg.wait_for_timeout(200)
def typ(pg, d):
    for k in d: pg.click(f'.keypad .key[data-v="{k}"]')
    pg.wait_for_timeout(250)
def lock(pg): pg.evaluate("()=>{ state.tab='note'; render(); draftItem='青花筍'; itemLocked=true; render(); }")
def det(pg,n): return pg.evaluate(f"()=>detectMachineId({n},'morning')")
def cur(pg,m): return pg.evaluate(f"()=>currentOf('{m}','morning')")
def ser(pg,n): return pg.evaluate(f"()=>seriesOf({n},'morning')")
def rng_issue(pg,num,mid): return pg.evaluate(f"()=>{{const l={{id:'t',number:{num},machineId:'{mid}',half:'morning',day:state.day,item:'青花筍',status:'pending'}}; const r=lotRangeIssue(l); return r? (r.msg||r.text||JSON.stringify(Object.keys(r))) : null;}}")
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412:
            ok('version v147+', int(pg.evaluate('APP_VERSION')[1:])>=147, pg.evaluate('APP_VERSION'))
            ok('台 ranges unchanged (水菜 3001–3499, 第三台 3500–3999)', pg.evaluate("()=>JSON.stringify(state.machines.morning.map(m=>[m.id,m.ranges]))")==json.dumps([["m1",[{"start":1001,"end":1999}]],["m2",[{"start":3001,"end":3499}]],["m3",[{"start":3500,"end":3999}]]],separators=(',',':')), pg.evaluate("()=>JSON.stringify(state.machines.morning.map(m=>[m.id,m.ranges]))"))
        # no position → old split
        reset(pg)
        for n,want in ((3001,'m2'),(3499,'m2'),(3500,'m3'),(3999,'m3'),(1500,'m1')):
            ok(f'{tag} nothing set: {n} -> {want}', det(pg,n)==want, det(pg,n))
        reset(pg,seed=True)
        ok(f'{tag} new-day seeds 水菜 3001 / 第三台 3500', cur(pg,'m2')==3001 and cur(pg,'m3')==3500, [cur(pg,'m2'),cur(pg,'m3')])
        for n,want in ((3001,'m2'),(3499,'m2'),(3500,'m3'),(3800,'m3')):
            ok(f'{tag} seeded only: {n} -> {want}', det(pg,n)==want, det(pg,n))
        # Frank's case: 第三台 起始 3300 (via the 起始 sheet) on a seeded day
        reset(pg,seed=True); start_ui(pg,'m3',3300)
        ok(f'{tag} 第三台 起 = 3300', pg.evaluate("()=>displayStartOf('m3','morning')")==3300, pg.evaluate("()=>displayStartOf('m3','morning')"))
        for n,want in ((3300,'m3'),(3350,'m3'),(3499,'m3'),(3600,'m3'),(3999,'m3'),(3001,'m2'),(3150,'m2'),(3299,'m2')):
            ok(f'{tag} 第三台 起始3300: {n} -> {want}', det(pg,n)==want, det(pg,n))
        s=ser(pg,3350); s2=ser(pg,3200)
        ok(f'{tag} 號段 split at 3300 (第三台 3300–3999, 水菜 3001–3299)', s['lo']==3300 and s['hi']==3999 and s2['hi']==3299, [s,s2])
        lock(pg); typ(pg,'3350'); chip=pg.evaluate("()=>{const c=document.querySelector('.machine-chip'); return c? c.getAttribute('aria-label'):''}")
        ok(f'{tag} 3350 typed: chip says 第三台', chip=='第三台', chip)
        pg.screenshot(path=f'{SH}/start3300-typed-3350-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 3350 saved -> 第三台', lots(pg)[-1][:2]==[3350,'m3'], lots(pg))
        ok(f'{tag} 防呆 quiet for 3350 on 第三台 / 3600 on 水菜 (split 3700)', rng_issue(pg,3350,'m3') is None, rng_issue(pg,3350,'m3'))
        typ(pg,'3120'); pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 3120 saved -> 水菜', lots(pg)[-1][:2]==[3120,'m2'], lots(pg))
        # 第三台 現在 typed 3300 (no 起始 sheet) → 起 follows, runs 3300→3999 without wrapping
        reset(pg,seed=True); pg.evaluate("()=>setProgress('m3',3300,'morning',{silentAdopt:true, typed:true})")
        ok(f'{tag} 現在 3300 on 第三台: 起 3300, 3400 -> 第三台, 3250 -> 水菜', pg.evaluate("()=>displayStartOf('m3','morning')")==3300 and det(pg,3400)=='m3' and det(pg,3250)=='m2', [pg.evaluate("()=>displayStartOf('m3','morning')"),det(pg,3400),det(pg,3250)])
        walk=pg.evaluate("()=>{const s=seriesOf(3495,'morning'); return walkSeries(3495,10,seriesStart('m3','morning',s),s,'morning').n}")
        ok(f'{tag} 第三台 3495 +10 → 3505 (no wrap at 3499)', walk==3505, walk)
        walk2=pg.evaluate("()=>{const s=seriesOf(3295,'morning'); return walkSeries(3295,10,seriesStart('m2','morning',s),s,'morning').n}")
        ok(f'{tag} 水菜 3295 +10 stops at 3299', walk2==3299, walk2)
        # 3500+ on 水菜: 第三台 起始 3700
        reset(pg,seed=True); start_ui(pg,'m3',3700)
        for n,want in ((3600,'m2'),(3699,'m2'),(3700,'m3'),(3900,'m3'),(3100,'m2')):
            ok(f'{tag} 第三台 起始3700: {n} -> {want}', det(pg,n)==want, det(pg,n))
        ok(f'{tag} 防呆 quiet for 3600 on 水菜', rng_issue(pg,3600,'m2') is None, rng_issue(pg,3600,'m2'))
        # 水菜 現在 in the 35xx too (closest ≤ N): 水菜 起始 3001, 第三台 3300, 水菜 現在 typed 3400 later
        reset(pg,seed=True); start_ui(pg,'m3',3300); pg.wait_for_timeout(30); pg.evaluate("()=>setProgress('m2',3400,'morning',{silentAdopt:true})")
        ok(f'{tag} 水菜 現在 3400 & 第三台 3300: 3450 -> 水菜, 3350 -> 第三台', det(pg,3450)=='m2' and det(pg,3350)=='m3', [det(pg,3450),det(pg,3350)])
        # tie → most recent
        reset(pg); start_ui(pg,'m2',3300); pg.wait_for_timeout(30); start_ui(pg,'m3',3300)
        ok(f'{tag} tie 起3300: later 第三台 wins', det(pg,3310)=='m3', det(pg,3310))
        # manual pick wins
        reset(pg,seed=True); start_ui(pg,'m3',3300); lock(pg); typ(pg,'3360')
        pg.evaluate("()=>document.querySelector('[data-act=\"pick-machine\"][data-id=\"m2\"]').click()"); pg.wait_for_timeout(350)
        if not (lots(pg) and lots(pg)[-1][0]==3360): pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 3360 then tap 水菜 -> 水菜', lots(pg) and lots(pg)[-1][:2]==[3360,'m2'], lots(pg))
        # 四碼自動存
        reset(pg,auto=True,seed=True); start_ui(pg,'m3',3300); lock(pg); typ(pg,'3320')
        ok(f'{tag} 四碼自動存 3320 -> 第三台', lots(pg) and lots(pg)[-1][:2]==[3320,'m3'], lots(pg))
        reset(pg,auto=True,seed=True); start_ui(pg,'m3',3300); lock(pg); typ(pg,'3210')
        ok(f'{tag} 四碼自動存 3210 -> 水菜', lots(pg) and lots(pg)[-1][:2]==[3210,'m2'], lots(pg))
        # lots already on 水菜 3300+ before the start was known → offer to move them (one tap)
        reset(pg,seed=True)
        pg.evaluate("()=>{state.lots.push({id:'x1',day:state.day,half:'morning',number:3400,machineId:'m2',item:'青花筍',status:'pending',createdAt:Date.now()},{id:'x2',day:state.day,half:'morning',number:3200,machineId:'m2',item:'青花筍',status:'pending',createdAt:Date.now()}); render();}")
        pg.evaluate("()=>{state.tab='live'; render(); setProgress('m3',3300,'morning',{typed:true}); offerAdoptIfNeeded();}"); pg.wait_for_timeout(250)
        md=pg.evaluate("()=>modal && {t:modal.type,title:modal.title,body:modal.body}")
        ok(f'{tag} 現在 3300 on 第三台 offers to move 水菜 3400 only', bool(md) and md['title']=='移到這台？' and '（1 筆）' in md['body'], md)
        pg.screenshot(path=f'{SH}/adopt-offer-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>modal.onOk()"); pg.wait_for_timeout(250)
        ok(f'{tag} after 移過去: 3400 on 第三台, 3200 stays 水菜', sorted(lots(pg))==[[3200,'m2','青花筍'],[3400,'m3','青花筍']], lots(pg))
        # synced from a v146 phone: its seg is stored under the old 30xx key
        reset(pg,seed=True)
        pg.evaluate("()=>{const t=Date.now(); state.seriesPath.morning.m3={segs:[{key:'35xx',lo:3500,hi:3999,start:3500,at:t-5000,lastCur:null},{key:'30xx',lo:3001,hi:3499,start:3300,at:t,lastCur:null}],ts:t}; state.progressAnchors.morning.m3={number:3300,at:t,paused:true,ended:false}; render();}")
        ok(f'{tag} old-phone 起 3300 synced: 3350 -> 第三台, 3250 -> 水菜', det(pg,3350)=='m3' and det(pg,3250)=='m2', [det(pg,3350),det(pg,3250)])
        segs=pg.evaluate("()=>pathEntry('m3','morning').segs.map(s=>[s.key,s.lo,s.hi,s.start])")
        ok(f'{tag} stored 號段 normalised to one 35xx 3300–3999', segs==[['35xx',3300,3999,3300]], segs)
        # 1xxx and 下半場 untouched
        ok(f'{tag} 下半場 6xxx/5xxx untouched', pg.evaluate("()=>seriesOf(6100,'afternoon').key")=='6xxx' and pg.evaluate("()=>detectMachineId(2017,'afternoon')")=='a3')
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    if SYNC:
        # two phones in a room: A sets 第三台 起始 3300, B's 3350 goes to 第三台 and shows on A
        import subprocess
        if SYNC=='local': subprocess.run(['bash','/workspace/auction-bid-app-notes/sync-diag/srv.sh'],capture_output=True)
        def phone(name):
            st=base_state('morning', syncDisplayName=name, syncNamePrompted=True, planItems=[])
            return open_page(b,412,1.0,st,url=URL)
        def wait(fn,t=15):
            e=time.time()+t
            while time.time()<e:
                try:
                    v=fn()
                    if v: return v
                except Exception: pass
                time.sleep(0.3)
            return None
        A=phone('阿明'); A.evaluate('()=>createSyncRoom()')
        code=wait(lambda: A.evaluate('()=>state.syncRoom||""'))
        B=phone('老婆'); B.evaluate(f'()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})')
        okj=wait(lambda: B.evaluate('()=>!!state.syncRoom && !state.syncPending && currentStatus()==="online"'))
        ok('sync: B joined A\'s room', bool(okj))
        start_ui(A,'m3',3300)
        got=wait(lambda: B.evaluate("()=>detectMachineId(3350,'morning')==='m3' && detectMachineId(3250,'morning')==='m2'"))
        ok('sync: A\'s 第三台 起始 3300 reaches B (3350 -> 第三台, 3250 -> 水菜)', bool(got), [B.evaluate("()=>detectMachineId(3350,'morning')"), B.evaluate("()=>JSON.stringify(state.seriesPath.morning)")])
        lock(B); typ(B,'3350'); B.evaluate("()=>saveLot()")
        seen=wait(lambda: A.evaluate("()=>state.lots.some(l=>l.number===3350 && l.machineId==='m3')"))
        ok('sync: B saves 3350 -> 第三台, A sees it on 第三台', bool(seen), A.evaluate("()=>state.lots.map(l=>[l.number,l.machineId])"))
        A.context.close(); B.context.close()
        if SYNC=='local': subprocess.run(['pkill','-f','sync-diag-local-server'])
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
