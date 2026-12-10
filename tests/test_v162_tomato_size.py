# v162 (Frank 12/10 「有跳出來可是我按下去沒有反應」): 抄號 tomato / 小番茄 size chips.
# Bug: after a number was saved with the item locked, itemTargetId points at the saved lot, so tapping a size
# changed that saved lot's size while the chips kept showing the draft size → no visible reaction.
# Checks, with real touch taps (CDP), on Android 412 and iPhone 390 (emulated in Chromium):
#   A. pick 番茄 → tap every size 2L/L/M/S/2S/3S → that chip is selected.
#   B. save a tomato number (auto-save 4 digits, item stays locked) → tap each size → chip selected,
#      the saved lot is NOT changed; the next number is saved with the chosen size.
#      same while typing the next number (partly typed).
#   C. item unlocked, a saved tomato lot selected in the recent row → chips show/edit that lot.
#   D. lot sheet (long-press a recent chip) sheet-size chips → selected + saved on the lot.
#   E. 小番茄 (水果) 大/中/小 after a saved number.
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
TOMATO = ['2L', 'L', 'M', 'S', '2S', '3S']
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:400]), flush=True)
    if not c: fails.append(n)

def open_dev(b, kind, half):
    st = base_state(half, tab='note'); st['autoSave4'] = True
    if kind == 'iphone':
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True, user_agent=IPHONE_UA, service_workers='block')
    else:
        ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(900)
    pg._cdp = ctx.new_cdp_session(pg)
    return pg

def touch(pg, sel, hold=70):
    bb = pg.locator(sel).first.bounding_box()
    x, y = bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
    pg._cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 1}]})
    pg.wait_for_timeout(hold)
    pg._cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    pg.wait_for_timeout(400)

def chip_sel(v, sheet=False):
    return ('.sheet-size' if sheet else '.size-chips:not(.sheet-size)') + ' .size-chip[data-v="%s"]' % v

def state_of(pg):
    return pg.evaluate("""()=>({ds: draftSize, locked: itemLocked,
      on: [...document.querySelectorAll('.size-chips:not(.sheet-size) .size-chip.on')].map(e=>e.dataset.v),
      sheetOn: [...document.querySelectorAll('.sheet-size .size-chip.on')].map(e=>e.dataset.v),
      covered: [...document.querySelectorAll('.size-chips:not(.sheet-size) .size-chip')].filter(c=>{const r=c.getBoundingClientRect(); const e=document.elementFromPoint(r.x+r.width/2, r.y+r.height/2); return !(e && e.closest('.size-chip')===c)}).length,
      lots: state.lots.map(l=>[String(l.number), l.item, l.size || '']), modal: modal && modal.type})""")

def digits(pg, s):
    for d in s: touch(pg, '.keypad [data-act="digit"][data-v="%s"]' % d)

with sync_playwright() as p:
    b = browser(p)
    for kind in ('android412', 'iphone390'):
        T = kind + ': '
        pg = open_dev(b, 'iphone' if kind.startswith('iphone') else 'android', 'afternoon')
        # A. fresh pick
        touch(pg, '.item-btn[data-name="番茄"]')
        s = state_of(pg)
        ok(T + 'A pick 番茄 → size chips shown, M default', s['locked'] and s['on'] == ['M'] and s['covered'] == 0, s)
        for v in TOMATO:
            if v == 'M':
                # M is the default; tapping it again toggles it off (existing behaviour), so choose another first
                touch(pg, chip_sel('L'))
            touch(pg, chip_sel(v))
            s = state_of(pg)
            ok(T + 'A tap %s → selected' % v, s['on'] == [v] and s['ds'] == v, s)
        # B. save a tomato number with the item locked
        digits(pg, '5123')
        s = state_of(pg)
        ok(T + 'B 5123 auto-saved as 番茄 3S, still locked', s['lots'] == [['5123', '番茄', '3S']] and s['locked'], s)
        for v in TOMATO:
            touch(pg, chip_sel(v))
            s = state_of(pg)
            ok(T + 'B after save: tap %s → chip selected, saved lot unchanged' % v, s['on'] == [v] and s['ds'] == v and s['lots'] == [['5123', '番茄', '3S']], s)
        # next number gets the chosen size
        touch(pg, chip_sel('L'))
        digits(pg, '5124')
        s = state_of(pg)
        ok(T + 'B next number 5124 saved with L', s['lots'] == [['5123', '番茄', '3S'], ['5124', '番茄', 'L']], s)
        # partly typed next number
        digits(pg, '51')
        touch(pg, chip_sel('2L'))
        s = state_of(pg)
        ok(T + 'B while typing next (51): tap 2L → chip selected, saved lots unchanged', s['on'] == ['2L'] and s['ds'] == '2L' and [l[2] for l in s['lots']] == ['3S', 'L'], s)
        digits(pg, '25')
        s = state_of(pg)
        ok(T + 'B 5125 saved with 2L', s['lots'][-1] == ['5125', '番茄', '2L'], s)
        # C. unlock, select the saved lot in the recent row → chips edit that lot
        touch(pg, '.item-lock-main')
        touch(pg, '.recent-chip[data-id]')
        s = state_of(pg)
        sel = pg.evaluate("()=>{const l=state.lots.find(x=>x.id===itemTargetId); const c=document.querySelector('.size-chips:not(.sheet-size) .size-chip'); return {num: l && String(l.number), size: l ? (l.size||'') : null, act: c && c.dataset.act, cid: c && c.dataset.id}}")
        ok(T + 'C unlocked + recent lot selected → chips are that lot\'s (set-size) and show its size', not s['locked'] and sel['act'] == 'set-size' and s['on'] == ([sel['size']] if sel['size'] else []), [s, sel])
        pick = 'S' if sel['size'] != 'S' else 'M'
        others_before = pg.evaluate("(n)=>state.lots.filter(x=>String(x.number)!==n).map(x=>x.size||'')", sel['num'])
        touch(pg, chip_sel(pick))
        s2 = state_of(pg)
        lot_after = pg.evaluate("(n)=>{const l=state.lots.find(x=>String(x.number)===n); return l ? (l.size||'') : null}", sel['num'])
        others_after = pg.evaluate("(n)=>state.lots.filter(x=>String(x.number)!==n).map(x=>x.size||'')", sel['num'])
        ok(T + 'C tap %s → chip selected and the selected lot changed (others unchanged)' % pick, s2['on'] == [pick] and lot_after == pick and others_after == others_before, [sel, s2, lot_after])
        # D. lot sheet via long-press on a recent chip
        touch(pg, '.recent-chip[data-id]', hold=750)
        s = state_of(pg)
        ok(T + 'D long-press recent → lot sheet', s['modal'] == 'lot-actions' and pg.locator('.sheet-size .size-chip').count() == 6, s)
        for v in TOMATO:
            touch(pg, chip_sel(v, sheet=True))
            s = state_of(pg)
            lid = pg.evaluate("()=>modal && modal.id")
            lot = pg.evaluate("(id)=>{const l=state.lots.find(x=>x.id===id); return l ? (l.size||'') : null}", lid)
            ok(T + 'D sheet tap %s → selected and saved on the lot' % v, s['sheetOn'] == [v] and lot == v, [s['sheetOn'], lot])
        ok(T + 'no page errors', not pg.errs, pg.errs)
        pg.context.close()

        # E. 小番茄 (水果)
        pg = open_dev(b, 'iphone' if kind.startswith('iphone') else 'android', 'fruit')
        touch(pg, '.item-btn[data-name="小番茄"]')
        for d in '12': touch(pg, '.keypad [data-act="digit"][data-v="%s"]' % d)
        touch(pg, '.keypad [data-act="save"]')
        s = state_of(pg)
        ok(T + 'E 小番茄 saved, locked', s['locked'] and len(s['lots']) == 1 and s['lots'][0][1] == '小番茄', s)
        saved = list(s['lots'])
        for v in ['大', '中', '小']:
            touch(pg, chip_sel(v))
            s = state_of(pg)
            ok(T + 'E after save: tap %s → selected, saved lot unchanged' % v, s['on'] == [v] and s['ds'] == v and s['lots'] == saved, s)
        touch(pg, chip_sel('大'))
        for d in '13': touch(pg, '.keypad [data-act="digit"][data-v="%s"]' % d)
        touch(pg, '.keypad [data-act="save"]')
        s = state_of(pg)
        ok(T + 'E next 小番茄 saved with 大', s['lots'][-1][2] == '大' and len(s['lots']) == 2, s)
        ok(T + 'E no page errors', not pg.errs, pg.errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
