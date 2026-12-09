# v160: hand-set / learned speed (rate + rs) travels through 全體進度 between separate phones. LOCAL sync server only (8787).
# usage: APP=http://127.0.0.1:8816/ OLD=http://127.0.0.1:8826/ python3 test_v160_gp.py
import sys, time, json, os
sys.path.insert(0, '/workspace/auction-bid-app-notes'); from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
OLD = os.environ.get('OLD', 'http://127.0.0.1:8826/')
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)))
    if not c: fails.append(n)
HOOK = """(()=>{window.__tx=[];const S=WebSocket.prototype.send;WebSocket.prototype.send=function(d){try{const m=JSON.parse(d);if(m.type==='gp-set')__tx.push(m)}catch(e){}return S.call(this,d)};})();"""
def phone(b, url, **kw):
    st = base_state('morning', **kw)
    ctx = b.new_context(viewport={"width": 412, "height": 915}, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.add_init_script(HOOK)
    pg.goto(url + "?t=%d" % id(pg), wait_until="domcontentloaded"); pg.wait_for_timeout(900)
    for _ in range(30):
        if pg.evaluate("window.__gp && window.__gp.status()") == 'online': break
        time.sleep(0.3)
    return pg
def an(pg, mid='m1'): return pg.evaluate(f"()=>{{const a=state.progressAnchors.morning['{mid}']; return a? [a.number, a.rate==null?null:a.rate, a.rs||null, !!a.paused] : null}}")
def info(pg, mid='m1'): return pg.evaluate(f"()=>{{const i=machineRateInfo('{mid}','morning'); return [i.rate, i.src]}}")
def wait_for(fn, secs=6):
    t = time.time()
    while time.time() - t < secs:
        if fn(): return time.time() - t
        time.sleep(0.05)
    return None
with sync_playwright() as p:
    b = browser(p)
    A = phone(b, APP, lotsPerMin=4, globalProgress=True, syncDisplayName='阿明'); B = phone(b, APP, lotsPerMin=4, globalProgress=True); C = phone(b, OLD, lotsPerMin=4, globalProgress=True)
    print('status', [x.evaluate("window.__gp.status()") for x in (A, B, C)], A.evaluate('APP_VERSION'), C.evaluate('APP_VERSION'))
    A.evaluate("()=>createSyncRoom()"); time.sleep(2.5)  # only A can publish (room login); B (v160) and C (v159) just listen
    ok('A is in a room', A.evaluate("()=>!!state.syncRoom && !state.syncPending"))
    ok('phones online', all(x.evaluate("window.__gp.status()") == 'online' for x in (A, B, C)))
    # 1. A types two numbers 2 minutes apart (mocked clock): measured 5/分 goes to B and C
    T = int(time.time() * 1000)
    A.evaluate(f"()=>{{setAuctionNow({T-120000}); setCurrent('m1','1100'); setAuctionNow({T}); setCurrent('m1','1110');}}")
    ok('A measured 5/分 (自動)', info(A) == [5, 'auto'], info(A))
    A.evaluate("()=>{setAuctionNow(null);}")
    dt = wait_for(lambda: (an(B) or [0])[0] == 1110)
    ok('B got 1110 from A', dt is not None, an(B))
    ok('B counts at A\'s measured 5/分 and shows it as 自動', info(B) == [5, 'auto'] and an(B)[2] == 'a', [info(B), an(B)])
    ok('old v159 phone C still gets number and speed (ignores the new mark)', (an(C) or [0, 0])[:2] == [1110, 5], an(C))
    # 2. A sets 7.5 by hand via popup actions
    A.evaluate("()=>{openSpeedPopup('m1'); }")
    A.evaluate("()=>{for(let i=0;i<5;i++) nudgeMachineRate('m1','morning',0.5);}")  # 5 -> 7.5
    ok('A is 手動 7.5', info(A) == [7.5, 'manual'], info(A))
    dt = wait_for(lambda: info(B) == [7.5, 'manual'])
    ok('B follows: 手動 7.5', dt is not None, [info(B), an(B)])
    ok('old v159 phone C gets the speed 7.5 (no mark)', (an(C) or [0, 0])[1] == 7.5, an(C))
    # 3. B types a number: keeps the manual speed, does not send a different speed back
    B.evaluate("()=>{setCurrent('m1','1130');}")
    ok('B typing keeps 手動 7.5', info(B) == [7.5, 'manual'], info(B))
    ok('B (no room) cannot publish: A unaffected and still 手動 7.5', info(A) == [7.5, 'manual'] and an(A)[0] != 1130, [info(A), an(A)])
    # 3b. B (no room) cannot publish: its number stays local
    # 4. A returns to auto
    A.evaluate("()=>{applyMachineRate('m1','morning',null,null);}")
    dt = wait_for(lambda: info(B)[1] != 'manual')
    ok('回到自動 reaches B (no longer 手動)', dt is not None, [info(A), info(B), an(B)])
    # 5. room sync (全體進度 off): D and E in the same room share a hand-set speed through the room's anchors
    D = phone(b, APP, lotsPerMin=4, globalProgress=False, syncDisplayName='阿明'); D.evaluate("()=>createSyncRoom()"); time.sleep(2.5)
    code = D.evaluate("()=>state.syncRoom")
    E = phone(b, APP, lotsPerMin=4, globalProgress=False, syncDisplayName='阿華'); E.evaluate(f"()=>joinSyncRoom('{code}',{{hasName:true}})"); time.sleep(3.5)
    ok('D and E in one room', D.evaluate("()=>!!state.syncRoom") and E.evaluate("()=>!!state.syncRoom && !state.syncPending"))
    D.evaluate("()=>{setCurrent('m2','3100'); nudgeMachineRate('m2','morning',0.5);}")  # 4 -> 4.5 手動
    ok('D 手動 4.5', info(D, 'm2') == [4.5, 'manual'], info(D, 'm2'))
    dt = wait_for(lambda: info(E, 'm2') == [4.5, 'manual'], 10)
    ok('room sync: E shows 手動 4.5 too', dt is not None, [info(E, 'm2'), an(E, 'm2')])
    D.evaluate("()=>{applyMachineRate('m2','morning',null,null);}")
    dt = wait_for(lambda: info(E, 'm2')[1] != 'manual', 10)
    ok('room sync: 回到自動 reaches E', dt is not None, [info(D, 'm2'), info(E, 'm2'), an(E, 'm2')])
    ok('no page errors', not (A.errs + B.errs + C.errs + D.errs + E.errs), A.errs + B.errs + C.errs + D.errs + E.errs)
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
