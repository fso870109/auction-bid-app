# 全體進度 between separate phones (no room), against a LOCAL sync server copy only (127.0.0.1:8787).
# v131 behaviour: B receives the number but stays frozen. v132: B follows A's count and speed.
import sys,time,json,os; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
APP=os.environ.get('APP','http://127.0.0.1:8830/')
OLD='http://127.0.0.1:8831/'   # v131 copy, for the old-protocol check
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else '  '+str(x)))
    if not c: fails.append(n)
HOOK="""(()=>{window.__tx=[];window.__rx=[];const S=WebSocket.prototype.send;WebSocket.prototype.send=function(d){try{const m=JSON.parse(d);if(m.type==='gp-set')__tx.push(m)}catch(e){}return S.call(this,d)};
const W=window.WebSocket;function H(u,p){const w=p?new W(u,p):new W(u);w.addEventListener('message',e=>{try{const m=JSON.parse(e.data);if(m.type==='gp')__rx.push(m)}catch(x){}});return w}H.prototype=W.prototype;['CONNECTING','OPEN','CLOSING','CLOSED'].forEach(k=>H[k]=W[k]);window.WebSocket=H;})();"""
def phone(b,url,**kw):
    st=base_state('morning',**kw)
    ctx=b.new_context(viewport={"width":412,"height":915},service_workers='block')
    pg=ctx.new_page()
    pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);"%json.dumps(json.dumps(st,ensure_ascii=False)))
    pg.add_init_script(HOOK)
    pg.goto(url+"?t=%d"%id(pg),wait_until="domcontentloaded"); pg.wait_for_timeout(900)
    for _ in range(30):
        if pg.evaluate("window.__gp && window.__gp.status()")=='online': break
        time.sleep(0.3)
    return pg
def cur(pg,mid='m1'): return pg.evaluate(f"()=>{{const a=state.progressAnchors.morning['{mid}']; return [currentOf('{mid}','morning'), a&&a.number, a&&!!a.paused, (typeof lotsPerMin==='function')?lotsPerMin('{mid}','morning'):null]}}")
def wait_for(fn,secs=5):
    t=time.time()
    while time.time()-t<secs:
        if fn(): return time.time()-t
        time.sleep(0.05)
    return None
def slider(pg,val):
    pg.evaluate("()=>{showSettings=true; render();}"); pg.wait_for_timeout(200)
    pg.evaluate(f"()=>{{const el=document.getElementById('lots-per-min'); el.scrollIntoView(); el.value='{val}'; el.dispatchEvent(new Event('input',{{bubbles:true}})); el.dispatchEvent(new Event('change',{{bubbles:true}}));}}"); pg.wait_for_timeout(150)
    pg.evaluate("()=>{showSettings=false; render();}")
with sync_playwright() as p:
    b=browser(p)
    A=phone(b,APP,lotsPerMin=6); B=phone(b,APP,lotsPerMin=4); C=phone(b,APP,lotsPerMin=4,autoAdvance=False)
    print('status A,B,C:', [x.evaluate("window.__gp.status()") for x in (A,B,C)], ' version', A.evaluate('APP_VERSION'))
    # 1. A sets 第一台 1050 and counts at 6/分; B (own speed 4, never started) and C (自動前跳 off)
    t0=time.time(); A.evaluate("()=>{setProgress('m1',1050,'morning'); render();}")
    dt=wait_for(lambda: cur(B)[1]==1050)
    print(f'B got 1050 after {dt:.2f}s ->', cur(B))
    rows=[]
    for t in (15,30,60):
        time.sleep(max(0,t-(time.time()-t0)))
        rows.append([t,cur(A),cur(B),cur(C)]); print(f't+{t}s  A', rows[-1][1], ' B', rows[-1][2], ' C(自動前跳關)', rows[-1][3])
    ok('B counts along with A at A\'s speed (6/分), same number at 15/30/60s', all(r[1][0]==r[2][0] and r[2][3]==6 and not r[2][2] for r in rows) and rows[-1][2][0]==1056, rows)
    ok('C with 自動前跳 off stays on 1050', all(r[3][0]==1050 for r in rows), rows)
    # 2. speed alone: A releases the slider at 9 → B adopts it; also a stopped 台 carries the new speed
    A.evaluate("()=>{setProgress('m2',3010,'morning'); pauseProgress('m2','morning'); render();}"); wait_for(lambda: cur(B,'m2')[1]==3010 and cur(B,'m2')[2])
    txA=A.evaluate("__tx.length"); rxB=B.evaluate("__rx.length")
    t1=time.time(); slider(A,9)
    dt=wait_for(lambda: cur(B)[3]==9 and cur(B,'m2')[3]==9)
    print(f'speed 9 reached B after {dt and round(dt,2)}s; A sent {A.evaluate("__tx.length")-txA} msgs for it')
    time.sleep(20)
    a,bb=cur(A),cur(B); print('after +20s at 9/分  A', a, ' B', bb, ' B 第二台', cur(B,'m2'))
    ok('slider release alone is broadcast; B now counts at 9 and matches A', bb[3]==9 and a[0]==bb[0], [a,bb])
    ok('stopped 第二台 got the new speed but stays stopped on 3010', cur(B,'m2')[:3]==[3010,3010,True] and cur(B,'m2')[3]==9, cur(B,'m2'))
    ok('one slider release = one message per affected 台 (no per-second traffic)', A.evaluate("__tx.length")-txA<=2, A.evaluate("__tx.length")-txA)
    # 3. A pauses → B pauses
    A.evaluate("()=>{pauseProgress('m1','morning'); render();}")
    wait_for(lambda: cur(B)[2])
    n=cur(A)[0]; time.sleep(8); ok('A paused → B paused on the same number', cur(B)[0]==n and cur(B)[2] and cur(A)[0]==n, [cur(A),cur(B)])
    # 4. echo guard: B and C never send anything back
    ok('receivers re-send nothing they received (B, C sent 0 gp-set)', B.evaluate("__tx.length")==0 and C.evaluate("__tx.length")==0, [B.evaluate("__tx.length"),C.evaluate("__tx.length")])
    # 5. 2-minute re-send: only the setter re-sends, server stores nothing new, no broadcast
    A.evaluate("()=>{resumeProgress('m1','morning'); render();}"); wait_for(lambda: not cur(B)[2]); time.sleep(1)
    rxB=B.evaluate("__rx.length"); txA=A.evaluate("__tx.length")
    A.evaluate("()=>window.__gp.resendNow()"); time.sleep(1.5)
    ok('re-send goes out from A once per running 台', A.evaluate("__tx.length")-txA==1 and A.evaluate("__tx.slice(-1)[0].resend")==1, A.evaluate("__tx.slice(-1)"))
    ok('re-send causes no broadcast to B (server already has it)', B.evaluate("__rx.length")==rxB, B.evaluate("__rx.length")-rxB)
    ok('B re-sends nothing on its own (not the setter)', B.evaluate("Object.keys(window.__gp.own()).length")==0 and B.evaluate("()=>{window.__gp.resendNow(); return __tx.length}")==0)
    # 6. old protocol: a v131 phone (no speed field) sets 第三台 → v132 B counts at its own speed
    O=phone(b,OLD,lotsPerMin=5)
    print('old phone version', O.evaluate('APP_VERSION'), O.evaluate("window.__gp.status()"))
    O.evaluate("()=>{setProgress('m3',3600,'morning'); render();}")
    wait_for(lambda: cur(B,'m3')[1]==3600)
    sent=O.evaluate("__tx.slice(-1)[0]"); print('v131 message anchor:', sent['anchor'])
    ok('v131 message has no speed field', 'rate' not in sent['anchor'])
    time.sleep(16)
    ok('v132 B accepts it and counts at its own 設定 speed (4/分)', cur(B,'m3')[1]==3600 and not cur(B,'m3')[2] and cur(B,'m3')[3]==4 and cur(B,'m3')[0]==3601, cur(B,'m3'))
    # and v131 still receives v132 messages (with rate) without trouble
    A.evaluate("()=>{setProgress('m1',1200,'morning'); render();}")
    wait_for(lambda: cur(O)[1]==1200)
    ok('v131 phone still receives a v132 number (it shows it, as before)', cur(O)[1]==1200, cur(O))
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
