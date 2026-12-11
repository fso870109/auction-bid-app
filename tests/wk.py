# v168: real-WebKit (Playwright webkit, iPhone descriptor, hasTouch/isMobile) helpers.
# Playwright's WebKit has no touch-move API, so touches are dispatched as real TouchEvent objects
# (document.createTouch / createTouchList) to the element under the finger, exactly as iOS does:
# every later touchmove/touchend of the same touch goes to the ORIGINAL element, even if it was removed.
import json, time, os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
JS = """
window.__T = {target:null, id:1};
window.__tdisp = (type, x, y) => {
  const T = window.__T;
  if (type === 'touchstart') T.target = document.elementFromPoint(x, y);
  const t = T.target; if (!t) return 'notarget';
  const mk = () => document.createTouch(window, t, T.id, x, y, x, y);
  const L = (a) => document.createTouchList(...a);
  const list = type === 'touchend' ? L([]) : L([mk()]);
  const ev = new TouchEvent(type, {bubbles: true, cancelable: true, composed: true, touches: list, targetTouches: list, changedTouches: type==='touchend' ? L([mk()]) : list});
  t.dispatchEvent(ev);
  return [t.isConnected, ev.defaultPrevented];
};
"""
def open_wk(b, p, st, url=None, device='iPhone 14', h=844, standalone=False):
    dev = dict(p.devices[device]); dev['viewport'] = {'width': 390, 'height': h}
    ctx = b.new_context(**dev, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    if standalone:
        pg.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true});")
    pg.goto((url or APP) + '?w=%d' % (time.time() * 1000), wait_until='domcontentloaded'); pg.wait_for_timeout(1200)
    pg.evaluate(JS)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(300)
    return pg
def tch(pg, typ, x=0, y=0): return pg.evaluate("([t,x,y])=>__tdisp(t,x,y)", [typ, x, y])
def hold(pg, x, y, ms=500):
    tch(pg, 'touchstart', x, y); pg.wait_for_timeout(ms)
def move(pg, x, y, nx, ny, steps=8, wait=25):
    r = None
    for i in range(1, steps + 1):
        r = tch(pg, 'touchmove', x + (nx - x) * i / steps, y + (ny - y) * i / steps); pg.wait_for_timeout(wait)
    pg.wait_for_timeout(80); return r
def lift(pg, x, y): r = tch(pg, 'touchend', x, y); pg.wait_for_timeout(450); return r
def ctr(pg, sel, scroll=True):
    if scroll: pg.locator(sel).first.scroll_into_view_if_needed()
    bb = pg.locator(sel).first.bounding_box()
    return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
