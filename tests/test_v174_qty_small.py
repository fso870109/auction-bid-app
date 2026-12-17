# v174 (Frank 12/17 「起跳就是從4開始但兩件跟三件的話我就沒辦法標示了」): v173 made the swipe-up 件數 start at ×4
# (top lot even ×9), so ×2 and ×3 could not be picked. Now the swipe starts at ×2 again and the first counts
# keep 24 px per step (×2 from 24 px, ×3 from 48, ×4 from 72, ×5 from 96), then the remaining room up to the
# top spreads the rest so the top lot still reaches ×30. Checked on the top lot, a middle lot and the lowest
# visible lot: Android 412x915 (Chromium, CDP touch) and iPhone 390x844 (WebKit, real TouchEvents).
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk, JS as WKJS
from qty_model_v174 import qty_v174
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)
def mk_state():
    st = base_state('morning', tab='live')
    now = int(time.time() * 1000)
    lots = []
    for i in range(12):
        lots.append({'id': 'L%02d' % i, 'day': st['day'], 'half': 'morning', 'machineId': 'm1', 'number': 1100 + i * 3, 'note': '', 'item': '大白菜',
                     'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + i})
    lots.append({'id': 'R00', 'day': st['day'], 'half': 'morning', 'machineId': 'm2', 'number': 3012, 'note': '', 'item': '包裝娃娃菜',
                 'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + 100})
    st['lots'] = lots
    return st
cell = lambda i: '.lot-cell[data-id="%s"]' % i
def center(pg, sel, frac):
    pg.evaluate("([s,f])=>{const e=document.querySelector(s); const l=e.closest('.live-col-list'); if(l){const r=e.getBoundingClientRect(), lr=l.getBoundingClientRect(); l.scrollTop += (r.top+r.height/2) - (lr.top + lr.height*f);}}", [sel, frac]); pg.wait_for_timeout(150)
    bb = pg.locator(sel).first.bounding_box()
    return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
class Chromium:
    kind = 'android412'
    def __init__(s, pg, ctx): s.pg, s.ctx = pg, ctx
    def t(s, typ, x=0, y=0):
        pts = [] if typ in ('end', 'cancel') else [{'x': x, 'y': y, 'id': 1}]
        s.pg._cdp.send('Input.dispatchTouchEvent', {'type': {'start': 'touchStart', 'move': 'touchMove', 'end': 'touchEnd', 'cancel': 'touchCancel'}[typ], 'touchPoints': pts})
class Webkit:
    kind = 'iphone390-webkit'
    def __init__(s, pg): s.pg = pg
    def t(s, typ, x=0, y=0):
        s.pg.evaluate("([t,x,y])=>__tdisp(t,x,y)", [{'start': 'touchstart', 'move': 'touchmove', 'end': 'touchend', 'cancel': 'touchcancel'}[typ], x, y])
def badge(d): return d.pg.evaluate("()=>{const e=document.getElementById('qty-swipe-badge'); return e ? e.textContent : null}")
def lot(d, i): return d.pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, !!l.secondMarket, l.qty]}", i)
def reset(d):
    d.pg.evaluate("()=>{ state.lots.forEach(l=>{l.status='pending'; l.qty=1; l.secondMarket=false;}); modal=null; if (typeof dismissActionToast==='function') dismissActionToast(); render(); }"); d.pg.wait_for_timeout(250)
def sweep(d, i, frac, step=0.5):
    """hold lot i and slide straight up to the top edge; return start y and {count: first upward px seen}"""
    reset(d)
    x, y = center(d.pg, cell(i), frac)
    d.t('start', x, y); d.pg.wait_for_timeout(450)
    first = {}
    up = 20.0
    while y - up >= 0:
        d.t('move', x, y - up); d.pg.wait_for_timeout(8)
        b = badge(d)
        if b:
            n = int(b[1:])
            if n not in first: first[n] = up
        up += step
    d.t('move', x, 0); d.pg.wait_for_timeout(60)
    b0 = badge(d)
    if b0 and int(b0[1:]) not in first: first[int(b0[1:])] = y
    return x, y, first
def lowest_visible(d):
    h = d.pg.evaluate('innerHeight')
    ids = d.pg.evaluate("()=>[...document.querySelectorAll('.live-col[data-id=\"m1\"] .lot-cell')].map(c=>c.dataset.id)")
    best = None
    for i in ids:
        bb = d.pg.locator(cell(i)).first.bounding_box()
        if bb and bb['y'] + bb['height'] <= h - 4: best = i
    return best
def check_lot(d, T, label, i, frac):
    x, y, first = sweep(d, i, frac)
    seen = sorted(first)
    start_n = min([n for n in seen if first[n] >= 40] or [0])
    top_n = max(seen or [0])
    missing = [n for n in range(2, 31) if n not in first]
    ok(T + f'{label} (start y {y:.0f}): the swipe starts at ×2', start_n == 2, [start_n, first])
    ok(T + f'{label}: ×2 is reachable', 2 in first, first)
    ok(T + f'{label}: ×3 is reachable', 3 in first, first)
    ok(T + f'{label}: every count ×2..×30 is reachable', not missing, missing)
    ok(T + f'{label}: reaches ×30 at the top edge', top_n == 30, top_n)
    # early counts measured from the 40 px threshold, 24 px each
    w2 = first.get(3, y) - max(first.get(2, 0), 40)
    ok(T + f'{label}: ×2 window is at least 20 px (actual {w2:.1f} px)', 2 in first and w2 >= 20, w2)
    for n, at in ((3, 64), (4, 88)):
        ok(T + f'{label}: ×{n} starts at ~{at} px up (24 px per early count from 40)', n in first and abs(first[n] - at) <= 1.0, first.get(n))
    if label != 'top lot':
        ok(T + f'{label}: ×5 starts at ~112 and ×6 at ~136 px up', 5 in first and abs(first[5] - 112) <= 1.0 and 6 in first and abs(first[6] - 136) <= 1.0, [first.get(5), first.get(6)])
    else:
        ok(T + f'{label}: top lot keeps ×2..×4 at ~24 px (×5 from ~112) or at least ×2 and ×3', 5 in first and (abs(first[5] - 112) <= 1.0 or abs(first[4] - 88) <= 1.0), [first.get(4), first.get(5)])
    mism = [n for n in seen if qty_v174(y, first[n]) > n and first[n] < y]
    print('   %s%s start y %.0f: ×2 visible from %s; windows ×2 %.1f..%.1f px, ×3 %.1f..%.1f, ×4 %.1f..%.1f, ×5 %.1f..%.1f; ×30 from %.1f px; max ×%d' % (
        T, label, y, first.get(2, 0), max(first.get(2, 0), 40), first.get(3, 0), first.get(3, 0), first.get(4, 0), first.get(4, 0), first.get(5, 0), first.get(5, 0), first.get(6, 0), first.get(30, -1), top_n), flush=True)
    # release on ×2 and on ×3 really records them
    for n in (2, 3):
        reset(d)
        x, y = center(d.pg, cell(i), frac)
        up = (max(first[n], 40) + first[n + 1]) / 2
        d.t('start', x, y); d.pg.wait_for_timeout(450)
        for k in range(1, 7): d.t('move', x, y - up * k / 6); d.pg.wait_for_timeout(20)
        b = badge(d)
        d.t('end', x, y - up); d.pg.wait_for_timeout(450)
        ok(T + f'{label}: slide up {up:.0f} px and release → 已標到 ×{n}', b == '×%d' % n and lot(d, i) == ['won', False, n], [b, lot(d, i)])
    return y
def run(d, T):
    pg = d.pg
    ver = pg.evaluate('APP_VERSION')
    ok(T + 'version >= v174', int(ver[1:]) >= 174, ver)
    low = lowest_visible(d)
    check_lot(d, T, 'top lot', 'L00', 0.05)
    check_lot(d, T, 'middle lot', 'L03', 0.5)
    check_lot(d, T, 'lowest lot', low, 0.95)
    # top lot: finger past the top edge, and touch cancelled at the top edge, keep ×30
    reset(d)
    x, y = center(pg, cell('L00'), 0.05)
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 13): d.t('move', x, y + (-30 - y) * k / 12); pg.wait_for_timeout(20)
    bp = badge(d)
    d.t('end', x, -30); pg.wait_for_timeout(450)
    ok(T + 'top lot: finger past the top edge keeps ×30', bp == '×30' and lot(d, 'L00') == ['won', False, 30], [bp, lot(d, 'L00')])
    reset(d)
    x, y = center(pg, cell('L00'), 0.05)
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 13): d.t('move', x, y + (3 - y) * k / 12); pg.wait_for_timeout(20)
    d.t('cancel'); pg.wait_for_timeout(450)
    ok(T + 'top lot: touch cancelled at the top edge still records ×30', lot(d, 'L00') == ['won', False, 30], lot(d, 'L00'))
    # slide down still 流標; up only 25 px still nothing
    reset(d)
    x, y = center(pg, cell('L00'), 0.05)
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 7): d.t('move', x, y + 70 * k / 6); pg.wait_for_timeout(20)
    d.t('end', x, y + 70); pg.wait_for_timeout(450)
    ok(T + 'top lot hold + slide down still marks 流標', lot(d, 'L00')[0] == 'flow', lot(d, 'L00'))
    reset(d)
    x, y = center(pg, cell('L03'), 0.5)
    d.t('start', x, y); pg.wait_for_timeout(450)
    for k in range(1, 5): d.t('move', x, y - 25 * k / 4); pg.wait_for_timeout(20)
    d.t('end', x, y - 25); pg.wait_for_timeout(450)
    ok(T + 'up only 25 px still changes nothing (40 px threshold)', lot(d, 'L03') == ['pending', False, 1], lot(d, 'L03'))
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
    run(Chromium(pg, ctx), 'android412: ')
    b.close()
    wb = p.webkit.launch()
    pg = open_wk(wb, p, mk_state())
    run(Webkit(pg), 'iphone390-webkit: ')
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
