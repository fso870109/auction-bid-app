# v159 UI: invite link #join= (+ old ?room=), address bar cleared, invite hidden until asked,
# confirm dialogs for 離開房間 / 移除, unreadable saved data kept + 救回, CSP doesn't break anything.
# Local only: app 8816 = v159 working copy, 8826 = v158 baseline, sync 8787 (srv2.sh, private redis 6390).
import json, time, datetime, os, subprocess
from playwright.sync_api import sync_playwright
APP = 'http://127.0.0.1:8816/'; OLD = 'http://127.0.0.1:8826/'
SHOTS = '/workspace/auction-bid-app-notes/v159-shots/shots-v159'; os.makedirs(SHOTS, exist_ok=True)
STORAGE = 'ty-auction-bid-v1'; D = '/workspace/auction-bid-app-notes/sync-diag'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)), flush=True)
    if not c: fails.append(n)
def srv(): subprocess.run([D + '/srv2.sh', 'new', 'wipe'], capture_output=True); time.sleep(0.4)
def day():
    n = datetime.datetime.now(); return (n.date() + datetime.timedelta(days=1 if n.hour >= 15 else 0)).isoformat()
def base(name, **kw):
    d = {"setupDone": True, "sellerCode": "1234", "currentHalf": "morning", "tab": "note", "day": day(), "lots": [], "planItems": [],
         "syncDisplayName": name, "syncNamePrompted": True, "globalProgress": False}
    d.update(kw); return d
CSP_LOG = """(()=>{window.__csp=[];document.addEventListener('securitypolicyviolation',e=>window.__csp.push(e.violatedDirective+' '+e.blockedURI));})();"""
def phone(b, name, store, url=None, query='', sw=False):
    ctx = b.new_context(viewport={'width': 412, 'height': 900}, service_workers=('allow' if sw else 'block'), is_mobile=True, has_touch=True)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:160]))
    pg.add_init_script(CSP_LOG)
    if store is not None:
        pg.add_init_script("if(window.name!=='seeded'){window.name='seeded';localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(store if isinstance(store, str) else json.dumps(store, ensure_ascii=False))))
    pg.goto((url or APP) + query, wait_until='domcontentloaded'); pg.wait_for_timeout(900)
    return pg
def st(pg): return pg.evaluate("()=>({v:APP_VERSION,status:currentStatus(),pending:!!state.syncPending,room:state.syncRoom,pendingCode:(typeof pendingJoinCode!=='undefined'?pendingJoinCode:'')})")
def until(fn, t=15):
    t0 = time.time()
    while time.time() - t0 < t:
        r = fn()
        if r: return r
        time.sleep(0.4)
    return fn()
def online(pg): s = st(pg); return s['status'] == 'online' and not s['pending']
def open_settings(pg):
    pg.evaluate("()=>{ if(!showSettings){ document.querySelector('[data-act=\"settings\"]').click(); } }"); pg.wait_for_timeout(500)
def big_dialog(pg):
    return pg.evaluate("""()=>{const s=document.querySelector('.sheet.confirm-big'); if(!s) return null; const h=s.querySelector('h3');
      return {title:h&&h.innerText, hf:h?parseFloat(getComputedStyle(h).fontSize):0, btns:[...s.querySelectorAll('button')].map(b=>b.innerText.trim())};}""")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    srv()
    print('== 2 invite link')
    A = phone(b, 'A', base('Frank'))
    A.evaluate("()=>createSyncRoom()"); ok('A creates room', until(lambda: online(A)))
    code = st(A)['room']
    share = A.evaluate("()=>roomShareUrl()")
    ok('new invite link uses #join=', '#join=' + code in share and '?room=' not in share, share.replace(code, '<code>'))
    open_settings(A)
    vis = A.evaluate("""(c)=>({qr:!!document.querySelector('#sync-qr svg'), secret:document.body.innerText.includes(c),
        showBtn:[...document.querySelectorAll('[data-act="sync-invite-show"]')].length})""", code)
    ok('設定 hides QR / code / link by default', not vis['qr'] and not vis['secret'] and vis['showBtn'] == 1, vis)
    A.screenshot(path=SHOTS + '/settings_invite_hidden.png')
    A.locator('[data-act="sync-invite-show"]').click(); A.wait_for_timeout(700)
    vis = A.evaluate("""(c)=>({qr:!!document.querySelector('#sync-qr svg'), secret:document.body.innerText.includes(c), hide:document.querySelectorAll('[data-act="sync-invite-hide"]').length})""", code)
    ok('顯示邀請 shows QR and code', vis['qr'] and vis['secret'] and vis['hide'] == 1, vis)
    A.screenshot(path=SHOTS + '/settings_invite_shown.png')
    A.evaluate("()=>{showSettings=false; render();}"); A.wait_for_timeout(300); open_settings(A)
    vis = A.evaluate("""(c)=>({qr:!!document.querySelector('#sync-qr svg'), secret:document.body.innerText.includes(c)})""", code)
    ok('closing 設定 folds the invite away again', not vis['qr'] and not vis['secret'], vis)
    A.locator('[data-act="sync-invite-show"]').click(); A.wait_for_timeout(500)
    A.evaluate("()=>document.dispatchEvent(new Event('visibilitychange'))")  # no-op if not hidden
    A.evaluate("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true}); document.dispatchEvent(new Event('visibilitychange'));}")
    A.wait_for_timeout(300)
    vis = A.evaluate("""(c)=>({qr:!!document.querySelector('#sync-qr svg'), secret:document.body.innerText.includes(c)})""", code)
    ok('going to the background folds the invite away', not vis['qr'] and not vis['secret'], vis)
    A.evaluate("()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});}")
    txt = A.evaluate("()=>document.body.innerText")
    ok('設定 no longer says 第三支起要先經你允許', '第三支起' not in txt)

    H = phone(b, 'H', base('New1'), query='#join=' + code)
    hs = st(H)
    ok('new #join= link opens the join prompt', until(lambda: H.evaluate("()=>!!(modal && modal.type==='sync-name')") or st(H)['pendingCode'] == code, 6), hs)
    ok('#join= removed from the address bar', '#join=' not in H.evaluate("()=>location.href"), H.evaluate("()=>location.href").replace(code, '<code>'))
    Q = phone(b, 'Q', base('New2'), query='?room=' + code)
    ok('old ?room= link still opens the join prompt', until(lambda: Q.evaluate("()=>!!(modal && modal.type==='sync-name')") or st(Q)['pendingCode'] == code, 6), st(Q))
    ok('?room= removed from the address bar', 'room=' not in Q.evaluate("()=>location.search"))
    pasted = H.evaluate("(u)=>normalizeInvite(u)", share)
    ok('pasting a #join= link gives the code', pasted == code)
    pasted = H.evaluate("(c)=>normalizeInvite('https://auction-bid-app.onrender.com/?room='+c)", code)
    ok('pasting an old ?room= link gives the code', pasted == code)
    # v158 baseline reading a v159 #join= link: document the compat limit
    O = phone(b, 'O', base('Old'), url=OLD, query='#join=' + code)
    old_prompt = O.evaluate("()=>!!(modal && modal.type==='sync-name')") or st(O)['pendingCode'] == code
    print('INFO v158 app opening a v159 #join= link shows the join prompt:', old_prompt)
    # v159: a #join= link opened while the App is already open only changes the # part (no reload)
    F = phone(b, 'F', base('Frag'))
    F.evaluate("(c)=>{location.hash='join='+c}", code); F.wait_for_timeout(800)
    ok('#join= link opened while the App is already open shows the join prompt', F.evaluate("()=>!!(modal && modal.type==='sync-name')") or st(F)['pendingCode'] == code, st(F))
    ok('that #join= is removed from the address bar too', '#join=' not in F.evaluate("()=>location.href"))
    for x in (H, Q, O, F): x.context.close()

    print('== 5 confirm dialogs')
    B = phone(b, 'B', base('Wife'))
    B.evaluate(f"()=>joinSyncRoom({json.dumps(code)})"); until(lambda: online(B) or st(B)['pending'], 10)
    if st(B)['pending']:
        reqs = A.evaluate("()=>state.syncJoinRequests||[]")
        if reqs: A.evaluate(f"()=>approveJoin({json.dumps(reqs[0]['requestId'])}, true)")
    ok('B joined', until(lambda: online(B), 10), st(B))
    open_settings(B)
    B.locator('[data-act="sync-leave"]').first.click(); B.wait_for_timeout(400)
    d = big_dialog(B)
    ok('離開房間 asks first (big dialog)', d and '離開同步房間' in d['title'] and d['hf'] >= 24, d)
    B.screenshot(path=SHOTS + '/leave_confirm.png')
    B.locator('.sheet.confirm-big button', has_text='不要離開').click(); B.wait_for_timeout(300)
    ok('不要離開 keeps the room', st(B)['room'] == code)
    A.evaluate("()=>{ modal=null; render(); }")
    open_settings(A)
    A.locator('[data-act="sync-kick"]').first.click(); A.wait_for_timeout(400)
    d = big_dialog(A)
    ok('移除 asks first (big dialog)', d and d['title'].startswith('移除') and d['hf'] >= 24, d)
    A.screenshot(path=SHOTS + '/kick_confirm.png')
    A.locator('.sheet.confirm-big button', has_text='不要移除').click(); A.wait_for_timeout(300)
    ok('不要移除: B still online in the same room', online(B) and st(B)['room'] == code, st(B))
    open_settings(A)
    A.locator('[data-act="sync-kick"]').first.click(); A.wait_for_timeout(300)
    A.locator('.sheet.confirm-big button', has_text='移除').last.click(); A.wait_for_timeout(1500)
    ok('confirming 移除 removes B', until(lambda: not online(B), 8), st(B))

    print('== 4 unreadable saved data')
    good = base('R', lots=[{"id": "r1", "number": "321", "half": "morning", "note": "重要抄號", "updatedAt": 1}])
    raw = json.dumps(good, ensure_ascii=False)[:-25]
    R = phone(b, 'R', raw)
    kept = R.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE + '-unreadable')})") or ''
    ok('unreadable data is kept in a separate key', kept == raw)
    open_settings(R) if R.locator('[data-act="settings"]').count() else None
    txt = R.evaluate("()=>document.body.innerText")
    ok('the phone tells the user a copy of the unreadable data was kept', '另外保留' in txt)
    # unreadable + already new data -> no recover button
    R2 = phone(b, 'R2', raw)
    R2.evaluate("()=>{state.lots.push({id:'n1',number:'55',half:'morning',note:'新的',updatedAt:Date.now()}); writeStateNow();}")
    R2.reload(wait_until='domcontentloaded'); R2.wait_for_timeout(800)
    open_settings(R2) if R2.locator('[data-act="settings"]').count() else None
    kept2 = R2.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE + '-unreadable')})") or ''
    ok('typing new 抄號 afterwards does not destroy the kept copy', kept2 == raw)
    # valid normal data is untouched
    N = phone(b, 'N', good)
    ok('normal saved data loads as before, nothing kept aside', N.evaluate("()=>state.lots.some(l=>l.note==='重要抄號')") and not N.evaluate(f"()=>localStorage.getItem({json.dumps(STORAGE + '-unreadable')})"))

    print('== 3 CSP')
    for name, pg in (('A', A), ('B', B), ('R', R), ('N', N)):
        v = pg.evaluate("()=>window.__csp||[]")
        ok(f'no CSP violations on {name}', not v, v)
        ok(f'no page errors on {name}', not pg.errs, pg.errs)
    csp_meta = A.evaluate("()=>{const m=document.querySelector('meta[http-equiv=\"Content-Security-Policy\"]'); return m?m.content:''}")
    ok('CSP meta present with wss sync allowed', 'wss://auction-bid-sync.onrender.com' in csp_meta and "script-src 'self'" in csp_meta)
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILS: ' + ', '.join(fails))
