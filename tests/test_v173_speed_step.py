# v173: (1) Frank 12/16 「按住加減號的時候跳的不是0.5是1」: holding ＋ / − under 現在 changes the speed by 1
# (was 0.5). Stored x.5 speeds land on whole numbers on the next hold (＋ next whole above, − next whole below).
# (2) Frank 12/16 「最上面那一個項目按住往上拉可能只能拉到6件左右」: hold a lot + slide up uses a step from the
# space above the finger, so the top lot reaches ×30; lots with >= 696 px above keep 24 px per step.
# Chromium touch (Android 412, iPhone 390) — same CDP touch path as the v161/v167 tests.
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)

def mk_state():
    st = base_state('morning', tab='live')
    now = int(time.time() * 1000)
    lots = []
    for i in range(12):
        lots.append({'id': 'L%02d' % i, 'day': st['day'], 'half': 'morning', 'machineId': 'm1', 'number': 1012 + i * 3, 'note': '', 'item': '大白菜',
                     'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + i})
    lots.append({'id': 'R00', 'day': st['day'], 'half': 'morning', 'machineId': 'm2', 'number': 3012, 'note': '', 'item': '番茄',
                 'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + 100})
    st['lots'] = lots
    return st

def open_dev(b, kind):
    if kind == 'iphone390':
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True, user_agent=IPHONE_UA, service_workers='block')
    else:
        ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg._cdp = ctx.new_cdp_session(pg)
    pg.evaluate("()=>{ state.globalProgress=false; setProgress('m1',1100,'morning'); render(); }"); pg.wait_for_timeout(300)
    return pg

def tch(pg, typ, x=None, y=None):
    pts = [] if typ == 'touchEnd' else [{'x': x, 'y': y, 'id': 1}]
    pg._cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})
def hold(pg, x, y, ms=650):
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(ms); tch(pg, 'touchEnd'); pg.wait_for_timeout(350)
def tap(pg, x, y):
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(60); tch(pg, 'touchEnd'); pg.wait_for_timeout(350)
def move_to(pg, x, y, nx, ny, steps=8):
    for i in range(1, steps + 1):
        tch(pg, 'touchMove', x + (nx - x) * i / steps, y + (ny - y) * i / steps); pg.wait_for_timeout(25)
    pg.wait_for_timeout(80)
def cen(pg, sel):
    bb = pg.locator(sel).first.bounding_box(); return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
def cell_center(pg, sel, frac):
    pg.evaluate("([s,f])=>{const e=document.querySelector(s); const l=e.closest('.live-col-list'); if(l){const r=e.getBoundingClientRect(), lr=l.getBoundingClientRect(); l.scrollTop += (r.top+r.height/2) - (lr.top + lr.height*f);}}", [sel, frac]); pg.wait_for_timeout(150)
    return cen(pg, sel)
def info(pg, mid='m1'): return pg.evaluate(f"()=>{{const i=machineRateInfo('{mid}','morning'); return [i.rate, i.src]}}")
def cur(pg, mid='m1'): return pg.evaluate(f"()=>currentOf('{mid}','morning')")
def strip(pg): return pg.evaluate("()=>{const e=document.getElementById('speed-strip'); return e && !e.classList.contains('hidden') ? e.innerText.replace(/\\n+/g,' | ') : null}")
def set_rate(pg, r):
    pg.evaluate("(r)=>{ applyMachineRate('m1','morning',r,'m'); hideSpeedStrip(); }", r); pg.wait_for_timeout(150)
def clear_rate(pg):
    pg.evaluate("()=>{ applyMachineRate('m1','morning',null,null); hideSpeedStrip(); }"); pg.wait_for_timeout(150)
def lot(pg, id_): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, !!l.secondMarket, l.qty, l.machineId]}", id_)
from qty_model_v174 import qty_v174
V174 = False
def step_for(y):
    return max(4, min(24, max(0, y - 8) / 29))
def badge(pg): return pg.evaluate("()=>{const e=document.getElementById('qty-swipe-badge'); return e ? e.textContent : null}")
def reset_lots(pg):
    pg.evaluate("()=>{ state.lots.forEach(l=>{l.status='pending'; l.qty=1; l.secondMarket=false;}); modal=null; render(); }"); pg.wait_for_timeout(250)

PLUS = '.live-col[data-id="m1"] .cur-step[data-d="1"]'
MINUS = '.live-col[data-id="m1"] .cur-step[data-d="-1"]'
cell = lambda i: '.lot-cell[data-id="%s"]' % i

with sync_playwright() as p:
    b = browser(p)
    for kind in ('android412', 'iphone390'):
        T = kind + ' '
        pg = open_dev(b, kind)
        ver = pg.evaluate('APP_VERSION')
        V174 = int(ver[1:]) >= 174
        ok(T + 'version >= v173', int(ver[1:]) >= 173, ver)
        base = info(pg)[0]
        # ---- speed step ----
        clear_rate(pg)
        base = info(pg)[0]
        c0 = cur(pg); x, y = cen(pg, PLUS); hold(pg, x, y)
        ok(T + f'hold ＋ → speed {base} + 1 = {base + 1} 手動', info(pg) == [base + 1, 'manual'], [base, info(pg)])
        ok(T + 'hold ＋ does not bump 進度', cur(pg) == c0, [c0, cur(pg)])
        t = strip(pg)
        ok(T + 'strip shows the new speed', t is not None and ('%g' % (base + 1)) in t and '手動' in t, t)
        xm, ym = cen(pg, MINUS); hold(pg, xm, ym)
        ok(T + f'hold − → back to {base} 手動', info(pg) == [base, 'manual'], info(pg))
        hold(pg, x, y); hold(pg, x, y)
        ok(T + 'two holds ＋ → +2', info(pg)[0] == base + 2, info(pg))
        # short tap unchanged
        pg.wait_for_timeout(1600)
        c0 = cur(pg); tap(pg, x, y)
        ok(T + 'short tap ＋ still 進度 +1, speed unchanged', cur(pg) == c0 + 1 and info(pg)[0] == base + 2, [c0, cur(pg), info(pg)])
        # old .5 values
        set_rate(pg, 4.5); hold(pg, x, y)
        ok(T + 'stored 4.5, hold ＋ → 5 (whole)', info(pg) == [5, 'manual'], info(pg))
        set_rate(pg, 4.5); hold(pg, xm, ym)
        ok(T + 'stored 4.5, hold − → 4 (whole)', info(pg) == [4, 'manual'], info(pg))
        set_rate(pg, 3.7); hold(pg, x, y)
        ok(T + 'measured 3.7, hold ＋ → 4', info(pg)[0] == 4, info(pg))
        set_rate(pg, 3.7); hold(pg, xm, ym)
        ok(T + 'measured 3.7, hold − → 3', info(pg)[0] == 3, info(pg))
        set_rate(pg, 4.5)
        ok(T + 'stored 4.5 kept as is until adjusted (estimate uses 4.5)', info(pg)[0] == 4.5, info(pg))
        t = None
        # limits unchanged
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',-0.5); }")
        hold(pg, xm, ym)
        ok(T + 'cannot go below ANCHOR_RATE_MIN 0.5', info(pg)[0] == 0.5, info(pg))
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',0.5); }")
        hold(pg, x, y)
        ok(T + 'cannot go above ANCHOR_RATE_MAX 30', info(pg)[0] == 30, info(pg))
        set_rate(pg, 29.5); hold(pg, x, y)
        ok(T + 'stored 29.5, hold ＋ → 30 (limit)', info(pg)[0] == 30, info(pg))
        ok(T + 'aria-labels say 速度 −1 / ＋1', pg.evaluate("()=>[document.querySelector('%s').getAttribute('aria-label'), document.querySelector('%s').getAttribute('aria-label')]" % (MINUS, PLUS)) == ['進度減一，長按慢一點（速度 −1）', '進度加一，長按快一點（速度 ＋1）'], pg.evaluate("()=>[document.querySelector('%s').getAttribute('aria-label'), document.querySelector('%s').getAttribute('aria-label')]" % (MINUS, PLUS)))
        clear_rate(pg)

        # ---- qty swipe ----
        reset_lots(pg)
        # top lot
        x, y = cell_center(pg, cell('L00'), 0.05)
        top_y = y
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, y - 100, 5)
        b100 = badge(pg)
        move_to(pg, x, y - 100, x, 2, 12)
        btop = badge(pg)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(T + f'top lot (start y {top_y:.0f}): sliding to the top edge reaches ×30', btop == '×30', [btop, b100])
        ok(T + 'top lot release → qty 30', lot(pg, 'L00')[:3] == ['won', False, 30], lot(pg, 'L00'))
        print('   top lot badge after 100 px up:', b100)
        # finger past the top edge keeps the gesture; a touchcancel at the top still records the number
        reset_lots(pg)
        x, y = cell_center(pg, cell('L00'), 0.05)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, -30, 12)
        bp = badge(pg)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(T + 'top lot: finger past the top edge (y -30) keeps the gesture, ×30', bp == '×30' and lot(pg, 'L00')[:3] == ['won', False, 30], [bp, lot(pg, 'L00')])
        reset_lots(pg)
        x, y = cell_center(pg, cell('L00'), 0.05)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, 3, 12)
        pg._cdp.send('Input.dispatchTouchEvent', {'type': 'touchCancel', 'touchPoints': []}); pg.wait_for_timeout(450)
        ok(T + 'top lot: touch cancelled at the top edge still records ×30 (last position)', lot(pg, 'L00')[:3] == ['won', False, 30], lot(pg, 'L00'))
        # mid lot (middle of the list): compare with the old 24 px/step feel
        reset_lots(pg)
        x, y = cell_center(pg, cell('L04'), 0.55)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, y - 96, 6)
        bm = badge(pg)
        step = step_for(y)
        exp = 1 + int(96 / step + 1e-9)
        old = 1 + 96 // 24
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        if V174:  # v174: early counts measured from the 40 px threshold, 24 px each
            ok(T + f'mid lot (start y {y:.0f}): up 96 px → ×4 (v174: ×2 40–64, ×3 64–88, ×4 88–112)', bm == '×4', bm)
        else:
            ok(T + f'mid lot (start y {y:.0f}): up 96 px → ×{exp} (step {step:.1f} px; old 24 px/step gave ×{old}); follows the v173 formula, never below the old value', bm == '×%d' % exp and exp >= old, bm)
        print('   mid lot step %.2f px (old 24)' % step)
        # lower lot: the lowest visible lot; record how close it stays to the old feel
        reset_lots(pg)
        x, y = cell_center(pg, cell('L08'), 0.97)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, y - 120, 6)
        bl = badge(pg)
        step = step_for(y)
        exp = 1 + int(120 / step + 1e-9)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        if V174:  # v174: 120 px up → ×6 as before v173
            ok(T + f'lower lot (start y {y:.0f}): up 120 px → ×5 (v174: ×5 112–136)', bl == '×5', bl)
        else:
            ok(T + f'lower lot (start y {y:.0f}): up 120 px → ×{exp} (step {step:.1f} px; old ×6), step within 6..24', bl == '×%d' % exp and 6 <= step <= 24, bl)
        print('   lower lot step %.2f px (old 24)' % step)
        # slide down still 流標 on the top lot
        reset_lots(pg)
        x, y = cell_center(pg, cell('L00'), 0.05)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, y + 70, 6)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(T + 'top lot hold + slide down still marks 流標', lot(pg, 'L00')[0] == 'flow', lot(pg, 'L00'))
        # hold + release still opens sheet
        reset_lots(pg)
        x, y = cell_center(pg, cell('L01'), 0.3)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(650); tch(pg, 'touchEnd'); pg.wait_for_timeout(500)
        ok(T + 'hold + release still opens the lot sheet', pg.evaluate("()=>!!document.querySelector('.action-sheet, .overlay')"), pg.evaluate("()=>modal && modal.type"))
        pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(200)
        # drag to other 台 still moves
        reset_lots(pg)
        x, y = cell_center(pg, cell('L02'), 0.4)
        bb = pg.locator('.live-col[data-id="m2"]').first.bounding_box()
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, bb['x'] + bb['width'] / 2, y + 10, 8)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(T + 'hold + drag sideways to 第二台 still moves the lot', lot(pg, 'L02')[3] == 'm2', lot(pg, 'L02'))
        ok(T + 'no page errors', not pg.errs, pg.errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
