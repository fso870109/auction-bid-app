# v147 (T-53): 包裝娃娃菜 sits right after 翡翠娃娃菜 in 芥菜's 細項 sheet (上半場水菜); same 分區 as 娃娃菜.
import sys,os,json; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
# v175: 包裝娃娃菜 moved from 上半場大宗 (after 大白菜) to 上半場水菜 (after 芥菜), Frank 12/17 「包裝娃娃菜也是水菜區的東西」.
# This file checks the old 大宗 placement, so it is superseded; colour / label / 3xxx / drag are covered by test_v175_custom_color.py.
if not os.environ.get('RUN_SUPERSEDED'):
    print('SKIP superseded by v175 (tests/test_v175_custom_color.py)'); sys.exit(0)
URL=os.environ.get('URL_OVERRIDE',URL)
SH=os.environ.get('SHOTS','/workspace/auction-bid-app-notes/shots-v147'); os.makedirs(SH,exist_ok=True)
fails=[]
def ok(n,c,x=''):
    print(('PASS ' if c else 'FAIL ')+n+('' if c else ' '+str(x)), flush=True)
    if not c: fails.append(n)
GRID="()=>[...document.querySelectorAll('.note-screen .item-pick-wrap:not(.in-sheet) .item-btn:not(.item-add)')].map(b=>b.dataset.name)"
SHEET="()=>[...document.querySelectorAll('.var-sheet-list .item-btn')].map(b=>b.textContent.trim())"
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(320,1.3)):
        tag=f'{w}@{int(fs*100)}'
        pg=open_page(b,w,fs,base_state('morning'),url=URL)
        errs=[]; pg.on('pageerror',lambda e: errs.append(str(e)))
        grid=pg.evaluate(GRID)
        ok(f'{tag} grid has no new top-level button', '包裝娃娃菜' not in grid and len(grid)==41, [len(grid)])
        pg.evaluate("()=>{variantPick='芥菜'; render();}"); pg.wait_for_timeout(300)
        sh=pg.evaluate(SHEET)
        ok(f'{tag} 芥菜 sheet: 包裝娃娃菜 right after 翡翠娃娃菜', sh==['不指定品種','大芥菜','翡翠娃娃菜','包裝娃娃菜','芥菜仁','小芥菜'], sh)
        sizes=pg.evaluate("()=>[...document.querySelectorAll('.var-sheet-list .item-btn')].map(b=>{const r=b.getBoundingClientRect(); return [Math.round(r.width),Math.round(r.height)]})")
        ok(f'{tag} same button size as 翡翠娃娃菜', sizes[3]==sizes[2], sizes)
        pg.screenshot(path=f'{SH}/bagged-baby-sheet-{w}-font{int(fs*100)}.png')
        pg.evaluate("()=>{state.lots=[]; draftNum='3012'; render();}")
        pg.evaluate("()=>document.querySelector('.var-sheet-list .item-btn[data-name=\"芥菜-包裝娃娃菜\"]').click()"); pg.wait_for_timeout(400)
        if not pg.evaluate("()=>state.lots.length"): pg.evaluate("()=>saveLot()"); pg.wait_for_timeout(300)
        lot=pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item,everydayItemLabel(l.item)])")
        ok(f'{tag} 3012 + 包裝娃娃菜 saved on 水菜', lot and lot[-1][0]==3012 and lot[-1][1]=='m2' and lot[-1][2]=='芥菜-包裝娃娃菜', lot)
        cats=pg.evaluate("()=>[planCategoryOf('包裝娃娃菜'),planCategoryOf('翡翠娃娃菜'),planCategoryOf('芥菜-包裝娃娃菜')]")
        ok(f'{tag} 備註分區 = 水菜, same as 翡翠娃娃菜', cats[0]==cats[1]==cats[2] and cats[0] in ('水菜','leafy'), cats)
        pg.evaluate("()=>{variantPick=null; render();}")
        pg.fill('#item-search','娃娃菜'); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(300)
        found=pg.evaluate("()=>document.body.innerText.includes('包裝娃娃菜')")
        ok(f'{tag} search 娃娃菜 finds 包裝娃娃菜', found)
        pg.fill('#item-search',''); pg.dispatch_event('#item-search','input')
        ok(f'{tag} 防呆 quiet for 3012 包裝娃娃菜', pg.evaluate("()=>lotRangeIssue(state.lots[state.lots.length-1])")==None)
        ok(f'{tag} no JS errors', not errs, errs)
        pg.context.close()
    b.close()
print('RESULT', 'ALL PASS' if not fails else f'{len(fails)} FAIL {fails}')
