# v170 (Frank 12/16 05:54 screen recording): on iPhone a long press on a lot lifted a semi-transparent copy
# of the lot (iOS native drag-and-drop), stealing the touch from the hold gestures. Check that every gesture
# element (lot cells and children, item buttons, 台 headers, sheet controls, nav...) is draggable="false",
# has -webkit-user-drag: none (WebKit only; Chromium does not implement it) and that dragstart / selectstart /
# contextmenu starting on it are cancelled. Chromium (Android 412 + iPhone UA 390) and real WebKit (iPhone 14).
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import base_state, browser
from playwright.sync_api import sync_playwright
import wk
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:500]), flush=True)
    if not c: fails.append(n)

def live_state():
    st = base_state('morning', tab='live'); d = st['day']; st['globalProgress'] = False
    lots = [{"id": "L%d" % i, "day": d, "half": "morning", "machineId": "m1", "number": 1012 + i * 3, "item": "大白菜" if i % 2 == 0 else "番茄", "size": "M", "status": "pending", "priority": "watch", "qty": 1 if i else 3, "createdAt": i} for i in range(6)]
    lots.append({"id": "R0", "day": d, "half": "morning", "machineId": "m2", "number": 2729, "item": "番茄", "size": "M", "status": "pending", "priority": "watch", "qty": 1, "createdAt": 20})
    st['lots'] = lots; return st

PROBE = """(sels) => {
  const out = {};
  for (const s of sels) {
    const els = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length);
    if (!els.length) { out[s] = null; continue; }
    const bad = [];
    for (const el of els.slice(0, 6)) {
      for (const n of [el, ...el.querySelectorAll('*')]) {
        const cs = getComputedStyle(n);
        const drag = n.getAttribute('draggable');
        const ud = cs.webkitUserDrag;
        const us = cs.webkitUserSelect || cs.userSelect;
        const ev = {};
        for (const t of ['dragstart', 'selectstart', 'contextmenu']) {
          const e = new Event(t, {bubbles: true, cancelable: true});
          n.dispatchEvent(e); ev[t] = e.defaultPrevented;
        }
        if (drag !== 'false' || (ud !== undefined && ud !== 'none') || us !== 'none' || !ev.dragstart || !ev.selectstart || !ev.contextmenu)
          bad.push([n.tagName + '.' + (n.className && n.className.baseVal === undefined ? String(n.className).slice(0, 30) : ''), drag, ud, us, ev]);
      }
    }
    out[s] = {n: els.length, bad: bad.slice(0, 3)};
  }
  return out;
}"""
LIVE_SELS = ['.lot-cell', '.live-col-head', '.live-col-list', '.nav', '.live-col .cur-step', '.live-col .hold-btn']
NOTE_SELS = ['.note-screen .item-btn']
SHEET_SELS = ['.action-sheet', '.action-sheet .action-btn']

def check(pg, T, sels):
    r = pg.evaluate(PROBE, sels)
    for s in sels:
        v = r[s]
        ok(T + 'found ' + s, v and v['n'] > 0, v)
        if v: ok(T + s + ': draggable=false, no native drag, no select, dragstart/selectstart/contextmenu cancelled (element + children)', not v['bad'], v)

def run(pg, T):
    ok(T + 'version >= v170', int(pg.evaluate('APP_VERSION')[1:]) >= 170, pg.evaluate('APP_VERSION'))
    check(pg, T, LIVE_SELS)
    # hold a lot -> sheet, check sheet controls
    pg.evaluate("()=>{openLotActions('R0');}"); pg.wait_for_timeout(900)
    check(pg, T, SHEET_SELS)
    pg.evaluate("()=>{modal=null; state.tab='note'; render();}"); pg.wait_for_timeout(900)
    check(pg, T, NOTE_SELS)
    # a cell added later (dynamic render) is marked too
    pg.evaluate("()=>{state.tab='live'; state.lots.push({id:'NEW1', day: state.day, half:'morning', machineId:'m3', number:3501, item:'朝天椒', status:'pending', priority:'watch', qty:1, createdAt: 99}); render();}"); pg.wait_for_timeout(1200)
    ok(T + 'newly rendered lot cell is draggable=false', pg.evaluate("()=>{const c=document.querySelector('.lot-cell[data-id=\"NEW1\"]'); return c && c.getAttribute('draggable')==='false' && [...c.querySelectorAll('*')].every(n=>n.getAttribute('draggable')==='false')}"), pg.evaluate("()=>{const c=document.querySelector('.lot-cell[data-id=\"NEW1\"]'); return c && [c.outerHTML.slice(0,200)]}"))
    ok(T + 'no draggable=true anywhere', pg.evaluate("()=>!document.querySelector('[draggable=\"true\"]')"))
    ok(T + 'no page errors', not pg.errs, pg.errs)

with sync_playwright() as p:
    b = browser(p)
    for w, hgt in ((412, 915), (390, 844)):
        ctx = b.new_context(viewport={'width': w, 'height': hgt}, is_mobile=True, has_touch=True, service_workers='block')
        pg = ctx.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
        pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(live_state(), ensure_ascii=False)))
        pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
        pg.evaluate("()=>{state.globalProgress=false; render();}"); pg.wait_for_timeout(400)
        run(pg, 'chromium-%d: ' % w)
        ctx.close()
    b.close()
    b = p.webkit.launch()
    for mode in (False, True):
        pg = wk.open_wk(b, p, live_state(), url=APP, standalone=mode)
        run(pg, 'webkit-%s: ' % ('standalone' if mode else 'safari'))
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
