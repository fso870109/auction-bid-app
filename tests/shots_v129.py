import sys; sys.path.insert(0,'/workspace/auction-bid-app-notes'); from h import *
NEW="['黑木耳','筊白筍','櫛瓜','黃櫛瓜']"
D='/workspace/auction-bid-app-notes/shots-v129/'
mark="()=>document.querySelectorAll('.item-btn').forEach(x=>{if(%s.includes(x.dataset.name)) x.style.outline='3px dashed #ff2d55';})"%NEW
with sync_playwright() as p:
    b=browser(p)
    for w,fs in ((412,1.0),(360,1.3),(320,1.3)):
        for half in ('afternoon','morning'):
            pg=open_page(b,w,fs,base_state(),url=URL)
            pg.evaluate(f"()=>{{state.currentHalf='{half}'; dismissActionToast(); render();}}"); pg.wait_for_timeout(300)
            if half=='afternoon':
                pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name==='櫛瓜'); b.scrollIntoView({block:'center'});}")
                pg.evaluate(mark); pg.wait_for_timeout(200)
                pg.screenshot(path=D+f'afternoon-picker-zucchini-{w}-font{int(fs*100)}.png')
                pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name==='黃櫛瓜'); b.scrollIntoView({block:'center'});}"); pg.wait_for_timeout(200)
                pg.screenshot(path=D+f'afternoon-picker-yellow-zucchini-{w}-font{int(fs*100)}.png')
                pg.evaluate("()=>{const b=[...document.querySelectorAll('.note-screen .item-btn')].find(x=>x.dataset.name==='南瓜'); b.scrollIntoView({block:'center'}); b.click();}"); pg.wait_for_timeout(400)
                pg.screenshot(path=D+f'afternoon-pumpkin-varieties-{w}-font{int(fs*100)}.png')
                pg.evaluate("()=>{variantPick=null; render();}"); pg.wait_for_timeout(200)
                pg.fill('#item-search','如意'); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(400); pg.evaluate(mark)
                pg.screenshot(path=D+f'afternoon-search-ruyi-{w}-font{int(fs*100)}.png')
            else:
                pg.fill('#item-search','如意'); pg.dispatch_event('#item-search','input'); pg.wait_for_timeout(400)
                pg.screenshot(path=D+f'morning-search-ruyi-{w}-font{int(fs*100)}.png')
            pg.context.close()
    b.close()
