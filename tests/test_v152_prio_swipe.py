import sys
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def prio(pg):
    return pg.evaluate("""()=>{
      const on=document.querySelector('.note-prio button.on');
      return {v:on&&on.dataset.v, t:on&&on.textContent.trim(), d:draftPriority};
    }""")
def touch(cdp,typ,pts):
    cdp.send('Input.dispatchTouchEvent',{'type':typ,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
def swipe(cdp,pts0,dx,dy=0,steps=6):
    touch(cdp,'touchStart',pts0)
    for s in range(1,steps+1):
        touch(cdp,'touchMove',[(x+dx*s/steps,y+dy*s/steps) for x,y in pts0])
    touch(cdp,'touchEnd',[])
def keypad_pt(pg):
    return pg.evaluate("""()=>{
      const k=document.querySelector('.note-screen .keypad');
      const r=k.getBoundingClientRect();
      return {x:r.left+r.width*0.5, y:r.top+r.height*0.55, w:r.width, h:r.height};
    }""")
def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth>document.documentElement.clientWidth+1")

with sync_playwright() as p:
    b=browser(p)
    for w,fs,tag in ((360,1.0,'360'),(412,412/390,'390'),(412,1.0,'412')):
        # 三個場次都有美/普/交貨
        for half in ('fruit','morning','afternoon'):
            pg=open_page(b,w,fs,base_state(half),url=URL)
            labs=pg.evaluate("[...document.querySelectorAll('.note-prio button')].map(b=>b.textContent.trim())")
            ok(labs==['交貨','普','美'], f'{tag}/{half} 按鈕左到右是交貨、普、美 {labs}')
            pg.context.close()

        st=base_state('fruit')
        pg=open_page(b,w,fs,st,url=URL)
        cdp=pg.context.new_cdp_session(pg)
        pr=prio(pg)
        ok(pr['v']=='watch' and pr['t']=='普', f'{tag} 起始是普 {pr}')
        pos=pg.evaluate("""()=>{
          const bs=[...document.querySelectorAll('.note-prio button')];
          return bs.map(b=>({t:b.textContent.trim(),x:b.getBoundingClientRect().x,v:b.dataset.v}));
        }""")
        xs=[p['x'] for p in pos]
        ok([p['t'] for p in pos]==['交貨','普','美'] and xs==sorted(xs), f'{tag} 位置左到右 交貨、普、美 {pos}')
        ok(pos[0]['v']=='skip' and pos[1]['v']=='watch' and pos[2]['v']=='must', f'{tag} 顏色功能跟按鈕走 {pos}')
        kp=keypad_pt(pg)
        mid=[(kp['x'], kp['y'])]
        # v153：往上往美、往下往交貨
        swipe(cdp,mid,0,-120); pg.wait_for_timeout(300)
        pr=prio(pg)
        ok(pr['v']=='must' and pr['t']=='美', f'{tag} 鍵盤往上 → 美 {pr}')
        swipe(cdp,mid,0,-120); pg.wait_for_timeout(250)
        pr=prio(pg)
        ok(pr['v']=='must', f'{tag} 美再往上停住 {pr}')
        swipe(cdp,mid,0,120); pg.wait_for_timeout(300)
        pr=prio(pg)
        ok(pr['v']=='watch' and pr['t']=='普', f'{tag} 往下 → 普 {pr}')
        swipe(cdp,mid,0,120); pg.wait_for_timeout(300)
        pr=prio(pg)
        ok(pr['v']=='skip' and pr['t']=='交貨', f'{tag} 再往下 → 交貨 {pr}')
        swipe(cdp,mid,0,120); pg.wait_for_timeout(250)
        pr=prio(pg)
        ok(pr['v']=='skip', f'{tag} 交貨再往下停住 {pr}')
        # 位移不足
        swipe(cdp,mid,0,-30); pg.wait_for_timeout(200)
        ok(prio(pg)['v']=='skip', f'{tag} 上下 30px 不切')
        # 水平為主不切
        swipe(cdp,mid,140,40); pg.wait_for_timeout(200)
        ok(prio(pg)['v']=='skip', f'{tag} 水平滑不切美普交貨')
        # 按鈕仍可點
        pg.locator('.note-prio button[data-v="watch"]').tap(); pg.wait_for_timeout(200)
        ok(prio(pg)['v']=='watch', f'{tag} 三顆按鈕照樣能點')
        # 點按鍵沒滑動＝輸入
        pg.evaluate("clearDraft(); state.autoSave4=false; render();"); pg.wait_for_timeout(80)
        pg.locator('.keypad .key[data-v="5"]').tap(); pg.wait_for_timeout(200)
        ok(pg.evaluate('draftNum')=='0005' and prio(pg)['v']=='watch',
           f'{tag} 點 5 有輸入、不切（draft={pg.evaluate("draftNum")} prio={prio(pg)}）')
        # 從按鍵上滑動＝切換且不算按鍵
        pg.evaluate("clearDraft(); render();"); pg.wait_for_timeout(80)
        box=pg.evaluate("""()=>{
          const b=document.querySelector('.keypad .key[data-v="8"]');
          const r=b.getBoundingClientRect();
          return {x:r.left+r.width/2, y:r.top+r.height/2};
        }""")
        d0=pg.evaluate('draftNum')
        swipe(cdp,[(box['x'],box['y'])],0,-130); pg.wait_for_timeout(350)
        pr=prio(pg); d1=pg.evaluate('draftNum')
        ok(pr['v']=='must' and (not d1 or d1==d0),
           f'{tag} 從 8 鍵往上滑：切到美且不輸入 8（draft={d1} prio={pr}）')
        # 品項列表單指捲動不切
        pg.evaluate("setDraftPriority('watch');"); pg.wait_for_timeout(80)
        info=pg.evaluate("""()=>{
          const list=document.querySelector('.note-screen .item-pick, .note-screen .item-pick-wrap .item-pick');
          if(!list) return {ok:false};
          const r=list.getBoundingClientRect();
          return {ok:true, x:r.left+r.width/2, y:r.top+Math.min(80,r.height/2), st:list.scrollTop, sh:list.scrollHeight, h:list.clientHeight};
        }""")
        ok(info.get('ok'), f'{tag} 找到品項列表')
        if info.get('ok'):
            swipe(cdp,[(info['x'],info['y'])],0,-200); pg.wait_for_timeout(350)
            st1=pg.evaluate("""()=>{
              const list=document.querySelector('.note-screen .item-pick, .note-screen .item-pick-wrap .item-pick');
              return list?list.scrollTop:null;
            }""")
            ok(prio(pg)['v']=='watch', f'{tag} 列表上滑不切美普交貨（{prio(pg)}）')
            if info.get('sh',0)>info.get('h',0)+20:
                ok(st1 is not None and st1>info['st']+8, f'{tag} 列表仍可單指捲動（{info["st"]}→{st1}）')
            else:
                ok(True, f'{tag} 列表高度不足捲動（略過捲動量）')
        # 兩指左右仍換場次（在鍵盤上兩指也不要改到優先順序過頭——場次要變、優先順序可保持）
        pg.evaluate("setDraftPriority('watch'); state.currentHalf='fruit'; render();"); pg.wait_for_timeout(150)
        vw=pg.evaluate('innerWidth')
        two=[(kp['x']-30,kp['y']),(kp['x']+30,kp['y'])]
        # keypad might have moved after render; refresh
        kp=keypad_pt(pg)
        two=[(kp['x']-30,kp['y']),(kp['x']+30,kp['y'])]
        swipe(cdp,two,120,0); pg.wait_for_timeout(350)
        half=pg.evaluate('state.currentHalf')
        ok(half=='morning' and prio(pg)['v']=='watch', f'{tag} 鍵盤上兩指向右仍換上半場、不切美普（half={half} prio={prio(pg)}）')
        # 兩指上下在上半場仍換區
        r0=pg.evaluate('lotRegion()')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        r1=pg.evaluate('lotRegion()')
        ok(half==pg.evaluate('state.currentHalf') and r1!=r0 and r1=='1',
           f'{tag} 兩指往上仍換區（{r0}→{r1}）且場次不變')
        ok(prio(pg)['v']=='watch', f'{tag} 兩指換區不改美普交貨')
        # 號碼列上單指也可切
        pg.evaluate("setDraftPriority('watch');"); pg.wait_for_timeout(80)
        nh=pg.evaluate("""()=>{
          const n=document.querySelector('.note-screen .note-head .num');
          const r=n.getBoundingClientRect();
          return {x:r.left+r.width/2,y:r.top+r.height/2};
        }""")
        swipe(cdp,[(nh['x'],nh['y'])],0,-120); pg.wait_for_timeout(300)
        ok(prio(pg)['v']=='must', f'{tag} 號碼列往上也可切到美 {prio(pg)}')
        ok(not overflow(pg), f'{tag} 不溢出')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v152/prio-{tag}.png')
        pg.context.close()
    b.close()
print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
