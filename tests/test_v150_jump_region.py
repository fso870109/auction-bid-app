import sys, json, datetime
sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL='http://127.0.0.1:8816/'
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def cur(pg): return pg.evaluate('state.currentHalf')
def region(pg): return pg.evaluate('lotRegion()')
def touch(cdp,typ,pts): cdp.send('Input.dispatchTouchEvent',{'type':typ,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
def swipe(cdp,pts0,dx,dy=0,steps=6):
    touch(cdp,'touchStart',pts0)
    for s in range(1,steps+1):
        touch(cdp,'touchMove',[(x+dx*s/steps,y+dy*s/steps) for x,y in pts0])
    touch(cdp,'touchEnd',[])

def make_lots(day, n0=1010, n1=1064):
    return [{
        'id': f'L{n}', 'day': day, 'half': 'morning', 'machineId': 'm1',
        'number': n, 'status': 'pending', 'item': '高麗菜', 'priority': 'watch',
        'qty': 1, 'createdAt': n
    } for n in range(n0, n1+1)]

def cell_pos(pg, lid='L1040'):
    return pg.evaluate('''lid=>{
      const list=document.querySelector('.live-col-list[data-id="m1"]')||document.querySelector('.live-col-list');
      const cell=list && list.querySelector('.lot-cell[data-id="'+lid+'"]');
      if(!list||!cell) return {ok:false, list:!!list, cell:!!cell};
      return {ok:true, y:cell.getBoundingClientRect().top, st:list.scrollTop, h:list.clientHeight, sh:list.scrollHeight, id:lid};
    }''', lid)

def scroll_cell(pg, lid='L1040', frac=0.4):
    return pg.evaluate('''([lid,frac])=>{
      const list=document.querySelector('.live-col-list[data-id="m1"]')||document.querySelector('.live-col-list');
      const cell=list && list.querySelector('.lot-cell[data-id="'+lid+'"]');
      if(!list||!cell) return {ok:false};
      const box=list.getBoundingClientRect();
      const t=cell.getBoundingClientRect().top;
      list.scrollTop += (t - (box.top + list.clientHeight*frac));
      const r=cell.getBoundingClientRect();
      return {ok:true, y:r.top, st:list.scrollTop, h:list.clientHeight, sh:list.scrollHeight};
    }''', [lid, frac])

def overflow(pg):
    return pg.evaluate('''()=>{
      const vw=document.documentElement.clientWidth;
      if(document.documentElement.scrollWidth>vw+1) return ['page'];
      return [];
    }''')

with sync_playwright() as p:
    b=browser(p)

    # ----- 雙指上下換區 -----
    for w in (360, 412):
        st=base_state('morning')
        pg=open_page(b,w,1.0,st,url=URL)
        cdp=pg.context.new_cdp_session(pg)
        vw=pg.evaluate('innerWidth'); y=320
        two=[(vw/2-40,y),(vw/2+40,y)]
        ok(cur(pg)=='morning' and region(pg)=='', f'{w} 起始 上半場、未選區')
        choices=pg.evaluate('regionChoices().map(c=>c.d)')
        ok(choices==['1','3'], f'{w} 上半場區序 1、3  {choices}')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='1' and cur(pg)=='morning', f'{w} 兩指往上 → 1區（現 {region(pg)}）')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='3' and cur(pg)=='morning', f'{w} 再往上 → 3區（現 {region(pg)}）')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='3' and cur(pg)=='morning', f'{w} 到尾再往上停住')
        swipe(cdp,two,0,120); pg.wait_for_timeout(350)
        ok(region(pg)=='1', f'{w} 兩指往下 → 1區')
        swipe(cdp,two,0,120); pg.wait_for_timeout(350)
        ok(region(pg)=='1', f'{w} 到頭再往下停住')
        swipe(cdp,two,0,-30); pg.wait_for_timeout(300)
        ok(region(pg)=='1', f'{w} 上下位移 30px 不換區')
        swipe(cdp,[(vw/2,y)],0,-160); pg.wait_for_timeout(300)
        ok(region(pg)=='1' and cur(pg)=='morning', f'{w} 單指上滑不換區')
        # 斜向：水平為主，應換場次、不換區
        r0=region(pg)
        swipe(cdp,two,140,40); pg.wait_for_timeout(350)
        ok(cur(pg)=='afternoon' and region(pg)=='', f'{w} 兩指右滑換下半場、區獨立（現 {cur(pg)} {region(pg)}）')
        ok(r0=='1', f'{w} 換場次前上半場仍是 1 區的紀錄')
        achoice=pg.evaluate('regionChoices().map(c=>c.d)')
        ok(achoice==['2','5','6'], f'{w} 下半場區序 2、5、6  {achoice}')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='2' and cur(pg)=='afternoon', f'{w} 下半場往上 → 2區')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='5', f'{w} 下半場再往上 → 5區')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(350)
        ok(region(pg)=='6', f'{w} 下半場再往上 → 6區')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(300)
        ok(region(pg)=='6', f'{w} 下半場到尾停住')
        # 直向為主不換場次
        swipe(cdp,two,40,-140); pg.wait_for_timeout(350)
        ok(cur(pg)=='afternoon' and region(pg)=='6', f'{w} 下半場已到尾、直向為主不換場次')
        # 水果不換區
        pg.locator('.half-switch button[data-v="fruit"]').tap(); pg.wait_for_timeout(300)
        ok(cur(pg)=='fruit' and region(pg)=='0', f'{w} 切到水果（第一碼固定 0）')
        swipe(cdp,two,0,-120); pg.wait_for_timeout(300)
        ok(cur(pg)=='fruit' and region(pg)=='0', f'{w} 水果兩指上下不換區、不換場次')
        swipe(cdp,two,0,120); pg.wait_for_timeout(300)
        ok(cur(pg)=='fruit' and region(pg)=='0', f'{w} 水果兩指向下也不動')
        ok(pg.evaluate('Math.abs(visualViewport.scale-1)<0.01'), f'{w} 沒被縮放')
        ov=overflow(pg); ok(not ov, f'{w} 換區後不溢出 {ov}')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v150/region-{w}.png')
        pg.context.close()

    # ----- 點品項／改狀態不跳走 -----
    for w, tag, cur_n in ((360,'wait',None), (412,'run',1020), (412,'render',1020)):
        st=base_state('morning', tab='live', autoAdvance=False)
        st['currentNumbers']={'morning':{'m1':cur_n}}
        st['lots']=make_lots(st['day'])
        fs=1.0 if w==360 else 412/390
        # 412 + fs=412/390 is the 390-logical width trick used in v149
        pg=open_page(b,w if w==360 else 412, fs if w!=360 else 1.0, st, url=URL)
        lid='L1040'
        # wait for live list
        pg.wait_for_selector('.live-col-list .lot-cell', timeout=8000)
        ncells=pg.evaluate('document.querySelectorAll(".live-col-list .lot-cell").length')
        ok(ncells>=20, f'{tag}/{w} 現場列表有品項 {ncells}')
        pos0=scroll_cell(pg, lid, 0.45)
        ok(pos0.get('ok') and pos0.get('sh',0)>pos0.get('h',0)+40, f'{tag}/{w} 列表可捲（{pos0}）')
        y0=pos0.get('y')
        pg.wait_for_timeout(80)
        if tag=='render':
            pg.evaluate('render()'); pg.wait_for_timeout(250)
            pos1=cell_pos(pg, lid)
            ok(pos1.get('ok') and abs(pos1['y']-y0)<=3, f'{tag}/{w} 純重繪 Y 不變（{y0:.1f}→{pos1.get("y")}）')
        else:
            # 點這筆改狀態
            btn=pg.locator(f'[data-act="cycle-lot"][data-id="{lid}"]')
            ok(btn.count()>0, f'{tag}/{w} 找到 cycle-lot 按鈕')
            btn.tap(); pg.wait_for_timeout(400)
            pos1=cell_pos(pg, lid)
            stt=pg.evaluate(f'(state.lots.find(l=>l.id==="{lid}")||{{}}).status')
            cur_after=pg.evaluate('(state.currentNumbers.morning||{}).m1')
            dy=None if not pos1.get('ok') else abs(pos1['y']-y0)
            ok(pos1.get('ok') and dy is not None and dy<=4, f'{tag}/{w} 點狀態後品項 Y 幾乎不變（{y0}→{pos1.get("y")} Δ{dy} 現在={cur_after} 狀態={stt}）')
            ok(stt=='won', f'{tag}/{w} 狀態有改成已標到（{stt}）')
            if tag=='wait':
                ok(True, f'{tag}/{w} 現在號={cur_after}（與跳動無關，只紀錄）')
        ov=overflow(pg); ok(not ov, f'{tag}/{w} 不溢出 {ov}')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v150/jump-{tag}-{w}.png')
        pg.context.close()

    # 390 寬不溢出（抄號頁）
    pg=open_page(b,412,412/390,base_state('morning'),url=URL)
    ov=overflow(pg); ok(not ov, f'390 抄號不溢出 {ov}')
    pg.context.close(); b.close()

print(f'{sum(R)}/{len(R)} passed'); sys.exit(0 if all(R) else 1)
