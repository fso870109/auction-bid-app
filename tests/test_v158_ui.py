# v158 client: wipe-phone button + big confirm, room-moved after kick, gp-set auth, reconnect backoff.
# Local only: app 8816, sync 8787 (srv2.sh new, private redis 6390). PROD=1: only the wipe-dialog look (cancel, no wipe).
import json, time, datetime, os, subprocess, secrets, urllib.request
from playwright.sync_api import sync_playwright
PROD = os.environ.get('PROD') == '1'
APP = 'https://auction-bid-app.onrender.com/' if PROD else 'http://127.0.0.1:8816/'
SYNC = 'http://127.0.0.1:8787'
SHOTS = '/workspace/auction-bid-app-notes/sec-1208/shots' + ('-prod' if PROD else '')
os.makedirs(SHOTS, exist_ok=True)
STORAGE = 'ty-auction-bid-v1'; D = '/workspace/auction-bid-app-notes/sync-diag'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)), flush=True)
    if not c: fails.append(n)
def srv(auto='3', wipe=True):
    env = dict(os.environ, AUTO_APPROVE_DEVICES=auto)
    subprocess.run([D + '/srv2.sh', 'new'] + (['wipe'] if wipe else []), capture_output=True, env=env); time.sleep(0.4)
def day():
    n = datetime.datetime.now(); return (n.date() + datetime.timedelta(days=1 if n.hour >= 15 else 0)).isoformat()
def base(name, **kw):
    d = {"setupDone": True, "sellerCode": "1234", "currentHalf": "morning", "tab": "note", "day": day(), "lots": [], "planItems": [],
         "syncDisplayName": name, "syncNamePrompted": True, "globalProgress": False}
    d.update(kw); return json.dumps(d, ensure_ascii=False)
COUNT_WS = """(()=>{ const W = window.WebSocket; window.__wsOpens = [];
  window.WebSocket = function(u,p){ window.__wsOpens.push([Date.now(), String(u)]); return p ? new W(u,p) : new W(u); };
  window.WebSocket.prototype = W.prototype; ['CONNECTING','OPEN','CLOSING','CLOSED'].forEach(k=>window.WebSocket[k]=W[k]); })();"""
errs = {}
def phone(b, name, store, count=False):
    ctx = b.new_context(viewport={'width': 412, 'height': 900}, service_workers='block', is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs[name] = []
    pg.on('pageerror', lambda e: errs[name].append(str(e)))
    if count: pg.add_init_script(COUNT_WS)
    pg.add_init_script("if(!localStorage.getItem(%s)&&window.name!=='seeded'){window.name='seeded';localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(STORAGE), json.dumps(store)))
    pg.goto(APP + '?t=' + str(time.time()), wait_until='domcontentloaded'); pg.wait_for_timeout(800)
    return pg
def st(pg): return pg.evaluate("()=>({v:APP_VERSION,status:currentStatus(),pending:!!state.syncPending,role:state.syncRole,room:state.syncRoom,dev:state.syncDeviceId,tok:state.syncDeviceToken})")
def until(fn, t=20):
    t0 = time.time()
    while time.time() - t0 < t:
        r = fn()
        if r: return r
        time.sleep(0.4)
    return fn()
def online(pg): s = st(pg); return s['status'] == 'online' and not s['pending']
def plans(pg): return sorted(pg.evaluate("()=>state.planItems.map(p=>p.text)"))
def add(pg, t): pg.evaluate(f"()=>addOrBumpPlanItem({json.dumps(t)},'today',{{qty:1,explicit:true}})")
def post(path, body):
    req = urllib.request.Request(SYNC + path, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Origin': 'http://127.0.0.1:8816'})
    try:
        with urllib.request.urlopen(req, timeout=5) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e: return {'_status': e.code}
def open_settings(pg):
    pg.evaluate("()=>{ if(!showSettings){ document.querySelector('[data-act=\"settings\"]').click(); } }"); pg.wait_for_timeout(400)
def create_room(pg):
    pg.evaluate("()=>createSyncRoom()"); return until(lambda: online(pg) and st(pg)['room'], 15)
def join_room(pg, code):
    pg.evaluate(f"()=>joinSyncRoom({json.dumps(code)})"); return until(lambda: online(pg), 15)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    # ---- 5. wipe button + big confirm (no room) ----
    print('== 5 wipe (no room)')
    if not PROD: srv()
    lots = [{"id": "w1", "number": "321", "half": "morning", "note": "保留測試", "updatedAt": int(time.time()*1000)}]
    pg = phone(b, 'W', base('W', lots=lots))
    open_settings(pg)
    btn = pg.locator('.wipe-phone-btn')
    ok('settings has 清除這支手機全部資料 button', btn.count() == 1 and '清除這支手機全部資料' in btn.inner_text())
    btn.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
    fs = pg.evaluate("()=>parseFloat(getComputedStyle(document.querySelector('.wipe-phone-btn')).fontSize)")
    ok('wipe button text is large (%.0fpx)' % fs, fs >= 18)
    pg.screenshot(path=SHOTS + '/wipe_button.png')
    btn.click(); pg.wait_for_timeout(400)
    sheet = pg.locator('.sheet.confirm-big')
    ok('confirm dialog opens in big style', sheet.count() == 1)
    info = pg.evaluate("""()=>{ const s=document.querySelector('.sheet.confirm-big'); if(!s) return null;
      const h=s.querySelector('h3'), pp=s.querySelector('p'), bs=[...s.querySelectorAll('button')].filter(x=>x.offsetParent);
      return {title:h&&h.innerText, body:pp&&pp.innerText, hf:h?parseFloat(getComputedStyle(h).fontSize):0, pf:pp?parseFloat(getComputedStyle(pp).fontSize):0,
        btns:bs.map(x=>({t:x.innerText.trim(), f:parseFloat(getComputedStyle(x).fontSize), h:x.getBoundingClientRect().height}))}; }""")
    ok('dialog title 清除這支手機全部資料？', info and '清除這支手機全部資料' in (info['title'] or ''), info)
    ok('dialog says it cannot be undone', info and '不能復原' in (info['body'] or ''), info)
    ok('title >= 24px and body >= 20px', info and info['hf'] >= 24 and info['pf'] >= 20, info)
    bt = {x['t']: x for x in (info or {}).get('btns', [])}
    ok('buttons 不要清除 / 全部清除 big (>=20px text, >=56px tall)', '不要清除' in bt and '全部清除' in bt and all(bt[k]['f'] >= 20 and bt[k]['h'] >= 56 for k in ('不要清除', '全部清除')), info)
    pg.screenshot(path=SHOTS + '/wipe_confirm.png')
    pg.locator('.sheet.confirm-big button', has_text='不要清除').click(); pg.wait_for_timeout(400)
    ok('不要清除 keeps everything', pg.locator('.sheet.confirm-big').count() == 0 and pg.evaluate("()=>state.lots.some(l=>l.id==='w1')"))
    if not PROD:
        pg.locator('.wipe-phone-btn').click(); pg.wait_for_timeout(300)
        with pg.expect_navigation(timeout=10000):
            pg.locator('.sheet.confirm-big button', has_text='全部清除').click()
        pg.wait_for_timeout(1200)
        stored = pg.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE)})") or ''
        ok('after 全部清除 the old data is gone', '保留測試' not in stored and not pg.evaluate("()=>state.lots.length"))
        ok('after 全部清除 the app starts fresh (setup screen)', not pg.evaluate("()=>!!state.setupDone"))
        ok('no page errors (wipe)', not errs['W'], errs['W'])
    pg.context.close()
    if PROD:
        b.close(); print('RESULT', 'ALL PASS' if not fails else 'FAILS: ' + ', '.join(fails)); raise SystemExit(1 if fails else 0)

    # ---- 2. kick → room-moved; 5b wipe in a room ----
    print('== 2 kick moves the room')
    srv('3')
    A = phone(b, 'A', base('Frank'))
    ok('A creates room', create_room(A))
    code0 = st(A)['room']
    B = phone(b, 'B', base('Wife')); C = phone(b, 'C', base('Third'))
    ok('B, C join', join_room(B, code0) and join_room(C, code0))
    sa = st(A); sc = st(C)
    r = post('/api/rooms/kick', {'code': code0, 'deviceId': sa['dev'], 'deviceToken': sa['tok'], 'targetDeviceId': sc['dev']})
    new = r.get('code')
    ok('kick ok, new code', new and new != code0, r)
    ok('A now uses the new code', until(lambda: st(A)['room'] == new, 8), st(A))
    ok('B now uses the new code', until(lambda: st(B)['room'] == new, 8), st(B))
    ok('B shows the 換了新的邀請碼 toast', until(lambda: '新的邀請碼' in B.evaluate("()=>document.body.innerText"), 4))
    ok('C never gets the new code', st(C)['room'] != new)
    add(A, '測試換碼後同步')
    ok('A→B still syncing after the move', until(lambda: '測試換碼後同步' in plans(B), 12), plans(B))
    B.reload(wait_until='domcontentloaded')
    ok('B after reload online on new code', until(lambda: online(B) and st(B)['room'] == new, 15), st(B))
    ok('restoreToken updated on B', B.evaluate("()=>!!state.syncRestoreToken"))
    print('== 5b wipe in a room')
    sb = st(B)
    B.evaluate("()=>wipePhone()"); B.wait_for_timeout(2500)
    ok('B wiped: no room stored', not B.evaluate("()=>state.syncRoom"))
    devs = A.evaluate("()=>(window.syncDevices||[]).length") if A.evaluate("()=>typeof syncDevices!=='undefined'") else None
    rec = json.loads(subprocess.run(['redis-cli', '-p', '6390', 'get', 'room:' + new], capture_output=True, text=True).stdout or '{}').get('devices', {}).get(sb['dev'], {})
    ok('server marked the wiped phone as left (revoked)', rec.get('revoked') is True and not rec.get('approved'), rec)
    ok('A still online', online(A))
    for k in ('A', 'B', 'C'): ok('no page errors ' + k, not errs[k], errs[k])
    for x in (A, B, C): x.context.close()

    # ---- 6. gp-set needs a room login ----
    print('== 6 gp auth')
    srv('3')
    G = phone(b, 'G', base('G', globalProgress=True))
    ok('G creates room', create_room(G))
    N = phone(b, 'N', base('N', globalProgress=True))
    until(lambda: N.evaluate("()=>gpStatus") == 'online', 10)
    ok('phone without room cannot post (gpCanPost false)', N.evaluate("()=>!gpCanPost()"))
    lbl = N.evaluate("()=>gpStatusLabel()")
    ok('label explains joining a room to share', '加入同步房間後才會分享' in lbl, lbl)
    sent = N.evaluate("()=>gpSend({type:'gp-set',gpId:gpEnsureId(),day:state.day,half:'morning',mid:'m1',anchor:{number:55,at:Date.now()},ts:Date.now(),clientNow:Date.now()})")
    ok('gpSend refuses gp-set without room', sent is False)
    until(lambda: G.evaluate("()=>gpStatus") == 'online', 10)
    sent = G.evaluate("()=>gpSend({type:'gp-set',gpId:gpEnsureId(),day:state.day,half:'morning',mid:'m2',anchor:{number:77,at:Date.now()},ts:Date.now(),clientNow:Date.now()})")
    ok('room phone sends gp-set', sent is True)
    def gp_has():
        try: return '77' in urllib.request.urlopen(SYNC + '/gp?day=' + day(), timeout=3).read().decode()
        except Exception: return False
    ok('room phone progress published', until(gp_has, 6))
    ok('phone without room sees it', until(lambda: '77' in json.dumps(N.evaluate("()=>gpKnown")), 8))
    for k in ('G', 'N'): ok('no page errors ' + k, not errs[k], errs[k])
    G.context.close(); N.context.close()

    # ---- 6b. reconnect backoff with jitter ----
    print('== 6b backoff')
    srv('3')
    K = phone(b, 'K', base('K'), count=True)
    ok('K creates room', create_room(K))
    subprocess.run(['pkill', '-f', 'sync-diag-local-server']); t0 = time.time()
    K.wait_for_timeout(60000)
    opens = K.evaluate("()=>window.__wsOpens.filter(x=>x[0]>%d)" % int(t0 * 1000))
    ts = [o[0] for o in opens]
    gaps = [round((ts[i+1]-ts[i])/1000, 1) for i in range(len(ts)-1)]
    print('   sync reconnects in 60 s:', len(ts), 'gaps', gaps)
    ok('server down 60 s: few reconnect tries (<=10)', len(ts) <= 10, len(ts))
    ok('gaps grow (last > first)', len(gaps) >= 2 and gaps[-1] > gaps[0], gaps)
    srv('3', wipe=False)
    ok('K comes back by itself when server returns (<=35 s)', until(lambda: online(K), 35), st(K))
    ok('no page errors K', not errs['K'], errs['K'])
    K.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILS: ' + ', '.join(fails))
