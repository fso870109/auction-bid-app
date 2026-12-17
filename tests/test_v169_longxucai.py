# v169: 龍鬚菜 (海菜-龍鬚菜 LT1, was a 水蓮 細項 only reachable by search) is its own
# 上半場水菜 button right after 水蓮 (Frank 12/16 「現在還缺少龍鬚菜跟菜心」; split like 青花筍 v120).
# Always on the grid (k:1), green (distinct from 水蓮 paleGreen), 水菜 3xxx 號段 防呆, in the
# 3 區 / 3 開頭 抄號 list, not in 1 區 / 1 開頭; search 龍鬚菜 / 龍鬚 still works; old records saved as
# 海菜-龍鬚菜 show as 龍鬚菜; saved custom drag orders kept. 菜心 unchanged in 下半場 瓜果;
# 下半場 佛手瓜 瓜苗 alias 龍鬚菜 unchanged.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v169-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
G="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].filter(b=>b.offsetParent).map(b=>b.dataset.name)"
H="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-group-h')].map(e=>e.textContent)"
S="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].filter(b=>b.offsetParent).map(b=>b.dataset.name||'')"
BTN="""()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')]; const g=n=>bs.find(b=>b.dataset.name===n);
 const r=e=>{const x=e.getBoundingClientRect(); return [Math.round(x.left),Math.round(x.top),Math.round(x.width),Math.round(x.height)]};
 const c=g('龍鬚菜'), w=g('水蓮'), f=g('茴香'); if(!c) return null;
 return {rect:r(c), wl:r(w), fn:r(f), cls:c.className, bg:getComputedStyle(c).backgroundColor, wbg:getComputedStyle(w).backgroundColor, text:c.textContent.trim(), grp:c.dataset.group, caret:c.textContent.includes('▾')}}"""
ISS="""()=>{const L=(n,item)=>{const i=lotRangeIssue({id:'q'+n+item,number:n,machineId:detectMachineId(n,'morning'),half:'morning',day:state.day,item,status:'pending'}); return i?i.title:null};
 return {l3012:L(3012,'龍鬚菜'), l3600:L(3600,'龍鬚菜'), l1012:L(1012,'龍鬚菜'), old3012:L(3012,'海菜-龍鬚菜'), old1012:L(1012,'海菜-龍鬚菜'),
  wl3012:L(3012,'水蓮'), wl1012:L(1012,'水蓮'), grp:[cropGroupOfName('龍鬚菜'),cropGroupOfName('海菜-龍鬚菜')],
  names:['海菜-龍鬚菜','海菜 龍鬚菜','龍鬚菜'].map(n=>[itemCellName(n),itemDisplayNameRaw(n),canonicalItemName(n)]), crop:(c=>c&&[c.n,c.g,c.h])(findCrop('海菜-龍鬚菜'))}}"""
def region(pg,v):
    try:
        pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(400)
        pg.locator(f'.overlay button[data-act="region-set"][data-v="{v}"]').click(timeout=4000); pg.wait_for_timeout(300)
    except Exception:
        pg.evaluate("(v)=>{modal=null; setLotRegion(v); render();}", v); pg.wait_for_timeout(300)
    if pg.evaluate("()=>lotRegion('morning')")!=v:
        pg.evaluate("(v)=>{modal=null; setLotRegion(v); render();}", v); pg.wait_for_timeout(300)
def kp(pg,d):
    pg.locator(f'.keypad button[data-act="digit"][data-v="{d}"]').first.click(); pg.wait_for_timeout(250)
def ctr(pg,n,scroll=True):
    b=pg.locator(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]').first
    if scroll: b.scroll_into_view_if_needed()
    bb=b.bounding_box(); return bb['x']+bb['width']/2, bb['y']+bb['height']/2
def ctr_pair(pg,who,target):
    # v175: 水菜 has two more buttons; bring the target in view first, then the source, then re-read the target
    ctr(pg,target); x,y=ctr(pg,who); tx,ty=ctr(pg,target,scroll=False); return x,y,tx,ty
def drag(pg,who,target):
    cdp=pg.context.new_cdp_session(pg)
    def touch(kind,x=None,y=None):
        cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if kind=='touchEnd' else [{'x':x,'y':y}]})
    x,y,tx,ty=ctr_pair(pg,who,target)
    touch('touchStart',x,y); pg.wait_for_timeout(650)
    started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
    if not started:
        # retry once: a stale touch / animation can swallow the first hold
        touch('touchEnd'); pg.wait_for_timeout(500)
        x,y,tx,ty=ctr_pair(pg,who,target)
        touch('touchStart',x,y); pg.wait_for_timeout(700)
        started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
    for i in range(1,13):
        touch('touchMove', x+(tx-x)*i/12, y+(ty-y)*i/12+12); pg.wait_for_timeout(40)
    touch('touchEnd'); pg.wait_for_timeout(600)
    pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
    return started
LEAFY_DEFAULT=['大陸妹','小白菜','地瓜葉','芥菜','包裝娃娃菜','菠菜','空心菜','芹菜','青江菜','芥藍','芥藍芽','茼蒿','油菜','莧菜','九層塔','香菜','皇宮菜','紅鳳菜','豌豆苗','香茅','過貓','水蓮','龍鬚菜','茴香','青花筍','巴西利']  # v175: 包裝娃娃菜 (after 芥菜) and 香茅 (after 豌豆苗) are 水菜 now
CUSTOM_LEAFY=['巴西利','茴香','水蓮','過貓','大陸妹','蔥','青花筍','豌豆苗']
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(390,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v169+', int(pg.evaluate('APP_VERSION')[1:])>=169, pg.evaluate('APP_VERSION'))
        g=pg.evaluate(G)
        leafy=[n for n in g if n in LEAFY_DEFAULT]
        ok(f'{tag} grid: 龍鬚菜 right after 水蓮, 水菜 order otherwise default (42 buttons; v172 蔥 moved to 下半場)', len(g)==42 and leafy==LEAFY_DEFAULT and g[g.index('水蓮')+1]=='龍鬚菜', [len(g), leafy])
        ok(f'{tag} grid: 大宗 part unchanged (v175: 包裝娃娃菜 moved to 水菜)', g[:4]==['高麗菜','大白菜','白蘿蔔','胡蘿蔔'], g[:4])  # v175: 包裝娃娃菜 moved to 水菜
        bt=pg.evaluate(BTN)
        ok(f'{tag} grid: 龍鬚菜 same size as 水蓮, plain (no ▾), group 水菜', bt and bt['rect'][2:]==bt['wl'][2:] and not bt['caret'] and bt['grp']=='水菜' and bt['text']=='龍鬚菜', bt)
        ok(f'{tag} grid: 龍鬚菜 green #2f6a32, different from 水蓮 paleGreen', bt and 'peel-green' in bt['cls'].split() and bt['bg']=='rgb(47, 106, 50)' and bt['wbg']=='rgb(198, 224, 168)', bt)
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='龍鬚菜'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SH}/grid-longxucai-{w}-{int(fs*100)}.png')
        i=pg.evaluate(ISS)
        ok(f'{tag} 防呆 quiet: 3012 / 3600 龍鬚菜 (3xxx 水菜)', i['l3012'] is None and i['l3600'] is None, i)
        ok(f'{tag} 防呆 warns 1012 龍鬚菜 like 水蓮', i['l1012'] and i['l1012']==i['wl1012'] and '3000' in i['l1012'] and i['wl3012'] is None, i)
        ok(f'{tag} old name 海菜-龍鬚菜 follows the same 3xxx rule', i['old3012'] is None and i['old1012']==i['l1012'], i)
        ok(f'{tag} group 水菜; old 海菜-龍鬚菜 maps to 龍鬚菜', i['grp']==['水菜','水菜'] and all(x==['龍鬚菜','龍鬚菜','龍鬚菜'] for x in i['names']) and i['crop']==['龍鬚菜','水菜','m'], i)
        # search
        for q in ('龍鬚菜','龍鬚'):
            pg.locator('#item-search').fill(q); pg.wait_for_timeout(400)
            s=pg.evaluate(S)
            ok(f'{tag} search {q}: one 龍鬚菜 button', s.count('龍鬚菜')==1 and '海菜-龍鬚菜' not in s, s)
        pg.locator('#item-search').fill('龍鬚菜'); pg.wait_for_timeout(300)
        pg.screenshot(path=f'{SH}/search-longxucai-{w}-{int(fs*100)}.png')
        pg.locator('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="龍鬚菜"]').click(); pg.wait_for_timeout(300)
        for d in '3012': kp(pg,d)
        lot=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item,lotRangeIssue(l)])")
        ok(f'{tag} search pick 龍鬚菜 + 3012 saved as 龍鬚菜 on 水菜 台, no warning', lot==[[3012,'m2','龍鬚菜',None]], lot)
        pg.context.close()
        # typed 3 / 1
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        pg.evaluate("()=>{draftNum='3'; render();}"); pg.wait_for_timeout(250)
        g3=pg.evaluate(G)
        ok(f'{tag} typed 3…: 龍鬚菜 listed right after 水蓮, under 水菜', '龍鬚菜' in g3 and g3[g3.index('水蓮')+1]=='龍鬚菜' and pg.evaluate(H)==['水菜'] and '大白菜' not in g3, [g3, pg.evaluate(H)])
        pg.screenshot(path=f'{SH}/typed3-longxucai-{w}-{int(fs*100)}.png')
        pg.evaluate("()=>{draftNum='1'; render();}"); pg.wait_for_timeout(250)
        g1=pg.evaluate(G)
        ok(f'{tag} typed 1…: 龍鬚菜 not listed, 大白菜 still there', '龍鬚菜' not in g1 and '大白菜' in g1, g1[:5])
        pg.context.close()
        # 3 區
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        region(pg,'3')
        g3=pg.evaluate(G)
        ok(f'{tag} 3 區: 龍鬚菜 listed right after 水蓮 under 水菜 (包裝娃娃菜 first)', '龍鬚菜' in g3 and g3[g3.index('水蓮')+1]=='龍鬚菜' and g3[0]=='大陸妹' and g3[g3.index('芥菜')+1]=='包裝娃娃菜' and pg.evaluate(H)==['水菜'], [g3, pg.evaluate(H)])
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='龍鬚菜'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SH}/region3-longxucai-{w}-{int(fs*100)}.png')
        for d in '012': kp(pg,d)
        btn=pg.locator('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="龍鬚菜"]')
        btn.scroll_into_view_if_needed(); btn.click(); pg.wait_for_timeout(400)
        r=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item,lotRangeIssue(l)])")
        ok(f'{tag} 3 區 + 012 + tap 龍鬚菜 → 3012 龍鬚菜, no 防呆 warning', r==[[3012,'m2','龍鬚菜',None]] and not pg.evaluate("()=>!!(modal&&modal.type==='range-warn')"), r)
        pg.screenshot(path=f'{SH}/picked3012-longxucai-{w}-{int(fs*100)}.png')
        pg.context.close()
        # 1 區
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        region(pg,'1')
        g1=pg.evaluate(G)
        ok(f'{tag} 1 區: 龍鬚菜 not listed, 大白菜 still there', '龍鬚菜' not in g1 and '大白菜' in g1, g1[:5])
        pg.context.close()
        # old record saved as 海菜-龍鬚菜
        st=base_state('morning'); 
        pg=open_page(b,w,fs,st,url=URL,h=844)
        pg.evaluate("()=>{state.lots=[{id:'o1',day:state.day,half:'morning',machineId:'m2',number:3012,item:'海菜-龍鬚菜',status:'pending',priority:'watch',qty:1,createdAt:1}]; saveState(); render();}"); pg.wait_for_timeout(300)
        cell=pg.evaluate("()=>{const e=[...document.querySelectorAll('[data-id=\"o1\"]')].map(x=>x.textContent.trim()); return [e, itemCellName('海菜-龍鬚菜'), itemIsActive(findCrop('龍鬚菜'),'海菜-龍鬚菜')]}")
        ok(f'{tag} old lot 海菜-龍鬚菜 shows 龍鬚菜 and marks the 龍鬚菜 button', cell[1]=='龍鬚菜' and cell[2] and any('龍鬚菜' in t for t in cell[0]) and not any('海菜' in t for t in cell[0]), cell)
        pg.screenshot(path=f'{SH}/old-record-longxucai-{w}-{int(fs*100)}.png')
        pg.context.close()
        # saved custom 水菜 order from before v169 (no 龍鬚菜): kept, 龍鬚菜 right after 水蓮
        st=base_state('morning'); st['itemOrderByHalf']={"fruit":{},"morning":{"水菜":CUSTOM_LEAFY,"大宗":['洋蔥','高麗菜']},"afternoon":{}}
        pg=open_page(b,w,fs,st,url=URL,h=844)
        g=pg.evaluate(G)
        leafy=[n for n in g if n in LEAFY_DEFAULT]
        ok(f'{tag} old custom 水菜 order kept (minus 蔥, v172), 龍鬚菜 inserted right after 水蓮', leafy[-8:]==CUSTOM_LEAFY[:3]+['龍鬚菜']+[n for n in CUSTOM_LEAFY[3:] if n!='蔥'], [g[:3], leafy])
        saved=pg.evaluate("()=>JSON.stringify(state.itemOrderByHalf.morning)")
        ok(f'{tag} loading does not rewrite the saved orders (v172 only drops 蔥, moved to 下半場)', json.loads(saved).get('水菜')==[n for n in CUSTOM_LEAFY if n!='蔥'] and json.loads(saved).get('大宗')==['洋蔥','高麗菜'], saved)
        pg.context.close()
        # drag 龍鬚菜 on the full grid, then reload: order persists, others kept
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        stt=drag(pg,'龍鬚菜','青花筍')  # v172: 蔥 left 上半場, so 茴香 is now beside 龍鬚菜 in the same row
        g=pg.evaluate(G)
        ok(f'{tag} full grid: hold-drag 龍鬚菜 onto 青花筍 moves it past 茴香', stt and g.index('龍鬚菜')==g.index('茴香')+1 and g.index('茴香')==g.index('水蓮')+1, g[g.index('水蓮'):g.index('水蓮')+4])
        sv=pg.evaluate("()=>JSON.stringify((state.itemOrderByHalf.morning||{})['水菜']||null)")
        ok(f'{tag} drag saved the full 水菜 order incl. 龍鬚菜', sv!='null' and '龍鬚菜' in json.loads(sv) and '水蓮' in json.loads(sv) and len(json.loads(sv))>=24, sv)
        pg.screenshot(path=f'{SH}/drag-longxucai-{w}-{int(fs*100)}.png')
        pg.context.close()
        # 備註 grouping
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        pg.locator('button:has-text("備註")').first.click(); pg.wait_for_timeout(600)
        nb=pg.evaluate("()=>{const bs=[...document.querySelectorAll('.item-btn')].filter(b=>b.offsetParent); const n=bs.map(b=>b.dataset.name); const c=bs.find(b=>b.dataset.name==='龍鬚菜'); return [n, c?c.dataset.group:null]}")
        ok(f'{tag} 備註 picker: 龍鬚菜 right after 水蓮, group 水菜', '龍鬚菜' in nb[0] and nb[0][nb[0].index('水蓮')+1]=='龍鬚菜' and nb[1]=='水菜', nb)
        pg.screenshot(path=f'{SH}/note-longxucai-{w}-{int(fs*100)}.png')
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.context.close()
    # 下半場 unchanged: 菜心 button, 瓜苗 alias
    pg=open_page(b,412,1.0,base_state('afternoon'),url=URL,h=844)
    g=pg.evaluate(G)
    ok('afternoon grid unchanged: 菜心 between 秋葵 and 黑木耳, no 龍鬚菜 button', g[g.index('秋葵')+1]=='菜心' and g[g.index('菜心')+1]=='黑木耳' and '龍鬚菜' not in g, g)
    pg.locator('#item-search').fill('龍鬚菜'); pg.wait_for_timeout(400)
    s=pg.evaluate(S)
    ok('afternoon search 龍鬚菜 still shows 佛手瓜 / 瓜苗 only', [x for x in s if x]==['佛手瓜','隼人瓜-瓜苗'], s)
    pg.screenshot(path=f'{SH}/afternoon-search-longxucai.png')
    pg.context.close()
    b.close()

# ---- Frank 12/16 (steering): 龍鬚菜 must be hold-drag reorderable on the 上半場 水菜 grid and on the
# 3 區 / 3 開頭 list; a drop keeps the full saved 水菜 order and inserts at the drop slot (v166 lesson).
SAVEDW="()=>JSON.stringify((state.itemOrderByHalf.morning||{})['水菜']||null)"
SAVEDB="()=>JSON.stringify((state.itemOrderByHalf.morning||{})['大宗']||null)"
CUSTOM_FULL=['巴西利','茴香','水蓮','過貓','大陸妹','蔥','青花筍','豌豆苗','小白菜','地瓜葉','芥菜','菠菜','空心菜','芹菜','青江菜','芥藍','芥藍芽','茼蒿','油菜','莧菜','九層塔','香菜','皇宮菜','紅鳳菜']
def leafy_of(g): return [n for n in g if n in LEAFY_DEFAULT]
def drag_checks(tag, pg_open, do_drag, shot):
    # 1) full grid, default order: drag 龍鬚菜 up onto 九層塔 (紅鳳菜 at 320@130 since v172)
    pg=pg_open(None)
    x0,y0=ctr(pg,'龍鬚菜'); tx,ty=ctr(pg,'九層塔')
    tgt='紅鳳菜' if '320' in tag else '九層塔'  # v172: at 320@130 九層塔 is now beside 龍鬚菜 (蔥 left 上半場)
    stt=do_drag(pg,'龍鬚菜',tgt)
    g=pg.evaluate(G); lf=leafy_of(g); sv=json.loads(pg.evaluate(SAVEDW) or 'null')
    ok(f'{tag} grid drag: hold arms the drag', stt)
    ok(f'{tag} grid drag: 龍鬚菜 moved up to 九層塔 / 紅鳳菜', lf.index('龍鬚菜')<lf.index('水蓮') and abs(lf.index('龍鬚菜')-lf.index(tgt))<=1, lf)
    ok(f'{tag} grid drag: saved 水菜 order is the full list (all 24; v172 蔥 moved)', sv and len(sv)==26 and set(sv)==set(LEAFY_DEFAULT) and sv==lf, [sv, lf])
    pg.screenshot(path=f'{SH}/{shot}-grid-drag.png')
    pg.context.close()
    # 2) 3 區 list, default order: drag 龍鬚菜 down onto 巴西利
    pg=pg_open(None)
    region(pg,'3')
    g0=pg.evaluate(G)
    stt=do_drag(pg,'龍鬚菜','巴西利')
    g=pg.evaluate(G); sv=json.loads(pg.evaluate(SAVEDW) or 'null')
    ok(f'{tag} 3 區 drag: hold arms the drag', stt)
    ok(f'{tag} 3 區 drag: 龍鬚菜 moved down past 茴香', '龍鬚菜' in g and g.index('龍鬚菜')>g.index('茴香'), [g0[-6:], g[-6:]])
    ok(f'{tag} 3 區 drag: saved 水菜 order is the full list, 包裝娃娃菜 not mixed in', sv and len(sv)==26 and set(sv)==set(LEAFY_DEFAULT) and sv==leafy_of(g), [sv, g])
    pg.screenshot(path=f'{SH}/{shot}-region3-drag.png')
    region(pg,'')
    full=pg.evaluate(G)
    ok(f'{tag} 3 區 drop: full grid shows the same 水菜 order', leafy_of(full)==leafy_of(g) and full[:4]==['高麗菜','大白菜','白蘿蔔','胡蘿蔔'], [leafy_of(full), full[:4]])
    pg.context.close()
    # 3) 3 區 list with a saved custom 水菜 order (+ custom 大宗): drag must not wipe it
    stt0=base_state('morning'); stt0['itemOrderByHalf']={"fruit":{},"morning":{"水菜":CUSTOM_FULL,"大宗":['洋蔥','高麗菜','大白菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','金絲菇','杏鮑菇','其他菇類','鴻喜菇','濕香菇','洋菇','香茅','秀珍菇','草菇','珊瑚菇']},"afternoon":{}}
    pg=pg_open(stt0)
    before=pg.evaluate(G); bsaved=pg.evaluate(SAVEDB)
    region(pg,'3')
    do_drag(pg,'龍鬚菜','大陸妹')
    g=pg.evaluate(G); sv=json.loads(pg.evaluate(SAVEDW) or 'null')
    pg.screenshot(path=f'{SH}/{shot}-region3-custom-drag.png')
    region(pg,'')
    after=pg.evaluate(G)
    lf_b=leafy_of(before); lf_a=leafy_of(after)
    ok(f'{tag} 3 區 custom: 龍鬚菜 moved', lf_a.index('龍鬚菜')!=lf_b.index('龍鬚菜'), [lf_b, lf_a])
    ok(f'{tag} 3 區 custom: the rest of the custom 水菜 order is kept', [n for n in lf_a if n!='龍鬚菜']==[n for n in lf_b if n!='龍鬚菜'] and [n for n in lf_b if n not in ('香茅','包裝娃娃菜')][:3]==['巴西利','茴香','水蓮'], [lf_b, lf_a])  # v175: 香茅 / 包裝娃娃菜 new in 水菜, merged into the old saved order
    ok(f'{tag} 3 區 custom: saved 水菜 order full (25) and equals the shown order', sv and len(sv)==26 and sv==lf_a, [sv, lf_a])
    ok(f'{tag} 3 區 custom: saved 大宗 order untouched, 大宗 grid unchanged', pg.evaluate(SAVEDB)==bsaved and after[:len([n for n in before if n not in LEAFY_DEFAULT])]==[n for n in before if n not in LEAFY_DEFAULT], [bsaved, pg.evaluate(SAVEDB), before[:18], after[:18]])
    pg.context.close()
    # 4) typed 3 開頭 list: drag 龍鬚菜 up onto 水蓮's neighbour 過貓
    pg=pg_open(None)
    pg.evaluate("()=>{draftNum='3'; render();}"); pg.wait_for_timeout(250)
    stt=do_drag(pg,'龍鬚菜','紅鳳菜')
    g=pg.evaluate(G); sv=json.loads(pg.evaluate(SAVEDW) or 'null')
    ok(f'{tag} typed 3… drag: hold arms and 龍鬚菜 moved up', stt and g.index('龍鬚菜')<g.index('水蓮'), g)
    ok(f'{tag} typed 3… drag: saved 水菜 order full (25)', sv and len(sv)==26 and set(sv)==set(LEAFY_DEFAULT), sv)
    pg.screenshot(path=f'{SH}/{shot}-typed3-drag.png')
    pg.context.close()

def wk_region(pg,v):
    pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(300)
    pg.locator(f'.overlay button[data-act="region-set"][data-v="{v}"]').click(); pg.wait_for_timeout(300)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'chromium {w}@{int(fs*100)}'
        drag_checks(tag, lambda st, w=w, fs=fs: open_page(b,w,fs,st or base_state('morning'),url=URL,h=844), drag, f'drag-chromium-{w}-{int(fs*100)}')
    b.close()
    from wk import open_wk, hold as wk_hold, move as wk_move, lift as wk_lift, ctr as wk_ctr
    wb=p.webkit.launch()
    def wk_drag(pg,who,target):
        sel=lambda n: '.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="%s"]' % n
        x,y=wk_ctr(pg, sel(who)); tx,ty=wk_ctr(pg, sel(target))
        wk_hold(pg,x,y,650)
        started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
        wk_move(pg,x,y,tx,ty+12,12); wk_lift(pg,tx,ty+12)
        pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
        return started
    for mode in ('safari','standalone'):
        drag_checks(f'webkit-{mode}', lambda st, mode=mode: open_wk(wb,p,st or base_state('morning'),url=URL,standalone=(mode=='standalone')), wk_drag, f'drag-webkit-{mode}')
    wb.close()
print('ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
sys.exit(1 if fails else 0)
