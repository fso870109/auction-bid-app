# v148: 包裝娃娃菜 is its own 上半場大宗 button right after 大白菜 (Frank 12/04 「屬於小朵的大白菜」);
# 芥菜 細項 back to v146 order; v147 lots saved as 芥菜-包裝娃娃菜 still show/match it.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
# v175: 包裝娃娃菜 moved from 上半場大宗 (after 大白菜) to 上半場水菜 (after 芥菜), Frank 12/17 「包裝娃娃菜也是水菜區的東西」.
# This file checks the old 大宗 placement, so it is superseded; colour / label / 3xxx / drag are covered by test_v175_custom_color.py.
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v175 (tests/test_v175_custom_color.py)'); sys.exit(0)
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v148'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
GRID="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].map(b=>b.dataset.name)"
SHEET="()=>[...document.querySelectorAll('.var-sheet-list .item-btn')].map(b=>b.textContent.trim())"
V146=['高麗菜','大白菜','白蘿蔔','胡蘿蔔','馬鈴薯','進口馬鈴薯','洋蔥','金絲菇','杏鮑菇','其他菇類','鴻喜菇','濕香菇','洋菇','香茅','秀珍菇','草菇','珊瑚菇']
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        if w==412: ok('version v148+', int(pg.evaluate('APP_VERSION')[1:])>=148, pg.evaluate('APP_VERSION'))
        grid=pg.evaluate(GRID)
        bulk=[n for n in grid if n in V146 or n=='包裝娃娃菜']
        ok(f'{tag} 大宗: 包裝娃娃菜 right after 大白菜, rest unchanged', bulk==V146[:2]+['包裝娃娃菜']+V146[2:], bulk)
        ok(f'{tag} grid = 43 buttons (41 + 1 + 龍鬚菜 v169 − 蔥 v172)', len(grid)==42, len(grid))
        info=pg.evaluate("()=>{const bs=[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn')]; const g=n=>bs.find(b=>b.dataset.name===n); const r=e=>{const x=e.getBoundingClientRect(); return [Math.round(x.width),Math.round(x.height)]}; const a=g('大白菜'), c=g('包裝娃娃菜'); return {sz:[r(a),r(c), r(g('白蘿蔔'))], grp:c.dataset.group, cls:c.className, caret:c.textContent.includes('▾'), color:getComputedStyle(c).backgroundColor, color2:getComputedStyle(g('白蘿蔔')).backgroundColor}}")
        ok(f'{tag} same size as 白蘿蔔 (plain button, no ▾), group 大宗', info['sz'][1]==info['sz'][2] and not info['caret'] and info['grp']=='大宗', info)
        pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='包裝娃娃菜'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(200)
        pg.screenshot(path=f'{SH}/grid-bagged-baby-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>{variantPick='芥菜'; render();}"); pg.wait_for_timeout(300)
        sh=pg.evaluate(SHEET)
        ok(f'{tag} 芥菜 sheet back to v146', sh==['不指定品種','大芥菜','翡翠娃娃菜','芥菜仁','小芥菜'], sh)
        pg.evaluate("()=>{variantPick=null; render();}")
        # tap the button with a number → saved as 包裝娃娃菜 on 第一台
        # v165 (Frank 12/11 「包裝娃娃菜是在3開頭」): 包裝娃娃菜 號段 is 3xxx like 水菜, so the
        # number is 3012 (was 1012) and the 防呆 expectations are swapped.
        pg.evaluate("()=>{state.lots=[]; draftNum='3012'; render();}")
        pg.evaluate("()=>[...document.querySelectorAll('.note-screen .item-btn')].find(b=>b.dataset.name==='包裝娃娃菜').click()"); pg.wait_for_timeout(400)
        if not pg.evaluate("()=>state.lots.length"): pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        lot=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item])")
        ok(f'{tag} 3012 + 包裝娃娃菜 saved on 第二台・水菜', lot and lot[-1]==[3012,'m2','包裝娃娃菜'], lot)
        ok(f'{tag} 防呆 quiet for 3012 包裝娃娃菜 (v165: 3 開頭)', pg.evaluate("()=>lotRangeIssue(state.lots[state.lots.length-1])")==None)
        ok(f'{tag} 防呆 flags 1012 包裝娃娃菜 (v165: 號段 3 開頭)', pg.evaluate("()=>!!lotRangeIssue({id:'q',number:1012,machineId:'m1',half:'morning',day:state.day,item:'包裝娃娃菜',status:'pending'})"))
        cats=pg.evaluate("()=>[planCategoryOf('包裝娃娃菜'),planCategoryOf('大白菜'),planCategoryOf('芥菜-包裝娃娃菜')]")
        ok(f'{tag} 備註分區 = 大白菜\'s (大宗), v147 name too', cats[0]==cats[1]==cats[2] and cats[0] in ('大宗','bulk'), cats)
        # a v147 lot / 備註 saved as 芥菜-包裝娃娃菜
        old=pg.evaluate("()=>{const c=findCrop('芥菜-包裝娃娃菜'); return {crop:c&&c.l, label:everydayItemLabel('芥菜-包裝娃娃菜'), canon:canonicalItemName('芥菜-包裝娃娃菜')}}")
        ok(f'{tag} v147 name 芥菜-包裝娃娃菜 → 包裝娃娃菜', old['crop']=='包裝娃娃菜' and old['canon']=='包裝娃娃菜', old)
        pg.evaluate("()=>{state.lots=[{id:'o1',day:state.day,half:'morning',machineId:'m1',number:1013,item:'芥菜-包裝娃娃菜',status:'pending',priority:'watch',qty:1,createdAt:Date.now()}]; state.tab='live'; render();}"); pg.wait_for_timeout(300)
        live=pg.evaluate("()=>document.body.innerText")
        ok(f'{tag} v147 lot shows 包裝娃娃菜 on 拍賣中 (not 芥菜)', '包裝娃娃菜' in live and '芥菜' not in live, [l for l in live.split('\n') if '娃娃' in l or '芥菜' in l][:3])
        pg.screenshot(path=f'{SH}/live-old-lot-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>{state.tab='note'; state.lots=[]; render();}"); pg.wait_for_timeout(200)
        for q in ('娃娃菜','白菜','包裝'):
            pg.fill('#item-search',q); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(300)
            found=pg.evaluate(GRID)
            ok(f'{tag} search {q} finds 包裝娃娃菜', '包裝娃娃菜' in found, found[:8])
        pg.fill('#item-search',''); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(200)
        # a saved hold-drag order (without the new item) still puts it right after 大白菜
        pg.evaluate("()=>{ensureItemOrderMap(); state.itemOrderByHalf.morning['大宗']=['白蘿蔔','高麗菜','大白菜','胡蘿蔔']; render();}"); pg.wait_for_timeout(200)
        g2=[n for n in pg.evaluate(GRID) if n in V146 or n=='包裝娃娃菜'][:5]
        ok(f'{tag} with a saved custom order: still right after 大白菜', g2[:4]==['白蘿蔔','高麗菜','大白菜','包裝娃娃菜'], [g2, pg.evaluate("()=>JSON.stringify(itemOrderOf('morning','大宗'))")])
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
