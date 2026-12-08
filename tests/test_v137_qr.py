# v137: scan an invite QR to join.  Fake camera (Chromium y4m) + WebKit iPhone-standalone (canvas stream, jsQR path).
# Throwaway rooms only.  APP_NEW env overrides the URL; SHOTS env the screenshot folder.
import re, json, time, datetime, os, sys, subprocess
from playwright.sync_api import sync_playwright
from PIL import Image

APP = os.environ.get('APP_NEW', 'http://127.0.0.1:8816/')
SHOTS = os.environ.get('SHOTS', '/workspace/auction-bid-app-notes/shots-v137')
os.makedirs(SHOTS, exist_ok=True)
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
GUM_HOOK = """
  window.__streams = []; window.__gum = [];
  if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    const g = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (c) => { window.__gum.push(c); const s = await (window.__gumOverride ? window.__gumOverride(c) : g(c)); window.__streams.push(s); return s; };
  }
"""
errors = []
def open_phone(browser, name, w=412, fs=1.0, kind='android', init=''):
    ua_and = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36'
    ua_ios = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1'
    H = {320: 640, 412: 915}
    opts = dict(viewport={'width': round(w / fs), 'height': round(H[w] / fs)}, device_scale_factor=2.625 * fs if kind != 'ios' else 2,
                has_touch=True, service_workers='block', user_agent=ua_ios if kind == 'ios' else ua_and)
    if kind != 'ios':
        opts['is_mobile'] = True
        opts['permissions'] = ['camera']
    ctx = browser.new_context(**opts)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: errors.append(name + ': ' + str(e)))
    if kind == 'ios': pg.add_init_script(STANDALONE)
    pg.add_init_script((GUM_HOOK if kind != 'ios' else 'window.__streams=[];window.__gum=[];') + init)  # wrapping gUM at document start crashes headless WebKit
    payload = json.dumps(seed(name), ensure_ascii=False)
    pg.add_init_script("if(!localStorage.getItem(%s)){localStorage.setItem(%s,%s);}" % (json.dumps(STORAGE), json.dumps(STORAGE), json.dumps(payload)))
    pg.goto(APP + '?t=' + str(time.time()), wait_until='domcontentloaded')
    pg.wait_for_timeout(900)
    return pg

def wait_until(fn, timeout=12, step=0.25):
    t0 = time.time(); last = None
    while time.time() - t0 < timeout:
        last = fn()
        if last: return last
        time.sleep(step)
    return last
def open_settings(pg):
    pg.evaluate("()=>{ showSettings = true; render(); }"); pg.wait_for_timeout(300)
def to_sync(pg):
    pg.evaluate("()=>{ const e=document.getElementById('sync-settings'); if(e) e.scrollIntoView({block:'start'}); }"); pg.wait_for_timeout(250)
def tracks_live(pg): return pg.evaluate("()=>window.__streams.reduce((n,s)=>n+s.getTracks().filter(t=>t.readyState==='live').length,0)")
def overlay(pg): return pg.evaluate("()=>!!document.getElementById('qr-scan')")
def msg(pg): return pg.evaluate("()=>{const e=document.querySelector('.qr-scan-msg'); return e? e.textContent:''}")

print('=== start', datetime.datetime.now().isoformat(timespec='seconds'), 'APP', APP)
with sync_playwright() as p:
    plain = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    # --- owner phone shows the invite QR (settings) at 412 and 320@130
    A = open_phone(plain, '阿明')
    ok('A is v137+', int(A.evaluate('()=>APP_VERSION')[1:]) >= 137)
    A.evaluate('()=>createSyncRoom()')
    code = wait_until(lambda: A.evaluate('()=>state.syncRoom||""'), 15)
    wait_until(lambda: A.evaluate('()=>currentStatus()==="online"'), 12)
    open_settings(A); to_sync(A)
    # v159: the invite (QR + link) is hidden in 設定 until the user taps 顯示邀請.
    if A.locator('[data-act="sync-invite-show"]').count() and not A.locator('#sync-qr').count():
        A.locator('[data-act="sync-invite-show"]').first.click(); A.wait_for_timeout(300)
    A.evaluate("()=>document.getElementById('sync-qr').scrollIntoView({block:'center'})"); A.wait_for_timeout(300)
    qr = A.locator('#sync-qr')
    ok('settings shows invite QR (local qrcode.js)', qr.is_visible() and qr.locator('svg').count() == 1)
    A.screenshot(path=f'{SHOTS}/settings-qr-412.png')
    qr.screenshot(path='/tmp/qr137.png')
    A320 = open_phone(plain, '阿明2', 320, 1.3)
    A320.evaluate(f"()=>{{ state.syncRoom={json.dumps(code)}; showSettings=true; render(); }}"); A320.wait_for_timeout(400)
    A320.evaluate("()=>{const q=document.getElementById('sync-qr'); if(q) q.scrollIntoView({block:'center'})}"); A320.wait_for_timeout(300)
    A320.screenshot(path=f'{SHOTS}/settings-qr-320@130.png')
    A320.evaluate("()=>leaveSyncRoom && 0"); A320.context.close()

    # --- fake camera that films A's QR
    img = Image.open('/tmp/qr137.png').convert('RGB')
    side = 400; img = img.resize((side, side), Image.NEAREST)
    canvas = Image.new('RGB', (640, 480), (255, 255, 255)); canvas.paste(img, ((640 - side) // 2, (480 - side) // 2)); canvas.save('/tmp/qr137-frame.png')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', '/tmp/qr137-frame.png', '-t', '2', '-r', '10', '-pix_fmt', 'yuv420p', '/tmp/qr137.y4m'], check=True)
    cam = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--use-fake-device-for-media-stream',
                            '--use-fake-ui-for-media-stream', '--use-file-for-fake-video-capture=/tmp/qr137.y4m'])

    # join screen at 412 and 320@130
    for w, fs in ((412, 1.0), (320, 1.3)):
        J = open_phone(cam, '看看', w, fs)
        open_settings(J); to_sync(J)
        btn = J.locator('[data-act="sync-scan"]')
        ok(f'{w}@{int(fs*100)} join screen has big 掃描 QR 碼 button', btn.is_visible() and btn.evaluate('e=>parseFloat(getComputedStyle(e).fontSize)') >= 20 and btn.bounding_box()['height'] >= 56, btn.bounding_box())
        ok(f'{w}@{int(fs*100)} paste box + 加入 kept', J.locator('#sync-join-code').is_visible() and J.locator('[data-act="sync-join"]').is_visible())
        btn.evaluate("e=>e.scrollIntoView({block:'center'})"); J.wait_for_timeout(250)
        J.screenshot(path=f'{SHOTS}/join-screen-{w}@{int(fs*100)}.png')
        J.context.close()

    # B scans -> joins (2nd phone)
    B = open_phone(cam, '老婆')
    open_settings(B); to_sync(B)
    B.locator('[data-act="sync-scan"]').click()
    ok('scanner opens full screen', wait_until(lambda: overlay(B), 3))
    wait_until(lambda: tracks_live(B) > 0, 5)
    gum = B.evaluate('()=>window.__gum[0]')
    ok('asks for the rear camera', gum and json.dumps(gum).find('environment') > 0, gum)
    try:
        B.screenshot(path=f'{SHOTS}/scanner-412.png')
    except Exception: pass
    joined = wait_until(lambda: B.evaluate('()=>!!state.syncRoom'), 15)
    ok('B decoded the QR and joined', joined and B.evaluate('()=>state.syncRoom') == code)
    ok('B is a member (2nd phone, no approval needed)', wait_until(lambda: B.evaluate('()=>!state.syncPending && currentStatus()==="online"'), 12))
    ok('scanner closed after decode', not overlay(B))
    ok('camera stopped after decode', tracks_live(B) == 0)
    ok('A sees B', wait_until(lambda: A.evaluate("()=>(state.syncDevices||[]).some(d=>d.name==='老婆')"), 10))

    # C scans -> 3rd phone needs approval
    C = open_phone(cam, '小弟')
    open_settings(C); to_sync(C)
    C.locator('[data-act="sync-scan"]').click()
    ok('C sent a join request', wait_until(lambda: C.evaluate('()=>!!state.syncRoom'), 15))
    ok('C is pending (no auto-approve)', wait_until(lambda: C.evaluate('()=>!!state.syncPending'), 6))
    ok('A got the request', wait_until(lambda: A.evaluate("()=>(state.syncJoinRequests||[]).some(r=>r.name==='小弟')"), 10))
    time.sleep(2.0)
    ok('C still pending after 2s', C.evaluate('()=>!!state.syncPending'))
    ok('C camera stopped', tracks_live(C) == 0)
    rid = A.evaluate("()=>(state.syncJoinRequests||[]).find(r=>r.name==='小弟').requestId")
    A.evaluate(f"()=>approveJoin({json.dumps(rid)}, false)")

    # close button / going to background stop the camera
    D = open_phone(cam, '路人', init="window.BarcodeDetector=undefined;")
    D.evaluate("()=>{ window.__noJoin = 1; window.joinSyncRoom = async ()=>{}; }")
    open_settings(D); to_sync(D)
    D.evaluate("()=>{ window.onQrScanned = ()=>false; }")
    D.locator('[data-act="sync-scan"]').click(); wait_until(lambda: tracks_live(D) > 0, 5)
    ok('video is playsinline + muted', D.evaluate("()=>{const v=document.querySelector('.qr-scan-video'); return !!v && v.hasAttribute('playsinline') && v.muted}"))
    try: D.screenshot(path=f'{SHOTS}/scanner-camera-412.png')
    except Exception: pass
    D.locator('[data-qr="close"]').click(); D.wait_for_timeout(300)
    ok('關閉 removes the view and stops the camera', not overlay(D) and tracks_live(D) == 0)
    D.locator('[data-act="sync-scan"]').click(); wait_until(lambda: tracks_live(D) > 0, 5)
    D.evaluate("()=>{ Object.defineProperty(document,'hidden',{configurable:true,get:()=>true}); document.dispatchEvent(new Event('visibilitychange')); }")
    D.wait_for_timeout(300)
    ok('going to background stops the camera', not overlay(D) and tracks_live(D) == 0)
    D.evaluate("()=>{ Object.defineProperty(document,'hidden',{configurable:true,get:()=>false}); }")
    D.locator('[data-act="sync-scan"]').click(); wait_until(lambda: tracks_live(D) > 0, 5)
    D.evaluate("()=>{ showSettings=false; render(); }"); D.wait_for_timeout(600)
    ok('leaving 設定 stops the camera', not overlay(D) and tracks_live(D) == 0)

    # error messages: denied / none / busy / no API
    for label, js, want in (
        ('permission denied', "window.__gumOverride = async()=>{ throw new DOMException('x','NotAllowedError'); }", '相機沒有被允許'),
        ('no camera', "window.__gumOverride = async()=>{ throw new DOMException('x','NotFoundError'); }", '找不到相機'),
        ('camera busy', "window.__gumOverride = async()=>{ throw new DOMException('x','NotReadableError'); }", '別的 App'),
        ('no camera API', "Object.defineProperty(navigator,'mediaDevices',{configurable:true,get:()=>undefined})", '不能開相機')):
        E = open_phone(cam, '錯誤')
        open_settings(E); to_sync(E)
        E.evaluate('()=>{' + js + '}')
        E.locator('[data-act="sync-scan"]').click(); E.wait_for_timeout(500)
        m = msg(E)
        ok(f'{label}: clear message', want in m, m)
        ok(f'{label}: big text', E.evaluate("()=>parseFloat(getComputedStyle(document.querySelector('.qr-scan-msg')).fontSize)") >= 20)
        if label == 'permission denied':
            ok('denied: 再試一次 shown', E.locator('[data-qr="retry"]').is_visible())
            E.screenshot(path=f'{SHOTS}/scanner-denied-412.png')
        E.locator('[data-qr="close"]').click(); E.wait_for_timeout(200)
        ok(f'{label}: 關閉 back to paste', not overlay(E) and E.locator('#sync-join-code').is_visible())
        E.context.close()

    # BarcodeDetector path (stubbed native detector) -> join flow
    N = open_phone(cam, '原生', init="""
      window.BarcodeDetector = class { static async getSupportedFormats(){ return ['qr_code']; }
        constructor(o){ window.__bdFormats = o && o.formats; } async detect(){ window.__bdCalls=(window.__bdCalls||0)+1; return window.__bdValue ? [{rawValue: window.__bdValue}] : []; } };""")
    open_settings(N); to_sync(N)
    N.evaluate(f"()=>{{ window.__bdValue = {json.dumps('https://example.org/?room=' + code)}; }}")
    N.locator('[data-act="sync-scan"]').click()
    ok('BarcodeDetector used when present', wait_until(lambda: N.evaluate('()=>window.__bdCalls||0') > 0, 5) and N.evaluate('()=>window.__bdFormats') == ['qr_code'])
    ok('native path also runs the join flow (pending, 3rd+)', wait_until(lambda: N.evaluate('()=>!!state.syncRoom && !!state.syncPending'), 12))
    rid = wait_until(lambda: A.evaluate("()=>((state.syncJoinRequests||[]).find(r=>r.name==='原生')||{}).requestId"), 8)
    if rid: A.evaluate(f"()=>approveJoin({json.dumps(rid)}, false)")
    ok('jsqr.js not loaded when native works', N.evaluate("()=>typeof window.jsQR") == 'undefined')

    # WebKit iPhone standalone: jsQR path, a wrong QR first, then the invite
    try:
        wk = p.webkit.launch()
    except Exception as e:
        wk = None; print('webkit unavailable', e)
    if wk:
        # Playwright WebKit has no fake camera (and canvas.captureStream crashes it), so the
        # camera is stubbed; decoding runs the real jsQR reader on a painted QR.
        W = open_phone(wk, '阿姨', kind='ios', init="""
          window.__qrCanvas = document.createElement('canvas'); window.__qrCanvas.width = 480; window.__qrCanvas.height = 480;
          window.__qrCanvas.videoWidth = 480; window.__qrCanvas.videoHeight = 480;
          window.__paintQr = (text) => new Promise((res) => { const q = qrcode(0,'M'); q.addData(text); q.make(); const img = new Image();
            img.onload = () => { const c = window.__qrCanvas.getContext('2d'); c.fillStyle='#fff'; c.fillRect(0,0,480,480); c.imageSmoothingEnabled=false; c.drawImage(img,40,40,400,400); res(1); };
            img.src = q.createDataURL(8, 4); });
        """)
        ok('WebKit has no BarcodeDetector (jsQR path)', W.evaluate("()=>typeof window.BarcodeDetector") == 'undefined')
        open_settings(W); to_sync(W)
        # camera denied on iPhone -> message
        W.evaluate("()=>{ navigator.mediaDevices.getUserMedia = async()=>{ throw new DOMException('x','NotAllowedError'); }; }")
        W.locator('[data-act="sync-scan"]').click(); W.wait_for_timeout(500)
        ok('WebKit: denied message', '相機沒有被允許' in msg(W), msg(W))
        ok('WebKit: video playsinline', W.evaluate("()=>document.querySelector('.qr-scan-video').hasAttribute('playsinline')"))
        W.screenshot(path=f'{SHOTS}/scanner-denied-ios.png')
        W.locator('[data-qr="close"]').click(); W.wait_for_timeout(200)
        ok('WebKit: 關閉 works', not overlay(W))
        r = W.evaluate("""async()=>{ const rd = await makeQrReader(); await window.__paintQr('https://example.com/not-an-invite');
             const v = await rd.read(window.__qrCanvas); return [rd.kind, v]; }""")
        ok('WebKit: jsQR decodes a QR', r == ['jsqr', 'https://example.com/not-an-invite'], r)
        ok('WebKit: jsqr.js loaded from the app (no CDN)', W.evaluate("()=>typeof window.jsQR==='function' && [...document.scripts].some(s=>/\\/jsqr\\.js$/.test(s.src) && s.src.startsWith(location.origin))"))
        W.evaluate("()=>{ navigator.mediaDevices.getUserMedia = ()=>new Promise(()=>{}); openQrScanner(); }"); W.wait_for_timeout(300)
        bad = W.evaluate("()=>onQrScanned('https://example.com/not-an-invite')")
        ok('WebKit: wrong QR -> warning, keeps scanning', bad is False and '不是房間的邀請' in msg(W) and overlay(W), msg(W))
        W.screenshot(path=f'{SHOTS}/scanner-wrongqr-ios.png')
        inv = APP.rstrip('/') + '/?room=' + code
        v = W.evaluate(f"""async()=>{{ const rd = await makeQrReader(); await window.__paintQr({json.dumps(inv)}); return await rd.read(window.__qrCanvas); }}""")
        ok('WebKit: jsQR reads the invite', v == inv)
        W.evaluate(f"()=>onQrScanned({json.dumps(v)})")
        ok('WebKit: invite -> join flow (pending, 3rd+)', wait_until(lambda: W.evaluate('()=>!!state.syncRoom && !!state.syncPending'), 12))
        ok('WebKit: scanner closed', not overlay(W))
        rid = wait_until(lambda: A.evaluate("()=>((state.syncJoinRequests||[]).find(r=>r.name==='阿姨')||{}).requestId"), 8)
        if rid: A.evaluate(f"()=>approveJoin({json.dumps(rid)}, false)")
        wk.close()

    # precache + no CDN
    sw = A.evaluate("async()=>await (await fetch('sw.js?x='+Date.now())).text()")
    ok('sw precaches qrcode.js + jsqr.js', "'./jsqr.js'" in sw and "'./qrcode.js'" in sw and re.search(r'auction-bid-v1[3-9][0-9]', sw) is not None)
    ok('jsqr.js served by the app', A.evaluate("async()=>{const r=await fetch('jsqr.js'); const t=await r.text(); return r.ok && t.includes('jsQR')}"))
    ok('no external scripts', A.evaluate("()=>[...document.scripts].every(s=>!s.src || s.src.startsWith(location.origin))"))
    ok('no JS errors', not errors, errors)
    cam.close(); plain.close()

bad = [n for n, c in res if not c]
print(f'=== {len(res)-len(bad)}/{len(res)} passed', 'FAILED: ' + '; '.join(bad) if bad else '')
sys.exit(1 if bad else 0)
