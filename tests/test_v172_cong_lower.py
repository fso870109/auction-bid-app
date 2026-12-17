# v172: 蔥 (青蔥 SE*, was 上半場水菜, 2nd in the 水菜 grid) moved to 下半場瓜果 (Frank 12/16 「另外蔥幫我移到下半場」),
# same pattern as 韭菜 v138. Placed right after 韭菜 (next to 薑 / 辣椒), "f":"韭菜". 細項 粉蔥/北蔥/... stay under 蔥.
# 下半場 瓜果 防呆: 2xxx-6xxx quiet, 1xxx warns 「瓜果通常是 2000～6000 開頭」. Old records 蔥 / 青蔥 / 青蔥-粉蔥 still show 蔥.
# Old 上半場 custom entries, counts and use log of 蔥 move to 下半場; saved 上半場 水菜 orders drop 蔥, the rest kept;
# saved 下半場 瓜果 orders kept, 蔥 inserted right after 韭菜. Hold-drag works on the 下半場 grid.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v172-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
G="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].filter(b=>b.offsetParent).map(b=>b.dataset.name)"
UPPER_NOW=['高麗菜','大白菜','包裝娃娃菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','洋蔥','金絲菇','杏鮑菇','其他菇類','鴻喜菇','濕香菇','洋菇','香茅','秀珍菇','草菇','珊瑚菇','大陸妹','小白菜','地瓜葉','芥菜','菠菜','空心菜','芹菜','青江菜','芥藍','芥藍芽','茼蒿','油菜','莧菜','九層塔','香菜','皇宮菜','紅鳳菜','豌豆苗','過貓','水蓮','龍鬚菜','茴香','青花筍','巴西利']
# v175: 包裝娃娃菜 and 香茅 moved from 大宗 to 水菜 (包裝娃娃菜 right after 芥菜, 香茅 right after 豌豆苗); still 42 buttons
UPPER_NOW=[n for n in UPPER_NOW if n not in ('包裝娃娃菜','香茅')]
UPPER_NOW.insert(UPPER_NOW.index('芥菜')+1,'包裝娃娃菜'); UPPER_NOW.insert(UPPER_NOW.index('豌豆苗')+1,'香茅')
LOWER_BEFORE=['玉米','番茄','小黃瓜','花椰菜','絲瓜','地瓜','苦瓜','茄子','南瓜','青花菜','甜椒','蒲仔','大黃瓜','冬瓜','結頭菜','佛手瓜','蒜','櫛瓜','芋頭','竹筍','菜豆','筊白筍','四季豆','辣椒','薑','韭菜','萵筍','山藥','醜豆','秋葵','菜心','黑木耳','翼豆','甜豆','毛豆','韭菜花','皇帝豆','花生','紅花','蘆筍','牛蒡','虎豆','荷蘭豆','粉豆','金針花','黃櫛瓜','洛神花','熟筍','筍茸','筍片','筍乾']
LOWER_NOW=LOWER_BEFORE[:LOWER_BEFORE.index('韭菜')+1]+['蔥']+LOWER_BEFORE[LOWER_BEFORE.index('韭菜')+1:]
OLD_FLAGS={k:True for k in ['itemsMigratedV17','itemsMigratedV21','itemsMigratedV46','itemsMigratedV67','itemsMigratedV85','itemsMigratedV86','itemsMigratedV108','itemsMigratedV120','itemsMigratedV129','itemsMigratedV138']}
def ctr(pg,n):
    b=pg.locator(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]').first
    b.scroll_into_view_if_needed(); bb=b.bounding_box(); return bb['x']+bb['width']/2, bb['y']+bb['height']/2
def drag(pg,who,target):
    # 蔥 has 細項: the hold lights it up for 細項; moving afterwards starts the reorder drag (v133).
    cdp=pg.context.new_cdp_session(pg)
    def touch(kind,x=None,y=None):
        cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if kind=='touchEnd' else [{'x':x,'y':y}]})
    x,y=ctr(pg,who); tx,ty=ctr(pg,target)
    touch('touchStart',x,y); pg.wait_for_timeout(700)
    armed=pg.evaluate("()=>!!document.querySelector('.item-btn.var-armed') || !!(dragState&&dragState.kind==='item')")
    for i in range(1,13):
        touch('touchMove', x+(tx-x)*i/12, y+(ty-y)*i/12+12); pg.wait_for_timeout(40)
    started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
    touch('touchEnd'); pg.wait_for_timeout(600)
    pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(300)
    return armed and started
ISS="""()=>{const L=(h,n,item)=>{const i=lotRangeIssue({id:'q'+h+n+item,number:n,machineId:detectMachineId(n,h),half:h,day:state.day,item,status:'pending'}); return i?i.title:null};
 const o={}; for (const it of ['蔥','青蔥','青蔥-粉蔥','北蔥','韭菜']) { o[it]={}; for (const n of [1012,2012,3012,4012,5012,6012]) o[it][n]=L('afternoon',n,it); } return o;}"""
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL,h=844)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version >= v172', int(pg.evaluate('APP_VERSION')[1:]) >= 172, pg.evaluate('APP_VERSION'))
        g=pg.evaluate(G)
        ok(f'{tag} 下半場 grid: 蔥 right after 韭菜 (before 萵筍), group 瓜果, one 蔥 button', g.count('蔥')==1 and g[g.index('韭菜')+1]=='蔥' and g[g.index('蔥')+1]=='萵筍', g)
        ok(f'{tag} 下半場 grid: other buttons keep their order, only 蔥 inserted (52 buttons)', [n for n in g if n!='蔥']==LOWER_BEFORE and g==LOWER_NOW, g)
        bt=pg.evaluate("""()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')]; const f=n=>bs.find(b=>b.dataset.name===n);
          const r=e=>{const x=e.getBoundingClientRect(); return [Math.round(x.width),Math.round(x.height)]};
          const c=f('蔥'), j=f('韭菜'); return c&&{size:r(c), js:r(j), grp:c.dataset.group, text:c.textContent.trim(), cls:c.className, caret:c.textContent.includes('▾'), jcaret:j.textContent.includes('▾')}}""")
        ok(f'{tag} 蔥 button same size as 韭菜, group 瓜果, text 蔥', bt and bt['size']==bt['js'] and bt['grp']=='瓜果' and bt['text'].startswith('蔥'), bt)
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(b=>b.dataset.name==='蔥'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(250)
        pg.screenshot(path=f'{SH}/lower-grid-cong-{w}-{int(fs*100)}.png')
        i=pg.evaluate(ISS)
        ok(f'{tag} 防呆 下半場: 蔥 quiet on 2xxx-6xxx like 韭菜', all(i[it][n] is None for it in ('蔥','青蔥','青蔥-粉蔥','北蔥') for n in ('2012','3012','4012','5012','6012')), i)
        ok(f'{tag} 防呆 下半場: 蔥 1xxx warns like 韭菜', all(i[it]['1012']==i['韭菜']['1012'] and '2000～6000' in (i[it]['1012'] or '') for it in ('蔥','青蔥','青蔥-粉蔥','北蔥')), i)
        d=pg.evaluate("()=>({c:(x=>x&&[x.n,x.l,x.g,x.h,(x.s||[]).map(v=>v.l)])(findCrop('蔥')), half:['蔥','青蔥','青蔥-粉蔥','青蔥-北蔥','北蔥'].map(n=>[halfOfItemName(n),itemDisplayName(n)]), s:['蔥','青蔥','粉蔥','北蔥'].map(q=>visibleCrops('afternoon',q).map(c=>c.l)), sm:['蔥','青蔥','北蔥'].map(q=>visibleCrops('morning',q).map(c=>c.l))})")
        ok(f'{tag} catalog: 青蔥/蔥 下半場 瓜果, 細項 kept', d['c'] and d['c'][:4]==['青蔥','蔥','瓜果','a'] and '粉蔥' in d['c'][4] and '北蔥' in d['c'][4], d['c'])
        ok(f'{tag} old names 蔥/青蔥/青蔥-粉蔥/北蔥 belong to 下半場 and display 蔥…', all(x[0]=='afternoon' for x in d['half']) and d['half'][0][1]=='蔥' and d['half'][1][1]=='蔥' and d['half'][2][1]=='蔥 粉蔥', d['half'])
        ok(f'{tag} 下半場 search 蔥/青蔥/粉蔥/北蔥 finds 蔥; 上半場 search does not', all('蔥' in x for x in d['s']) and all('蔥' not in x for x in d['sm']), [d['s'], d['sm']])
        # 細項 still open from the 蔥 button
        pg.locator('#item-search').fill('粉蔥'); pg.wait_for_timeout(400)
        s=pg.evaluate(G+"")
        pg.screenshot(path=f'{SH}/lower-search-fencong-{w}-{int(fs*100)}.png')
        pg.locator('#item-search').fill(''); pg.wait_for_timeout(300)
        # 抄號 下半場: 區 2 + 017 + tap 蔥 -> 2017 蔥
        pg.evaluate("()=>{state.autoSave4=false; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
        pg.click('.note-head .num'); pg.wait_for_timeout(250)
        pg.click('.region-sheet .zone-choice[data-v="2"]'); pg.wait_for_timeout(200)
        for k in '17': pg.click(f'.keypad .key[data-v="{k}"]')
        pg.wait_for_timeout(100)
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(x=>x.dataset.name==='蔥'); b.scrollIntoView({block:'center'});}")
        pg.click('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="蔥"]'); pg.wait_for_timeout(400)
        if not pg.evaluate("()=>state.lots.length") and pg.locator('[data-act="pick-machine"]').count():
            pg.locator('[data-act="pick-machine"]').first.click(); pg.wait_for_timeout(300)
        saved=pg.evaluate("()=>state.lots.map(l=>[l.number,l.half,l.item,lotRangeIssue(l)])")
        warn=pg.evaluate("()=>!!(modal&&modal.type==='range-warn')")
        ok(f'{tag} 下半場 區 2 + 17 + tap 蔥 → 2017 蔥, no 防呆 warning', len(saved)==1 and saved[0][0]==2017 and saved[0][1]=='afternoon' and saved[0][2] in ('蔥','青蔥') and saved[0][3] is None and not warn, [saved, warn])
        pg.screenshot(path=f'{SH}/lower-picked-cong-{w}-{int(fs*100)}.png')
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.context.close()
        # 上半場: 蔥 gone, rest unchanged; typed 3 / 3 區 lists without 蔥
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        g=pg.evaluate(G)
        ok(f'{tag} 上半場 grid: no 蔥, 42 buttons, rest unchanged (大陸妹 then 小白菜)', '蔥' not in g and g==UPPER_NOW, [len(g), g])
        pg.screenshot(path=f'{SH}/upper-grid-no-cong-{w}-{int(fs*100)}.png')
        pg.evaluate("()=>{draftNum='3'; render();}"); pg.wait_for_timeout(250)
        g3=pg.evaluate(G)
        ok(f'{tag} 上半場 typed 3…: no 蔥', '蔥' not in g3 and '小白菜' in g3, g3[:5])
        pg.context.close()
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        try:
            pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(400)
            pg.locator('.overlay button[data-act="region-set"][data-v="3"]').click(timeout=4000); pg.wait_for_timeout(300)
        except Exception:
            pg.evaluate("()=>{modal=null; setLotRegion('3'); render();}"); pg.wait_for_timeout(300)
        g3=pg.evaluate(G)
        ok(f'{tag} 上半場 3 區: no 蔥', '蔥' not in g3 and '小白菜' in g3, g3[:5])
        pg.context.close()
        # old record in 上半場 saved as 青蔥-粉蔥 still shows 蔥 粉蔥
        st=base_state('morning'); d0=st['day']
        st['lots']=[{'id':'o1','day':d0,'half':'morning','machineId':'m2','number':3012,'item':'青蔥-粉蔥','status':'pending','priority':'watch','qty':1,'createdAt':1},
                    {'id':'o2','day':d0,'half':'morning','machineId':'m2','number':3013,'item':'青蔥','status':'pending','priority':'watch','qty':1,'createdAt':2}]
        st.update(OLD_FLAGS)
        pg=open_page(b,w,fs,st,url=URL,h=844)
        cell=pg.evaluate("()=>['o1','o2'].map(id=>[...document.querySelectorAll('[data-id=\"'+id+'\"]')].map(x=>x.textContent.trim()))")
        dn=pg.evaluate("()=>['青蔥-粉蔥','青蔥','蔥'].map(n=>itemDisplayName(n))")
        ok(f'{tag} old 上半場 lots 青蔥-粉蔥 / 青蔥 still show 蔥', dn==['蔥 粉蔥','蔥','蔥'] and any('蔥' in t for t in cell[1]) and any('蔥' in t for t in cell[0]), [cell, dn])
        pg.screenshot(path=f'{SH}/old-record-cong-{w}-{int(fs*100)}.png')
        pg.context.close()
        # migration from a v171 save
        old=base_state('morning', **OLD_FLAGS,
            customItemsByHalf={'fruit':[],'morning':['蔥','菜X'],'afternoon':[]},
            itemCountsByHalf={'fruit':{},'morning':{'蔥':5,'青蔥-粉蔥':3,'高麗菜':2},'afternoon':{'韭菜':1}},
            itemUseLogByHalf={'fruit':{},'morning':{'蔥':[{'day':d0,'n':5}]},'afternoon':{}},
            itemOrderByHalf={'morning':{'水菜':['巴西利','蔥','大陸妹','小白菜']},'afternoon':{'瓜果':['番茄','韭菜','玉米','薑']}})
        old['lots']=[{'id':'X1','day':d0,'half':'morning','machineId':'m2','number':3001,'status':'won','priority':'watch','qty':1,'item':'蔥','createdAt':1}]
        pg=open_page(b,w,fs,old,url=URL,h=844)
        m=pg.evaluate("()=>({c:state.customItemsByHalf, n:state.itemCountsByHalf, g:state.itemUseLogByHalf, o:state.itemOrderByHalf, f:state.itemsMigratedV172, lots:state.lots.map(l=>[l.id,l.item,l.half,itemDisplayName(l.item)])})")
        ok(f'{tag} migration: custom 蔥 left 上半場, other custom kept', m['c']['morning']==['菜X'], m['c'])
        ok(f'{tag} migration: 蔥 counts moved to 下半場', m['n']['afternoon'].get('蔥')==5 and m['n']['afternoon'].get('青蔥-粉蔥')==3 and '蔥' not in m['n']['morning'] and m['n']['morning'].get('高麗菜')==2 and m['n']['afternoon'].get('韭菜')==1, m['n'])
        ok(f'{tag} migration: 蔥 use log moved', '蔥' in m['g']['afternoon'] and '蔥' not in m['g']['morning'], m['g'])
        ok(f'{tag} migration: saved 上半場 水菜 order drops 蔥, rest kept', m['o']['morning']['水菜']==['巴西利','大陸妹','小白菜'], m['o'])
        ok(f'{tag} migration: saved 下半場 order untouched in storage', m['o']['afternoon']['瓜果']==['番茄','韭菜','玉米','薑'], m['o'])
        ok(f'{tag} migration: old lot untouched, shows 蔥; flag set', m['lots']==[['X1','蔥','morning','蔥']] and m['f'] is True, [m['lots'], m['f']])
        pg.evaluate("()=>{state.currentHalf='afternoon'; state.tab='note'; render();}"); pg.wait_for_timeout(300)
        ga=pg.evaluate(G)
        ok(f'{tag} saved custom 下半場 order kept, 蔥 right after 韭菜', ga.index('蔥')==ga.index('韭菜')+1 and [n for n in ga if n in ('番茄','韭菜','玉米','薑')]==['番茄','韭菜','玉米','薑'], ga)
        pg.evaluate("()=>{state.currentHalf='morning'; render();}"); pg.wait_for_timeout(300)
        gm=pg.evaluate(G)
        ok(f'{tag} saved custom 上半場 order kept without 蔥', '蔥' not in gm and gm.index('巴西利')<gm.index('大陸妹')<gm.index('小白菜'), gm)
        pg.context.close()
    # drag 蔥 on the 下半場 grid (Chromium touch + WebKit)
    def drag_checks(tag, pg, do_drag):
        g0=pg.evaluate(G)
        stt=do_drag(pg,'蔥','辣椒')
        g=pg.evaluate(G)
        sv=json.loads(pg.evaluate("()=>JSON.stringify((state.itemOrderByHalf.afternoon||{})['瓜果']||null)") or 'null')
        ok(f'{tag} drag: hold arms (lit up / drag) and moving starts the reorder drag', stt)
        ok(f'{tag} drag: 蔥 moved up next to 辣椒', g.index('蔥')<g.index('韭菜') and abs(g.index('蔥')-g.index('辣椒'))<=1, g[14:30])
        ok(f'{tag} drag: rest of 下半場 order kept, saved order has 蔥', [n for n in g if n!='蔥']==[n for n in g0 if n!='蔥'] and sv and '蔥' in sv, [sv])
        stored=pg.evaluate("()=>localStorage.getItem('ty-auction-bid-v1')")
        pg2=pg.context.new_page()
        pg2.add_init_script("if(!sessionStorage.getItem('seeded')){localStorage.setItem('ty-auction-bid-v1',%s); sessionStorage.setItem('seeded','1');}"%json.dumps(stored))
        pg2.goto(URL+"?t=%d"%id(pg2),wait_until="domcontentloaded"); pg2.wait_for_timeout(900)
        pg2.evaluate("()=>{state.currentHalf='afternoon'; state.tab='note'; render();}"); pg2.wait_for_timeout(300)
        g2=pg2.evaluate(G); pg2.close()
        ok(f'{tag} drag: new position kept after reopening the app', g2==g, [g2[14:30], g[14:30]])
        pg.screenshot(path=f'{SH}/drag-{tag}.png')
        pg.context.close()
    pg=open_page(b,412,1.0,base_state('afternoon'),url=URL,h=844)
    drag_checks('chromium-412', pg, drag)
    b.close()
    sys.path.insert(0,'/workspace/auction-bid-app/tests')
    from wk import open_wk, hold as wk_hold, move as wk_move, lift as wk_lift, ctr as wk_ctr
    wb=p.webkit.launch()
    def wk_drag(pg,who,target):
        sel=lambda n: '.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="%s"]' % n
        x,y=wk_ctr(pg, sel(who)); tx,ty=wk_ctr(pg, sel(target))
        wk_hold(pg,x,y,650)
        armed=pg.evaluate("()=>!!document.querySelector('.item-btn.var-armed') || !!(dragState&&dragState.kind==='item')")
        wk_move(pg,x,y,tx,ty+12,12)
        started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
        wk_lift(pg,tx,ty+12)
        pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
        return armed and started
    pg=open_wk(wb,p,base_state('afternoon'),url=URL)
    drag_checks('webkit', pg, wk_drag)
    wb.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
sys.exit(1 if fails else 0)
