import sys,os,time; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
URL=os.environ.get('URL_OVERRIDE',URL); OLD=os.environ.get('OLD_URL','http://127.0.0.1:8826/')
SHOTS=os.environ.get('SHOTS','')
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)))
    if not c: fails.append(n)
def setup(pg, items):
    # items: list of (text, qty, which)
    pg.evaluate("(items)=>{state.planItems=[]; for(const [t,q,w] of items) addOrBumpPlanItem(t,w,{qty:q,explicit:true}); dismissActionToast&&dismissActionToast(); planUndo=null; toastMsg=''; toastAction=null; openPlan(); render();}", items); pg.wait_for_timeout(300)
def plans(pg): return pg.evaluate("()=>state.planItems.filter(p=>!p.done).map(p=>[p.text,planQtyOf(p),p.forDay>todayStr()?'tomorrow':'today'])")
def minus(pg,text):
    return pg.locator('.plan-row', has=pg.locator('.plan-text', has_text=text)).first.locator('.plan-qty-minus')
GEO="()=>[...document.querySelectorAll('.plan-row, .plan-row .plan-qty-step, .plan-row .plan-qty-minus, .plan-row .plan-qty-num, .plan-row .plan-qty-plus, .plan-row .plan-purpose, .plan-row .plan-check')].map(e=>{const r=e.getBoundingClientRect(); return [r.x,r.y,r.width,r.height].map(Math.round).join(',')})"
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        ok(f'{tag} version >=v135', int(pg.evaluate('APP_VERSION')[1:])>=135)
        # qty >1: − just lowers
        setup(pg,[('南瓜',3,'today'),('西瓜',1,'today'),('苦瓜',1,'today')])
        minus(pg,'南瓜').tap(); pg.wait_for_timeout(250)
        ok(f'{tag} − at 3 件 → 2 件, nothing deleted', plans(pg)==[['南瓜',2,'today'],['西瓜',1,'today'],['苦瓜',1,'today']], plans(pg))
        time.sleep(0.7)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/after-before-minus-{w}.png')
        # qty 1: − deletes, with the usual 已刪除 + 復原 toast
        minus(pg,'西瓜').tap(); pg.wait_for_timeout(300)
        ok(f'{tag} − at 1 件 deletes 西瓜', plans(pg)==[['南瓜',2,'today'],['苦瓜',1,'today']], plans(pg))
        t=pg.evaluate("()=>[toastMsg, !!toastAction, toastAction&&toastAction.label]")
        ok(f'{tag} same as 刪除: 「已刪除 西瓜」 toast with 復原', '已刪除' in (t[0] or '') and '西瓜' in t[0] and t[2]=='復原', t)
        if SHOTS: pg.screenshot(path=f'{SHOTS}/after-deleted-{w}.png')
        tomb=pg.evaluate("()=>Object.keys((state.syncTombstones||{}).plan||{}).length")
        pg.wait_for_timeout(1200)
        stored=pg.evaluate("()=>JSON.parse(localStorage.getItem('ty-auction-bid-v1')).planItems.map(p=>p.text)")
        ok(f'{tag} storage updated (西瓜 gone from saved state)', '西瓜' not in stored, stored)
        # undo brings it back
        pg.evaluate("()=>{undoPlanLast(); render();}"); pg.wait_for_timeout(250)
        ok(f'{tag} 復原 restores 西瓜 at 1 件', ['西瓜',1,'today'] in plans(pg), plans(pg))
        time.sleep(0.7)
        # fast double tap on the same spot: second tap must NOT hit 苦瓜 that slides into 西瓜's place
        setup(pg,[('南瓜',2,'today'),('西瓜',1,'today'),('苦瓜',1,'today'),('絲瓜',2,'today')])
        bb=minus(pg,'西瓜').bounding_box(); x,y=bb['x']+bb['width']/2,bb['y']+bb['height']/2
        pg.touchscreen.tap(x,y); pg.wait_for_timeout(120); pg.touchscreen.tap(x,y); pg.wait_for_timeout(120); pg.touchscreen.tap(x,y); pg.wait_for_timeout(300)
        ok(f'{tag} fast taps on the same −: only 西瓜 deleted, the row that moved up (苦瓜) kept', plans(pg)==[['南瓜',2,'today'],['苦瓜',1,'today'],['絲瓜',2,'today']], plans(pg))
        # after the short pause, − works again
        time.sleep(0.7); minus(pg,'絲瓜').tap(); pg.wait_for_timeout(250)
        ok(f'{tag} after a moment − works again (絲瓜 2→1)', ['絲瓜',1,'today'] in plans(pg), plans(pg))
        # ＋ unaffected; deliberate 2 taps on 2件 → 1 then delete
        time.sleep(0.7); setup(pg,[('南瓜',2,'today')])
        pg.locator('.plan-row .plan-qty-plus').first.tap(); pg.wait_for_timeout(250)
        ok(f'{tag} ＋ still adds (2→3)', plans(pg)==[['南瓜',3,'today']], plans(pg))
        minus(pg,'南瓜').tap(); pg.wait_for_timeout(250); minus(pg,'南瓜').tap(); pg.wait_for_timeout(250); minus(pg,'南瓜').tap(); pg.wait_for_timeout(250)
        ok(f'{tag} 3 deliberate − taps: 3→2→1→deleted', plans(pg)==[], plans(pg))
        # tomorrow section too
        time.sleep(0.7); setup(pg,[('南瓜',1,'tomorrow'),('西瓜',2,'today')])
        minus(pg,'南瓜').tap(); pg.wait_for_timeout(250)
        ok(f'{tag} 明天 row: − at 1 deletes too', plans(pg)==[['西瓜',2,'today']], plans(pg))
        # draft qty − (add box) unchanged: stays at minimum 1
        pg.evaluate("()=>{planQty=1; render();}"); 
        r=pg.evaluate("()=>{const b=document.querySelector('[data-act=\"plan-qty-dec\"]'); if(!b) return null; b.click(); return planQty}")
        ok(f'{tag} 新增 box − still stops at 1 (no delete there)', r in (None,1), r)
        # 全體進度 / lots untouched
        before=pg.evaluate("()=>JSON.stringify([state.lots, state.progressAnchors])")
        time.sleep(0.7); setup(pg,[('苦瓜',1,'today')]); minus(pg,'苦瓜').tap(); pg.wait_for_timeout(250)
        ok(f'{tag} lots and 全體進度 untouched', pg.evaluate("()=>JSON.stringify([state.lots, state.progressAnchors])")==before)
        pg.context.close()
    # layout identical to v134
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        g=[]
        for url in (OLD,URL):
            pg=open_page(b,w,fs,base_state('afternoon'),url=url); setup(pg,[('南瓜',3,'today'),('西瓜',1,'today'),('苦瓜',1,'tomorrow')])
            g.append(pg.evaluate(GEO)); pg.context.close()
        ok(f'{w}@{int(fs*100)} 備註 rows identical to v134 ({len(g[0])} boxes)', g[0]==g[1] and len(g[0])>10, [x for x in zip(g[0],g[1]) if x[0]!=x[1]][:3])
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
