# v185: unified 批菜板 names, new catalog items, migration and re-import dedupe.
# Mocked APIs, fake PIN, 全體進度 off. Android 412 Chromium + iPhone 390 WebKit.
import sys, os, json, datetime
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *

APP=os.environ.get('APP','http://127.0.0.1:8816/')
FAKE_PIN='246810'
SHOTS='/workspace/auction-bid-app-notes/v185-shots'
os.makedirs(SHOTS,exist_ok=True)
OLD={'紅蘿':'胡蘿蔔','綠花':'青花菜','白花':'花椰菜','綠苦':'綠苦瓜','大A':'大陸妹','地散':'地瓜葉','卦菜':'芥菜','金針':'金絲菇','麻猴':'猴頭菇','白花筍':'芥藍芽','馬鈴':'馬鈴薯'}
NEW={'削蘆': '蘆筍',
 '卦仁': '芥菜仁',
 '地葉': '地瓜葉',
 '大瓜': '大黃瓜',
 '大蘆': '蘆筍',
 '大辣': '辣椒',
 '大金': '金絲菇（大包）',
 '嫩豆芽': '綠豆芽',
 '小蘆': '蘆筍',
 '小辣': '辣椒',
 '山東白': '包頭蓮',
 '山茘': '山茼蒿',
 '山茼': '山茼蒿',
 '山菠': '角葉菠菜',
 '巴西里': '巴西利',
 '平蒲': '蒲仔',
 '栗南': '南瓜',
 '水A': '水耕萵苣菜',
 '水果椒': '水果彩椒',
 '水空': '水蕹菜',
 '玉筍': '玉米筍',
 '白精': '白精靈菇',
 '白芹': '芹菜',
 '白苦': '白苦瓜',
 '箭筍': '箭竹筍',
 '糯米': '糯米椒',
 '紅蔥': '紅蔥頭',
 '紫蔥': '紫洋蔥',
 '紫蘿': '紫蘿蔔',
 '紫高麗': '紫高麗菜',
 '美生': '美生菜',
 '美白': '美白菇',
 '芥蘭': '芥藍',
 '芹': '芹菜',
 '蒲瓜': '蒲仔',
 '蚵白': '蚵仔白',
 '西芹': '西洋芹菜',
 '豆芽': '綠豆芽',
 '長豆': '菜豆',
 '雙色': '綜合菇',
 '青莧': '莧菜',
 '韓小': '韓小菇',
 '韭': '韭菜',
 '韭黃': '韭菜黃',
 '香': '香菜',
 '麻筍': '麻竹筍',
 '黑珍': '黑珍珠菇',
 '黑美人': '黑美人菇',
 '龍鬚': '龍鬚菜'}
TARGETS={'包頭蓮': {'crop': '大白菜', 'level': 'variety', 'lot': '包心白菜-包頭蓮', 'variety': '包頭蓮'},
 '南瓜': {'crop': '南瓜', 'level': 'crop', 'lot': '南瓜', 'variety': None},
 '地瓜葉': {'crop': '地瓜葉', 'level': 'crop', 'lot': '甘藷葉', 'variety': None},
 '大陸妹': {'crop': '大陸妹', 'level': 'crop', 'lot': '萵苣菜', 'variety': None},
 '大黃瓜': {'crop': '大黃瓜', 'level': 'crop', 'lot': '胡瓜', 'variety': None},
 '山茼蒿': {'crop': '茼蒿', 'level': 'variety', 'lot': '茼蒿-山茼蒿', 'variety': '山茼蒿'},
 '巴西利': {'crop': '巴西利', 'level': 'crop', 'lot': '巴西利', 'variety': None},
 '水果彩椒': {'crop': '甜椒', 'level': 'variety', 'lot': '甜椒-水果彩椒', 'variety': '水果彩椒'},
 '水耕萵苣菜': {'crop': '大陸妹', 'level': 'variety', 'lot': '萵苣菜-水耕', 'variety': '水耕'},
 '水蕹菜': {'crop': '空心菜', 'level': 'variety', 'lot': '蕹菜-水蕹菜', 'variety': '水蕹菜'},
 '猴頭菇': {'crop': '猴頭菇', 'level': 'crop', 'lot': '猴頭菇', 'variety': None},
 '玉米筍': {'crop': '玉米', 'level': 'variety', 'lot': '玉米-玉米筍', 'variety': '玉米筍'},
 '白精靈菇': {'crop': '白精靈菇', 'level': 'crop', 'lot': '白精靈菇', 'variety': None},
 '白苦瓜': {'crop': '苦瓜', 'level': 'variety', 'lot': '苦瓜-白大米', 'variety': '白苦瓜'},
 '箭竹筍': {'crop': '竹筍', 'level': 'variety', 'lot': '竹筍-箭竹筍', 'variety': '箭竹筍'},
 '糯米椒': {'crop': '辣椒', 'level': 'variety', 'lot': '辣椒-糯米椒', 'variety': '糯米椒'},
 '紅蔥頭': {'crop': '蔥', 'level': 'variety', 'lot': '青蔥-紅蔥頭', 'variety': '紅蔥頭'},
 '紫洋蔥': {'crop': '洋蔥', 'level': 'variety', 'lot': '洋蔥-紫洋蔥', 'variety': '紫洋蔥'},
 '紫蘿蔔': {'crop': '白蘿蔔', 'level': 'variety', 'lot': '蘿蔔-紫蘿蔔', 'variety': '紫蘿蔔'},
 '紫高麗菜': {'crop': '高麗菜', 'level': 'variety', 'lot': '甘藍-紫色', 'variety': '紫色'},
 '綜合菇': {'crop': '綜合菇', 'level': 'crop', 'lot': '綜合菇', 'variety': None},
 '綠苦瓜': {'crop': '苦瓜', 'level': 'variety', 'lot': '苦瓜-青大米', 'variety': '綠苦瓜'},
 '綠豆芽': {'crop': '芽菜類', 'level': 'variety', 'lot': '芽菜類-綠豆芽', 'variety': '綠豆芽'},
 '美生菜': {'crop': '美生菜', 'level': 'crop', 'lot': '美生菜', 'variety': None},
 '美白菇': {'crop': '美白菇', 'level': 'crop', 'lot': '美白菇', 'variety': None},
 '胡蘿蔔': {'crop': '胡蘿蔔', 'level': 'crop', 'lot': '胡蘿蔔', 'variety': None},
 '芥菜': {'crop': '芥菜', 'level': 'crop', 'lot': '芥菜', 'variety': None},
 '芥菜仁': {'crop': '芥菜', 'level': 'variety', 'lot': '芥菜-芥菜仁', 'variety': '芥菜仁'},
 '芥藍': {'crop': '芥藍', 'level': 'crop', 'lot': '芥藍菜', 'variety': None},
 '芥藍芽': {'crop': '芥藍', 'level': 'variety', 'lot': '芥藍菜-芥藍芽', 'variety': '芥藍芽'},
 '花椰菜': {'crop': '花椰菜', 'level': 'crop', 'lot': '花椰菜', 'variety': None},
 '芹菜': {'crop': '芹菜', 'level': 'crop', 'lot': '芹菜', 'variety': None},
 '莧菜': {'crop': '莧菜', 'level': 'crop', 'lot': '莧菜', 'variety': None},
 '菜豆': {'crop': '菜豆', 'level': 'crop', 'lot': '菜豆', 'variety': None},
 '蒲仔': {'crop': '蒲仔', 'level': 'crop', 'lot': '扁蒲', 'variety': None},
 '蘆筍': {'crop': '蘆筍', 'level': 'crop', 'lot': '蘆筍', 'variety': None},
 '蚵仔白': {'crop': '小白菜', 'level': 'variety', 'lot': '小白菜-蚵仔白', 'variety': '蚵仔白'},
 '西洋芹菜': {'crop': '芹菜', 'level': 'variety', 'lot': '芹菜-西洋芹菜', 'variety': '西洋芹菜'},
 '角葉菠菜': {'crop': '菠菜', 'level': 'variety', 'lot': '菠菜-角葉', 'variety': '角葉'},
 '辣椒': {'crop': '辣椒', 'level': 'crop', 'lot': '辣椒', 'variety': None},
 '金絲菇': {'crop': '金絲菇', 'level': 'crop', 'lot': '金絲菇', 'variety': None},
 '金絲菇（大包）': {'crop': '金絲菇', 'level': 'crop', 'lot': '金絲菇', 'variety': None},
 '青花菜': {'crop': '青花菜', 'level': 'crop', 'lot': '青花苔', 'variety': None},
 '韓小菇': {'crop': '韓小菇', 'level': 'crop', 'lot': '韓小菇', 'variety': None},
 '韭菜': {'crop': '韭菜', 'level': 'crop', 'lot': '韭菜', 'variety': None},
 '韭菜黃': {'crop': '韭菜', 'level': 'variety', 'lot': '韭菜-韭菜黃', 'variety': '韭菜黃'},
 '香菜': {'crop': '香菜', 'level': 'crop', 'lot': '芫荽', 'variety': None},
 '馬鈴薯': {'crop': '馬鈴薯', 'level': 'crop', 'lot': '馬鈴薯', 'variety': None},
 '鴻喜菇': {'crop': '鴻喜菇', 'level': 'crop', 'lot': '鴻喜菇', 'variety': None},
 '麻竹筍': {'crop': '竹筍', 'level': 'variety', 'lot': '竹筍-麻竹筍', 'variety': '麻竹筍'},
 '黑珍珠菇': {'crop': '黑珍珠菇', 'level': 'crop', 'lot': '黑珍珠菇', 'variety': None},
 '黑美人菇': {'crop': None, 'level': 'exact', 'lot': None, 'variety': None},
 '龍鬚菜': {'crop': '龍鬚菜', 'level': 'crop', 'lot': '龍鬚菜', 'variety': None}}
LINE_OLD={'削蘆': '削蘆',
 '卦仁': '卦仁',
 '卦菜': '芥菜',
 '地散': '地瓜葉',
 '地葉': '地葉',
 '大A': '大陸妹',
 '大瓜': '大瓜',
 '大蘆': '大蘆',
 '大辣': '大辣',
 '大金': '大金',
 '奶油生菜': '大陸妹',
 '嫩豆芽': '嫩豆芽',
 '小蘆': '小蘆',
 '小辣': '小辣',
 '山東白': '山東白',
 '山茘': '山茘',
 '山茼': '山茼蒿',
 '山菠': '山菠',
 '巴西里': '巴西里',
 '平蒲': '平蒲',
 '栗南': '栗南',
 '水A': '水A',
 '水果椒': '水果椒',
 '水空': '水空',
 '玉筍': '玉筍',
 '白大米': '白大米',
 '白精': '白精',
 '白花': '花椰菜',
 '白花筍': '芥藍芽',
 '白芹': '白芹',
 '白苦': '白苦',
 '箭筍': '箭筍',
 '糯米': '糯米',
 '紅蔥': '紅蔥',
 '紅蘿': '胡蘿蔔',
 '紫蔥': '紫蔥',
 '紫蘿': '紫蘿',
 '紫高麗': '紫高麗',
 '結球萵': '結球萵',
 '綠花': '青花菜',
 '綠苦': '苦瓜',
 '美生': '美生',
 '美生菜': '美生菜',
 '美白': '美白',
 '芥蘭': '芥蘭',
 '芹': '芹',
 '菜筍': '菜筍',
 '蒲瓜': '蒲瓜',
 '蚵白': '蚵白',
 '西芹': '西芹',
 '豆芽': '豆芽',
 '金針': '金絲菇',
 '長豆': '長豆',
 '雙色': '雙色',
 '青大米': '青大米',
 '青莧': '青莧',
 '韓小': '韓小',
 '韭': '韭',
 '韭黃': '韭黃',
 '香': '香',
 '馬鈴': '馬鈴薯',
 '高麗菜': '高麗菜',
 '鴻喜': '鴻喜菇',
 '麻猴': '猴頭菇',
 '麻筍': '麻筍',
 '黑珍': '黑珍',
 '黑美人': '黑美人',
 '龍鬚': '龍鬚'}
MAP_ALL=dict(OLD,**NEW)
CASES=dict(MAP_ALL)
CASES['鴻喜']='鴻喜菇'
fails=[]
def ok(n,c,x=''):
 print(('PASS ' if c else 'FAIL ')+n+('' if c else '  '+str(x)[:800]),flush=True)
 if not c: fails.append(n)

def run(b,p,iphone):
 device='iphone390-webkit' if iphone else 'android412'
 T=device+': '
 cal=datetime.date.today();today=cal.isoformat();tomorrow=(cal+datetime.timedelta(days=1)).isoformat()
 calls=[];items=[];line_items=[]
 def handle(route,req):
  hdr={'Access-Control-Allow-Origin':req.headers.get('origin') or '*','Access-Control-Allow-Headers':'X-Pin, Authorization, Content-Type'}
  if req.method=='OPTIONS':
   route.fulfill(status=204,headers=hdr);return
  day=(parse_qs(urlparse(req.url).query).get('date') or [''])[0]
  calls.append(req.headers.get('x-pin'))
  data=line_items if 'veg-delivery-feed' in req.url else items
  route.fulfill(status=200,content_type='application/json',headers=hdr,body=json.dumps({'ok':True,'forDay':day,'boardDate':'','count':len(data),'items':data},ensure_ascii=False))

 def setup(initial):
  if iphone:
   dev=dict(p.devices['iPhone 14']);dev['viewport']={'width':390,'height':844}
   ctx=b.new_context(**dev,service_workers='block',timezone_id='Asia/Taipei')
  else:
   ctx=b.new_context(viewport={'width':412,'height':915},is_mobile=True,has_touch=True,service_workers='block',timezone_id='Asia/Taipei')
  ctx.add_init_script("""(()=>{const R=Date;const d=new R(%d,%d,%d,9,0,0);const off=d.getTime()-R.now();
class F extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}}
window.Date=F;})();"""%(cal.year,cal.month-1,cal.day))
  ctx.add_init_script("if(!localStorage.getItem('ty-auction-bid-v1'))localStorage.setItem('ty-auction-bid-v1',%s);"%json.dumps(json.dumps(initial,ensure_ascii=False)))
  pg=ctx.new_page();pg.errs=[]
  pg.on('pageerror',lambda e:pg.errs.append(str(e)[:200]))
  def local_only(route,req):
   if req.url.startswith(APP.rstrip('/')) or req.url.startswith(('data:','blob:')):route.continue_()
   else:route.abort()
  ctx.route('**/*',local_only)
  pg.route('**/order-board.gokidsouting-tw.workers.dev/**',handle)
  pg.route('**/veg-delivery-feed.gokidsouting-tw.workers.dev/**',handle)
  pg.goto(APP+'?t=%d'%id(pg),wait_until='domcontentloaded');pg.wait_for_timeout(800)
  pg.evaluate("""pin=>{state.globalProgress=false;state.syncRoom='';
   localStorage.setItem(ORDER_BOARD_KEY,JSON.stringify({pin:pin,boundRoom:''}));
   localStorage.setItem(LINE_ORDERS_KEY,JSON.stringify({pin:pin,boundRoom:''}));
   openPlan();render();}""",FAKE_PIN)
  return ctx,pg

 def board(names):
  return [{'id':'測試:'+n,'row':'測試','item':n,'qty':1,'qtyRaw':'1','unit':'件','note':''} for n in names]
 def close(pg):pg.evaluate("()=>{modal=null;render();}")
 def preview(pg,kind='ob'):
  pg.evaluate("()=>{modal=null;openPlan();render();}")
  pg.locator('[data-act="%s-import"]'%kind).first.tap()
  sel='.'+kind+'-sheet'
  pg.wait_for_selector(sel,timeout=5000)
  return pg.evaluate("""k=>[...document.querySelectorAll('.'+k+'-sheet .ob-row')].map(r=>({
   name:r.querySelector('.ob-name').childNodes[0].textContent.trim(),
   checked:r.querySelector('.ob-check').getAttribute('aria-checked')==='true',dup:!!r.querySelector('.ob-dup')}))""",kind)
 def confirm(pg):
  pg.locator('[data-act="ob-confirm"]').tap();pg.wait_for_timeout(200)
 def grid(pg,tab):
  pg.evaluate("""tab=>{modal=null;openPlan();planGridOpen=true;planGridTab=tab;planVariantPick=null;render();}""",tab)
  pg.wait_for_selector('#plan-screen .plan-grid-list',timeout=5000)
  return pg.evaluate("""()=>{const g=document.querySelector('#plan-screen .plan-grid-list');
   const bs=[...g.querySelectorAll('button[data-act="plan-tap-item"]')];
   const rect=bs.map(b=>{const r=b.getBoundingClientRect();return {name:b.dataset.name,l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height,
    bg:getComputedStyle(b).backgroundColor,overflow:b.scrollWidth>b.clientWidth+1};});
   let overlaps=[];
   for(let i=0;i<rect.length;i++)for(let j=i+1;j<rect.length;j++){const a=rect[i],c=rect[j];
    if(Math.min(a.r,c.r)-Math.max(a.l,c.l)>1&&Math.min(a.b,c.b)-Math.max(a.t,c.t)>1)overlaps.push([a.name,c.name]);}
   return {buttons:rect,overlaps,horizontal:g.scrollWidth>g.clientWidth+1||document.documentElement.scrollWidth>innerWidth+1};}""")

 st=base_state('morning',tab='note');st.update(day=today,planItems=[],globalProgress=False)
 ctx,pg=setup(st)
 ok(T+'version is v185 or later',int(pg.evaluate("()=>APP_VERSION")[1:])>=185)
 ok(T+'全體進度 off',pg.evaluate("()=>state.globalProgress") is False)
 data=pg.evaluate("""([cases,targets])=>Object.keys(cases).map(k=>{
  const text=orderBoardPlanText(k),r=resolvePlanName(text),t=targets[cases[k]];
  return {k,text,level:r.level,crop:r.crop&&(r.crop.l||r.crop.n),variety:r.variety&&(r.variety.l||r.variety.n),
   score:t.lot?planLotMatchScore({text},{item:t.lot}):0};})""",[CASES,TARGETS])
 for d in data:
  target=CASES[d['k']];t=TARGETS[target]
  valid=(d['text']==target and d['level']=='exact') if target=='黑美人菇' else (
   d['text']==target and d['level']==t['level'] and d['crop']==t['crop'] and d['variety']==t['variety'] and d['score']>0)
  ok(T+'%s → %s resolves and matches'%(d['k'],target),valid,d)
 ok(T+'explicit map contains exactly the approved entries',pg.evaluate("()=>Object.assign({},ORDER_BOARD_NAME_MAP)")==MAP_ALL)
 ok(T+'菜筍 remains unmapped',pg.evaluate("()=>!Object.prototype.hasOwnProperty.call(ORDER_BOARD_NAME_MAP,'菜筍')&&orderBoardPlanText('菜筍')==='菜筍'"))
 line=pg.evaluate("(ns)=>Object.fromEntries(ns.map(n=>[n,lineOrdersPlanText(n)]))",list(LINE_OLD))
 ok(T+'LINE訂單 mapping remains unchanged',line==LINE_OLD,{k:[LINE_OLD[k],line[k]] for k in LINE_OLD if LINE_OLD[k]!=line[k]})

 checks=pg.evaluate("""()=>{
 const s=(a,b)=>planLotMatchScore({text:a},{item:b});
 const out={};
 const ms=['鴻喜菇','美白菇','綜合菇','白精靈菇','黑珍珠菇','韓小菇'];
 out['mushroom crops match only themselves']=ms.every(a=>ms.every(b=>(s(a,b)>0)===(a===b)));
 out['鴻喜菇 remains unchanged']=JSON.stringify(findCrop('鴻喜菇').s.map(v=>v.n))===JSON.stringify(['鴻喜菇','鴻喜菇-其他','鴻喜菇-盒裝']);
 out['黑珍珠菇 remains separate from 黑美人菇']=orderBoardPlanText('黑珍')==='黑珍珠菇'&&orderBoardPlanText('黑美人')==='黑美人菇'&&s('黑珍珠菇','西瓜-黑美人')===0&&s('黑美人菇','西瓜')===0;
 out['specific corn and hydroponic varieties']=s('玉米筍','玉米-甜軟殼')===0&&s('水耕萵苣菜','茼蒿-水耕')===0;
 out['白苦瓜 and 綠苦瓜 are distinct']=s('白苦瓜','白苦瓜')>0&&s('白苦瓜','綠苦瓜')===0&&s('綠苦瓜','綠苦瓜')>0&&s('綠苦瓜','白苦瓜')===0;
 out['plain 苦瓜 keeps existing matching']=['苦瓜','苦瓜-白大米','苦瓜-青大米','苦瓜-翠綠','苦瓜-山苦瓜','苦瓜-其他','苦瓜-進口'].every(x=>s('苦瓜',x)===10);
 out['old bitter melon names still match']=s('白大米','白苦瓜')>0&&s('白苦瓜','苦瓜-白大米')>0&&s('青大米','綠苦瓜')>0&&s('綠苦瓜','苦瓜-青大米')>0;
 out['bitter melon market codes remain']=JSON.stringify(findCrop('苦瓜').s.map(v=>v.c))===JSON.stringify(['FG1','FG2','FG4','FG3','FG0','FG9']);
 out['美生菜 matches new and old lots']=['美生菜','萵苣菜-結球萵','結球萵','萵苣菜-進口結球萵'].every(x=>s('美生菜',x)>0);
 out['美生菜 and 大陸妹 do not cross-match']=[s('美生菜','萵苣菜'),s('美生菜','萵苣菜-油麥菜'),s('大陸妹','美生菜'),s('大陸妹','萵苣菜-結球萵')].every(x=>x===0);
 out['old lettuce names resolve to 美生菜']=['結球萵','結球萵苣','萵苣菜-結球萵','萵苣菜 結球萵','大陸妹 結球萵','美生'].every(x=>resolvePlanName(x).crop?.n==='美生菜');
 out['美生菜 retains market codes']=JSON.stringify(findCrop('美生菜').s.map(v=>[v.l,v.c]))===JSON.stringify([['美生菜','LI2'],['進口','LI92']]);
 const po=findCrop('大陸妹').s.map(v=>v.l);
 out['大陸妹 removes only moved varieties']=!po.includes('結球萵')&&!po.includes('進口結球萵')&&['油麥菜','本島圓葉','水耕','蘿美','進口'].every(x=>po.includes(x))&&resolvePlanName('奶油生菜').crop.l==='大陸妹';
 out['LINE訂單 美生菜 matches auction lot']=s(lineOrdersPlanText('美生菜'),'美生菜')>0;
 out['purple onion and radish are available']=pickerVariants(findCrop('洋蔥'),'').some(v=>v.l==='紫洋蔥')&&pickerVariants(findCrop('白蘿蔔'),'').some(v=>v.l==='紫蘿蔔');
 out['大金 shows 大包 and matches 金絲菇']=orderBoardPlanText('大金')==='金絲菇（大包）'&&orderBoardPlanText('金針')==='金絲菇'&&s('金絲菇（大包）','金絲菇')>0&&s('金絲菇（大包）','金絲菇-金針菇')>0&&s('金絲菇（大包）','鴻喜菇')===0&&planCategoryOf('金絲菇（大包）')==='大宗';
 return {out,plain:[s('白苦瓜','苦瓜'),s('綠苦瓜','苦瓜')]};
 }""")
 for name,value in checks['out'].items():ok(T+name,value)
 print('INFO',T+'white/green bitter melon vs plain 苦瓜 lot:',checks['plain'],flush=True)

 for tab,seq in [('bulk',['鴻喜菇','美白菇','綜合菇','白精靈菇','黑珍珠菇','韓小菇']),('leafy',['大陸妹','美生菜'])]:
  g=grid(pg,tab);names=[x['name'] for x in g['buttons']]
  idx=names.index(seq[0]) if seq[0] in names else -1
  ok(T+tab+' buttons appear in default order',idx>=0 and names[idx:idx+len(seq)]==seq,names)
  selected=[x for x in g['buttons'] if x['name'] in seq]
  ok(T+tab+' grid has no overlap, overflow or clipped labels',
   not g['overlaps'] and not g['horizontal'] and len(selected)==len(seq) and all(
    x['w']>0 and x['h']>0 and x['l']>=-1 and x['r']<=(390 if iphone else 412)+1 and not x['overflow'] for x in selected),
   {'overlaps':g['overlaps'],'horizontal':g['horizontal'],'selected':selected})
  if tab=='bulk':ok(T+'new mushroom buttons use 鴻喜菇 color',len(set(x['bg'] for x in selected))==1,selected)
  pg.locator('#plan-screen .plan-grid-list [data-act="plan-tap-item"][data-name="%s"]'%seq[0]).scroll_into_view_if_needed()
  pg.wait_for_timeout(200)
  pg.screenshot(path=os.path.join(SHOTS,device+'-grid'+('' if tab=='bulk' else '-leafy')+'.png'))

 grid(pg,'gourd')
 pg.locator('#plan-screen [data-act="plan-open-vars"][data-crop="苦瓜"]').tap()
 bitter=pg.locator('#plan-screen .plan-var-sheet [data-act="plan-tap-item"]').evaluate_all("(bs)=>bs.map(b=>b.dataset.name)")
 ok(T+'苦瓜 options show 白苦瓜 and 綠苦瓜 first',bitter==['苦瓜','白苦瓜','綠苦瓜','翠綠'],bitter)
 if not iphone:
  pg.locator('#plan-screen .plan-var-sheet').scroll_into_view_if_needed()
  pg.screenshot(path=os.path.join(SHOTS,'android412-bitter-melon.png'))

 items[:]=board(list(CASES)+['菜筍'])
 rows=preview(pg);expected=list(CASES.values())+['菜筍']
 ok(T+'import preview shows all mapped names and stays checked',[r['name'] for r in rows]==expected and all(r['checked'] and not r['dup'] for r in rows),rows)
 confirm(pg)
 plans=pg.evaluate("()=>state.planItems.map(p=>p.text)")
 ok(T+'confirmed import stores mapped names',plans==expected,plans)
 shown=pg.evaluate("""()=>{planGridOpen=false;planVariantPick=null;render();return [...document.querySelectorAll('#plan-screen .plan-text')].map(x=>x.textContent.trim()).filter(x=>x.startsWith('金絲菇')).sort();}""")
 ok(T+'saved plan displays large and ordinary 金絲菇 separately',shown==sorted(['金絲菇','金絲菇（大包）']),shown)
 rows=preview(pg)
 ok(T+'same sources are not imported twice',len(rows)==len(expected) and all(r['dup'] and not r['checked'] for r in rows),rows)
 close(pg)

 chosen=list(CASES)
 pg.evaluate("""([entries,day])=>{state.planItems=entries.map(([k,v],i)=>({id:'old'+i,text:v,forDay:day,createdOn:day,done:false,doneOn:'',qty:1,purpose:'retail',sourceId:'ob:測試:'+k}));
  saveState();writeStateNow();state=loadState();state.globalProgress=false;}""",[[[k,LINE_OLD[k]] for k in chosen],tomorrow])
 loaded=pg.evaluate("()=>state.planItems.map(p=>({text:p.text,sourceId:p.sourceId}))")
 ok(T+'previous import source IDs survive reloading saved state',len(loaded)==len(chosen) and all(x.get('sourceId') for x in loaded),loaded)
 items[:]=board(chosen);rows=preview(pg)
 ok(T+'items imported earlier under old names remain 已匯入',len(rows)==len(chosen) and all(r['dup'] and not r['checked'] for r in rows),rows)
 close(pg)
 pg.evaluate("""day=>{state.planItems=[{id:'legacy',text:'苦瓜',forDay:day,createdOn:day,done:false,qty:1,purpose:'retail'},
  {id:'legacy2',text:'香',forDay:day,createdOn:day,done:false,qty:1,purpose:'retail'}];}""",tomorrow)
 items[:]=board(['綠苦','香']);rows=preview(pg)
 ok(T+'legacy saved items whose source ID was previously lost remain 已匯入',len(rows)==2 and all(r['dup'] and not r['checked'] for r in rows),rows)

 pairs=[('地葉','地散'),('大辣','小辣'),('芹','白芹'),('小蘆','大蘆'),('豆芽','嫩豆芽'),('大金','金針')]
 for first,second in pairs:
  pg.evaluate("()=>{state.planItems=[];modal=null;render();}")
  items[:]=board([first,second]);rows=preview(pg)
  ok(T+f'{first} and {second} both checked within one import',len(rows)==2 and all(r['checked'] and not r['dup'] for r in rows),rows)
  items[:]=board([first]);preview(pg);confirm(pg)
  items[:]=board([first,second]);rows=preview(pg)
  ok(T+f'{second} added later is new while earlier {first} remains imported',len(rows)==2 and rows[0]['dup'] and not rows[0]['checked'] and not rows[1]['dup'] and rows[1]['checked'],rows)
  confirm(pg)
  ok(T+f'{first} and {second} saved as separate rows',pg.evaluate("()=>state.planItems.length")==2,pg.evaluate("()=>state.planItems"))

 pg.evaluate("""day=>{state.planItems=[{id:'manual',text:'芹菜',forDay:day,createdOn:day,done:false,qty:1,purpose:'retail'}];}""",tomorrow)
 items[:]=board(['芹']);rows=preview(pg)
 ok(T+'manual item without source still matches by name',len(rows)==1 and rows[0]['dup'],rows)
 close(pg)
 ln=['雙色','糯米','美生','美生菜','綠苦']
 line_items[:]=[{'id':'l'+str(i),'item':n,'qty':1,'unit':'件','restaurants':['測試餐廳']} for i,n in enumerate(ln)]
 pg.evaluate("()=>{state.planItems=[];modal=null;render();}")
 rows=preview(pg,'lo')
 ok(T+'LINE訂單 UI keeps previous results',[r['name'] for r in rows]==[LINE_OLD[n] for n in ln],rows)
 ok(T+'all import requests use fake PIN',bool(calls) and all(c==FAKE_PIN for c in calls),len(calls))
 ok(T+'no page errors',not pg.errs,pg.errs)
 ctx.close()

 old=base_state('morning',tab='note')
 old.update(day=today,globalProgress=False,itemsMigratedV185=False,
  customItemsByHalf={'morning':['美白菇','美生菜','白精靈菇','自訂保留'],'afternoon':['綜合菇'],'fruit':[]},
  customItems=['美白菇','綜合菇','美生菜'],
  itemCountsByHalf={'morning':{'美白菇':2,'美生菜':3,'自訂保留':1},'afternoon':{'綜合菇':4},'fruit':{}},
  itemUseLogByHalf={'morning':{'美白菇':[{'day':today,'n':2}],'美生菜':[{'day':today,'n':3}]},'afternoon':{'綜合菇':[{'day':today,'n':4}]},'fruit':{}},
  itemUseLogMigrated=True,
  itemOrderByHalf={'morning':{'大宗':['洋蔥','鴻喜菇','高麗菜'],'水菜':['小白菜','大陸妹','香菜'],'自己輸入':['美白菇','自訂保留']},'afternoon':{},'fruit':{}})
 texts=['美白菇','綜合菇','結球萵','大陸妹 結球萵','白大米','青大米','苦瓜','香']
 old['planItems']=[{'id':'saved%d'%i,'text':t,'forDay':tomorrow,'createdOn':tomorrow,'done':False,'doneOn':'','qty':i+1,'purpose':'retail'} for i,t in enumerate(texts)]
 old['planItems'][-1]['sourceId']='ob:測試:香'
 old['lots']=[{'id':'lot%d'%i,'number':str(1001+i),'day':today,'half':'morning','item':t,'qty':1,'status':'won','priority':'watch'} for i,t in enumerate(['萵苣菜-結球萵','苦瓜-白大米','苦瓜-青大米'])]
 old['boughtHistory']=[{'day':today,'items':[{'text':'結球萵','count':1},{'text':'白大米','count':2}]}]
 c2,p2=setup(old)
 saved=p2.evaluate("""()=>{const s=loadState();
  const a=BidSyncCore.emptySnapshot();
  const item={id:'sync1',text:'香菜',forDay:'2099-01-01',qty:1,updatedAt:2};
  BidSyncCore.applyOps(a,[{kind:'plan-upsert',ts:2,payload:item}]);
  BidSyncCore.applyOps(a,[{kind:'plan-upsert',ts:1,payload:Object.assign({},item,{sourceId:'ob:測試:香',updatedAt:1})}]);
  return {custom:s.customItemsByHalf,counts:s.itemCountsByHalf,logs:s.itemUseLogByHalf,
   plans:s.planItems.map(p=>[p.text,p.qty]),lots:s.lots.map(l=>[l.item,itemDisplayName(l.item)]),
   history:s.boughtHistory,migrated:s.itemsMigratedV185,sync:a.planItems.sync1.sourceId};}""")
 ok(T+'existing saved state loads and merges custom items',saved['migrated'] is True and saved['custom']['morning']==['自訂保留'] and saved['custom']['afternoon']==[],saved)
 c=saved['counts']['morning'];logs=saved['logs']['morning']
 ok(T+'custom item counts and use logs are preserved',c.get('美白菇')==2 and c.get('美生菜')==3 and c.get('綜合菇')==4 and bool(logs.get('綜合菇')) and bool(logs.get('美白菇')),saved)
 ok(T+'old saved plans retain text and quantities',saved['plans']==[[t,i+1] for i,t in enumerate(texts)],saved['plans'])
 ok(T+'old lots and purchase history remain readable',saved['lots']==[['萵苣菜-結球萵','美生菜'],['苦瓜-白大米','苦瓜 白苦瓜'],['苦瓜-青大米','苦瓜 綠苦瓜']] and len(saved['history'])==1 and len(saved['history'][0]['items'])==2,saved)
 ok(T+'sync merge preserves incoming source ID',saved['sync']=='ob:測試:香',saved['sync'])
 for tab,wanted,seq in [
  ('bulk',['美白菇','綜合菇','白精靈菇'],['洋蔥','鴻喜菇','美白菇','綜合菇','白精靈菇','黑珍珠菇','韓小菇','高麗菜']),
  ('leafy',['美生菜'],['小白菜','大陸妹','美生菜','香菜'])]:
  ns=[x['name'] for x in grid(p2,tab)['buttons']]
  ok(T+tab+' saved custom order places new buttons correctly without duplicates',[n for n in ns if n in seq]==seq and all(ns.count(n)==1 for n in wanted) and all(ns[ns.index(seq[i])+1]==seq[i+1] for i in range(1,len(seq)-2)),ns)
 ok(T+'saved-state page has no errors',not p2.errs,p2.errs)
 c2.close()

with sync_playwright() as p:
 b=browser(p)
 try:run(b,p,False)
 finally:b.close()
 wb=p.webkit.launch()
 try:run(wb,p,True)
 finally:wb.close()
print('RESULT','ALL PASS' if not fails else 'FAILED %d: %s'%(len(fails),fails))
sys.exit(1 if fails else 0)
