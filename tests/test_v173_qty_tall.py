# v174: counts are shifted to start at the 40 px threshold (×2 40–64, ×3 64–88 ...), 24 px per step on a tall screen.
# v173: on a tall screen a lot with >= 704 px above the finger keeps the old 24 px per step (same feel as v167).
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_v173_speed_step.py')).read()
exec(src[:src.index("with sync_playwright() as p:")].replace("from h import *", ""))
with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 1400}, device_scale_factor=2, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg._cdp = ctx.new_cdp_session(pg)
    pg.evaluate("()=>{ state.globalProgress=false; render(); }"); pg.wait_for_timeout(300)
    # find a lot whose centre is at >= 704 px
    ids = pg.evaluate("()=>[...document.querySelectorAll('.live-col[data-id=\"m1\"] .lot-cell')].map(c=>c.dataset.id)")
    pick = None
    for i in ids:
        bb = pg.locator(cell(i)).first.bounding_box()
        cy = bb['y'] + bb['height'] / 2
        if cy >= 704 and cy < 1300: pick = (i, bb['x'] + bb['width'] / 2, cy)
    ok('tall 412x1400: a lot with >= 704 px above exists', pick is not None, ids)
    if pick:
        i, x, y = pick
        tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
        move_to(pg, x, y, x, y - 120, 6); b1 = badge(pg)
        move_to(pg, x, y - 120, x, y - 264, 6); b2 = badge(pg)
        move_to(pg, x, y - 264, x, y - 144, 5); b3 = badge(pg)
        tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok('tall: lot %s at y %.0f up 120 → ×5 (v174: early counts measured from the 40 px threshold, ×5 = 112–136)' % (i, y), b1 == '×5', b1)
        ok('tall: up 264 → ×11 (v174: 24 px per step from the 40 px threshold)', b2 == '×11', b2)
        ok('tall: back down to 144 → ×6 (v174)', b3 == '×6', b3)
    # top lot on the tall screen still reaches ×30
    reset_lots(pg)
    x, y = cell_center(pg, cell('L00'), 0.05)
    tch(pg, 'touchStart', x, y); pg.wait_for_timeout(450)
    move_to(pg, x, y, x, 2, 12); bt = badge(pg)
    tch(pg, 'touchEnd'); pg.wait_for_timeout(450)
    ok('tall: top lot (start y %.0f) to the top edge → ×30' % y, bt == '×30', bt)
    ok('no page errors', not pg.errs, pg.errs)
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
