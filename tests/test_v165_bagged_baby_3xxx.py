# v165 (T-64): 包裝娃娃菜 號段 is 3 開頭 like 水菜 (Frank 12/11 「包裝娃娃菜是在3開頭」).
# Button stays in the 上半場大宗 grid next to 大白菜, same lemon color and 包裝/娃娃菜 label.
# 號碼防呆 expects 3xxx; the 上半場 抄號 list filtered by 3 開頭 / 3 區 lists it (under 水菜),
# the 1 開頭 / 1 區 list does not. 備註 分區 stays 大宗.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
# v175: 包裝娃娃菜 moved from 上半場大宗 (after 大白菜) to 上半場水菜 (after 芥菜), Frank 12/17 「包裝娃娃菜也是水菜區的東西」.
# This file checks the old 大宗 placement, so it is superseded; colour / label / 3xxx / drag are covered by test_v175_custom_color.py.
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v175 (tests/test_v175_custom_color.py)'); sys.exit(0)
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v165-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
G="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].filter(b=>b.offsetParent).map(b=>b.dataset.name)"
H="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-group-h')].map(e=>e.textContent)"
BTN="""()=>{const c=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')].find(b=>b.dataset.name==='包裝娃娃菜'); if(!c) return null;
 const r=c.getBoundingClientRect(); const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')];
 const k=bs.find(b=>b.dataset.name==='高麗菜').getBoundingClientRect();
 return {rect:[r.left,r.top,r.width,r.height].map(Math.round), under:[Math.round(k.left),Math.round(k.top)], cls:c.className, bg:getComputedStyle(c).backgroundColor, html:c.innerHTML, text:c.textContent.trim(), grp:c.dataset.group}}"""
ISS="""()=>{const mk=(n,item,m)=>({id:'q'+n+item,number:n,machineId:m,half:'morning',day:state.day,item,status:'pending'});
 const L=(n,item,m)=>{const i=lotRangeIssue(mk(n,item,m)); return i?i.title:null};
 return {b3012:L(3012,'包裝娃娃菜','m2'), b3300:L(3300,'包裝娃娃菜','m3'), b3600:L(3600,'包裝娃娃菜','m3'), b1012:L(1012,'包裝娃娃菜','m1'),
  old3012:L(3012,'芥菜-包裝娃娃菜','m2'), old1012:L(1012,'芥菜-包裝娃娃菜','m1'),
  leaf3012:L(3012,'小白菜','m2'), leaf1012:L(1012,'小白菜','m1'), cab3012:L(3012,'大白菜','m2'), cab1012:L(1012,'大白菜','m1'),
  grp:[cropGroupOfName('包裝娃娃菜'),planCategoryOf('包裝娃娃菜')],
  fixes:(()=>{const lot={id:'fx',number:1012,machineId:'m1',half:'morning',day:state.day,item:'包裝娃娃菜',status:'pending'}; const i=lotRangeIssue(lot); return i?rangeFixCandidates(lot,i).map(c=>[c.num,c.mid]):null})()}}"""
def region(pg,v):
    pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(300)
    pg.locator(f'.overlay button[data-act="region-set"][data-v="{v}"]').click(); pg.wait_for_timeout(300)
def kp(pg,d):
    pg.locator(f'.keypad button[data-act="digit"][data-v="{d}"]').first.click(); pg.wait_for_timeout(250)
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(390,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v165+', int(pg.evaluate('APP_VERSION')[1:])>=165, pg.evaluate('APP_VERSION'))
        i=pg.evaluate(ISS)
        ok(f'{tag} 防呆 quiet: 3012 / 3300 / 3600 包裝娃娃菜', i['b3012'] is None and i['b3300'] is None and i['b3600'] is None, i)
        ok(f'{tag} 防呆 warns 1012 包裝娃娃菜 as 水菜 3 開頭 (same as 小白菜)', i['b1012']==i['leaf1012'] and i['b1012'] and '3000' in i['b1012'], i)
        ok(f'{tag} old name 芥菜-包裝娃娃菜 follows the same 3 開頭 rule', i['old3012'] is None and i['old1012']==i['b1012'], i)
        ok(f'{tag} other items unchanged (小白菜 3 ok / 1 warn, 大白菜 1 ok / 3 warn)', i['leaf3012'] is None and i['leaf1012'] and i['cab1012'] is None and i['cab3012'] and '1000' in i['cab3012'], i)
        ok(f'{tag} 一鍵改 1012 → 3012 on the 水菜 台', i['fixes'] and [3012,'m2'] in i['fixes'], i['fixes'])
        ok(f'{tag} 備註 分區 still 大宗', i['grp']==['大宗','大宗'], i['grp'])
        g=pg.evaluate(G)
        ok(f'{tag} full grid: 包裝娃娃菜 right after 大白菜 (42 buttons incl. 龍鬚菜 v169, 蔥 moved v172)', len(g)==42 and g.index('包裝娃娃菜')==g.index('大白菜')+1, g[:6])
        bt=pg.evaluate(BTN)
        ok(f'{tag} full grid: same place/size, lemon, label 包裝/娃娃菜, group 大宗', bt and bt['rect'][2:]==[bt['rect'][2],52] and bt['rect'][0]==bt['under'][0] and 'peel-lemon' in bt['cls'] and bt['bg']=='rgb(200, 209, 74)' and '包裝<br>娃娃菜' in bt['html'] and bt['grp']=='大宗', bt)
        pg.screenshot(path=f'{SH}/grid-{w}-{int(fs*100)}.png')
        # typed first digit 3 / 1 (不選區)
        pg.evaluate("()=>{draftNum='3'; render();}"); pg.wait_for_timeout(250)
        g3=pg.evaluate(G)
        ok(f'{tag} typed 3…: 包裝娃娃菜 listed, first, under 水菜 heading', '包裝娃娃菜' in g3 and g3[0]=='包裝娃娃菜' and pg.evaluate(H)==['水菜'], [g3[:4], pg.evaluate(H)])
        pg.evaluate("()=>{draftNum='1'; render();}"); pg.wait_for_timeout(250)
        ok(f'{tag} typed 1…: 包裝娃娃菜 not listed (3 開頭 item)', '包裝娃娃菜' not in pg.evaluate(G) and '大白菜' in pg.evaluate(G), pg.evaluate(G)[:5])
        pg.evaluate("()=>{draftNum=''; render();}"); pg.wait_for_timeout(250)
        # 選區 3: save 3012 then pick 包裝娃娃菜
        region(pg,'3')
        g3=pg.evaluate(G)
        ok(f'{tag} 3 區: 包裝娃娃菜 listed under 水菜', '包裝娃娃菜' in g3 and pg.evaluate(H)==['水菜'], [g3[:4], pg.evaluate(H)])
        pg.screenshot(path=f'{SH}/region3-{w}-{int(fs*100)}.png')
        for d in '012': kp(pg,d)
        lot=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item])")
        ok(f'{tag} 3 區 + 012 saved 3012 on 第二台・水菜', lot==[[3012,'m2','']], lot)
        btn=pg.locator('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="包裝娃娃菜"]')
        btn.scroll_into_view_if_needed(); btn.click(); pg.wait_for_timeout(400)
        r=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item,lotRangeIssue(l)])")
        ok(f'{tag} tap 包裝娃娃菜 → 3012 包裝娃娃菜, no 防呆 warning', r==[[3012,'m2','包裝娃娃菜',None]] and not pg.evaluate("()=>!!(modal&&modal.type==='range-warn')"), r)
        pg.screenshot(path=f'{SH}/picked3012-{w}-{int(fs*100)}.png')
        pg.context.close()
        # 選區 1
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        region(pg,'1')
        g1=pg.evaluate(G)
        ok(f'{tag} 1 區: 包裝娃娃菜 not listed, 大白菜 still there', '包裝娃娃菜' not in g1 and '大白菜' in g1, g1[:5])
        # 3 開頭 on 第三台 side: 3600
        pg.context.close()
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        pg.evaluate("()=>{state.lots=[{id:'t',day:state.day,half:'morning',machineId:detectMachineId(3650,'morning'),number:3650,item:'包裝娃娃菜',status:'pending',priority:'watch',qty:1,createdAt:1}]; saveState();}"); 
        r=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,lotRangeIssue(l)])")
        ok(f'{tag} 3650 包裝娃娃菜 on 第三台 side: no 防呆 warning', r[0][2] is None and r[0][1] in ('m2','m3'), r)
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.context.close()
    b.close()
print('ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
sys.exit(1 if fails else 0)
