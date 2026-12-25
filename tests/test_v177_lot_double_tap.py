# v177 (Frank 12/25 「拍賣中，買到東西的貨號按鈕第一次初始切換狀態的時候改成雙擊才能切換」): in 拍賣中 a lot that is
# still 未拍 (pending) switches to 已標到 only on a double tap (same lot, within 450 ms). Single taps, slow taps,
# taps on two different lots, and a tap after scrolling do nothing. Marked lots keep single-tap cycling.
# Hold + swipe up (件數) / down (流標) still work on the first try. Android 412x915 Chromium + iPhone WebKit.
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)
def mk_state():
    st = base_state('morning', tab='live')
    now = int(time.time() * 1000)
    lots = []
    for i in range(16):
        lots.append({'id': 'L%02d' % i, 'day': st['day'], 'half': 'morning', 'machineId': 'm1', 'number': 1100 + i * 3, 'note': '', 'item': '大白菜',
                     'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + i})
    st['lots'] = lots
    return st
cell = lambda i: '.lot-cell[data-id="%s"]' % i
def status(pg, i): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return l.status}", i)
def lotq(pg, i): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, !!l.secondMarket, l.qty]}", i)
def reset(pg):
    pg.evaluate("()=>{ state.lots.forEach(l=>{l.status='pending'; l.qty=1; l.secondMarket=false;}); modal=null; if (typeof dismissActionToast==='function') dismissActionToast(); render(); }")
    pg.wait_for_timeout(600)  # let any earlier pending first tap expire / settle
def pos(pg, i):
    bb = pg.locator(cell(i)).first.bounding_box()
    # tap on the number area, away from the prio strip on the left and badges on the right
    return bb['x'] + bb['width'] * 0.45, bb['y'] + bb['height'] * 0.35
def tap(pg, i):
    x, y = pos(pg, i)
    pg.touchscreen.tap(x, y)
def dbl(pg, i, gap=80):
    tap(pg, i); pg.wait_for_timeout(gap); tap(pg, i); pg.wait_for_timeout(250)
class Chromium:
    kind = 'android412'
    def __init__(s, pg): s.pg = pg
    def t(s, typ, x=0, y=0):
        pts = [] if typ in ('end', 'cancel') else [{'x': x, 'y': y, 'id': 1}]
        s.pg._cdp.send('Input.dispatchTouchEvent', {'type': {'start': 'touchStart', 'move': 'touchMove', 'end': 'touchEnd', 'cancel': 'touchCancel'}[typ], 'touchPoints': pts})
class Webkit:
    kind = 'iphone390-webkit'
    def __init__(s, pg): s.pg = pg
    def t(s, typ, x=0, y=0):
        s.pg.evaluate("([t,x,y])=>__tdisp(t,x,y)", [{'start': 'touchstart', 'move': 'touchmove', 'end': 'touchend', 'cancel': 'touchcancel'}[typ], x, y])
def run(d, T):
    pg = d.pg
    ver = pg.evaluate('APP_VERSION')
    ok(T + 'version >= v177', int(ver[1:]) >= 177, ver)
    ok(T + '全體進度 off', pg.evaluate('()=>state.globalProgress') is False)
    pg.evaluate("()=>{window.__clicks=[]; document.addEventListener('click', e=>{window.__clicks.push(Math.round(performance.now()))}, true)}")
    # 1 single tap
    reset(pg); tap(pg, 'L02'); pg.wait_for_timeout(700)
    ok(T + 'single tap on unmarked lot stays 未拍', status(pg, 'L02') == 'pending', status(pg, 'L02'))
    # 2 slow taps
    reset(pg); tap(pg, 'L02'); pg.wait_for_timeout(600); tap(pg, 'L02'); pg.wait_for_timeout(300)
    ok(T + 'two slow taps (>500 ms apart) stay 未拍', status(pg, 'L02') == 'pending', status(pg, 'L02'))
    # 3 different lots
    reset(pg); tap(pg, 'L02'); pg.wait_for_timeout(60); tap(pg, 'L03'); pg.wait_for_timeout(300)
    ok(T + 'tap lot A then quickly lot B: neither 已標到', status(pg, 'L02') == 'pending' and status(pg, 'L03') == 'pending', [status(pg, 'L02'), status(pg, 'L03')])
    # 4 tap, scroll, tap again
    reset(pg); tap(pg, 'L02')
    pg.evaluate("()=>{const l=document.querySelector('.lot-cell[data-id=\"L02\"]').closest('.live-col-list'); l.scrollTop += 30;}")
    pg.wait_for_timeout(60); tap(pg, 'L02'); pg.wait_for_timeout(300)
    ok(T + 'tap, scroll, tap again within 400 ms stays 未拍', status(pg, 'L02') == 'pending', status(pg, 'L02'))
    pg.evaluate("()=>{const l=document.querySelector('.lot-cell[data-id=\"L02\"]').closest('.live-col-list'); l.scrollTop = 0;}"); pg.wait_for_timeout(200)
    # 4b tap, finger slides (scroll gesture) on the lot, tap again
    reset(pg); tap(pg, 'L04')
    x, y = pos(pg, 'L04')
    d.t('start', x, y); pg.wait_for_timeout(30)
    for k in range(1, 6): d.t('move', x, y - 12 * k); pg.wait_for_timeout(16)
    d.t('end', x, y - 60); pg.wait_for_timeout(40)
    tap(pg, 'L04'); pg.wait_for_timeout(300)
    ok(T + 'tap, finger slide on lot, tap again stays 未拍', status(pg, 'L04') == 'pending', status(pg, 'L04'))
    # 5 double tap
    reset(pg)
    pg.evaluate("()=>{window.__clicks=[]}")
    dbl(pg, 'L02')
    cl = pg.evaluate("()=>window.__clicks")
    ok(T + 'double tap on unmarked lot → 已標到 (click gap %s ms)' % ([b - a for a, b in zip(cl, cl[1:])]), status(pg, 'L02') == 'won', [status(pg, 'L02'), cl])
    # 6 once lit, single taps cycle as before: won → lost → moved → pending
    tap(pg, 'L02'); pg.wait_for_timeout(600)
    ok(T + 'lit lot: single tap → 沒標到', status(pg, 'L02') == 'lost', status(pg, 'L02'))
    tap(pg, 'L02'); pg.wait_for_timeout(600)
    ok(T + 'lost lot: single tap → 已搬貨', status(pg, 'L02') == 'moved', status(pg, 'L02'))
    tap(pg, 'L02'); pg.wait_for_timeout(600)
    ok(T + 'moved lot: single tap → 改回未拍', status(pg, 'L02') == 'pending', status(pg, 'L02'))
    # 7 back to initial: single tap does not light, double tap does
    tap(pg, 'L02'); pg.wait_for_timeout(700)
    ok(T + 'back to 未拍: single tap does not light', status(pg, 'L02') == 'pending', status(pg, 'L02'))
    dbl(pg, 'L02')
    ok(T + 'back to 未拍: double tap lights → 已標到', status(pg, 'L02') == 'won', status(pg, 'L02'))
    # 7b 流標 → single tap cancels to 未拍 (unchanged), then needs double tap
    reset(pg)
    pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L05'); l.status='flow'; l.secondMarket=true; render();}"); pg.wait_for_timeout(300)
    tap(pg, 'L05'); pg.wait_for_timeout(700)
    ok(T + '流標 lot: single tap → 已取消流標 (未拍)', status(pg, 'L05') == 'pending', status(pg, 'L05'))
    tap(pg, 'L05'); pg.wait_for_timeout(700)
    ok(T + 'after 取消流標: single tap does not light', status(pg, 'L05') == 'pending', status(pg, 'L05'))
    # 8 hold + swipe up ×2 / ×3 on unmarked lot, first try
    for n, up in ((2, 52), (3, 76)):
        reset(pg)
        x, y = pos(pg, 'L06')
        d.t('start', x, y); pg.wait_for_timeout(450)
        for k in range(1, 7): d.t('move', x, y - up * k / 6); pg.wait_for_timeout(20)
        d.t('end', x, y - up); pg.wait_for_timeout(600)
        ok(T + 'hold + swipe up on unmarked lot → 已標到 ×%d first try' % n, lotq(pg, 'L06') == ['won', False, n], lotq(pg, 'L06'))
    # 8b hold + swipe down → 流標
    reset(pg)
    x, y = pos(pg, 'L03')
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 7): d.t('move', x, y + 70 * k / 6); pg.wait_for_timeout(20)
    d.t('end', x, y + 70); pg.wait_for_timeout(600)
    ok(T + 'hold + swipe down on unmarked lot → 流標 first try', lotq(pg, 'L03')[0] == 'flow', lotq(pg, 'L03'))
    # 8c single tap then hold + swipe up shortly after still works
    reset(pg); tap(pg, 'L07'); pg.wait_for_timeout(80)
    x, y = pos(pg, 'L07')
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 7): d.t('move', x, y - 52 * k / 6); pg.wait_for_timeout(20)
    d.t('end', x, y - 52); pg.wait_for_timeout(600)
    ok(T + 'tap then hold + swipe up → 已標到 ×2', lotq(pg, 'L07') == ['won', False, 2], lotq(pg, 'L07'))
    # 9 double-tap zoom prevention
    ta = pg.evaluate("()=>{const c=document.querySelector('.lot-cell'); return [getComputedStyle(c).touchAction, getComputedStyle(c.querySelector('.cell-num')||c).touchAction]}")
    vp = pg.evaluate("()=>document.querySelector('meta[name=viewport]').content")
    ok(T + 'lot button touch-action blocks double-tap zoom (%s)' % ta, ta[0] in ('manipulation', 'pan-y', 'none', 'pan-x') and ta[1] in ('manipulation', 'pan-y', 'none', 'pan-x', 'auto'), ta)
    reset(pg); dbl(pg, 'L01', 60); pg.wait_for_timeout(400)
    sc = pg.evaluate("()=>[window.visualViewport ? visualViewport.scale : 1, status0()]".replace('status0()', "state.lots.find(x=>x.id==='L01').status"))
    ok(T + 'double tap does not zoom (visualViewport.scale %s) and lights' % sc[0], abs(sc[0] - 1) < 0.01 and sc[1] == 'won', sc)
    ok(T + 'viewport meta: ' + vp, True)
    ok(T + 'no page errors', not pg.errs, pg.errs)
with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg._cdp = ctx.new_cdp_session(pg)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(300)
    run(Chromium(pg), 'android412: ')
    b.close()
    wb = p.webkit.launch()
    pg = open_wk(wb, p, mk_state())
    run(Webkit(pg), 'iphone390-webkit: ')
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
