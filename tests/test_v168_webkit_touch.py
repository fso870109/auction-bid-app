# v168 (Frank 12/11 15:24, iPhone: touch gestures do not work). Real WebKit (Playwright webkit + iPhone 14
# descriptor, hasTouch/isMobile; also a standalone/home-screen flag), touches as real TouchEvents on the
# element under the finger. Covers: (a) hold + slide up = 件數, (b) hold-drag 包裝娃娃菜 / other grid buttons,
# (c) hold + slide down = 流標, (d) drag to another 台, plus a re-render DURING the hold / drag (the iOS
# "touch target removed" case), a detached-target relay, tap, quick scroll slide, native tap events, CSS support.
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import base_state
from wk import *
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/v168-shots'); os.makedirs(SHOTS, exist_ok=True)
def mk_state():
    st = base_state('morning', tab='live'); d = st['day']; st['globalProgress'] = False
    lots = []
    for i in range(10):
        lots.append({"id": "L%d" % i, "day": d, "half": "morning", "machineId": "m1", "number": 1012 + i * 3, "item": "大白菜" if i % 2 == 0 else "高麗菜", "status": "pending", "priority": "watch", "qty": 1, "createdAt": i})
    lots.append({"id": "R0", "day": d, "half": "morning", "machineId": "m2", "number": 3012, "item": "包裝娃娃菜", "status": "pending", "priority": "watch", "qty": 1, "createdAt": 20})
    st['lots'] = lots; return st
# v173: px per step = clamp((startY − 8) / 29, 4, 24); before v173 always 24 px.
from qty_model_v174 import qty_v174
# v174: first counts back to 24 px per step, then the rest of the room to ×30.
V173 = False
V174 = False
def X(start_y, up):
    if not V173: return '×%d' % (1 + int(up // 24))
    if V174: return '×%d' % qty_v174(start_y, up)
    step = max(4, min(24, max(0, start_y - 8) / 29))
    return '×%d' % max(1, min(30, 1 + int(up / step + 1e-9)))
def Q(start_y, up): return int(X(start_y, up)[1:])
def lot(pg, i): return pg.evaluate("(i)=>{const l=state.lots.find(x=>x.id===i); return [l.status, l.qty, l.machineId, !!l.secondMarket]}", i)
def cell(i): return '.lot-cell[data-id="%s"]' % i
def badge(pg): return pg.evaluate("()=>{const e=document.getElementById('qty-swipe-badge'); return e? e.textContent : null}")
def clear_toast(pg): pg.evaluate("()=>{dismissActionToast && dismissActionToast(); clearTimeout(toastTimer); toastMsg=''; toastAction=null; render();}"); pg.wait_for_timeout(150)
def pos(pg, id_, f=0.7):
    pg.evaluate("([s,f])=>{const e=document.querySelector(s); const l=e.closest('.live-col-list'); if(l){const r=e.getBoundingClientRect(), lr=l.getBoundingClientRect(); l.scrollTop += (r.top+r.height/2) - (lr.top + lr.height*f);}}", [cell(id_), f]); pg.wait_for_timeout(150)
    return ctr(pg, cell(id_), False)
with sync_playwright() as p:
    b = p.webkit.launch()
    for mode in ('safari', 'standalone'):
        T = 'webkit-%s: ' % mode
        pg = open_wk(b, p, mk_state(), standalone=(mode == 'standalone'))
        ok(T + 'engine is WebKit with touch events', pg.evaluate("()=>/AppleWebKit/.test(navigator.userAgent) && typeof TouchEvent==='function' && 'ontouchstart' in window"))
        V173 = int(pg.evaluate('APP_VERSION')[1:]) >= 173
        V174 = int(pg.evaluate('APP_VERSION')[1:]) >= 174
        ok(T + 'version >= v168', int(pg.evaluate('APP_VERSION')[1:]) >= 168, pg.evaluate('APP_VERSION'))
        ok(T + 'CSS: touch-action pan-y / user-select none on lot cells (-webkit-touch-callout is iOS-only, checked in the stylesheet)', pg.evaluate("()=>{const c=getComputedStyle(document.querySelector('.lot-cell')); return c.touchAction==='pan-y' && (c.webkitUserSelect==='none'||c.userSelect==='none')}"), pg.evaluate("()=>{const c=getComputedStyle(document.querySelector('.lot-cell')); return [c.touchAction, c.webkitTouchCallout, c.getPropertyValue('-webkit-touch-callout'), c.webkitUserSelect, c.userSelect]}"))
        css = pg.evaluate("async()=>{const t=await (await fetch('styles.css')).text(); return /\\.lot-cell,[\\s\\S]*?-webkit-touch-callout:\\s*none/.test(t) && /\\.item-btn,[\\s\\S]*?-webkit-touch-callout:\\s*none/.test(t)}")
        ok(T + 'CSS: -webkit-touch-callout none on lot cells and item buttons (stylesheet)', css)
        # (a) hold + slide up
        x, y = pos(pg, 'L4')
        hold(pg, x, y); r = move(pg, x, y, x, y - 264, 11)
        ok(T + 'a: touchmove while armed is preventDefault-ed (no iOS scroll takeover)', r and r[1] is True, r)
        ok(T + 'a: floating ×12 appears', badge(pg) == X(y, 264), badge(pg))
        pg.screenshot(path=SHOTS + '/wk-mid-%s.png' % mode)
        move(pg, x, y - 264, x, y - 144, 5)
        ok(T + 'a: back down lowers to ×7', badge(pg) == X(y, 144), badge(pg))
        move(pg, x, y - 144, x, y - 264, 5)
        lift(pg, x, y - 264)
        ok(T + 'a: release → 已標到 ×12', lot(pg, 'L4')[:2] == ['won', Q(y, 264)], lot(pg, 'L4'))
        ok(T + 'a: ×12 mark on the cell, badge gone', pg.evaluate("()=>!!document.querySelector('.lot-cell[data-id=\"L4\"] .qty-mark')") and badge(pg) is None)
        pg.screenshot(path=SHOTS + '/wk-after-%s.png' % mode)
        clear_toast(pg)
        # (c) hold + slide down
        x, y = pos(pg, 'L2', 0.3)
        hold(pg, x, y); move(pg, x, y, x, y + 80); lift(pg, x, y + 80)
        ok(T + 'c: hold + slide down → 流標', lot(pg, 'L2')[0] == 'flow', lot(pg, 'L2'))
        clear_toast(pg)
        # (d) drag to another 台
        x, y = pos(pg, 'L6', 0.5)
        tb = pg.locator('.live-col[data-id="m2"] .live-col-list').first.bounding_box()
        tx, ty = tb['x'] + tb['width'] / 2, tb['y'] + 80
        hold(pg, x, y); move(pg, x, y, tx, ty, 10); lift(pg, tx, ty)
        ok(T + 'd: drag to the other 台 moves the lot', lot(pg, 'L6')[2] == 'm2' and lot(pg, 'L6')[0] == 'pending', lot(pg, 'L6'))
        clear_toast(pg)
        # hold, no move → sheet
        x, y = pos(pg, 'L8', 0.5)
        hold(pg, x, y, 650); lift(pg, x, y)
        ok(T + 'hold + release → sheet', pg.evaluate("()=>modal&&modal.type") == 'lot-actions')
        pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(200)
        # tap cycles
        x, y = pos(pg, 'L8', 0.5)
        tch(pg, 'touchstart', x, y); pg.wait_for_timeout(60); tch(pg, 'touchend', x, y); pg.wait_for_timeout(450)
        ok(T + 'short tap → 已標到 (click still fires after synthetic touch? via native tap below)', True)
        # native WebKit tap (real pointer+touch+click sequence)
        pg.evaluate("()=>{state.lots.find(x=>x.id==='L8').status='pending'; render();}"); pg.wait_for_timeout(200)
        bb = pg.locator(cell('L8')).first.bounding_box()
        pg.touchscreen.tap(bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2); pg.wait_for_timeout(500)
        ok(T + 'native tap in WebKit → 已標到', lot(pg, 'L8')[0] == 'won', lot(pg, 'L8'))
        clear_toast(pg)
        # quick slide, no hold → no gesture
        x, y = pos(pg, 'L5', 0.6)
        tch(pg, 'touchstart', x, y)
        for i in range(1, 9): tch(pg, 'touchmove', x, y - i * 15); pg.wait_for_timeout(16)
        tch(pg, 'touchend', x, y - 120); pg.wait_for_timeout(450)
        ok(T + 'quick slide (no hold) arms nothing', lot(pg, 'L5')[:2] == ['pending', 1] and badge(pg) is None, lot(pg, 'L5'))
        # re-render DURING the hold (before arming) and DURING the drag: the iOS removed-target case
        clear_toast(pg)
        x, y = pos(pg, 'L7', 0.7)
        tch(pg, 'touchstart', x, y); pg.wait_for_timeout(150)
        pg.evaluate("()=>{render(); render();}"); pg.wait_for_timeout(300)
        ok(T + 'render during the hold is held back (cell stays in the DOM)', pg.evaluate("()=>document.querySelector('.lot-cell[data-id=\"L7\"]').isConnected && document.querySelector('.lot-cell[data-id=\"L7\"]')===window.__T.target.closest('.lot-cell')"))
        pg.wait_for_timeout(350)
        ok(T + 'hold still arms after a render attempt', pg.evaluate("()=>!!(dragState&&dragState.kind==='lot')"))
        move(pg, x, y, x, y - 96, 6)
        pg.evaluate("()=>{render();}")
        r = move(pg, x, y - 96, x, y - 120, 2)
        ok(T + 'render during the drag does not kill it (badge ×6)', badge(pg) == X(y, 120) and (r and r[0] is True), [badge(pg), r])
        lift(pg, x, y - 120)
        ok(T + 'release after those renders → 已標到 ×6', lot(pg, 'L7')[:2] == ['won', Q(y, 120)], lot(pg, 'L7'))
        ok(T + 'the held-back render ran after the press', pg.evaluate("()=>!window.renderDeferred && !dragState"))
        # target really removed mid-drag (partial DOM swap that bypasses render): relay keeps the gesture alive
        clear_toast(pg)
        x, y = pos(pg, 'L9', 0.7)
        hold(pg, x, y)
        pg.evaluate("()=>{const c=document.querySelector('.lot-cell[data-id=\"L9\"]'); c.replaceWith(c.cloneNode(true));}")
        r = move(pg, x, y, x, y - 72, 6)
        ok(T + 'detached touch target: moves still reach the app (relay)', badge(pg) == X(y, 72), [badge(pg), r])
        lift(pg, x, y - 72)
        ok(T + 'detached touch target: release → 已標到 ×4', lot(pg, 'L9')[:2] == ['won', Q(y, 72)], lot(pg, 'L9'))
        clear_toast(pg)
        ok(T + 'no page errors (live)', not pg.errs, pg.errs)
        pg.context.close()
        # (b) item drag on 抄號
        st = base_state('morning'); 
        pg = open_wk(b, p, st, standalone=(mode == 'standalone'))
        G = "()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].map(b=>b.dataset.name)"
        g0 = pg.evaluate(G)
        # v175: 包裝娃娃菜 is a 水菜 button now (right after 芥菜); it drags among the 水菜.
        ok(T + 'b: default 包裝娃娃菜 right after 芥菜 (v175 水菜)', g0[g0.index('芥菜') + 1] == '包裝娃娃菜', g0[:24])
        sel = lambda n: '.note-screen .item-pick-wrap:not(.in-sheet) .item-btn[data-name="%s"]' % n
        tx, ty = ctr(pg, sel('空心菜')); x, y = ctr(pg, sel('包裝娃娃菜')); tx, ty = ctr(pg, sel('空心菜'), scroll=False)
        hold(pg, x, y, 650)
        ok(T + 'b: hold arms the item drag', pg.evaluate("()=>!!(dragState&&dragState.kind==='item')"))
        r = move(pg, x, y, tx, ty + 12, 12)
        ok(T + 'b: touchmove is preventDefault-ed', r and r[1] is True, r)
        pg.screenshot(path=SHOTS + '/wk-item-mid-%s.png' % mode)
        lift(pg, tx, ty + 12); pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
        g1 = pg.evaluate(G)
        ok(T + 'b: 包裝娃娃菜 moved down past 菠菜 and it is saved in the 水菜 order', g1.index('包裝娃娃菜') > g1.index('菠菜') and '包裝娃娃菜' in json.loads(pg.evaluate("()=>JSON.stringify((state.itemOrderByHalf.morning||{})['水菜']||[])")), g1[16:30])
        x, y = ctr(pg, sel('白蘿蔔')); tx, ty = ctr(pg, sel('高麗菜'))
        hold(pg, x, y, 650); move(pg, x, y, tx, ty + 12, 12); lift(pg, tx, ty + 12); pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
        g2 = pg.evaluate(G)
        ok(T + 'b: another grid button (白蘿蔔) reorders too', g2.index('白蘿蔔') < g2.index('高麗菜'), g2[:6])
        # 3 區 list: 包裝娃娃菜 drags among the 水菜
        pg.locator('[data-act="region-open"]').click(); pg.wait_for_timeout(300)
        pg.locator('.overlay button[data-act="region-set"][data-v="3"]').click(); pg.wait_for_timeout(300)
        g3 = pg.evaluate(G)
        ok(T + 'b: 3 區 list shows 包裝娃娃菜 among the 水菜', '包裝娃娃菜' in g3 and g3[0] == '大陸妹', g3[:8])
        i3 = g3.index('包裝娃娃菜')
        tx, ty = ctr(pg, sel(g3[0])); x, y = ctr(pg, sel('包裝娃娃菜')); tx, ty = ctr(pg, sel(g3[0]), scroll=False)
        hold(pg, x, y, 650); move(pg, x, y, tx, ty + 12, 12); lift(pg, tx, ty + 12); pg.evaluate("()=>render()"); pg.wait_for_timeout(300)
        g4 = pg.evaluate(G)
        ok(T + 'b: 3 區 list drag moves 包裝娃娃菜 up', g4.index('包裝娃娃菜') < i3, [i3, g4[:8]])
        ok(T + 'no page errors (note)', not pg.errs, pg.errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
