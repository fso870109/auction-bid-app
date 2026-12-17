# v175 (Frank 12/17): 自己輸入 buttons get a colour; 香茅 and 包裝娃娃菜 are 上半場水菜 buttons now.
#  - 「選品項的左上角那兩個按鈕沒有顏色而且是水菜的位置」: custom 娃娃菜 / 翡翠娃 at the top of the 備註 水菜 tab were dark.
#    娃娃菜 = 包裝娃娃菜 (alias now): the custom entry merges into that button (counts, use log, open 備註 move over).
#    翡翠娃 stays a 自己輸入 button, coloured like 芥菜 翡翠娃娃菜 (paleGreen), shown only in the 水菜 tab.
#    An unmatched custom name takes the colour of the tab / list it sits in (水菜 midGreen, 大宗 cream, 瓜果 green).
#  - 「香茅是屬於水菜區的東西」「包裝娃娃菜也是水菜區的東西」: both moved 大宗 → 水菜 (same 上半場, still 42 buttons):
#    包裝娃娃菜 right after 芥菜 (lemon, 包裝/娃娃菜 label kept), 香茅 right after 豌豆苗 (paleYellow).
#    防呆 3xxx quiet / 1xxx warns, 備註 分區 水菜, saved 大宗 orders drop them, drag works in 水菜.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v175-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
OLD_FLAGS={k:True for k in ['itemsMigratedV17','itemsMigratedV21','itemsMigratedV46','itemsMigratedV67','itemsMigratedV85','itemsMigratedV86','itemsMigratedV108','itemsMigratedV120','itemsMigratedV129','itemsMigratedV138','itemsMigratedV172']}
BULK=['高麗菜','大白菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','洋蔥','金絲菇','杏鮑菇','其他菇類','鴻喜菇','濕香菇','洋菇','秀珍菇','草菇','珊瑚菇']
LEAFY=['大陸妹','小白菜','地瓜葉','芥菜','包裝娃娃菜','菠菜','空心菜','芹菜','青江菜','芥藍','芥藍芽','茼蒿','油菜','莧菜','九層塔','香菜','皇宮菜','紅鳳菜','豌豆苗','香茅','過貓','水蓮','龍鬚菜','茴香','青花筍','巴西利']
def old_state(half='morning'):
    st=base_state(half); st.update(OLD_FLAGS)
    st['customItemsByHalf']={'fruit':[],'morning':['娃娃菜','翡翠娃','阿明菜'],'afternoon':['阿土瓜']}
    st['itemCountsByHalf']={'fruit':{},'morning':{'娃娃菜':5,'包裝娃娃菜':2,'翡翠娃':3},'afternoon':{}}
    st['itemUseLogByHalf']={'fruit':{},'morning':{'娃娃菜':[{'day':st['day'],'n':2}]},'afternoon':{}}
    st['itemOrderByHalf']={'fruit':{},'morning':{'大宗':['洋蔥','香茅','高麗菜','包裝娃娃菜','大白菜'],'自己輸入':['阿明菜','娃娃菜','翡翠娃']},'afternoon':{}}
    st['planItems']=[{'id':'p1','text':'娃娃菜','forDay':st['day'],'done':False,'doneOn':'','createdOn':st['day'],'qty':3,'purpose':'retail'},
                     {'id':'p2','text':'娃娃菜','forDay':st['day'],'done':True,'doneOn':st['day'],'createdOn':st['day'],'qty':1,'purpose':'retail'}]
    return st
G="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].filter(b=>b.offsetParent).map(b=>b.dataset.name)"
PLAN="""(tab)=>{ planGridTab=tab; planGridOpen=true; planVariantPick=null; render();
  const bs=[...document.querySelectorAll('#plan-screen .plan-grid-list .item-btn')].filter(b=>b.offsetParent);
  const info=b=>{const r=b.getBoundingClientRect(), cs=getComputedStyle(b); return {n:b.dataset.name, cls:b.className, bg:cs.backgroundColor, bs:cs.borderTopStyle, w:Math.round(r.width), h:Math.round(r.height)}};
  return {heads:[...document.querySelectorAll('#plan-screen .plan-grid-list .item-group-h')].map(e=>e.textContent), btns:bs.map(info)} }"""
MIG="""()=>({cust:state.customItemsByHalf, counts:state.itemCountsByHalf.morning, log:Object.keys(state.itemUseLogByHalf.morning||{}),
  plan:state.planItems.map(p=>[p.text,p.done,p.qty]), order:state.itemOrderByHalf.morning, ver:APP_VERSION})"""
ISS="""()=>{const L=(n,item)=>{const i=lotRangeIssue({id:'q'+n+item,number:n,machineId:detectMachineId(n,'morning'),half:'morning',day:state.day,item,status:'pending'}); return i?i.title:null};
  return {k3:L(3012,'香茅'), k1:L(1012,'香茅'), b3:L(3012,'包裝娃娃菜'), b1:L(1012,'包裝娃娃菜'), w3:L(3012,'娃娃菜'), sec:[cropGroupOfName('香茅'), cropGroupOfName('包裝娃娃菜'), cropGroupOfName('娃娃菜')]}}"""
def btn(res,n): return next((b for b in res['btns'] if b['n']==n),None)
def plan_checks(tag,pg,shot=None):
    m=pg.evaluate(MIG)
    ok(f'{tag} version v175+', int(m['ver'][1:])>=175, m['ver'])
    ok(f'{tag} migration: custom 娃娃菜 merged away, 翡翠娃 / 阿明菜 / 下半場 阿土瓜 kept', m['cust']['morning']==['翡翠娃','阿明菜'] and m['cust']['afternoon']==['阿土瓜'], m['cust'])
    ok(f'{tag} migration: 娃娃菜 count 5 + 2 → 包裝娃娃菜 7, use log moved, 翡翠娃 count kept', m['counts'].get('包裝娃娃菜')==7 and '娃娃菜' not in m['counts'] and m['counts'].get('翡翠娃')==3 and '包裝娃娃菜' in m['log'] and '娃娃菜' not in m['log'], [m['counts'], m['log']])
    ok(f'{tag} migration: open 備註 娃娃菜 → 包裝娃娃菜 (×3 kept), finished one untouched', m['plan']==[['包裝娃娃菜',False,3],['娃娃菜',True,1]], m['plan'])
    ok(f'{tag} migration: saved 大宗 order drops 香茅 / 包裝娃娃菜, 自己輸入 order drops 娃娃菜', m['order'].get('大宗')==['洋蔥','高麗菜','大白菜'] and m['order'].get('自己輸入')==['阿明菜','翡翠娃'], m['order'])
    pg.evaluate("()=>{openPlan(); render();}"); pg.wait_for_timeout(300)
    lf=pg.evaluate(PLAN,'leafy'); pg.wait_for_timeout(250)
    if shot: pg.screenshot(path=shot)
    names=[b['n'] for b in lf['btns']]
    ok(f'{tag} 備註 水菜 tab: 自己輸入 翡翠娃, 阿明菜 first; no 娃娃菜 duplicate', names[:2]==['翡翠娃','阿明菜'] and '娃娃菜' not in names and lf['heads'][:1]==['自己輸入'], [names[:6], lf['heads']])
    fj=btn(lf,'翡翠娃'); am=btn(lf,'阿明菜'); jc=btn(lf,'芥菜'); bw=btn(lf,'包裝娃娃菜'); xm=btn(lf,'香茅')
    ok(f'{tag} 翡翠娃 coloured like 翡翠娃娃菜 (paleGreen, same as 大陸妹), dashed border kept', fj and 'peel-paleGreen' in fj['cls'] and fj['bg']==btn(lf,'大陸妹')['bg'] and fj['bs']=='dashed', [fj, btn(lf,'大陸妹')])
    ok(f'{tag} unmatched 阿明菜 in 水菜 tab gets 水菜 green (midGreen, same as 小白菜), dashed', am and 'peel-midGreen' in am['cls'] and am['bs']=='dashed' and am['bg']==btn(lf,'小白菜')['bg'], [am, btn(lf,'小白菜')])
    ok(f'{tag} custom buttons same size as 芥菜', fj and jc and (fj['w'],fj['h'])==(jc['w'],jc['h']) and (am['w'],am['h'])==(jc['w'],jc['h']), [fj, jc])
    ok(f'{tag} 備註 水菜 tab has 包裝娃娃菜 right after 芥菜 (lemon) and 香茅 right after 豌豆苗 (paleYellow)', bw and xm and names[names.index('芥菜')+1]=='包裝娃娃菜' and names[names.index('豌豆苗')+1]=='香茅' and 'peel-lemon' in bw['cls'] and 'peel-paleYellow' in xm['cls'], [names, bw, xm])
    bk=pg.evaluate(PLAN,'bulk'); bn=[b['n'] for b in bk['btns']]
    ok(f'{tag} 備註 大宗 tab: no 香茅 / 包裝娃娃菜 / 翡翠娃; unmatched 阿明菜 there in 大宗 cream', '香茅' not in bn and '包裝娃娃菜' not in bn and '翡翠娃' not in bn and btn(bk,'阿明菜') and 'peel-cream' in btn(bk,'阿明菜')['cls'], [bn[:6], btn(bk,'阿明菜')])
    gd=pg.evaluate(PLAN,'gourd'); g1=btn(gd,'阿土瓜')
    ok(f'{tag} 備註 瓜果 tab: unmatched 阿土瓜 in 瓜果 green', g1 and 'peel-green' in g1['cls'], g1)
    pg.evaluate("()=>{planGridOpen=false; closePlan&&closePlan(); state.tab='note'; render();}"); pg.wait_for_timeout(300)
def grid_checks(tag,pg):
    pg.evaluate("()=>{state.tab='note'; modal=null; draftNum=''; render();}"); pg.wait_for_timeout(300)
    g=pg.evaluate(G)
    cat=[n for n in g if n not in ('翡翠娃','阿明菜')]
    ok(f'{tag} 上半場 grid: 42 buttons, 大宗 without 香茅/包裝娃娃菜, 水菜 has them', len(cat)==42 and sorted(n for n in cat if n in BULK)==sorted(BULK) and not ({'香茅','包裝娃娃菜'} & set(n for n in cat if n in BULK)) and [n for n in cat if n in LEAFY]==LEAFY, [len(cat), cat])
    info=pg.evaluate("""()=>{const q=n=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(b=>b.dataset.name===n);
      const f=n=>{const b=q(n); if(!b) return null; const r=b.getBoundingClientRect(); return {cls:b.className, grp:b.dataset.group, w:Math.round(r.width), h:Math.round(r.height), html:b.innerHTML.replace(/ draggable=.false./g,'')}};
      return {fj:f('翡翠娃'), am:f('阿明菜'), bw:f('包裝娃娃菜'), xm:f('香茅'), jc:f('芥菜')}}""")
    ok(f'{tag} 抄號 grid: custom 翡翠娃 paleGreen, same size as 芥菜', info['fj'] and 'peel-paleGreen' in info['fj']['cls'] and (info['fj']['w'],info['fj']['h'])==(info['jc']['w'],info['jc']['h']), info)
    ok(f'{tag} 抄號 grid: 包裝娃娃菜 group 水菜, lemon, label 包裝/娃娃菜; 香茅 group 水菜 paleYellow', info['bw']['grp']=='水菜' and 'peel-lemon' in info['bw']['cls'] and '包裝<br>娃娃菜' in info['bw']['html'] and info['xm']['grp']=='水菜' and 'peel-paleYellow' in info['xm']['cls'], info)
    pg.evaluate("()=>{draftNum='3'; render();}"); pg.wait_for_timeout(250)
    g3=pg.evaluate(G)
    ok(f'{tag} 3… list: 翡翠娃 (custom) first, 包裝娃娃菜 after 芥菜, 香茅 after 豌豆苗', g3[0]=='翡翠娃' and '阿明菜' not in g3 and g3[g3.index('芥菜')+1]=='包裝娃娃菜' and g3[g3.index('豌豆苗')+1]=='香茅', g3)
    pg.evaluate("()=>{draftNum='1'; render();}"); pg.wait_for_timeout(250)
    g1=pg.evaluate(G)
    ok(f'{tag} 1… list: no 香茅 / 包裝娃娃菜 / 翡翠娃', not ({'香茅','包裝娃娃菜','翡翠娃'} & set(g1)) and '高麗菜' in g1, g1[:6])
    pg.evaluate("()=>{draftNum=''; render();}"); pg.wait_for_timeout(250)
    r=pg.evaluate(ISS)
    ok(f'{tag} 防呆: 香茅/包裝娃娃菜 3xxx quiet, 1xxx warns; 備註 分區 水菜; old 娃娃菜 records read as 包裝娃娃菜', r['k3'] is None and r['b3'] is None and r['w3'] is None and r['k1'] and '3000' in r['k1'] and r['b1'] and '3000' in r['b1'] and r['sec']==['水菜','水菜','水菜'], r)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'chromium {w}@{int(fs*100)}'
        pg=open_page(b,w,fs,old_state(),url=URL,h=915 if w==412 else 640)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        plan_checks(tag,pg, shot=os.path.join(SH,'plan-leafy-%dw.png'%w))
        grid_checks(tag,pg)
        # drag 包裝娃娃菜 inside 水菜 (full grid): saved 水菜 order full, 大宗 order untouched
        cdp=pg.context.new_cdp_session(pg)
        def touch(kind,x=None,y=None): cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if kind=='touchEnd' else [{'x':x,'y':y}]})
        def ctr(n):
            el=pg.locator(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]').first; el.scroll_into_view_if_needed(); bb=el.bounding_box(); return bb['x']+bb['width']/2, bb['y']+bb['height']/2
        tx,ty=ctr('地瓜葉'); x,y=ctr('包裝娃娃菜'); tx,ty=ctr('地瓜葉')
        touch('touchStart',x,y); pg.wait_for_timeout(700)
        for i in range(1,13): touch('touchMove', x+(tx-x)*i/12, y+(ty-y)*i/12); pg.wait_for_timeout(40)
        touch('touchEnd'); pg.wait_for_timeout(600); pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(300)
        sv=pg.evaluate("()=>state.itemOrderByHalf.morning")
        lf=sv.get('水菜') or []
        ok(f'{tag} drag 包裝娃娃菜 up in 水菜: moved before 芥菜 (onto 地瓜葉), saved 水菜 order full (26), 大宗 untouched', len(lf)==26 and set(lf)==set(LEAFY) and lf.index('包裝娃娃菜')<lf.index('芥菜') and sv.get('大宗')==['洋蔥','高麗菜','大白菜'], sv)
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.context.close()
    b.close()
    from wk import open_wk
    wb=p.webkit.launch()
    pg=open_wk(wb,p,old_state(),url=URL)
    plan_checks('webkit iPhone',pg, shot=os.path.join(SH,'plan-leafy-iphone.png'))
    grid_checks('webkit iPhone',pg)
    ok('webkit iPhone no page errors', not pg.errs, pg.errs[:3])
    wb.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
sys.exit(1 if fails else 0)
