# v140: 下半場 5xxx goes to the left 台 (first in the list, 第一台) without 「請選擇台別」;
# the 台 buttons stay open with it lit to switch; (v141: 6xxx → 第三台, see test_v141); others unchanged.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v140')
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
def lots(pg): return pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item||''])")
def picker(pg): return pg.evaluate("()=>{const s=document.getElementById('machine-pick-slot'); return {open: !!s && s.classList.contains('is-open'), on:[...document.querySelectorAll('[data-act=\"pick-machine\"].on')].map(b=>b.dataset.id)}}")
def reset(pg, auto=False, region=''):
    pg.wait_for_timeout(700)
    pg.evaluate(f"()=>{{dismissActionToast(); clearDraft(); if(typeof unlockItem==='function') unlockItem(); draftItem=''; variantPick=null; state.lots=[]; state.autoSave4={'true' if auto else 'false'}; state.lotRegionByHalf=Object.assign(state.lotRegionByHalf||{{}},{{afternoon:'{region}'}}); render();}}")
    pg.wait_for_timeout(150)
def typ(pg, d):
    for k in d: pg.click(f'.keypad .key[data-v="{k}"]')
    pg.wait_for_timeout(250)
def tap_item(pg, n='櫛瓜'):
    pg.evaluate("(n)=>{const b=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(x=>x.dataset.name===n); b.scrollIntoView({block:'center'});}", n)
    pg.click(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]'); pg.wait_for_timeout(350)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v140+', int(pg.evaluate('APP_VERSION')[1:])>=140)
        names=pg.evaluate("()=>state.machines.afternoon.map(m=>[m.id,m.name])")
        ok(f'{tag} 下半場 台 list (left→right) 第一/二/三台', [x[0] for x in names]==['a1','a2','a3'], names)
        # 1) type 5017, the 台 buttons open with 第一台 lit, tap an item -> saved to 第一台, no prompt
        pg.evaluate("()=>{state.currentHalf='afternoon'; render();}")
        reset(pg)
        typ(pg,'5017')
        pk=picker(pg)
        ok(f'{tag} 5017 typed: 台 buttons open, 第一台 lit', pk['open'] and pk['on']==['a1'], pk)
        chip=pg.evaluate("()=>{const c=document.querySelector('.machine-chip'); return c?[c.textContent.trim(), c.className]:null}")
        ok(f'{tag} 5017: chip shows the left 台, not 請選台', chip and '請選台' not in chip[0] and 'warn' not in chip[1], chip)
        pg.screenshot(path=f'{SH}/typed-5017-{w}-font{int(fs*100)}.png')
        tap_item(pg)
        t=pg.evaluate("()=>toastMsg")
        ok(f'{tag} 5017 + item -> saved to 第一台 without 請選擇台別', lots(pg)==[[5017,'a1','櫛瓜']] and '請選擇台別' not in t, [lots(pg), t])
        ok(f'{tag} saved toast names the 台', '第一' in t, t)
        pg.screenshot(path=f'{SH}/saved-5017-left-{w}-font{int(fs*100)}.png')
        # 2) switch before saving: type 5018, tap 第二台 -> saved to 第二台
        reset(pg)
        typ(pg,'5018')
        tap_item(pg)  # item first? no: pick 台 first, then item
        ok(f'{tag} (control) 5018 + item -> 第一台', lots(pg)==[[5018,'a1','櫛瓜']], lots(pg))
        reset(pg)
        pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
        typ(pg,'5019')
        pg.click('[data-act="pick-machine"][data-id="a2"]'); pg.wait_for_timeout(350)
        ok(f'{tag} 5019, tap 第二台 -> saved to 第二台', lots(pg)==[[5019,'a2','櫛瓜']], lots(pg))
        # 3) 四碼自動存 on: 5020 saves at once to 第一台
        reset(pg, auto=True)
        pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
        typ(pg,'5020')
        ok(f'{tag} 四碼自動存 5020 -> 第一台, no prompt', lots(pg)==[[5020,'a1','櫛瓜']] and '請選擇台別' not in pg.evaluate("()=>toastMsg"), [lots(pg), pg.evaluate("()=>toastMsg")])
        # 4) 選區 5 + 021 + item
        reset(pg, region='5')
        typ(pg,'21')
        pk=picker(pg)
        ok(f'{tag} 5區 + 21 (=5021): 台 buttons open, 第一台 lit', pk['open'] and pk['on']==['a1'] and pg.evaluate("()=>draftNum")=='5021', [pk, pg.evaluate("()=>draftNum")])
        pg.screenshot(path=f'{SH}/region5-typed-{w}-font{int(fs*100)}.png')
        tap_item(pg)
        ok(f'{tag} 5區 5021 + item -> 第一台', lots(pg)==[[5021,'a1','櫛瓜']], lots(pg))
        # 5) after saving: 移到別台 in the lot sheet moves it to 第二台
        pg.evaluate("()=>{ openLotActions ? openLotActions(state.lots[0].id) : (modal={type:'lot-actions', id: state.lots[0].id}); render(); }") if pg.evaluate("()=>typeof openLotActions==='function'") else pg.evaluate("()=>{ modal={type:'lot-actions', id: state.lots[0].id}; render(); }")
        pg.wait_for_timeout(300)
        mv=pg.locator('[data-act="move-lot"][data-v="a2"]')
        ok(f'{tag} lot sheet offers 移到第二台', mv.count()==1, mv.count())
        if mv.count():
            mv.scroll_into_view_if_needed(); pg.screenshot(path=f'{SH}/sheet-move-{w}-font{int(fs*100)}.png')
            mv.click(); pg.wait_for_timeout(300)
            ok(f'{tag} 移到第二台 works', lots(pg)==[[5021,'a2','櫛瓜']], lots(pg))
        # 6) v141: 6xxx now defaults to the right 台 (第三台); the 6xxx details are in test_v141_right_tai.py
        reset(pg)
        pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
        typ(pg,'6017')
        pk=picker(pg)
        ok(f'{tag} 6017 (v141+): 台 buttons open, 第三台 lit', pk['open'] and pk['on']==['a3'], pk)
        pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 6017 (v141+) save -> 第三台', lots(pg)==[[6017,'a3','櫛瓜']], lots(pg))
        # 7) single-台 numbers unchanged (2017 -> 第三台? 2000-2499 = 第三台; 2600 -> 第二台)
        for n,mid in (('2017','a3'),('2600','a2')):
            reset(pg); pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }"); typ(pg,n)
            ok(f'{tag} {n}: 台 buttons closed', not picker(pg)['open'], picker(pg))
            pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
            ok(f'{tag} {n} -> {mid}', lots(pg)==[[int(n),mid,'櫛瓜']], lots(pg))
        # 8) 上半場 unchanged
        pg.evaluate("()=>{state.currentHalf='morning'; render();}")
        ok(f'{tag} 上半場 1017 -> m1, no 台 buttons', pg.evaluate("()=>detectMachineId(1017,'morning')")=='m1' and pg.evaluate("()=>leftDefaultMachineId(5017,'morning')")=='')
        # 9) a reordered 台 list: left = first in the list
        r=pg.evaluate("()=>{const save=state.machines.afternoon; state.machines.afternoon=[save[1],save[0],save[2]]; const id=detectMachineId(5017,'afternoon'); state.machines.afternoon=save; return id;}")
        ok(f'{tag} left = first 台 in the list (reordered -> 第二台)', r=='a2', r)
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
