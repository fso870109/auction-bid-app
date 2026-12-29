# v180 (Frank 12/28 approved): 數位批菜板連動 + 從批菜板匯入.
# PIN only in local-only localStorage key ty-auction-bid-order-board-v1, bound to the room at save time.
# Import into 明日預計 with preview (checkbox, 零賣/交貨 toggle, 已匯入 duplicates).
# The order-board API is mocked with page.route; only a fake PIN is used. 全體進度 off.
# Android 412x915 Chromium + iPhone 390 WebKit.
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v180-shots'
KEY = 'ty-auction-bid-order-board-v1'
FAKE_PIN = '246810'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:500]), flush=True)
    if not c: fails.append(n)

def mk_state():
    st = base_state('morning', tab='note')
    st['planItems'] = []
    return st

ITEMS = [
    {"id": "蔥:九層", "row": "蔥", "item": "九層", "qty": 2, "qtyRaw": "2", "unit": "件", "note": "", "updatedAt": "2026-12-28T10:18:31.997Z"},
    {"id": "綜:高麗", "row": "綜", "item": "高麗菜", "qty": 3, "qtyRaw": "3", "unit": "件", "note": "大顆", "updatedAt": "2026-12-28T10:18:31.997Z"},
    {"id": "蔥:蔥", "row": "蔥", "item": "青蔥", "qty": None, "qtyRaw": "半", "unit": "件", "note": "", "updatedAt": "2026-12-28T10:18:31.997Z"},
    {"id": "雜:測試菜", "row": "雜", "item": "測試菜甲", "qty": 1, "qtyRaw": "1", "unit": "件", "note": "", "updatedAt": "2026-12-28T10:18:31.997Z"},
]

class Mock:
    def __init__(self, pg):
        self.calls = []
        self.mode = 'ok'
        self.items = ITEMS
        pg.route('**/order-board.gokidsouting-tw.workers.dev/**', self.handle)
    def handle(self, route, req):
        self.calls.append({'url': req.url, 'pin': req.headers.get('x-pin'), 'method': req.method})
        # Echo the page origin (local http://127.0.0.1:8816 or live) so the browser accepts the mocked response.
        cors = {'Access-Control-Allow-Origin': req.headers.get('origin') or '*', 'Access-Control-Allow-Headers': 'X-Pin, Authorization, Content-Type'}
        if req.method == 'OPTIONS':
            route.fulfill(status=204, headers=cors); return
        m = self.mode
        if m == '404once':
            self.mode = 'ok'
            route.fulfill(status=404, body='Not found', headers=cors); return
        if m == '404':
            route.fulfill(status=404, body='Not found', headers=cors); return
        if m == '401':
            route.fulfill(status=401, content_type='application/json', body=json.dumps({"ok": False, "error": "Unauthorized"}), headers=cors); return
        from urllib.parse import urlparse, parse_qs
        q = parse_qs(urlparse(req.url).query)
        day = (q.get('date') or [''])[0]
        body = {"ok": True, "forDay": day, "boardDate": day[5:].replace('-', '/').lstrip('0').replace('/0', '/'), "updatedAt": "2026-12-28T10:24:22.556Z", "count": len(self.items), "items": self.items}
        route.fulfill(status=200, content_type='application/json', body=json.dumps(body, ensure_ascii=False), headers=cors)

def js(pg, s, arg=None):
    return pg.evaluate(s, arg) if arg is not None else pg.evaluate(s)

def toast_text(pg):
    return js(pg, "()=>{const e=document.getElementById('toast'); return e? (e.textContent||'').trim() : ''}")

def open_settings(pg):
    if not js(pg, "()=>showSettings"):
        pg.locator('.gear-btn[data-act="settings"]').first.tap()
    pg.wait_for_selector('#order-board-settings', timeout=4000); pg.wait_for_timeout(300)

def close_settings(pg):
    if js(pg, "()=>showSettings"):
        pg.locator('.gear-btn[data-act="settings"]').first.tap(); pg.wait_for_timeout(300)

def open_plan(pg):
    close_settings(pg)
    if not js(pg, "()=>planOpen"):
        pg.locator('[data-act="open-plan"]').first.tap()
    pg.wait_for_selector('#plan-screen', timeout=4000); pg.wait_for_timeout(300)

def close_plan(pg):
    if js(pg, "()=>planOpen"):
        pg.locator('.plan-back[data-act="close-plan"]').first.tap(); pg.wait_for_timeout(300)

def cfg(pg):
    return js(pg, "()=>{const r=localStorage.getItem('%s'); return r? JSON.parse(r): null}" % KEY)

def run(pg, T, shots=False):
    mock = Mock(pg)
    # Room codes must be 6 digits or a 22+ char secret, so set the test room names after load.
    js(pg, "()=>{ state.globalProgress=false; state.syncRoom='TESTRM'; render(); }"); pg.wait_for_timeout(300)
    ver = js(pg, "()=>APP_VERSION")
    ok(T + 'version is v180 or later', bool(ver) and ver.startswith('v') and int(ver[1:]) >= 180, ver)
    ok(T + '全體進度 off', js(pg, "()=>state.globalProgress") is False)
    # v184: imports target the next auction day (calendar tomorrow), not 明日預計.
    tomorrow = js(pg, "()=>addDaysIso(calendarDayStr(), 1)")

    # 1. unconfigured: settings shows 未設定, no import button
    open_settings(pg)
    ok(T + 'settings has 數位批菜板連動 section', '數位批菜板連動' in pg.locator('#order-board-settings').inner_text())
    ok(T + 'status 未設定', pg.locator('#ob-status').inner_text().strip() == '未設定', pg.locator('#ob-status').inner_text())
    ok(T + 'PIN input is masked', pg.locator('#ob-pin').get_attribute('type') == 'password')
    ok(T + 'no 清除連動 before configured', pg.locator('[data-act="ob-clear"]').count() == 0)
    close_settings(pg)
    open_plan(pg)
    ok(T + 'unconfigured: 從批菜板匯入 not in DOM', pg.locator('[data-act="ob-import"]').count() == 0)

    # 2. configure PIN in settings while room TESTRM
    close_plan(pg)
    open_settings(pg)
    pg.locator('#ob-pin').fill(FAKE_PIN)
    pg.locator('[data-act="ob-save"]').tap(); pg.wait_for_timeout(400)
    c = cfg(pg)
    ok(T + 'config saved in local-only key', c and c.get('pin') == FAKE_PIN, c and {'boundRoom': c.get('boundRoom')})
    ok(T + 'boundRoom is TESTRM', c and c.get('boundRoom') == 'TESTRM', c and c.get('boundRoom'))
    st_raw = js(pg, "()=>localStorage.getItem('ty-auction-bid-v1') || ''")
    ok(T + 'PIN not in ty-auction-bid-v1', FAKE_PIN not in st_raw)
    ok(T + 'PIN not in state object', FAKE_PIN not in js(pg, "()=>JSON.stringify(state)"))
    keys = js(pg, "()=>Object.keys(localStorage).filter(k=>(localStorage.getItem(k)||'').includes('%s'))" % FAKE_PIN)
    ok(T + 'PIN only stored under the local-only key', keys == [KEY], keys)
    ok(T + 'status 已啟用（綁定房間：TESTRM）', pg.locator('#ob-status').inner_text().strip() == '已啟用（綁定房間：TESTRM）', pg.locator('#ob-status').inner_text())
    ok(T + 'PIN input cleared after save', pg.locator('#ob-pin').input_value() == '')
    ok(T + '清除連動 shown', pg.locator('[data-act="ob-clear"]').count() == 1)
    if shots:
        pg.locator('#order-board-settings').scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOTS, 'android412-settings.png'))

    # 3. import
    close_settings(pg)
    open_plan(pg)
    btn = pg.locator('[data-act="ob-import"]')
    ok(T + 'configured: 從批菜板匯入 visible', btn.count() == 1 and btn.first.is_visible())
    btn.first.tap()
    pg.wait_for_selector('.ob-sheet', timeout=5000); pg.wait_for_timeout(300)
    ok(T + 'one API call', len(mock.calls) == 1, mock.calls)
    ok(T + 'X-Pin header sent', mock.calls and mock.calls[0]['pin'] == FAKE_PIN)
    ok(T + 'request passes ?date=明日', mock.calls and ('date=' + tomorrow) in mock.calls[0]['url'], mock.calls)
    rows = pg.locator('.ob-row')
    ok(T + 'preview shows 4 rows', rows.count() == 4, rows.count())
    names = js(pg, "()=>[...document.querySelectorAll('.ob-row .ob-name')].map(n=>n.childNodes[0].textContent.trim())")
    ok(T + 'catalog-matched names 九層→九層塔, 青蔥→蔥; unknown kept', names == ['九層塔', '高麗菜', '蔥', '測試菜甲'], names)
    purs = js(pg, "()=>[...document.querySelectorAll('.ob-purpose')].map(n=>n.textContent.trim())")
    ok(T + 'default purpose 零賣', purs == ['零賣'] * 4, purs)
    checks = js(pg, "()=>[...document.querySelectorAll('.ob-check')].map(n=>n.classList.contains('on'))")
    ok(T + 'new items default checked', checks == [True] * 4, checks)
    ok(T + 'invalid qty shows qtyRaw note', '原數量 半' in rows.nth(2).inner_text(), rows.nth(2).inner_text())
    ok(T + 'note shown small', '大顆' in rows.nth(1).inner_text())
    head = pg.locator('.ob-sheet').inner_text()
    ok(T + 'header has title and count', '從批菜板匯入' in head and '共 4 項' in head, head[:80])
    if shots:
        pg.screenshot(path=os.path.join(SHOTS, 'android412-preview.png'))
    else:
        pg.screenshot(path=os.path.join(SHOTS, T.split(':')[0] + '-preview.png'))
    # layout: no horizontal overflow, buttons big enough
    lay = js(pg, """()=>{const s=document.querySelector('.ob-sheet'); const r=s.getBoundingClientRect();
        const bs=[...s.querySelectorAll('button')].map(b=>b.getBoundingClientRect());
        return {left:r.left, right:r.right, vw: innerWidth, sw: document.documentElement.scrollWidth, minH: Math.min(...bs.map(b=>b.height)), minW: Math.min(...bs.map(b=>b.width))}}""")
    ok(T + 'sheet fits width', lay['left'] >= -1 and lay['right'] <= lay['vw'] + 1 and lay['sw'] <= lay['vw'] + 1, lay)
    ok(T + 'preview buttons tall enough (>=40px)', lay['minH'] >= 40, lay)
    # toggle row 2 (高麗菜) to 交貨, uncheck row 4 (測試菜甲)
    pg.locator('.ob-purpose').nth(1).tap(); pg.wait_for_timeout(200)
    ok(T + 'toggle → 交貨', pg.locator('.ob-purpose').nth(1).inner_text().strip() == '交貨')
    pg.locator('.ob-check').nth(3).tap(); pg.wait_for_timeout(200)
    ok(T + 'confirm label shows 3', '確認匯入（3 項）' in pg.locator('[data-act="ob-confirm"]').inner_text(), pg.locator('[data-act="ob-confirm"]').inner_text())
    pg.locator('[data-act="ob-confirm"]').tap(); pg.wait_for_timeout(500)
    ok(T + 'modal closed after import', pg.locator('.ob-sheet').count() == 0)
    plans = js(pg, "()=>state.planItems.map(p=>({text:p.text, qty:p.qty, purpose:p.purpose||'retail', forDay:p.forDay, sourceId:p.sourceId, done:p.done}))")
    # Existing behavior, kept in v182: before the cutoff, 明日 items move to 今日.
    # v184: imported items keep forDay = next auction day (no morning promotion).
    stored_day = tomorrow
    ok(T + 'request uses 明日 date', any(('date=' + tomorrow) in c['url'] for c in mock.calls))
    exp = [
        {'text': '九層塔', 'qty': 2, 'purpose': 'retail', 'forDay': stored_day, 'sourceId': 'ob:蔥:九層', 'done': False},
        {'text': '高麗菜', 'qty': 3, 'purpose': 'delivery', 'forDay': stored_day, 'sourceId': 'ob:綜:高麗', 'done': False},
        {'text': '蔥', 'qty': 1, 'purpose': 'retail', 'forDay': stored_day, 'sourceId': 'ob:蔥:蔥', 'done': False},
    ]
    ok(T + 'planItems has exactly the 3 checked items', plans == exp, plans)
    pg.wait_for_timeout(1200)  # saveState writes localStorage soon (debounced)
    ok(T + 'saved planItems in storage', '九層塔' in js(pg, "()=>localStorage.getItem('ty-auction-bid-v1') || ''"))
    ok(T + 'toast 已從批菜板匯入 3 項', '已從批菜板匯入 3 項' in toast_text(pg), toast_text(pg))
    ok(T + 'PIN still not in synced state', FAKE_PIN not in js(pg, "()=>localStorage.getItem('ty-auction-bid-v1') || ''"))

    # 4. import again: duplicates unchecked with 已匯入
    pg.wait_for_timeout(3000)
    pg.locator('[data-act="ob-import"]').first.tap()
    pg.wait_for_selector('.ob-sheet', timeout=5000); pg.wait_for_timeout(300)
    checks = js(pg, "()=>[...document.querySelectorAll('.ob-check')].map(n=>n.classList.contains('on'))")
    dups = js(pg, "()=>[...document.querySelectorAll('.ob-row')].map(n=>!!n.querySelector('.ob-dup'))")
    ok(T + 'already-imported rows unchecked', checks == [False, False, False, True], checks)
    ok(T + 'already-imported rows show 已匯入', dups == [True, True, True, False], dups)
    ok(T + 'confirm shows 1', '確認匯入（1 項）' in pg.locator('[data-act="ob-confirm"]').inner_text())
    pg.locator('.ob-sheet .sheet-actions [data-act="modal-cancel"]').tap()
    try: pg.wait_for_selector('.ob-sheet', state='detached', timeout=5000)
    except Exception: pass
    ok(T + 'cancel closes preview', pg.locator('.ob-sheet').count() == 0)
    ok(T + 'cancel adds nothing', js(pg, "()=>state.planItems.length") == 3)

    # 5. room mismatch blocks before any network call
    js(pg, "()=>{ state.syncRoom='OTHER9'; saveState(); render(); }"); pg.wait_for_timeout(300)
    n0 = len(mock.calls)
    pg.locator('[data-act="ob-import"]').first.tap(); pg.wait_for_timeout(800)
    ok(T + 'mismatch: no preview', pg.locator('.ob-sheet').count() == 0)
    ok(T + 'mismatch: 0 API calls', len(mock.calls) == n0, len(mock.calls) - n0)
    ok(T + 'mismatch: warning toast', '目前房間與批菜板連動綁定的房間不同' in toast_text(pg), toast_text(pg))
    close_plan(pg)
    open_settings(pg)
    ok(T + 'settings highlights mismatch', pg.locator('#ob-mismatch').count() == 1 and 'OTHER9' in pg.locator('#ob-mismatch').inner_text())
    # rebind with empty input keeps PIN, updates boundRoom
    pg.locator('[data-act="ob-save"]').tap(); pg.wait_for_timeout(400)
    c = cfg(pg)
    ok(T + 'rebind keeps PIN and binds OTHER9', c and c.get('pin') == FAKE_PIN and c.get('boundRoom') == 'OTHER9', c and c.get('boundRoom'))
    ok(T + 'mismatch warning gone after rebind', pg.locator('#ob-mismatch').count() == 0)
    js(pg, "()=>{ state.syncRoom='TESTRM'; saveState(); }")
    pg.locator('#ob-pin').fill(FAKE_PIN)
    pg.locator('[data-act="ob-save"]').tap(); pg.wait_for_timeout(400)
    ok(T + 'rebound to TESTRM', (cfg(pg) or {}).get('boundRoom') == 'TESTRM')

    # 6. 404 retry once → success
    close_settings(pg); open_plan(pg)
    mock.mode = '404once'; n0 = len(mock.calls)
    pg.locator('[data-act="ob-import"]').first.tap()
    try:
        pg.wait_for_selector('.ob-sheet', timeout=5000)
    except Exception:
        pass
    pg.wait_for_timeout(300)
    ok(T + '404 retried once and preview opens', pg.locator('.ob-sheet').count() == 1 and len(mock.calls) - n0 == 2, len(mock.calls) - n0)
    if pg.locator('.ob-sheet').count():
        pg.locator('.ob-sheet [data-act="modal-cancel"]').last.tap(); pg.wait_for_timeout(300)
    # 404 twice → error, no crash
    mock.mode = '404'; n0 = len(mock.calls)
    pg.locator('[data-act="ob-import"]').first.tap(); pg.wait_for_timeout(1200)
    ok(T + '404 twice: retried only once', len(mock.calls) - n0 == 2, len(mock.calls) - n0)
    ok(T + '404 twice: error toast, no preview', pg.locator('.ob-sheet').count() == 0 and '失敗' in toast_text(pg), toast_text(pg))
    mock.mode = 'ok'

    # 7. 401
    mock.mode = '401'
    pg.locator('[data-act="ob-import"]').first.tap(); pg.wait_for_timeout(1000)
    ok(T + '401 shows PIN error', '批菜板 PIN 不正確，請到設定重新輸入' in toast_text(pg), toast_text(pg))
    ok(T + '401 no preview', pg.locator('.ob-sheet').count() == 0)
    mock.mode = 'ok'

    # 7b. empty list
    mock.items = []
    pg.locator('[data-act="ob-import"]').first.tap()
    try: pg.wait_for_selector('.ob-sheet', timeout=5000)
    except Exception: pass
    ok(T + 'empty list message', pg.locator('.ob-sheet').count() == 1 and '批菜板目前沒有單位為「件」的品項' in pg.locator('.ob-sheet').inner_text())
    if pg.locator('.ob-sheet').count():
        pg.locator('.ob-sheet [data-act="modal-cancel"]').last.tap(); pg.wait_for_timeout(300)
    mock.items = ITEMS

    # 8. clear config → button disappears
    close_plan(pg); open_settings(pg)
    pg.locator('[data-act="ob-clear"]').tap(); pg.wait_for_timeout(400)
    ok(T + 'config cleared', cfg(pg) is None)
    ok(T + 'status back to 未設定', pg.locator('#ob-status').inner_text().strip() == '未設定')
    close_settings(pg); open_plan(pg)
    ok(T + 'after clear: button gone', pg.locator('[data-act="ob-import"]').count() == 0)
    ok(T + 'imported plan items remain', js(pg, "()=>state.planItems.length") == 3)
    ok(T + 'no page errors', not pg.errs, pg.errs)

os.makedirs(SHOTS, exist_ok=True)
with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(mk_state(), ensure_ascii=False)))
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    run(pg, 'android412: ', shots=True)
    b.close()
    wb = p.webkit.launch()
    pg = open_wk(wb, p, mk_state(), url=APP)
    run(pg, 'iphone390-webkit: ')
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
