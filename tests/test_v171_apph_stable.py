# v171: iPhone (home-screen app) lower half jumped up/down ~48 px several times a second (Frank 12/16 video).
# Leading candidate: --app-h followed visualViewport.height (feedback loop). v171 makes --app-h stable:
# shrink only for a real keyboard (text field focused and drop > 150 px), ignore < 2 px, ignore echoes of our
# own write, lock to the larger value if it would flip > 3 times in 2 s, update on orientation change.
# WebKit iPhone 390x844, standalone-like, 下半場 3 台 with the video's numbers.
# usage: python3 tests/test_v171_apph_stable.py [url] [engine]
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import base_state
from playwright.sync_api import sync_playwright
APP = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('APP', 'http://127.0.0.1:8816/')
ENGINE = sys.argv[2] if len(sys.argv) > 2 else 'webkit'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:600]), flush=True)
    if not c: fails.append(n)

def live_state():
    st = base_state('afternoon', tab='live'); d = st['day']; st['globalProgress'] = False
    lots = []; k = 0
    spec = {'a1': [(5199, '玉米'), (5232, '苦瓜'), (5562, '大黃瓜'), (5574, '櫛瓜'), (5576, '大黃瓜'), (5580, '')],
            'a2': [(2691, '大白菜'), (2729, '番茄'), (2753, '蔥'), (2769, '蔥'), (2771, '蔥'), (2827, '')],
            'a3': [(2017, '朝天椒'), (2018, '朝天椒'), (2024, '朝天椒'), (2025, '朝天椒'), (2060, '甜椒'), (2072, '')]}
    for m, arr in spec.items():
        for n, it in arr:
            k += 1
            lots.append({"id": "L%d" % k, "day": d, "half": "afternoon", "machineId": m, "number": n, "item": it, "status": "pending", "priority": "watch", "qty": 1, "createdAt": k})
    st['lots'] = lots
    return st

SET_NUMS = """() => { const d = state.day; state.jumpTargets = {[d]: {a1: 6001, a2: 5001, a3: 6001}};
  state.progressAnchors.afternoon = state.progressAnchors.afternoon || {};
  [['a1', 5250], ['a2', 2657], ['a3', 2167]].forEach(([m, cur]) => { state.currentNumbers.afternoon[m] = cur; state.progressAnchors.afternoon[m] = {number: cur, at: Date.now(), paused: true}; });
  render(); }"""

RECTS = """() => { const q = (s) => [...document.querySelectorAll(s)].map(e => { const b = e.getBoundingClientRect(); return [Math.round(b.top * 10) / 10, Math.round(b.bottom * 10) / 10]; });
  return {appH: getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim(), nav: q('.nav'), jump: q('.jump-btn'), cur: q('.live-cur'), head: q('.header'),
          lock: (typeof appHState !== 'undefined') ? appHState.locked : null}; }"""

REC = "() => { window.__rec = []; const R = " + RECTS + ";\n  const tick = () => { window.__rec.push(R()); if (window.__rec.length < 6000) requestAnimationFrame(tick); };\n  requestAnimationFrame(tick); }"

STUB = """() => { const vv = window.visualViewport; window.__stubVV = null;
  const real = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(vv), 'height') || Object.getOwnPropertyDescriptor(vv, 'height');
  Object.defineProperty(vv, 'height', {configurable: true, get() { return window.__stubVV == null ? real.get.call(vv) : window.__stubVV; }});
  return true; }"""

OSC = """async ([vals, ms, n]) => { for (let i = 0; i < n; i++) { window.__stubVV = vals[i % vals.length];
    window.visualViewport.dispatchEvent(new Event('resize')); window.visualViewport.dispatchEvent(new Event('scroll'));
    await new Promise(r => setTimeout(r, ms)); } }"""

def distinct(recs, keys):
    seen = []
    for r in recs:
        s = json.dumps([r.get(k) for k in keys], sort_keys=True)
        if not seen or seen[-1] != s: seen.append(s)
    return seen

def open_live(b, w=390, hgt=844):
    dev = dict(b_devices['iPhone 14']); dev['viewport'] = {'width': w, 'height': hgt}
    ctx = b.new_context(**dev, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(live_state(), ensure_ascii=False)))
    pg.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});")
    pg.goto(APP + ('&' if '?' in APP else '?') + 't=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1500)
    pg.evaluate(SET_NUMS); pg.wait_for_timeout(800)
    return ctx, pg

with sync_playwright() as p:
    b = p.webkit.launch() if ENGINE == 'webkit' else p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    b_devices = p.devices
    T = ENGINE + ' '

    # (a) stable over 30 s
    ctx, pg = open_live(b)
    ver = pg.evaluate('APP_VERSION')
    ok(T + 'version >= v171', int(ver[1:]) >= 171, ver)
    base = pg.evaluate(RECTS)
    ok(T + '(a) 跳到 buttons present (video state)', len(base['jump']) == 3, base)
    pg.evaluate(REC)
    pg.wait_for_timeout(30000)
    recs = pg.evaluate('window.__rec')
    ds = distinct(recs, ['appH', 'nav', 'jump', 'cur', 'head'])
    ok(T + '(a) layout stable over 30 s (nav / 跳到 / 現在 / header unchanged)', len(ds) == 1, ds[:5])
    print('   samples', len(recs), 'base', json.dumps(base))
    ctx.close()

    # (b) oscillating visualViewport.height 844 <-> 795 every 80 ms
    ctx, pg = open_live(b)
    base = pg.evaluate(RECTS)
    pg.evaluate(STUB)
    pg.evaluate(REC)
    pg.evaluate(OSC, [[795, 844], 80, 60])   # ~4.8 s
    pg.wait_for_timeout(300)
    recs = pg.evaluate('window.__rec')
    ds = distinct(recs, ['appH', 'nav', 'jump', 'cur', 'head'])
    ok(T + '(b) vv 844<->795 every 80 ms: nav / 跳到 / 現在 stay fixed', len(ds) == 1 and ds[0] == json.dumps([base.get(k) for k in ['appH', 'nav', 'jump', 'cur', 'head']], sort_keys=True), ds[:6])
    after = pg.evaluate(RECTS)
    ok(T + '(b) --app-h still full height after oscillation', after['appH'] == base['appH'], [base['appH'], after['appH']])
    log = pg.evaluate('window.__appHLog')
    ok(T + '(b) diagnostic log kept (<= 50 samples)', isinstance(log, list) and 0 < len(log) <= 50, len(log) if isinstance(log, list) else log)
    # small change < 2 px ignored
    pg.evaluate("() => { window.__stubVV = 843; window.visualViewport.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(500)
    ok(T + '(b) 1 px vv change ignored', pg.evaluate(RECTS)['nav'] == base['nav'])
    # medium drop (49 px) without keyboard: ignored, even if it holds
    pg.evaluate("() => { window.__stubVV = 795; window.visualViewport.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(800)
    ok(T + '(b) 49 px vv drop without focused input ignored', pg.evaluate(RECTS)['nav'] == base['nav'], pg.evaluate(RECTS))
    pg.evaluate("() => { window.__stubVV = null; }")
    # loop protection: force the applied height to flip (direct calls to appHWrite) -> lock to larger
    lock = pg.evaluate("""() => { if (typeof appHWrite !== 'function') return 'missing';
        for (let i = 0; i < 8; i++) appHWrite(i % 2 ? 844 : 795, 'test');
        return {locked: appHState.locked, lockValue: appHState.lockValue, appH: getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim()}; }""")
    ok(T + '(b) loop protection locks to the larger value after > 3 flips in 2 s', isinstance(lock, dict) and lock['locked'] and lock['appH'] == '844px', lock)
    pg.wait_for_timeout(200)
    ok(T + '(b) locked: nav stays at full-height position', pg.evaluate(RECTS)['nav'] == base['nav'])
    pg.evaluate("() => window.dispatchEvent(new Event('orientationchange'))"); pg.wait_for_timeout(600)
    ok(T + '(b) orientation change releases the lock', (pg.evaluate("typeof appHState !== 'undefined' && appHState.locked") is False))
    ctx.close()

    # (c) keyboard: focused text input + big drop shrinks the app
    ctx, pg = open_live(b)
    base = pg.evaluate(RECTS)
    pg.evaluate(STUB)
    pg.evaluate("() => { showSettings = true; render(); }"); pg.wait_for_timeout(800)
    focused = pg.evaluate("""() => { const i = document.querySelector('#seller-code') || document.querySelector('input[inputmode="numeric"]'); if (!i) return null; i.focus(); return document.activeElement === i ? i.id : null; }""")
    ok(T + '(c) settings text input focused', bool(focused), focused)
    pg.evaluate("() => { window.__stubVV = 480; window.visualViewport.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(500)
    kb = pg.evaluate("() => ({appH: getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim(), kb: (typeof appHState !== 'undefined') ? appHState.kb : null})")
    ok(T + '(c) focused input + drop to 480 -> --app-h shrinks to 480', kb['appH'] == '480px' and kb['kb'], kb)
    pg.evaluate("() => { document.activeElement.blur(); window.__stubVV = null; window.visualViewport.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(900)
    back = pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim()")
    ok(T + '(c) keyboard closed -> --app-h back to full height', back == base['appH'], [back, base['appH']])
    # big drop without focus is not treated as keyboard
    pg.evaluate("() => { window.__stubVV = 480; window.visualViewport.dispatchEvent(new Event('resize')); }"); pg.wait_for_timeout(500)
    nf = pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim()")
    ok(T + '(c) big drop without focused input does not shrink', nf == base['appH'], nf)
    ctx.close()

    # (d) orientation change updates height
    ctx, pg = open_live(b)
    base = pg.evaluate(RECTS)
    pg.set_viewport_size({'width': 844, 'height': 390}); pg.wait_for_timeout(300)
    pg.evaluate("() => window.dispatchEvent(new Event('orientationchange'))"); pg.wait_for_timeout(900)
    land = pg.evaluate("() => ({appH: getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim(), ih: innerHeight, nav: document.querySelector('.nav') && document.querySelector('.nav').getBoundingClientRect().bottom})")
    ok(T + '(d) orientation change to landscape updates --app-h', land['appH'] == '%dpx' % land['ih'] and land['ih'] < 844, land)
    pg.set_viewport_size({'width': 390, 'height': 844}); pg.wait_for_timeout(300)
    pg.evaluate("() => window.dispatchEvent(new Event('orientationchange'))"); pg.wait_for_timeout(900)
    port = pg.evaluate(RECTS)
    ok(T + '(d) back to portrait restores --app-h and nav position', port['appH'] == base['appH'] and port['nav'] == base['nav'], [port, base])
    ok(T + 'no page errors', not pg.errs, pg.errs)
    ctx.close()
    b.close()

print('FAILS', len(fails), fails)
sys.exit(1 if fails else 0)
