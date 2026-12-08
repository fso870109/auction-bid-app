# v142: 下半場 shared numbers (5xxx/6xxx) follow where each 台 is today: among the 台 sharing N,
# the one whose 現在 is in N's 號段 with the closest reference (that 號段's 起, else 現在) ≤ N wins;
# none → v140/v141 side (5xxx 第一台, 6xxx 第三台). Manual pick wins; single-台 numbers unchanged.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v142'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
def lots(pg): return pg.evaluate("()=>state.lots.filter(l=>!String(l.id).startsWith('fx')).map(l=>[l.number,l.machineId,l.item||''])")
def picker(pg): return pg.evaluate("()=>{const s=document.getElementById('machine-pick-slot'); return {open: !!s && s.classList.contains('is-open'), on:[...document.querySelectorAll('[data-act=\"pick-machine\"].on')].map(b=>b.dataset.id)}}")
FIX="""(()=>{const d=state.day,t=Date.now()-600000; return [[6050,'a3'],[6080,'a3'],[6200,'a3']].map(([n,m],i)=>({id:'fx'+i,day:d,half:'afternoon',machineId:m,number:n,note:'',item:'冬瓜',size:'',status:'pending',priority:'watch',qty:1,createdAt:t+i}))})()"""
def reset(pg, pos, auto=False, region=''):
    # pos: list of (machineId, 現在, 起 or None) applied in order (later = more recent)
    pg.wait_for_timeout(600)
    pg.evaluate(f"""()=>{{dismissActionToast(); clearDraft(); if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftMachineId=''; variantPick=null;
      state.lots={FIX}; state.autoSave4={'true' if auto else 'false'}; state.lotRegionByHalf=Object.assign(state.lotRegionByHalf||{{}},{{afternoon:'{region}'}});
      state.currentNumbers.afternoon={{}}; state.progressAnchors=state.progressAnchors||{{}}; state.progressAnchors.afternoon={{}};
      if(state.seriesPath && state.seriesPath.afternoon) state.seriesPath.afternoon={{}};
      if(state.seriesPlans && state.seriesPlans.afternoon) state.seriesPlans.afternoon={{}};
      state.autoAdvance=false; state.currentHalf='afternoon'; render();}}""")
    for i,(mid,cur,start) in enumerate(pos):
        pg.evaluate("([m,c,s,i])=>{ if(s!=null) setSeriesStart(m,s,'afternoon'); setProgress(m,c,'afternoon',{silentAdopt:true}); const a=state.progressAnchors.afternoon[m]; if(a) a.at=Date.now()-100000+i*1000; }", [mid,cur,start,i])
    pg.evaluate("()=>{pendingAdopt=null; modal=null; dismissActionToast(); toastMsg=''; render();}")
    pg.wait_for_timeout(150)
def typ(pg, d):
    for k in d: pg.click(f'.keypad .key[data-v="{k}"]')
    pg.wait_for_timeout(250)
def lock(pg): pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
def det(pg,n): return pg.evaluate(f"()=>leftDefaultMachineId({n},'afternoon')")
def typed_save(pg,n):
    lock(pg); typ(pg,str(n)); pk=picker(pg); pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
    l=lots(pg); return pk, (l[-1][1] if l else None)
def layout(pg): return pg.evaluate("()=>{const r=s=>{const e=document.querySelector(s); if(!e) return null; const b=e.getBoundingClientRect(); return [Math.round(b.x),Math.round(b.y),Math.round(b.width),Math.round(b.height)]}; return [r('.keypad'), r('#machine-pick-slot'), r('.machine-chip'), document.documentElement.scrollWidth<=innerWidth]}")
SCEN=[('a1',6080,6080),('a2',2500,None),('a3',2000,None)]   # Frank 12/03: 第一台 起/現在 6080, 第二台 2500, 第三台 2000
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v142+', int(pg.evaluate('APP_VERSION')[1:])>=142, pg.evaluate('APP_VERSION'))
        reset(pg,SCEN)
        cur=pg.evaluate("()=>['a1','a2','a3'].map(m=>currentOf(m,'afternoon'))")
        ok(f'{tag} scenario: 現在 a1 6080 / a2 2500 / a3 2000', cur==[6080,2500,2000], cur)
        lock(pg); typ(pg,'6081'); pk=picker(pg)
        ok(f'{tag} 6081 typed: 第一台 lit', pk['open'] and pk['on']==['a1'], pk)
        chip=pg.evaluate("()=>{const c=document.querySelector('.machine-chip'); return c?[c.textContent.trim(), c.title||'']:null}")
        ok(f'{tag} 6081 chip shows 第一', chip and '第一' in chip[0], chip)
        L=layout(pg); pg.screenshot(path=f'{SH}/typed-6081-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 6081 saved -> 第一台, toast names it', lots(pg)[-1][:2]==[6081,'a1'] and '第一' in pg.evaluate("()=>toastMsg"), [lots(pg), pg.evaluate("()=>toastMsg")])
        for n,want in ((6200,'a1'),(6080,'a1'),(6050,'a3')):   # same numbers as 第三台's rows: check the default only (saving would be a duplicate)
            reset(pg,SCEN); lock(pg); typ(pg,str(n)); pk=picker(pg)
            ok(f'{tag} scenario {n} -> {want} lit', pk['on']==[want] and det(pg,n)==want, [pk, det(pg,n)])
        for n,want in ((6201,'a1'),(6999,'a1'),(6060,'a3'),(6001,'a3')):
            reset(pg,SCEN); pk,got=typed_save(pg,n)
            ok(f'{tag} scenario {n} -> {want}', got==want and pk['on']==[want], [got,pk])
        reset(pg,SCEN); typ(pg,'6050'); pg.screenshot(path=f'{SH}/typed-6050-{w}-font{int(fs*100)}.png')
        reset(pg,[]); lock(pg); typ(pg,'6081'); L2=layout(pg)
        ok(f'{tag} layout same as static default, no h-scroll', L==L2 and L[3], [L,L2])
        for n in (6081,6500):
            reset(pg,[('a1',5017,None),('a2',2500,None),('a3',2000,None)])
            pk,got=typed_save(pg,n); ok(f'{tag} no 6xxx position: {n} -> 第三台', got=='a3', [got,pk])
        reset(pg,[]); ok(f'{tag} nothing set: 6081 -> a3, 5017 -> a1', det(pg,6081)=='a3' and det(pg,5017)=='a1', [det(pg,6081),det(pg,5017)])
        reset(pg,SCEN); pk,got=typed_save(pg,5017); ok(f'{tag} scenario 5017 -> 第一台 (static)', got=='a1', [got,pk])
        P5=[('a1',5150,5150),('a2',5001,5001),('a3',2000,None)]
        for n,want in ((5100,'a2'),(5150,'a1'),(5300,'a1'),(5001,'a2')):
            reset(pg,P5); pk,got=typed_save(pg,n); ok(f'{tag} 5xxx a1@5150 a2@5001: {n} -> {want}', got==want, [got,pk])
        reset(pg,[('a1',6080,None),('a2',5040,None)])
        ok(f'{tag} a2 現在 5040: 5030 behind -> static 第一台, 5041 -> 第二台', det(pg,5030)=='a1' and det(pg,5041)=='a2', [det(pg,5030),det(pg,5041)])
        T=[('a1',6080,6080),('a3',6001,6001)]
        for n,want in ((6050,'a3'),(6079,'a3'),(6100,'a1'),(6080,'a1')):
            reset(pg,T); ok(f'{tag} a1@6080 a3@6001: {n} -> {want}', det(pg,n)==want, det(pg,n))
        reset(pg,[('a1',6080,6080),('a3',6080,6080)]); ok(f'{tag} tie 6080: most recently moved (第三台) wins', det(pg,6100)=='a3', det(pg,6100))
        reset(pg,[('a3',6080,6080),('a1',6080,6080)]); ok(f'{tag} tie 6080: most recently moved (第一台) wins', det(pg,6100)=='a1', det(pg,6100))
        # 第二台 跳號 (5xxx): a2 jumped to 5100, a1 still 6080 → 5050 behind it = static 第一台; 5100/5200 → 第二台
        for n,want in ((5050,'a1'),(5100,'a2'),(5200,'a2')):
            reset(pg,[('a1',6080,6080),('a2',5100,5100),('a3',2000,None)]); ok(f'{tag} 第二台 跳到 5100: {n} -> {want}', det(pg,n)==want, det(pg,n))
        # 第三台 跳號 (6xxx): a3 jumped to 6300 while a1 at 6080 → 6050 static 第三台, 6100 第一台, 6300/6400 第三台
        for n,want in ((6050,'a3'),(6100,'a1'),(6299,'a1'),(6300,'a3'),(6400,'a3')):
            reset(pg,[('a1',6080,6080),('a2',2500,None),('a3',6300,6300)]); ok(f'{tag} 第三台 跳到 6300 (第一台 6080): {n} -> {want}', det(pg,n)==want, det(pg,n))
        # via the real 跳到 on 第二台: a2 at 49xx with 跳到 5100
        reset(pg,[('a1',6080,6080),('a2',4990,None),('a3',2000,None)])
        pg.evaluate("()=>{setJumpTarget('a2',5100,'afternoon'); jumpToNextSegment('a2'); dismissActionToast(); toastMsg=''; render();}"); pg.wait_for_timeout(300)
        c2=pg.evaluate("()=>currentOf('a2','afternoon')")
        ok(f'{tag} 跳到 5100 on 第二台 -> 現在 5100; 5101 -> 第二台, 5050 -> 第一台', c2==5100 and det(pg,5101)=='a2' and det(pg,5050)=='a1', [c2, det(pg,5101), det(pg,5050)])
        reset(pg,[('a1',6150,6080),('a3',2000,None)]); ok(f'{tag} a1 起 6080 現在 6150: 6100 -> a1', det(pg,6100)=='a1', det(pg,6100))
        reset(pg,[('a1',5980,None),('a2',2500,None),('a3',2000,None)])
        pg.evaluate("()=>{setJumpTarget('a1',6080,'afternoon'); jumpToNextSegment('a1'); dismissActionToast(); toastMsg=''; render();}"); pg.wait_for_timeout(300)
        c1=pg.evaluate("()=>currentOf('a1','afternoon')")
        ok(f'{tag} 跳到 6080 on 第一台 -> 現在 6080', c1==6080, c1)
        pk,got=typed_save(pg,6081); ok(f'{tag} after 跳到: 6081 -> 第一台', got=='a1', [got,pk])
        reset(pg,SCEN); lock(pg); typ(pg,'6082')
        pg.click('[data-act="pick-machine"][data-id="a3"]'); pg.wait_for_timeout(350)
        ok(f'{tag} 6082 then tap 第三台 -> 第三台 (manual wins)', lots(pg)[-1][:2]==[6082,'a3'], lots(pg))
        reset(pg,SCEN,auto=True); lock(pg); typ(pg,'6090')
        ok(f'{tag} 四碼自動存 6090 -> 第一台', lots(pg) and lots(pg)[-1][:2]==[6090,'a1'] and '請選擇台別' not in pg.evaluate("()=>toastMsg"), [lots(pg), pg.evaluate("()=>toastMsg")])
        reset(pg,SCEN,auto=True,region='6'); lock(pg); typ(pg,'095')
        ok(f'{tag} 6區 095 (=6095) -> 第一台', lots(pg) and lots(pg)[-1][:2]==[6095,'a1'], lots(pg))
        reset(pg,SCEN,auto=True,region='6'); lock(pg); typ(pg,'060')
        ok(f'{tag} 6區 060 (=6060) -> 第三台', lots(pg) and lots(pg)[-1][:2]==[6060,'a3'], lots(pg))
        for n,mid in ((2017,'a3'),(2600,'a2')):
            reset(pg,SCEN); pk,got=typed_save(pg,n)
            ok(f'{tag} {n} -> {mid}, 台 buttons closed', got==mid and not pk['open'], [got,pk])
        reset(pg,[('a2',2500,None),('a3',2000,None)])
        pg.evaluate("()=>{state.progressAnchors.afternoon.a1={number:6080,at:Date.now(),paused:true,ended:false,cleared:false}; state.currentNumbers.afternoon.a1=6080; render();}"); pg.wait_for_timeout(200)
        ok(f'{tag} position merged from another phone: 6081 -> 第一台', det(pg,6081)=='a1', det(pg,6081))
        ok(f'{tag} 上半場 unaffected', pg.evaluate("()=>positionDefaultOf(1017,'morning')")==None and pg.evaluate("()=>detectMachineId(1017,'morning')")=='m1')
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
