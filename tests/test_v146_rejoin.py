# v146: a phone whose saved room is gone / not recognised gets back in (Frank 12/4 03:24: v145 phone
# looped "login -> refused" and never re-joined). Local server on 8787 backed by private redis :6390.
# PROD=1: only the non-destructive checks (ghost room rescue, 設定 reason + 立即重新連線) on production.
import json, time, datetime, os, subprocess, secrets, urllib.request
from playwright.sync_api import sync_playwright
PROD = os.environ.get('PROD') == '1'
APP = 'https://auction-bid-app.onrender.com/' if PROD else 'http://127.0.0.1:8816/'
OLD = 'http://127.0.0.1:8826/'
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/shots-v146' + ('-prod' if PROD else ''))
os.makedirs(SHOTS, exist_ok=True)
STORAGE = 'ty-auction-bid-v1'; D = '/workspace/auction-bid-app-notes/sync-diag'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)), flush=True)
    if not c: fails.append(n)
def srv(wipe=False): subprocess.run([D + '/srv2.sh', 'new'] + (['wipe'] if wipe else []), capture_output=True); time.sleep(0.4)
def day():
    n = datetime.datetime.now(); return (n.date() + datetime.timedelta(days=1 if n.hour >= 15 else 0)).isoformat()
def base(name, **kw):
    d = {"setupDone": True, "sellerCode": "1234", "currentHalf": "morning", "tab": "note", "day": day(), "lots": [], "planItems": [],
         "syncDisplayName": name, "syncNamePrompted": True}
    d.update(kw); return json.dumps(d, ensure_ascii=False)
def ghost(name, **kw):
    return base(name, syncRoom=secrets.token_urlsafe(16), syncLabel='TEST', syncDeviceId='mwj7' + secrets.token_hex(6),
                syncDeviceToken=secrets.token_urlsafe(24), syncRole='member', syncRestoreToken='',
                syncLastOkAt=int(time.time() * 1000) - 3600000, **kw)
DROP_CLOSE = """(()=>{ // the field case: the server's 4403 close never reaches the app's handler
  const W = window.WebSocket;
  window.WebSocket = function(u,p){ const ws = p ? new W(u,p) : new W(u);
    let h = null; Object.defineProperty(ws,'onclose',{configurable:true,get(){return h;},set(f){ h = f; }});
    ws.addEventListener('close', (ev)=>{ if (h && ev.code !== 4403 && ev.code !== 4404) h.call(ws, ev); });
    return ws; };
  window.WebSocket.prototype = W.prototype; ['CONNECTING','OPEN','CLOSING','CLOSED'].forEach(k=>window.WebSocket[k]=W[k]);
})();"""
errs = {}
def phone(b, name, store, url=None, drop=False):
    ctx = b.new_context(viewport={'width': 412, 'height': 900}, service_workers='block', is_mobile=True, has_touch=True)
    pg = ctx.new_page(); errs[name] = []
    pg.on('pageerror', lambda e: errs[name].append(str(e)))
    if drop: pg.add_init_script(DROP_CLOSE)
    pg.add_init_script("if(!localStorage.getItem(%s)){localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(STORAGE), json.dumps(store)))
    pg.goto((url or APP) + '?t=' + str(time.time()), wait_until='domcontentloaded'); pg.wait_for_timeout(700)
    return pg
def st(pg): return pg.evaluate("()=>({v:APP_VERSION,status:currentStatus(),pending:!!state.syncPending,role:state.syncRole,err:lastSyncError,room:state.syncRoom})")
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
def saved(pg):
    pg.evaluate("()=>{ if(typeof writeStateNow==='function') writeStateNow(); }"); pg.wait_for_timeout(500)
    return pg.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE)})")
def logs(): return open('/tmp/localsync.log').read() if not PROD else ''

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    if not PROD: srv(True)
    # (a) Frank's state: room secret + token saved, room gone on the server, socket close never delivered
    F = phone(b, 'Frank', ghost('Frank'), drop=True)
    ok('v146+', int(st(F)['v'][1:]) >= 146, st(F)['v'])
    add(F, '高麗菜')
    ok('(a) ghost room: phone back online ≤15s', until(lambda: online(F), 15), st(F))
    code = st(F)['room']
    if not PROD: ok('(a) server says rescued/rebuilt', 'rebuilt' in logs() or 'rescued' in logs(), logs()[-400:])
    G = phone(b, '老婆', base('老婆')); G.evaluate(f"()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})")
    ok('(a) partner joins the rebuilt room and gets Frank\'s data', until(lambda: online(G) and '高麗菜' in plans(G), 15), (st(G), plans(G)))
    add(G, '小白菜'); ok('(a) partner → Frank live', until(lambda: '小白菜' in plans(F), 10))
    F.evaluate("()=>{ showSettings = true; render(); }"); F.wait_for_timeout(300)
    F.evaluate("()=>{const e=document.querySelector('.sync-diag'); if(e) e.scrollIntoView({block:'center'});}"); F.wait_for_timeout(200)
    reason = F.evaluate("()=>{const r=[...document.querySelectorAll('.sync-diag div')].find(d=>d.textContent.includes('原因')); return r? r.textContent:''}")
    ok('(f) 設定 shows 原因 = 正常 when in sync', '正常' in reason, reason)
    ok('(f) 立即重新連線 button in 設定', F.locator('[data-act="sync-retry"]').count() == 1)
    F.screenshot(path=f'{SHOTS}/settings-sync-ok.png')
    F.click('[data-act="sync-retry"]'); F.wait_for_timeout(300)
    ok('(f) 立即重新連線 reconnects', until(lambda: online(F), 15), st(F))
    F.evaluate("()=>{ showSettings = false; render(); }")
    if not PROD:
        # (b) old v144 phone with a ghost room: rescued at login (no app update needed)
        O = phone(b, '舊手機', ghost('舊手機'), url=OLD)
        ok('(b) v144 ghost phone online ≤15s', until(lambda: online(O), 15), st(O))
        O.context.close()
        # (c) unknown phone, no ticket, room with 2 approved and not rebuilt: must end as a visible request, not a loop
        srv(True)
        A = phone(b, '阿明', base('阿明')); A.evaluate('()=>createSyncRoom()'); until(lambda: online(A)); rc = A.evaluate('()=>state.syncRoom')
        B = phone(b, '老婆2', base('老婆2')); B.evaluate(f"()=>joinSyncRoom({json.dumps(rc)},{{hasName:true}})"); until(lambda: online(B))
        X = phone(b, '小陳', base('小陳', syncRoom=rc, syncLabel='X', syncDeviceId='xxxx' + secrets.token_hex(6), syncDeviceToken=secrets.token_urlsafe(24),
                                syncRole='member', syncLastOkAt=int(time.time() * 1000) - 60000), drop=True)
        ok('(c) unknown phone (close never delivered) re-joins → waits for approval', until(lambda: st(X)['pending'], 15), st(X))
        req = until(lambda: A.evaluate("()=>(state.syncJoinRequests||[]).find(r=>r.name==='小陳')||null"), 10)
        ok('(c) owner sees the request', bool(req))
        X.evaluate("()=>{ showSettings = true; render(); }"); X.wait_for_timeout(300)
        ok('(f) pending phone: 設定 says waiting for 允許', '允許' in X.evaluate("()=>document.querySelector('#sync-settings').textContent"))
        X.screenshot(path=f'{SHOTS}/settings-pending.png')
        Xs = saved(X); X.context.close()
        # (d) its request expires (10 min) and is gone; it reopens: the owner is asked again
        import redis; R = redis.Redis(port=6390)
        for k in R.keys('room:*'):
            d = json.loads(R.get(k)); d['pending'] = {}; R.set(k, json.dumps(d))
        Astore, Bstore = saved(A), saved(B); A.context.close(); B.context.close(); srv()
        A = phone(b, '阿明', Astore); until(lambda: online(A), 15)
        X = phone(b, '小陳', Xs)
        req = until(lambda: A.evaluate("()=>(state.syncJoinRequests||[]).find(r=>r.name==='小陳')||null"), 15)
        ok('(d) expired request: owner asked again', bool(req), A.evaluate("()=>state.syncJoinRequests"))
        if req: A.evaluate(f"()=>approveJoin({json.dumps(req['requestId'])}, true)")
        ok('(d) approved → online', until(lambda: online(X), 15), st(X))
        # (e) approved phone whose saved token no longer matches: taken back at login
        X.evaluate("()=>{ state.syncDeviceToken = 'lost' + Math.random().toString(36).slice(2).repeat(3); persistSyncState(); }")
        Xs = saved(X); X.context.close()
        X = phone(b, '小陳', Xs, drop=True)
        ok('(e) token-lost phone back online', until(lambda: online(X), 15), st(X))
        ok('(e) no approval asked', not A.evaluate("()=>(state.syncJoinRequests||[]).length"))
        add(X, '苦瓜'); ok('(e) syncs', until(lambda: '苦瓜' in plans(A), 10))
        ok('(log) server log has outcomes', '[auth]' in logs() and '[join]' in logs())
        srv(True)
    ok('no JS errors', not any(errs.values()), errs)
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
