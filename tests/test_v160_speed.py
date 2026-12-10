# v160: automatic speed per 台 (measured from typed 現在 numbers) + long-press 現在 number → 速度 popup.
# Local only: app 8816 (working copy), v159 copy 8826 (geometry baseline), sync 8787 (srv2.sh new, private redis 6390).
# iPhone is emulated in Chromium (real WebKit is not installable on the test box): UA, viewport, touch, and the
# CSS / events that stop the iOS callout and text selection are checked.
import sys, os, json, time, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
OLD = os.environ.get('OLD', 'http://127.0.0.1:8826/')
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/v160-shots')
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

with sync_playwright() as p:
    b = browser(p)
    # =========================== A. automatic speed (logic, mocked clock) ===========================
    print('== A auto speed')
    pg = phone(b, lotsPerMin=4)
    ok('A is v160+', int(pg.evaluate('APP_VERSION')[1:]) >= 160, pg.evaluate('APP_VERSION'))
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

    # =========================== B. long-press + popup (Android-like and iPhone-like) ===========================
    for kind, w, fs in (('android', 412, 1.0), ('android', 320, 1.3), ('ios', 390, 1.0)):
        tag = f'{kind} {w}@{int(fs*100)}'
        print('== B', tag)
        pg = phone(b, kind=kind, w=w if kind == 'android' else 412, fs=fs)
        pg.evaluate("()=>{ setProgress('m1',1100,'morning'); setProgress('m2',3100,'morning'); render(); }"); pg.wait_for_timeout(300)
        NUM = '.live-col[data-id="m1"] .cur-now-num'
        INFO = '.live-col[data-id="m1"] .live-info-lbl'
        # geometry vs v159 (nothing moved or resized)
        base = phone(b, url=OLD, kind=kind, w=w if kind == 'android' else 412, fs=fs)
        base.evaluate("()=>{ setProgress('m1',1100,'morning'); setProgress('m2',3100,'morning'); render(); }"); base.wait_for_timeout(300)
        G = "()=>[...document.querySelectorAll('.live-col-foot .live-cur, .live-col-foot .cur-now-row, .live-col-foot .cur-now-num, .live-col-foot .cur-step, .live-col-foot .xfer-btn, .live-col-foot .start-btn, .live-col-head, .live-col-list')].map(e=>{const r=e.getBoundingClientRect(); return [e.className, Math.round(r.x*10)/10, Math.round(r.y*10)/10, Math.round(r.width*10)/10, Math.round(r.height*10)/10].join(',')})"
        for _x in (pg, base):
            _x.evaluate("()=>{ setProgress('m1',1100,'morning'); setProgress('m2',3100,'morning'); clearTimeout(toastTimer); toastMsg=''; toastAction=null; render(); }")
        pg.wait_for_timeout(150); base.wait_for_timeout(1)
        g1, g0 = pg.evaluate(G), base.evaluate(G)
        ok(f'{tag} 拍賣中 layout identical to v159 (no element moved or resized)', g1 == g0 and len(g1) > 10, [len(g1), [(a, c) for a, c in zip(g1, g0) if a != c][:3]])
        base.context.close()
        css = pg.evaluate("async()=>await (await fetch('styles.css')).text()")
        import re as _re
        blk = _re.search(r'\.live-col-foot \.live-cur,\s*\.live-col-foot \.live-cur \* \{([^}]*)\}', css)
        blk = blk.group(1) if blk else ''
        ok(f'{tag} number + button: CSS turns off the touch callout and text selection (iOS)', '-webkit-touch-callout: none' in blk and '-webkit-user-select: none' in blk and 'user-select: none' in blk, blk)
        us = pg.evaluate(f"()=>[getComputedStyle(document.querySelector('{NUM}')).userSelect, getComputedStyle(document.querySelector('{NUM}').closest('.live-cur')).userSelect]")
        ok(f'{tag} computed user-select none on the number and the button', us == ['none', 'none'], us)
        pg.evaluate("()=>{ window.__sel=0; window.__ctx=0; window.__ctxPrev=0; document.addEventListener('selectstart',e=>{window.__sel++;if(e.defaultPrevented)window.__selPrev=(window.__selPrev||0)+1},false); document.addEventListener('contextmenu',e=>{window.__ctx++; setTimeout(()=>{if(e.defaultPrevented)window.__ctxPrev++},0)},false); }")
        x, y = center(pg, NUM)
        # quick tap → keypad (existing behaviour), no popup
        touch(pg, 'touchStart', x, y); pg.wait_for_timeout(80); touch(pg, 'touchEnd'); pg.wait_for_timeout(400)
        ok(f'{tag} quick tap on the number still opens the 現在 keypad', mtype(pg) == 'edit-cur' or pg.evaluate("()=>!!editCurrent"), mtype(pg))
        go_live(pg)
        # 250 ms press = tap
        hold(pg, x, y, 250); pg.wait_for_timeout(300)
        ok(f'{tag} 250 ms press is a tap (keypad, no popup)', mtype(pg) != 'speed', mtype(pg))
        go_live(pg)
        # scroll-like move before 500 ms: nothing
        hold(pg, x, y, 300, moves=((0, -14), (0, -30)))
        pg.wait_for_timeout(500)
        ok(f'{tag} finger sliding (scroll) before 500 ms opens nothing', mtype(pg) is None and not pg.evaluate("()=>!!editCurrent"), [mtype(pg), pg.evaluate("()=>!!editCurrent")])
        go_live(pg)
        # slide AFTER the hold timer would have fired is too late by design; sliding 20px at 100 ms cancels
        hold(pg, x, y, 100, moves=((0, 20),)); pg.wait_for_timeout(600)
        ok(f'{tag} slide at 100 ms then keep holding: nothing', mtype(pg) is None, mtype(pg))
        go_live(pg)
        # hold the number 550 ms → popup
        seen = hold(pg, x, y, 560)
        pg.wait_for_timeout(300)
        ok(f'{tag} hold the number ~500 ms → 速度 popup opens', mtype(pg) == 'speed', mtype(pg))
        ok(f'{tag} no keypad / 起點 dialog behind it', not pg.evaluate("()=>!!editCurrent || !!editStart"), pg.evaluate("()=>[!!editCurrent,!!editStart]"))
        sel = pg.evaluate("()=>String(window.getSelection())")
        ok(f'{tag} no text selected after the hold (no iOS selection)', sel == '', sel)
        t = pg.evaluate("()=>document.querySelector('.speed-sheet').innerText")
        ok(f'{tag} popup shows 號／分 and 自動', '號／分' in t and '自動' in t and '4.0' in t, t.replace('\n', ' | '))
        fs_num = pg.evaluate("()=>parseFloat(getComputedStyle(document.querySelector('.speed-num')).fontSize)")
        fs_btn = pg.evaluate("()=>parseFloat(getComputedStyle(document.querySelector('[data-act=speed-slow]')).fontSize)")
        h_btn = pg.evaluate("()=>document.querySelector('[data-act=speed-slow]').getBoundingClientRect().height")
        ok(f'{tag} big text: number {fs_num:.0f}px, buttons {fs_btn:.0f}px, button height {h_btn:.0f}px', fs_num >= 52 and fs_btn >= 22 and h_btn >= 64, [fs_num, fs_btn, h_btn])
        for lbl in ('慢一點', '快一點', '回到自動', '關閉'):
            ok(f'{tag} button 「{lbl}」 present', lbl in t, t)
        fits = pg.evaluate("()=>{const s=document.querySelector('.speed-sheet'); const r=s.getBoundingClientRect(); return [r.left>=0, r.right<=innerWidth+0.5, s.scrollWidth<=s.clientWidth+1]}")
        ok(f'{tag} popup fits the width (no sideways scroll)', all(fits), fits)
        clip = pg.evaluate("()=>{const s=document.querySelector('.speed-sheet').getBoundingClientRect(); return [...document.querySelectorAll('.speed-sheet button')].filter(e=>{const r=e.getBoundingClientRect(); return r.right>s.right-4||r.left<s.left+4}).map(e=>e.textContent.trim())}")
        ok(f'{tag} no button is cut off at the edge', clip == [], clip)
        if (kind, w) == ('android', 412): pg.screenshot(path=f'{SHOTS}/speed-popup-android-412.png')
        if (kind, w) == ('android', 320): pg.screenshot(path=f'{SHOTS}/speed-popup-android-320@130.png')
        if kind == 'ios': pg.screenshot(path=f'{SHOTS}/speed-popup-iphone-390.png')
        # buttons
        pg.locator('[data-act=speed-fast]').click(); pg.wait_for_timeout(200)
        i = info(pg)
        ok(f'{tag} 快一點 → 4.5 手動, saved on the 台 (rs m)', i == [4.5, 'manual', 4.5, 'm'], i)
        t = pg.evaluate("()=>document.querySelector('.speed-sheet').innerText")
        ok(f'{tag} popup now says 手動 4.5', '手動' in t and '4.5' in t, t.replace('\n', ' | '))
        pg.locator('[data-act=speed-slow]').click(); pg.locator('[data-act=speed-slow]').click(); pg.wait_for_timeout(200)
        ok(f'{tag} 慢一點 twice → 3.5', info(pg)[0] == 3.5 and info(pg)[1] == 'manual', info(pg))
        pg.locator('[data-act=speed-fast-fine]').click(); pg.wait_for_timeout(150)
        ok(f'{tag} 微調 +0.1 → 3.6', info(pg)[0] == 3.6, info(pg))
        # other 台 untouched
        ok(f'{tag} other 台 keep their own speed', info(pg, 'm2')[:2] == [4, 'setting'], info(pg, 'm2'))
        # close; typing a number keeps the manual speed
        pg.locator('.speed-sheet .speed-close').click(); pg.wait_for_timeout(250)
        ok(f'{tag} 關閉 closes the popup', mtype(pg) is None, mtype(pg))
        pg.evaluate("()=>{ setCurrent('m1','1200'); }")
        ok(f'{tag} typing a new 現在 number keeps the hand-set speed', info(pg) == [3.6, 'manual', 3.6, 'm'], info(pg))
        # manual overrides measured: two typed numbers 2 min apart at 10/分 must not change it
        pg.evaluate("()=>{ setAuctionNow(Date.now()+130000); setCurrent('m1','1230'); }")
        ok(f'{tag} hand-set speed is not overwritten by measuring', info(pg)[:2] == [3.6, 'manual'], info(pg))
        # reopen, 回到自動
        pg.evaluate("()=>{ setAuctionNow(null); }")
        go_live(pg); x, y = center(pg, NUM); hold(pg, x, y, 560); pg.wait_for_timeout(300)
        ok(f'{tag} reopen shows 手動 3.6', mtype(pg) == 'speed' and '手動' in pg.evaluate("()=>document.querySelector('.speed-sheet').innerText"), mtype(pg))
        pg.locator('[data-act=speed-auto]').click(); pg.wait_for_timeout(250)
        i = info(pg)
        ok(f'{tag} 回到自動 → back to 設定/auto speed (4), no hand mark', i[0] == 4 and i[1] == 'setting' and i[3] == '', i)
        t = pg.evaluate("()=>document.querySelector('.speed-sheet').innerText")
        ok(f'{tag} popup says 自動 again', '自動' in t and '手動' not in t, t.replace('\n', ' | '))
        ok(f'{tag} 回到自動 is greyed out when already auto', pg.evaluate("()=>document.querySelector('[data-act=speed-auto]').disabled"))
        # limits
        for _ in range(3): pg.locator('[data-act=speed-slow]').click()
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',-0.5); }")
        ok(f'{tag} cannot go below ANCHOR_RATE_MIN', info(pg)[0] == 0.5, info(pg))
        pg.evaluate("()=>{ for (let i=0;i<80;i++) nudgeMachineRate('m1','morning',0.5); }")
        ok(f'{tag} cannot go above ANCHOR_RATE_MAX', info(pg)[0] == 30, info(pg))
        pg.locator('.speed-sheet .speed-close').click(); pg.wait_for_timeout(200)
        # hold on the 起 line / edge → 起點 as before
        go_live(pg)
        pg.evaluate("()=>{ state.progressAnchors.morning.m1.rs=''; delete state.progressAnchors.morning.m1.rate; }")
        bb = pg.locator('.live-col[data-id="m1"] .live-cur').first.bounding_box()
        hold(pg, bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] - 4, 560); pg.wait_for_timeout(300)
        ok(f'{tag} holding the lower (起) line of the button still opens 起點', mtype(pg) == 'set-start', mtype(pg))
        go_live(pg)
        # waiting 台 (no number) → 起點
        pg.evaluate("()=>{ setProgress('m3', null, 'morning'); render(); }"); pg.wait_for_timeout(250)
        x3, y3 = center(pg, '.live-col[data-id="m3"] .cur-now-num')
        hold(pg, x3, y3, 560); pg.wait_for_timeout(300)
        ok(f'{tag} holding a 台 that is 等待開始 opens 起點 (no speed to show)', mtype(pg) == 'set-start', mtype(pg))
        go_live(pg)
        # 速度 popup → 改這段起點
        pg.evaluate("()=>{ setProgress('m3', 3600, 'morning'); render(); }"); pg.wait_for_timeout(250)
        x3, y3 = center(pg, '.live-col[data-id="m3"] .cur-now-num'); hold(pg, x3, y3, 560); pg.wait_for_timeout(300)
        pg.locator('[data-act=speed-start]').click(); pg.wait_for_timeout(300)
        ok(f'{tag} 「改這段起點」 in the popup opens 起點', mtype(pg) == 'set-start', mtype(pg))
        ok(f'{tag} no page errors', not pg.errs, pg.errs)
        pg.context.close()

    # =========================== C. typing lag: nothing measured per keystroke ===========================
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
