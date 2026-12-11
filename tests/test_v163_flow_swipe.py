# v163 (Frank 12/10 「只留流標，切換方式是直接按住該單品下滑」): hold a lot and slide down = 流標 on/off.
# Gesture under test: hold ~350 ms on a lot in 拍賣中 (the lot lifts), slide DOWN >= 40 px, mostly vertical
# (|dy| >= 1.5|dx|), finger still over the same 台, lift → 流標 toggles (pending→流標, 流標→pending).
# Also: no 轉二市 / 移回 buttons any more, the sheet has one plain-tap 流標 / 取消流標 button,
# normal scrolling, tap-to-cycle, long-press sheet, moving to another 台 and old secondMarket lots still work.
# Android 412 and iPhone 390 (emulated in Chromium), real touch events via CDP; plus the mouse (pointer) path.
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v163-shots/'
os.makedirs(SHOTS, exist_ok=True)
IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)

def mk_state():
    st = base_state('morning', tab='live')
    now = int(time.time() * 1000)
    lots = []
    for i in range(14):
        lots.append({'id': 'L%02d' % i, 'day': st['day'], 'half': 'morning', 'machineId': 'm1', 'number': 1100 + i * 3, 'note': '', 'item': '高麗菜' if i % 2 else '',
                     'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + i})
    for i in range(3):
        lots.append({'id': 'R%02d' % i, 'day': st['day'], 'half': 'morning', 'machineId': 'm2', 'number': 3100 + i * 3, 'note': '', 'item': '',
                     'size': '', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': now + 100 + i})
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

def cell(id_): return '.lot-cell[data-id="%s"]' % id_
def center(pg, sel):
    pg.evaluate("(s)=>{const e=document.querySelector(s); e.scrollIntoView({block:'center'});}", sel); pg.wait_for_timeout(150)
    bb = pg.locator(sel).first.bounding_box()
    return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
def tch(pg, typ, x=None, y=None):
    pts = [] if typ == 'touchEnd' else [{'x': x, 'y': y, 'id': 1}]
    pg._cdp.send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})
def slide(pg, x, y, dx, dy, hold=450, steps=8, shot=None):
    """hold on (x,y) then move by (dx,dy) in steps, lift"""
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(hold)
    for i in range(1, steps + 1):
        tch(pg, 'touchMove', x + dx * i / steps, y + dy * i / steps); pg.wait_for_timeout(25)
    pg.wait_for_timeout(120)
    cue = pg.evaluate("()=>{const g=document.querySelector('.lot-ghost'); return g ? [g.getAttribute('data-cue'), g.classList.contains('flow-cue')] : null}")
    if shot: pg.screenshot(path=shot)
    tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
    return cue
def tap(pg, x, y, hold=70):
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(hold); tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
def lot(pg, id_): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, !!l.secondMarket, l.machineId]}", id_)
def toast_txt(pg): return pg.evaluate("()=>{const t=document.querySelector('.toast'); return t && !t.classList.contains('hidden') ? t.innerText : ''}")
def clear_toast(pg): pg.evaluate("()=>{dismissActionToast && dismissActionToast(); clearTimeout(toastTimer); toastMsg=''; toastAction=null; render();}"); pg.wait_for_timeout(200)

with sync_playwright() as p:
    b = browser(p)
    for kind in ('android412', 'iphone390'):
        T = kind + ': '
        pg = open_dev(b, kind)
        ok(T + 'version >= v163', int(pg.evaluate('APP_VERSION')[1:]) >= 163)
        A = cell('L05')
        # 1. hold + slide down 80 px → 流標, with cue while sliding
        x, y = center(pg, A)
        cue = slide(pg, x, y, 0, 80, shot=SHOTS + 'swipe-mid-%s.png' % kind)
        ok(T + '1 mid-slide cue says 流標', cue == ['流標', True], cue)
        ok(T + '1 lift → status flow + secondMarket', lot(pg, 'L05')[:2] == ['flow', True], lot(pg, 'L05'))
        tt = toast_txt(pg)
        ok(T + '1 toast says 流標 (not 流標・二市) with 復原', '流標' in tt and '二市' not in tt and '復原' in tt, tt)
        ok(T + '1 no leftover ghost / dragging state', pg.evaluate("()=>!document.querySelector('.lot-ghost') && !document.querySelector('.lot-cell.dragging') && !dragState"))
        pg.screenshot(path=SHOTS + 'after-flow-%s.png' % kind)
        # undo from the toast
        pg.locator('.toast button').first.click(); pg.wait_for_timeout(300)
        ok(T + '1 復原 → pending again', lot(pg, 'L05')[:2] == ['pending', False], lot(pg, 'L05'))
        # 2. swipe again → flow, then swipe on the flow lot → pending (both ways)
        clear_toast(pg)
        x, y = center(pg, A)
        slide(pg, x, y, 0, 80)
        ok(T + '2 slide down → flow', lot(pg, 'L05')[:2] == ['flow', True], lot(pg, 'L05'))
        clear_toast(pg)
        x, y = center(pg, A)
        cue = slide(pg, x, y, 0, 80)
        ok(T + '2 on a 流標 lot the cue says 取消流標', cue == ['取消流標', True], cue)
        ok(T + '2 slide down again → pending, secondMarket off', lot(pg, 'L05')[:2] == ['pending', False], lot(pg, 'L05'))
        tt = toast_txt(pg)
        ok(T + '2 toast 已取消流標', '已取消流標' in tt, tt)
        clear_toast(pg)
        # 3. things that must NOT toggle
        x, y = center(pg, A)
        slide(pg, x, y, 0, 25)
        ok(T + '3 slide only 25 px → nothing', lot(pg, 'L05')[:2] == ['pending', False] and not pg.evaluate("()=>document.querySelector('.modal, .sheet')"), lot(pg, 'L05'))
        x, y = center(pg, A)
        slide(pg, x, y, 0, -80)
        # v167: hold + slide UP is now the 件數 gesture (→ 已標到 ×N), so it is no longer "nothing"
        slide_up = lot(pg, 'L05')
        ok(T + '3 slide UP 80 px → not 流標 (v167: 件數 swipe → 已標到)', slide_up[:2] != ['flow', True] and ((int(pg.evaluate('APP_VERSION')[1:]) >= 167 and slide_up[0] == 'won') or slide_up[0] == 'pending'), slide_up)
        pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L05'); l.status='pending'; l.qty=1; saveState(); render();}"); pg.wait_for_timeout(200)
        x, y = center(pg, A)
        slide(pg, x, y, 50, 60)
        ok(T + '3 diagonal (dx 50, dy 60) → nothing', lot(pg, 'L05')[:2] == ['pending', False], lot(pg, 'L05'))
        clear_toast(pg)
        # 4. quick slide without hold = list scroll, no toggle
        x, y = center(pg, cell('L06'))
        st0 = pg.evaluate("()=>document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop")
        tch(pg, 'touchStart', x, y + 40)
        for i in range(1, 9):
            tch(pg, 'touchMove', x, y + 40 - i * 15); pg.wait_for_timeout(16)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(500)
        st1 = pg.evaluate("()=>document.querySelector('.live-col[data-id=\"m1\"] .live-col-list').scrollTop")
        ok(T + '4 quick drag scrolls the list (no hold)', abs(st1 - st0) > 20, [st0, st1])
        ok(T + '4 quick drag toggles nothing', all(l[0] == 'pending' for l in pg.evaluate("()=>state.lots.map(l=>[l.status])")), '')
        # 5. tap still cycles pending → won → lost → moved → pending
        clear_toast(pg)
        x, y = center(pg, A)
        seq = []
        for _ in range(4):
            tap(pg, x, y); seq.append(lot(pg, 'L05')[0])
        ok(T + '5 taps cycle won/lost/moved/pending', seq == ['won', 'lost', 'moved', 'pending'], seq)
        # tap right after a flow swipe still works (no stale ignore-click flag)
        clear_toast(pg)
        x, y = center(pg, cell('L07'))
        slide(pg, x, y, 0, 80)
        ok(T + '5 L07 → flow', lot(pg, 'L07')[0] == 'flow', lot(pg, 'L07'))
        clear_toast(pg)
        x, y = center(pg, A)
        tap(pg, x, y)
        ok(T + '5 first tap after a swipe still cycles', lot(pg, 'L05')[0] == 'won', lot(pg, 'L05'))
        tap(pg, x, y); tap(pg, x, y); tap(pg, x, y)  # back to pending
        # 6. swipe on a won lot → not flow, with a hint
        tap(pg, x, y)
        clear_toast(pg)
        x, y = center(pg, A)
        slide(pg, x, y, 0, 80)
        ok(T + '6 won lot cannot become 流標 by swipe', lot(pg, 'L05')[0] == 'won' and lot(pg, 'L05')[1] is False, lot(pg, 'L05'))
        tap(pg, x, y); tap(pg, x, y); tap(pg, x, y)
        clear_toast(pg)
        ok(T + '6 back to pending', lot(pg, 'L05')[0] == 'pending', lot(pg, 'L05'))
        # 7. hold without moving → lot sheet; sheet has one plain 流標 button, no 轉二市 / 移回 / 按住
        x, y = center(pg, A)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(650); tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(T + '7 hold → lot sheet', pg.evaluate("()=>modal && modal.type") == 'lot-actions', pg.evaluate("()=>modal && modal.type"))
        txt = pg.evaluate("()=>document.querySelector('.action-sheet').innerText")
        btns = pg.evaluate("()=>[...document.querySelectorAll('.action-sheet .action-btn')].map(e=>e.innerText.trim())")
        ok(T + '7 sheet: 流標 button, no 轉二市 / 移回 / 按住 / 二市', '流標' in btns and not any(k in txt for k in ('轉二市', '移回', '按住', '二市')), btns)
        ok(T + '7 sheet flow button is a plain tap (no hold)', pg.evaluate("()=>{const b=document.querySelector('.action-sheet [data-act=\"mark-flow\"]'); return b && !b.dataset.hold && !b.classList.contains('hold-btn')}"))
        pg.screenshot(path=SHOTS + 'sheet-%s.png' % kind)
        pg.locator('.action-sheet [data-act="mark-flow"]').first.click(); pg.wait_for_timeout(400)
        ok(T + '7 tapping 流標 marks flow, closes sheet', lot(pg, 'L05')[:2] == ['flow', True] and pg.evaluate("()=>!modal"), [lot(pg, 'L05'), pg.evaluate("()=>modal && modal.type")])
        tt = toast_txt(pg)
        ok(T + '7 toast 流標 + 復原', '流標' in tt and '二市' not in tt and '復原' in tt, tt)
        clear_toast(pg)
        x, y = center(pg, A)
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(650); tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        btns = pg.evaluate("()=>[...document.querySelectorAll('.action-sheet .action-btn')].map(e=>e.innerText.trim())")
        ok(T + '7 sheet of a 流標 lot has 取消流標 (and no 轉二市/移回)', '取消流標' in btns and not any('二市' in t or '移回' in t for t in btns), btns)
        pg.locator('.action-sheet [data-act="undo-mark"]').first.click(); pg.wait_for_timeout(400)
        ok(T + '7 取消流標 → pending', lot(pg, 'L05')[:2] == ['pending', False], lot(pg, 'L05'))
        clear_toast(pg)
        # 8. dragging to another 台 still moves the lot
        x, y = center(pg, cell('L09'))
        tb = pg.locator('.live-col[data-id="m2"] .live-col-list').first.bounding_box()
        tx, ty = tb['x'] + tb['width'] / 2, tb['y'] + 80
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        for i in range(1, 11):
            tch(pg, 'touchMove', x + (tx - x) * i / 10, y + (ty - y) * i / 10); pg.wait_for_timeout(25)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(500)
        ok(T + '8 drag to the other 台 still moves the lot (not 流標)', lot(pg, 'L09')[0] == 'pending' and lot(pg, 'L09')[2] == 'm2', lot(pg, 'L09'))
        clear_toast(pg)
        # 9. old data: secondMarket=true, not flow → still listed in the 二市 list, shown, can be moved back
        pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L11'); l.secondMarket=true; saveState(); render();}"); pg.wait_for_timeout(300)
        ok(T + '9 old 轉二市 lot keeps its 二 mark in the column', pg.evaluate("()=>{const c=document.querySelector('.lot-cell[data-id=\"L11\"] .er-mark'); return c && c.innerText.trim()}") == '二')
        ok(T + '9 flow lot shows 流 mark', pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L07'); return l.status}") == 'flow' and
           pg.evaluate("()=>{const c=document.querySelector('.lot-cell[data-id=\"L07\"] .er-mark'); return c && c.innerText.trim()}") == '流')
        pg.evaluate("()=>openSecondSheet ? openSecondSheet() : (modal={type:'second-sheet'}, render())"); pg.wait_for_timeout(300)
        st_txt = pg.evaluate("()=>document.querySelector('.second-sheet').innerText")
        ok(T + '9 list sheet shows the old lot and the 流標 lot', '1133' in st_txt and '1121' in st_txt and '流標' in st_txt, st_txt)
        ok(T + '9 mixed list keeps the 二市 title; 流標 row says 取消流標', '二市與今日摘要' in st_txt and '取消流標' in st_txt, st_txt)
        pg.screenshot(path=SHOTS + 'second-sheet-%s.png' % kind)
        res = pg.evaluate("()=>resultText()")
        ok(T + '9 share text says 流標：, never 流標・二市', '流標：' in res and '流標・二市' not in res and '二市' in res, res)
        pg.evaluate("()=>{modal=null; render();}")
        pg.evaluate("()=>{for (const l of state.lots) { if (l.id!=='L07') l.secondMarket=false; } render();}")
        pg.evaluate("()=>{const l=state.lots.find(x=>x.id==='L07'); l.secondMarket=true; l.status='flow'; saveState(); render();}")
        bar = pg.evaluate("()=>document.querySelector('.live-counts').innerText.replace(/\\s+/g,' ')")
        ok(T + '9 only 流標 lots → bar says 流標', '流標' in bar and '二市' not in bar, bar)
        ok(T + 'no 轉二市 / 按住流標 anywhere in the page', not pg.evaluate("()=>/轉二市|按住流標|流標・二市/.test(document.body.innerText)"))
        ok(T + 'no page errors', not pg.errs, pg.errs)
        pg.context.close()

    # mouse (pointer) path, Android size
    pg = open_dev(b, 'android412')
    x, y = center(pg, cell('L04'))
    pg.mouse.move(x, y); pg.mouse.down(); pg.wait_for_timeout(450)
    for i in range(1, 9):
        pg.mouse.move(x, y + 10 * i); pg.wait_for_timeout(20)
    pg.mouse.up(); pg.wait_for_timeout(500)
    ok('mouse: hold + drag down → flow', lot(pg, 'L04')[:2] == ['flow', True], lot(pg, 'L04'))
    ok('mouse: no page errors', not pg.errs, pg.errs)
    pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
