# v161 (v160 tests adapted): automatic speed per 台 (measured from typed 現在 numbers) + long-press ＋ / − → speed.
# Local only: app 8816 (working copy), v159 copy 8826 (geometry baseline), sync 8787 (srv2.sh new, private redis 6390).
# iPhone is emulated in Chromium (real WebKit is not installable on the test box): UA, viewport, touch, and the
# CSS / events that stop the iOS callout and text selection are checked.
import sys, os, json, time, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
OLD = os.environ.get('OLD', 'http://127.0.0.1:8826/')  # v160 copy
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/v161-shots')
os.makedirs(SHOTS, exist_ok=True)
D = os.path.dirname(os.path.abspath(__file__)) + '/helpers'
fails = []
def ok(n, c, x=''):
    print(('PASS ' if c else 'FAIL ') + n + ('' if c else '  ' + str(x)[:300]), flush=True)
    if not c: fails.append(n)
def lots_for(day):
    L = []
    for i, (m, n) in enumerate([('m1', 1020), ('m1', 1040), ('m2', 3100), ('m2', 3200), ('m3', 3600), ('m3', 3700)]):
        L.append({"id": f"L{i}", "day": day, "half": "morning", "machineId": m, "number": n, "item": "高麗菜", "status": "pending",
                  "priority": "watch", "qty": 1, "createdAt": 1, "updatedAt": 1})
    return L
IPHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1'
def phone(b, url=APP, kind='android', w=412, fs=1.0, **kw):
    st = base_state('morning', tab='live', **kw)
    st['lots'] = lots_for(st['day'])
    if kind == 'ios':
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=3, is_mobile=True, has_touch=True, user_agent=IPHONE_UA, service_workers='block')
    else:
        H = {320: 640, 360: 780, 412: 915}
        ctx = b.new_context(viewport={'width': round(w / fs), 'height': round(H[w] / fs)}, device_scale_factor=2.625 * fs, is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
    pg.add_init_script("if(window.name!=='seed'){window.name='seed';localStorage.setItem('ty-auction-bid-v1',%s);}" % json.dumps(json.dumps(st, ensure_ascii=False)))
    pg.goto(url + '?t=%d' % id(pg), wait_until='domcontentloaded'); pg.wait_for_timeout(900)
    return pg
def cdp(pg):
    if not hasattr(pg, '_c'): pg._c = pg.context.new_cdp_session(pg)
    return pg._c
def touch(pg, typ, x=None, y=None):
    pts = [] if typ == 'touchEnd' else [{'x': x, 'y': y, 'id': 1}]
    cdp(pg).send('Input.dispatchTouchEvent', {'type': typ, 'touchPoints': pts})
def hold(pg, x, y, ms, moves=()):
    touch(pg, 'touchStart', x, y); pg.wait_for_timeout(ms)
    for dx, dy in moves:
        touch(pg, 'touchMove', x + dx, y + dy); pg.wait_for_timeout(40)
    mid_state = pg.evaluate("()=>modal && modal.type")
    touch(pg, 'touchEnd'); pg.wait_for_timeout(350)
    return mid_state
def center(pg, sel):
    bb = pg.locator(sel).first.bounding_box()
    return bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
def mtype(pg): return pg.evaluate("()=>modal ? modal.type : null")
def info(pg, mid='m1'): return pg.evaluate(f"()=>{{const a=state.progressAnchors.morning['{mid}']||{{}}; const i=machineRateInfo('{mid}','morning'); return [i.rate, i.src, a.rate||null, a.rs||'']}}")
def go_live(pg):
    pg.evaluate("()=>{showSettings=false; modal=null; editCurrent=null; editStart=null; state.tab='live'; state.currentHalf='morning'; render();}"); pg.wait_for_timeout(250)


PLUS = '.live-col[data-id="m1"] .cur-step[data-d="1"]'
MINUS = '.live-col[data-id="m1"] .cur-step[data-d="-1"]'
def cur(pg, mid='m1'): return pg.evaluate(f"()=>currentOf('{mid}','morning')")
def strip(pg): return pg.evaluate("()=>{const e=document.getElementById('speed-strip'); return e && !e.classList.contains('hidden') ? e.innerText.replace(/\\n+/g,' | ') : null}")
def clear_toast(pg): pg.evaluate("()=>{clearTimeout(toastTimer); toastMsg=''; toastAction=null; render();}"); pg.wait_for_timeout(100)

with sync_playwright() as p:
    b = browser(p)
    # =========================== A. automatic speed (logic, mocked clock) ===========================
    print('== A auto speed')
    pg = phone(b, lotsPerMin=4)
    ok('A is v161+', int(pg.evaluate('APP_VERSION')[1:]) >= 161, pg.evaluate('APP_VERSION'))
    T0 = int(time.time() * 1000)
    def enter(mid, n, t):
        pg.evaluate(f"()=>{{setAuctionNow({t}); setCurrent('{mid}','{n}');}}")
    def clk(t): pg.evaluate(f"()=>{{setAuctionNow({t});}}")
    enter('m1', 1100, T0)
    ok('A1 first number: no measured speed yet → falls back to 設定 speed (4)', info(pg) == [4, 'setting', None, ''], info(pg))
    enter('m1', 1110, T0 + 120_000)
    ok('A2 second number: 10 lots in 2 min → 5/分, marked auto', info(pg) == [5, 'auto', 5, 'a'], info(pg))
    clk(T0 + 120_000 + 60_000)
    ok('A3 台 now counts at 5/分 (1 min later it shows 1115)', pg.evaluate("()=>currentOf('m1','morning')") == 1115, pg.evaluate("()=>currentOf('m1','morning')"))
    enter('m1', 1125, T0 + 300_000)   # 15 lots in 3 min = 5
    ok('A4 third interval (5/分) keeps 5', info(pg)[:2] == [5, 'auto'], info(pg))
    enter('m1', 1128, T0 + 305_000)   # 5 s later: too short
    ok('A5 gap of 5 seconds ignored', info(pg)[:2] == [5, 'auto'], info(pg))
    enter('m1', 1135, T0 + 305_000 + 60_000)  # 7 lots from 1128 in 60s = 7/分  (valid sample 7)
    r1 = info(pg)[0]
    ok('A6 a normal faster interval blends in (between 5 and 7)', 5 <= r1 <= 7, r1)
    before = info(pg)
    enter('m1', 1120, T0 + 305_000 + 120_000)  # backwards
    ok('A7 number going backwards ignored (speed unchanged)', info(pg) == before, [before, info(pg)])
    t = T0 + 305_000 + 120_000
    enter('m1', 1130, t + 11 * 60_000)  # 11 minutes later: too long
    ok('A8 gap over 10 min ignored (台 was paused / ended)', info(pg) == before, [before, info(pg)])
    t = t + 11 * 60_000
    enter('m1', 1131, t + 60_000)  # 1 lot only
    ok('A9 less than 2 lots moved ignored', info(pg) == before, [before, info(pg)])
    t += 60_000
    enter('m1', 1500, t + 60_000)  # 369 lots in a minute: way over max
    ok('A10 impossible speed (outside ANCHOR_RATE_MAX) ignored', info(pg) == before, [before, info(pg)])
    t += 60_000
    enter('m1', 1501, t + 60_000)
    enter('m1', 1503, t + 5 * 60_000)  # 2 lots in 4 min = 0.5 -> exactly min allowed? 2/4=0.5
    t += 5 * 60_000
    enter('m1', 1504, t + 9 * 60_000)  # 1 lot: ignored
    ok('A11 speed below ANCHOR_RATE_MIN never stored', info(pg)[0] >= 0.5, info(pg))
    # series jump: 1xxx -> 2xxx is another 號段; no sample, and the new number is the new start point
    pg2 = phone(b, lotsPerMin=4)
    T1 = int(time.time() * 1000)
    def enter2(mid, n, t): pg2.evaluate(f"()=>{{setAuctionNow({t}); setCurrent('{mid}','{n}');}}")
    enter2('m1', 1100, T1); enter2('m1', 1112, T1 + 120_000)   # 6/分
    ok('A12 baseline 6/分', info(pg2)[:2] == [6, 'auto'], info(pg2))
    pg2.evaluate("()=>{state.currentHalf='morning'}")
    enter2('m1', 3100, T1 + 180_000)
    ok('A13 jump to another 號段 (1xxx → 3xxx): ignored, speed kept', info(pg2)[:2] == [6, 'auto'], info(pg2))
    enter2('m1', 3112, T1 + 240_000)   # 12 lots in 60 s = 12/分, but only 1 sample in new series after 1 prior... prior samples [6] -> 12 is 2x (<3x) → blended
    ok('A14 next interval in the new 號段 counts again', info(pg2)[0] >= 6, info(pg2))
    # outlier handling: usual 6/分, then one 跳號-like 3x+ jump should not move it, two in a row do
    pg3 = phone(b, lotsPerMin=4)
    T2 = int(time.time() * 1000)
    def enter3(n, t): pg3.evaluate(f"()=>{{setAuctionNow({t}); setCurrent('m1','{n}');}}")
    t = T2; n = 1100; enter3(n, t)
    for k in range(4):
        t += 120_000; n += 12; enter3(n, t)      # 6/分 x4
    ok('A15 steady 6/分 measured', info(pg3)[:2] == [6, 'auto'], info(pg3))
    t += 120_000; n += 60; enter3(n, t)          # 30/分 → 5x faster, one-off
    ok('A16 one odd interval (跳號?) does not move the speed', info(pg3)[0] == 6, info(pg3))
    t += 120_000; n += 60; enter3(n, t)          # again 30/分 → real change
    ok('A17 two odd intervals in a row = real change: speed follows', info(pg3)[0] >= 20, info(pg3))
    # smoothing: median of last 5
    pg4 = phone(b, lotsPerMin=4)
    T3 = int(time.time() * 1000)
    def enter4(n, t): pg4.evaluate(f"()=>{{setAuctionNow({t}); setCurrent('m1','{n}');}}")
    t = T3; n = 1100; enter4(n, t)
    for steps in (10, 10, 12, 8, 11):   # per 2 min → 5,5,6,4,5.5
        t += 120_000; n += steps; enter4(n, t)
    ok('A18 smoothed over the last 5 intervals (median 5)', info(pg4)[0] == 5, info(pg4))
    # per 台 independence + fallback
    pg4.evaluate("()=>{setAuctionNow(%d); setCurrent('m2','3100');}" % (t + 10_000))
    ok('A19 another 台 with no interval yet uses 設定 speed, not m1\'s', info(pg4, 'm2')[:2] == [4, 'setting'], info(pg4, 'm2'))
    # pause / resume keeps measured speed
    pg4.evaluate("()=>{ pauseProgress('m1','morning'); }")
    r_after_pause = info(pg4)
    pg4.evaluate("()=>{ resumeProgress('m1','morning'); }")
    ok('A20 pause + resume keep the measured speed', info(pg4)[0] == 5 and r_after_pause[0] == 5, [r_after_pause, info(pg4)])
    # undo of a typed number takes back its interval
    pg5 = phone(b, lotsPerMin=4)
    T4 = int(time.time() * 1000)
    pg5.evaluate(f"()=>{{setAuctionNow({T4}); setCurrent('m1','1100');}}")
    pg5.evaluate(f"()=>{{setAuctionNow({T4+120000}); setCurrent('m1','1110');}}")
    ok('A21 interval measured (5/分)', info(pg5)[:2] == [5, 'auto'], info(pg5))
    pg5.evaluate("()=>undoLast()")
    ok('A22 復原 takes the typed number and its measured speed back', info(pg5)[:2] == [4, 'setting'] and pg5.evaluate("()=>currentOf('m1','morning')") == 1100, [info(pg5), pg5.evaluate("()=>currentOf('m1','morning')")])
    # new auction day: nothing carries over
    pg.evaluate(f"()=>{{setAuctionNow({T0 + 2 * 24 * 3600_000}); state.day=todayStr();}}")
    ok('A23 new auction day: yesterday\'s speed on the old anchor is not used', pg.evaluate("()=>machineRateInfo('m1','morning')")['src'] == 'setting' and pg.evaluate("()=>lotsPerMin('m1','morning')") == 4, pg.evaluate("()=>machineRateInfo('m1','morning')"))
    pg.evaluate(f"()=>{{setCurrent('m1','1200');}}")
    pg.evaluate(f"()=>{{setAuctionNow({T0 + 2 * 24 * 3600_000 + 120000}); setCurrent('m1','1210');}}")
    ok('A24 new day starts measuring from scratch (one interval, no old samples)', pg.evaluate("()=>state.rateAuto.day===state.day && state.rateAuto.m['morning|m1'].s.length")==1, pg.evaluate("()=>JSON.stringify(state.rateAuto)"))
    ok('A25 no page errors in A', not (pg.errs + pg2.errs + pg3.errs + pg4.errs + pg5.errs), pg.errs + pg2.errs + pg3.errs + pg4.errs)
    for x in (pg, pg2, pg3, pg4, pg5): x.context.close()


    # =========================== B. long-press ＋ / − and 現在 (Android-like and iPhone-like) ===========================
    for kind, w, fs in (('android', 412, 1.0), ('android', 320, 1.3), ('ios', 390, 1.0)):
        tag = f'{kind} {w}@{int(fs*100)}'
        print('== B', tag)
        pg = phone(b, kind=kind, w=w if kind == 'android' else 412, fs=fs)
        NUM = '.live-col[data-id="m1"] .cur-now-num'
        base = phone(b, url=OLD, kind=kind, w=w if kind == 'android' else 412, fs=fs)
        for _x in (pg, base):
            _x.evaluate("()=>{ setProgress('m1',1100,'morning'); setProgress('m2',3100,'morning'); clearTimeout(toastTimer); toastMsg=''; toastAction=null; render(); }")
        pg.wait_for_timeout(150)
        G = "()=>[...document.querySelectorAll('.live-col-foot .live-cur, .live-col-foot .cur-now-row, .live-col-foot .cur-now-num, .live-col-foot .cur-step, .live-col-foot .xfer-btn, .live-col-foot .start-btn, .live-col-head, .live-col-list, .live-bar')].map(e=>{const r=e.getBoundingClientRect(); return [e.className, Math.round(r.x*10)/10, Math.round(r.y*10)/10, Math.round(r.width*10)/10, Math.round(r.height*10)/10].join(',')})"
        g1, g0 = pg.evaluate(G), base.evaluate(G)
        ok(f'{tag} 拍賣中 layout identical to v160 (no element moved or resized)', g1 == g0 and len(g1) > 10, [len(g1), [(a, c) for a, c in zip(g1, g0) if a != c][:3]])
        base.context.close()
        # iOS callout / selection guards on ＋/−
        css = pg.evaluate("async()=>await (await fetch('styles.css')).text()")
        import re as _re
        blk = _re.search(r'\.live-cur-row \.cur-step,\s*\.live-cur-row \.cur-step \* \{([^}]*)\}', css)
        blk = blk.group(1) if blk else ''
        ok(f'{tag} ＋/−: CSS turns off the touch callout and text selection (iOS)', '-webkit-touch-callout: none' in blk and '-webkit-user-select: none' in blk and 'user-select: none' in blk, blk)
        us = pg.evaluate(f"()=>[getComputedStyle(document.querySelector('{PLUS}')).webkitUserSelect || getComputedStyle(document.querySelector('{PLUS}')).userSelect, getComputedStyle(document.querySelector('{MINUS}')).userSelect]")
        ok(f'{tag} computed user-select none on ＋ and −', us == ['none', 'none'], us)
        ev = pg.evaluate(f"""()=>{{const out={{}}; for (const t of ['contextmenu','selectstart']) {{ const e=new Event(t,{{bubbles:true,cancelable:true}}); document.querySelector('{PLUS}').dispatchEvent(e); out[t]=e.defaultPrevented; }} return out;}}""")
        ok(f'{tag} contextmenu and selectstart on ＋ are prevented', ev == {'contextmenu': True, 'selectstart': True}, ev)

        # short tap ＋ / − = 進度 ±1, no strip
        c0 = cur(pg)
        x, y = center(pg, PLUS); touch(pg, 'touchStart', x, y); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} short tap ＋ → 進度 +1 ({c0} → {cur(pg)})', cur(pg) == c0 + 1 and strip(pg) is None, [c0, cur(pg), strip(pg)])
        clear_toast(pg)
        c0 = cur(pg)
        x, y = center(pg, MINUS); touch(pg, 'touchStart', x, y); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} short tap − → 進度 −1 ({c0} → {cur(pg)})', cur(pg) == c0 - 1 and strip(pg) is None, [c0, cur(pg), strip(pg)])
        clear_toast(pg)
        # 300 ms press ＋ = tap
        c0 = cur(pg); x, y = center(pg, PLUS); hold(pg, x, y, 300); pg.wait_for_timeout(300)
        ok(f'{tag} 300 ms press ＋ is a tap (+1, no speed change)', cur(pg) == c0 + 1 and strip(pg) is None and info(pg)[1] == 'setting', [c0, cur(pg), strip(pg), info(pg)])
        clear_toast(pg)
        # slide before 500 ms cancels the hold; releasing does not change speed
        c0 = cur(pg); hold(pg, x, y, 150, moves=((0, -14), (0, -30))); pg.wait_for_timeout(600)
        ok(f'{tag} finger sliding on ＋ before 500 ms: no speed change', strip(pg) is None and info(pg)[1] == 'setting', [strip(pg), info(pg), cur(pg), c0])
        clear_toast(pg)

        # long-press ＋ → +0.5 manual, strip, 進度 unchanged
        c0 = cur(pg); x, y = center(pg, PLUS)
        touch(pg, 'touchStart', x, y); pg.wait_for_timeout(650)
        mid_strip = strip(pg)
        touch(pg, 'touchEnd'); pg.wait_for_timeout(450)
        ok(f'{tag} long-press ＋ → speed 5 手動 (v173: hold step 1)', info(pg)[:2] == [5, 'manual'], info(pg))
        ok(f'{tag} long-press ＋ does NOT bump 進度 (still {c0})', cur(pg) == c0, [c0, cur(pg)])
        t = strip(pg)
        ok(f'{tag} strip shown with 台, 5.0 號／分, 手動', t is not None and '速度' in t and '5.0' in t and '號／分' in t and '手動' in t, t)
        ok(f'{tag} strip appears while still holding (at 500 ms)', mid_strip is not None, mid_strip)
        ok(f'{tag} no text selected after the hold', pg.evaluate("()=>String(window.getSelection())") == '')
        ok(f'{tag} no modal opened by the ＋ hold', mtype(pg) is None, mtype(pg))
        big = pg.evaluate("()=>{const e=document.getElementById('speed-strip'); const b=e.querySelector('.speed-strip-auto'); const v=e.querySelector('.speed-strip-val b'); const r=e.getBoundingClientRect(); return {num:parseFloat(getComputedStyle(v).fontSize), btn:b.getBoundingClientRect().height, btnFs:parseFloat(getComputedStyle(b).fontSize), left:r.left, right:r.right, w:innerWidth, label:b.textContent}}")
        ok(f'{tag} strip is big: number {big["num"]:.0f}px, 回到自動 button {big["btn"]:.0f}px tall / {big["btnFs"]:.0f}px, fits width', big["num"] >= 30 and big['btn'] >= 56 and big['btnFs'] >= 20 and big['left'] >= 0 and big['right'] <= big['w'] and big['label'] == '回到自動', big)
        pill = pg.evaluate("()=>{const m=[...document.querySelectorAll('#speed-strip .speed-strip-mode')].find(e=>e.getClientRects().length) || document.querySelector('#speed-strip .speed-strip-mode'); const s=document.querySelector('#speed-strip').getBoundingClientRect(); const t=document.querySelector('#speed-strip .speed-strip-txt'); const r=m.getBoundingClientRect(); return [r.left>=s.left && r.right<=s.right && r.top>=s.top && r.bottom<=s.bottom, t.scrollWidth<=t.clientWidth+1, m.textContent]}")
        ok(f'{tag} 手動/自動 pill fully visible in the strip', pill[0] and pill[1], pill)
        if (kind, w) == ('android', 412): pg.screenshot(path=f'{SHOTS}/speed-strip-android-412.png')
        if (kind, w) == ('android', 320): pg.screenshot(path=f'{SHOTS}/speed-strip-android-320@130.png')
        if kind == 'ios': pg.screenshot(path=f'{SHOTS}/speed-strip-iphone-390.png')
        # layout unchanged while strip is visible (overlay)
        g2 = pg.evaluate(G)
        ok(f'{tag} layout unchanged while the strip is showing', g2 == g0, [(a, c) for a, c in zip(g2, g0) if a != c][:3])
        # long-press − → −0.5
        c0 = cur(pg); xm, ym = center(pg, MINUS); hold(pg, xm, ym, 650); pg.wait_for_timeout(300)
        ok(f'{tag} long-press − → speed 4.0 手動, 進度 unchanged', info(pg)[:2] == [4, 'manual'] and cur(pg) == c0, [info(pg), c0, cur(pg)])
        # second quick short tap after a long press still bumps (flag does not eat later taps)
        pg.wait_for_timeout(1600)
        c0 = cur(pg); touch(pg, 'touchStart', x, y); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} later short tap ＋ still → 進度 +1', cur(pg) == c0 + 1, [c0, cur(pg)])
        clear_toast(pg)
        # 回到自動 on the strip
        hold(pg, x, y, 650); pg.wait_for_timeout(200)
        ok(f'{tag} long-press ＋ again → 5 手動 (v173: hold step 1)', info(pg)[:2] == [5, 'manual'], info(pg))
        pg.locator('#speed-strip .speed-strip-auto').click(); pg.wait_for_timeout(300)
        ok(f'{tag} strip 「回到自動」 → back to 設定/auto (4), not 手動', info(pg)[1] != 'manual' and info(pg)[0] == 4, [info(pg), strip(pg)])
        ok(f'{tag} strip now says 自動 and 回到自動 is greyed', '自動' in (strip(pg) or '') and '手動' not in (strip(pg) or '') and pg.evaluate("()=>document.querySelector('#speed-strip .speed-strip-auto').disabled"), strip(pg))
        pg.wait_for_timeout(3200)
        ok(f'{tag} strip hides itself after ~3 s', strip(pg) is None, strip(pg))
        # limits
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',-0.5); }")
        c0 = cur(pg); hold(pg, xm, ym, 650); pg.wait_for_timeout(200)
        ok(f'{tag} cannot go below ANCHOR_RATE_MIN (long-press −)', info(pg)[0] == 0.5 and cur(pg) == c0, [info(pg)])
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',0.5); }")
        hold(pg, x, y, 650); pg.wait_for_timeout(200)
        ok(f'{tag} cannot go above ANCHOR_RATE_MAX (long-press ＋)', info(pg)[0] == 30, info(pg))
        pg.evaluate("()=>{ applyMachineRate('m1','morning',null,null); }"); clear_toast(pg)
        pg.evaluate("()=>hideSpeedStrip()")

        # 現在 number long-press → 起點 again (like before v160), no speed popup
        go_live(pg)
        xn, yn = center(pg, NUM)
        touch(pg, 'touchStart', xn, yn); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} quick tap on the 現在 number still opens the 現在 keypad', mtype(pg) == 'edit-cur', mtype(pg))
        # close the keypad the way a finger does (tap the dark area above it), not by resetting state in JS:
        # resetting it in the middle of the emulated touch sequence leaves Chromium's hit-testing stuck on <html>.
        ob = pg.locator('.overlay').first.bounding_box()
        touch(pg, 'touchStart', ob['x'] + ob['width'] / 2, ob['y'] + 8); pg.wait_for_timeout(60); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} keypad closed again', mtype(pg) is None, mtype(pg))
        xn, yn = center(pg, NUM)
        hold(pg, xn, yn, 560); pg.wait_for_timeout(300)
        ok(f'{tag} long-press the 現在 number → 起點 (not 速度 popup)', mtype(pg) == 'set-start', mtype(pg))
        ob = pg.locator('.overlay').first.bounding_box()
        touch(pg, 'touchStart', ob['x'] + ob['width'] / 2, ob['y'] + 8); pg.wait_for_timeout(60); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        if mtype(pg) is not None: go_live(pg)
        bb = pg.locator('.live-col[data-id="m1"] .live-cur').first.bounding_box()
        hold(pg, bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] - 4, 560); pg.wait_for_timeout(300)
        ok(f'{tag} long-press the lower (起) line still opens 起點', mtype(pg) == 'set-start', mtype(pg))
        go_live(pg)
        # waiting 台: long-press ＋ does not set 進度 and explains
        pg.evaluate("()=>{ setProgress('m3', null, 'morning'); render(); }"); pg.wait_for_timeout(250)
        x3, y3 = center(pg, '.live-col[data-id="m3"] .cur-step[data-d="1"]')
        hold(pg, x3, y3, 650); pg.wait_for_timeout(300)
        ok(f'{tag} waiting 台: long-press ＋ does not set 進度', cur(pg, 'm3') is None, cur(pg, 'm3'))
        x3n, y3n = center(pg, '.live-col[data-id="m3"] .cur-now-num')
        go_live(pg); hold(pg, x3n, y3n, 560); pg.wait_for_timeout(300)
        ok(f'{tag} waiting 台: long-press 現在 opens 起點', mtype(pg) == 'set-start', mtype(pg))
        ok(f'{tag} no page errors', not pg.errs, pg.errs)
        pg.context.close()

    # =========================== C. typing lag ===========================
    print('== C typing')
    pg = phone(b, lotsPerMin=4)
    pg.evaluate("()=>{ window.__n=0; const o=noteHeardNumber; noteHeardNumber=function(){window.__n++; return o.apply(this,arguments)}; window.__m=0; const q=machineRateInfo; machineRateInfo=function(){window.__m++; return q.apply(this,arguments)}; setProgress('m1',1100,'morning'); render(); }")
    pg.wait_for_timeout(200)
    x, y = center(pg, '.live-col[data-id="m1"] .cur-now-num'); touch(pg, 'touchStart', x, y); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
    for d in '1234':
        pg.evaluate("(d)=>{const k=document.querySelector('.key[data-v=\"'+d+'\"]'); if(k) k.click();}", d); pg.wait_for_timeout(40)
    ok('C1 four digits typed: speed measured 0 times (only on commit)', pg.evaluate("()=>window.__n") == 0, pg.evaluate("()=>window.__n"))
    ok('C2 four digits typed: speed info computed 0 times', pg.evaluate("()=>window.__m") == 0, pg.evaluate("()=>window.__m"))
    pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else 'FAILED %d: %s' % (len(fails), fails))
sys.exit(1 if fails else 0)
