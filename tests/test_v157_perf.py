# v157: 拍賣中 page must not recompute the 上半場 3xxx split per lot cell (v147 lag, Frank 12/06).
import sys, json, random, time
from h import *
URL2=sys.argv[1] if len(sys.argv)>1 else URL
random.seed(3)
res=[]
def ok(c,msg,extra=''):
    res.append(bool(c)); print(('PASS ' if c else 'FAIL ')+msg+(' '+str(extra) if extra!='' else ''))
def lots(n,d):
    out=[];used=set()
    for i in range(n):
        half='morning' if i%2==0 else 'afternoon'
        if half=='morning': m=random.choice(['m1','m2','m3']); num={'m1':random.randint(1001,1999),'m2':random.randint(3001,3499),'m3':random.randint(3500,3999)}[m]
        else: m=random.choice(['a1','a2','a3']); num={'a1':random.randint(5001,5999),'a2':random.randint(2500,4999),'a3':random.randint(6001,6999)}[m]
        if num in used: continue
        used.add(num); out.append({"id":f"L{i}","day":d,"half":half,"machineId":m,"number":num,"item":"高麗菜","status":random.choice(['pending']*5+['won','passed']),"priority":"watch","qty":1,"createdAt":1,"updatedAt":1})
    return out
st=base_state('morning',tab='live',autoSave4=True)
st['lots']=lots(400,st['day'])
COUNT="""()=>{const o=computeMorningSplitInfo; window.__n=0; computeMorningSplitInfo=function(){window.__n++; return o.apply(this,arguments)};}"""
with sync_playwright() as p:
    b=browser(p); pg=open_page(b,412,1,st,url=URL2)
    ok(pg.evaluate("APP_VERSION")>='v157', 'version', pg.evaluate("APP_VERSION"))
    # today's split moved: 第三台 現在 3300 (water runs 3001-3299)
    pg.evaluate("()=>{state.currentHalf='morning'; state.tab='live'; setProgress('m3',3300,'morning'); setProgress('m2',3120,'morning'); render();}")
    pg.wait_for_timeout(500)
    # same screen with and without the per-pass memo
    same=pg.evaluate("""()=>{renderPassId+=1; invalidateMorningSplit(); renderPassActive=true; let a; try{a=renderTab()}finally{renderPassActive=false}
        const b=renderTab(); return [a===b, a.length]}""")
    ok(same[0], 'live page html identical with memo vs without', same[1])
    ok(pg.evaluate("()=>[seriesOf(3299,'morning').key,seriesOf(3300,'morning').key,seriesOf(3300,'morning').lo,morningOwnerOf(3250).id,morningOwnerOf(3400).id].join()")=='30xx,35xx,3300,m2,m3','split still 3300 (v147)')
    pg.evaluate(COUNT)
    pg.evaluate("()=>{window.__n=0; render();}")
    n=pg.evaluate("()=>window.__n")
    ok(n<=6, 'split worked out a few times per render, not per cell', n)
    # a 現在 tap inside the same pass sequence still moves the split
    pg.evaluate("()=>{setProgress('m3',3250,'morning'); render();}")
    ok(pg.evaluate("()=>seriesOf(3260,'morning').lo")==3250 and pg.evaluate("()=>morningOwnerOf(3260).id")=='m3', 'new 現在 3250 moves split at once')
    # timing budget at 6x CPU: average renderLive per pass
    cdp=pg.context.new_cdp_session(pg); cdp.send('Emulation.setCPUThrottlingRate',{'rate':6})
    t=pg.evaluate("""()=>{const ts=[]; for(let i=0;i<10;i++){const t0=performance.now(); renderPassId+=1; invalidateMorningSplit(); renderPassActive=true; try{renderTab()}finally{renderPassActive=false} ts.push(performance.now()-t0)} ts.sort((a,b)=>a-b); return ts[5]}""")
    ok(t<40, '拍賣中 page build at 6x CPU, 400 lots: median < 40 ms', round(t))
    # keypad still fast: tap 1 2 3 4 on 抄號 (auto save) at 6x
    pg.evaluate("()=>{state.tab='note'; render(); draftItem='高麗菜'; itemLocked=true; render();}"); pg.wait_for_timeout(300)
    used=set(pg.evaluate("()=>state.lots.map(l=>l.number)")); num=str(next(n for n in range(1500,1999) if n not in used))
    n0=pg.evaluate("()=>state.lots.length")
    hs=[]
    for k in num:
        hs.append(pg.evaluate("(k)=>{const t0=performance.now(); document.querySelector(`.keypad .key[data-v=\"${k}\"]`).click(); return performance.now()-t0}", k))
    ok(pg.evaluate("()=>state.lots.length")==n0+1, '4th digit saved', num)
    ok(max(hs[:3])<60 and hs[3]<150, 'keypad handler at 6x: digits < 60 ms, save < 150 ms', [round(x) for x in hs])
    b.close()
print('RESULT', 'ALL PASS' if all(res) else 'FAILURES')
