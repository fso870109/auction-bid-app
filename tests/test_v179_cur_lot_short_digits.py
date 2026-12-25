# v179 (Frank 12/25 「同區直接打二位數或是一位數我認為應該最好都有同樣的效果而不是只有打三位數」):
# Clarified by Frank: 「應該是要打8變成3008」「打幾號是幾號」「但是只有在打到4位數的時候換區這個想法蠻不錯的」.
# 「現在拍到哪一號？」 — when the current number is 4 digits, 1–3 fresh digits stay in the same thousands zone,
# zero-padded (shown dim grey): 3001 or 3142: 8 → 3008, 68 → 3068, 142 → 3142, 042 → 3042.
# 4 typed digits are used as is (6080 → 6080). Current < 1000: no prefix.
# Also covers the v178 cases. Android 412x915 Chromium + iPhone 390 WebKit.
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v179-shots'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)
def mk_state():
    st = base_state('morning', tab='live')
    st['autoAdvance'] = False
    return st
def setcur(pg, n):
    pg.evaluate("""(n)=>{ modal=null; editCurrent=null; editStart=null; if (typeof dismissActionToast==='function') dismissActionToast();
        state.currentHalf='morning';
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
        return {text:n.textContent, prefix:p?p.textContent:null, prefixColor:p?getComputedStyle(p).color:null, numColor:getComputedStyle(n).color}}""")
def sub(pg): return pg.locator('.cur-sheet > p').first.inner_text()
def confirm(pg):
    pg.locator('.cur-sheet [data-act="ec-ok"]').first.tap(); pg.wait_for_timeout(300)
def cur(pg): return pg.evaluate("()=>currentOf('m1','morning')")
def layout(pg):
    return pg.evaluate("""()=>{const s=document.querySelector('.cur-sheet'); const r=s.getBoundingClientRect();
        const ks=[...s.querySelectorAll('.key')].map(k=>{const b=k.getBoundingClientRect(); return [Math.round(b.x),Math.round(b.y),Math.round(b.width),Math.round(b.height)]});
        const p=s.querySelector(':scope > p').getBoundingClientRect();
        return {vw:innerWidth, vh:innerHeight, left:Math.round(r.left), right:Math.round(r.right), top:Math.round(r.top), bottom:Math.round(r.bottom),
                docW:document.documentElement.scrollWidth, keys:ks, n:ks.length, hintH:Math.round(p.height)}}""")
def case(pg, T, start, typed, exp_text, exp_prefix, exp_cur, shot=None):
    setcur(pg, start); open_modal(pg); keys(pg, typed)
    d = disp(pg)
    good = d['text'] == exp_text and d['prefix'] == exp_prefix and (exp_prefix is None or d['prefixColor'] != d['numColor'])
    ok(T + 'current %s, typed %s → shows %s%s' % (start, typed, ('dim ' + exp_prefix + ' + ') if exp_prefix else '', typed), good, d)
    if shot: pg.screenshot(path=shot)
    confirm(pg)
    ok(T + 'current %s, typed %s → 確定 sets %s' % (start, typed, exp_cur), cur(pg) == exp_cur, cur(pg))

def run(pg, T, shot=None):
    ver = pg.evaluate('APP_VERSION')
    ok(T + 'version is v179', ver == 'v179', ver)
    ok(T + '全體進度 off', pg.evaluate('()=>state.globalProgress') is False)
    # open at 3142
    setcur(pg, 3142); open_modal(pg)
    d = disp(pg)
    ok(T + 'opens showing 3142, no dimmed prefix', d and d['text'] == '3142' and d['prefix'] is None, d)
    s0 = sub(pg)
    ok(T + 'subtitle mentions 1～3 digits zero-padded in 3000 zone and 4-digit zone switch', '1～3 位數' in s0 and '3000 區' in s0 and '8→3008' in s0 and '4 位數' in s0, s0)
    lay0 = layout(pg)
    confirm(pg)
    ok(T + '確定 without typing keeps 3142', cur(pg) == 3142 and pg.locator('.cur-sheet').count() == 0, cur(pg))
    # cur = 3142: zero-padded thousands, NOT copying hundreds/tens
    case(pg, T, 3142, '8', '3008', '300', 3008, shot)
    case(pg, T, 3142, '68', '3068', '30', 3068)
    case(pg, T, 3142, '205', '3205', '3', 3205)
    case(pg, T, 3142, '142', '3142', '3', 3142)
    case(pg, T, 3142, '042', '3042', '3', 3042)
    case(pg, T, 3142, '6080', '6080', None, 6080)
    case(pg, T, 3142, '0042', '0042', None, 42)
    case(pg, T, 3142, '0142', '0142', None, 142)
    case(pg, T, 3142, '05', '3005', '30', 3005)
    case(pg, T, 3142, '0', '3000', '300', 3000)
    # cur = 3001
    case(pg, T, 3001, '8', '3008', '300', 3008)
    case(pg, T, 3001, '68', '3068', '30', 3068)
    case(pg, T, 3001, '42', '3042', '30', 3042)
    case(pg, T, 3001, '142', '3142', '3', 3142)
    case(pg, T, 3001, '042', '3042', '3', 3042)
    case(pg, T, 3001, '6080', '6080', None, 6080)
    case(pg, T, 3001, '0142', '0142', None, 142)
    # cur = 120 (< 1000): no prefix at all
    setcur(pg, 120); open_modal(pg); s1 = sub(pg)
    ok(T + 'current 120: subtitle keeps old text (no prefix rule)', '直接輸入號碼' in s1 and '補零' not in s1, s1)
    pg.locator('.cur-sheet [data-act="ec-cancel"]').first.tap(); pg.wait_for_timeout(200)
    case(pg, T, 120, '8', '8', None, 8)
    case(pg, T, 120, '68', '68', None, 68)
    case(pg, T, 120, '142', '142', None, 142)
    case(pg, T, 120, '3001', '3001', None, 3001)
    # layout
    setcur(pg, 3142); open_modal(pg); keys(pg, '8')
    lay = layout(pg)
    ok(T + 'keypad still 12 keys, same sizes/positions (%s)' % (lay['keys'][:1],), lay['n'] == 12 and lay['keys'] == lay0['keys'], [lay0['keys'], lay['keys']])
    ok(T + 'no horizontal overflow (doc %s / vw %s), sheet inside viewport, hint height %s (was %s)' % (lay['docW'], lay['vw'], lay['hintH'], lay0['hintH']),
       lay['docW'] <= lay['vw'] and lay['left'] >= 0 and lay['right'] <= lay['vw'] and lay['top'] >= 0 and lay['bottom'] <= lay['vh'] + 1, lay)
    # backspace chain at 3142
    setcur(pg, 3142); open_modal(pg); keys(pg, '6080'); d = disp(pg)
    ok(T + 'typed 6080', d['text'] == '6080' and d['prefix'] is None, d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + '6080 + ⌫ → dim 3 + 608', d['text'] == '3608' and d['prefix'] == '3', d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + 'then ⌫ → dim 30 + 60', d['text'] == '3060' and d['prefix'] == '30', d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + 'then ⌫ → dim 300 + 6', d['text'] == '3006' and d['prefix'] == '300', d)
    key(pg, '⌫'); d = disp(pg)
    ok(T + 'then ⌫ → ----', d['text'] == '----' and d['prefix'] is None, d)
    keys(pg, '7'); d = disp(pg)
    ok(T + 'after ⌫ to empty, typing 7 → dim 300 + 7', d['text'] == '3007' and d['prefix'] == '300', d)
    # 清除
    key(pg, 'C'); d = disp(pg)
    ok(T + '清除 → ----', d['text'] == '----' and d['prefix'] is None, d)
    keys(pg, '68'); d = disp(pg)
    ok(T + 'after 清除, typed 68 → dim 30 + 68', d['text'] == '3068' and d['prefix'] == '30', d)
    confirm(pg)
    ok(T + 'after 清除, 68 → 確定 sets 3068', cur(pg) == 3068, cur(pg))
    # 5th digit ignored
    setcur(pg, 3142); open_modal(pg); keys(pg, '60805'); d = disp(pg)
    ok(T + '5th digit ignored (6080)', d['text'] == '6080' and d['prefix'] is None, d)
    pg.locator('.cur-sheet [data-act="ec-cancel"]').first.tap(); pg.wait_for_timeout(200)
    ok(T + '取消 keeps 3142', cur(pg) == 3142, cur(pg))
    # ⌫ on untouched current number: old edit behaviour
    setcur(pg, 3142); open_modal(pg); key(pg, '⌫'); d = disp(pg)
    ok(T + '⌫ on untouched 3142 → 314 (old behaviour, no prefix)', d['text'] == '314' and d['prefix'] is None, d)
    keys(pg, '8'); d = disp(pg)
    ok(T + 'then typed 8 → 3148 (appended, old behaviour)', d['text'] == '3148' and d['prefix'] is None, d)
    confirm(pg)
    ok(T + 'then 確定 sets 3148', cur(pg) == 3148, cur(pg))
    # no current number: no prefix
    setcur(pg, None); open_modal(pg)
    keys(pg, '68'); d = disp(pg)
    ok(T + 'no current number: typed 68 → 68, no prefix', d['text'] == '68' and d['prefix'] is None, d)
    pg.locator('.cur-sheet [data-act="ec-cancel"]').first.tap(); pg.wait_for_timeout(200)
    # afternoon 6150: 1 digit → 6008
    pg.evaluate("()=>{ state.currentHalf='afternoon'; render(); }"); pg.wait_for_timeout(300)
    mid = pg.evaluate("()=>{const b=document.querySelector('.live-cur[data-act=\"edit-cur\"]'); return b && b.dataset.id}")
    pg.evaluate("(id)=>{ state.currentNumbers.afternoon[id]=6150; render(); }", mid); pg.wait_for_timeout(200)
    pg.locator('.live-cur[data-act="edit-cur"]').first.tap(); pg.wait_for_selector('.cur-sheet h3'); pg.wait_for_timeout(200)
    s2 = sub(pg)
    ok(T + 'afternoon 6150: subtitle uses 6000 zone', '6000 區' in s2 and '8→6008' in s2, s2)
    keys(pg, '8'); d = disp(pg)
    ok(T + 'afternoon current 6150: typed 8 → dim 600 + 8', d['text'] == '6008' and d['prefix'] == '600', d)
    confirm(pg)
    ok(T + 'afternoon: 8 → 確定 sets 6008', pg.evaluate("(id)=>currentOf(id,'afternoon')", mid) == 6008, pg.evaluate("(id)=>currentOf(id,'afternoon')", mid))
    pg.evaluate("()=>{ state.currentHalf='morning'; render(); }"); pg.wait_for_timeout(300)
    # long-press 現在 still opens the separate 起點 sheet
    setcur(pg, 3142)
    bb = pg.locator('.live-cur[data-act="edit-cur"][data-id="m1"]').first.bounding_box()
    cx, cy = bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
    pg.mouse.move(cx, cy); pg.mouse.down(); pg.wait_for_timeout(900); pg.mouse.up(); pg.wait_for_timeout(400)
    hs = pg.evaluate("""()=>({start: !!document.querySelector('.cur-sheet h3') && document.querySelector('.cur-sheet h3').textContent, editCur: !!editCurrent, editStart: !!editStart})""")
    ok(T + 'long-press 現在 still opens the separate 起點 sheet', hs['start'] == '這台今天從幾號開始？' and hs['editStart'] and not hs['editCur'], hs)
    ok(T + '起點 sheet has no dimmed prefix', pg.locator('.cur-prefix').count() == 0)
    pg.evaluate("""()=>{ modal=null; editCurrent=null; editStart=null; render(); }"""); pg.wait_for_timeout(200)
    ok(T + 'no page errors', not pg.errs, pg.errs)

os.makedirs(SHOTS, exist_ok=True)
with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(300)
    run(pg, 'android412: ', os.path.join(SHOTS, 'android412-3008.png'))
    b.close()
    wb = p.webkit.launch()
    pg = open_wk(wb, p, mk_state(), url=APP)
    run(pg, 'iphone390-webkit: ', os.path.join(SHOTS, 'iphone390-3008.png'))
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
