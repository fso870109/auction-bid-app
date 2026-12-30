# v182: 馬鈴 → 馬鈴薯; re-import detects duplicates before 15:00 even after
# imported 明日 items move to 今日. Mocked API, fake PIN, 全體進度 off.
# Android 412 Chromium + iPhone 390 WebKit.
import sys, os, json, datetime
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
APP=os.environ.get('APP','http://127.0.0.1:8816/')
ITEMS=[
 {'id':'綜:馬鈴','row':'綜','item':'馬鈴','qty':2,'qtyRaw':'2','unit':'件','note':''},
 {'id':'蔥:九層','row':'蔥','item':'九層','qty':1,'qtyRaw':'1','unit':'件','note':''},
 {'id':'綜:高麗','row':'綜','item':'高麗菜','qty':3,'qtyRaw':'3','unit':'件','note':''},
]
fails=[]
def ok(n,c,x=''):
 print(('PASS ' if c else 'FAIL ')+n+('' if c else '  '+str(x)[:500]),flush=True)
 if not c: fails.append(n)

def run(b,p,iphone,hour):
 T=('iphone390-webkit' if iphone else 'android412')+f' {hour:02d}:00: '
 cal=datetime.date.today()
 market=cal+datetime.timedelta(days=1 if hour>=15 else 0)
 today=market.isoformat()
 tomorrow=(market+datetime.timedelta(days=1)).isoformat()
 st=base_state('morning',tab='note'); st['day']=today; st['planItems']=[]
 if iphone:
   dev=dict(p.devices['iPhone 14']); dev['viewport']={'width':390,'height':844}
   ctx=b.new_context(**dev,service_workers='block',timezone_id='Asia/Taipei')
 else:
   ctx=b.new_context(viewport={'width':412,'height':915},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Taipei')
 ctx.add_init_script("""(()=>{const R=Date;const d=new R(%d,%d,%d,%d,0,0);const off=d.getTime()-R.now();
 class F extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}}
 window.Date=F;})();"""%(cal.year,cal.month-1,cal.day,hour))
 ctx.add_init_script("if(!localStorage.getItem('ty-auction-bid-v1'))localStorage.setItem('ty-auction-bid-v1',%s);"%json.dumps(json.dumps(st,ensure_ascii=False)))
 pg=ctx.new_page(); errs=[]
 pg.on('pageerror',lambda e:errs.append(str(e)[:200]))
 def handle(route,req):
   hdr={'Access-Control-Allow-Origin':req.headers.get('origin') or '*','Access-Control-Allow-Headers':'X-Pin, Authorization, Content-Type'}
   day=(parse_qs(urlparse(req.url).query).get('date') or [''])[0]
   route.fulfill(status=200,content_type='application/json',headers=hdr,body=json.dumps({'ok':True,'forDay':day,'boardDate':'','count':len(ITEMS),'items':ITEMS},ensure_ascii=False))
 pg.route('**/order-board.gokidsouting-tw.workers.dev/**',handle)
 pg.goto(APP+'?t=%d'%id(pg),wait_until='domcontentloaded');pg.wait_for_timeout(1000)
 pg.evaluate("()=>{state.globalProgress=false;state.syncRoom='';state.planItems=[];localStorage.setItem('ty-auction-bid-order-board-v1',JSON.stringify({pin:'246810',boundRoom:''}));openPlan();render();}")
 ok(T+'version is v182 or later',int(pg.evaluate("()=>APP_VERSION")[1:])>=182,pg.evaluate("()=>APP_VERSION"))
 ok(T+'全體進度 off',pg.evaluate("()=>state.globalProgress") is False)
 ok(T+'clock and target days',pg.evaluate("(x)=>new Date().getHours()===x[0] && todayStr()===x[1] && planTargetDay('tomorrow')===x[2]",[hour,today,tomorrow]),pg.evaluate("()=>[new Date().getHours(),todayStr(),planTargetDay('tomorrow')]"))
 grid=pg.evaluate("""()=>{
   const prev=planGridTab,pv=planVariantPick;planVariantPick=null;let found=false;
   for(const t of PLAN_GRID_TABS){planGridTab=t.id;const d=document.createElement('div');d.innerHTML=renderPlanGrid();
     if([...d.querySelectorAll('[data-act="plan-tap-item"]')].some(b=>b.dataset.name==='馬鈴薯'))found=true;}
   planGridTab=prev;planVariantPick=pv;
   return {found,mapped:orderBoardPlanText('馬鈴'),crop:ITEM_CATALOG.some(c=>c.l==='馬鈴薯'),
     score:planLotMatchScore({text:orderBoardPlanText('馬鈴')},{item:'馬鈴薯'})};
 }""")
 ok(T+'馬鈴 → 馬鈴薯 grid label',grid['mapped']=='馬鈴薯' and grid['found'] and grid['crop'] and grid['score']>0,grid)

 def preview():
   pg.locator('[data-act="ob-import"]').first.tap()
   pg.wait_for_selector('.ob-sheet',timeout=5000);pg.wait_for_timeout(250)
   return pg.evaluate("""()=>[...document.querySelectorAll('.ob-row')].map(r=>({
     name:r.querySelector('.ob-name').childNodes[0].textContent.trim(),
     checked:r.querySelector('.ob-check').getAttribute('aria-checked')==='true',
     dup:!!r.querySelector('.ob-dup')&&r.querySelector('.ob-dup').textContent==='已匯入'}))""")
 rows=preview()
 ok(T+'first preview has new checked items',[r['name'] for r in rows]==['馬鈴薯','九層塔','高麗菜'] and all(r['checked'] and not r['dup'] for r in rows),rows)
 pg.locator('[data-act="ob-confirm"]').tap();pg.wait_for_timeout(500)
 first=pg.evaluate("()=>state.planItems.map(p=>({id:p.id,text:p.text,forDay:p.forDay,sourceId:p.sourceId,done:p.done}))")
 expected=tomorrow if hour<15 else today  # v184: next auction day; imported items keep that forDay
 ok(T+'first import saved to expected day (existing promotion unchanged)',[x['text'] for x in first]==['馬鈴薯','九層塔','高麗菜'] and all(x['forDay']==expected for x in first),first)

 rows=preview()
 ok(T+'re-import: all show 已匯入 and are unchecked',len(rows)==3 and all(r['dup'] and not r['checked'] for r in rows),rows)
 ok(T+'confirm shows 0 and disabled',pg.locator('[data-act="ob-confirm"]').is_disabled() and '確認匯入（0 項）' in pg.locator('[data-act="ob-confirm"]').inner_text())
 pg.locator('[data-act="ob-confirm"]').evaluate("b=>b.click()")
 pg.evaluate("()=>confirmOrderBoardImport()")
 second=pg.evaluate("()=>state.planItems.map(p=>p.id)")
 ok(T+'confirm adds 0 duplicates',second==[x['id'] for x in first],second)
 pg.locator('.ob-sheet .sheet-actions [data-act="modal-cancel"]').tap()
 pg.wait_for_selector('.ob-sheet',state='detached',timeout=5000)

 rules=pg.evaluate("""()=>{
   const saved=state.planItems, today=todayStr(), target=planTargetDay('tomorrow');
   const y=addDaysIso(today,-1), later=addDaysIso(target,1);
   const check=(p)=>{state.planItems=[Object.assign({id:'x',text:'其他',forDay:target,done:false},p)];
     return orderBoardAlreadyImported('ABC','ob:test',target);};
   const out={
     targetSource:check({sourceId:'ob:test'}),
     targetName:check({text:' abc '}),
     todaySource:check({forDay:today,sourceId:'ob:test'}),
     todayNameImported:check({forDay:today,text:'abc',sourceId:'ob:other'}),
     todayNameManual:check({forDay:today,text:'abc'}),
     todayNameOtherSource:check({forDay:today,text:'abc',sourceId:'other:1'}),
     doneToday:check({forDay:today,sourceId:'ob:test',text:'abc',done:true}),
     doneTarget:check({sourceId:'ob:test',text:'abc',done:true}),
     yesterday:check({forDay:y,sourceId:'ob:test',text:'abc'}),
     later:check({forDay:later,sourceId:'ob:test',text:'abc'}),
     unrelatedToday:check({forDay:today,sourceId:'ob:other',text:'番茄'})
   };
   state.planItems=saved;return out;
 }""")
 exp={'targetSource':True,'targetName':True,'todaySource':True,'todayNameImported':False,
      'todayNameManual':False,'todayNameOtherSource':False,'doneToday':False,'doneTarget':False,
      'yesterday':False,'later':False,'unrelatedToday':False}
 ok(T+'dedupe rules match specification',rules==exp,rules)
 ok(T+'no page errors',not errs,errs)
 ctx.close()

with sync_playwright() as p:
 b=browser(p)
 for h in (9,18): run(b,p,False,h)
 b.close()
 wb=p.webkit.launch()
 for h in (9,18): run(wb,p,True,h)
 wb.close()
print('RESULT','ALL PASS' if not fails else 'FAILED %d: %s'%(len(fails),fails))
sys.exit(1 if fails else 0)
