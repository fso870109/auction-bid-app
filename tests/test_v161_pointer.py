# v161: long-press ＋/− via POINTER events (mouse / non-touch path) and via touch: no bump after the hold.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:300]), flush=True)
    if not c: fails.append(n)
def phone(b):
    st = base_state('morning', tab='live')
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(900)
    pg.evaluate("()=>{ setProgress('m1',1100,'morning'); render(); }"); pg.wait_for_timeout(200)
    return pg
def info(pg): return pg.evaluate("()=>{const i=machineRateInfo('m1','morning'); return [i.rate, i.src]}")
def cur(pg): return pg.evaluate("()=>currentOf('m1','morning')")
PLUS = '.live-col[data-id="m1"] .cur-step[data-d="1"]'
MINUS = '.live-col[data-id="m1"] .cur-step[data-d="-1"]'
def cen(pg, s):
    bb = pg.locator(s).first.bounding_box(); return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
with sync_playwright() as p:
    b = browser(p)
    pg = phone(b)
    # mouse (pointer) long press on ＋
    x, y = cen(pg, PLUS); c0 = cur(pg)
    pg.mouse.move(x, y); pg.mouse.down(); pg.wait_for_timeout(700); pg.mouse.up(); pg.wait_for_timeout(400)
    ok('mouse long-press ＋ → 5 手動 (v173: hold step 1)', info(pg) == [5, 'manual'], info(pg))
    ok('mouse long-press ＋ does not bump 進度', cur(pg) == c0, [c0, cur(pg)])
    # mouse short click ＋
    c0 = cur(pg); pg.mouse.click(x, y); pg.wait_for_timeout(400)
    ok('mouse click ＋ → 進度 +1', cur(pg) == c0 + 1, [c0, cur(pg)])
    ok('mouse click ＋ does not change speed', info(pg) == [5, 'manual'], info(pg))
    # mouse long press −
    xm, ym = cen(pg, MINUS); c0 = cur(pg)
    pg.mouse.move(xm, ym); pg.mouse.down(); pg.wait_for_timeout(700); pg.mouse.up(); pg.wait_for_timeout(400)
    ok('mouse long-press − → 4.0 手動, 進度 unchanged', info(pg) == [4.0, 'manual'] and cur(pg) == c0, [info(pg), c0, cur(pg)])
    # keyboard activation (Enter) is a normal bump
    c0 = cur(pg); pg.locator(PLUS).focus(); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    ok('keyboard Enter on ＋ → 進度 +1 (not treated as hold)', cur(pg) == c0 + 1, [c0, cur(pg)])
    # 現在 number long-press with mouse → 起點
    pg.evaluate("()=>{modal=null; render();}"); pg.wait_for_timeout(200)
    xn, yn = cen(pg, '.live-col[data-id="m1"] .cur-now-num')
    pg.mouse.move(xn, yn); pg.mouse.down(); pg.wait_for_timeout(700); pg.mouse.up(); pg.wait_for_timeout(400)
    ok('mouse long-press 現在 → 起點', pg.evaluate("()=>modal && modal.type") == 'set-start', pg.evaluate("()=>modal && modal.type"))
    ok('no page errors', not pg.errs, pg.errs)
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
