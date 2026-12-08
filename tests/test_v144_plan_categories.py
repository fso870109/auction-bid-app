# v144: 備註 rows grouped under 分區 subheads (水果・大宗・水菜・瓜果・其他) inside 交貨／零賣,
# order inside a 分區 unchanged; display only (planItems untouched, legacy items still show);
# row buttons keep their size; actions still work.
import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
import os, json
URL=os.environ.get('URL_OVERRIDE',URL); OLD=os.environ.get('OLD_URL','http://127.0.0.1:8826/')
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v144'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
SEED="""()=>{const T=todayStr(), M=tomorrowStr(T);
  state.planItems=[];
  const add=(t,q,pur)=>{ addOrBumpPlanItem(t,'today',{qty:q,explicit:true}); const p=state.planItems[state.planItems.length-1]; if(pur) p.purpose=pur; };
  add('高麗菜',3,'delivery'); add('小白菜',2,'delivery'); add('櫛瓜',4,'delivery'); add('大白菜',1,'delivery');
  add('香蕉',2,'delivery'); add('番茄 L',5,'delivery'); add('韭菜',1,'delivery'); add('紙箱',10,'delivery');
  add('青蔥',2,'retail'); add('南瓜',1,'retail');
  // legacy rows (no qty/purpose fields, as saved by older versions or received from an older phone)
  state.planItems.push({id:'old1',text:'菠菜',forDay:T,done:false,doneOn:'',createdOn:T});
  state.planItems.push({id:'old2',text:'筍乾',forDay:T,done:false,doneOn:'',createdOn:T});
  state.planItems.push({id:'tm1',text:'絲瓜',forDay:M,done:false,doneOn:'',createdOn:T,qty:5,purpose:'delivery'});
  state.planItems.push({id:'tm2',text:'洋蔥',forDay:M,done:false,doneOn:'',createdOn:T,qty:2,purpose:'delivery'});
  state.planItems.push({id:'dn1',text:'苦瓜',forDay:T,done:true,doneOn:T,createdOn:T,qty:1,purpose:'delivery'});
  state.planItems.push({id:'dn2',text:'馬鈴薯',forDay:T,done:true,doneOn:T,createdOn:T,qty:2,purpose:'delivery'});
  dismissActionToast(); planUndo=null; toastMsg=''; openPlan(); render(); }"""
GROUPS="""()=>[...document.querySelectorAll('#plan-screen .plan-sec')].map(sec=>({
  title:(sec.querySelector('.plan-sec-head h2')||{}).textContent,
  groups:[...sec.querySelectorAll('.plan-group')].map(g=>({pur:g.classList.contains('delivery')?'delivery':'retail',
    cats:[...g.querySelectorAll('.plan-cat')].map(c=>({cat:c.querySelector('.plan-cat-head b').textContent, n:c.querySelector('.plan-cat-head span').textContent,
      rows:[...c.querySelectorAll('.plan-row .plan-text')].map(t=>t.textContent.trim())})),
    loose:[...g.children].filter(e=>e.classList.contains('plan-row')).length}))}))"""
SIZES="""()=>{const s=sel=>{const e=document.querySelector('#plan-screen '+sel); if(!e) return null; const r=e.getBoundingClientRect(); return [Math.round(r.width),Math.round(r.height)]};
  const p=sel=>{const e=document.querySelector('#plan-screen '+sel); if(!e) return null; const r=e.getBoundingClientRect(); return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]};
  return {check:s('.plan-row .plan-check'), minus:s('.plan-row .plan-qty-minus'), num:s('.plan-row .plan-qty-num'), plus:s('.plan-row .plan-qty-plus'), pur:s('.plan-row .plan-purpose'),
    rowW:s('.plan-row')&&s('.plan-row')[0], bar:p('.plan-bar'), footer:p('.plan-footer'), hscroll: document.documentElement.scrollWidth>innerWidth}}"""
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('afternoon'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v144+', int(pg.evaluate('APP_VERSION')[1:])>=144, pg.evaluate('APP_VERSION'))
        pg.evaluate(SEED); pg.wait_for_timeout(400)
        before=pg.evaluate("()=>JSON.stringify(state.planItems)")
        G=pg.evaluate(GROUPS)
        today=G[0]; deliv=today['groups'][0]; retail=today['groups'][1]
        cats=[c['cat'] for c in deliv['cats']]
        ok(f'{tag} 今日 交貨: 分區 order 水果 大宗 水菜 瓜果 其他', cats==['水果','大宗','水菜','瓜果','其他'], cats)
        d={c['cat']:c['rows'] for c in deliv['cats']}
        ok(f'{tag} 大宗 rows in existing order (高麗菜 before 大白菜)', [x for x in d.get('大宗',[])]==['高麗菜','大白菜'], d.get('大宗'))
        ok(f'{tag} 水菜 has 小白菜', d.get('水菜')==['小白菜'], d.get('水菜'))
        ok(f'{tag} 瓜果 has 櫛瓜, 番茄 L, 韭菜 (v138)', d.get('瓜果')==['櫛瓜','番茄 L','韭菜'], d.get('瓜果'))
        ok(f'{tag} 水果 has 香蕉', d.get('水果')==['香蕉'], d.get('水果'))
        ok(f'{tag} free text 紙箱 under 其他', d.get('其他')==['紙箱'], d.get('其他'))
        ok(f'{tag} 分區 counts match rows', all(int(c['n'])==len(c['rows']) for c in deliv['cats']), deliv['cats'])
        rc=[(c['cat'],c['rows']) for c in retail['cats']]
        ok(f'{tag} 今日 零賣 (legacy rows default 零賣 as before): 水菜 青蔥 菠菜, 瓜果 南瓜 筍乾(醃製)', rc==[('水菜',['青蔥','菠菜']),('瓜果',['南瓜','筍乾'])], rc)
        ok(f'{tag} no rows outside a 分區', all(g['loose']==0 for s in G for g in s['groups']), G)
        tm=[(c['cat'],c['rows']) for c in G[1]['groups'][0]['cats']]
        ok(f'{tag} 明日 grouped: 大宗 洋蔥, 瓜果 絲瓜', tm==[('大宗',['洋蔥']),('瓜果',['絲瓜'])], tm)
        dn=[(c['cat'],c['rows']) for c in G[2]['groups'][0]['cats']]
        ok(f'{tag} 已完成 grouped: 大宗 馬鈴薯, 瓜果 苦瓜', sorted(dn)==[('大宗',['馬鈴薯']),('瓜果',['苦瓜'])], dn)
        ok(f'{tag} 零賣 empty group in 明日 still says 沒有項目', '沒有項目' in pg.evaluate("()=>[...document.querySelectorAll('#plan-screen .plan-sec')][1].querySelectorAll('.plan-group')[1].textContent"))
        ok(f'{tag} display only: planItems unchanged', pg.evaluate("()=>JSON.stringify(state.planItems)")==before)
        st=pg.evaluate("()=>{const h=document.querySelector('.plan-cat-head b'); const cs=getComputedStyle(h); return [parseFloat(cs.fontSize), cs.fontWeight, cs.color, cs.backgroundColor]}")
        ok(f'{tag} 分區 head readable: ≥17px bold', st[0]>=17 and int(st[1])>=800, st)
        pg.screenshot(path=f'{SH}/plan-grouped-{w}-font{int(fs*100)}.png')
        pg.screenshot(path=f'{SH}/plan-grouped-full-{w}-font{int(fs*100)}.png', full_page=True)
        S=pg.evaluate(SIZES)
        # same seed on v143 -> button sizes & bar/footer identical
        po=open_page(b,w,fs,base_state('afternoon'),url=OLD); po.evaluate(SEED); po.wait_for_timeout(400)
        So=po.evaluate(SIZES); po.context.close()
        ok(f'{tag} row buttons/bar/footer same size+place as v143', {k:v for k,v in S.items()}=={k:v for k,v in So.items()}, [S,So])
        ok(f'{tag} no horizontal scroll', not S['hscroll'])
        # actions still work on grouped rows
        pid=pg.evaluate("()=>state.planItems.find(p=>p.text==='櫛瓜').id")
        q0=pg.evaluate(f"()=>planQtyOf(state.planItems.find(p=>p.id==='{pid}'))")
        pg.click(f'#plan-screen .plan-qty-plus[data-id="{pid}"]'); pg.wait_for_timeout(300)
        ok(f'{tag} ＋ on 櫛瓜 (瓜果) works', pg.evaluate(f"()=>planQtyOf(state.planItems.find(p=>p.id==='{pid}'))")==q0+1)
        pg.click('#plan-screen .plan-check[data-id="old1"]'); pg.wait_for_timeout(400)
        ok(f'{tag} ✓ on legacy 菠菜 works', pg.evaluate("()=>state.planItems.find(p=>p.id==='old1').done")==True)
        pg.click('#plan-screen .plan-purpose[data-id="old2"]'); pg.wait_for_timeout(400)
        ok(f'{tag} 用途 toggle on legacy 筍乾 moves it to 交貨 瓜果', pg.evaluate("()=>planPurposeOf(state.planItems.find(p=>p.id==='old2'))")=='delivery'
           and '筍乾' in pg.evaluate("()=>[...document.querySelectorAll('#plan-screen .plan-sec')][0].querySelector('.plan-group.delivery .plan-cat-gourd').textContent"))
        # grid open (選品項) still shows grouped list above and the grid
        pg.evaluate("()=>{planGridOpen=true; render();}"); pg.wait_for_timeout(300)
        ok(f'{tag} 選品項 open: grid + grouped list', pg.locator('#plan-screen .plan-grid-tab').count()==4 and pg.locator('#plan-screen .plan-cat').count()>0)
        pg.screenshot(path=f'{SH}/plan-grid-open-{w}-font{int(fs*100)}.png')
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
