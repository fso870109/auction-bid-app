# v183: LINE訂單連動 + 從LINE訂單匯入 (confirmed 蔬菜批發系統 orders, lines in 箱/件, default 交貨).
# PIN only in local-only localStorage key ty-auction-bid-line-orders-v1, bound to the room at save time.
# Feed API mocked with page.route; only a fake PIN is used. 全體進度 off.
# Android 412 Chromium + iPhone 390 WebKit, morning (09:00) and evening (18:00) clocks.
import sys, os, json, datetime
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v183'
KEY = 'ty-auction-bid-line-orders-v1'
OBKEY = 'ty-auction-bid-order-board-v1'
FAKE_PIN = '112233'
EXPECT_VERSION = os.environ.get('EXPECT_VERSION', '')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:500]), flush=True)
    if not c: fails.append(n)

ITEMS = [
    {'id': 'd:i1', 'item': '高麗菜', 'qty': 3, 'unit': '件', 'restaurants': ['吉品手工水餃', '碳烤吐司'], 'orderIds': ['o1', 'o2']},
    {'id': 'd:i2', 'item': '紅蘿蔔', 'qty': 1, 'unit': '件', 'restaurants': ['吉品手工水餃'], 'orderIds': ['o1']},
    {'id': 'd:i3', 'item': '美生菜', 'qty': 3, 'unit': '箱/件', 'unitDetail': '1箱+2件', 'restaurants': ['碳烤吐司', '拉亞漢堡'], 'orderIds': ['o2', 'o3']},
    {'id': 'd:i4', 'item': '韭菜', 'qty': 0.5, 'unit': '件', 'restaurants': ['美芝城'], 'orderIds': ['o4']},
]

class Mock:
    def __init__(self, pg):
        self.calls = []; self.mode = 'ok'; self.items = ITEMS
        pg.route('**/veg-delivery-feed.gokidsouting-tw.workers.dev/**', self.handle)
    def handle(self, route, req):
        self.calls.append({'url': req.url, 'pin': req.headers.get('x-pin'), 'method': req.method})
        cors = {'Access-Control-Allow-Origin': req.headers.get('origin') or '*', 'Access-Control-Allow-Headers': 'X-Pin, Authorization, Content-Type'}
        if req.method == 'OPTIONS':
            route.fulfill(status=204, headers=cors); return
        m = self.mode
        if m == '404once':
            self.mode = 'ok'; route.fulfill(status=404, body='Not found', headers=cors); return
        if m == '404':
            route.fulfill(status=404, body='Not found', headers=cors); return
        if m == '401':
            route.fulfill(status=401, content_type='application/json', body=json.dumps({'ok': False, 'error': 'Unauthorized'}), headers=cors); return
        day = (parse_qs(urlparse(req.url).query).get('date') or [''])[0]
        route.fulfill(status=200, content_type='application/json', headers=cors,
                      body=json.dumps({'ok': True, 'forDay': day, 'count': len(self.items), 'items': self.items}, ensure_ascii=False))

def js(pg, s, arg=None):
    return pg.evaluate(s, arg) if arg is not None else pg.evaluate(s)
def toast_text(pg):
    return js(pg, "()=>{const e=document.getElementById('toast'); return e? (e.textContent||'').trim() : ''}")
def open_settings(pg):
    if not js(pg, "()=>showSettings"):
        pg.locator('.gear-btn[data-act="settings"]').first.tap()
    pg.wait_for_selector('#line-orders-settings', timeout=4000); pg.wait_for_timeout(300)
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
def close_sheet(pg):
    if pg.locator('.lo-sheet').count():
        pg.locator('.lo-sheet [data-act="modal-cancel"]').last.tap(); pg.wait_for_timeout(300)
def rows_of(pg):
    return js(pg, """()=>[...document.querySelectorAll('.lo-sheet .ob-row')].map(r=>({name:r.querySelector('.ob-name').childNodes[0].textContent.trim(),
      qty:r.querySelector('.ob-qty').textContent.trim(), note:(r.querySelector('.ob-note')||{}).textContent||'', dup:!!r.querySelector('.ob-dup'),
      checked:r.querySelector('.ob-check').classList.contains('on'), purpose:r.querySelector('.ob-purpose').textContent.trim()}))""")

def run(b, p, iphone, hour, shots=False):
    T = ('iphone390-webkit' if iphone else 'android412') + ' %02d:00: ' % hour
    cal = datetime.date.today()
    market = cal + datetime.timedelta(days=1 if hour >= 15 else 0)
    today = market.isoformat()
    tomorrow = (market + datetime.timedelta(days=1)).isoformat()
    nextday = (cal + datetime.timedelta(days=1)).isoformat()  # v184 next auction day
    st = base_state('morning', tab='note'); st['day'] = today; st['planItems'] = []
    if iphone:
        dev = dict(p.devices['iPhone 14']); dev['viewport'] = {'width': 390, 'height': 844}
        ctx = b.new_context(**dev, service_workers='block', timezone_id='Asia/Taipei')
    else:
        ctx = b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.625, is_mobile=True, has_touch=True, service_workers='block', timezone_id='Asia/Taipei')
    ctx.add_init_script("""(()=>{const R=Date;const d=new R(%d,%d,%d,%d,0,0);const off=d.getTime()-R.now();
class F extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}}
window.Date=F;})();""" % (cal.year, cal.month - 1, cal.day, hour))
    ctx.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    mock = Mock(pg)
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    js(pg, "()=>{ state.globalProgress=false; state.syncRoom='TESTRM'; state.planItems=[]; render(); }"); pg.wait_for_timeout(300)
    ver = js(pg, "()=>APP_VERSION")
    ok(T + 'version is v183 or later', bool(ver) and ver[0] == 'v' and int(ver[1:]) >= 183 and (not EXPECT_VERSION or ver == EXPECT_VERSION), ver)
    ok(T + '全體進度 off', js(pg, "()=>state.globalProgress") is False)
    ok(T + 'clock: 明日預計 date', js(pg, "()=>planTargetDay('tomorrow')") == tomorrow, js(pg, "()=>[todayStr(),planTargetDay('tomorrow')]"))

    # mapping
    mp = js(pg, "()=>({a:lineOrdersPlanText('紅蘿蔔'),b:lineOrdersPlanText('美生菜'),c:lineOrdersPlanText('高麗菜'),d:lineOrdersPlanText('大陸妹'),grid:[...orderBoardGridEntries().labels].includes('胡蘿蔔')})")
    ok(T + 'mapping 紅蘿蔔→胡蘿蔔, 美生菜 stays 美生菜', mp['a'] == '胡蘿蔔' and mp['b'] == '美生菜' and mp['c'] == '高麗菜' and mp['d'] == '大陸妹' and mp['grid'], mp)
    csp = js(pg, "()=>{const m=document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]');return m?m.content:''}")
    ok(T + 'CSP connect-src allows feed worker', 'https://veg-delivery-feed.gokidsouting-tw.workers.dev' in csp.split('connect-src')[1].split(';')[0] if 'connect-src' in csp else False)

    # 1. unconfigured
    open_settings(pg)
    ok(T + 'settings has LINE訂單連動 section', 'LINE訂單連動' in pg.locator('#line-orders-settings').inner_text())
    ok(T + 'status 未設定', pg.locator('#lo-status').inner_text().strip() == '未設定')
    ok(T + 'PIN input masked', pg.locator('#lo-pin').get_attribute('type') == 'password')
    close_settings(pg); open_plan(pg)
    ok(T + 'unconfigured: no 從LINE訂單匯入 button', pg.locator('[data-act="lo-import"]').count() == 0)

    # 2. configure
    close_plan(pg); open_settings(pg)
    pg.locator('#lo-pin').fill(FAKE_PIN)
    pg.locator('[data-act="lo-save"]').tap(); pg.wait_for_timeout(400)
    c = cfg(pg)
    ok(T + 'config saved with boundRoom TESTRM', c and c.get('pin') == FAKE_PIN and c.get('boundRoom') == 'TESTRM', c and c.get('boundRoom'))
    keys = js(pg, "()=>Object.keys(localStorage).filter(k=>(localStorage.getItem(k)||'').includes('%s'))" % FAKE_PIN)
    ok(T + 'PIN only under local-only key', keys == [KEY], keys)
    ok(T + 'PIN not in synced state', FAKE_PIN not in js(pg, "()=>JSON.stringify(state)") and FAKE_PIN not in js(pg, "()=>localStorage.getItem('ty-auction-bid-v1')||''"))
    ok(T + 'status 已啟用（綁定房間：TESTRM）', pg.locator('#lo-status').inner_text().strip() == '已啟用（綁定房間：TESTRM）', pg.locator('#lo-status').inner_text())
    ok(T + '批菜板連動 untouched', js(pg, "()=>localStorage.getItem('%s')" % OBKEY) is None)
    if shots:
        pg.locator('#line-orders-settings').scroll_into_view_if_needed(); pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOTS, 'android412-settings.png'))

    # 3. import preview
    close_settings(pg); open_plan(pg)
    btn = pg.locator('[data-act="lo-import"]')
    ok(T + 'configured: 從LINE訂單匯入 visible', btn.count() == 1 and btn.first.is_visible() and '從LINE訂單匯入' in btn.first.inner_text())
    btn.first.tap()
    pg.wait_for_selector('.lo-sheet', timeout=5000); pg.wait_for_timeout(300)
    ok(T + 'one API call with X-Pin', len(mock.calls) == 1 and mock.calls[0]['pin'] == FAKE_PIN, mock.calls)
    ok(T + 'request passes ?date=明日預計 date', mock.calls and ('date=' + nextday) in mock.calls[0]['url'], mock.calls)  # v184: next auction day
    rows = rows_of(pg)
    ok(T + 'preview 4 rows mapped', [r['name'] for r in rows] == ['高麗菜', '胡蘿蔔', '美生菜', '韭菜'], rows)
    ok(T + 'default purpose 交貨', [r['purpose'] for r in rows] == ['交貨'] * 4, rows)
    ok(T + 'all checked initially', all(r['checked'] for r in rows), rows)
    ok(T + 'restaurant names in note', rows[0]['note'].startswith('吉品手工水餃、碳烤吐司'), rows[0])
    ok(T + 'mapped original name in note', 'LINE訂單：紅蘿蔔' in rows[1]['note'], rows[1])
    ok(T + 'mixed 箱/件 kept in note', '1箱+2件' in rows[2]['note'] and '碳烤吐司、拉亞漢堡' in rows[2]['note'], rows[2])
    ok(T + 'fractional qty rounded, original noted', rows[3]['qty'] == '×1' and '原數量 0.5' in rows[3]['note'], rows[3])
    head = pg.locator('.lo-sheet').inner_text()
    ok(T + 'header title + 明日預計 date + count', '從LINE訂單匯入' in head and nextday in head and '共 4 項' in head, head[:100])  # v184
    pg.screenshot(path=os.path.join(SHOTS, T.split(':')[0] + '-preview.png'))
    lay = js(pg, """()=>{const s=document.querySelector('.lo-sheet'); const r=s.getBoundingClientRect();
      const bs=[...s.querySelectorAll('button')].map(b=>b.getBoundingClientRect());
      return {left:r.left,right:r.right,vw:innerWidth,sw:document.documentElement.scrollWidth,minH:Math.min(...bs.map(b=>b.height))}}""")
    ok(T + 'sheet fits width', lay['left'] >= -1 and lay['right'] <= lay['vw'] + 1 and lay['sw'] <= lay['vw'] + 1, lay)
    ok(T + 'buttons tall enough', lay['minH'] >= 40, lay)

    # toggle 胡蘿蔔 to 零賣, uncheck 韭菜
    pg.locator('.lo-sheet .ob-purpose').nth(1).tap(); pg.wait_for_timeout(200)
    ok(T + 'toggle → 零賣', pg.locator('.lo-sheet .ob-purpose').nth(1).inner_text().strip() == '零賣')
    pg.locator('.lo-sheet .ob-check').nth(3).tap(); pg.wait_for_timeout(200)
    ok(T + 'confirm label 3', '確認匯入（3 項）' in pg.locator('[data-act="lo-confirm"]').inner_text())
    pg.locator('[data-act="lo-confirm"]').tap(); pg.wait_for_timeout(500)
    ok(T + 'sheet closed', pg.locator('.lo-sheet').count() == 0)
    plans = js(pg, "()=>state.planItems.map(p=>({text:p.text,qty:p.qty,purpose:p.purpose,forDay:p.forDay,sourceId:p.sourceId,done:p.done}))")
    stored = nextday  # v184: next auction day, kept (no morning promotion)
    exp = [
        {'text': '高麗菜', 'qty': 3, 'purpose': 'delivery', 'forDay': stored, 'sourceId': 'line:' + nextday + ':高麗菜', 'done': False},
        {'text': '胡蘿蔔', 'qty': 1, 'purpose': 'retail', 'forDay': stored, 'sourceId': 'line:' + nextday + ':胡蘿蔔', 'done': False},
        {'text': '美生菜', 'qty': 3, 'purpose': 'delivery', 'forDay': stored, 'sourceId': 'line:' + nextday + ':美生菜', 'done': False},
    ]
    ok(T + 'planItems: 3 checked rows, purpose, sourceId line:<明日>:<name>', plans == exp, plans)
    ok(T + 'toast 已從LINE訂單匯入 3 項', '已從LINE訂單匯入 3 項' in toast_text(pg), toast_text(pg))

    # 4. re-import: duplicates (morning: items moved to today)
    pg.wait_for_timeout(1500)
    pg.locator('[data-act="lo-import"]').first.tap()
    pg.wait_for_selector('.lo-sheet', timeout=5000); pg.wait_for_timeout(300)
    rows = rows_of(pg)
    ok(T + 're-import: imported rows marked 已匯入 and unchecked', [r['dup'] for r in rows] == [True, True, True, False] and [r['checked'] for r in rows] == [False, False, False, True], rows)
    close_sheet(pg)
    ok(T + 'cancel adds nothing', js(pg, "()=>state.planItems.length") == 3)

    # 4b. dedupe rules directly
    rules = js(pg, """(x)=>{
      const saved=state.planItems; const [today,tomorrow]=x;
      const mk=(o)=>Object.assign({id:'t'+Math.random(),text:'高麗菜',forDay:tomorrow,done:false,sourceId:'line:'+tomorrow+':高麗菜'},o);
      const check=(items,text,sid)=>{state.planItems=items;return lineOrdersAlreadyImported(text,sid,tomorrow)};
      const out={
        sameDay:check([mk({})],'高麗菜','line:'+tomorrow+':高麗菜'),
        movedToday:check([mk({forDay:today})],'高麗菜','line:'+tomorrow+':高麗菜'),
        todayByName:check([mk({forDay:today,sourceId:'line:'+today+':高麗菜'})],'高麗菜','line:'+tomorrow+':高麗菜'),
        doneIgnored:!check([mk({done:true})],'高麗菜','line:'+tomorrow+':高麗菜'),
        obSourceNotLine:check([mk({sourceId:'ob:x'})],'高麗菜','line:'+tomorrow+':高麗菜'),
        otherDay:!check([mk({forDay:'2099-01-01'})],'高麗菜','line:'+tomorrow+':高麗菜'),
      };
      state.planItems=saved; return out; }""", [today, tomorrow])
    ok(T + 'dedupe rules', rules == {'sameDay': True, 'movedToday': True, 'todayByName': True, 'doneIgnored': True, 'obSourceNotLine': False, 'otherDay': True}, rules)

    # 5. room mismatch blocks before network
    js(pg, "()=>{ state.syncRoom='OTHER9'; saveState(); render(); }"); pg.wait_for_timeout(300)
    n0 = len(mock.calls)
    pg.locator('[data-act="lo-import"]').first.tap(); pg.wait_for_timeout(800)
    ok(T + 'mismatch: no preview, 0 calls, warning', pg.locator('.lo-sheet').count() == 0 and len(mock.calls) == n0 and '目前房間與LINE訂單連動綁定的房間不同' in toast_text(pg), toast_text(pg))
    close_plan(pg); open_settings(pg)
    ok(T + 'settings shows mismatch', pg.locator('#lo-mismatch').count() == 1 and 'OTHER9' in pg.locator('#lo-mismatch').inner_text())
    pg.locator('[data-act="lo-save"]').tap(); pg.wait_for_timeout(400)
    c = cfg(pg)
    ok(T + 'rebind keeps PIN, binds OTHER9', c and c.get('pin') == FAKE_PIN and c.get('boundRoom') == 'OTHER9', c and c.get('boundRoom'))
    js(pg, "()=>{ state.syncRoom='TESTRM'; saveState(); }")
    pg.locator('[data-act="lo-save"]').tap(); pg.wait_for_timeout(400)
    ok(T + 'rebound TESTRM', (cfg(pg) or {}).get('boundRoom') == 'TESTRM')

    # 6. 404 retry
    close_settings(pg); open_plan(pg)
    mock.mode = '404once'; n0 = len(mock.calls)
    pg.locator('[data-act="lo-import"]').first.tap()
    try: pg.wait_for_selector('.lo-sheet', timeout=5000)
    except Exception: pass
    pg.wait_for_timeout(300)
    ok(T + '404 retried once, preview opens', pg.locator('.lo-sheet').count() == 1 and len(mock.calls) - n0 == 2, len(mock.calls) - n0)
    close_sheet(pg)
    mock.mode = '404'; n0 = len(mock.calls)
    pg.locator('[data-act="lo-import"]').first.tap(); pg.wait_for_timeout(1200)
    ok(T + '404 twice: retried only once, error toast', len(mock.calls) - n0 == 2 and pg.locator('.lo-sheet').count() == 0 and '失敗' in toast_text(pg), toast_text(pg))
    mock.mode = 'ok'

    # 7. 401
    mock.mode = '401'
    pg.locator('[data-act="lo-import"]').first.tap(); pg.wait_for_timeout(1000)
    ok(T + '401 PIN error', 'LINE訂單 PIN 不正確，請到設定重新輸入' in toast_text(pg) and pg.locator('.lo-sheet').count() == 0, toast_text(pg))
    mock.mode = 'ok'

    # 7b empty
    mock.items = []
    pg.locator('[data-act="lo-import"]').first.tap()
    try: pg.wait_for_selector('.lo-sheet', timeout=5000)
    except Exception: pass
    ok(T + 'empty message', pg.locator('.lo-sheet').count() == 1 and 'LINE訂單目前沒有單位為「箱」或「件」的品項' in pg.locator('.lo-sheet').inner_text())
    close_sheet(pg)
    mock.items = ITEMS

    # 8. 批菜板 import still works alongside (button present only if configured)
    ok(T + '批菜板 button hidden when 批菜板 not configured', pg.locator('[data-act="ob-import"]').count() == 0)

    # 9. clear
    close_plan(pg); open_settings(pg)
    pg.locator('[data-act="lo-clear"]').tap(); pg.wait_for_timeout(400)
    ok(T + 'cleared', cfg(pg) is None and pg.locator('#lo-status').inner_text().strip() == '未設定')
    close_settings(pg); open_plan(pg)
    ok(T + 'button gone after clear; imported items remain', pg.locator('[data-act="lo-import"]').count() == 0 and js(pg, "()=>state.planItems.length") == 3)
    ok(T + 'no page errors', not errs, errs)
    ctx.close()

os.makedirs(SHOTS, exist_ok=True)
with sync_playwright() as p:
    b = browser(p)
    for h in (9, 18): run(b, p, False, h, shots=(h == 18))
    b.close()
    wb = p.webkit.launch()
    for h in (9, 18): run(wb, p, True, h)
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
