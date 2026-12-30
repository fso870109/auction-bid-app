# v186: column lot numbers within a zone are always sorted ascending (small to large),
# even when a segment's 起始 is mid-range (e.g. 5100 -> 5103 no longer jumps above 5025/5077/5095).
# Mocked state, 全體進度 off. Android 412 Chromium + iPhone 390 WebKit.
import sys, os, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk

APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
SHOTS = '/workspace/auction-bid-app-notes/v186-shots'
os.makedirs(SHOTS, exist_ok=True)
fails = []

def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:500]), flush=True)
    if not c:
        fails.append(n)

def screenshot_state():
    st = base_state('afternoon', tab='live')
    day = st['day']
    t0 = int(datetime.datetime.now().timestamp() * 1000) - 600000
    st['lots'] = [
        {'id': 'a1_5025', 'day': day, 'half': 'afternoon', 'machineId': 'a1', 'number': 5025, 'item': '芋頭', 'status': 'won', 'priority': 'watch', 'qty': 1, 'subCode': '818', 'createdAt': t0 + 1},
        {'id': 'a1_5077', 'day': day, 'half': 'afternoon', 'machineId': 'a1', 'number': 5077, 'item': '奶油南瓜', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 2},
        {'id': 'a1_5095', 'day': day, 'half': 'afternoon', 'machineId': 'a1', 'number': 5095, 'item': '茄子', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 3},
        {'id': 'a1_5103', 'day': day, 'half': 'afternoon', 'machineId': 'a1', 'number': 5103, 'item': '苦瓜-白大米', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 4},
        {'id': 'a2_2538', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2538, 'item': '花椰菜', 'status': 'won', 'priority': 'watch', 'qty': 1, 'subCode': '619', 'createdAt': t0 + 5},
        {'id': 'a2_2554', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2554, 'item': '萵筍', 'status': 'lost', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 6},
        {'id': 'a2_2555', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2555, 'item': '番茄', 'size': 'L', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 7},
        {'id': 'a2_2583', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2583, 'item': '菜心', 'status': 'lost', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 8},
        {'id': 'a2_2616', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2616, 'item': '大黃瓜', 'status': 'pending', 'priority': 'must', 'qty': 1, 'createdAt': t0 + 9},
        {'id': 'a2_2623', 'day': day, 'half': 'afternoon', 'machineId': 'a2', 'number': 2623, 'item': '高麗菜', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 10},
        {'id': 'a3_2028', 'day': day, 'half': 'afternoon', 'machineId': 'a3', 'number': 2028, 'item': '玉米', 'status': 'won', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 11},
        {'id': 'a3_2058', 'day': day, 'half': 'afternoon', 'machineId': 'a3', 'number': 2058, 'item': '番茄', 'size': 'M', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 12},
        {'id': 'a3_2060', 'day': day, 'half': 'afternoon', 'machineId': 'a3', 'number': 2060, 'item': '甜椒', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 13},
        {'id': 'a3_2102', 'day': day, 'half': 'afternoon', 'machineId': 'a3', 'number': 2102, 'item': '甜椒', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 14},
        {'id': 'a3_2124', 'day': day, 'half': 'afternoon', 'machineId': 'a3', 'number': 2124, 'item': '小黃瓜', 'status': 'pending', 'priority': 'watch', 'qty': 1, 'createdAt': t0 + 15},
    ]
    st['currentNumbers'] = {'fruit': {}, 'morning': {}, 'afternoon': {'a1': 6050, 'a2': 2500, 'a3': 2000}}
    st['progressAnchors'] = {
        'fruit': {}, 'morning': {},
        'afternoon': {
            'a1': {'number': 6050, 'at': t0 + 1000, 'paused': True, 'ended': False},
            'a2': {'number': 2500, 'at': t0 + 1000, 'paused': True, 'ended': False},
            'a3': {'number': 2000, 'at': t0 + 1000, 'paused': True, 'ended': False},
        }
    }
    st['seriesPath'] = {
        'fruit': {}, 'morning': {},
        'afternoon': {
            'a1': {'segs': [
                {'key': '5xxx', 'lo': 5001, 'hi': 5999, 'start': 5100, 'at': t0, 'lastCur': 5103},
                {'key': '6xxx', 'lo': 6001, 'hi': 6999, 'start': 6040, 'at': t0 + 500, 'lastCur': None},
            ], 'ts': t0 + 500},
            'a2': {'segs': [{'key': '25xx', 'lo': 2500, 'hi': 4999, 'start': 2500, 'at': t0, 'lastCur': None}], 'ts': t0},
            'a3': {'segs': [{'key': '2xxx', 'lo': 2000, 'hi': 2499, 'start': 2000, 'at': t0, 'lastCur': None}], 'ts': t0},
        }
    }
    return st

def read_col(pg, mid):
    return pg.evaluate("""mid=>[...document.querySelectorAll('.live-col-list[data-id="'+mid+'"] .lot-cell')].map(el=>({
        num: Number(el.querySelector('.cell-num').textContent.trim()),
        passed: el.classList.contains('passed'),
        won: el.classList.contains('won'),
        lost: el.classList.contains('lost'),
        next: el.classList.contains('next')
    }))""", mid)

def run(pg, device):
    T = device + ': '
    ver = pg.evaluate("()=>APP_VERSION")
    ok(T + 'version is v186 or later', bool(ver) and ver[0] == 'v' and int(ver[1:]) >= 186, ver)
    ok(T + '全體進度 off', pg.evaluate("()=>state.globalProgress") is False)

    # 1. Exact screenshot scenario
    a1 = read_col(pg, 'a1')
    a2 = read_col(pg, 'a2')
    a3 = read_col(pg, 'a3')
    ok(T + '第一台 ascending 5025, 5077, 5095, 5103', [x['num'] for x in a1] == [5025, 5077, 5095, 5103], a1)
    ok(T + '第一台 5103 stays passed, 5025 won, 5077 next', a1[0]['won'] and a1[1]['next'] and a1[3]['passed'], a1)
    ok(T + '第二台 ascending', [x['num'] for x in a2] == [2538, 2554, 2555, 2583, 2616, 2623], a2)
    ok(T + '第三台 ascending', [x['num'] for x in a3] == [2028, 2058, 2060, 2102, 2124], a3)
    pg.screenshot(path=os.path.join(SHOTS, 'after-v186-' + device + '.png'))

    # 2. Active zone with mid-range start (cur=5105, start=5100): ascending display, next=5110 (not 5025)
    pg.evaluate("""()=>{
      const d = state.day, t = Date.now();
      state.lots = [
        {id:'m1', day:d, half:'afternoon', machineId:'a1', number:5120, item:'茄子', status:'pending', priority:'watch', qty:1, createdAt:t+1},
        {id:'m2', day:d, half:'afternoon', machineId:'a1', number:5025, item:'芋頭', status:'pending', priority:'must', qty:1, createdAt:t+2},
        {id:'m3', day:d, half:'afternoon', machineId:'a1', number:5103, item:'苦瓜', status:'pending', priority:'watch', qty:1, createdAt:t+3},
        {id:'m4', day:d, half:'afternoon', machineId:'a1', number:5077, item:'南瓜', status:'pending', priority:'watch', qty:1, createdAt:t+4},
        {id:'m5', day:d, half:'afternoon', machineId:'a1', number:5110, item:'番茄', status:'pending', priority:'watch', qty:1, createdAt:t+5},
      ];
      state.currentNumbers.afternoon.a1 = 5105;
      state.progressAnchors.afternoon.a1 = {number:5105, at:t, paused:true, ended:false};
      state.seriesPath.afternoon.a1 = {segs:[{key:'5xxx', lo:5001, hi:5999, start:5100, at:t, lastCur:null}], ts:t};
      render();
    }""")
    c2 = read_col(pg, 'a1')
    ok(T + 'active zone mid-range start is ascending', [x['num'] for x in c2] == [5025, 5077, 5103, 5110, 5120], c2)
    ok(T + 'active zone next highlights 5110 ahead of cur=5105 (not 5025)', [x['num'] for x in c2 if x['next']] == [5110], c2)
    ok(T + 'active zone 5103 is passed', [x['num'] for x in c2 if x['passed']] == [5103], c2)

    # 3. Zone switch: active 6xxx on top (ascending), visited 5xxx below (ascending)
    pg.evaluate("""()=>{
      const d = state.day, t = Date.now();
      state.lots = [
        {id:'z1', day:d, half:'afternoon', machineId:'a1', number:5103, item:'苦瓜', status:'pending', priority:'watch', qty:1, createdAt:t+1},
        {id:'z2', day:d, half:'afternoon', machineId:'a1', number:5025, item:'芋頭', status:'won', priority:'watch', qty:1, createdAt:t+2},
        {id:'z3', day:d, half:'afternoon', machineId:'a1', number:6060, item:'茄子', status:'pending', priority:'watch', qty:1, createdAt:t+3},
        {id:'z4', day:d, half:'afternoon', machineId:'a1', number:6020, item:'南瓜', status:'pending', priority:'watch', qty:1, createdAt:t+4},
        {id:'z5', day:d, half:'afternoon', machineId:'a1', number:6045, item:'番茄', status:'pending', priority:'watch', qty:1, createdAt:t+5},
      ];
      state.currentNumbers.afternoon.a1 = 6050;
      state.progressAnchors.afternoon.a1 = {number:6050, at:t, paused:true, ended:false};
      state.seriesPath.afternoon.a1 = {segs:[
        {key:'5xxx', lo:5001, hi:5999, start:5100, at:t-1000, lastCur:5103},
        {key:'6xxx', lo:6001, hi:6999, start:6040, at:t, lastCur:null}
      ], ts:t};
      render();
    }""")
    c3 = read_col(pg, 'a1')
    ok(T + 'zone switch: active 6xxx ascending then visited 5xxx ascending', [x['num'] for x in c3] == [6020, 6045, 6060, 5025, 5103], c3)
    ok(T + 'zone switch: next is 6060', [x['num'] for x in c3 if x['next']] == [6060], c3)

    # 4. Mixed statuses (won/lost/flow/moved/pending/must/watch/skip) stay ascending
    pg.evaluate("""()=>{
      const d = state.day, t = Date.now();
      state.lots = [
        {id:'s1', day:d, half:'afternoon', machineId:'a2', number:2620, item:'高麗菜', status:'pending', priority:'skip', qty:1, createdAt:t+1},
        {id:'s2', day:d, half:'afternoon', machineId:'a2', number:2510, item:'花椰菜', status:'won', priority:'must', qty:1, createdAt:t+2},
        {id:'s3', day:d, half:'afternoon', machineId:'a2', number:2590, item:'菜心', status:'flow', priority:'watch', qty:1, createdAt:t+3},
        {id:'s4', day:d, half:'afternoon', machineId:'a2', number:2530, item:'萵筍', status:'lost', priority:'must', qty:1, createdAt:t+4},
        {id:'s5', day:d, half:'afternoon', machineId:'a2', number:2560, item:'番茄', status:'moved', priority:'watch', qty:1, createdAt:t+5},
      ];
      state.currentNumbers.afternoon.a2 = 2550;
      state.progressAnchors.afternoon.a2 = {number:2550, at:t, paused:true, ended:false};
      state.seriesPath.afternoon.a2 = {segs:[{key:'25xx', lo:2500, hi:4999, start:2540, at:t, lastCur:null}], ts:t};
      render();
    }""")
    c4 = read_col(pg, 'a2')
    ok(T + 'mixed statuses stay ascending', [x['num'] for x in c4] == [2510, 2530, 2560, 2590, 2620], c4)

    # 5. 上半場 & 水果 mid-range start + waiting column stay ascending
    res = pg.evaluate("""()=>{
      const d = state.day, t = Date.now();
      state.currentHalf = 'morning';
      state.lots = [
        {id:'u1', day:d, half:'morning', machineId:'m1', number:1120, item:'高麗菜', status:'pending', priority:'watch', qty:1, createdAt:t+1},
        {id:'u2', day:d, half:'morning', machineId:'m1', number:1020, item:'白蘿蔔', status:'pending', priority:'watch', qty:1, createdAt:t+2},
        {id:'u3', day:d, half:'morning', machineId:'m1', number:1080, item:'胡蘿蔔', status:'won', priority:'must', qty:1, createdAt:t+3},
        {id:'f1', day:d, half:'fruit', machineId:'f1', number:320, item:'蘋果', status:'pending', priority:'watch', qty:1, createdAt:t+4},
        {id:'f2', day:d, half:'fruit', machineId:'f1', number:120, item:'香蕉', status:'pending', priority:'watch', qty:1, createdAt:t+5},
      ];
      state.currentNumbers.morning.m1 = 1105;
      state.progressAnchors.morning.m1 = {number:1105, at:t, paused:true, ended:false};
      state.seriesPath.morning.m1 = {segs:[{key:'1xxx', lo:1001, hi:1999, start:1100, at:t, lastCur:null}], ts:t};
      state.currentNumbers.fruit.f1 = null;
      state.progressAnchors.fruit.f1 = null;
      state.seriesPath.fruit.f1 = {segs:[], ts:t};
      return {
        morning: __columnLots('m1', 'morning').map(l => l.number),
        fruitWaiting: __columnLots('f1', 'fruit').map(l => l.number)
      };
    }""")
    ok(T + '上半場 mid-range start ascending', res['morning'] == [1020, 1080, 1120], res)
    ok(T + '水果 waiting column ascending', res['fruitWaiting'] == [120, 320], res)
    ok(T + 'no page errors', not pg.errs, pg.errs)

with sync_playwright() as p:
    b = browser(p)
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(screenshot_state(), ensure_ascii=False)))
    pg.goto(APP + '?v186a=1', wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    run(pg, 'android412'); b.close()

    wb = p.webkit.launch()
    wpg = open_wk(wb, p, screenshot_state(), url=APP)
    run(wpg, 'iphone390'); wb.close()

print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
