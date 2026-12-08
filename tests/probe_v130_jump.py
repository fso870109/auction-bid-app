import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
with sync_playwright() as p:
    b=browser(p)
    pg=open_page(b,412,1.0,base_state(),url=URL)
    pg.evaluate("()=>{state.currentHalf='afternoon'; dismissActionToast(); render();}"); pg.wait_for_timeout(300)
    snap=lambda tag: (pg.screenshot(path='/tmp/p130-'+tag.replace(' ','_')+'.png'), print(tag, pg.evaluate("()=>{const w=document.querySelector('.note-screen .item-pick'); const bs=[...document.querySelectorAll('.note-screen .item-pick .item-btn')]; return {st:w&&w.scrollTop, top:w&&Math.round(w.getBoundingClientRect().top), h:w&&Math.round(w.getBoundingClientRect().height), n:bs.length, first:bs.slice(0,8).map(b=>b.dataset.name+(b.classList.contains('on')?'*':'')).join(','), hint:(document.querySelector('.item-pick-wrap .hint, .item-hint')||{}).textContent}}")))
    snap('init')
    pg.evaluate("()=>document.querySelector('.note-screen .item-pick').scrollTop=600"); pg.wait_for_timeout(100); snap('scrolled')
    pg.click('.note-head .num'); pg.wait_for_timeout(300)
    print(pg.evaluate("()=>[...document.querySelectorAll('.zone-choice')].map(b=>b.textContent.trim()).join('|')"))
    pg.click('.zone-choice >> nth=1'); pg.wait_for_timeout(400); snap('region')
    for k in ['7']:
        pg.click(f'.keypad button:has-text("{k}")'); pg.wait_for_timeout(200); snap('typed '+k)
    pg.click('.keypad .key-ok'); pg.wait_for_timeout(400); snap('confirm')
    print(pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item])"))
    pg.click('.note-screen .item-btn[data-name="櫛瓜"]'); pg.wait_for_timeout(300); snap('pick')
    print(pg.evaluate("()=>state.lots.map(l=>[l.number,l.machineId,l.item])"))
    pg.click('.keypad button:has-text("8")'); pg.wait_for_timeout(200); snap('typed 8')
    pg.click('.keypad .key-ok'); pg.wait_for_timeout(400); snap('confirm2')
