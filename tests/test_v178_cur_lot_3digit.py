# v179: 1–2 digit input now also stays in the same thousands zone (zero-padded), and the subtitle changed.
# Superseded; the v178 cases are covered (updated) by tests/test_v179_cur_lot_short_digits.py.
import os, sys
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v179 (tests/test_v179_cur_lot_short_digits.py)'); sys.exit(0)
# v178 (Frank 12/25 「我點開來要打四位數能不能變成只打三位數然後又保留換區的彈性空間」):
# 「現在拍到哪一號？」 — when the current number is 4 digits, typing 3 digits keeps the thousands digit
# (3001: 142 → 3142, shown with a dimmed 3); typing 4 digits switches zone (6080). ⌫ / 清除 work on typed digits.
# Android 412x915 Chromium + iPhone 390 WebKit.
import sys, os, json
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
    st['autoAdvance'] = False
    return st
def setcur(pg, n):
    pg.evaluate("""(n)=>{ modal=null; editCurrent=null; if (typeof dismissActionToast==='function') dismissActionToast();
        state.currentNumbers.morning.m1 = n; if (state.progressAnchors && state.progressAnchors.morning) state.progressAnchors.morning.m1 = null;
        render(); }""", n)
    pg.wait_for_timeout(250)
def open_modal(pg):
    pg.locator('.live-cur[data-act="edit-cur"][data-id="m1"]').first.tap()
    pg.wait_for_selector('.cur-sheet h3', timeout=3000)
    pg.wait_for_timeout(200)
def key(pg, k):
    if k == '⌫': sel = '.cur-sheet [data-act="ec-back"]'
    elif k == 'C': sel = '.cur-sheet [data-act="ec-clear"]'
    else: sel = '.cur-sheet [data-act="ec-digit"][data-v="%s"]' % k
    pg.locator(sel).first.tap(); pg.wait_for_timeout(120)
def keys(pg, s):
    for k in s: key(pg, k)
def disp(pg):
    return pg.evaluate("""()=>{const n=document.querySelector('.cur-sheet .lot-display .num'); if(!n) return null;
        const p=n.querySelector('.cur-prefix');
        return {text:n.textContent, prefix:p?p.textContent:null, prefixColor:p?getComputedStyle(p).color:null, numColor:getComputedStyle(n).color,
                prefixOpacity:p?getComputedStyle(p).opacity:null}}""")
def sub(pg): return pg.locator('.cur-sheet > p').first.inner_text()
def confirm(pg):
    pg.locator('.cur-sheet [data-act="ec-ok"]').first.tap(); pg.wait_for_timeout(300)
def cur(pg): return pg.evaluate("()=>currentOf('m1','morning')")
def layout(pg):
    return pg.evaluate("""()=>{const s=document.querySelector('.cur-sheet'); const r=s.getBoundingClientRect();
        const ks=[...s.querySelectorAll('.key')].map(k=>{const b=k.getBoundingClientRect(); return [Math.round(b.width),Math.round(b.height)]});
        return {vw:innerWidth, left:Math.round(r.left), right:Math.round(r.right), top:Math.round(r.top), bottom:Math.round(r.bottom), vh:innerHeight,
                docW:document.documentElement.scrollWidth, keys:ks, n:ks.length}}""")
def run(pg, T, shot=None):
    ver = pg.evaluate('APP_VERSION')
    ok(T + 'version is v178', ver == 'v178', ver)
    ok(T + '全體進度 off', pg.evaluate('()=>state.globalProgress') is False)
    # open at 3001
    setcur(pg, 3001); open_modal(pg)
    d = disp(pg)
    ok(T + 'opens showing 3001, no dimmed prefix', d and d['text'] == '3001' and d['prefix'] is None, d)
    s0 = sub(pg)
    ok(T + 'subtitle mentions 3-digit same zone and 4-digit zone switch', '3 位數' in s0 and '4 位數' in s0 and '3142' in s0, s0)
    lay0 = layout(pg)
    # immediate 確定
    confirm(pg)
    ok(T + '確定 without typing keeps 3001', cur(pg) == 3001 and pg.locator('.cur-sheet').count() == 0, cur(pg))
    # 142
    setcur(pg, 3001); open_modal(pg)
    keys(pg, '1'); d1 = disp(pg)
    ok(T + 'typed 1 → shows 1, no prefix', d1['text'] == '1' and d1['prefix'] is None, d1)
    keys(pg, '4'); d2 = disp(pg)
    ok(T + 'typed 14 → shows 14, no prefix', d2['text'] == '14' and d2['prefix'] is None, d2)
    keys(pg, '2'); d3 = disp(pg)
    ok(T + 'typed 142 → dimmed 3 + 142', d3['text'] == '3142' and d3['prefix'] == '3' and d3['prefixColor'] != d3['numColor'], d3)
    lay3 = layout(pg)
    if shot: pg.screenshot(path=shot)
    ok(T + 'keypad still 12 keys, same sizes after prefix (%s)' % lay3['keys'][:1], lay3['n'] == 12 and lay3['keys'] == lay0['keys'], [lay0['keys'], lay3['keys']])
    ok(T + 'no horizontal overflow (doc %s / vw %s), sheet inside viewport' % (lay3['docW'], lay3['vw']),
       lay3['docW'] <= lay3['vw'] and lay3['left'] >= 0 and lay3['right'] <= lay3['vw'] and lay3['top'] >= 0 and lay3['bottom'] <= lay3['vh'] + 1, lay3)
    confirm(pg)
    ok(T + '142 → 確定 sets 3142', cur(pg) == 3142, cur(pg))
    # 042
    setcur(pg, 3001); open_modal(pg); keys(pg, '042'); d = disp(pg)
    ok(T + 'typed 042 → dimmed 3 + 042', d['text'] == '3042' and d['prefix'] == '3', d)
    confirm(pg)
    ok(T + '042 → 確定 sets 3042', cur(pg) == 3042, cur(pg))
    # 6080 zone switch
    setcur(pg, 3001); open_modal(pg); keys(pg, '608'); d = disp(pg)
    ok(T + 'typed 608 → dimmed 3 + 608', d['text'] == '3608' and d['prefix'] == '3', d)
    keys(pg, '0'); d = disp(pg)
    ok(T + 'typed 6080 → prefix gone, bright 6080', d['text'] == '6080' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + '6080 → 確定 switches to 6080 without 清除', cur(pg) == 6080, cur(pg))
    # 0142 → 142
    setcur(pg, 3001); open_modal(pg); keys(pg, '0142'); d = disp(pg)
    ok(T + 'typed 0142 → prefix gone, shows 0142', d['text'] == '0142' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + '0142 → 確定 sets 142 (existing parse)', cur(pg) == 142, cur(pg))
    # backspace
    setcur(pg, 3001); open_modal(pg); keys(pg, '6080'); key(pg, '⌫'); d = disp(pg)
    ok(T + '6080 + ⌫ → dimmed 3 + 608', d['text'] == '3608' and d['prefix'] == '3', d)
    keys(pg, '5'); d = disp(pg)
    ok(T + 'then 5 → 6085, no prefix', d['text'] == '6085' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + '6085 → 確定 sets 6085', cur(pg) == 6085, cur(pg))
    setcur(pg, 3001); open_modal(pg); keys(pg, '142'); key(pg, '⌫'); d = disp(pg)
    ok(T + '142 + ⌫ → 14, no prefix', d['text'] == '14' and d['prefix'] is None, d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + '14 + ⌫ → 1', d['text'] == '1' and d['prefix'] is None, d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + '1 + ⌫ → ----', d['text'] == '----', d)
    keys(pg, '142'); d = disp(pg)
    ok(T + 'after ⌫ to empty, typing 142 → dimmed 3 + 142', d['text'] == '3142' and d['prefix'] == '3', d)
    # 清除
    key(pg, 'C'); d = disp(pg)
    ok(T + '清除 → ----', d['text'] == '----' and d['prefix'] is None, d)
    keys(pg, '25'); d = disp(pg)
    ok(T + 'after 清除, typed 25 → 25', d['text'] == '25' and d['prefix'] is None, d)
    keys(pg, '0'); d = disp(pg)
    ok(T + 'after 清除, typed 250 → dimmed 3 + 250', d['text'] == '3250' and d['prefix'] == '3', d)
    confirm(pg)
    ok(T + 'after 清除, 250 → 確定 sets 3250', cur(pg) == 3250, cur(pg))
    # 5th digit ignored
    setcur(pg, 3001); open_modal(pg); keys(pg, '60805'); d = disp(pg)
    ok(T + '5th digit ignored (6080)', d['text'] == '6080', d)
    pg.locator('.cur-sheet [data-act="ec-cancel"]').first.tap(); pg.wait_for_timeout(200)
    ok(T + '取消 keeps 3001', cur(pg) == 3001, cur(pg))
    # ⌫ on the untouched current number keeps old edit behaviour (no prefix)
    setcur(pg, 3001); open_modal(pg); key(pg, '⌫'); d = disp(pg)
    ok(T + '⌫ on untouched 3001 → 300 (old behaviour, no prefix)', d['text'] == '300' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + 'then 確定 sets 300 (old behaviour)', cur(pg) == 300, cur(pg))
    # current < 1000
    setcur(pg, 120); open_modal(pg)
    s1 = sub(pg)
    ok(T + 'current 120: subtitle keeps old text (no 3-digit rule)', '3 位數' not in s1 and '直接輸入號碼' in s1, s1)
    keys(pg, '142'); d = disp(pg)
    ok(T + 'current 120: typed 142 → 142, no prefix', d['text'] == '142' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + 'current 120: 142 → 確定 sets 142', cur(pg) == 142, cur(pg))
    # afternoon 6xxx current: prefix 6
    pg.evaluate("()=>{ state.currentHalf='afternoon'; render(); }"); pg.wait_for_timeout(300)
    mid = pg.evaluate("()=>{const b=document.querySelector('.live-cur[data-act=\"edit-cur\"]'); return b && b.dataset.id}")
    pg.evaluate("(id)=>{ state.currentNumbers.afternoon[id]=6150; render(); }", mid); pg.wait_for_timeout(200)
    pg.locator('.live-cur[data-act="edit-cur"]').first.tap(); pg.wait_for_selector('.cur-sheet h3'); pg.wait_for_timeout(200)
    keys(pg, '080'); d = disp(pg)
    ok(T + 'afternoon current 6150: typed 080 → dimmed 6 + 080', d['text'] == '6080' and d['prefix'] == '6', d)
    confirm(pg)
    ok(T + 'afternoon: 080 → 確定 sets 6080', pg.evaluate("(id)=>currentOf(id,'afternoon')", mid) == 6080, pg.evaluate("(id)=>currentOf(id,'afternoon')", mid))
    pg.evaluate("()=>{ state.currentHalf='morning'; render(); }"); pg.wait_for_timeout(300)
    # long-press 現在 still opens the separate 起點 sheet
    setcur(pg, 3001)
    pg.evaluate("""()=>{ modal=null; editCurrent=null; editStart=null; render(); }"""); pg.wait_for_timeout(200)
    bb = pg.locator('.live-cur[data-act="edit-cur"][data-id="m1"]').first.bounding_box()
    cx, cy = bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.wait_for_timeout(900); pg.mouse.up(); pg.wait_for_timeout(400)
    hs = pg.evaluate("""()=>({start: !!document.querySelector('.cur-sheet h3') && document.querySelector('.cur-sheet h3').textContent, editCur: !!editCurrent, editStart: !!editStart})""")
    ok(T + 'long-press 現在 still opens the separate 起點 sheet', hs['start'] == '這台今天從幾號開始？' and hs['editStart'] and not hs['editCur'], hs)
    ok(T + '起點 sheet has no dimmed prefix', pg.locator('.cur-prefix').count() == 0)
    pg.evaluate("""()=>{ modal=null; editCurrent=null; editStart=null; render(); }"""); pg.wait_for_timeout(200)
    ok(T + 'no page errors', not pg.errs, pg.errs)

os.makedirs('/workspace/auction-bid-app-notes/v178-shots', exist_ok=True)
with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(300)
    run(pg, 'android412: ', '/workspace/auction-bid-app-notes/v178-shots/android412-3142.png')
    b.close()
    wb = p.webkit.launch()
    pg = open_wk(wb, p, mk_state(), url=APP)
    run(pg, 'iphone390-webkit: ', '/workspace/auction-bid-app-notes/v178-shots/iphone390-3142.png')
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
