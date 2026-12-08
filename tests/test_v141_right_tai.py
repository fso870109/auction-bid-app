# v141: 下半場 6xxx goes to the right 台 (last of the 台 sharing it, 第三台・瓜果) without
# 「請選擇台別」, same as v140 does for 5xxx → 第一台; manual 台 pick still wins; layout unchanged.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v141'); os.makedirs(SH,exist_ok=True)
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
def lock(pg): pg.evaluate("()=>{ draftItem='櫛瓜'; itemLocked=true; render(); }")
def tap_item(pg, n='櫛瓜'):
    pg.evaluate("(n)=>{const b=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(x=>x.dataset.name===n); b.scrollIntoView({block:'center'});}", n)
    pg.click(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]'); pg.wait_for_timeout(350)
def layout(pg): return pg.evaluate("()=>{const r=s=>{const e=document.querySelector(s); if(!e) return null; const b=e.getBoundingClientRect(); return [Math.round(b.x),Math.round(b.y),Math.round(b.width),Math.round(b.height)]}; return [r('.keypad'), r('#machine-pick-slot'), r('.machine-chip'), document.documentElement.scrollWidth<=innerWidth]}")
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v141+', int(pg.evaluate('APP_VERSION')[1:])>=141, pg.evaluate('APP_VERSION'))
        pg.evaluate("()=>{state.currentHalf='afternoon'; render();}")
        ok(f'{tag} 第三台・瓜果 covers 2000–2499 + 6001–6999', pg.evaluate("()=>JSON.stringify(state.machines.afternoon.find(m=>m.id==='a3').ranges.map(r=>[r.start,r.end]))")=='[[2000,2499],[6001,6999]]')
        # 1) 6001 typed: buttons open with 第三台 lit; chip shows it; item -> saved to 第三台
        reset(pg); typ(pg,'6001')
        pk=picker(pg)
        ok(f'{tag} 6001 typed: 台 buttons open, 第三台 lit', pk['open'] and pk['on']==['a3'], pk)
        chip=pg.evaluate("()=>{const c=document.querySelector('.machine-chip'); return c?[c.textContent.trim(), c.className, c.title||'']:null}")
        ok(f'{tag} 6001 chip shows 第三 (not 請選台)', chip and '請選台' not in chip[0] and 'warn' not in chip[1] and '三' in chip[0], chip)
        vis=pg.evaluate("()=>{const b=document.querySelector('[data-act=\"pick-machine\"].on'); if(!b) return null; const r=b.parentElement.getBoundingClientRect(), q=b.getBoundingClientRect(); return [Math.round(q.left-r.left), Math.round(r.right-q.right)]}")
        ok(f'{tag} lit 第三台 fully visible in the 台 row', vis and vis[0]>=-2 and vis[1]>=-2, vis)
        L6=layout(pg)
        pg.screenshot(path=f'{SH}/typed-6001-{w}-font{int(fs*100)}.png')
        tap_item(pg)
        t=pg.evaluate("()=>toastMsg")
        ok(f'{tag} 6001 + item -> 第三台 without 請選擇台別', lots(pg)==[[6001,'a3','櫛瓜']] and '請選擇台別' not in t, [lots(pg),t])
        ok(f'{tag} saved toast names 第三台', '第三' in t, t)
        # 2) layout: same boxes as a 5xxx default (v140) — no layout change
        reset(pg); typ(pg,'5001'); L5=layout(pg)
        ok(f'{tag} layout same as 5001 (v140) and no h-scroll', L5==L6 and L6[3], [L5,L6])
        # 3) manual pick wins: 6002 then tap 第一台 -> 第一台
        reset(pg); lock(pg); typ(pg,'6002')
        pg.click('[data-act="pick-machine"][data-id="a1"]'); pg.wait_for_timeout(350)
        ok(f'{tag} 6002, tap 第一台 -> 第一台 (manual wins)', lots(pg)==[[6002,'a1','櫛瓜']], lots(pg))
        # 3b) pick 台 before typing (draftMachineId) wins too
        reset(pg); pg.evaluate("()=>{ draftMachineId='a1'; render(); }")
        ok(f'{tag} preselected 第一台 -> detect 6003 = a1', pg.evaluate("()=>detectMachineId(6003,'afternoon')")=='a1')
        # 4) 四碼自動存: 6020 saves at once to 第三台
        reset(pg, auto=True); lock(pg); typ(pg,'6020')
        ok(f'{tag} 四碼自動存 6020 -> 第三台, no prompt', lots(pg)==[[6020,'a3','櫛瓜']] and '請選擇台別' not in pg.evaluate("()=>toastMsg"), [lots(pg), pg.evaluate("()=>toastMsg")])
        # 5) 選區 6 + 021
        reset(pg, region='6'); typ(pg,'21')
        pk=picker(pg)
        ok(f'{tag} 6區 + 21 (=6021): 第三台 lit', pk['open'] and pk['on']==['a3'] and pg.evaluate("()=>draftNum")=='6021', [pk, pg.evaluate("()=>draftNum")])
        tap_item(pg)
        ok(f'{tag} 6區 6021 + item -> 第三台', lots(pg)==[[6021,'a3','櫛瓜']], lots(pg))
        # 6) 5xxx unchanged -> 第一台
        reset(pg); lock(pg); typ(pg,'5017')
        pk=picker(pg)
        ok(f'{tag} 5017 still 第一台 lit', pk['on']==['a1'], pk)
        pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        ok(f'{tag} 5017 -> 第一台', lots(pg)==[[5017,'a1','櫛瓜']], lots(pg))
        # 7) single-台 numbers unchanged
        for n,mid in (('2017','a3'),('2600','a2')):
            reset(pg); lock(pg); typ(pg,n)
            ok(f'{tag} {n}: 台 buttons closed', not picker(pg)['open'], picker(pg))
            pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
            ok(f'{tag} {n} -> {mid}', lots(pg)==[[int(n),mid,'櫛瓜']], lots(pg))
        # 8) 上半場 / 水果 unaffected
        ok(f'{tag} 上半場 no side default', pg.evaluate("()=>leftDefaultMachineId(6017,'morning')")=='' and pg.evaluate("()=>detectMachineId(1017,'morning')")=='m1')
        # 9) reordered list: right = last 台 sharing 6xxx in the list
        r=pg.evaluate("()=>{const s=state.machines.afternoon; state.machines.afternoon=[s[2],s[1],s[0]]; const id=detectMachineId(6017,'afternoon'); state.machines.afternoon=s; return id;}")
        ok(f'{tag} right = last sharing 台 in list (reversed -> 第一台)', r=='a1', r)
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
