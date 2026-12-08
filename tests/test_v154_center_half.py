import sys
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def slots(pg):
    return pg.evaluate("""()=>{
      const box=document.querySelector('.note-head .num');
      const sl=box && box.querySelector('.num-slots');
      if(!box||!sl) return {ok:false};
      const br=box.getBoundingClientRect(), sr=sl.getBoundingClientRect();
      const cells=[...sl.querySelectorAll('.num-slot')].map(e=>({
        t:e.textContent, w:Math.round(e.getBoundingClientRect().width*10)/10,
        cls:e.className
      }));
      return {
        ok:true,
        dx: (sr.left+sr.width/2) - (br.left+br.width/2),
        bw: br.width, sw: sr.width, left: sr.left-br.left, right: br.right-sr.right,
        cells, txt: sl.textContent, tag: !!box.querySelector('.zone-tag'),
        padL: parseFloat(getComputedStyle(box).paddingLeft)||0,
        padR: parseFloat(getComputedStyle(box).paddingRight)||0
      };
    }""")
def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1")
def touch(cdp,typ,pts):
    cdp.send('Input.dispatchTouchEvent',{'type':typ,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
def swipe(cdp,pts0,dx,dy=0,steps=6):
    touch(cdp,'touchStart',pts0)
    for s in range(1,steps+1):
        touch(cdp,'touchMove',[(x+dx*s/steps,y+dy*s/steps) for x,y in pts0])
    touch(cdp,'touchEnd',[])

with sync_playwright() as p:
    b=browser(p)
    for w,fs,tag in ((360,1.0,'360'),(412,412/390,'390'),(412,1.0,'412')):
        pg=open_page(b,w,fs,base_state('fruit'),url=URL)
        # 水果：0--- 置中，無選區左內距
        s0=slots(pg)
        ok(s0.get('ok') and len(s0.get('cells') or [])==4, f'{tag} 水果四格 {s0.get("cells")}')
        ok(s0.get('txt')=='0---' or (s0.get('cells') and s0['cells'][0]['t']=='0'), f'{tag} 水果第一格是 0（{s0.get("txt")}）')
        ok(abs(s0.get('dx',99))<=3, f'{tag} 水果空號置中 Δ={s0.get("dx"):.2f} L{s0.get("left"):.1f} R{s0.get("right"):.1f}')
        ws=[c['w'] for c in s0.get('cells') or []]
        ok(len(ws)==4 and max(ws)-min(ws)<=2, f'{tag} 水果四格等寬 {ws}')
        ok(s0.get('padL',99)<20 and abs((s0.get('padL') or 0)-(s0.get('padR') or 0))<=2,
           f'{tag} 水果左右內距對稱且無選區預留（L{s0.get("padL")} R{s0.get("padR")}）')
        # 打字不左右跳
        pg.evaluate('state.autoSave4=false; render()'); pg.wait_for_timeout(80)
        mid0=s0['dx']; left0=s0['left']; sw0=s0['sw']
        pg.locator('.keypad .key[data-v="7"]').click(); pg.wait_for_timeout(150)
        s1=slots(pg)
        ok(pg.evaluate('draftNum')=='0007', f'{tag} 打 7＝0007')
        ok(abs(s1['dx'])<=3 and abs(s1['left']-left0)<=2 and abs(s1['sw']-sw0)<=2,
           f'{tag} 打 7 後不左右跳（Δ{s1["dx"]:.2f} left {left0:.1f}→{s1["left"]:.1f} w {sw0:.1f}→{s1["sw"]:.1f}）')
        pg.locator('.keypad .key[data-v="3"]').click(); pg.wait_for_timeout(120)
        s2=slots(pg)
        ok(abs(s2['dx'])<=3 and abs(s2['left']-left0)<=2 and abs(s2['sw']-sw0)<=2,
           f'{tag} 打 73 後仍置中不跳（Δ{s2["dx"]:.2f}）')
        # 上半場未選區：四格置中；有選區標時左右內距對稱
        pg.evaluate("()=>{clearDraft(); state.currentHalf='morning'; state.lotRegionByHalf=Object.assign({},state.lotRegionByHalf,{morning:''}); render();}")
        pg.wait_for_timeout(200)
        sm=slots(pg)
        ok(sm.get('tag') and abs(sm.get('dx',99))<=4, f'{tag} 上半場未選區置中 Δ={sm.get("dx")} tag={sm.get("tag")}')
        ok(abs((sm.get('padL') or 0)-(sm.get('padR') or 0))<=2, f'{tag} 上半場有選區時左右內距對稱 L{sm.get("padL")} R{sm.get("padR")}')
        pg.evaluate("()=>{state.lotRegionByHalf.morning='3'; clearDraft(); render();}")
        pg.wait_for_timeout(200)
        sm3=slots(pg)
        ok(sm3.get('cells') and sm3['cells'][0]['t']=='3' and abs(sm3['dx'])<=4,
           f'{tag} 上半場 3 區置中 Δ={sm3.get("dx"):.2f} {sm3.get("txt")}')
        pg.locator('.keypad .key[data-v="7"]').click(); pg.wait_for_timeout(150)
        sm7=slots(pg)
        ok(abs(sm7['dx'])<=4 and abs(sm7['sw']-sm3['sw'])<=2, f'{tag} 3 區打 7 不跳（Δ{sm7["dx"]:.2f}）')
        # 下半場
        pg.evaluate("()=>{clearDraft(); state.currentHalf='afternoon'; state.lotRegionByHalf.afternoon=''; render();}")
        pg.wait_for_timeout(200)
        sa=slots(pg)
        ok(abs(sa.get('dx',99))<=4, f'{tag} 下半場未選區置中 Δ={sa.get("dx")}')
        ok(not overflow(pg), f'{tag} 不溢出')
        # 兩指方向：從水果往右→上半場→下半場，往左回水果
        pg.evaluate("()=>{clearDraft(); state.currentHalf='fruit'; render();}")
        pg.wait_for_timeout(200)
        cdp=pg.context.new_cdp_session(pg)
        vw=pg.evaluate('innerWidth'); y=300
        two=[(vw/2-40,y),(vw/2+40,y)]
        swipe(cdp,two,120); pg.wait_for_timeout(300)
        ok(pg.evaluate('state.currentHalf')=='morning', f'{tag} 兩指往右 水果→上半場')
        swipe(cdp,two,120); pg.wait_for_timeout(300)
        ok(pg.evaluate('state.currentHalf')=='afternoon', f'{tag} 兩指再往右 →下半場')
        swipe(cdp,two,120); pg.wait_for_timeout(250)
        ok(pg.evaluate('state.currentHalf')=='afternoon', f'{tag} 下半場再往右停住')
        swipe(cdp,two,-120); pg.wait_for_timeout(300)
        ok(pg.evaluate('state.currentHalf')=='morning', f'{tag} 兩指往左 →上半場')
        swipe(cdp,two,-120); pg.wait_for_timeout(300)
        ok(pg.evaluate('state.currentHalf')=='fruit', f'{tag} 兩指再往左 →水果')
        swipe(cdp,two,-120); pg.wait_for_timeout(250)
        ok(pg.evaluate('state.currentHalf')=='fruit', f'{tag} 水果再往左停住')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v152/center-{tag}.png')
        pg.context.close()
    b.close()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
