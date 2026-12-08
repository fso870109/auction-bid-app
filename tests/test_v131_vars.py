import sys,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL)
HEAD="http://127.0.0.1:8825/"
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
def reset(pg):
    pg.evaluate("()=>{if(typeof unlockItem==='function') unlockItem(); draftItem=''; draftNum=''; variantPick=null; itemQuery=''; modal=null; dismissActionToast(); render();}"); pg.wait_for_timeout(150)
def btn(pg,name,scope='.note-screen .item-pick-wrap:not(.in-sheet)'):
    pg.evaluate(f"()=>{{const b=document.querySelector('{scope} .item-btn[data-name=\"{name}\"]'); b.scrollIntoView({{block:'center'}});}}"); pg.wait_for_timeout(80)
    return pg.locator(f'{scope} .item-btn[data-name="{name}"]').first
def tap_at(pg,loc,fx,fy):
    bb=loc.bounding_box(); pg.mouse.click(bb['x']+bb['width']*fx, bb['y']+bb['height']*fy); pg.wait_for_timeout(250)
def plans(pg): return pg.evaluate("()=>state.planItems.filter(p=>!p.done).map(p=>[p.text,p.qty]).sort()")
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        ok(f'{tag} version >=v131', int(pg.evaluate('APP_VERSION')[1:])>=131)
        for name,half in (('南瓜','afternoon'),('筊白筍','afternoon'),('辣椒','afternoon'),('大陸妹','morning'),('高麗菜','morning')):
            pg.evaluate(f"()=>{{state.currentHalf='{half}'; render();}}"); reset(pg)
            loc=btn(pg,name)
            ok(f'{tag} {name} shows the small ▾ cue', loc.locator('.var-n').count()==1)
            spots=[(0.5,0.5),(0.15,0.5),(0.85,0.5),(0.5,0.12),(0.5,0.88),(0.95,0.9),(0.95,0.1)]
            res=[]
            for fx,fy in spots:
                reset(pg); loc=btn(pg,name)
                cue=loc.locator('.var-n').bounding_box(); bb=loc.bounding_box()
                x=bb['x']+bb['width']*fx; y=bb['y']+bb['height']*fy
                if cue['x']-1<=x<=cue['x']+cue['width']+1 and cue['y']-1<=y<=cue['y']+cue['height']+1: continue  # that spot is the cue itself
                pg.mouse.click(x,y); pg.wait_for_timeout(250)
                res.append([fx,fy,pg.evaluate("()=>[draftItem, variantPick]")])
            crop=pg.evaluate(f"()=>findCrop('{name}').l")
            ok(f'{tag} {name}: tapping anywhere on the button picks {crop}, never opens 細項', all(r[2]==[crop,None] for r in res), res)
            reset(pg); loc=btn(pg,name); loc.locator('.var-n').click(); pg.wait_for_timeout(300)
            ok(f'{tag} {name}: v133 tapping the ▾ in 抄號 just picks {crop}', pg.evaluate("()=>[draftItem, variantPick]")==[crop,None])
            reset(pg); loc=btn(pg,name); bb=loc.bounding_box(); pg.mouse.move(bb['x']+bb['width']/2,bb['y']+bb['height']/2); pg.mouse.down(); pg.wait_for_timeout(550); pg.mouse.up(); pg.wait_for_timeout(300)
            vp=pg.evaluate("()=>[draftItem, variantPick, document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .var-back, .note-screen .var-sheet-head').length]")
            ok(f'{tag} {name}: v133 holding the item opens 細項', vp[0]=='' and vp[1] is not None and vp[2]>0, vp)
            if vp[1]:
                varbtn=pg.evaluate("()=>{const b=[...document.querySelectorAll('.var-sheet .item-btn[data-act=\"pick-item\"]')].find(x=>x.textContent.trim()!=='不指定品種'); return b&&b.dataset.name}")
                pg.click(f'.var-sheet .item-btn[data-name="{varbtn}"]'); pg.wait_for_timeout(250)
                ok(f'{tag} {name}: picking a 細項 still works ({varbtn})', pg.evaluate("()=>draftItem")==varbtn and pg.evaluate("()=>variantPick") is None)
        # quick tap → saves lot with crop name when a number is typed
        pg.evaluate("()=>{state.currentHalf='afternoon'; state.lots=[];}"); reset(pg)
        pg.evaluate("()=>{draftNum='2007'; draftMachineId='a3'; render();}"); pg.wait_for_timeout(150)
        loc=btn(pg,'南瓜'); tap_at(pg,loc,0.5,0.5)
        lots=pg.evaluate("()=>state.lots.map(l=>[l.number,l.item])")
        ok(f'{tag} 2007 + tap 南瓜 saves right away (no sheet)', lots==[[2007,'南瓜']], lots)
        # lot sheet picker (改品項) same rule
        pg.evaluate("()=>openPickItemForLot(state.lots[0].id)"); pg.wait_for_timeout(300)
        sc='.item-pick-wrap.in-sheet'
        loc=btn(pg,'筊白筍',sc); tap_at(pg,loc,0.4,0.5)
        ok(f'{tag} 改品項 sheet: tap 筊白筍 changes the lot, no 細項', pg.evaluate("()=>[state.lots[0].item, variantPick]")==['筊白筍',None], pg.evaluate("()=>[state.lots[0].item, variantPick]"))
        pg.evaluate("()=>openPickItemForLot(state.lots[0].id)"); pg.wait_for_timeout(300)
        loc=btn(pg,'筊白筍',sc); loc.locator('.var-n').click(); pg.wait_for_timeout(300)
        ok(f'{tag} 改品項 sheet: ▾ opens 細項', pg.evaluate("()=>variantPick")=='茭白筍', pg.evaluate("()=>variantPick"))
        pg.evaluate("()=>{modal=null; variantPick=null; state.lots=[]; render();}")
        # 備註 picker: the corner ▾ chip
        pg.evaluate("()=>{state.currentHalf='afternoon'; const d=todayStr(); state.planItems=[]; openPlan(); planGridOpen=true; planGridTab='gourd'; planVariantPick=null; render();}"); pg.wait_for_timeout(300)
        sc='.plan-add .plan-grid-list'
        for name in ('南瓜','筊白筍'):
            pg.evaluate("()=>{state.planItems=[]; planVariantPick=null; render();}"); pg.wait_for_timeout(150)
            cell=pg.locator(f'{sc} .plan-item-cell', has=pg.locator(f'.item-btn[data-name="{name}"]')).first
            cell.scroll_into_view_if_needed(); nudge=cell.locator('.plan-var-nudge'); hit=nudge.locator('.var-hit')
            nb=nudge.bounding_box(); hb=hit.bounding_box()
            # tap on the chip but off the glyph (its top-left corner)
            pg.mouse.click(nb['x']+1.5, nb['y']+1.5); pg.wait_for_timeout(250)
            r1=[plans(pg), pg.evaluate("()=>!!planVariantPick")]
            ok(f'{tag} 備註 {name}: tap on the chip edge adds the item, no 細項', r1==[[[name,1]],False], r1)
            pg.evaluate("()=>{state.planItems=[]; render();}"); pg.wait_for_timeout(150)
            cell=pg.locator(f'{sc} .plan-item-cell', has=pg.locator(f'.item-btn[data-name="{name}"]')).first
            cell.locator('.item-btn').click(); pg.wait_for_timeout(250)
            ok(f'{tag} 備註 {name}: tap on the item adds it', plans(pg)==[[name,1]], plans(pg))
            pg.evaluate("()=>{state.planItems=[]; render();}"); pg.wait_for_timeout(150)
            cell=pg.locator(f'{sc} .plan-item-cell', has=pg.locator(f'.item-btn[data-name="{name}"]')).first
            hb=cell.locator('.var-hit').bounding_box(); pg.mouse.click(hb['x']+hb['width']/2, hb['y']+hb['height']/2); pg.wait_for_timeout(250)
            r3=[plans(pg), pg.evaluate("()=>planVariantPick&&planVariantPick.crop.l")]
            ok(f'{tag} 備註 {name}: tap right on ▾ opens 細項', r3==[[],name], r3)
            ok(f'{tag} 備註 {name}: ▾ hit area is small ({round(hb["width"])}x{round(hb["height"])}) inside the {round(nb["width"])}px chip', hb['width']*hb['height'] < nb['width']*nb['height']*0.7, [hb,nb])
        pg.context.close()
    # nothing moved / resized vs v130
    GEO="()=>[...document.querySelectorAll('.note-head .num, .prio-toggle, .keypad, .note-screen .item-pick-wrap, .note-screen .item-btn, .note-screen .item-btn .var-n')].slice(0,60).map(e=>{const r=e.getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round).join(',')})"
    PGEO="()=>[...document.querySelectorAll('.plan-add .plan-grid-list .item-btn, .plan-add .plan-var-nudge')].slice(0,60).map(e=>{const r=e.getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round).join(',')})"
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for half in ('afternoon','morning'):
            g=[];pg_=[]
            for url in (HEAD,URL):
                pg=open_page(b,w,fs,base_state(half),url=url); pg.evaluate("()=>{dismissActionToast(); render();}"); pg.wait_for_timeout(200)
                g.append(pg.evaluate(GEO))
                pg.evaluate(f"()=>{{openPlan(); planGridOpen=true; planGridTab='{'gourd' if half=='afternoon' else 'leafy'}'; render();}}"); pg.wait_for_timeout(250)
                pg_.append(pg.evaluate(PGEO)); pg.context.close()
            ok(f'{w}@{int(fs*100)} {half}: 抄號 screen + ▾ identical to v130', g[0]==g[1] and len(g[0])>10)
            ok(f'{w}@{int(fs*100)} {half}: 備註 picker + ▾ chip identical to v130', pg_[0]==pg_[1] and len(pg_[0])>5)
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
