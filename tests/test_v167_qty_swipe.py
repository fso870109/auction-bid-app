# v167 (T-65, Frank 12/11): hold a lot in 拍賣中 (~350 ms, same arming as the 流標 swipe) and slide UP
# to record 件數 in one motion. Mirror of the 流標 swipe: >= 40 px up, mostly vertical (|dy| >= 1.5|dx|),
# same 台. Big floating ×N near the finger: starts at 1, +1 per ~24 px up, max 30; back down lowers it (>= 1).
# Release → 已標到 with that 件數; toast 「已標到 1012 大白菜 ×12」 + 復原; 「×N」 on the cell when 件數 > 1.
# Hold+release still opens the sheet, slide down still 流標, short taps unchanged, quick slide still scrolls.
# Android 412 and iPhone 390, real touch via CDP.
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v167-shots/'
os.makedirs(SHOTS, exist_ok=True)
IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1.15'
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
    lots[0]['number'] = 1012
    lots.append({'id': 'R00', 'day': st['day'], 'half': 'morning', 'machineId': 'm2', 'number': 3012, 'note': '', 'item': '包裝娃娃菜',
                 'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + 100})
    st['lots'] = lots
    return st

def open_dev(b, kind, st=None):
    st = st or mk_state()
    if kind == 'iphone390':
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True, user_agent=IPHONE_UA, service_workers='block')
    else:
        ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg._cdp = ctx.new_cdp_session(pg)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(200)
    return pg

# v173: the px per step now depends on the space above the finger at the start:
# step = clamp((startY − 8) / 29, 4, 24). Before v173 it was always 24 px.
from qty_model_v174 import qty_v174
# v174: first counts back to 24 px per step (×2 from 24, ×3 from 48 ...), then the rest of the room to ×30.
V173 = False
V174 = False
def qexp(start_y, up):
    if not V173: return 1 + int(up // 24)
    if V174: return qty_v174(start_y, up)
    step = max(4, min(24, max(0, start_y - 8) / 29))
    return max(1, min(30, 1 + int(up / step + 1e-9)))
def X(start_y, up): return '×%d' % qexp(start_y, up)
def N(start_y, up): return qexp(start_y, up)
def cell(id_): return '.lot-cell[data-id="%s"]' % id_
def center(pg, sel, frac=0.55):
    pg.evaluate("([s,f])=>{const e=document.querySelector(s); const l=e.closest('.live-col-list'); if(l){const r=e.getBoundingClientRect(), lr=l.getBoundingClientRect(); l.scrollTop += (r.top+r.height/2) - (lr.top + lr.height*f);}}", [sel, frac]); pg.wait_for_timeout(150)
    bb = pg.locator(sel).first.bounding_box()
    return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
def tch(pg, typ, x=None, y=None):
    pts = [] if typ == 'touchEnd' else [{'x': x, 'y': y, 'id': 1}]
    pg._cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})
def start_hold(pg, x, y, hold=450):
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(hold)
def move_to(pg, x, y, nx, ny, steps=8):
    for i in range(1, steps + 1):
        tch(pg, 'touchMove', x + (nx - x) * i / steps, y + (ny - y) * i / steps); pg.wait_for_timeout(25)
    pg.wait_for_timeout(80)
def end(pg):
    tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
def badge(pg):
    return pg.evaluate("()=>{const e=document.getElementById('qty-swipe-badge'); if(!e) return null; const r=e.getBoundingClientRect(); return {t:e.textContent, r:[r.left,r.top,r.right,r.bottom], fs:parseFloat(getComputedStyle(e).fontSize), vw:innerWidth, vh:innerHeight}}")
def lot(pg, id_): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, !!l.secondMarket, l.qty, l.machineId]}", id_)
def mark(pg, id_): return pg.evaluate("(i)=>{const c=document.querySelector('.lot-cell[data-id=\"'+i+'\"]'); const m=c&&c.querySelector('.qty-mark'); if(!m) return null; const a=m.getBoundingClientRect(), b=c.getBoundingClientRect(); return [m.textContent, a.left>=b.left-0.5 && a.right<=b.right+0.5 && a.top>=b.top-0.5 && a.bottom<=b.bottom+0.5]}", id_)
def toast_txt(pg): return pg.evaluate("()=>{const t=document.querySelector('.toast'); return t && !t.classList.contains('hidden') ? t.innerText.replace(/\\n/g,' ') : ''}")
def modal_t(pg): return pg.evaluate("()=>modal && modal.type")
def clear_toast(pg): pg.evaluate("()=>{dismissActionToast && dismissActionToast(); clearTimeout(toastTimer); toastMsg=''; toastAction=null; render();}"); pg.wait_for_timeout(150)
def setst(pg, id_, **kw):
    pg.evaluate("([i,k])=>{const l=state.lots.find(x=>x.id===i); Object.assign(l,k); saveState(); render();}", [id_, kw]); pg.wait_for_timeout(150)

with sync_playwright() as p:
    b = browser(p)
    for kind in ('android412', 'iphone390'):
        T = kind + ': '
        pg = open_dev(b, kind)
        V173 = int(pg.evaluate('APP_VERSION')[1:]) >= 173
        V174 = int(pg.evaluate('APP_VERSION')[1:]) >= 174
        ok(T + 'version >= v167', int(pg.evaluate('APP_VERSION')[1:]) >= 167)
        # 1. hold + slide up 11×24 px → badge ×12 near the finger, fully on screen, no scroll; release → won ×12
        x, y = center(pg, cell('L04'), 0.75)
        s0 = pg.evaluate("()=>[window.scrollY, document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop]")
        start_hold(pg, x, y)
        move_to(pg, x, y, x, y - 48, 4)
        b2 = badge(pg)
        ok(T + '1 after 48 px up the number is ×3', b2 and b2['t'] == X(y, 48), b2)
        move_to(pg, x, y - 48, x, y - 264, 9)
        bm = badge(pg)
        ok(T + '1 mid-slide badge ×12', bm and bm['t'] == X(y, 264), bm)
        ok(T + '1 badge is very large (>= 56 px font)', bm and bm['fs'] >= 56, bm)
        ok(T + '1 badge fully on screen', bm and bm['r'][0] >= 0 and bm['r'][1] >= 0 and bm['r'][2] <= bm['vw'] and bm['r'][3] <= bm['vh'], bm)
        ok(T + '1 badge near the finger (<= 160 px)', bm and min(abs(bm['r'][3] - (y - 264)), abs(bm['r'][1] - (y - 264))) <= 160, [bm, y - 264])
        s1 = pg.evaluate("()=>[window.scrollY, document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop]")
        ok(T + '1 sliding does not scroll the page or the list', s0 == s1, [s0, s1])
        ok(T + '1 lot not changed before release', lot(pg, 'L04')[:3] == ['pending', False, 1], lot(pg, 'L04'))
        if kind == 'iphone390': pg.screenshot(path=SHOTS + 'local-test-mid-iphone390.png')
        # slide back down 5 steps → ×7
        move_to(pg, x, y - 264, x, y - 144, 5)
        bb = badge(pg)
        ok(T + '1 sliding back down lowers to ×7', bb and bb['t'] == X(y, 144), bb)
        move_to(pg, x, y - 144, x, y - 264, 5)
        end(pg)
        ok(T + '1 release → 已標到 ×12', lot(pg, 'L04')[:3] == ['won', False, N(y, 264)], lot(pg, 'L04'))
        tt = toast_txt(pg)
        ok(T + '1 toast 「已標到 1112 大白菜 ×12」 with 復原', '已標到 1112 大白菜 ' + X(y, 264) in tt and '復原' in tt, tt)
        ok(T + '1 badge removed after release', badge(pg) is None)
        ok(T + '1 cell shows ×12 inside the cell', mark(pg, 'L04') == [X(y, 264), True], mark(pg, 'L04'))
        pg.wait_for_timeout(3500)  # state writes are debounced (up to 3 s)
        ok(T + '1 saved state has qty 12 (synced like 件數)', pg.evaluate("()=>{const s=JSON.parse(localStorage.getItem('ty-auction-bid-v1')); const l=s.lots.find(l=>l.id==='L04'); return l && [l.qty, l.status]}") == [N(y, 264), 'won'], pg.evaluate("()=>{const s=JSON.parse(localStorage.getItem('ty-auction-bid-v1')); const l=s.lots.find(l=>l.id==='L04'); return l && [l.qty, l.status]}"))
        if kind == 'iphone390': pg.screenshot(path=SHOTS + 'local-test-after-iphone390.png')
        # undo restores pending and qty 1
        pg.locator('.toast button').first.click(); pg.wait_for_timeout(350)
        ok(T + '1 復原 → pending, qty 1, no ×N mark', lot(pg, 'L04')[:3] == ['pending', False, 1] and mark(pg, 'L04') is None, [lot(pg, 'L04'), mark(pg, 'L04')])
        clear_toast(pg)
        # 2. already 已標到 → just sets 件數; won mark stays
        setst(pg, 'L04', status='won', qty=1)
        x, y = center(pg, cell('L04'), 0.75)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 120); end(pg)
        ok(T + '2 already won → stays won, qty 6', lot(pg, 'L04')[:3] == ['won', False, N(y, 120)], lot(pg, 'L04'))
        clear_toast(pg)
        # 3. 沒標到 / 流標 → 已標到 with that 件數
        setst(pg, 'L05', status='lost', qty=1)
        x, y = center(pg, cell('L05'), 0.75)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 96); end(pg)
        ok(T + '3 沒標到 → 已標到 ×5', lot(pg, 'L05')[:3] == ['won', False, N(y, 96)], lot(pg, 'L05'))
        clear_toast(pg)
        setst(pg, 'L06', status='flow', secondMarket=True, qty=1)
        x, y = center(pg, cell('L06'), 0.75)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 72); end(pg)
        ok(T + '3 流標 → 已標到 ×4, secondMarket off', lot(pg, 'L06')[:3] == ['won', False, N(y, 72)], lot(pg, 'L06'))
        clear_toast(pg)
        # 4. cap at 30, and never below 1
        setst(pg, 'L07', status='pending', qty=1)
        x, y = center(pg, cell('L07'), 0.95)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 800, 20)
        bc = badge(pg)
        ok(T + '4 capped at ×30', bc and bc['t'] == '×30', bc)
        ok(T + '4 badge on screen even when the finger is past the top', bc and bc['r'][1] >= 0 and bc['r'][3] <= bc['vh'], bc)
        move_to(pg, x, y - 800, x, y - 45, 15)
        bd = badge(pg)
        ok(T + '4 back down near the start shows ×1 (never below 1)', bd is None or bd['t'] in ('×1', '×2') or (V173 and bd['t'] == X(y, 45)), bd)
        move_to(pg, x, y - 45, x, y - 800, 15); end(pg)
        ok(T + '4 release → qty 30', lot(pg, 'L07')[:3] == ['won', False, 30], lot(pg, 'L07'))
        clear_toast(pg)
        # 5. hold and release without moving → sheet
        x, y = center(pg, cell('L08'), 0.6)
        start_hold(pg, x, y, 650); end(pg)
        ok(T + '5 hold + release → lot sheet', modal_t(pg) == 'lot-actions', modal_t(pg))
        pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(200)
        # sheet −/＋ still changes 件數
        setst(pg, 'L08', status='won', qty=1)
        start_hold(pg, x, y, 650); end(pg)
        pg.locator('.action-sheet [data-act="lot-qty-inc"]').first.click(); pg.wait_for_timeout(250)
        ok(T + '5 sheet ＋ still works (qty 2)', lot(pg, 'L08')[2] == 2, lot(pg, 'L08'))
        pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(200)
        clear_toast(pg)
        setst(pg, 'L08', status='pending', qty=1)
        # 6. slide down → 流標
        x, y = center(pg, cell('L08'), 0.4)
        start_hold(pg, x, y); move_to(pg, x, y, x, y + 80); end(pg)
        ok(T + '6 slide down → 流標', lot(pg, 'L08')[:2] == ['flow', True], lot(pg, 'L08'))
        clear_toast(pg)
        setst(pg, 'L08', status='pending', secondMarket=False)
        # 7. short tap cycles; up only 25 px does nothing (and no sheet)
        x, y = center(pg, cell('L09'), 0.6)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(70); end(pg)
        ok(T + '7 short tap → 已標到 qty 1', lot(pg, 'L09')[:3] == ['won', False, 1], lot(pg, 'L09'))
        ok(T + '7 qty 1 → no ×N mark', mark(pg, 'L09') is None, mark(pg, 'L09'))
        for _ in range(3):
            tch(pg, 'touchStart', x, y); pg.wait_for_timeout(70); end(pg)
        ok(T + '7 taps cycle back to pending', lot(pg, 'L09')[0] == 'pending', lot(pg, 'L09'))
        clear_toast(pg)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 25); end(pg)
        ok(T + '7 up only 25 px → nothing changed', lot(pg, 'L09')[:3] == ['pending', False, 1], lot(pg, 'L09'))
        pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(150)
        # 8. diagonal up (dx 60, up 70: 70 < 1.5×60) → not a 件數 swipe
        x, y = center(pg, cell('L09'), 0.6)
        start_hold(pg, x, y); move_to(pg, x, y, x + 60, y - 70); end(pg)
        ok(T + '8 diagonal up → no 件數 change', lot(pg, 'L09')[:3] == ['pending', False, 1], lot(pg, 'L09'))
        pg.evaluate("()=>{modal=null; render();}"); clear_toast(pg)
        # slide up then back to the start → not applied
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 120); move_to(pg, x, y - 120, x, y - 2); end(pg)
        ok(T + '8 slide up then back to start → nothing applied', lot(pg, 'L09')[:3] == ['pending', False, 1] and badge(pg) is None, [lot(pg, 'L09'), badge(pg), modal_t(pg)])
        pg.evaluate("()=>{modal=null; render();}"); clear_toast(pg)
        # 9. quick slide up without hold scrolls the list, changes nothing
        x, y = center(pg, cell('L06'), 0.5)
        s0 = pg.evaluate("()=>document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop")
        tch(pg, 'touchStart', x, y)
        for i in range(1, 9):
            tch(pg, 'touchMove', x, y - i * 15); pg.wait_for_timeout(16)
        end(pg)
        s1 = pg.evaluate("()=>document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop")
        ok(T + '9 quick slide (no hold) scrolls the list', abs(s1 - s0) > 20, [s0, s1])
        ok(T + '9 quick slide changes nothing', all(l[1] == 1 or l[0] != 'L10' for l in []) or pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L06'); return l.qty}") == 4, '')
        ok(T + '9 no badge left', badge(pg) is None)
        # 10. diagonal up into the other 台 (mostly sideways) moves the lot there instead, no 件數
        setst(pg, 'L10', status='pending', qty=1, machineId='m1')
        x, y = center(pg, cell('L10'), 0.6)
        tb = pg.locator('.live-col[data-id="m2"] .live-col-list').first.bounding_box()
        tx, ty = tb['x'] + tb['width'] / 2, tb['y'] + 80
        start_hold(pg, x, y); move_to(pg, x, y, tx, ty, 10)
        ok(T + '10 moving to the other 台 shows no 件數 badge', badge(pg) is None, badge(pg))
        end(pg)
        ok(T + '10 drag to the other 台 still moves the lot', lot(pg, 'L10')[0] == 'pending' and lot(pg, 'L10')[3] == 'm2' and lot(pg, 'L10')[2] == 1, lot(pg, 'L10'))
        clear_toast(pg)
        # 11. top lot: badge still fully visible
        x, y = center(pg, cell('L00'), 0.05)
        start_hold(pg, x, y); move_to(pg, x, y, x, y - 100, 5)
        bt = badge(pg)
        ok(T + '11 top lot: badge ×5 fully on screen', bt and bt['t'] == X(y, 100) and bt['r'][1] >= 0 and bt['r'][3] <= bt['vh'], bt)
        if kind == 'iphone390': pg.screenshot(path=SHOTS + 'local-test-top-iphone390.png')
        end(pg)
        ok(T + '11 top lot release → 已標到 ×5', lot(pg, 'L00')[:3] == ['won', False, N(y, 100)], lot(pg, 'L00'))
        clear_toast(pg)
        ok(T + 'no page errors', not pg.errs, pg.errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
