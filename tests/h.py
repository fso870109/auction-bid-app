import json, datetime
from playwright.sync_api import sync_playwright
URL="http://127.0.0.1:8816/"
CUTOFF=15
def base_state(half='afternoon', **kw):
    # market day = the app's todayStr(): after the day cutoff hour (default 15:00) it is tomorrow
    n=datetime.datetime.now(); d=(n.date()+datetime.timedelta(days=1 if n.hour>=CUTOFF else 0)).isoformat()
    st={"setupDone":True,"sellerCode":"1234","currentHalf":half,"tab":"note","day":d,"lots":[]}
    # never publish test 現在 numbers to the real shared progress (全體進度) of the next auction day
    st["globalProgress"]=False
    st.update(kw); return st
def open_page(b, w, fs, st, url=URL, h=None):
    H={320:640,360:780,412:915,461:1000}
    ctx=b.new_context(viewport={"width":round(w/fs),"height":round((h or H[w])/fs)},device_scale_factor=2.625*fs,is_mobile=True,has_touch=True,service_workers='block')
    pg=ctx.new_page()
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);"%json.dumps(json.dumps(st,ensure_ascii=False)))
    pg.goto(url+"?t=%d"%id(pg),wait_until="domcontentloaded"); pg.wait_for_timeout(900)
    return pg
def browser(p): return p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
