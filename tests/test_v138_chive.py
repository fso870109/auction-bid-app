import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v138')
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
NEW=['韭菜','韭菜花']
with sync_playwright() as p:
    b=browser(p)
    pg=open_page(b,412,1.0,base_state(),url=URL)
    ok('version v138+', int(pg.evaluate("APP_VERSION")[1:])>=138)
    r=pg.evaluate("""(NEW)=>{const o={};for(const h of ['fruit','morning','afternoon']){const d=document.createElement('div'); d.innerHTML=renderItemPicker(h,{});
        o[h]=NEW.map(n=>[...d.querySelectorAll('.item-btn')].filter(b=>b.dataset.name===n).length);}
      o.groups=NEW.map(n=>{const c=findCrop(n); return c?[c.h,c.g,c.l]:null});
      o.plan=visibleCrops('afternoon','').filter(c=>NEW.includes(c.l)).map(c=>c.l);
      o.planM=visibleCrops('morning','').filter(c=>NEW.includes(c.l)||c.n==='韭菜').map(c=>c.l);
      o.searchM=['韭','韭菜','韭菜花','韭黃'].map(q=>visibleCrops('morning',q).map(c=>c.l).join('|'));
      o.searchA=['韭菜','韭菜花','韭菜-韭菜花','韭黃','韭菜黃'].map(q=>visibleCrops('afternoon',q).map(c=>c.l).sort().join('|'));
      const ch=findCrop('韭菜','afternoon'), fl=findCrop('韭菜花','afternoon');
      o.chVars=(ch.s||[]).map(v=>v.l); o.ch=[ch.v,(ch.s||[]).map(v=>v.c)]; o.fl=[fl.n,fl.v,(fl.s||[]).map(v=>v.c)];
      o.regions=regionChoices('afternoon').map(c=>c.d);
      return o;}""",NEW)
    ok('下半場 picker: 韭菜 and 韭菜花 each once as own button', r['afternoon']==[1,1], r)
    ok('上半場 picker: neither', r['morning']==[0,0], r)
    ok('水果 picker: neither', r['fruit']==[0,0], r)
    ok('catalog: both 下半場 瓜果', r['groups']==[['a','瓜果',n] for n in NEW], r['groups'])
    ok('備註 picker 下半場 has both', sorted(r['plan'])==sorted(NEW), r['plan'])
    ok('備註 picker 上半場 has neither', r['planM']==[], r['planM'])
    ok('上半場 search finds neither', all(x=='' for x in r['searchM']), r['searchM'])
    ok('下半場 search finds them (incl. old name 韭菜-韭菜花, 韭菜黃)', r['searchA'][1]=='韭菜花' and r['searchA'][2]=='韭菜花' and '韭菜' in r['searchA'][0].split('|') and '韭菜' in r['searchA'][4].split('|'), r['searchA'])
    ok('韭菜 細項 = 青頭/白頭/韭菜黃 (韭菜花 not listed twice)', r['chVars']==['青頭','白頭','韭菜黃'], r['chVars'])
    ok('韭菜 v minus 韭菜花; 韭菜花 = SF3 34213', r['ch']==[188216,['SF4','SF1','SF2']] and r['fl']==['韭菜花',34213,['SF3']], [r['ch'],r['fl']])
    ok('下半場 區 choices 2/5/6', r['regions']==['2','5','6'], r['regions'])
    d=pg.evaluate("()=>['韭菜','韭菜-韭菜花','韭菜 韭菜花','韭菜-青頭','韭菜-韭菜黃','韭菜花'].map(n=>[itemDisplayName(n), halfOfItemName(n)])")
    ok('old names display under new buttons', [x[0] for x in d]==['韭菜','韭菜花','韭菜花','韭菜 青頭','韭菜 韭菜黃','韭菜花'], d)
    ok('old names now belong to 下半場', all(x[1]=='afternoon' for x in d), d)
    # real 抄號: 下半場, each 區 2/5/6, tap the item -> saved with that 區
    pg.evaluate("()=>{state.currentHalf='afternoon'; state.autoSave4=false; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
    saved=[]
    for rg,n in (('2','韭菜'),('5','韭菜花'),('6','韭菜')):
        pg.wait_for_timeout(900)
        pg.evaluate("()=>{dismissActionToast(); clearDraft(); if(typeof unlockItem==='function') unlockItem(); draftItem=''; variantPick=null; state.lots=[]; render();}"); pg.wait_for_timeout(150)
        pg.click('.note-head .num'); pg.wait_for_timeout(250)
        pg.click(f'.region-sheet .zone-choice[data-v="{rg}"]'); pg.wait_for_timeout(200)
        for k in '17': pg.click(f'.keypad .key[data-v="{k}"]')
        pg.wait_for_timeout(100)
        pg.evaluate("(n)=>{const b=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(x=>x.dataset.name===n); b.scrollIntoView({block:'center'});}",n)
        pg.click(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]'); pg.wait_for_timeout(300)
        if not pg.evaluate("()=>state.lots.length"):   # 5xxx / 6xxx are shared by two 台 -> 請選擇台別 (same as every 下半場 item)
            pg.click('[data-act="pick-machine"][data-id="a1"]'); pg.wait_for_timeout(300)
            if not pg.evaluate("()=>state.lots.length"):
                pg.click(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]'); pg.wait_for_timeout(300)
        saved.append(pg.evaluate("()=>state.lots.map(l=>[l.number,l.half,l.item])"))
    ok('區 2/5/6 + tap 韭菜/韭菜花 saves 2017/5017/6017', saved==[[[2017,'afternoon','韭菜']],[[5017,'afternoon','韭菜花']],[[6017,'afternoon','韭菜']]], saved)
    pg.context.close()
    # migration from an old (v137) save
    old=base_state('morning', **{k:True for k in ['itemsMigratedV17','itemsMigratedV21','itemsMigratedV46','itemsMigratedV67','itemsMigratedV85','itemsMigratedV86','itemsMigratedV108','itemsMigratedV120','itemsMigratedV129']},
        customItemsByHalf={'fruit':[],'morning':['韭菜花','菜X'],'afternoon':[]},
        itemCountsByHalf={'fruit':{},'morning':{'韭菜':5,'韭菜-韭菜花':3,'高麗菜':2},'afternoon':{'韭菜':1}},
        itemUseLogByHalf={'fruit':{},'morning':{'韭菜':[{'day':base_state()['day'],'n':5}],'韭菜-韭菜花':[{'day':base_state()['day'],'n':3}]},'afternoon':{}},
        itemOrderByHalf={'morning':{'水菜':['韭菜','空心菜']},'afternoon':{}})
    d0=base_state()['day']
    old['lots']=[{'id':'X1','day':d0,'half':'morning','machineId':'m2','number':3001,'status':'won','priority':'watch','qty':1,'item':'韭菜','createdAt':1},
                 {'id':'X2','day':d0,'half':'morning','machineId':'m2','number':3002,'status':'pending','priority':'must','qty':1,'item':'韭菜-韭菜花','createdAt':2}]
    old['planItems']=[{'id':'P1','text':'韭菜花','qty':2,'forDay':d0,'createdOn':d0},{'id':'P2','text':'韭菜 3','qty':1,'forDay':d0,'createdOn':d0}]
    pg=open_page(b,412,1.0,old,url=URL)
    errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
    m=pg.evaluate("()=>({c:state.customItemsByHalf, n:state.itemCountsByHalf, g:state.itemUseLogByHalf, o:state.itemOrderByHalf, f:state.itemsMigratedV138, lots:state.lots.map(l=>[l.id,l.item,l.half,itemDisplayName(l.item)]), plans:state.planItems.map(p=>[p.text,p.qty])})")
    ok('custom 韭菜花 left 上半場, not duplicated in 下半場', m['c']['morning']==['菜X'] and m['c']['afternoon']==[], m['c'])
    ok('counts moved to 下半場, 韭菜-韭菜花 folded into 韭菜花', m['n']['afternoon'].get('韭菜')==6 and m['n']['afternoon'].get('韭菜花')==3 and '韭菜-韭菜花' not in m['n']['afternoon'] and '韭菜' not in m['n']['morning'] and m['n']['morning'].get('高麗菜')==2, m['n'])
    ok('use log moved too', '韭菜' in m['g']['afternoon'] and '韭菜花' in m['g']['afternoon'] and '韭菜' not in m['g']['morning'], m['g'])
    ok('saved 上半場 水菜 order drops 韭菜', m['o']['morning']['水菜']==['空心菜'], m['o'])
    ok('old lots untouched, show new names', m['lots']==[['X1','韭菜','morning','韭菜'],['X2','韭菜-韭菜花','morning','韭菜花']], m['lots'])
    ok('備註 rows untouched', m['plans']==[['韭菜花',2],['韭菜 3',1]], m['plans'])
    ok('flag set', m['f'] is True)
    for tab in ('live','note','plan'):
        pg.evaluate(f"()=>{{state.tab='{tab}'; render();}}"); pg.wait_for_timeout(250)
    ok('no JS errors with old data', not errs, errs)
    pg.context.close()
    # preview: 下半場 瓜果 picker at 412 (and 320@130), 韭菜/韭菜花 outlined
    for w,fs in ((412,1.0),(320,1.3)):
        pg=open_page(b,w,fs,base_state(),url=URL)
        pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
        pg.evaluate("()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')]; const b=bs.find(x=>x.dataset.name==='韭菜花'); b.scrollIntoView({block:'center'}); let sc=b.parentElement; while(sc&&sc.scrollHeight<=sc.clientHeight+1) sc=sc.parentElement; if(sc){const a=bs.find(x=>x.dataset.name==='韭菜').getBoundingClientRect(), z=b.getBoundingClientRect(), r=sc.getBoundingClientRect(); sc.scrollTop += ((a.top+z.bottom)/2) - (r.top+r.height*0.45);} bs.forEach(x=>{if(['韭菜','韭菜花'].includes(x.dataset.name)) x.style.outline='3px dashed #ff2d55';});}")
        pg.wait_for_timeout(200)
        fsz=pg.evaluate("()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')]; const f=x=>parseFloat(getComputedStyle(x).fontSize); const o=bs.filter(x=>!['韭菜','韭菜花'].includes(x.dataset.name) && (x.dataset.name||'').length===3).map(f).sort((a,b)=>a-b); return [f(bs.find(x=>x.dataset.name==='韭菜')), f(bs.find(x=>x.dataset.name==='韭菜花')), o[Math.floor(o.length/2)]];}")
        ok(f'{w}@{int(fs*100)} 韭菜/韭菜花 same text size as other buttons (3-char: same as other 3-char) {fsz}', fsz[1]>=fsz[2], fsz)
        pg.screenshot(path=f'{SH}/afternoon-gourd-picker-{w}-font{int(fs*100)}.png')
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
