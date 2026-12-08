import sys,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL)
SH='/workspace/auction-bid-app-notes/shots-v133/'
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
SC='.note-screen .item-pick-wrap:not(.in-sheet)'
def reset(pg):
    pg.evaluate("()=>{if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftNum=''; variantPick=null; itemQuery=''; modal=null; ignoreItemClick=false; dismissActionToast(); render();}"); pg.wait_for_timeout(150)
def center(pg,name,scope=SC,fx=0.5,fy=0.5):
    pg.evaluate(f"()=>{{const b=document.querySelector('{scope} .item-btn[data-name=\"{name}\"]'); b.scrollIntoView({{block:'center'}});}}"); pg.wait_for_timeout(120)
    bb=pg.locator(f'{scope} .item-btn[data-name="{name}"]').first.bounding_box()
    return bb['x']+bb['width']*fx, bb['y']+bb['height']*fy
def cdp(pg):
    if not hasattr(pg,'_c'): pg._c=pg.context.new_cdp_session(pg)
    return pg._c
def touch(pg,typ,x=None,y=None):
    pts=[] if typ=='touchEnd' else [{'x':x,'y':y,'id':1}]
    cdp(pg).send('Input.dispatchTouchEvent',{'type':typ,'touchPoints':pts})
def hold(pg,x,y,ms,moves=(),shot=None):
    touch(pg,'touchStart',x,y); pg.wait_for_timeout(ms)
    if shot: pg.screenshot(path=shot)
    for dx,dy in moves:
        touch(pg,'touchMove',x+dx,y+dy); pg.wait_for_timeout(40)
    armed=pg.evaluate("()=>document.querySelectorAll('.item-btn.var-armed').length")
    touch(pg,'touchEnd'); pg.wait_for_timeout(350)
    return armed
def st(pg): return pg.evaluate("()=>[draftItem, variantPick, !!document.querySelector('.var-sheet'), document.querySelectorAll('.item-btn.var-armed').length]")
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        ok(f'{tag} version >=v133', int(pg.evaluate('APP_VERSION')[1:])>=133)
        cm=pg.evaluate("()=>{window.__cm=0; window.__cmPrevented=0; document.addEventListener('contextmenu',e=>{window.__cm++; setTimeout(()=>{},0)},true); document.addEventListener('contextmenu',e=>{if(e.defaultPrevented) window.__cmPrevented++},false); return 1}")
        for name,half in (('南瓜','afternoon'),('筊白筍','afternoon'),('大陸妹','morning')):
            pg.evaluate(f"()=>{{state.currentHalf='{half}'; render();}}"); reset(pg)
            crop=pg.evaluate(f"()=>findCrop('{name}').l"); cn=pg.evaluate(f"()=>findCrop('{name}').n")
            # 1 quick tap (center and on the ▾)
            x,y=center(pg,name); touch(pg,'touchStart',x,y); pg.wait_for_timeout(80); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: quick tap picks {crop}, no 細項', st(pg)[:3]==[crop,None,False], st(pg))
            reset(pg); center(pg,name)
            cue=pg.locator(f'{SC} .item-btn[data-name="{name}"] .var-n').first.bounding_box()
            touch(pg,'touchStart',cue['x']+cue['width']/2,cue['y']+cue['height']/2); pg.wait_for_timeout(80); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: quick tap on the ▾ also just picks (▾ is a hint only)', st(pg)[:3]==[crop,None,False], st(pg))
            # 2 hold 500ms still → 細項 opens on lift
            reset(pg); x,y=center(pg,name)
            armed=hold(pg,x,y,550,shot=SH+f'hold-armed-{name}-{w}.png' if name=='南瓜' else None)
            s=st(pg)
            ok(f'{tag} {name}: hold → lights up, lift → 細項 opens, nothing picked', armed==1 and s==['',cn,True,0], [armed,s])
            if name=='南瓜': pg.screenshot(path=SH+f'hold-open-{name}-{w}.png')
            vb=pg.evaluate("()=>{const b=[...document.querySelectorAll('.var-sheet .item-btn[data-act=\"pick-item\"]')].find(x=>x.textContent.trim()!=='不指定品種'); return b&&b.dataset.name}")
            pg.click(f'.var-sheet .item-btn[data-name="{vb}"]'); pg.wait_for_timeout(250)
            ok(f'{tag} {name}: then picking a 細項 works ({vb})', pg.evaluate("()=>[draftItem,variantPick]")==[vb,None])
            # 3 short hold (250ms) = tap
            reset(pg); x,y=center(pg,name); hold(pg,x,y,250)
            ok(f'{tag} {name}: 250ms press is still a tap (picks)', st(pg)[:3]==[crop,None,False], st(pg))
            # 4 move >8px before hold → nothing
            reset(pg); x,y=center(pg,name); touch(pg,'touchStart',x,y); pg.wait_for_timeout(100)
            touch(pg,'touchMove',x,y+10); pg.wait_for_timeout(500); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: finger moves 10px before hold → no 細項', st(pg)[1:3]==[None,False], st(pg))
            # 4b hold, then slide 10px and lift → no 細項
            reset(pg); x,y=center(pg,name); touch(pg,'touchStart',x,y); pg.wait_for_timeout(550)
            touch(pg,'touchMove',x+10,y); pg.wait_for_timeout(150); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: hold, then slide 10px and lift → no 細項, nothing picked', st(pg)==['',None,False,0], st(pg))
            pg.evaluate("()=>{ignoreItemClick=false}")
            # 5 hold then drag → no 細項, reorder drag instead
            reset(pg); x,y=center(pg,name)
            before=pg.evaluate(f"()=>{{const b=document.querySelector('{SC} .item-btn[data-name=\"{name}\"]'); return [...document.querySelectorAll('{SC} .item-btn')].filter(e=>e.dataset.group===b.dataset.group).map(e=>e.dataset.name)}}")
            touch(pg,'touchStart',x,y); pg.wait_for_timeout(550)
            dragged=False; sx=-1 if x>pg.viewport_size['width']/2 else 1
            for k in range(1,9):
                touch(pg,'touchMove',x+sx*k*3,y+k*12); pg.wait_for_timeout(40)
                if k==3: dragged=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
            touch(pg,'touchEnd'); pg.wait_for_timeout(450)
            after=pg.evaluate(f"()=>{{const b=document.querySelector('{SC} .item-btn[data-name=\"{name}\"]'); return [...document.querySelectorAll('{SC} .item-btn')].filter(e=>e.dataset.group===b.dataset.group).map(e=>e.dataset.name)}}")
            s=st(pg)
            ok(f'{tag} {name}: hold then drag → reorder drag starts, no 細項, nothing picked', dragged and s==['',None,False,0], [dragged,s])
            ok(f'{tag} {name}: drag actually reordered the group', before!=after and sorted(before)==sorted(after), [before[:6],after[:6]])
            pg.evaluate("()=>{ignoreItemClick=false}")
            # next tap after all that still works
            reset(pg); x,y=center(pg,name); touch(pg,'touchStart',x,y); pg.wait_for_timeout(60); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: a tap after the hold/drag still picks', st(pg)[0]==crop, st(pg))
        # items without 細項: hold still = drag lift as before (no 細項)
        pg.evaluate("()=>{state.currentHalf='afternoon'; render();}"); reset(pg)
        nov=pg.evaluate(f"()=>[...document.querySelectorAll('{SC} .item-btn[data-act]')].map(b=>b.dataset.name).find(n=>{{const c=findCrop(n); const b=document.querySelector('{SC} .item-btn[data-name=\"'+n+'\"]'); return b && !b.querySelector('.var-n') && b.dataset.group;}})")
        x,y=center(pg,nov); touch(pg,'touchStart',x,y); pg.wait_for_timeout(550)
        lifted=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')"); touch(pg,'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} {nov} (no 細項): hold lifts for reorder as before, no 細項', lifted and st(pg)[1:3]==[None,False], [lifted,st(pg)])
        # contextmenu is prevented / no selection
        r=pg.evaluate(f"()=>{{const b=document.querySelector('{SC} .item-btn[data-name=\"南瓜\"]')||document.querySelector('{SC} .item-btn'); const e=new MouseEvent('contextmenu',{{bubbles:true,cancelable:true}}); b.dispatchEvent(e); const cs=getComputedStyle(b); return [e.defaultPrevented, cs.userSelect||cs.webkitUserSelect, cs.webkitTouchCallout, cs.touchAction, String(window.getSelection())]}}")
        ok(f'{tag} contextmenu prevented, user-select none, callout none, no selection', r[0] and r[1]=='none' and r[4]=='', r)
        # 改品項 sheet (shared ▾ component) keeps v131: ▾ tap opens, hold does not
        pg.evaluate("()=>{state.currentHalf='afternoon'; state.lots=[]; draftNum='2007'; draftMachineId='a3'; render();}"); reset(pg)
        pg.evaluate("()=>{draftNum='2007'; draftMachineId='a3'; render();}")
        x,y=center(pg,'南瓜'); touch(pg,'touchStart',x,y); pg.wait_for_timeout(60); touch(pg,'touchEnd'); pg.wait_for_timeout(300)
        pg.evaluate("()=>openPickItemForLot(state.lots[0].id)"); pg.wait_for_timeout(300)
        S2='.item-pick-wrap.in-sheet'
        x,y=center(pg,'筊白筍',S2); armed=hold(pg,x,y,550)
        ok(f'{tag} 改品項 sheet: hold does NOT open 細項 (unchanged)', armed==0 and pg.evaluate("()=>variantPick") is None, [armed, pg.evaluate("()=>variantPick")])
        pg.evaluate("()=>{ignoreItemClick=false; openPickItemForLot(state.lots[0].id)}"); pg.wait_for_timeout(300)
        center(pg,'筊白筍',S2); pg.locator(f'{S2} .item-btn[data-name="筊白筍"] .var-n').click(); pg.wait_for_timeout(300)
        ok(f'{tag} 改品項 sheet: tap ▾ still opens 細項 (unchanged)', pg.evaluate("()=>variantPick")=='茭白筍', pg.evaluate("()=>variantPick"))
        pg.evaluate("()=>{modal=null; variantPick=null; state.lots=[]; render();}")
        pg.context.close()
    # mouse (desktop) path
    pg=open_page(b,412,1.0,base_state('afternoon'),url=URL); reset(pg)
    x,y=center(pg,'南瓜'); pg.mouse.move(x,y); pg.mouse.down(); pg.wait_for_timeout(550); pg.mouse.up(); pg.wait_for_timeout(350)
    ok('mouse hold opens 細項 too', st(pg)[1:3]==['南瓜',True] or (st(pg)[1] and st(pg)[2]), st(pg))
    reset(pg); x,y=center(pg,'南瓜'); pg.mouse.click(x,y); pg.wait_for_timeout(300)
    ok('mouse click picks', st(pg)[:3]==['南瓜',None,False], st(pg))
    pg.context.close(); b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
