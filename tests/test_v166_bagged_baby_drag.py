# v166: 包裝娃娃菜 can be hold-dragged to reorder (Frank 12/11 「為什麼包裝娃娃菜不能被拖曳」).
# v165 put it on the 3 開頭 / 3 區 list, where it was the only 大宗 button, so its drag section had
# one button: it could not move and the drop saved 大宗 = [包裝娃娃菜], wiping the saved 大宗 order.
# Now it drags among the buttons shown there; the drop keeps the saved 大宗 order and puts
# 包裝娃娃菜 at the slot it was dropped in. Full grid drag unchanged. Default stays after 大白菜.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
# v175: 包裝娃娃菜 moved from 上半場大宗 (after 大白菜) to 上半場水菜 (after 芥菜), Frank 12/17 「包裝娃娃菜也是水菜區的東西」.
# This file checks the old 大宗 placement, so it is superseded; colour / label / 3xxx / drag are covered by test_v175_custom_color.py.
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v175 (tests/test_v175_custom_color.py)'); sys.exit(0)
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/v166-shots'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
G="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].map(b=>b.dataset.name)"
SAVED="()=>JSON.stringify((state.itemOrderByHalf.morning||{})['大宗']||null)"
DEF=['高麗菜','大白菜','包裝娃娃菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','洋蔥']
CUSTOM=['洋蔥','高麗菜','大白菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','金絲菇','杏鮑菇','其他菇類','鴻喜菇','濕香菇','洋菇','香茅','秀珍菇','草菇','珊瑚菇']
def ctr(pg,n):
    b=pg.locator(f'.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="{n}"]').first
    b.scroll_into_view_if_needed(); bb=b.bounding_box(); return bb['x']+bb['width']/2, bb['y']+bb['height']/2
def region(pg,v):
    pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(300)
    pg.locator(f'.overlay button[data-act="region-set"][data-v="{v}"]').click(); pg.wait_for_timeout(300)
def drag(pg,who,target):
    cdp=pg.context.new_cdp_session(pg)
    def touch(kind,x=None,y=None):
        cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[] if kind=='touchEnd' else [{'x':x,'y':y}]})
    x,y=ctr(pg,who); tx,ty=ctr(pg,target)
    touch('touchStart',x,y); pg.wait_for_timeout(650)
    started=pg.evaluate("()=>!!(dragState&&dragState.kind==='item')")
    for i in range(1,13):
        touch('touchMove', x+(tx-x)*i/12, y+(ty-y)*i/12+12); pg.wait_for_timeout(40)
    touch('touchEnd'); pg.wait_for_timeout(600)
    pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
    return started
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((390,1.0),(412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        # full grid
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==390: ok('version >= v166', int(pg.evaluate('APP_VERSION')[1:])>=166, pg.evaluate('APP_VERSION'))
        g=pg.evaluate(G)
        ok(f'{tag} default: 包裝娃娃菜 right after 大白菜', g[:8]==DEF, g[:8])
        drag(pg,'包裝娃娃菜','洋蔥')
        g=pg.evaluate(G)
        ok(f'{tag} full grid: drag 包裝娃娃菜 down to 洋蔥 moves it', g.index('包裝娃娃菜')>g.index('進口馬鈴薯') and '包裝娃娃菜' in json.loads(pg.evaluate(SAVED)), [g[:9], pg.evaluate(SAVED)])
        pg.screenshot(path=f'{SH}/full-drag-{w}.png')
        drag(pg,'包裝娃娃菜','高麗菜')
        g=pg.evaluate(G)
        ok(f'{tag} full grid: drag 包裝娃娃菜 to the top', g[0]=='包裝娃娃菜', g[:6])
        drag(pg,'白蘿蔔','高麗菜')
        g=pg.evaluate(G)
        ok(f'{tag} full grid: another 大宗 button can be dragged past it', g[:2]==['包裝娃娃菜','白蘿蔔'] and g.index('白蘿蔔')<g.index('高麗菜'), g[:6])
        pg.context.close()
        # 3 區 list, default order
        pg=open_page(b,w,fs,base_state('morning'),url=URL,h=844)
        region(pg,'3')
        g=pg.evaluate(G)
        ok(f'{tag} 3 區: 包裝娃娃菜 shown first (v165)', g[0]=='包裝娃娃菜', g[:4])
        st=drag(pg,'包裝娃娃菜','小白菜')
        g=pg.evaluate(G); sv=json.loads(pg.evaluate(SAVED) or 'null')
        ok(f'{tag} 3 區: hold starts a drag', st)
        ok(f'{tag} 3 區: drag 包裝娃娃菜 down to 小白菜 moves it', g.index('包裝娃娃菜')>g.index('大陸妹') and g.index('包裝娃娃菜')<=g.index('小白菜')+1, g[:6])
        ok(f'{tag} 3 區: saved 大宗 order is the full 大宗 list (not just 包裝娃娃菜)', sv and len(sv)>=17 and '大白菜' in sv and '洋蔥' in sv, sv)
        pg.screenshot(path=f'{SH}/region3-drag-{w}.png')
        moved=g.index('包裝娃娃菜')
        region(pg,'')
        full=pg.evaluate(G)
        ok(f'{tag} 3 區 drop: full grid shows 包裝娃娃菜 at the same slot, rest default', full.index('包裝娃娃菜')==moved and [n for n in full if n!='包裝娃娃菜'][:7]==[n for n in DEF if n!='包裝娃娃菜'][:7], [moved, full[:8]])
        pg.context.close()
        # 3 區 list with a saved custom 大宗 order: must not be wiped
        stt=base_state('morning'); stt['itemOrderByHalf']={"fruit":{},"morning":{"大宗":CUSTOM},"afternoon":{}}
        pg=open_page(b,w,fs,stt,url=URL,h=844)
        before=pg.evaluate(G)
        region(pg,'3')
        drag(pg,'包裝娃娃菜','地瓜葉')
        sv=json.loads(pg.evaluate(SAVED) or 'null')
        region(pg,'')
        after=pg.evaluate(G)
        ok(f'{tag} 3 區 drop keeps the saved custom 大宗 order (洋蔥 stays first)', after[0]=='洋蔥' and [n for n in after if n!='包裝娃娃菜'][:8]==[n for n in before if n!='包裝娃娃菜'][:8], [before[:8], after[:8], sv])
        pg.context.close()
        # saved order from before v148 (without 包裝娃娃菜) still puts it right after 大白菜
        stt=base_state('morning'); stt['itemOrderByHalf']={"fruit":{},"morning":{"大宗":['白蘿蔔','高麗菜','大白菜','胡蘿蔔']},"afternoon":{}}
        pg=open_page(b,w,fs,stt,url=URL,h=844)
        g=pg.evaluate(G)
        ok(f'{tag} old saved order without 包裝娃娃菜: still right after 大白菜', g[:4]==['白蘿蔔','高麗菜','大白菜','包裝娃娃菜'], g[:5])
        # v165 號段 + v164 color/label kept
        r=pg.evaluate("()=>{const c=[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='包裝娃娃菜'); const mk=(n)=>({id:'q',number:n,machineId:'m2',half:'morning',day:state.day,item:'包裝娃娃菜',status:'pending'}); return [c.className, c.innerHTML.replace(/ draggable=.false./g, ''), lotRangeIssue(mk(3012)), lotRangeIssue(mk(1012))&&lotRangeIssue(mk(1012)).title]}")
        ok(f'{tag} v164 lemon + 包裝/娃娃菜 label, v165 3xxx rule kept', 'peel-lemon' in r[0] and '包裝<br>娃娃菜' in r[1] and r[2] is None and r[3] and '3000' in r[3], r)
        ok(f'{tag} no page errors', not errs, errs[:3])
        pg.context.close()
    b.close()
print('ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
sys.exit(1 if fails else 0)
