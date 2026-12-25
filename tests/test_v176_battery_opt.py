# v176 (Frank 12/20 「為什麼在蘋果手機的情況下會那麼吃電量」, 「1和2幫我進行修正」):
#  1) wake lock: every tap asked for a new screen wake lock and leaked the old one -> now one lock;
#     「保持螢幕亮著」 releases the lock after 5 min without a tap / key, next tap takes it again;
#     舉牌 keeps it. (window.__wakeIdleMs shortens the 5 min for the test.)
#  2) room sync: ping every 15 s instead of 5 s (still < SYNC_SILENT_MS 20 s), SYNC_VERIFIED_MS 9 -> 18 s;
#     the 3 s sync-dot tick skips DOM writes / fitSyncPill while nothing changed.
# Local only (local sync server 127.0.0.1:8787), 全體進度 off via base_state.
import sys, os, json, time
sys.path.insert(0, '/workspace/auction-bid-app-notes'); from h import *
URL = os.environ.get('URL_OVERRIDE', URL)
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else ' ' + str(x)), flush=True)
    if not c: fails.append(n)

WAKE_HOOK = """(() => { window.__wk = { req: 0, rel: 0, live: 0, maxLive: 0, delay: 0 };
  const wl = navigator.wakeLock || {};
  wl.request = async (t) => {
    window.__wk.req++;
    if (window.__wk.delay) await new Promise(r => setTimeout(r, window.__wk.delay));
    const s = new EventTarget(); s.released = false; s.type = t;
    s.release = async () => { if (!s.released) { s.released = true; window.__wk.rel++; window.__wk.live--; s.dispatchEvent(new Event('release')); } };
    window.__wk.live++; window.__wk.maxLive = Math.max(window.__wk.maxLive, window.__wk.live);
    window.__wk.last = s;
    return s;
  };
  try { Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: wl }); } catch (e) {}
})();"""

def wake_page(b, dev=None, idle_ms=3000):
    st = base_state('morning'); st['keepAwake'] = True
    kw = dict(dev) if dev else dict(viewport={'width': 412, 'height': 915}, is_mobile=True, has_touch=True)
    ctx = b.new_context(service_workers='block', **kw)
    pg = ctx.new_page()
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.errs = errs
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.add_init_script(WAKE_HOOK)
    pg.add_init_script("window.__wakeIdleMs = %d;" % idle_ms)
    pg.goto(URL + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1500)
    return pg

def wk(pg): return pg.evaluate('() => { const w = window.__wk; return {req: w.req, rel: w.rel, live: w.live, maxLive: w.maxLive}; }')
def tap(pg):
    try: pg.touchscreen.tap(4, 400)
    except Exception: pg.mouse.click(4, 400)

def wake_checks(tag, pg):
    ok(f'{tag} version >= v176', int(pg.evaluate('() => APP_VERSION')[1:]) >= 176, pg.evaluate('() => APP_VERSION'))
    w0 = wk(pg)
    ok(f'{tag} lock held after load', w0['live'] == 1, w0)
    for i in range(10):
        tap(pg); pg.wait_for_timeout(200)
    pg.wait_for_timeout(500)
    w1 = wk(pg)
    ok(f'{tag} a) 10 taps -> still only 1 lock requested / held (no leak)', w1['req'] == w0['req'] and w1['live'] == 1 and w1['maxLive'] == 1, [w0, w1])
    pg.evaluate('() => { window.__wk.delay = 300; releaseWakeLock(); }')
    pg.evaluate('() => { syncWakeLock(); syncWakeLock(); syncWakeLock(); }')
    pg.wait_for_timeout(800)
    pg.evaluate('() => { window.__wk.delay = 0; }')
    w2 = wk(pg)
    ok(f'{tag} a) 3 parallel requests -> 1 lock held', w2['live'] == 1, w2)
    pg.evaluate('() => window.__wk.last.release()'); pg.wait_for_timeout(100)
    ok(f'{tag} a) OS release clears wakeLock', pg.evaluate('() => wakeLock === null'))
    tap(pg); pg.wait_for_timeout(400)
    w3 = wk(pg)
    ok(f'{tag} a) next tap takes the lock again', w3['live'] == 1, w3)
    idle = pg.evaluate('() => window.__wakeIdleMs')
    tap(pg); pg.wait_for_timeout(int(idle * 0.6))
    tap(pg); pg.wait_for_timeout(int(idle * 0.6))
    w4 = wk(pg)
    ok(f'{tag} b) a tap inside the window postpones the release (idle counted from last tap)', w4['live'] == 1, w4)
    pg.wait_for_timeout(int(idle * 0.8) + 500)
    w5 = wk(pg)
    ok(f'{tag} b) released after idle timeout without taps', w5['live'] == 0 and pg.evaluate('() => wakeIdleReleased === true'), w5)
    pg.evaluate("() => { syncWakeLock(); document.dispatchEvent(new Event('visibilitychange')); }"); pg.wait_for_timeout(300)
    w5b = wk(pg)
    ok(f'{tag} b) stays released while untouched (syncWakeLock / visibility do not re-take it)', w5b['live'] == 0, w5b)
    tap(pg); pg.wait_for_timeout(400)
    w6 = wk(pg)
    ok(f'{tag} b) next tap takes the lock again', w6['live'] == 1 and pg.evaluate('() => wakeIdleReleased === false'), w6)
    pg.evaluate('() => enterPaddle()'); pg.wait_for_timeout(800)
    ok(f'{tag} b) 舉牌 open', pg.evaluate('() => paddleOpen === true'))
    pg.wait_for_timeout(idle * 2 + 500)
    w7 = wk(pg)
    ok(f'{tag} b) 舉牌 open and untouched > 2x idle -> lock kept', w7['live'] == 1, w7)
    pg.evaluate('() => exitPaddle(false)'); pg.wait_for_timeout(500)
    ok(f'{tag} b) 舉牌 closed', pg.evaluate('() => paddleOpen === false'))
    tap(pg); pg.wait_for_timeout(300)
    pg.wait_for_timeout(idle + 700)
    w8 = wk(pg)
    ok(f'{tag} b) after leaving 舉牌 idle release works again', w8['live'] == 0, w8)
    tap(pg); pg.wait_for_timeout(400)
    ok(f'{tag} b) tap after that holds it again', wk(pg)['live'] == 1, wk(pg))
    pg.evaluate("() => { state.keepAwake = false; syncWakeLock(); }"); pg.wait_for_timeout(200)
    tap(pg); pg.wait_for_timeout(300)
    w9 = wk(pg)
    ok(f'{tag} 保持螢幕亮著 off -> no lock held', w9['live'] == 0, w9)
    ok(f'{tag} no page errors', not pg.errs, pg.errs)

SYNC_HOOK = """(() => { window.__pings = []; window.__socks = 0;
  const S = WebSocket.prototype.send;
  WebSocket.prototype.send = function (d) { try { const m = JSON.parse(d); if (m && m.type === 'ping') window.__pings.push(Date.now()); } catch (e) {} return S.call(this, d); };
  const W = window.WebSocket;
  window.WebSocket = function (u, p) { if (String(u).includes('/ws')) window.__socks++; return p ? new W(u, p) : new W(u); };
  window.WebSocket.prototype = W.prototype; ['CONNECTING','OPEN','CLOSING','CLOSED'].forEach(k => window.WebSocket[k] = W[k]);
})();"""

def sync_page(b, name):
    st = base_state('morning'); st.update({'syncDisplayName': name, 'syncNamePrompted': True})
    ctx = b.new_context(viewport={'width': 412, 'height': 915}, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.errs = errs
    pg.add_init_script("if(!localStorage.getItem('ty-auction-bid-v1'))localStorage.setItem('ty-auction-bid-v1',%s);" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.add_init_script(SYNC_HOOK)
    pg.goto(URL + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
    return pg

def wait_for(fn, t=15):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn(): return True
        except Exception: pass
        time.sleep(0.3)
    return False

def sync_checks(b):
    A = sync_page(b, '阿明')
    c = A.evaluate('() => ({ping: SYNC_PING_MS, silent: SYNC_SILENT_MS, verified: SYNC_VERIFIED_MS, stale: SYNC_STALE_MS})')
    ok('c) SYNC_PING_MS is 15 s (not 5 s)', c['ping'] == 15000, c)
    ok('c) ping < silent 20 s, verified covers one ping and stays < silent, stale unchanged 25 s', c['silent'] == 20000 and c['ping'] < c['silent'] and c['ping'] < c['verified'] < c['silent'] and c['stale'] == 25000, c)
    A.evaluate('() => createSyncRoom()')
    wait_for(lambda: A.evaluate('() => !!state.syncRoom && currentStatus() === "online"'), 15)
    code = A.evaluate('() => state.syncRoom')
    ok('c) A created room and is online', bool(code) and A.evaluate('() => currentStatus()') == 'online')
    B = sync_page(b, '老婆')
    B.evaluate('() => joinSyncRoom(%s, {hasName: true})' % json.dumps(code))
    B.wait_for_timeout(1500)
    if B.evaluate('() => !!state.syncPending'):  # local server asks the owner to approve new phones
        rid = A.evaluate('() => ((state.syncJoinRequests || [])[0] || {}).requestId')
        if rid: A.evaluate("id => approveJoin(id, true)", rid)
    joined = wait_for(lambda: B.evaluate('() => !!state.syncRoom && !state.syncPending && currentStatus() === "online"'), 15)
    ok('c) B joined and is online', joined, B.evaluate('() => [state.syncRoom, state.syncPending, currentStatus(), lastSyncError]'))
    for pg in (A, B):
        pg.evaluate('() => { window.__pings = []; window.__socks0 = window.__socks; window.__keep = syncWs; }')
    stats0 = A.evaluate('() => [syncDotPaints, syncDotSkips]')
    seen = {'A': set(), 'B': set()}
    t_end = time.time() + 62
    while time.time() < t_end:
        seen['A'].add(A.evaluate('() => currentStatus()')); seen['B'].add(B.evaluate('() => currentStatus()'))
        time.sleep(1.0)
    for nm, pg in (('A', A), ('B', B)):
        pings = pg.evaluate('() => window.__pings')
        gaps = [round((pings[i] - pings[i-1]) / 1000, 1) for i in range(1, len(pings))]
        ok(f'c) {nm}: ~4 pings in 62 s (15 s apart), gaps 13–17 s', 3 <= len(pings) <= 5 and all(13 <= g <= 17 for g in gaps), [len(pings), gaps])
        same = pg.evaluate('() => syncWs === window.__keep && window.__socks === window.__socks0')
        ok(f'c) {nm}: stayed online 62 s, no reconnect / false timeout', same and seen[nm] == {'online'}, [same, seen[nm]])
    stats1 = A.evaluate('() => [syncDotPaints, syncDotSkips]')
    ok('d) over ~62 s of 3 s ticks the dot was skipped most of the time', stats1[1] - stats0[1] >= 12 and (stats1[0] - stats0[0]) <= (stats1[1] - stats0[1]), [stats0, stats1])
    A.evaluate("""() => { window.__writes = 0; window.__reads = 0;
      const d = Object.getOwnPropertyDescriptor(Element.prototype, 'className');
      Object.defineProperty(Element.prototype, 'className', { configurable: true, get() { return d.get.call(this); }, set(v) { if (this.id === 'sync-pill') window.__writes++; return d.set.call(this, v); } });
      const sa = Element.prototype.setAttribute; Element.prototype.setAttribute = function (n, v) { if (this.id === 'sync-pill') window.__writes++; return sa.call(this, n, v); };
      for (const k of ['scrollWidth', 'clientWidth']) { const pd = Object.getOwnPropertyDescriptor(HTMLElement.prototype, k) || Object.getOwnPropertyDescriptor(Element.prototype, k);
        Object.defineProperty(HTMLElement.prototype, k, { configurable: true, get() { window.__reads++; return pd.get.call(this); } }); }
    }""")
    s_a = A.evaluate('() => [syncDotPaints, syncDotSkips, window.__writes, window.__reads]')
    A.wait_for_timeout(10000)
    s_b = A.evaluate('() => [syncDotPaints, syncDotSkips, window.__writes, window.__reads]')
    ok('d) ~3 unchanged 3 s ticks: no class/attr writes on the dot, no layout reads, skipped', s_b[2] == s_a[2] and s_b[3] == s_a[3] and s_b[1] - s_a[1] >= 2, [s_a, s_b])
    A.evaluate("() => { window.__writes = 0; setSyncStatus('connecting'); }")
    cls = A.evaluate("() => document.getElementById('sync-pill').className")
    ok('d) status change repaints immediately', 'connecting' in cls and A.evaluate('() => window.__writes') >= 1, cls)
    A.evaluate("() => setSyncStatus('online')"); A.wait_for_timeout(300)
    ok('d) back to online shown', 'online' in A.evaluate("() => document.getElementById('sync-pill').className"))
    A.evaluate("() => { window.__reads = 0; render(); }"); A.wait_for_timeout(500)
    ok('d) after re-render the pill is fitted again', A.evaluate('() => window.__reads') >= 1, A.evaluate('() => window.__reads'))
    A.evaluate("() => { window.__reads = 0; }")
    A.set_viewport_size({'width': 320, 'height': 915}); A.wait_for_timeout(400)
    ok('d) viewport resize repaints / fits immediately', A.evaluate('() => window.__reads') >= 1, A.evaluate('() => window.__reads'))
    ok('c/d) no page errors', not A.errs and not B.errs, [A.errs, B.errs])

with sync_playwright() as p:
    b = browser(p)
    wake_checks('Chromium', wake_page(b))
    try:
        wb = p.webkit.launch()
        wake_checks('WebKit iPhone', wake_page(wb, dev=p.devices['iPhone 13']))
        wb.close()
    except Exception as e:
        ok('WebKit available', False, e)
    sync_checks(b)
    b.close()
print('FAILS', len(fails), fails)
sys.exit(1 if fails else 0)
