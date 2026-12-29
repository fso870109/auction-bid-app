# v184: 從LINE訂單匯入 / 從批菜板匯入 target the NEXT AUCTION DAY (delivery day):
# before the 15:00 cutoff = calendar tomorrow (明日預計); after it = todayStr() (今日預計).
# Mocked APIs, fake PIN, 全體進度 off. Android 412 Chromium + iPhone 390 WebKit, 09:00 and 18:00.
import sys, os, json, datetime
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
FAKE_PIN = '112233'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:500]), flush=True)
    if not c: fails.append(n)

LINE_ITEMS = [
    {'id': 'd:1', 'item': '牛番茄', 'qty': 1, 'unit': '箱', 'restaurants': ['美而美']},
    {'id': 'd:2', 'item': '茄子', 'qty': 1, 'unit': '件', 'restaurants': ['育賢自助餐']},
    {'id': 'd:3', 'item': '高麗菜', 'qty': 1, 'unit': '件', 'restaurants': ['育賢自助餐']},
    {'id': 'd:4', 'item': '洋蔥', 'qty': 1, 'unit': '件', 'restaurants': ['育賢自助餐']},
    {'id': 'd:5', 'item': '紅蘿蔔', 'qty': 1, 'unit': '件', 'restaurants': ['育賢自助餐']},
]
OB_ITEMS = [
    {'id': '水:菠菜', 'row': '水', 'item': '菠菜', 'qty': 1, 'qtyRaw': '1', 'unit': '件', 'note': ''},
    {'id': '綜:玉米', 'row': '綜', 'item': '玉米', 'qty': 2, 'qtyRaw': '2', 'unit': '件', 'note': ''},
]

class Mock:
    """Serves items only for the next auction day; any other date is empty (like the real bug)."""
    def __init__(self, pg, host, items, good_day):
        self.calls = []; self.items = items; self.good = good_day
        pg.route('**/%s/**' % host, self.handle)
    def handle(self, route, req):
        cors = {'Access-Control-Allow-Origin': req.headers.get('origin') or '*', 'Access-Control-Allow-Headers': 'X-Pin, Authorization, Content-Type'}
        if req.method == 'OPTIONS':
            route.fulfill(status=204, headers=cors); return
        day = (parse_qs(urlparse(req.url).query).get('date') or [''])[0]
        self.calls.append({'url': req.url, 'date': day, 'pin': req.headers.get('x-pin')})
        items = self.items if day == self.good else []
        route.fulfill(status=200, content_type='application/json', headers=cors,
                      body=json.dumps({'ok': True, 'forDay': day, 'boardDate': '', 'count': len(items), 'items': items}, ensure_ascii=False))

def lists(pg):
    return pg.evaluate("""()=>{const t=todayStr();const ps=(state.planItems||[]).filter(p=>!p.done);
      return {today:ps.filter(p=>p.forDay<=t).map(p=>p.text+'@'+p.forDay),
              tomorrow:ps.filter(p=>p.forDay>t).map(p=>p.text+'@'+p.forDay),
              all:ps.map(p=>({text:p.text,forDay:p.forDay,sourceId:p.sourceId,purpose:p.purpose}))}}""")

def run(b, p, iphone, hour):
    T = ('iphone390-webkit' if iphone else 'android412') + ' %02d:00: ' % hour
    cal = datetime.date.today()
    nxt = (cal + datetime.timedelta(days=1)).isoformat()          # next auction day = calendar tomorrow
    after = (cal + datetime.timedelta(days=2)).isoformat()
    app_today = nxt if hour >= 15 else cal.isoformat()
    st = base_state('morning', tab='note'); st['day'] = app_today; st['planItems'] = []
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
    lo = Mock(pg, 'veg-delivery-feed.gokidsouting-tw.workers.dev', LINE_ITEMS, nxt)
    ob = Mock(pg, 'order-board.gokidsouting-tw.workers.dev', OB_ITEMS, nxt)
    pg.goto(APP + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    pg.evaluate("""()=>{state.globalProgress=false;state.syncRoom='TESTRM';state.planItems=[];
      localStorage.setItem('ty-auction-bid-line-orders-v1',JSON.stringify({pin:'112233',boundRoom:'TESTRM'}));
      localStorage.setItem('ty-auction-bid-order-board-v1',JSON.stringify({pin:'112233',boundRoom:'TESTRM'}));
      openPlan();render();}""")
    pg.wait_for_timeout(400)
    ver = pg.evaluate("()=>APP_VERSION")
    ok(T + 'version is v184 or later', int(ver[1:]) >= 184, ver)
    clk = pg.evaluate("()=>[new Date().getHours(),todayStr(),calendarDayStr(),isBeforeDayCutoff()]")
    ok(T + 'clock simulated', clk[0] == hour and clk[1] == app_today, clk)
    ok(T + '全體進度 off', pg.evaluate("()=>state.globalProgress") is False)
    ok(T + 'both import buttons visible', pg.locator('[data-act="lo-import"]').count() == 1 and pg.locator('[data-act="ob-import"]').count() == 1)

    # Where the next auction day shows in 備註: before cutoff it is 明日預計, after cutoff 今日預計.
    land_today = hour >= 15
    land_label = '今日預計' if land_today else '明日預計'

    # ---- LINE orders
    pg.locator('[data-act="lo-import"]').first.tap()
    try: pg.wait_for_selector('.lo-sheet', timeout=6000)
    except Exception: pass
    ok(T + 'LINE request ?date= next auction day ' + nxt, lo.calls and lo.calls[-1]['date'] == nxt, lo.calls)
    ok(T + 'LINE X-Pin sent (fake)', lo.calls and lo.calls[-1]['pin'] == FAKE_PIN)
    rows = pg.locator('.lo-sheet .ob-row').count()
    ok(T + 'LINE preview shows the 5 items of ' + nxt, rows == 5, rows)
    head = pg.locator('.lo-sheet .ob-head-sub').inner_text() if pg.locator('.lo-sheet .ob-head-sub').count() else ''
    ok(T + 'LINE header %s %s' % (land_label, nxt), head.startswith(land_label) and nxt in head, head)
    ok(T + 'LINE default 交貨', pg.evaluate("()=>[...document.querySelectorAll('.lo-sheet .ob-purpose')].every(e=>e.textContent.trim()==='交貨')"))
    pg.locator('[data-act="lo-confirm"]').tap(); pg.wait_for_timeout(600)
    L = lists(pg)
    got = L['today'] if land_today else L['tomorrow']
    other = L['tomorrow'] if land_today else L['today']
    ok(T + 'LINE items land in %s with forDay %s' % (land_label, nxt), len(got) == 5 and all(x.endswith('@' + nxt) for x in got) and not other, L)
    ok(T + 'LINE items purpose 交貨', all(x['purpose'] == 'delivery' for x in L['all']), L['all'])

    # dedupe on re-import
    pg.locator('[data-act="lo-import"]').first.tap()
    pg.wait_for_selector('.lo-sheet', timeout=6000); pg.wait_for_timeout(300)
    d = pg.evaluate("()=>[...document.querySelectorAll('.lo-sheet .ob-row')].map(r=>[!!r.querySelector('.ob-dup'), r.querySelector('.ob-check').classList.contains('on')])")
    ok(T + 'LINE re-import: all 已匯入 and unchecked', len(d) == 5 and all(x[0] and not x[1] for x in d), d)
    pg.locator('.lo-sheet [data-act="modal-cancel"]').last.tap(); pg.wait_for_timeout(400)

    # ---- 批菜板
    pg.locator('[data-act="ob-import"]').first.tap()
    try: pg.wait_for_selector('.ob-sheet:not(.lo-sheet)', timeout=6000)
    except Exception: pass
    ok(T + '批菜板 request ?date= next auction day ' + nxt, ob.calls and ob.calls[-1]['date'] == nxt, ob.calls)
    rows = pg.locator('.ob-sheet .ob-row').count()
    ok(T + '批菜板 preview shows 2 rows', rows == 2, rows)
    head = pg.locator('.ob-sheet .ob-head-sub').inner_text() if pg.locator('.ob-sheet .ob-head-sub').count() else ''
    ok(T + '批菜板 header ' + land_label, head.startswith(land_label), head)
    pg.locator('[data-act="ob-confirm"]').tap(); pg.wait_for_timeout(600)
    L2 = lists(pg)
    new = [x for x in L2['all'] if str(x['sourceId'] or '').startswith('ob:')]
    ok(T + '批菜板 items saved forDay ' + nxt, len(new) == 2 and all(x['forDay'] == nxt for x in new), L2)
    pg.locator('[data-act="ob-import"]').first.tap()
    pg.wait_for_selector('.ob-sheet', timeout=6000); pg.wait_for_timeout(300)
    d = pg.evaluate("()=>[...document.querySelectorAll('.ob-sheet .ob-row')].map(r=>[!!r.querySelector('.ob-dup'), r.querySelector('.ob-check').classList.contains('on')])")
    ok(T + '批菜板 re-import: all 已匯入 and unchecked', len(d) == 2 and all(x[0] and not x[1] for x in d), d)
    pg.locator('.ob-sheet [data-act="modal-cancel"]').last.tap(); pg.wait_for_timeout(300)
    ok(T + 'never requested ' + after, all(c['date'] != after for c in lo.calls + ob.calls), [c['date'] for c in lo.calls + ob.calls])
    ok(T + 'no page errors', not errs, errs)
    ctx.close()

with sync_playwright() as p:
    b = browser(p)
    for h in (9, 18): run(b, p, False, h)
    b.close()
    wb = p.webkit.launch()
    for h in (9, 18): run(wb, p, True, h)
    wb.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
