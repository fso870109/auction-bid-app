# v181: Frank's approved exact 批菜板 name mappings. Mocked API, fake PIN, 全體進度 off.
# Android 412 Chromium + iPhone 390 WebKit.
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
from wk import open_wk
APP = os.environ.get('APP', 'http://127.0.0.1:8816/')
FAKE_PIN = '246810'
CASES = [
 ('綜','紅蘿','胡蘿蔔'), ('綜','綠花','青花菜'), ('綜','白花','花椰菜'),
 ('惠','綠苦','綠苦瓜'), ('泉','大A','大陸妹'), ('建','地散','地瓜葉'),
 ('麗','卦菜','芥菜'), ('菇','金針','金絲菇'), ('菇','麻猴','猴頭菇'),
 ('建','白花筍','芥藍芽'),
]
fails=[]
def ok(n,c,x=''):
 print(('PASS ' if c else 'FAIL ')+n+('' if c else '  '+str(x)[:500]),flush=True)
 if not c: fails.append(n)

def run(pg,T):
 pg.evaluate("()=>{state.globalProgress=false; state.syncRoom=''; state.planItems=[]; localStorage.setItem('ty-auction-bid-order-board-v1',JSON.stringify({pin:'246810',boundRoom:''})); openPlan(); render();}")
 pg.wait_for_timeout(200)
 ok(T+'version is v181 or later',int(pg.evaluate("()=>APP_VERSION")[1:])>=181,pg.evaluate("()=>APP_VERSION"))
 ok(T+'全體進度 off',pg.evaluate("()=>state.globalProgress") is False)
 data=pg.evaluate("""(cases)=>{
   const prev=planGridTab, pv=planVariantPick; const grid=[]; const cropLabels=new Set();
   planVariantPick=null;
   for(const tab of PLAN_GRID_TABS){
     planGridTab=tab.id;
     const d=document.createElement('div'); d.innerHTML=renderPlanGrid();
     for(const b of d.querySelectorAll('[data-act="plan-tap-item"]')) grid.push(b.dataset.name);
     for(const c of planGridCrops(tab.id).list) cropLabels.add(c.l);
   }
   planGridTab='gourd'; planVariantPick={kind:'vars',crop:findCrop('苦瓜')};
   const bitterGrid=document.createElement('div'); bitterGrid.innerHTML=renderPlanGrid();
   for(const b of bitterGrid.querySelectorAll('[data-act="plan-tap-item"]')) grid.push(b.dataset.name);
   planGridTab=prev; planVariantPick=pv;
   const rows=cases.map(([row,item,target])=>{
     const mapped=orderBoardPlanText(item);
     const plan={text:mapped};
     let c=ITEM_CATALOG.find(c=>c.l===target), lot=c&&c.n;
     if(!c){
       for(const crop of ITEM_CATALOG){
         const v=(crop.s||[]).find(v=>v.l===target);
         if(v){c=crop;lot=v.n;break;}
       }
     }
     return {item,mapped,grid:grid.includes(target),
       search:target==='猴頭菇'&&planSuggestList(target).includes(target),
       catalog:!!c, crop:c&&c.l,
       score:c?planLotMatchScore(plan,{item:lot}):0,
       resolved:(()=>{const r=resolvePlanName(mapped);return r.crop?r.crop.l:''})()};
   });
   return {rows,map:Object.assign({},ORDER_BOARD_NAME_MAP),
     pea:planLotMatchScore({text:'花椰菜'},{item:'豌豆-白花'}),
     flower:planLotMatchScore({text:'金絲菇'},{item:'金針花'}),
     white:orderBoardPlanText('白花'),
     existing:['九層','娃娃菜','青蔥','高麗菜','測試菜甲'].map(orderBoardPlanText)};
 }""",CASES)
 V185_MAP={'香': '香菜', '大瓜': '大黃瓜', '芹': '芹菜', '白芹': '芹菜', '西芹': '西洋芹菜', '韭': '韭菜', '韭黃': '韭菜黃', '大辣': '辣椒', '小辣': '辣椒', '糯米': '糯米椒', '紅蔥': '紅蔥頭', '青莧': '莧菜', '水空': '水蕹菜', '龍鬚': '龍鬚菜', '蚵白': '蚵仔白', '芥蘭': '芥藍', '卦仁': '芥菜仁', '紫高麗': '紫高麗菜', '白苦': '白苦瓜', '小蘆': '蘆筍', '削蘆': '蘆筍', '大蘆': '蘆筍', '長豆': '菜豆', '蒲瓜': '蒲仔', '平蒲': '蒲仔', '箭筍': '箭竹筍', '麻筍': '麻竹筍', '栗南': '南瓜', '水果椒': '水果彩椒', '巴西里': '巴西利', '豆芽': '綠豆芽', '嫩豆芽': '綠豆芽', '美生': '美生菜', '雙色': '綜合菇', '美白': '美白菇', '黑美人': '黑美人菇', '玉筍': '玉米筍', '地葉': '地瓜葉', '水A': '水耕萵苣菜', '山菠': '角葉菠菜', '山東白': '包頭蓮', '紫蔥': '紫洋蔥', '紫蘿': '紫蘿蔔', '山茘': '山茼蒿', '山茼': '山茼蒿', '白精': '白精靈菇', '黑珍': '黑珍珠菇', '大金': '金絲菇（大包）', '韓小': '韓小菇'}
 ok(T+'explicit map contains exactly the 10 approved entries plus v182 馬鈴 and v185 entries',data['map']==dict([(i,t) for _,i,t in CASES]+[('馬鈴','馬鈴薯')]+list(V185_MAP.items())),data['map'])
 for (row,item,target),r in zip(CASES,data['rows']):
   ok(T+f'{item} → {target}',r['mapped']==target,r)
   if target == '猴頭菇':
     # 猴頭菇 is a catalog crop, but is shown only when searching 選品項.
     ok(T+f'{target} is a catalog crop label available through search ({item})',r['search'] and r['catalog'] and r['crop']==target,r)
   elif target == '綠苦瓜':
     ok(T+f'{target} is a 選品項 variety label ({item})',r['grid'] and r['catalog'] and r['crop']=='苦瓜',r)
   elif target == '芥藍芽':
     ok(T+f'{target} is a 選品項 variety label ({item})',r['grid'] and r['catalog'] and r['crop']=='芥藍',r)
   else:
     ok(T+f'{target} is a 選品項 crop label ({item})',r['grid'] and r['catalog'] and r['crop']==target,r)
   ok(T+f'{target} matches its auction lot ({item})',r['score']>0 and r['resolved']==r['crop'],r)
 ok(T+'白花 no longer matches 豌豆',data['pea']==0,data['pea'])
 ok(T+'金針 mapping does not match 金針花',data['flower']==0,data['flower'])
 ok(T+'綠苦瓜 is a 苦瓜 variety; 綠苦 maps to 綠苦瓜',
    pg.evaluate("()=>{const r=resolvePlanName('綠苦瓜');return r.level==='variety' && r.crop.l==='苦瓜' && r.variety.n==='苦瓜-青大米' && orderBoardPlanText('綠苦')==='綠苦瓜';}"))
 ok(T+'existing fallback matching unchanged',data['existing']==['九層塔','包裝娃娃菜','蔥','高麗菜','測試菜甲'],data['existing'])

 items=[{'id':row+':'+item,'row':row,'item':item,'qty':1,'qtyRaw':'1','unit':'件','note':''} for row,item,_ in CASES]
 def handle(route,req):
   hdr={'Access-Control-Allow-Origin':req.headers.get('origin') or '*','Access-Control-Allow-Headers':'X-Pin, Authorization, Content-Type'}
   from urllib.parse import urlparse,parse_qs
   day=(parse_qs(urlparse(req.url).query).get('date') or [''])[0]
   route.fulfill(status=200,content_type='application/json',headers=hdr,body=json.dumps({'ok':True,'forDay':day,'boardDate':'','count':len(items),'items':items},ensure_ascii=False))
 pg.route('**/order-board.gokidsouting-tw.workers.dev/**',handle)
 pg.locator('[data-act="ob-import"]').first.tap()
 pg.wait_for_selector('.ob-sheet',timeout=5000)
 preview=pg.evaluate("""()=>[...document.querySelectorAll('.ob-row')].map(r=>[r.querySelector('.ob-name').childNodes[0].textContent.trim(),(r.querySelector('.ob-note')||{}).textContent||''])""")
 ok(T+'preview shows mapped names', [p[0] for p in preview]==[t for _,_,t in CASES],preview)
 ok(T+'preview keeps original-name hint',[f'批菜板：{i}' in p[1] for p,(_,i,_) in zip(preview,CASES)]==[True]*len(CASES),preview)
 pg.locator('[data-act="ob-confirm"]').tap(); pg.wait_for_timeout(400)
 plans=pg.evaluate("()=>state.planItems.map(p=>p.text)")
 ok(T+'imported plans use mapped names',plans==[t for _,_,t in CASES],plans)
 ok(T+'no page errors',not pg.errs,pg.errs)

def mk(): return base_state('morning',tab='note')
with sync_playwright() as p:
 b=browser(p)
 ctx=b.new_context(viewport={'width':412,'height':915},is_mobile=True,has_touch=True,service_workers='block')
 pg=ctx.new_page(); pg.errs=[]
 pg.on('pageerror',lambda e:pg.errs.append(str(e)[:200]))
 pg.add_init_script("localStorage.setItem('ty-auction-bid-v1',%s);"%json.dumps(json.dumps(mk(),ensure_ascii=False)))
 pg.goto(APP+'?t=%d'%id(pg),wait_until='domcontentloaded'); pg.wait_for_timeout(1000)
 run(pg,'android412: '); b.close()
 wb=p.webkit.launch(); pg=open_wk(wb,p,mk(),url=APP)
 run(pg,'iphone390-webkit: '); wb.close()
print('RESULT','ALL PASS' if not fails else 'FAILED %d: %s'%(len(fails),fails))
sys.exit(1 if fails else 0)
