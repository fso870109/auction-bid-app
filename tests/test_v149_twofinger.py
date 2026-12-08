import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes')
from h import base_state, open_page, browser
from playwright.sync_api import sync_playwright
URL="http://127.0.0.1:8816/"
R=[]
def ok(c,m):
    R.append(c); print(('PASS ' if c else 'FAIL ')+m)
def cur(pg): return pg.evaluate("state.currentHalf")
def touch(cdp,typ,pts): cdp.send('Input.dispatchTouchEvent',{'type':typ,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
def swipe(cdp,pts0,dx,dy=0,steps=6):
    touch(cdp,'touchStart',pts0)
    for s in range(1,steps+1):
        touch(cdp,'touchMove',[(x+dx*s/steps,y+dy*s/steps) for x,y in pts0])
    touch(cdp,'touchEnd',[])
with sync_playwright() as p:
    b=browser(p)
    for w in (360,412):
        pg=open_page(b,w,1.0,base_state('fruit'),url=URL)
        cdp=pg.context.new_cdp_session(pg)
        vw=pg.evaluate("innerWidth"); y=300
        two=[(vw/2-40,y),(vw/2+40,y)]
        ok(cur(pg)=='fruit',f'{w} 起始 水果')
        swipe(cdp,two,120); pg.wait_for_timeout(300); ok(cur(pg)=='morning',f'{w} 兩指往右 → 上半場')
        swipe(cdp,two,120); pg.wait_for_timeout(300); ok(cur(pg)=='afternoon',f'{w} 兩指再往右 → 下半場')
        swipe(cdp,two,120); pg.wait_for_timeout(300); ok(cur(pg)=='afternoon',f'{w} 下半場再往右不動')
        swipe(cdp,two,-120); pg.wait_for_timeout(300); ok(cur(pg)=='morning',f'{w} 兩指往左 → 上半場')
        swipe(cdp,two,30); pg.wait_for_timeout(300); ok(cur(pg)=='morning',f'{w} 位移 30px 不切')
        swipe(cdp,two,70,140); pg.wait_for_timeout(300); ok(cur(pg)=='morning',f'{w} 直向為主不切')
        swipe(cdp,[(vw/2,y)],-150); pg.wait_for_timeout(300); ok(cur(pg)=='morning',f'{w} 單指左滑不切')
        sy0=pg.evaluate("scrollY"); swipe(cdp,[(vw/2,500)],0,-200); pg.wait_for_timeout(400)
        ok(cur(pg)=='morning',f'{w} 單指直向捲動不切')
        pg.evaluate("window.scrollTo(0,0)")
        pg.locator('.half-switch button[data-v="fruit"]').tap(); pg.wait_for_timeout(300); ok(cur(pg)=='fruit',f'{w} 三顆按鈕照樣能點')
        ok(pg.evaluate("Math.abs(visualViewport.scale-1)<0.01"),f'{w} 沒被縮放')
        ov=pg.evaluate("""()=>{const vw=document.documentElement.clientWidth;const o=[];if(document.documentElement.scrollWidth>vw+1)o.push('page');document.querySelectorAll('.header *').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.right>vw+1)o.push(e.className)});return o}""")
        ok(not ov,f'{w} 不溢出 {ov}')
        pg.screenshot(path=f'/workspace/auction-bid-app-notes/shots-v149/twofinger-{w}.png')
        pg.context.close()
    # 390 寬
    pg=open_page(b,412,412/390,base_state('morning'),url=URL)
    ov=pg.evaluate("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"); ok(ov,'390 不溢出')
    pg.context.close(); b.close()
print(f"{sum(R)}/{len(R)} passed"); sys.exit(0 if all(R) else 1)
