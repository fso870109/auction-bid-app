# v145: rooms come back after the sync store is wiped (Render free Key Value restart, no persistence).
# LOCAL mode (default) runs a throwaway in-memory sync server on 127.0.0.1:8787 and "wipes" it by restarting.
# PROD=1 runs the non-destructive part against production (create/join/two-way/offline/approval/tickets).
import json, time, datetime, os, subprocess, urllib.request, secrets
from playwright.sync_api import sync_playwright
PROD = os.environ.get('PROD') == '1'
APP = 'https://auction-bid-app.onrender.com/' if PROD else 'http://127.0.0.1:8816/'
OLD = 'http://127.0.0.1:8826/'   # v144 snapshot (old phone)
SRV = 'https://auction-bid-sync.onrender.com' if PROD else 'http://127.0.0.1:8787'
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/shots-v145' + ('-prod' if PROD else ''))
os.makedirs(SHOTS, exist_ok=True)
STORAGE = 'ty-auction-bid-v1'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)), flush=True)
    if not c: fails.append(n)
def wipe():
    subprocess.run(['/workspace/auction-bid-app-notes/sync-diag/srv.sh'], capture_output=True); time.sleep(0.5)
def day():
    n = datetime.datetime.now(); return (n.date() + datetime.timedelta(days=1 if n.hour >= 15 else 0)).isoformat()
def seed(name): return {"setupDone": True, "sellerCode": "1234", "currentHalf": "morning", "tab": "note", "day": day(),
                        "lots": [], "planItems": [], "syncDisplayName": name, "syncNamePrompted": True}
errs = {}
def phone(b, name, url=None, store=None):
    ctx = b.new_context(viewport={'width': 412, 'height': 900}, service_workers='block')
    pg = ctx.new_page(); errs[name] = []
    pg.on('pageerror', lambda e: errs[name].append(str(e)))
    payload = store or json.dumps(seed(name), ensure_ascii=False)
    pg.add_init_script("if(!localStorage.getItem(%s)){localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(STORAGE), json.dumps(payload)))
    pg.goto((url or APP) + '?t=' + str(time.time()), wait_until='domcontentloaded'); pg.wait_for_timeout(900)
    return pg
def st(pg): return pg.evaluate("()=>({room:state.syncRoom,role:state.syncRole,status:currentStatus(),err:lastSyncError,pending:!!state.syncPending,ticket:!!state.syncRestoreToken,v:APP_VERSION})")
def until(fn, t=20, step=0.4):
    t0 = time.time(); last = None
    while time.time() - t0 < t:
        last = fn()
        if last: return last
        time.sleep(step)
    return last
def online(pg): return st(pg)['status'] == 'online' and not st(pg)['pending']
def plans(pg): return sorted(pg.evaluate("()=>state.planItems.map(p=>p.text)"))
def add(pg, t, q=1): pg.evaluate(f"()=>addOrBumpPlanItem({json.dumps(t)},'today',{{qty:{q},explicit:true}})")
def saved(pg):
    pg.evaluate("()=>{ if(typeof writeStateNow==='function') writeStateNow(); }"); pg.wait_for_timeout(600)
    return pg.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE)})")
def room_of(owner): return owner.evaluate('()=>state.syncRoom')
def join(pg, code): pg.evaluate(f"()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})")
def post(path, body):
    req = urllib.request.Request(SRV + path, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'Origin': APP.rstrip('/')})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    if not PROD: wipe()
    # ---------- basic room, two-way, offline reconnect, tickets ----------
    A = phone(b, '阿明'); ok('A is v145+', int(st(A)['v'][1:]) >= 145, st(A)['v'])
    A.evaluate('()=>createSyncRoom()'); ok('A created room, online', until(lambda: online(A)))
    code = room_of(A)
    B = phone(b, '老婆'); join(B, code); ok('B joined, online', until(lambda: online(B)))
    ok('both hold a restore ticket', st(A)['ticket'] and st(B)['ticket'], (st(A), st(B)))
    add(A, '高麗菜', 3); ok('A→B live', until(lambda: '高麗菜' in plans(B), 10))
    add(B, '小白菜', 2); ok('B→A live', until(lambda: '小白菜' in plans(A), 10))
    B.context.set_offline(True); B.evaluate("()=>window.dispatchEvent(new Event('offline'))"); time.sleep(1.5)
    add(B, '櫛瓜', 1); add(A, '南瓜', 1)
    B.context.set_offline(False); B.evaluate("()=>window.dispatchEvent(new Event('online'))")
    ok('B back online after offline', until(lambda: online(B), 25))
    ok('offline edits merge both ways', until(lambda: '櫛瓜' in plans(A) and '南瓜' in plans(B), 15), (plans(A), plans(B)))
    # 3rd phone needs approval; once approved it also gets a ticket
    C = phone(b, '小陳'); join(C, code)
    ok('3rd phone waits for approval', until(lambda: st(C)['pending'], 10))
    req = until(lambda: A.evaluate("()=>(state.syncJoinRequests||[])[0]||null"), 10)
    A.evaluate(f"()=>approveJoin({json.dumps(req['requestId'])}, true)")
    ok('3rd phone approved, online', until(lambda: online(C), 15))
    ok('approved 3rd phone got a ticket', until(lambda: st(C)['ticket'], 8), st(C))
    A.screenshot(path=f'{SHOTS}/owner-3-phones.png')

    if not PROD:
        # ---------- wipe while all phones open ----------
        wipe()
        ok('after wipe: A, B, C all back online ≤25s', until(lambda: online(A) and online(B) and online(C), 25), (st(A), st(B), st(C)))
        ok('no approval needed for C after wipe', not st(C)['pending'])
        ok('A is still owner', until(lambda: st(A)['role'] == 'owner', 10), st(A))
        ok('stale 無法加入 cleared', not st(A)['err'] and not st(B)['err'] and not st(C)['err'], (st(A)['err'], st(B)['err'], st(C)['err']))
        add(C, '苦瓜', 1); ok('C→A,B after wipe', until(lambda: '苦瓜' in plans(A) and '苦瓜' in plans(B), 10))
        ok('all data back on every phone', plans(A) == plans(B) == plans(C), (plans(A), plans(B), plans(C)))
        A.evaluate("()=>{ showSettings = true; render(); }"); A.wait_for_timeout(300); A.screenshot(path=f'{SHOTS}/after-wipe-settings-owner.png')
        A.evaluate("()=>{ showSettings = false; render(); }")
        # ---------- owner phone off, wipe, member alone ----------
        Astore = saved(A); A.context.close()
        wipe()
        ok('owner off: B back alone ≤20s (no lockout)', until(lambda: online(B), 20), st(B))
        ok('owner off: C back too', until(lambda: online(C), 20), st(C))
        ok('no 請稍後再試 lockout', '稍後' not in (st(B)['err'] + st(C)['err']), (st(B)['err'], st(C)['err']))
        add(B, '絲瓜', 2); ok('B→C while owner off', until(lambda: '絲瓜' in plans(C), 10))
        A = phone(b, '阿明', store=Astore)
        ok('owner reopens: online ≤20s', until(lambda: online(A), 20), st(A))
        ok('owner gets owner back (ticket)', until(lambda: st(A)['role'] == 'owner', 10), st(A))
        ok('B is member again', until(lambda: st(B)['role'] == 'member', 10), st(B))
        ok('owner receives 絲瓜', until(lambda: '絲瓜' in plans(A), 10))
        add(A, '洋蔥', 1); ok('owner→B,C after return', until(lambda: '洋蔥' in plans(B) and '洋蔥' in plans(C), 10))
        D = phone(b, '路人'); join(D, room_of(A))
        ok('a new phone with the invite still needs approval after rebuild', until(lambda: st(D)['pending'], 10), st(D))
        D.context.close()
        # ---------- old v144 phone in the room ----------
        Ostore = json.dumps(seed('舊手機'), ensure_ascii=False)
        O = phone(b, '舊手機', url=OLD, store=Ostore)
        ok('old phone is v144', st(O)['v'] == 'v144')
        req_wait = O.evaluate(f"()=>joinSyncRoom({json.dumps(room_of(A))},{{hasName:true}})")
        req = until(lambda: A.evaluate("()=>(state.syncJoinRequests||[]).find(r=>r.name==='舊手機')||null"), 10)
        if req: A.evaluate(f"()=>approveJoin({json.dumps(req['requestId'])}, true)")
        ok('old phone in room', until(lambda: online(O), 15), st(O))
        wipe()
        ok('after wipe: old v144 phone back too', until(lambda: online(O), 30), st(O))
        ok('after wipe: new phones back', until(lambda: online(A) and online(B) and online(C), 20))
        add(O, '芥菜', 1); ok('old phone → owner after wipe', until(lambda: '芥菜' in plans(A), 10))
        O.context.close()
        # ---------- lockout scope ----------
        bogus = 'X' * 22
        for i in range(8): post('/api/rooms/join', {'code': secrets.token_urlsafe(16), 'deviceId': 'stranger' + str(i), 'deviceToken': 'x' * 20})
        for i in range(8):
            post('/api/rooms/restore', {'code': room_of(A), 'deviceId': 'strangerdev01', 'restoreToken': 'bad'})
        s1, d1 = post('/api/rooms/join', {'code': room_of(A), 'deviceId': A.evaluate('()=>state.syncDeviceId'),
                                          'deviceToken': A.evaluate('()=>state.syncDeviceToken'), 'restoreToken': A.evaluate('()=>state.syncRestoreToken')})
        ok('failed guesses from one IP do not lock out a member', s1 == 200, (s1, d1))
        for i in range(7): post('/api/rooms/join', {'code': 'bad', 'deviceId': 'zz' + str(i)})
        s2, _ = post('/api/rooms/join', {'code': 'bad', 'deviceId': 'zz99'})
        ok('malformed codes still lock the IP (guessing protection kept)', s2 == 429, s2)
        s3, _ = post('/api/rooms/restore', {'code': room_of(A), 'deviceId': 'strangerdev02', 'restoreToken': 'forged'})
        ok('forged ticket cannot restore', s3 in (403, 429), s3)
        # kicked phone cannot come back with its ticket
        cid = C.evaluate('()=>state.syncDeviceId'); ctok = C.evaluate('()=>state.syncDeviceToken'); ctk = C.evaluate('()=>state.syncRestoreToken')
        A.evaluate(f"()=>kickDevice({json.dumps(cid)})"); time.sleep(2)
        s4, _ = post('/api/rooms/restore', {'code': room_of(A), 'deviceId': cid, 'deviceToken': ctok, 'restoreToken': ctk})
        ok('kicked phone cannot restore itself back', s4 == 403, s4)
        wipe()  # leave a clean local server
    ok('no JS errors', not any(errs.values()), errs)
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
