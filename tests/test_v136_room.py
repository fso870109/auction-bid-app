# v136 room test: two phones (Chromium "Android" + WebKit "iPhone standalone PWA") + an old v135 phone.
# Throwaway room only.  APP_NEW / APP_OLD env override the URLs (APP_OLD='' skips the old-phone part).
import json, time, datetime, os, sys
from playwright.sync_api import sync_playwright

APP = os.environ.get('APP_NEW', 'http://127.0.0.1:8816/')
OLD = os.environ.get('APP_OLD', 'http://127.0.0.1:8826/')
SHOTS = os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v136')
STORAGE = 'ty-auction-bid-v1'
res = []
def ok(name, cond, info=''):
    res.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + (('  ' + str(info)) if info else ''), flush=True)

def day():
    n = datetime.datetime.now()
    return (n.date() + datetime.timedelta(days=1 if n.hour >= 15 else 0)).isoformat()

def seed(name):
    return {"setupDone": True, "sellerCode": "1234", "currentHalf": "morning", "tab": "note",
            "day": day(), "lots": [], "planItems": [], "syncDisplayName": name, "syncNamePrompted": True}

STANDALONE = """
  Object.defineProperty(navigator, 'standalone', { configurable: true, get: () => true });
  const _mm = window.matchMedia.bind(window);
  window.matchMedia = (q) => String(q).includes('display-mode: standalone')
    ? { matches: true, media: q, addEventListener(){}, removeEventListener(){}, addListener(){}, removeListener(){}, onchange:null, dispatchEvent(){return false;} }
    : _mm(q);
"""
HOOK = """
  window.__toasts = [];
  window.__wsCount = 0;
  const _WS = window.WebSocket;
  window.WebSocket = function(u, p){ window.__wsCount++; return p ? new _WS(u,p) : new _WS(u); };
  window.WebSocket.prototype = _WS.prototype;
  ['CONNECTING','OPEN','CLOSING','CLOSED'].forEach(k => window.WebSocket[k] = _WS[k]);
"""
errors = {}
def open_phone(browser, name, kind='android', url=None):
    ua_and = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'
    ua_ios = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1'
    ctx = browser.new_context(viewport={'width': 412, 'height': 900}, device_scale_factor=2, is_mobile=(kind!='ios'),
                              has_touch=True, service_workers='block', user_agent=ua_ios if kind == 'ios' else ua_and)
    pg = ctx.new_page()
    errors[name + kind] = []
    pg.on('pageerror', lambda e, k=name+kind: errors[k].append(str(e)))
    if kind == 'ios': pg.add_init_script(STANDALONE)
    pg.add_init_script(HOOK)
    payload = json.dumps(seed(name), ensure_ascii=False)
    pg.add_init_script("if(!localStorage.getItem(%s)){localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(STORAGE), json.dumps(payload)))
    pg.goto((url or APP) + '?t=' + str(time.time()), wait_until='domcontentloaded')
    pg.wait_for_timeout(900)
    hook_toast(pg)
    return pg

def hook_toast(pg):
    pg.evaluate("""()=>{ if (window.__toastHooked) return; window.__toastHooked=1; const o = window.toast;
      window.toast = function(m){ window.__toasts.push(String(m)); return o.apply(this, arguments); }; }""")

def wait_until(fn, timeout=12, step=0.3):
    t0 = time.time(); last = None
    while time.time() - t0 < timeout:
        last = fn()
        if last: return last
        time.sleep(step)
    return last

def toasts(pg): return pg.evaluate('()=>window.__toasts.slice()')
def clear_toasts(pg): pg.evaluate('()=>{window.__toasts.length=0}')
def status(pg): return pg.evaluate('()=>currentStatus()')
def pill(pg): return pg.evaluate("()=>{const e=document.querySelector('#sync-pill'); return e? (e.className+' | '+(e.getAttribute('aria-label')||'')+' | '+e.innerText):''}")
def plans(pg): return pg.evaluate('()=>(state.planItems||[]).map(p=>({id:p.id,text:p.text,qty:p.qty,updatedAt:p.updatedAt,fieldTs:p.fieldTs}))')
def open_settings(pg): pg.evaluate("()=>{ showSettings = true; render(); }"); pg.wait_for_timeout(250)
def close_settings(pg): pg.evaluate("()=>{ showSettings = false; render(); }"); pg.wait_for_timeout(150)
def peer_online(pg): return pg.evaluate('()=>(state.syncDevices||[]).filter(d=>d.deviceId!==state.syncDeviceId && d.online).length')
def add_plan(pg, text, qty): pg.evaluate(f"()=>addOrBumpPlanItem({json.dumps(text)},'today',{{qty:{qty},explicit:true}})")
def kill_connect(pg): pg.evaluate("()=>{ window.__oldConnect = window.__oldConnect || connectSync; window.connectSync = function(){}; }")
def restore_connect(pg): pg.evaluate("()=>{ if (window.__oldConnect) window.connectSync = window.__oldConnect; }")
def resume(pg): pg.evaluate("""()=>{ document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('pageshow'));
   window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('online')); document.dispatchEvent(new Event('resume')); }""")

print('=== start', datetime.datetime.now().isoformat(timespec='seconds'), 'APP', APP, 'OLD', OLD or '(skip)')
with sync_playwright() as p:
    chrome = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    try:
        webkit = p.webkit.launch(); ios_kind = 'ios'
    except Exception as e:
        print('webkit unavailable', e); webkit = chrome; ios_kind = 'android'

    A = open_phone(chrome, '阿明', 'android')
    ok('A is v136+', int(A.evaluate('()=>APP_VERSION')[1:]) >= 136)
    A.evaluate('()=>createSyncRoom()')
    code = wait_until(lambda: A.evaluate('()=>state.syncRoom||""'), 15)
    wait_until(lambda: status(A) == 'online', 12)
    B = open_phone(webkit, '老婆', ios_kind)
    B.evaluate(f'()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})')
    ok('B (iPhone standalone) joined', wait_until(lambda: B.evaluate('()=>!!state.syncRoom && !state.syncPending') and status(B) == 'online', 15))
    plat = B.evaluate('()=>syncPlatform()')
    ok('B seen as iPhone home-screen app', ios_kind != 'ios' or ('iPhone' in plat and '主畫面' in plat), plat)
    wait_until(lambda: peer_online(A) >= 1, 10)
    time.sleep(1.2); clear_toasts(A); clear_toasts(B)

    # 1) stamps + toast on the other phone only
    add_plan(A, '高麗菜', 3)
    got = wait_until(lambda: [x for x in plans(B) if x['text'] == '高麗菜'], 8)
    ok('B got 高麗菜', got)
    pa = [x for x in plans(A) if x['text'] == '高麗菜'][0]
    ok('new row stamped on A (updatedAt+fieldTs)', pa.get('updatedAt') and pa.get('fieldTs') and pa['fieldTs'].get('qty'), pa)
    ok('new row stamped on B', got and got[0].get('updatedAt') and got[0].get('fieldTs'), got and got[0])
    t = wait_until(lambda: [m for m in toasts(B) if '備註' in m], 4)
    ok('B toast 阿明 新增備註：高麗菜 3', t and t[-1] == '阿明 新增備註：高麗菜 3', t)
    B.wait_for_timeout(200); B.screenshot(path=f'{SHOTS}/toast-B-add.png')
    ok('A no 備註 toast for own add', not [m for m in toasts(A) if '備註' in m], toasts(A))
    # stamps survive reload (normalizePlanItems)
    B.evaluate('()=>{ if (typeof writeStateNow==="function") writeStateNow(); }'); B.wait_for_timeout(1300)
    B.reload(wait_until='domcontentloaded'); B.wait_for_timeout(1200); hook_toast(B)
    pr = [x for x in plans(B) if x['text'] == '高麗菜']
    ok('stamps kept after reload', pr and pr[0].get('fieldTs') and pr[0].get('updatedAt') == got[0].get('updatedAt'), pr)
    wait_until(lambda: status(B) == 'online', 12)
    ok('no 備註 toast from reload snapshot', not [m for m in toasts(B) if '備註' in m], toasts(B))
    time.sleep(0.8); clear_toasts(B)
    # edit
    A.evaluate("()=>{ const it=state.planItems.find(p=>p.text==='高麗菜'); bumpPlanQty(it.id, 1); }")
    t = wait_until(lambda: [m for m in toasts(B) if '備註' in m], 5)
    ok('B toast 改了備註', t and t[-1] == '阿明 改了備註：高麗菜 4', t)
    clear_toasts(B)
    # B edits -> A gets toast with 老婆, B none
    B.evaluate("()=>{ const it=state.planItems.find(p=>p.text==='高麗菜'); bumpPlanQty(it.id, 1); }")
    t = wait_until(lambda: [m for m in toasts(A) if '備註' in m], 5)
    ok('A toast 老婆 改了備註', t and t[-1] == '老婆 改了備註：高麗菜 5', t)
    time.sleep(1.2)
    ok('B no toast for own edit', not [m for m in toasts(B) if '備註' in m], toasts(B))
    clear_toasts(A); clear_toasts(B)
    # delete
    A.evaluate("()=>{ const it=state.planItems.find(p=>p.text==='高麗菜'); deletePlanItem(it.id); }")
    t = wait_until(lambda: [m for m in toasts(B) if '備註' in m], 5)
    ok('B toast 刪除備註', t and t[-1] == '阿明 刪除備註：高麗菜', t)
    clear_toasts(B)
    # burst -> one toast
    for n, q in (('青蔥', 2), ('菠菜', 1), ('番茄', 4)):
        add_plan(A, n, q); A.wait_for_timeout(120)
    time.sleep(3.0)
    t = [m for m in toasts(B) if '備註' in m]
    ok('burst -> one toast', len(t) == 1 and t[0] == '阿明 更新備註：新增 3 筆', t)
    # catch-up after reconnect: no toast
    kill_connect(B); B.evaluate('()=>closeSyncSocket()'); time.sleep(0.5); clear_toasts(B)
    add_plan(A, '地瓜葉', 2); time.sleep(1.5)
    ok('B (dead) did not get 地瓜葉', not [x for x in plans(B) if x['text'] == '地瓜葉'])
    restore_connect(B); resume(B)
    ok('B catches up 地瓜葉 on resume', wait_until(lambda: [x for x in plans(B) if x['text'] == '地瓜葉'], 10))
    time.sleep(1.5)
    ok('no 備註 toast for catch-up', not [m for m in toasts(B) if '備註' in m], toasts(B))

    # 2) dead socket shows offline immediately (closeSyncSocket path)
    wait_until(lambda: status(B) == 'online', 10)
    kill_connect(B); B.evaluate('()=>closeSyncSocket()'); B.wait_for_timeout(150)
    st = status(B); pl = pill(B)
    ok('closeSyncSocket -> offline at once', st == 'offline', (st, pl))
    B.screenshot(path=f'{SHOTS}/dead-offline-B.png')
    restore_connect(B); c0 = B.evaluate('()=>__wsCount'); resume(B); resume(B)
    ok('recovers on resume', wait_until(lambda: status(B) == 'online', 10), status(B))
    ok('burst of resume events opens 1 socket', B.evaluate('()=>__wsCount') - c0 == 1, B.evaluate('()=>__wsCount') - c0)
    # zombie socket: OPEN but the server is silent (frozen iOS socket)
    time.sleep(3.0)
    B.evaluate("()=>{ syncWs.onmessage = null; syncWs._lastRx = Date.now() - 30000; paintSyncDot(document.getElementById('sync-pill')); }")
    ok('zombie (OPEN but silent 30s) -> offline', status(B) == 'offline', (status(B), pill(B)))
    c0 = B.evaluate('()=>__wsCount'); resume(B)
    ok('zombie replaced on resume', wait_until(lambda: status(B) == 'online', 10) and B.evaluate('()=>__wsCount') - c0 == 1)
    # healthy socket: resume events do nothing (no flicker)
    time.sleep(3.0)
    wsA = A.evaluate('()=>{ window.__keep = syncWs; return __wsCount; }')
    seen = set()
    for _ in range(4):
        resume(A); seen.add(status(A)); A.wait_for_timeout(300); seen.add(status(A))
    ok('healthy socket kept (no reconnect, no flicker)', A.evaluate('()=>syncWs===window.__keep') and A.evaluate('()=>__wsCount') == wsA and seen == {'online'}, seen)

    # 3) jumpTargets shared, per 台
    mids = A.evaluate("()=>(state.machines.afternoon||[]).filter(m=>upcomingJumpSegment(m.id,'afternoon')).map(m=>[m.id, upcomingJumpSegment(m.id,'afternoon')])")
    ok('have 2 machines with a 跳到 segment', len(mids) >= 2, len(mids))
    if len(mids) >= 2:
        (m1, s1), (m2, s2) = mids[0], mids[1]
        v1 = s1['start'] + 1 if s1['start'] + 1 <= s1['hi'] else s1['start']
        v2 = s2['start'] + 2 if s2['start'] + 2 <= s2['hi'] else s2['start']
        okset = A.evaluate(f"()=>setJumpTarget({json.dumps(m1)}, {v1}, 'afternoon')")
        okset2 = B.evaluate(f"()=>setJumpTarget({json.dumps(m2)}, {v2}, 'afternoon')")
        ok('set 跳到 on A and B', okset and okset2)
        ok('B sees A 跳到', wait_until(lambda: B.evaluate(f"()=>jumpTargetOf({json.dumps(m1)},'afternoon')") == v1, 8), B.evaluate(f"()=>jumpTargetOf({json.dumps(m1)},'afternoon')"))
        ok('A sees B 跳到 (other 台, merged not overwritten)', wait_until(lambda: A.evaluate(f"()=>jumpTargetOf({json.dumps(m2)},'afternoon')") == v2, 8) and A.evaluate(f"()=>jumpTargetOf({json.dumps(m1)},'afternoon')") == v1)
        time.sleep(0.5)
        B.evaluate(f"()=>setJumpTarget({json.dumps(m1)}, {s1['start']}, 'afternoon')")
        ok('later edit wins', wait_until(lambda: A.evaluate(f"()=>jumpTargetOf({json.dumps(m1)},'afternoon')") == s1['start'], 8))
        ok('跳到 not a 備註 toast', not [m for m in toasts(A) if '跳到' in m])

    # 4) same-name pending hint (no auto-approve)
    C = open_phone(webkit, '老婆', ios_kind)          # fresh storage, same name
    C.evaluate(f'()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})')
    wait_until(lambda: A.evaluate('()=>(state.syncJoinRequests||[]).length') >= 1, 10)
    open_settings(A)
    ok('while old 老婆 online: no hint', A.locator('.sync-pending-hint').count() == 0)
    kill_connect(B); B.evaluate('()=>closeSyncSocket()')
    wait_until(lambda: peer_online(A) == 0, 12)
    open_settings(A)
    hint = A.locator('.sync-pending .sync-pending-hint')
    ok('hint inside the request row', hint.count() == 1, hint.count())
    if hint.count():
        ok('hint text', '已有一支離線的「老婆」' in hint.inner_text() and hint.evaluate('e=>parseFloat(getComputedStyle(e).fontSize)') >= 15, hint.inner_text())
        hint.scroll_into_view_if_needed(); A.wait_for_timeout(200)
        A.screenshot(path=f'{SHOTS}/pending-hint-A.png')
    ok('C still pending (no auto-approve)', C.evaluate('()=>!!state.syncPending'))
    rid = A.evaluate("()=>(state.syncJoinRequests||[])[0].requestId")
    A.evaluate(f"()=>approveJoin({json.dumps(rid)}, false)"); time.sleep(1.0)
    close_settings(A)
    restore_connect(B); resume(B); wait_until(lambda: status(B) == 'online', 10)

    # 5) old v135 phone in the room
    if OLD:
        O = open_phone(chrome, '舊機', 'android', url=OLD)
        ok('O is v135', O.evaluate('()=>APP_VERSION') == 'v135')
        O.evaluate(f'()=>joinSyncRoom({json.dumps(code)},{{hasName:true}})')
        wait_until(lambda: A.evaluate("()=>(state.syncJoinRequests||[]).some(r=>r.name==='舊機')"), 10)
        rid = A.evaluate("()=>(state.syncJoinRequests||[]).find(r=>r.name==='舊機').requestId")
        A.evaluate(f"()=>approveJoin({json.dumps(rid)}, true)")
        ok('O approved & online', wait_until(lambda: O.evaluate('()=>!!state.syncRoom && !state.syncPending && currentStatus()==="online"'), 15))
        ok('O got existing 備註', wait_until(lambda: {'青蔥', '菠菜', '番茄', '地瓜葉'} <= {x['text'] for x in plans(O)}, 10), [x['text'] for x in plans(O)])
        clear_toasts(A); clear_toasts(B)
        add_plan(O, '芥藍', 2)
        ok('A got old phone 備註', wait_until(lambda: [x for x in plans(A) if x['text'] == '芥藍'], 8))
        t = wait_until(lambda: [m for m in toasts(A) if '備註' in m], 5)
        ok('A toast 舊機 新增備註：芥藍 2', t and t[-1] == '舊機 新增備註：芥藍 2', t)
        O.evaluate("()=>{ const it=state.planItems.find(p=>p.text==='芥藍'); bumpPlanQty(it.id, 1); }")
        ok('old-phone edit reaches B', wait_until(lambda: [x for x in plans(B) if x['text'] == '芥藍' and x['qty'] == 3], 8))
        add_plan(A, '空心菜', 5)
        ok('old phone gets new stamped row', wait_until(lambda: [x for x in plans(O) if x['text'] == '空心菜' and x['qty'] == 5], 8))
        A.evaluate("()=>{ const it=state.planItems.find(p=>p.text==='青蔥'); bumpPlanQty(it.id, 1); }")
        ok('old phone gets edit', wait_until(lambda: [x for x in plans(O) if x['text'] == '青蔥' and x['qty'] == 3], 8))
        ok('old phone no JS errors', not errors.get('舊機android'), errors.get('舊機android'))
        if len(mids) >= 2:
            O.evaluate(f"()=>setJumpTarget({json.dumps(mids[1][0])}, {mids[1][1]['start']}, 'afternoon')")
            time.sleep(2.0)
            ok('old phone 跳到 stays local (A keeps its value)', A.evaluate(f"()=>jumpTargetOf({json.dumps(mids[1][0])},'afternoon')") == v2)
    ok('new phones no JS errors', not any(v for k, v in errors.items() if not k.startswith('舊機')), errors)
    chrome.close()
    if webkit is not chrome: webkit.close()

bad = [n for n, c in res if not c]
print(f'=== {len(res)-len(bad)}/{len(res)} passed', 'FAILED: ' + '; '.join(bad) if bad else '')
sys.exit(1 if bad else 0)
